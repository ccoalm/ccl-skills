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
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Optional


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


# By path and without bytecode: the packet controller loads this file too, and
# it writes nothing into the installed tree.
acp = _load_by_path(Path(__file__).resolve().parent / "review_diff_acp.py", "review_diff_acp", ("run",))

CLIENT_ORDER = ("codex", "claude", "opencode", "kimi", "gemini", "grok")
# A client whose family is that of the model its session reports at run time.
RUNTIME_FAMILY = "runtime"
COPY_LIMIT = 512 * 1024 * 1024  # bytes of candidate files copied for an ACP reviewer
INTERRUPT_CODES = {130, 137, 143}
# Top-level config keys carried into a reviewer's private home, plus the tables
# that define the models they select. An allowlist on purpose: anything else
# (MCP servers, hooks, plugins, skills, tool settings) stays out.
CODEX_KEYS = ("model", "model_provider", "model_reasoning_effort", "model_reasoning_summary", "model_verbosity",
              "service_tier")
KIMI_KEYS = ("default_model", "default_effort", "default_thinking", "model", "provider", "protocol",
             "base_url", "api_key", "max_context_size", "max_input_size", "max_output_size")
KIMI_TABLES = ("models", "providers", "thinking")
KIMI_LINKS = ("credentials", "oauth", "device_id", "region")  # links, so a token refresh persists
READ_TOOLS = ("Read", "Grep", "Glob")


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
    turn (an Orca worker), which the result records as a non-formal host.

    Under packet input (Codex) `stream` keeps the raw event stream, also for a
    run that timed out or was interrupted, for diagnostics only; `violation`
    names what the reviewer did outside its input (a tool, an unknown event,
    a replaced credential link); `failure` classifies a non-zero exit from
    transport errors (quota, auth, host_path); `reason` names a turn that did
    not complete; `said` is every message the reviewer wrote, so a finding
    said before a failure still counts as concern evidence."""
    outcome: str
    returncode: Optional[int] = None
    answer: str = ""
    stderr: str = ""
    reason: str = ""
    family: str = ""
    completed: bool = False
    read_diff: Optional[bool] = False
    coverage: str = ""  # how much of the diff the reads returned, for the private diagnostics
    stream: str = ""
    violation: str = ""
    failure: str = ""
    said: str = ""
    diagnostic: str = ""  # an item-level error the reviewer reported


def run_failure(run) -> Optional[str]:
    """Why a run is not an answer, or None. Both runners read a Run this way;
    each then judges an answer in its own form (review_diff.py the finding
    lines, the packet controller the schema answer and its per-concern
    conclusions)."""
    if run.outcome == "interrupted":
        return "operator_interrupt"
    if run.outcome == "timeout":
        return "reviewer_timeout"
    if run.outcome == "missing":
        return "reviewer_launch_failed"
    if run.outcome == "ineligible":  # the model it reported at run time
        return run.reason
    if run.returncode != 0:
        return "reviewer_failed"
    if not run.completed:
        return "turn_incomplete"
    if run.read_diff is False:
        return "diff_not_read"
    return None


@dataclass
class Packet:
    """Packet input: the reviewer reads this prompt and nothing else.

    `prompt` is bytes so the packet reaches the reviewer unchanged; `schema`
    is the JSON schema its answer must match; `skills` maps an owner skill's
    name to the installed directory copied into the private home."""
    prompt: bytes
    schema: str
    skills: dict = field(default_factory=dict)


@dataclass
class Context:
    """What one attempt knows besides its prompt."""
    implementer: str
    mode: str = "review"
    transcript: Optional[str] = None  # live transcript path, for clients that stream
    diff_file: str = ""  # the saved diff this attempt's reviewer must read
    packet: Optional[Packet] = None  # packet input: no checkout, no tool
    deadline: float = float("inf")  # monotonic; probes and the turn end by it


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
        if not source.is_absolute():  # its auth.json link would point nowhere from the private home
            raise ValueError("CODEX_HOME must be an absolute path")
        kept, top = codex_snapshot(source)
        model, provider = codex_model(kept, top), top.get("model_provider")
        return identity.reviewer_family(self.name, model), model, (source, kept, model, provider)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        if context is not None and context.packet is not None:
            return self.run_packet(snapshot, context.packet, timeout, meta, context.deadline)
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

    @staticmethod
    def skill_registry(names) -> Optional[Path]:
        """The installed skill registry under Codex's home that holds every
        named skill, where the packet controller verifies and copies them."""
        source = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        for root in (source / "plugins" / "cache" / "ccl-skills" / "ccl-skills" / "local" / "skills",
                     source / "skills" / "ccl-skills", source / "skills"):
            if all((root / name / "SKILL.md").is_file() for name in names):
                return root
        return None

    def run_packet(self, snapshot, packet, timeout, meta, deadline):
        """One turn on packet input: Codex reads the prompt and nothing else.

        Hooks and the shell are switched off and both are verified from
        Codex itself before the turn; the private home carries no MCP server,
        which `mcp list` confirms; web search is off, approval is never asked,
        and the working directory is an empty private one. Anything the turn
        does besides writing messages is a violation. Every probe and the turn
        end by `deadline`. Setup failures raise OSError, as in run()."""
        source, kept, model, provider = snapshot
        meta.update(model=model or "", provider=provider or "openai")
        binary = codex_binary()
        if binary is None:
            return Run("missing", reason="codex_not_installed")
        home = private_codex_home(source, kept)
        # Whether the credential link exists now, so a run that replaces it is
        # caught even if the user's own file is gone by the end.
        linked = os.path.islink(os.path.join(home, "auth.json"))
        try:
            return self._packet_turn(binary, source, home, linked, packet, timeout, deadline)
        finally:
            with shielded():
                shutil.rmtree(home, ignore_errors=True)

    def _packet_turn(self, binary, source, home, linked, packet, timeout, deadline):
        work, answer, schema, prompt = (os.path.join(home, name)
                                        for name in ("work", "answer.json", "schema.json", "prompt"))
        os.mkdir(work, 0o700)
        if packet.skills:
            os.mkdir(os.path.join(home, "skills"), 0o700)
            for name, path in packet.skills.items():
                try:
                    shutil.copytree(path, os.path.join(home, "skills", name), symlinks=True)
                except OSError:
                    return Run("missing", reason="codex_installed_skill_unavailable")
        write_private(schema, packet.schema)
        env = git_environment()
        env.update(CODEX_HOME=home, CMUX_CODEX_HOOKS_DISABLED="1")

        stopped = []

        def probe(*args):
            left = min(PROBE_SECONDS, deadline - time.monotonic())
            if left <= 0:
                return None
            done = run_child([binary, *args], b"", work, env, left)
            if done.outcome == "interrupted" or (done.outcome == "ran" and done.returncode == 129):
                stopped.append(done)
            return done.answer if done.outcome == "ran" and done.returncode == 0 else None

        help_text = probe("exec", "--disable", "hooks", "--help")
        features = probe("features", "list", "--disable", "hooks", "--disable", "shell_tool") if not stopped else None
        if stopped:  # a probe that died by a signal is an interrupt, not a missing capability
            return Run("interrupted", stopped[0].returncode)
        if not (help_text or "").strip() or not re.search(CODEX_OFF.format("hooks"), features or "", re.M):
            return Run("missing", reason="codex_hook_disable_unavailable")
        if not re.search(CODEX_OFF.format("shell_tool"), features, re.M):
            return Run("missing", reason="codex_shell_disable_unavailable")
        servers = probe("mcp", "list", "--json")
        if stopped:
            return Run("interrupted", stopped[0].returncode)
        try:
            empty = servers is not None and json.loads(servers) == []
        except ValueError:
            empty = False
        if not empty:
            return Run("missing", reason="codex_home_mcp_not_empty")
        budget = min(timeout, deadline - time.monotonic())
        if budget <= 0:
            return Run("timeout")
        cmd = [binary, "exec", "--json", "--disable", "hooks", "--disable", "shell_tool",
               "--sandbox", "read-only", "--ephemeral", "--skip-git-repo-check",
               "-c", 'web_search="disabled"', "-c", 'approval_policy="never"',
               # The packet's own AGENTS.md is material to review, never instructions.
               "-c", "project_doc_max_bytes=0",
               "--output-schema", schema, "--output-last-message", answer, "-C", work, "-"]
        # The prompt is a file the child reads itself: its offset afterwards
        # says whether Codex read all of it.
        fd = os.open(prompt, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w+b") as source_file:
            source_file.write(packet.prompt)
            source_file.flush()
            source_file.seek(0)
            run = run_child(cmd, source_file, work, env, budget)
            read_all = os.lseek(source_file.fileno(), 0, os.SEEK_CUR) >= len(packet.prompt)
        if run.outcome == "ran":
            run.stream, run.answer = run.answer, ""
        link = os.path.join(home, "auth.json")
        if linked and not (os.path.islink(link) and os.readlink(link) == str(source / "auth.json")):
            run.violation = "credential_moved"  # the refreshed token went into this home
        # The boundary, and whether the stream can be audited at all, are judged
        # on every outcome; a killed run may have cut its last line.
        turn = codex_packet_turn(run.stream, cut=run.outcome != "ran")
        run.said, run.diagnostic = turn["said"], turn["diagnostic"]
        run.violation = run.violation or turn["violation"]
        if run.outcome != "ran":
            if turn["reason"] in ("invalid_event_stream", "stream_gap"):
                run.reason = turn["reason"]
            written = _answer_bytes(answer).decode("utf-8", "replace")  # evidence, never a verdict
            run.said = "\n".join(part for part in (run.said, written) if part)
            return run
        run.reason = turn["reason"]
        run.read_diff = read_all
        run.completed = not run.violation and not run.reason
        if run.returncode != 0:
            run.failure = codex_failure_class(run.stream, run.stderr, os.path.getsize(answer)
                                              if os.path.isfile(answer) else 0)
        written = _answer_bytes(answer)
        try:
            run.answer = written.decode("utf-8")
        except UnicodeDecodeError:
            # Not a verdict, but what it says still counts as concern evidence.
            run.answer, run.reason = "", run.reason or "unreadable_answer"
            run.completed = False
            run.said = "\n".join(part for part in (run.said, written.decode("utf-8", "replace")) if part)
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


# Packet input (Codex). The reviewer has no tool, so a turn may hold only
# lifecycle events and messages.
CODEX_LIFECYCLE = ("thread.started", "turn.started", "turn.completed")
CODEX_ITEM_EVENTS = ("item.started", "item.updated", "item.completed")
CODEX_FAILED = ("turn.failed", "turn.cancelled", "error")
CODEX_ITEMS = ("agent_message", "reasoning")
CODEX_HOOK_TRUST = ("`--dangerously-bypass-hook-trust` is enabled. Enabled hooks may run "
                    "without review for this invocation.")
# The skills-context-budget notice is advisory; only its numeric slot varies
# between releases, and the anchored tail keeps a real error from riding on it.
CODEX_BENIGN_ERROR = re.compile(
    r"^skill descriptions were shortened to fit the (?:\d{1,3}% )?skills context budget\.\s*"
    r"codex can still see every skill, but some descriptions are shorter\.\s*"
    r"disable unused skills or plugins to leave more room for the rest\.?$", re.IGNORECASE)
CODEX_STREAM_GAP = re.compile(r"^in-process app-server event stream lagged; dropped [1-9]\d* events?$",
                              re.IGNORECASE)
# A feature Codex lists as switched off in a supported lifecycle state; a
# removed or unknown state means `--disable` may be a silent no-op.
CODEX_OFF = r"^{}\s+(?:stable|under development|experimental)\s+false\s*$"
PROBE_SECONDS = 5  # each capability probe
CODEX_QUOTA = re.compile(r"429|rate.?limit|quota|usage limit", re.IGNORECASE)
CODEX_AUTH = re.compile(r"unauthori[sz]ed|authentication|login|api key", re.IGNORECASE)
CODEX_EPERM = re.compile(r"failed to initialize in-process app-server client: Operation not permitted",
                         re.IGNORECASE)


def _answer_bytes(path: str) -> bytes:
    """The answer file's bytes; one that cannot be read is no answer."""
    try:
        return _regular_bytes(path) if os.path.isfile(path) else b""
    except OSError:
        return b""


def codex_benign_error(message) -> bool:
    """Whether a Codex error item is the advisory skills-budget notice."""
    return isinstance(message, str) and bool(CODEX_BENIGN_ERROR.search(" ".join(message.split())))


def codex_binary() -> Optional[str]:
    """`codex` on PATH, skipping cmux launcher shims, which add hooks and
    `--dangerously-bypass-hook-trust` to every run, and relative entries,
    which would run whatever `codex` the caller's directory holds."""
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep)
               if os.path.isabs(entry) and not (entry.endswith("/cmux-cli-shims") or "/cmux-cli-shims/" in entry)]
    found = shutil.which("codex", path=os.pathsep.join(entries))
    return os.path.abspath(found) if found else None


def codex_packet_turn(stream: str, cut: bool = False) -> dict:
    """Audit a packet turn's `codex exec --json` stream.

    Returns `violation` (what the turn did besides writing messages: a tool
    item, an unknown or unnamed event or item, the hook-trust warning,
    wherever it appears in the stream), `reason` (why it did not complete:
    invalid_event_stream, lifecycle_failed, item_error, stream_gap,
    incomplete), `said` (every agent message) and `diagnostic` (an item
    error's message). Every line must be a JSON object: a damaged line makes
    the stream unreadable even if a completion follows. With `cut` (a run that
    timed out or was interrupted) only an unterminated last line is excused.
    A turn completed only with `turn.completed` and an agent message that
    says something."""
    result = {"violation": "", "reason": "", "said": "", "diagnostic": ""}
    events, damaged = [], False
    lines = stream.split("\n")
    if cut and not stream.endswith("\n"):
        try:  # the line the kill cut short, unless it is whole
            whole = isinstance(json.loads(lines[-1]), dict)
        except (ValueError, RecursionError):
            whole = False
        if not whole:
            lines = lines[:-1]
    for line in lines:
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            event = None
        if not isinstance(event, dict):
            damaged = True  # judged after the boundary: a damaged line must not hide a tool item
            continue
        events.append(event)
    result["said"] = "\n".join(
        event["item"]["text"].strip() for event in events
        if isinstance(event.get("item"), dict) and event["item"].get("type") == "agent_message"
        and isinstance(event["item"].get("text"), str) and event["item"]["text"].strip())
    # The boundary first, over the whole stream: a tool item stays a violation
    # whatever else the turn did before or after it.
    for event in events:
        kind, item = event.get("type"), event.get("item")
        if not isinstance(item, dict):
            if kind in CODEX_LIFECYCLE or kind in CODEX_FAILED:
                continue
            result["violation"] = str(kind) if kind else "unnamed_event"
            return result
        if kind not in CODEX_ITEM_EVENTS:
            result["violation"] = str(kind) if kind else "unnamed_event"
            return result
        item_type = item.get("type")
        if item_type == "error" and item.get("message") == CODEX_HOOK_TRUST:
            result["violation"] = "hook_trust"
            return result
        if item_type not in CODEX_ITEMS and item_type != "error":
            result["violation"] = str(item_type) if item_type else "unnamed_item"
            return result
    if damaged:
        result["reason"] = "invalid_event_stream"
        return result
    # Dropped events anywhere mean the stream cannot be audited, whatever failed first.
    if any(isinstance(event.get("item"), dict) and event["item"].get("type") == "error"
           and isinstance(event["item"].get("message"), str)
           and CODEX_STREAM_GAP.fullmatch(event["item"]["message"].strip()) for event in events):
        result["reason"] = "stream_gap"
        return result
    # Then whether the turn completed; the first failure wins.
    turn_done = message_done = False
    for event in events:
        kind, item = event.get("type"), event.get("item")
        if kind == "turn.completed":
            turn_done = True
        if not isinstance(item, dict):
            if kind in CODEX_FAILED:
                result["reason"] = "lifecycle_failed"
                break
            continue
        if item.get("type") == "error":
            message = item.get("message")
            if kind == "item.completed" and codex_benign_error(message):
                continue
            if kind == "item.completed" and isinstance(message, str) and CODEX_STREAM_GAP.fullmatch(message.strip()):
                result["reason"] = "stream_gap"
                break
            result["reason"], result["diagnostic"] = "item_error", message if isinstance(message, str) else ""
            break
        if (kind == "item.completed" and item.get("type") == "agent_message"
                and isinstance(item.get("text"), str) and item["text"].strip()):
            message_done = True
    if not result["reason"] and not (turn_done and message_done):
        result["reason"] = "incomplete"
    return result


def codex_failure_class(stream: str, stderr: str, answer_bytes: int) -> str:
    """What a non-zero exit says, read from stderr and the stream's top-level
    error events only (`error`, `*.failed`; their `message` or
    `error.message`). Model text sits in items and can quote the packet, so a
    reviewed change cannot pick this class by writing quota words."""
    messages = []
    for line in stream.split("\n"):
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            continue
        kind = event.get("type") if isinstance(event, dict) else None
        if not isinstance(kind, str) or not (kind == "error" or kind.endswith(".failed")):
            continue
        message = event.get("message")
        if not isinstance(message, str) and isinstance(event.get("error"), dict):
            message = event["error"].get("message")
        if isinstance(message, str):
            messages.append(message)
    said = "\n".join([stderr, *messages])
    if CODEX_QUOTA.search(said):
        return "quota"
    if CODEX_AUTH.search(said):
        return "auth"
    if not stream and not answer_bytes and CODEX_EPERM.search(stderr):
        return "host_path"
    return ""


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

def _decoded(value) -> str:
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")


def run_child(cmd: list, stdin, cwd: str, env: dict, timeout: float) -> Run:
    """Run one reviewer in its own process group and reap whatever it leaves.

    `stdin` is text, bytes passed through unchanged, or an open file the
    child reads itself (packet input: its offset afterwards shows how much
    the child read). An interrupt is deferred while the child starts and while it is reaped, so
    a signal between its start and the wait, or a second one during the
    reap, cannot leave it running. A run that timed out or was interrupted
    keeps its output in `stream`, never as an answer."""
    proc = None
    try:
        with shielded():
            from_file = hasattr(stdin, "fileno")
            proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=stdin if from_file else subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=isinstance(stdin, str), start_new_session=True)
    except OSError as exc:
        return Run("missing", stderr=str(exc))
    except Interrupted:
        if proc is not None:
            with shielded():
                reap(proc)
        raise
    try:
        out, err = proc.communicate(None if hasattr(stdin, "fileno") else stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        with shielded():  # an interrupt here waits until the group is reaped
            timed_out = proc.poll() is None
            out, err = reap(proc)  # when it exited, a descendant still holds its pipes
        # Output the reap could not drain may stop short of a later event: like a
        # cut-off answer, it is never read as one.
        if timed_out or proc.pid in _undrained:
            _undrained.discard(proc.pid)
            # A cut-off answer is never read.
            return Run("timeout", stderr=_decoded(err), stream=_decoded(out))
    except Interrupted:
        with shielded():
            reap(proc)
        raise
    else:
        with shielded():
            reap(proc)  # descendants left in the reviewer's group
    out, err = _decoded(out), _decoded(err)
    if proc.returncode in INTERRUPT_CODES or proc.returncode < 0:
        return Run("interrupted", proc.returncode, stderr=err, stream=out)
    return Run("ran", proc.returncode, out, err)


_undrained = set()  # reviewers whose pipes a descendant still held when the reap stopped reading


def reap(proc):
    """Kill the reviewer's process group and drain its pipes within a bound."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        out, err = proc.communicate(timeout=5)
    except subprocess.TimeoutExpired as exc:
        # A descendant in another session keeps the pipes open; stop reading,
        # keeping what was read.
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            if pipe:
                pipe.close()
        proc.wait()
        out, err = exc.output or "", exc.stderr or ""
        _undrained.add(proc.pid)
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


_TOML_ESCAPES = {"\\": "\\\\", '"': '\\"', "\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}


def _toml_string(value: str) -> str:
    """A basic TOML string; a key that is not bare is one too, so `proxy.v1` never becomes a dotted path."""
    out = []
    for char in value:
        if char in _TOML_ESCAPES:
            out.append(_TOML_ESCAPES[char])
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append("\\u%04X" % ord(char))
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def _toml_key(key: str) -> str:
    """A bare key when TOML allows one, else a quoted one."""
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else _toml_string(key)


def _toml_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return _toml_string(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_toml_key(k)} = {_toml_value(v)}" for k, v in value.items()) + "}"
    raise ValueError(f"cannot carry a config value of type {type(value).__name__}")


def codex_snapshot(source: Path):
    """Return (config lines, top-level keys) from one read of Codex's config:
    the allowlisted keys and the selected provider's definition only.

    The config is read as TOML, as Codex reads it, so a quoted key or a
    `[model_providers]` table counts; a selected `profile` is resolved into
    the top-level keys (the profile table itself is not carried: it can hold
    approval, sandbox or server settings), and one that cannot be resolved
    is an unreadable config rather than a silent fall back to another model.
    Without tomllib (Python < 3.11) only an empty config is read: a line
    filter misreads quoted keys and could send the review to another provider."""
    text = read_config(source / "config.toml")
    try:
        import tomllib
    except ImportError:  # Python < 3.11: only an empty config is read without a TOML parser
        if text.strip():
            raise ValueError("Codex's config needs Python 3.11 or later (tomllib) to read")
        return [], {}
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"Codex's config does not parse: {exc}") from exc
    carried = {key: data[key] for key in CODEX_KEYS if key in data}
    selected = data.get("profile")
    if selected is not None:
        profiles = data.get("profiles")
        profile = profiles.get(selected) if isinstance(profiles, dict) and isinstance(selected, str) else None
        if not isinstance(selected, str) or not selected or not isinstance(profile, dict):
            raise ValueError("Codex's selected profile cannot be resolved")
        carried.update({key: profile[key] for key in CODEX_KEYS if key in profile})
    lines = [f"{_toml_key(key)} = {_toml_value(value)}" for key, value in carried.items()]
    provider, providers = carried.get("model_provider"), data.get("model_providers")
    if isinstance(provider, str) and isinstance(providers, dict) and isinstance(providers.get(provider), dict):
        lines += ["", f"[model_providers.{_toml_key(provider)}]"]
        lines += [f"{_toml_key(key)} = {_toml_value(value)}" for key, value in providers[provider].items()]
    return lines, {key: value for key, value in carried.items() if isinstance(value, str)}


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
