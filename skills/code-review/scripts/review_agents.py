"""The user's review agents for review_diff.py: their config and availability.

The config file is optional JSON (`config_path()`); it sets the host, the
order, and per agent the model, effort, family and whether the user must be
asked first. An agent that is not a built-in client names the Orca agent that
runs it. A setting that cannot be read as written is refused, never dropped.

The availability store remembers, per (host, agent, model), that an agent was
out of quota, not logged in, rate limited or had no such model, so the next
run does not start it just to fail again. Each failure in a row is remembered
longer (`WAITS`). It holds a reason word and times, never a provider's text.
It is a hint: when it cannot be read or written the run goes on without it.
Design: specs/review-agent-registry/plan.md.
"""
# Loaded by path and never registered in sys.modules, so no string annotations
# (and no `from __future__ import annotations`) in dataclasses here.
import contextlib
import json
import os
import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

HOSTS = ("local", "orca")
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")
WORD = re.compile(r"[!-~]+")  # an id reaches a command line: no space or control character
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
ORCA_AGENT = re.compile(r"[a-z0-9][a-z0-9_-]*")
AGENT_KEYS = {"orca_agent": str, "model": str, "effort": str, "family": str, "ask_first": bool}

# Seconds an agent is passed over after the first, second, ... such failure in a row.
WAITS = (300, 600, 900, 1800, 3600)
FORGET = 86400  # a failure this long after the last one is a first one again
# An HTTP status counts only where the text calls it one: 402 can be a duration.
STATUS = r"(?:status|http|code|error)\W{0,3}%d(?!\d)"
# The reason shown to the user; the first match names it. `.?` between two words
# also takes the `_` of an error code.
FAILURES = tuple((reason, re.compile(pattern, re.IGNORECASE)) for reason, pattern in (
    ("quota", r"insufficient.?(?:balance|credit|quota|funds)|balance is too low|payment.?required|usage.?limit|spending.?limit"
              r"|out of (?:credits|quota)|(?<!disk )quota(?!.(?:service|check|lookup)).{0,30}(?<!retries )(?:exceeded|exhausted|reached|used up)"
              r"|(?:exceeded|exhausted)(?: [\w'-]+){0,4}(?<! disk) quota(?!.(?:service|check|lookup))|"
              + STATUS % 402),
    ("model", r"(?:unknown|unsupported).?model(?!.(?:param|file|endpoint))|model_not_found"
              r"|invalid.?model(?![ _](?:response|output|reply|input|param|config|request|file|endpoint))"
              r"|model(?: id)?(?:\W{1,3}(?<![./~\\])(?!(?:service|server|provider|file|endpoint|param(?:eter)?s?(?:_\w+)?|request|response|input|output|config)[\s:]|[./~\\])(?P<id>\S{1,60}))? (?:is |was )?(?:not (?:found|available|supported)"
              r"|unavailable|does not exist)"),
    ("login", r"unauthori[sz]ed|not (?:logged in|signed in|authenticated)|logged out|(?:log|sign).?in.(?:required|prompt)"
              r"|please (?:log|sign) in|authentication.?(?:error|failed|required)|invalid.{0,5}api.?key|"
              + STATUS % 401),
    ("rate_limit", r"(?<![a-z])rate.?limit|too many requests|" + STATUS % 429),
))
REASONS = frozenset(reason for reason, _ in FAILURES)
# A match inside a file path the error quotes counts for nothing: a worker
# reading `docs/unauthorized.md` is not unauthorized. Only the words a match
# starts and ends in are read, each the run of letters, digits and `._-/\\~`
# around it (a `:` ends one, so `429:https://...` and `x.md:17-20` split), the
# matched part masked, so only the text around a match can show a file. Such
# a word is a file path when, without a trailing `.` or `~`, it ends in an
# extension (`.md`, `.MD`; a version such as `gpt-4.1` has none), starts like a
# path, or holds two separators. A domain or a qualified model id inside the
# match (`api.openai.com`, `publishers/x/models/y`) is read as part of the
# error; the model id a missing-model error names is a file only with an
# extension or a path start. `401/Unauthorized` stays an error. A quoted path
# with spaces, a file name holding a `:` and a path inside a quota phrase still
# count; the cost is one pass-over, and --ignore-cooldown. A disk quota is the
# local file system's, not a provider's.
# The start and the end of a long error are read, each on its own, so the cost
# stays bounded and no match joins the two.
CLASSIFY_CHARS = 4000
PATH_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-/\\~")
PATH_WORD = 300  # characters a path word is followed for, each way
EXTENSION = re.compile(r"\.(?:[a-z][a-z0-9]{0,9}|[A-Z][A-Z0-9]{0,9})$")
PATH_START = re.compile(r"(?:\.{0,2}[/\\]|~[/\\]|[A-Za-z]:[/\\])")

class ConfigError(ValueError):
    """The config file cannot be used as written."""


@dataclass
class Agent:
    orca_agent: Optional[str] = None
    model: Optional[str] = None
    effort: Optional[str] = None
    family: Optional[str] = None
    ask_first: bool = False


@dataclass
class Config:
    host: Optional[str] = None
    order: Optional[list] = None
    agents: dict = field(default_factory=dict)


def _xdg(env, variable: str, default: str) -> Path:
    """An XDG base directory; a relative value is ignored, as the spec says."""
    value = env.get(variable) or ""
    return Path(value) if os.path.isabs(value) else Path(env.get("HOME") or os.path.expanduser("~")) / default


def config_path(env=os.environ) -> Path:
    return _xdg(env, "XDG_CONFIG_HOME", ".config") / "ccl-skills" / "code-review.json"


def store_path(env=os.environ) -> Path:
    return _xdg(env, "XDG_STATE_HOME", ".local/state") / "ccl-skills" / "review-availability.sqlite3"


def _object(pairs: list) -> dict:
    """A JSON object; a repeated key is refused, since all but the last are lost."""
    keys = [key for key, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            raise ConfigError(f"has the key {key!r} twice in one object")
    return dict(pairs)


def load_config(path: Path, builtin, taken, families) -> Config:
    """The config at `path`, or an empty one when there is none. `builtin`
    names the clients with an adapter, `taken` the Orca agents that run them
    and `families` the known families."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        # A linked directory whose target is gone (a managed config being
        # replaced) loses its settings: absent would drop ask_first.
        for parent in path.parents:
            if os.path.islink(parent) and not parent.exists():
                raise ConfigError(f"lies under {parent}, a link to nothing") from None
        return Config()
    except OSError as exc:  # present or not, nobody can tell
        raise ConfigError(f"cannot be read: {exc.strerror}") from exc
    try:
        if not path.is_file():  # a link to nothing too: its settings are lost, not absent
            raise ConfigError("is not a regular file")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_object)
    except OSError as exc:
        raise ConfigError(f"cannot be read: {exc.strerror}") from exc
    except ConfigError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ConfigError(f"is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("must hold a JSON object")
    for key in data:
        if key not in ("host", "order", "agents"):
            raise ConfigError(f"has an unknown key {key!r}; known: agents, host, order")
    config = Config()
    agents = data.get("agents", {})
    if not isinstance(agents, dict):
        raise ConfigError("'agents' must be an object")
    for name, value in agents.items():
        config.agents[name] = _agent(name, value, builtin, taken, families)
    if "host" in data:
        if data["host"] not in HOSTS:
            raise ConfigError(f"'host' must be one of {', '.join(HOSTS)}")
        config.host = data["host"]
    if "order" in data:
        order = data["order"]
        if not isinstance(order, list) or not order or not all(isinstance(name, str) for name in order):
            raise ConfigError("'order' must be a non-empty list of names")
        for name in order:
            if name not in builtin and name not in config.agents:
                raise ConfigError(f"'order' names an unknown agent {name!r}")
            if order.count(name) > 1:
                raise ConfigError(f"'order' names {name!r} twice")
        config.order = order
    return config


def _agent(name: str, value, builtin, taken, families) -> Agent:
    where = f"agent {name!r}"
    if not NAME.fullmatch(name):
        raise ConfigError(f"{where}: a name is lower-case letters, digits, '-' and '_', at most 32")
    if not isinstance(value, dict):
        raise ConfigError(f"{where} must be an object")
    for key, item in value.items():
        if key not in AGENT_KEYS:
            raise ConfigError(f"{where} has an unknown key {key!r}; known: {', '.join(sorted(AGENT_KEYS))}")
        if not isinstance(item, AGENT_KEYS[key]) or item == "":
            raise ConfigError(f"{where}: {key!r} must be a "
                              + ("boolean" if AGENT_KEYS[key] is bool else "non-empty string"))
        if isinstance(item, str) and not WORD.fullmatch(item):
            raise ConfigError(f"{where}: {key!r} must hold no space or control character")
    agent = Agent(**value)
    if agent.orca_agent and not ORCA_AGENT.fullmatch(agent.orca_agent):  # another spelling could hide a built-in
        raise ConfigError(f"{where}: 'orca_agent' is lower-case letters, digits, '-' and '_'")
    if name in builtin and agent.orca_agent:
        raise ConfigError(f"{where} is built in and takes no 'orca_agent'; define an agent under another name")
    if name in builtin and agent.family:
        raise ConfigError(f"{where} is built in and takes no 'family'; its model tells it")
    if agent.orca_agent in taken:  # or the rules and the consent of that client could be walked around
        raise ConfigError(f"{where}: 'orca_agent' {agent.orca_agent!r} is the built-in "
                          f"{taken[agent.orca_agent]!r}; configure it under that name")
    if name not in builtin and not agent.orca_agent:
        raise ConfigError(f"{where} is not built in and needs 'orca_agent', the Orca agent that runs it")
    if agent.effort and (agent.effort not in EFFORTS or not agent.model):
        raise ConfigError(f"{where}: 'effort' needs a 'model' and is one of {', '.join(EFFORTS)}")
    if agent.effort and name == "opencode":
        raise ConfigError(f"{where}: Orca takes no 'effort' for OpenCode")
    if agent.family and agent.family not in families:
        raise ConfigError(f"{where}: unknown 'family' {agent.family!r}; known: {', '.join(sorted(families))}")
    return agent


def _file_path(word: str, separators: bool = True) -> bool:
    word = word.strip("\"'`[](){}<>:,;").rstrip(".~")
    return bool(EXTENSION.search(word) or PATH_START.match(word)
                or separators and len(re.findall(r"[/\\]", word)) >= 2)


def _word(text: str, at: int, span: tuple) -> str:
    """The path word around `text[at]`, the matched part masked: only the
    text around a match can show a file (`authentication.failed` is a code)."""
    begin, stop = at, at + 1
    while begin > max(0, at - PATH_WORD) and text[begin - 1] in PATH_CHARS:
        begin -= 1
    while stop < min(len(text), at + 1 + PATH_WORD) and text[stop] in PATH_CHARS:
        stop += 1
    left, right = max(begin, span[0]), min(stop, span[1])
    return text[begin:left] + "x" * (right - left) + text[right:stop]


def _in_file_path(text: str, match) -> bool:
    """Whether the match starts or ends in a file path, or names a model file."""
    start, end = match.span()
    if _file_path(_word(text, start, (start, end))) or _file_path(_word(text, end - 1, (start, end))):
        return True
    model = match.groupdict().get("id")
    return bool(model) and _file_path(model, separators=False)


def classify(text: str) -> Optional[str]:
    """The kind of unavailability a provider's or Orca's error names, or None."""
    text = text or ""
    windows = [text] if len(text) <= 2 * CLASSIFY_CHARS else [text[:CLASSIFY_CHARS], text[-CLASSIFY_CHARS:]]
    for reason, pattern in FAILURES:
        for window in windows:
            if any(not _in_file_path(window, m) for m in pattern.finditer(window)):
                return reason
    return None


class Availability:
    """Agents known to be unavailable. Never raises; trouble goes to `warn`."""

    def __init__(self, path: Path, warn):
        self.path, self.warn = path, warn

    def _open(self, work, write: bool = False):
        """What `work(db)` returns, or None when the store is absent or unusable."""
        try:
            if self.path.is_symlink():  # it could name a database of another program
                raise OSError("a link, not the store itself")
            if self.path.exists() and not self.path.is_file():
                raise OSError("not a regular file")
            if write:
                self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                # Created private before SQLite opens it, so it is never readable by others.
                os.close(os.open(self.path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600))
            elif not self.path.exists():
                return None
            address = self.path.absolute().as_uri() + ("" if write else "?mode=ro")
            with contextlib.closing(sqlite3.connect(address, uri=True, timeout=5)) as db, db:
                if write:
                    db.execute("CREATE TABLE IF NOT EXISTS unavailable (host TEXT, agent TEXT, model TEXT, "
                               "reason TEXT NOT NULL, failed_at REAL NOT NULL, wait INTEGER NOT NULL, "
                               "PRIMARY KEY (host, agent, model))")
                    db.execute("BEGIN IMMEDIATE")
                return work(db)
        except (OSError, ValueError, sqlite3.Error) as exc:  # ValueError: a key no text encoding takes
            self.warn(f"availability store {self.path} not used: {exc}")
            return None

    @staticmethod
    def _row(db, key: tuple):
        """(reason, failed_at, wait), or None for a row this module would not have written."""
        row = db.execute("SELECT reason, failed_at, wait FROM unavailable "
                         "WHERE host = ? AND agent = ? AND model = ?", key).fetchone()
        sound = row and row[0] in REASONS and isinstance(row[1], (int, float)) and row[2] in WAITS
        return row if sound else None

    def blocked(self, key: tuple, now: Optional[float] = None):
        """(reason, retry_at) while the agent is passed over, else None. `key`
        is (host, agent, model). A row ahead of the clock is no reason."""
        at = time.time() if now is None else now
        row = self._open(lambda db: self._row(db, key))
        return (row[0], row[1] + row[2]) if row and 0 <= at - row[1] < row[2] else None

    def record(self, key: tuple, reason: str, now: Optional[float] = None) -> None:
        """The agent failed. A failure within the wait (a review run beside it,
        --ignore-cooldown) is the same outage: the wait restarts and does not grow."""
        def write(db):
            # Read while the store is held, so parallel failures are in order.
            at = time.time() if now is None else now
            row, wait = self._row(db, key), WAITS[0]
            if row and 0 <= at - row[1] < FORGET:
                step = WAITS.index(row[2]) + (at - row[1] >= row[2])
                wait = WAITS[min(step, len(WAITS) - 1)]
            db.execute("INSERT OR REPLACE INTO unavailable VALUES (?, ?, ?, ?, ?, ?)", (*key, reason, at, wait))
        self._open(write, write=True)

    def clear(self, key: tuple, started: float) -> None:
        """The agent answered a review begun at `started`; a failure seen since stays,
        one ahead of the clock does not. A wait that is over counts too, or the next failure would wait longer."""
        if self._open(lambda db: self._row(db, key)):
            self._open(lambda db: db.execute(
                "DELETE FROM unavailable WHERE host = ? AND agent = ? AND model = ? "
                "AND (failed_at <= ? OR failed_at > ?)", (*key, started, time.time())), write=True)
