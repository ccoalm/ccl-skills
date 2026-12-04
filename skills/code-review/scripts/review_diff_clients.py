"""Reviewer clients for review_diff.py: one adapter per CLI.

A reviewer's family is that of its model (reviewer_identity.py): the model
in one read of the client's config, which is also the config it launches with,
or for Codex and Claude with no model configured, their own default model's
family. Each of those runs is one read-only review under a
private home built from an allowlisted part of the user's config and deleted
afterwards. An answer comes back only from a process that exited by itself;
judging it is the runner's job.

Gemini (the Antigravity CLI) and Grok are driven over the Agent Client
Protocol (review_diff_acp.py). They load their user's own configuration, so
they run in a scratch copy of the candidate instead, and the family is that of
the model the session reports, checked before the prompt is sent.
"""
# Loaded by path and never registered in sys.modules, so no string annotations
# (and no `from __future__ import annotations`) in dataclasses here.
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import importlib.util
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Optional


def _load_sibling(name: str):
    """Load a module that ships next to this file, by path (see review_diff.py)."""
    spec = importlib.util.spec_from_file_location(name, str(Path(__file__).resolve().parent / f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acp = _load_sibling("review_diff_acp")

CLIENT_ORDER = ("codex", "claude", "opencode", "kimi", "gemini", "grok")
# A client whose family is that of the model its session reports at run time.
RUNTIME_FAMILY = "runtime"
COPY_LIMIT = 512 * 1024 * 1024  # bytes of candidate files copied for an ACP reviewer
INTERRUPT_CODES = {130, 137, 143}
# Top-level config keys carried into a reviewer's private home, plus the tables
# that define the models they select. An allowlist on purpose: anything else
# (MCP servers, hooks, plugins, skills, tool settings) stays out.
CODEX_KEYS = ("model", "model_reasoning_effort", "model_provider", "model_verbosity")
KIMI_KEYS = ("default_model", "default_effort", "default_thinking", "model", "provider", "protocol",
             "base_url", "api_key", "max_context_size", "max_input_size", "max_output_size")
KIMI_TABLES = ("models", "providers", "thinking")
KIMI_LINKS = ("credentials", "oauth", "device_id", "region")  # links, so a token refresh persists
READ_TOOLS = ("Read", "Grep", "Glob")


def _load_by_path(path: Path, name: str, required: tuple) -> ModuleType:
    """Load a helper next to this file by path, never via sys.path, and write no bytecode."""
    if not path.is_file():  # missing, or a FIFO/device that would block the read
        raise ImportError(f"{path} is not a regular file")
    module = ModuleType(name)
    module.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), module.__dict__)
    missing = [attr for attr in required if not hasattr(module, attr)]
    if missing:
        raise ImportError(f"{path} does not define {', '.join(missing)}")
    return module


_GIT_ENV = _load_by_path(Path(__file__).resolve().parent / "git_env.py", "ccl_git_env", ("scrub_git_env",))
# The one table of reviewer model families, shared with review_gate.py.
identity = _load_by_path(Path(__file__).resolve().parent / "reviewer_identity.py", "ccl_reviewer_identity",
                         ("FAMILIES", "family", "reviewer_family", "claude_env_family", "kimi_config_family"))


def git_environment(base_env: Optional[dict] = None) -> dict:
    """Return an environment with inherited Git repository/config routing stripped."""
    return _GIT_ENV.scrub_git_env(base_env)


class Interrupted(Exception):
    """The runner was told to stop; the reviewer in flight is killed."""


_cleanup = {"depth": 0, "pending": False}


def interrupt() -> None:
    """What the runner's SIGINT/SIGTERM handler does: stop now, or, inside
    cleanup, once the cleanup is done, so a second signal cannot leave a
    worker, pane or scratch copy behind."""
    if _cleanup["depth"]:
        _cleanup["pending"] = True
        return
    raise Interrupted()


@contextmanager
def shielded():
    """Defer interrupts until the enclosed cleanup has run."""
    _cleanup["depth"] += 1
    try:
        yield
    finally:
        _cleanup["depth"] -= 1
        if not _cleanup["depth"] and _cleanup["pending"]:
            _cleanup["pending"] = False
            raise Interrupted()


@dataclass
class Run:
    """One reviewer process. A timed-out or interrupted run carries no answer.

    outcome: ran, timeout, interrupted, missing (it could not start), or
    ineligible (the model it reported at run time may not review; `reason`
    says why). `family` is set when it is known only at run time.

    `completed` says the turn ended in the client's own success event and
    `read_diff` that the reads in it returned the whole saved diff; an answer
    counts only with both. `read_diff` is None where the host cannot see the
    turn (an Orca worker), which the result records as a non-formal host."""
    outcome: str
    returncode: Optional[int] = None
    answer: str = ""
    stderr: str = ""
    reason: str = ""
    family: str = ""
    completed: bool = False
    read_diff: Optional[bool] = False
    coverage: str = ""  # how much of the diff the reads returned, for the private diagnostics


@dataclass
class Context:
    """What one attempt knows besides its prompt."""
    implementer: str
    mode: str = "review"
    transcript: Optional[str] = None  # live transcript path, for clients that stream
    diff_file: str = ""  # the saved diff this attempt's reviewer must read


class Client:
    """One reviewer CLI.

    snapshot() returns (family, model, snapshot), family None when unknown and
    RUNTIME_FAMILY when the session decides it. run() launches with that
    snapshot, records the model (and provider) in `meta` as soon as it knows
    them, and raises OSError or CalledProcessError when the private home cannot
    be built. A client with `copy` set runs in a scratch copy of the candidate,
    which the runner builds and passes as `cwd`; one with `live` set writes the
    context's transcript."""
    name = ""
    binary = ""  # the executable, when it differs from the name
    copy = False
    live = False

    def snapshot(self):
        return self.name, None, None

    def run(self, snapshot, prompt: str, cwd: str, diff_dir: str, timeout: int, meta: dict,
            context: Optional[Context] = None) -> Run:
        raise NotImplementedError


@dataclass
class Reviewer:
    """An installed client of another family, with the config read that judged it."""
    client: Client
    family: str
    model: Optional[str]
    snapshot: object


def local_host(name: str):
    """Offer the installed CLI for `name`: (client, None), or (None, why not)."""
    client = CLIENTS[name]
    if not shutil.which(client.binary or name):
        return None, "not_installed"
    return client, None


def select_reviewers(order: str, implementer: str, host=None):
    """Return (reviewers, skipped) for the clients named in `order`, in that order.

    `host(name)` offers the client that runs `name` where the review runs, or
    says why it cannot (local_host by default; review_diff_orca.host for Orca).
    Every host's client is classified here, from its snapshot, by the same
    rule. An implementer of unknown family gets no reviewer."""
    offer = host or local_host
    reviewers, skipped = [], []
    if implementer not in identity.FAMILIES:
        return reviewers, skipped
    for name in (s.strip() for s in order.split(",")):
        if name not in CLIENTS:
            continue
        client, reason = offer(name)
        if client is None:
            skipped.append({"client": name, "reason": reason})
            continue
        try:
            family, model, snapshot = client.snapshot()
        except (OSError, ValueError):
            skipped.append({"client": name, "reason": "config_unreadable"})
            continue
        if family is None:
            skipped.append({"client": name, "reason": "reviewer_family_unknown", "model": model or ""})
        elif family == implementer:
            skipped.append({"client": name, "reason": "same_family", "model": model or ""})
        else:
            reviewers.append(Reviewer(client, family, model, snapshot))
    return reviewers, skipped


class Codex(Client):
    name = "codex"

    def snapshot(self):
        source = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        kept, top = codex_snapshot(source)
        model, provider = codex_model(kept, top), top.get("model_provider")
        return identity.reviewer_family(self.name, model), model, (source, kept, model, provider)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        source, kept, model, provider = snapshot
        meta.update(model=model or "", provider=provider or "openai")
        home = private_codex_home(source, kept)
        answer = os.path.join(home, "answer.txt")
        env = git_environment()
        env["CODEX_HOME"] = home
        # project_doc_max_bytes=0: the candidate's AGENTS.md is material to
        # review, never loaded as the reviewer's own instructions.
        cmd = ["codex", "exec", "--json", "-c", "project_doc_max_bytes=0", "-C", cwd, "-s", "read-only",
               "--ephemeral", "-o", answer, "-"]
        try:
            run = run_child(cmd, prompt, cwd, env, timeout)
            run.completed, seen = codex_turn(run.answer, (context or Context("")).diff_file)
            run.read_diff, run.coverage = seen.complete(), seen.summary()
            run.answer = ""  # the answer is the -o file, never stdout
            if run.outcome == "ran" and os.path.exists(answer):
                run.answer = Path(answer).read_text(encoding="utf-8", errors="replace")
        finally:
            shutil.rmtree(home, ignore_errors=True)
        return run


class Claude(Client):
    name = "claude"

    def snapshot(self):
        # With no setting sources, ANTHROPIC_MODEL (and the variables an alias
        # resolves through) is where a model is chosen; without it Claude runs
        # its own default model.
        family, model = identity.claude_env_family(os.environ)
        return family, model, model

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        # No shell at all: git itself can write files (`git diff --output=...`), so
        # Claude gets only read tools and reads the diff the runner saved for it.
        cmd = ["claude", "-p", "--tools", *READ_TOOLS, "--add-dir", diff_dir,
               "--permission-mode", "dontAsk", "--setting-sources", "", "--strict-mcp-config",
               "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
        if snapshot:  # launch with the model that was judged, not a later read
            cmd += ["--model", snapshot]
            meta.update(model=snapshot)
        run = run_child(cmd, prompt, cwd, git_environment(), timeout)
        run.completed, seen, run.answer = claude_turn(run.answer, (context or Context("")).diff_file, cwd)
        run.read_diff, run.coverage = seen.complete(), seen.summary()
        return run


class OpenCode(Client):
    name = "opencode"

    def snapshot(self):
        model, providers = opencode_config()
        return identity.family(model), model, (model, providers)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        model, providers = snapshot
        meta.update(model=model or "")
        root = private_opencode_root(model, providers, [cwd, diff_dir])
        project = os.path.join(root, "project")
        env = git_environment()
        for name in ("OPENCODE_CONFIG", "OPENCODE_CONFIG_DIR", "OPENCODE_CONFIG_CONTENT", "OPENCODE_PERMISSION"):
            env.pop(name, None)
        env.update(XDG_CONFIG_HOME=os.path.join(root, "config"), XDG_DATA_HOME=os.path.join(root, "data"),
                   XDG_STATE_HOME=os.path.join(root, "state"), OPENCODE_DISABLE_PROJECT_CONFIG="1",
                   OPENCODE_DISABLE_DEFAULT_PLUGINS="1", OPENCODE_DISABLE_CLAUDE_CODE="1",
                   OPENCODE_DISABLE_AUTOUPDATE="1", OPENCODE_DISABLE_SHARE="1", OPENCODE_PURE="1")
        cmd = ["opencode", "run", "--dir", project, "--agent", "ccl-review", "-m", model,
               "--format", "json", "--", prompt]
        try:
            run = run_child(cmd, "", project, env, timeout)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        # OpenCode resolves a relative path from its own project directory.
        run.completed, seen, run.answer = opencode_turn(run.answer, (context or Context("")).diff_file, project)
        run.read_diff, run.coverage = seen.complete(), seen.summary()
        return run


class Kimi(Client):
    name = "kimi"

    def snapshot(self):
        family, alias, kept = kimi_snapshot(kimi_source())
        return family, alias, (alias, kept)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        model, kept = snapshot
        home = private_kimi_home(kimi_source(), kept)
        meta.update(model=model or "")
        env = git_environment()
        env.pop("KIMI_CODE_TRUST_WORKSPACE", None)  # an untrusted workspace loads no project MCP or config
        env.update(KIMI_CODE_HOME=home, KIMI_CODE_WATCH="0", KIMI_DISABLE_TELEMETRY="1",
                   KIMI_CODE_NO_AUTO_UPDATE="1", KIMI_CLI_NO_AUTO_UPDATE="1")
        cmd = ["kimi", "--skills-dir", os.path.join(home, "no-skills"), "--add-dir", diff_dir]
        cmd += ["-m", model] if model else []
        cmd += ["-p", prompt, "--output-format", "stream-json"]
        try:
            run = run_child(cmd, "", cwd, env, timeout)
        finally:
            shutil.rmtree(home, ignore_errors=True)
        run.completed, seen = kimi_turn(run.answer, (context or Context("")).diff_file, cwd)
        run.read_diff, run.coverage = seen.complete(), seen.summary()
        run.answer = final_message(run.answer)
        return run


class AcpClient(Client):
    """A reviewer driven over the Agent Client Protocol, in a scratch copy."""
    args = ()
    session_mode = None
    copy = True
    live = True

    def snapshot(self):
        return RUNTIME_FAMILY, None, None

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        found = {}

        def accept(model):
            meta.update(model=model)
            found["family"] = family = identity.family(model)
            if family is None:
                return "reviewer_family_unknown"
            return "same_family" if family == context.implementer else None

        env = git_environment()
        env["PWD"] = cwd  # the copy; Popen changes directory without telling the agent
        env.pop("OLDPWD", None)
        out = acp.run([self.binary, *self.args], prompt, cwd, env, timeout,
                      context.transcript, accept, self.session_mode, shielded)
        outcome, code = out.outcome, out.returncode
        if outcome == "ran" and code is not None and (code in INTERRUPT_CODES or code < 0):
            outcome = "interrupted"  # as for the other clients: a signal ends the run
        # acp.run returns exit 0 only for a turn that ended with end_turn.
        seen = Coverage(context.diff_file)
        for call in out.reads:
            if any(names_file(path, context.diff_file, cwd) for path in call["paths"]):
                seen.add(call["output"])
        read = seen.complete()
        return Run(outcome, code, out.answer, out.stderr, out.reason, found.get("family") or "",
                   completed=outcome == "ran" and code == 0, read_diff=read, coverage=seen.summary())


class Gemini(AcpClient):
    # Antigravity offers Gemini and other families; the session's model decides.
    name, binary = "gemini", "agy"
    args = ("acp", "--sandbox")  # shell commands restricted
    session_mode = "plan"  # a mitigation only: edits in other modes need no permission


class Grok(AcpClient):
    name, binary = "grok", "grok"
    # The command-line permission mode outranks the user's config (which may
    # auto-approve), so every write asks and is refused; the read-only sandbox
    # blocks writes outside Grok's own home and temp dirs.
    args = ("--sandbox", "read-only", "--permission-mode", "dontAsk", "agent", "--no-leader", "stdio")


# What each CLI's event stream says about the answering turn.

# The prefixes read and search tools put before a line they return:
# `12<tab>`, `12: `, `12| `, `12→` and `Line 12: `; a search also prefixes the
# file's own name, `change.diff:12:` (`change.diff-12-` for context).
NUMBERED = re.compile(r"^\s*(?:Line\s+)?\d+(?:\t|→|:|\|)")
MISSING_SHOWN = 5  # missing diff lines named in the private diagnostics
CODEX_PAGE = 32 * 1024  # bytes of one Codex command's output that count as read


def _events(stream: str):
    """The JSON objects of a JSON-lines stream; a line that is not JSON is skipped
    here, since the success event the caller requires cannot follow a cut. Lines
    end at a newline only: a JSON string may hold U+2028 and similar breaks."""
    for line in stream.split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def _key(line: str) -> str:
    """A line as compared: exact, but for the carriage return of a CRLF line.
    Whitespace stays: two lines that differ only in it are two lines."""
    return line[:-1] if line.endswith("\r") else line


class Coverage:
    """Which lines of the saved diff the reads of a turn returned.

    A read counts by the diff text in its output, so a `stat` of the file or
    an error message counts for nothing, and the turn read the diff only when
    every distinct line came back whole, across as many pages as it took. A
    line the tool cut is not a line read, so a client that cuts long lines
    cannot review a diff that has one. Read tools number the lines they
    return, so a line matches with or without that prefix; a line that is not
    UTF-8 also matches as Latin-1."""

    def __init__(self, diff_file: str):
        self.wanted = {}  # the forms a diff line may come back as -> the line
        for raw in _regular_bytes(diff_file).split(b"\n"):
            forms = frozenset({_key(raw.decode("utf-8", "replace")), _key(raw.decode("latin-1"))} - {""})
            if forms:
                self.wanted.setdefault(forms, raw.decode("utf-8", "replace"))
        self.seen = set()
        name = re.escape(os.path.basename(diff_file or "")) or "$^"
        self.located = re.compile(rf"^(?:.*/)?{name}[:-]\d+[:-]")

    def add(self, output) -> None:
        if not isinstance(output, str):
            return
        for line in output.split("\n"):
            numbered = NUMBERED.sub("", line, count=1)
            # After `12: ` the space may be the tool's or the line's own (a
            # context line from `grep -n`), so both readings are taken.
            for form in (line, numbered, numbered[1:] if numbered.startswith(" ") else numbered,
                         self.located.sub("", line, count=1)):
                self.seen.add(_key(form))
                if "\\r" in form:  # a carriage return shown as the two characters \r
                    self.seen.add(_key(form.replace("\\r", "\r")))

    def missing(self) -> list:
        return [line for forms, line in self.wanted.items() if not forms & self.seen]

    def complete(self) -> bool:
        return bool(self.wanted) and not self.missing()

    def summary(self) -> str:
        """For the private diagnostics: how much of the diff came back."""
        missing = self.missing()
        text = f"read coverage: {len(self.wanted) - len(missing)} of {len(self.wanted)} distinct diff lines returned"
        return "\n".join([text] + [f"  missing: {line[:120]}" for line in missing[:MISSING_SHOWN]])


def _regular_bytes(path: str) -> bytes:
    """The bytes of a regular file, never blocking on a FIFO or following a link."""
    if not path:
        return b""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except OSError:
        return b""
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return b""
        with os.fdopen(fd, "rb", closefd=False) as fh:
            return fh.read()
    except OSError:
        return b""
    finally:
        os.close(fd)


def _text(content) -> str:
    """The text of a tool result: a string, or a list of text parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part["text"] for part in content
                         if isinstance(part, dict) and isinstance(part.get("text"), str))
    return ""


def names_file(value, diff_file: str, cwd: str) -> bool:
    """Whether a path a reviewer read is the saved diff."""
    if not diff_file or not isinstance(value, str) or not value:
        return False
    path = value if os.path.isabs(value) else os.path.join(cwd, value)
    try:
        return os.path.realpath(path) == os.path.realpath(diff_file)
    except (OSError, ValueError):
        return False


def mentions_file(text, diff_file: str) -> bool:
    """Whether a shell command names the saved diff by its full path."""
    if not diff_file or not isinstance(text, str):
        return False
    return any(form in text for form in {diff_file, os.path.realpath(diff_file)})


def codex_turn(stream: str, diff_file: str):
    """(completed, read_diff) from `codex exec --json`: the last turn event must
    be `turn.completed` (a top-level `error` is a retried stream failure), and
    commands that name the diff and exited 0 must have printed all of it."""
    completed, seen = False, Coverage(diff_file)
    for event in _events(stream):
        kind = event.get("type")
        if kind in ("turn.completed", "turn.failed"):
            completed = kind == "turn.completed"
        elif kind == "item.completed":
            item = event.get("item") if isinstance(event.get("item"), dict) else {}
            output = item.get("aggregated_output")
            # Codex may show the model only part of a long output, so only a
            # page it shows whole counts; the prompt asks for pages.
            if (item.get("type") == "command_execution" and item.get("exit_code") == 0
                    and mentions_file(item.get("command"), diff_file)
                    and isinstance(output, str)
                    and len(output.encode("utf-8", "surrogatepass")) <= CODEX_PAGE):
                seen.add(output)
    return completed, seen


def claude_turn(stream: str, diff_file: str, cwd: str):
    """(completed, read_diff, answer) from Claude Code's stream-json: a `result`
    event of subtype `success` without `is_error`, and Read or Grep calls on the
    diff whose results returned all of it. The answer is that result's text,
    else what the assistant said, so a finding in a cut turn stays visible."""
    completed, answer, said, calls, seen = False, None, [], set(), Coverage(diff_file)
    for event in _events(stream):
        kind = event.get("type")
        message = event.get("message") if isinstance(event.get("message"), dict) else {}
        content = message.get("content") if isinstance(message.get("content"), list) else []
        if kind == "assistant":
            for part in content:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "text" and isinstance(part.get("text"), str):
                    said.append(part["text"])
                elif (part.get("type") == "tool_use" and part.get("name") in ("Read", "Grep")
                        and isinstance(part.get("input"), dict)):
                    target = part["input"].get("file_path") or part["input"].get("path")
                    if names_file(target, diff_file, cwd):
                        calls.add(part.get("id"))
        elif kind == "user":
            for part in content:
                if (isinstance(part, dict) and part.get("type") == "tool_result"
                        and part.get("tool_use_id") in calls and not part.get("is_error")):
                    seen.add(_text(part.get("content")))
        elif kind == "result":
            # A stop reason other than end_turn (max_tokens) cut the answer short.
            completed = (event.get("subtype") == "success" and event.get("is_error") is False
                         and event.get("stop_reason", "end_turn") == "end_turn")
            answer = event.get("result") if isinstance(event.get("result"), str) else ""
    return completed, seen, answer if answer is not None else "\n".join(said)


def opencode_turn(stream: str, diff_file: str, cwd: str):
    """(completed, read_diff, answer) from `opencode run --format json`: the last
    step must itself finish with reason `stop`, and completed read or grep tool
    parts on the diff must have returned all of it. The answer is the text of
    the last step; when the turn did not finish it is the text of every step,
    so a finding said before the cut still ends the run."""
    last_reason, seen, step_text, said = None, Coverage(diff_file), [], []
    for event in _events(stream):
        part = event.get("part") if isinstance(event.get("part"), dict) else {}
        kind = event.get("type")
        if kind == "step_start":
            if step_text:
                said.append("".join(step_text))
            step_text, last_reason = [], None  # a step without its own finish did not finish
        elif kind == "text" and isinstance(part.get("text"), str):
            step_text.append(part["text"])
        elif kind == "tool_use" and part.get("tool") in ("read", "grep"):
            state = part.get("state") if isinstance(part.get("state"), dict) else {}
            given = state.get("input") if isinstance(state.get("input"), dict) else {}
            if state.get("status") == "completed" and names_file(
                    given.get("filePath") or given.get("path"), diff_file, cwd):
                seen.add(state.get("output"))
        elif kind == "step_finish":
            last_reason = part.get("reason")
        elif kind == "error":
            last_reason = "error"
    completed = last_reason == "stop"
    # Steps are joined on a new line, so a finding that opens a step still
    # opens a line for the finding guard.
    return completed, seen, "".join(step_text) if completed else "\n".join(said + ["".join(step_text)])


def kimi_turn(stream: str, diff_file: str, cwd: str):
    """(completed, read_diff) from Kimi Code's stream-json. Kimi Code prints its
    `session.resume_hint` line only after a turn that completed; Read or Grep
    calls on the diff must have returned all of it."""
    completed, calls, seen = False, set(), Coverage(diff_file)
    for event in _events(stream):
        if event.get("role") == "meta" and event.get("type") == "session.resume_hint":
            completed = True
        elif event.get("role") == "assistant" and isinstance(event.get("tool_calls"), list):
            for call in event["tool_calls"]:
                function = call.get("function") if isinstance(call, dict) else None
                if not isinstance(function, dict) or function.get("name") not in ("Read", "Grep"):
                    continue
                try:
                    given = json.loads(function.get("arguments") or "{}")
                except ValueError:
                    continue
                if isinstance(given, dict) and names_file(given.get("path") or given.get("file_path"),
                                                         diff_file, cwd):
                    calls.add(call.get("id"))
        elif event.get("role") == "tool" and event.get("tool_call_id") in calls:
            seen.add(_text(event.get("content")))
    return completed, seen


CLIENTS = {client.name: client for client in (Codex(), Claude(), OpenCode(), Kimi(), Gemini(), Grok())}


# Process control.

def run_child(cmd: list, stdin: str, cwd: str, env: dict, timeout: int) -> Run:
    """Run one reviewer in its own process group and reap whatever it leaves."""
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)
    except OSError as exc:
        return Run("missing", stderr=str(exc))
    try:
        out, err = proc.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        if proc.poll() is None:
            _, err = reap(proc)
            return Run("timeout", stderr=err)  # a cut-off answer is never read
        # The reviewer exited but a descendant still holds its pipes.
        out, err = reap(proc)
    except Interrupted:
        reap(proc)
        raise
    else:
        reap(proc)  # descendants left in the reviewer's group
    if proc.returncode in INTERRUPT_CODES or proc.returncode < 0:
        return Run("interrupted", proc.returncode, stderr=err)
    return Run("ran", proc.returncode, out, err)


def reap(proc):
    """Kill the reviewer's process group and drain its pipes within a bound."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        out, err = proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        # A descendant in another session keeps the pipes open; stop reading.
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            if pipe:
                pipe.close()
        proc.wait()
        out, err = "", ""
    return out or "", err or ""


def final_message(stream: str) -> str:
    """The last assistant message of Kimi Code's stream-json output.

    Its text mode prints every assistant message, including the narration
    between tool calls, so only the last one is the answer. A line that is not
    JSON means the stream was cut, so there is no answer."""
    answer = ""
    for line in stream.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            return ""
        if not isinstance(event, dict) or event.get("role") != "assistant":
            continue
        content = event.get("content")
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content
                              if isinstance(part, dict) and part.get("type") == "text")
        answer = content if isinstance(content, str) else ""
    return answer


# The scratch copy an ACP reviewer runs in.

def copy_candidate(root: str, git, limit: int) -> str:
    """Copy the candidate's tracked and untracked, not-ignored regular files (as
    they are in the working tree, no .git) into a private scratch directory.

    No symlink is copied or followed, at any depth: a link in the copy, or a
    path read through a link in the tree, could reach outside it, and a write
    through such a link would land in the user's files. Every path is opened one
    component at a time from the tree's own directory with O_NOFOLLOW, so a link
    swapped in while the copy runs is refused too. The diff shows what links
    point to. Raises OSError, before writing past it, when the files exceed
    `limit` bytes."""
    listed = git.raw("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    paths = list(dict.fromkeys(p for p in listed.decode("utf-8", "surrogateescape").split("\0") if p))
    copy = scratch_dir("acp-copy-")
    left = limit
    too_large = f"the candidate's files exceed {limit} bytes; too large to copy for a reviewer"
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for rel in paths:
            source = open_beneath(root_fd, rel)
            if source is None:
                continue  # gone, a link on the way, or not a regular file
            with source:
                info = os.fstat(source.fileno())
                if info.st_size > left:
                    raise OSError(too_large)
                mode = 0o700 if info.st_mode & 0o100 else 0o600
                target = os.path.join(copy, rel)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                with os.fdopen(os.open(target, flags, mode), "wb") as out:
                    while True:  # bounded again: the file may grow after fstat
                        block = source.read(min(1 << 20, left + 1))
                        if not block:
                            break
                        if len(block) > left:
                            raise OSError(too_large)
                        out.write(block)
                        left -= len(block)
    except BaseException:
        shutil.rmtree(copy, ignore_errors=True)
        raise
    finally:
        os.close(root_fd)
    return copy


def open_beneath(root_fd: int, rel: str):
    """Open the regular file `rel` below the directory `root_fd` without
    following a link anywhere on the way; None when there is no such file."""
    parts = rel.split("/")
    fd = root_fd
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            if fd != root_fd:
                os.close(fd)
            fd = nxt
        # O_NONBLOCK: opening a fifo that replaced a file must not wait for a writer.
        leaf = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    except OSError:
        return None  # missing, a link (ELOOP), or a file where a directory was (ENOTDIR)
    finally:
        if fd != root_fd:
            os.close(fd)
    if not stat.S_ISREG(os.fstat(leaf).st_mode):
        os.close(leaf)
        return None  # a fifo, device or other non-file entry
    os.set_blocking(leaf, True)
    return os.fdopen(leaf, "rb")


def tree_digest(top: str) -> str:
    """A digest of every entry under `top`: paths, types, modes and file contents.

    Each entry is `path NUL mode NUL sha256(content or link target)`, so no
    change can move bytes from one entry into another. Every directory is
    opened one component at a time from `top` with O_DIRECTORY and O_NOFOLLOW,
    and every file with O_NOFOLLOW and O_NONBLOCK, so nothing is read through a
    link, a fifo swapped in cannot block the walk, and only a few descriptors
    are open at once, however deep the tree. Raises OSError when an entry cannot
    be read: a copy that cannot be checked gives no verdict."""
    digest = hashlib.sha256()
    pending = [""]  # directories still to list, relative to top ("" is top)
    while pending:
        rel = pending.pop()
        fd = open_dir_beneath(top, rel)
        try:
            with os.scandir(fd) as entries:
                names = sorted(entry.name for entry in entries)
            below = []
            for name in names:
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                content = entry_digest(name, fd, info.st_mode)
                digest.update(f"{rel}{name}\0{info.st_mode}\0{content}\n".encode("utf-8", "surrogateescape"))
                if stat.S_ISDIR(info.st_mode):
                    below.append(f"{rel}{name}/")
        finally:
            os.close(fd)
        pending.extend(reversed(below))  # depth first, in name order
    return digest.hexdigest()


def open_dir_beneath(top: str, rel: str) -> int:
    """An fd for the directory `rel` below `top`, no link followed on the way."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(top, flags)
    try:
        for part in (p for p in rel.split("/") if p):
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
    except BaseException:
        os.close(fd)
        raise
    return fd


def entry_digest(name: str, dir_fd: int, mode: int) -> str:
    """sha256 of a regular file's content or a link's target; '' for the rest."""
    if stat.S_ISLNK(mode):
        return hashlib.sha256(os.readlink(name, dir_fd=dir_fd).encode("utf-8", "surrogateescape")).hexdigest()
    if not stat.S_ISREG(mode):
        return ""
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return "not a regular file"
        os.set_blocking(fd, True)
        content = hashlib.sha256()
        for block in iter(lambda: fh.read(1 << 20), b""):
            content.update(block)
        return content.hexdigest()



# Private homes and the config subsets carried into them.

# A scratch directory is named <prefix><pid>.<tag>.<8 mkdtemp characters>, so
# a run killed before its own cleanup (SIGKILL, a crash) leaves a directory
# whose owner a later run can check. Never removed by age: one run's saved diff
# serves all of its retries.
SCRATCH_PREFIXES = ("acp-copy-", "codex-home-", "diff-", "kimi-home-", "opencode-", "orca-answer-")
SCRATCH_NAME = re.compile(
    "^(?:" + "|".join(re.escape(p) for p in SCRATCH_PREFIXES) + r")([1-9][0-9]{0,9})\.([0-9a-f]{12})\.[a-z0-9_]{8}$")
SWEEP_SECONDS = 10.0  # no new removal after this; the next run carries on
_swept = {"done": False}


def _owner_parts() -> list:
    """Host name, kernel boot id and PID-namespace inode.

    None for a part the system does not show or shows empty (no /proc, a hidden
    one, a boot id bound to /dev/null). Without both the boot id and the
    namespace, two hosts or containers could share a tag but not their process
    ids: the initial PID namespace has the same inode on every Linux host."""
    parts = [socket.gethostname()]
    for read in (lambda: Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                 lambda: str(os.stat("/proc/self/ns/pid").st_ino)):
        try:
            value = read()
        except OSError:
            value = ""
        parts.append(value or None)
    return parts


def _tag(parts: list) -> str:
    joined = "\0".join(part or "" for part in parts)
    return hashlib.sha256(joined.encode("utf-8", "surrogateescape")).hexdigest()[:12]


def owner_tag() -> str:
    """The part of a scratch name that says whose process ids it holds.

    Equal tags mean the same host name, kernel boot and PID namespace, so a
    process id from one can be checked from the other."""
    return _tag(_owner_parts())


def owner_gone(pid: int) -> bool:
    """True only when no process has this id; any other answer may be a live owner."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (OSError, OverflowError):
        return False
    return False


def _keep_going(func, path, exc) -> None:
    """rmtree's error handler: skip what it cannot remove, but let an interrupt through.

    Some releases catch `Exception` around rmtree's first lookup and open, so
    ignore_errors would drop the runner's interrupt there."""
    exc = exc[1] if isinstance(exc, tuple) else exc  # onerror passes exc_info
    if isinstance(exc, Interrupted):
        raise exc


def sweep_scratch(parent: Path) -> None:
    """Remove scratch directories whose owning run is gone.

    Lists and removes through one descriptor of `parent`, and rmtree with
    dir_fd follows no symlink, so a repointed cache path cannot redirect a
    removal. Names without an owner (earlier runner versions) and other tags
    (another boot, host or PID namespace) are kept, and nothing is removed
    where the boot or namespace cannot be read. Errors are left to the
    next run: cleanup never fails a review. An interrupt still stops it."""
    parts = _owner_parts()  # read once: the tag compared is the one checked
    if sys.version_info < (3, 11) or None in parts:  # no rmtree(dir_fd=), or no way to tell
        return
    tag, start = _tag(parts), time.monotonic()
    past_cap = lambda: time.monotonic() - start > SWEEP_SECONDS  # noqa: E731
    handler = {"onexc": _keep_going} if sys.version_info >= (3, 12) else {"onerror": _keep_going}
    try:
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return
    try:
        with os.scandir(fd) as entries:
            names = [entry.name for entry in entries]
        for name in names:
            if past_cap():  # no new lookup after the cap
                break
            match = SCRATCH_NAME.fullmatch(name)  # `$` alone would also take a trailing newline
            try:
                if (match and match.group(2) == tag and owner_gone(int(match.group(1)))
                        and stat.S_ISDIR(os.lstat(name, dir_fd=fd).st_mode)):
                    if past_cap():  # nor a removal after a lookup that ran past it
                        break
                    shutil.rmtree(name, dir_fd=fd, **handler)
            except Interrupted:
                raise
            except Exception:  # gone already, or too deep to walk (RecursionError)
                continue
    except Interrupted:
        raise
    except Exception:
        return
    finally:
        os.close(fd)


def scratch_dir(prefix: str) -> str:
    # Not under the system temp dir: Codex refuses to create its sandbox helper
    # binaries there, and every shell command in the review then fails.
    if prefix not in SCRATCH_PREFIXES:
        raise ValueError(f"unknown scratch prefix {prefix!r}")
    parent = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ccl-code-review"
    parent.mkdir(parents=True, exist_ok=True)
    if not _swept["done"]:
        _swept["done"] = True
        sweep_scratch(parent)
    path = tempfile.mkdtemp(prefix=f"{prefix}{os.getpid()}.{owner_tag()}.", dir=str(parent))
    os.chmod(path, 0o700)
    return path


def write_private(path: str, text: str) -> None:
    # Reviewer config can hold provider keys.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def link_if_present(source: Path, target: str) -> None:
    # A link, so a refreshed token lands in the user's own file.
    if source.exists():
        os.symlink(str(source), target)


def read_config(config: Path) -> str:
    return config.read_text(encoding="utf-8", errors="replace") if config.is_file() else ""


def filter_toml(text: str, keys, keep_table):
    """Keep top-level `keys` and the tables keep_table(name, top) accepts.

    Returns (kept lines, {key: value}) for the kept top-level keys."""
    kept, top, table, keep = [], {}, None, False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            header = stripped.split("#", 1)[0].strip()  # a header may carry a comment
            table = header.strip("[]").replace('"', "").replace("'", "").strip()
            keep = keep_table(table, top)
            if keep:
                kept += ["", line]
            continue
        if table is None:
            key = stripped.split("=", 1)[0].strip()
            root = key.split(".", 1)[0].strip("\"'")
            if "=" in stripped and key not in keys and keep_table(root, top):
                kept.append(line)  # a dotted assignment into a kept table, `models.x = {...}`
            elif key in keys and "=" in stripped:
                kept.append(line)
                value = stripped.split("=", 1)[1].strip()
                quoted = re.match(r"""^(["'])(.*?)\1""", value)
                top[key] = quoted.group(2) if quoted else value.split("#", 1)[0].strip()
        elif keep:
            kept.append(line)
    return kept, top


def codex_snapshot(source: Path):
    """Return (config lines, top-level keys) from one read of Codex's config:
    the allowlisted keys and the selected provider's table only."""
    def selected_provider(table, top):
        provider = top.get("model_provider")
        return bool(provider) and (table == f"model_providers.{provider}"
                                   or table.startswith(f"model_providers.{provider}."))

    return filter_toml(read_config(source / "config.toml"), CODEX_KEYS, selected_provider)


def codex_model(kept: list, top: dict) -> Optional[str]:
    """The `model` Codex will decode from the kept lines it launches with.

    The line filter reads only simple quoted values, so the kept config is
    decoded as TOML where tomllib exists (Python 3.11+): a multi-line or
    escaped string must not read as no model. A kept config that does not
    decode raises ValueError, like any unreadable config."""
    try:
        import tomllib
    except ImportError:  # Python < 3.11: the line filter's reading, when it is plain
        lines = [line for line in kept if line.split("=", 1)[0].strip().strip("\"'") == "model"]
        plain = all('"""' not in line and "'''" not in line and "\\" not in line for line in lines)
        if not plain or top.get("model") == "":
            raise ValueError("Codex's model needs Python 3.11 or later (tomllib) to read")
        return top.get("model")
    try:
        value = tomllib.loads("\n".join(kept)).get("model")
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"the carried Codex config does not parse: {exc}") from exc
    if value is not None and not isinstance(value, str):
        raise ValueError("model is not a string")
    return value


def private_codex_home(source: Path, kept: list) -> str:
    """Return the home for a Codex run that loads nothing but the snapshot's config."""
    home = scratch_dir("codex-home-")
    link_if_present(source / "auth.json", os.path.join(home, "auth.json"))
    Path(home, "config.toml").write_text("\n".join(kept) + "\n", encoding="utf-8")
    return home


def kimi_source() -> Path:
    return Path(os.environ.get("KIMI_CODE_HOME") or Path.home() / ".kimi-code")


def kimi_snapshot(source: Path):
    """Return (family, alias, config lines) from one read of Kimi Code's config.

    The family comes from the model id the default alias selects; a provider of
    type `kimi` (Moonshot's own API) makes an otherwise unnamed id Kimi. Any other
    unknown model has no family. Raises ValueError when the config cannot be
    parsed or the carried subset would not define the same models."""
    try:
        import tomllib
    except ImportError:  # Python < 3.11
        raise ValueError("reading the Kimi Code config needs Python 3.11 or later")
    text = read_config(source / "config.toml")
    data = tomllib.loads(text)
    kept, _ = filter_toml(text, KIMI_KEYS, lambda table, top: table.split(".", 1)[0] in KIMI_TABLES)
    expected = {k: v for k, v in data.items() if k in KIMI_KEYS or k in KIMI_TABLES}
    if tomllib.loads("\n".join(kept)) != expected:
        raise ValueError("the Kimi Code config uses a form the carried subset cannot keep")
    family, alias = identity.kimi_config_family(data, os.environ)
    return family, alias, kept


def private_kimi_home(source: Path, kept: list):
    """Return the home for a Kimi Code run with read tools only and no hooks, MCP or skills."""
    home = scratch_dir("kimi-home-")
    for name in KIMI_LINKS:
        link_if_present(source / name, os.path.join(home, name))
    kept = list(kept)
    # A non-empty enabled list is Kimi Code's global tool allowlist.
    kept += ["", "[tools]", "enabled = " + json.dumps(list(READ_TOOLS))]
    write_private(os.path.join(home, "config.toml"), "\n".join(kept) + "\n")
    os.mkdir(os.path.join(home, "no-skills"))
    return home


def _outside_strings(text: str, step):
    """Rebuild JSON text, letting step(text, i) skip characters outside strings.

    step returns how many characters to drop at i, or 0 to keep text[i]."""
    out, i, in_string = [], 0, False
    while i < len(text):
        ch = text[i]
        if in_string:
            out.append(text[i:i + 2] if ch == "\\" else ch)
            i += 2 if ch == "\\" else 1
            in_string = ch != '"'
            continue
        skip = step(text, i)
        if skip:
            i += skip
            continue
        in_string = ch == '"'
        out.append(ch)
        i += 1
    return "".join(out)


def _comment(text: str, i: int) -> int:
    if text.startswith("//", i):
        end = text.find("\n", i)
        return (len(text) if end < 0 else end) - i
    if text.startswith("/*", i):
        end = text.find("*/", i + 2)
        return (len(text) if end < 0 else end + 2) - i
    return 0


CLOSER = re.compile(r"\s*[}\]]")


def _trailing_comma(text: str, i: int) -> int:
    return 1 if text[i] == "," and CLOSER.match(text, i + 1) else 0


def load_jsonc(path: Path):
    """Parse JSON with comments and trailing commas, as OpenCode config allows."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return json.loads(_outside_strings(_outside_strings(text, _comment), _trailing_comma))


def opencode_config():
    """Return (model, provider tables) from the user's global OpenCode config."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode"
    paths = [base / name for name in ("config.json", "opencode.json", "opencode.jsonc")]
    if os.environ.get("OPENCODE_CONFIG"):
        paths.append(Path(os.environ["OPENCODE_CONFIG"]))
    model, providers = None, {}
    for path in paths:
        try:
            data = load_jsonc(path) if path.is_file() else None
        except (OSError, ValueError):
            data = None
        if not isinstance(data, dict):
            continue
        if isinstance(data.get("model"), str):
            model = data["model"]
        if isinstance(data.get("provider"), dict):
            providers.update(data["provider"])
    return model, providers


def private_opencode_root(model: str, providers: dict, read_dirs: list) -> str:
    """Return the root of a private XDG layout and project for an OpenCode run with read tools only.

    OpenCode imports `.opencode/plugin` code from its project directory and each
    parent up to the git root, whatever its config says, so its project is an
    empty git repository here and the reviewed repository is an outside
    directory it may only read."""
    root = scratch_dir("opencode-")
    provider = model.split("/", 1)[0]
    outside = {"*": "deny"}
    outside.update({d + "/*": "allow" for d in read_dirs})
    permission = {"*": "deny", "read": "allow", "grep": "allow", "glob": "allow", "list": "allow",
                  "external_directory": outside}
    config = {"model": model, "small_model": model, "share": "disabled", "autoupdate": False,
              "permission": permission,
              "agent": {"ccl-review": {"mode": "primary", "description": "Read-only code review",
                                       "permission": permission}}}
    if provider in providers:
        config["provider"] = {provider: providers[provider]}
    for sub in ("config/opencode", "data/opencode", "state", "project"):
        os.makedirs(os.path.join(root, sub))
    subprocess.run(
        [
            "git",
            "--no-pager",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.hooksPath=/dev/null",
            "init",
            "-q",
            os.path.join(root, "project"),
        ],
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env=git_environment(),
    )
    write_private(os.path.join(root, "config", "opencode", "opencode.json"), json.dumps(config))
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    link_if_present(data_home / "opencode" / "auth.json", os.path.join(root, "data", "opencode", "auth.json"))
    return root
