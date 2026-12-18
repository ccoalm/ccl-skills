#!/usr/bin/env python3
"""Tests for reviewer_identity.py, the one table of reviewer model families.

The module is loaded by path and compiled here, as its callers load it, so no
bytecode is written next to it. The command-line cases run it the way the
shell wrappers do.
"""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).resolve().parent
PATH = HERE / "reviewer_identity.py"


def load():
    module = ModuleType("ccl_reviewer_identity")
    module.__file__ = str(PATH)
    exec(compile(PATH.read_bytes(), str(PATH), "exec", dont_inherit=True), module.__dict__)
    return module


def cli(*args):
    # The caller's own model overrides must not change what these cases read.
    env = {k: v for k, v in os.environ.items() if k != "KIMI_MODEL_NAME" and not k.startswith("ANTHROPIC_")}
    proc = subprocess.run([sys.executable, "-I", str(PATH), *args], capture_output=True, text=True,
                          timeout=30, check=False, env=env)
    return proc.returncode, proc.stdout.strip(), proc.stderr


class Family(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ident = load()

    def test_rows_where_the_two_runners_disagreed(self):
        # plan.md, "Reviewer identity": one answer per row for every caller.
        rows = {
            "gpt": "codex", "chatgpt": "codex", "antigravity": "gemini",
            "mistral": "mistral", "qwen": "qwen", "glm": "glm",
            "openai": "codex", "moonshot": "kimi", "codex": "codex", "kimi": "kimi",
            "openai/claude-opus": "claude",
        }
        for value, want in rows.items():
            with self.subTest(value=value):
                self.assertEqual(self.ident.family(value), want)

    def test_provider_part_never_decides(self):
        self.assertEqual(self.ident.family("openai/claude-x"), "claude")
        self.assertEqual(self.ident.family("anthropic/gpt-5"), "codex")
        self.assertEqual(self.ident.family("openrouter/anthropic/claude-sonnet-4"), "claude")
        self.assertIsNone(self.ident.family("openai/house-model"))

    def test_model_ids(self):
        rows = {
            "gpt-5.5": "codex", "o3": "codex", "o4-mini": "codex", "claude-opus-4-1": "claude",
            "opus": "claude", "sonnet": "claude", "haiku": "claude", "kimi-k2": "kimi",
            "deepseek-chat": "deepseek", "gemini-3-pro": "gemini", "qwen3:32b": "qwen",
            "glm-4.6": "glm", "grok-4": "grok", "mistral-large": "mistral",
            "Claude-Test": "claude", "chatgpt-4o-latest": "codex", "gpt-oss-120b": "codex",
            # A family word counts only where a word starts: `octopus` names no `opus`.
            "octopus-gpt-5": "codex", "kimi-k2": "kimi",
            "ministral-14b-2512": "mistral", "codestral-latest": "mistral",
            # The GPT-J exclusion is a model name, not any `gpt-j...` prefix.
            "mistral-large-gpt-judge": "mistral",
        }
        for value, want in rows.items():
            with self.subTest(value=value):
                self.assertEqual(self.ident.family(value), want)

    def test_unknown_is_refused(self):
        for value in ("", "  ", None, 3, "other", "opencode", "m-test", "house-1", "llama-3", "o", "oracle",
                      "octopus-v2", "megaglm", "togethercomputer/GPT-JT-6B-v1", "gpt-j-6b", "gpt-neox-20b",
                      "gpt-neo-2.7b"):
            with self.subTest(value=value):
                self.assertIsNone(self.ident.family(value))

    def test_every_answer_is_a_listed_family(self):
        words = list(self.ident.FAMILIES) + list(self.ident.ALIASES)
        for value in words:
            with self.subTest(value=value):
                self.assertIn(self.ident.family(value), self.ident.FAMILIES)

    def test_reviewer_family_prefers_the_model(self):
        rf = self.ident.reviewer_family
        self.assertEqual(rf("codex", None), "codex")
        self.assertEqual(rf("codex", ""), "codex")
        self.assertEqual(rf("codex", "claude-opus-4"), "claude")
        self.assertIsNone(rf("codex", "house-model"))
        self.assertEqual(rf("claude", None), "claude")
        self.assertEqual(rf("claude", "kimi-k2"), "kimi")
        # dsh is made for DeepSeek models: a model not known as one is refused.
        for model in (None, "", "deepseek-v4"):
            self.assertEqual(rf("dsh", model), "deepseek")
        for model in ("qwen3", "house-model"):
            self.assertIsNone(rf("dsh", model))
        # A client that can run any model has no family of its own.
        for client in ("opencode", "kimi", "gemini", "grok", "other"):
            with self.subTest(client=client):
                self.assertIsNone(rf(client, None))

    def test_packet_words(self):
        pw = self.ident.packet_word
        self.assertEqual(pw("codex"), "openai")
        self.assertEqual(pw("kimi"), "moonshot")
        self.assertEqual(pw("claude"), "claude")
        self.assertEqual(pw("qwen"), "qwen")
        self.assertIsNone(pw(None))
        # A packet word names the same family again.
        for fam in self.ident.FAMILIES:
            with self.subTest(family=fam):
                self.assertEqual(self.ident.family(pw(fam)), fam)


class ClaudeEnvironment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ident = load()

    def test_model_and_alias_overrides(self):
        cef = self.ident.claude_env_family
        self.assertEqual(cef({}), ("claude", None))
        self.assertEqual(cef({"ANTHROPIC_MODEL": "best"}), ("claude", "best"))
        self.assertEqual(cef({"ANTHROPIC_MODEL": "opus[1m]"}), ("claude", "opus[1m]"))
        self.assertEqual(cef({"ANTHROPIC_MODEL": "kimi-k2"}), ("kimi", "kimi-k2"))
        self.assertEqual(cef({"ANTHROPIC_MODEL": "house"}), (None, "house"))
        # An alias, or the default, can resolve to another family's model.
        self.assertIsNone(cef({"ANTHROPIC_MODEL": "sonnet", "ANTHROPIC_DEFAULT_SONNET_MODEL": "gpt-5"})[0])
        self.assertIsNone(cef({"ANTHROPIC_DEFAULT_OPUS_MODEL": "glm-4.6"})[0])
        self.assertEqual(cef({"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-4-1"})[0], "claude")
        # Any override variable of that shape counts, including the default's.
        self.assertIsNone(cef({"ANTHROPIC_MODEL": "default", "ANTHROPIC_DEFAULT_MODEL": "gpt-5"})[0])
        self.assertIsNone(cef({"ANTHROPIC_SMALL_FAST_MODEL": "gpt-5-mini"})[0])
        # Only Claude's `[1m]` suffix keeps an alias an alias; another literal id is a model id.
        self.assertEqual(cef({"ANTHROPIC_MODEL": "sonnet[1m]"})[0], "claude")
        self.assertIsNone(cef({"ANTHROPIC_MODEL": "best[preview]"})[0])
        # A full model id is what runs; alias overrides do not change it.
        self.assertEqual(cef({"ANTHROPIC_MODEL": "claude-opus-4", "ANTHROPIC_DEFAULT_OPUS_MODEL": "gpt-5"})[0],
                         "claude")


class KimiConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ident = load()

    def test_alias_selects_the_model(self):
        kcf = self.ident.kimi_config_family
        self.assertEqual(kcf({}), ("kimi", None))
        self.assertEqual(kcf({"default_model": "r", "models": {"r": {"model": "claude-opus-4"}}})[0], "claude")
        self.assertEqual(kcf({"default_model": "kimi-code/kimi-for-coding"})[0], "kimi")
        # An unnamed id is Kimi only on Moonshot's own endpoint.
        own = {"default_model": "r", "models": {"r": {"model": "k9", "provider": "p"}},
               "providers": {"p": {"type": "kimi", "base_url": "https://api.moonshot.cn/v1"}}}
        self.assertEqual(kcf(own)[0], "kimi")
        own["providers"]["p"]["base_url"] = "https://gateway.invalid/v1"
        self.assertIsNone(kcf(own)[0])
        with self.assertRaises(ValueError):
            kcf({"default_model": 1})
        # KIMI_MODEL_NAME may be applied, read as an alias or dropped by Kimi
        # Code, so the family is unknown whatever it names.
        kimi = {"default_model": "kimi-code/kimi-for-coding"}
        self.assertIsNone(kcf(kimi, {"KIMI_MODEL_NAME": "claude-opus-4"})[0])
        self.assertIsNone(kcf(kimi, {"KIMI_MODEL_NAME": "kimi-k2"})[0])
        self.assertEqual(kcf(kimi, {"KIMI_MODEL_NAME": "  "})[0], "kimi")

    def test_command_line(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "config.toml")
            path.write_text('default_model = "r"\n[models.r]\nmodel = "claude-opus-4"\n')
            self.assertEqual(cli("kimi-config", str(path)), (0, "claude", ""))
            path.write_text("default_model\n")
            self.assertEqual(cli("kimi-config", str(path))[0], 2)
        self.assertEqual(cli("kimi-config", ""), (0, "moonshot", ""))


class CommandLine(unittest.TestCase):
    def test_family_prints_the_packet_word(self):
        self.assertEqual(cli("family", "GPT"), (0, "openai", ""))
        self.assertEqual(cli("family", "openai/claude-x"), (0, "claude", ""))

    def test_unknown_prints_nothing(self):
        self.assertEqual(cli("family", "opencode"), (0, "", ""))

    def test_reviewer_prefers_its_model_over_the_default(self):
        self.assertEqual(cli("reviewer", "codex", "")[1], "openai")
        self.assertEqual(cli("reviewer", "codex", "claude-opus-4")[1], "claude")
        self.assertEqual(cli("reviewer", "codex")[1], "openai")
        self.assertEqual(cli("reviewer", "codex", "house-model")[1], "")

    def test_bad_usage_exits_2(self):
        self.assertEqual(cli()[0], 2)
        self.assertEqual(cli("nonsense", "x")[0], 2)

    def test_no_bytecode_written(self):
        load()
        cli("family", "claude")
        self.assertEqual(list(HERE.glob("__pycache__/reviewer_identity*")), [])


if __name__ == "__main__":
    unittest.main()
