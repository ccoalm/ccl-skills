#!/usr/bin/env python3
"""Reviewer identity: the model family a name or model id belongs to.

The one table every review runner reads to decide whether a reviewer is
independent of the model that wrote the change: the packet controller
(review_gate.py), the diff-first runner and its Orca host, the wrapper parsers
and, through the command line below, the shell wrappers. Callers load this
file by path and compile it themselves, like git_env.py, so a same-named module
on sys.path cannot stand in and no bytecode is written.

A family is decided by a model, never by a client name alone: a Codex or
OpenCode pointed at another family's model is that family. For `provider/model`
only the model part counts, since an OpenAI-compatible endpoint can serve any
family. Anything this table cannot name is None, and every caller refuses it.

The packet lane names two families differently (`openai`, `moonshot`) from the
diff-first runner (`codex`, `kimi`); packet_word() gives the packet lane's
word, so neither result envelope changes.

Command line, for the shell wrappers (prints a packet word, or nothing):
  reviewer_identity.py family VALUE
  reviewer_identity.py reviewer CLIENT [MODEL]
  reviewer_identity.py kimi-config PATH   (exit 2 when the config cannot be read;
                                           KIMI_MODEL_NAME set means unknown)
"""
import os
import re
import sys
import urllib.parse

FAMILIES = frozenset({"claude", "codex", "deepseek", "gemini", "glm", "grok", "groq", "kimi", "mistral", "qwen"})

# Other spellings of a family used by callers and configs.
ALIASES = {
    "anthropic": "claude",
    "openai": "codex",
    "gpt": "codex",
    "chatgpt": "codex",
    "moonshot": "kimi",
    "google": "gemini",
    "antigravity": "gemini",
    "xai": "grok",
}

# A word in a model id that names its family; the earliest one in the id wins.
# A word counts only where a word starts (no letter before it), so `octopus`
# does not name `opus`.
MODEL_WORDS = (
    ("claude", "claude"), ("anthropic", "claude"), ("opus", "claude"), ("sonnet", "claude"),
    ("haiku", "claude"), ("gpt", "codex"), ("chatgpt", "codex"), ("openai", "codex"),
    ("codex", "codex"), ("kimi", "kimi"), ("moonshot", "kimi"), ("deepseek", "deepseek"),
    ("gemini", "gemini"), ("qwen", "qwen"), ("glm", "glm"), ("grok", "grok"), ("xai", "grok"),
    ("mistral", "mistral"), ("ministral", "mistral"), ("codestral", "mistral"),
    ("devstral", "mistral"), ("magistral", "mistral"), ("pixtral", "mistral"),
)
# Models named like a family they do not belong to: EleutherAI's GPT-J and
# GPT-Neo lines (and their fine-tunes) are not OpenAI models.
NOT_A_FAMILY = re.compile(r"(?<![a-z])gpt-?(?:j|jt|neo|neox)(?![a-z])")
_WORD_STARTS = [(re.compile(r"(?<![a-z])" + re.escape(word)), name) for word, name in MODEL_WORDS]
# OpenAI's reasoning models carry no family word: o1, o3, o4-mini.
OPENAI_REASONING = re.compile(r"^o[1-9][0-9]*(?:-|$)")

# The family of the model a client runs when none is configured or reported.
# A client that can run any model (OpenCode, Kimi Code, the ACP agents) has none.
DEFAULT_MODEL_FAMILY = {"claude": "claude", "codex": "codex"}
# Clients made for one family's models, so no model is needed to tell it. A
# model of another family on one of them contradicts that and is unknown.
CLIENT_FAMILY = {"dsh": "deepseek"}

PACKET_WORDS = {"codex": "openai", "kimi": "moonshot"}

# Moonshot's own API hosts. A `kimi`-type provider elsewhere is a gateway that
# can serve any model, so only these make an unnamed model id Kimi.
MOONSHOT_HOSTS = ("moonshot.cn", "moonshot.ai", "kimi.com")


def family(value):
    """Family named by a family name, an alias or a model id; None when unknown."""
    if not isinstance(value, str):
        return None
    part = value.strip().lower().rsplit("/", 1)[-1].strip()
    if not part:
        return None
    if part in FAMILIES:
        return part
    if part in ALIASES:
        return ALIASES[part]
    if OPENAI_REASONING.match(part):
        return "codex"
    if NOT_A_FAMILY.search(part):
        return None
    hits = [(m.start(), name) for pattern, name in _WORD_STARTS for m in [pattern.search(part)] if m]
    return min(hits)[1] if hits else None


def reviewer_family(client, model):
    """Family of a reviewer: its configured or reported model when there is one,
    otherwise the one family the client is made for, or that of its own default
    model, if it has one."""
    only = CLIENT_FAMILY.get(client)
    if not model:
        return only or DEFAULT_MODEL_FAMILY.get(client)
    named = family(model)
    return named if only in (None, named) else None


# Claude Code's own model aliases (optionally with the `[1m]` suffix), and the
# variables that can point an alias, or the default model, at another model
# (an Anthropic-compatible gateway can serve any family). Any variable of that
# shape counts, not a fixed list, so a new one is checked rather than missed.
CLAUDE_ALIASES = frozenset({"default", "best", "opus", "sonnet", "haiku", "opusplan"})
CLAUDE_MODEL_OVERRIDE = re.compile(r"^ANTHROPIC_(?:DEFAULT_(?:[A-Z0-9]+_)*MODEL|SMALL_FAST_MODEL)$")


def claude_env_family(env):
    """(family, model) of the Claude CLI that runs with environment `env`.

    The model is ANTHROPIC_MODEL, or Claude's default when unset. An alias or
    the default can resolve through the override variables, so every one that
    is set must name the same family as the model; otherwise the family is
    unknown (None). Only a model outside Claude's aliases is classified
    alone."""
    model = (env.get("ANTHROPIC_MODEL") or "").strip() or None
    bare = (model or "").lower()
    bare = bare[: -len("[1m]")] if bare.endswith("[1m]") else bare
    alias = model is None or bare in CLAUDE_ALIASES
    name = "claude" if alias else family(model)
    if alias:
        for key, value in env.items():
            if CLAUDE_MODEL_OVERRIDE.match(key) and (value or "").strip() and family(value) != name:
                return None, model
    return name, model


def kimi_config_family(data, env=None):
    """Family of the model Kimi Code runs, from its parsed config.toml.

    KIMI_MODEL_NAME in `env` makes the family unknown: Kimi Code may apply it,
    resolve it as an alias, or drop it when another KIMI_MODEL_* variable is
    invalid, so the model that runs cannot be told before the run.
    Otherwise the model id that the `default_model` alias selects decides; a
    provider of type `kimi` on Moonshot's own endpoint makes an otherwise
    unnamed id Kimi, and no `default_model` means Kimi Code's own default
    model. Returns (family or None, alias); raises ValueError for a malformed
    alias."""
    override = ((env or {}).get("KIMI_MODEL_NAME") or "").strip()
    if override:
        return None, override
    alias = data.get("default_model")
    if alias is None:
        return "kimi", None
    if not isinstance(alias, str):
        raise ValueError("default_model is not a string")
    models, providers = data.get("models"), data.get("providers")
    entry = models.get(alias) if isinstance(models, dict) else None
    entry = entry if isinstance(entry, dict) else {}
    model = entry.get("model")
    name = family(model if isinstance(model, str) else alias)
    provider = providers.get(entry.get("provider")) if isinstance(providers, dict) else None
    if name is None and isinstance(provider, dict) and provider.get("type") == "kimi":
        host = urllib.parse.urlparse(str(provider.get("base_url") or "https://api.moonshot.cn")).hostname or ""
        if any(host == h or host.endswith("." + h) for h in MOONSHOT_HOSTS):
            name = "kimi"
    return name, alias


def packet_word(name):
    """The packet lane's word for a family (None stays None)."""
    if name is None:
        return None
    return PACKET_WORDS.get(name, name)


def main(argv):
    if len(argv) == 2 and argv[0] == "family":
        print(packet_word(family(argv[1])) or "")
        return 0
    if len(argv) in (2, 3) and argv[0] == "reviewer":
        print(packet_word(reviewer_family(argv[1], argv[2] if len(argv) == 3 else None)) or "")
        return 0
    if len(argv) == 2 and argv[0] == "kimi-config":
        try:
            import tomllib
            with open(argv[1], "rb") as fh:
                data = tomllib.load(fh)
            name, _ = kimi_config_family(data, os.environ)
        except FileNotFoundError:  # no config: Kimi Code's own default model
            name, _ = kimi_config_family({}, os.environ)
        except (ImportError, OSError, ValueError) as exc:  # tomllib errors are ValueErrors
            sys.stderr.write(f"reviewer_identity.py: cannot read the Kimi Code config: {exc}\n")
            return 2
        print(packet_word(name) or "")
        return 0
    sys.stderr.write("usage: reviewer_identity.py family VALUE | reviewer CLIENT [MODEL] | kimi-config PATH\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
