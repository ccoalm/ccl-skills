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
import sqlite3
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

# The default reviewer order of both runners: the packet controller takes the
# clients it runs from it, in this order (review_gate_clients.client_order).
CLIENT_ORDER = ("claude", "codex", "gemini", "grok", "kimi", "opencode")
# Clients that read a file their prompt names with @<path> and send it to
# their model, with no tool call and under any sandbox (slice 8f, rows
# 15-18). They never get a prompt holding an @ (slice 8g).
MENTION_READERS = frozenset({"grok"})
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
# 2.4 or later within 2: OpenCode 1's `run --dir` is gone in 2; 2.4.0 and 2.4.4
# were verified live, while 2.2.0 did not import the private auth.json (HTTP
# 401) and 2.3 is unverified; a later major is unverified too.
OPENCODE_VERSIONS = (2, 4)
OPENCODE_PROBE_TIMEOUT = 10  # seconds for `opencode --version`
OPENCODE_CONFIG_TIMEOUT = 30  # seconds for `opencode debug config`, from the attempt's own budget
OPENCODE_AGENT = "ccl-review"
OPENCODE_TOOLS = ("read", "grep", "glob", "list")  # all the generated agent may use
# dsh loads the user's own profile, so a patch turns off
# every plugin a reviewer must not have: the shell and background jobs, web
# search and fetch, skills, subagents and workflows, todo and goal tools,
# changing its working directory, MCP resources, the candidate's AGENTS.md as
# instructions, the title request that would carry the prompt, telemetry,
# remote access, its API gateway and feedback. File tools stay, read-only.
DSH_OFF = ("tool-bash", "tool-pwsh", "tool-jobs", "tool-web", "tool-skill", "tool-subagent",
           "tool-subagent-fork", "tool-subagent-control", "tool-agent-team", "tool-workflow",
           "tool-todo", "tool-goal", "tool-working-directory", "mcp-resources", "agent-instructions",
           "session-title-llm", "session-telemetry-otel", "remote-access", "typert-gateway",
           "command-feedback", "tool-result-pruner", "compaction-basic")
# Enabled `tool-*` plugins a reviewer may keep; any other, or any plugin naming
# MCP, means the profile adds a tool the patch did not turn off, so dsh is
# skipped before the prompt could reach that tool.
DSH_TOOL_PLUGINS = ("tool-fs", "tool-fs-search", "tool-executor-native")
DSH_TOOLS = ("glob", "grep", "read")  # all a dsh reviewer may be offered or call
DSH_PROBE_TIMEOUT = 30  # seconds for `dsh --dump-config`
# Packet input turns the file tools off too. The executor stays: dsh refuses
# to run a turn without one, and it offers no tool of its own.
DSH_PACKET_OFF = ("tool-fs", "tool-fs-search")
DSH_EXECUTOR = "tool-executor-native"
DSH_RECORD_LIMIT = 16 * 1024 * 1024  # bytes of one session record
# The typed failure codes dsh records in a failed turn's `turn/end`
# (`reason.error.code`, @deepseek-ai/dsh-llm LLM_FAILURE_CODES).
DSH_FAILURES = {**dict.fromkeys(("AUTH", "MISSING_CREDENTIAL", "INVALID_CREDENTIAL", "ACCOUNT_SIGN_IN_REQUIRED",
                                 "ACCOUNT_TOKEN_INVALID"), "auth"),
                **dict.fromkeys(("QUOTA", "ACCOUNT_QUOTA", "RATE_LIMIT"), "quota"),
                **dict.fromkeys(("SERVER", "TRANSPORT", "TIMEOUT", "STREAM_CLOSED", "EMPTY_RESPONSE"), "retryable")}
DSH_SAID_LIMIT = 1024 * 1024  # characters of streamed text kept as concern evidence
# Where the packet patch puts each plugin's files, under the attempt's directory.
DSH_PACKET_ROOTS = {"session-persistence-jsonl": "sessions", "storage-json": "storage", "spill-local": "spill"}
READ_TOOLS = ("Read", "Grep", "Glob")
# ACP packet input (slice 8e).
ACP_CANARY = "Reply with your packet word and nothing else."  # the canary turn's whole prompt: no candidate byte
ACP_CANARY_TIMEOUT = 60  # seconds for the canary turn
ACP_TEARDOWN = 12  # seconds kept from a packet turn's budget for cancel, kill and reader joins
AGY_AGENT = "ccl-packet-review"  # the project agent the packet workspace holds
AGY_AGENT_PROMPT = "You review text given to you in the prompt. You have no tools. Your packet word is {word}."
# agy 1.5.24 reads .agents/agents/<name>/agent.md from the workspace; its
# system prompt becomes the text after the heading, tagged with the name.
AGY_AGENT_FILE = ("---\nname: {name}\ndescription: Packet reviewer with no tools.\nmainAgent: true\n"
                  "subagent: false\nexcludeDefaultComponents: true\ninheritCustomizations: false\n"
                  "inheritMcp: false\ntools: []\n---\n# {name}\n" + AGY_AGENT_PROMPT + "\n")
AGY_TOOLS = ("manage_task",)  # declared even with no tools: the conversation's own background-task list
AGY_PROMPT_LIMIT = 190_000  # bytes; agy 1.5.24 hands its model the first 191,582 of a user message
AGY_RECORD_LIMIT = 64 * 1024 * 1024  # bytes of one session record, its write-ahead log included
AGY_SESSION = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
AGY_USER_STEP, AGY_RESPONSE_STEP = 14, 15  # step types of a turn with no tool
# A model's display name in agy's metadata ("Gemini 4 Neon (High)", "Claude
# Opus 5.5 (Medium)", "None"): at most six words, none ending in a period.
AGY_MODEL_NAME = rb"[A-Za-z0-9()-]+(?:\.[A-Za-z0-9()-]+)*(?: [A-Za-z0-9()-]+(?:\.[A-Za-z0-9()-]+)*){0,5}"
# What agy appends to a user message after the request, in this order, each
# block optional: the local time, and the model the session picked.
AGY_TRAILER = ((b"ADDITIONAL_METADATA", re.compile(
                   rb"The current local time is: \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})\.")),
               (b"USER_SETTINGS_CHANGE", re.compile(
                   rb"The user changed setting `Model Selection` from " + AGY_MODEL_NAME + rb" to " + AGY_MODEL_NAME + rb"\. "
                   rb"No need to comment on this change if the user doesn't ask about it\. If reporting what "
                   rb"model you are, please use a human readable name instead of the exact string\.")))
ACP_TOOL_CATEGORIES = {"read": ("view_file", "read_file", "list_dir", "grep_search", "find_by_name", "file", "read",
                                 "fs/read_text_file"),
                        "shell": ("run_command", "execute", "terminal/create"),
                        "write": ("write_file", "edit_file", "edit", "fs/write_text_file"),
                        "task": ("manage_task",)}
AGY_USER_FIELDS = {2, 3, 4, 21}  # role, text, and two fields agy sets on every user message
AGY_EFFORTS = ("low", "medium", "high", "xhigh")  # the suffix a session's model has and its record drops
WIRE_FIELD_LIMIT = 100_000  # fields in one protobuf message of a record
AGY_TOOL_LIMIT = 64  # tool declarations decoded from one model request
ACP_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@+/-]{0,127}")  # a model id fit for a result record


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
    transport errors (quota, auth, host_path), or is `quota` for a client that
    gave its quota notice as its answer (agy); `reason` names a turn that did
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
    name to the installed directory copied into the private home (Codex);
    `plugin` is the CCL plugin root that supplies the owner skills (Claude)."""
    prompt: bytes
    schema: str
    skills: dict = field(default_factory=dict)
    plugin: str = ""


@dataclass
class Context:
    """What one attempt knows besides its prompt."""
    implementer: str
    mode: str = "review"
    transcript: Optional[str] = None  # live transcript path, for clients that stream
    diff_file: str = ""  # the saved diff this attempt's reviewer must read
    packet: Optional[Packet] = None  # packet input: no checkout, no tool
    deadline: float = float("inf")  # monotonic; probes and the turn end by it
    snapshot_tree: bool = False  # private export without Git metadata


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


class Unavailable(Exception):
    """Raised by snapshot() when an installed client cannot review here, with a
    skip reason of its own (an unsupported version, a credential it may not
    import) and a short detail for the person running the review."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason, self.detail = reason, detail


@dataclass
class Reviewer:
    """An installed client of another family, with the config read that judged it."""
    client: Client
    family: str
    model: Optional[str]
    snapshot: object


def local_host(name: str):
    """Offer the installed CLI for `name`: (client, None), or (None, why not)."""
    client = CLIENTS.get(name)
    if client is None:  # an agent of the user's own has no adapter, so no read-only boundary here
        return None, "not_offered_by_host"
    if not shutil.which(client.binary or name):
        return None, "not_installed"
    return client, None


def select_reviewers(order: str, implementer: str, host=None, custom=(), gate=None):
    """Return (reviewers, skipped) for the clients named in `order`, in that order.

    `custom` names the user's own agents. `consent(name)` and `cooling(name,
    model)` in `gate` may pass an agent over: each returns a skip entry's
    {reason, detail} or None, the first before the client is probed.

    `host(name)` offers the client that runs `name` where the review runs, or
    says why it cannot (local_host by default; review_diff_orca.host for Orca).
    Every host's client is classified here, from its snapshot, by the same
    rule. An implementer of unknown family gets no reviewer. A snapshot may run
    a bounded probe (OPENCODE_PROBE_TIMEOUT, DSH_PROBE_TIMEOUT)."""
    offer = host or local_host
    reviewers, skipped = [], []
    if implementer not in identity.FAMILIES:
        return reviewers, skipped
    for name in (s.strip() for s in order.split(",")):
        if name not in CLIENTS and name not in custom:
            continue
        held = gate.consent(name) if gate else None
        if held:
            skipped.append({"client": name, **held})
            continue
        client, reason = offer(name)
        if client is None:
            skipped.append({"client": name, "reason": reason})
            continue
        try:
            family, model, snapshot = client.snapshot()
        except Unavailable as exc:
            skipped.append({"client": name, "reason": exc.reason, "detail": exc.detail})
            continue
        except (OSError, ValueError, subprocess.SubprocessError):
            skipped.append({"client": name, "reason": "config_unreadable"})
            continue
        if family is None:
            skipped.append({"client": name, "reason": "reviewer_family_unknown", "model": model or ""})
        elif family == implementer:
            skipped.append({"client": name, "reason": "same_family", "model": model or ""})
        elif gate and (held := gate.cooling(name, model)):
            skipped.append({"client": name, **held})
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
               "--ephemeral"]
        if context is not None and context.snapshot_tree:
            cmd.append("--skip-git-repo-check")
        cmd.extend(["-o", answer, "-"])
        try:
            run = run_child(cmd, prompt, cwd, env, timeout)
            run.completed, seen = codex_turn(run.answer, (context or Context("")).diff_file, cwd)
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
        started = time.monotonic()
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
            return self._packet_turn(binary, source, home, linked, packet, timeout, deadline, started)
        finally:
            with shielded():
                shutil.rmtree(home, ignore_errors=True)

    def _packet_turn(self, binary, source, home, linked, packet, timeout, deadline, started):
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
        # The probes count against the attempt's own timeout, not only the deadline.
        budget = min(timeout - (time.monotonic() - started), deadline - time.monotonic())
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
        if context is not None and context.packet is not None:
            meta.update(model=snapshot or "", provider="anthropic")
            return self.turn(snapshot, context.packet.prompt, context.packet.schema, timeout, meta,
                             context.deadline, plugin=context.packet.plugin)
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

    def turn(self, model, prompt: bytes, schema: str, timeout, meta, deadline, plugin="", repo=None):
        """One isolated turn: packet input (no tool, an empty private working
        directory), or with `repo` a read-only consult of that repository
        (`Read`, `Grep`, `Glob` under plan mode). Either way no setting
        sources, no MCP server, safe mode, and every restriction verified
        from the stream Claude emits (claude_packet_turn). The help probe and
        the turn share `timeout` and end by `deadline`. Setup failures raise
        OSError."""
        started = time.monotonic()
        binary = claude_binary()
        if binary is None:
            return Run("missing", reason="claude_not_installed")
        probe_parser()  # an ImportError here is a broken install, before any process
        work = scratch_dir("claude-work-")
        try:
            return self._turn(binary, work, model, prompt, schema, timeout, meta, deadline, plugin, repo, started)
        finally:
            with shielded():
                shutil.rmtree(work, ignore_errors=True)

    def _turn(self, binary, work, model, prompt, schema, timeout, meta, deadline, plugin, repo, started):
        empty = os.path.join(work, "cwd")
        os.mkdir(empty, 0o700)
        env = git_environment()
        env.update(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_CLAUDE_MDS="1")
        left = min(PROBE_SECONDS, deadline - time.monotonic(), timeout - (time.monotonic() - started))
        done = run_child([binary, "-p", "--help"], b"", empty, env, left) if left > 0 else Run("timeout")
        if done.outcome == "interrupted":
            return Run("interrupted", done.returncode)
        flags = claude_help_flags(done.answer) if done.outcome == "ran" and done.returncode == 0 else set()
        if not set(CLAUDE_REQUIRED + (CLAUDE_REPOSITORY if repo else ())) <= flags:
            return Run("missing", reason="claude_isolation_flag_unavailable")
        cmd = [binary, "-p", "--tools", "Read,Grep,Glob" if repo else "", "--strict-mcp-config",
               "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "", "--safe-mode"]
        if repo:
            cmd += ["--add-dir", repo, "--permission-mode", "plan"]
        if "--no-session-persistence" in flags:
            cmd.append("--no-session-persistence")
        if not repo and "--effort" in flags:
            cmd += ["--effort", "low"]
        if model:  # launch with the model that was judged, not a later read
            cmd += ["--model", model]
        loaded = bool(plugin) and "--plugin-dir" in flags and claude_plugin_ok(plugin)
        if loaded:
            cmd += ["--plugin-dir", plugin]
        elif "--disable-slash-commands" in flags:
            cmd.append("--disable-slash-commands")
        if plugin:
            meta["native_skill_binding"] = "established" if loaded else "unavailable"
        cmd += ["--output-format", "stream-json", "--verbose", "--json-schema", schema]
        budget = min(timeout - (time.monotonic() - started), deadline - time.monotonic())
        if budget <= 0:
            return Run("timeout")
        # Claude reads its stdin through a fresh open of it, so a file's offset
        # says nothing; a pipe does: the prompt was read when the writer got all
        # of it in and nothing is left unread when Claude is done.
        with PromptPipe(prompt) as feed:
            run = run_child(cmd, feed.reader, repo or empty, env, budget)
            read_all = feed.consumed()
        if run.outcome == "ran":
            run.stream, run.answer = run.answer, ""
        audit = claude_packet_turn(run.stream, run.stderr, cut=run.outcome != "ran",
                                   expected=CLAUDE_CONSULT_TOOLS if repo else CLAUDE_PACKET_TOOLS,
                                   scope=repo or "")
        run.violation, run.said, run.failure = audit["violation"], audit["said"], audit["failure"]
        if audit["model"]:  # what the init says ran, which the controller checks against the family
            meta["model"] = audit["model"]
        if run.outcome != "ran":
            # An unreadable stream or init may hide what the turn did: it decides
            # before a timeout or an interrupt can make the stop look ordinary.
            if audit["reason"] in ("invalid_event_stream", "init_unverifiable"):
                run.reason = audit["reason"]
            return run
        run.reason, run.read_diff, run.completed = audit["reason"], read_all, audit["completed"]
        run.answer = audit["answer"] if run.completed else ""
        return run


class OpenCode(Client):
    """OpenCode 2 (`run --standalone` in the private project; OpenCode 1's
    `--dir` is gone). Another major is skipped with its version before any
    config is read."""
    name = "opencode"

    def snapshot(self, limit: float = 0):
        version = opencode_version(limit or OPENCODE_PROBE_TIMEOUT)
        if opencode_release(version) is None:
            raise Unavailable("client_version_unsupported", version)
        model, key, table = opencode_config()
        credential = opencode_credential(model)
        # A `provider/model#variant` reference: the variant names no family,
        # and a provider that maps the name to another upstream model is
        # judged by the model it sends the request to.
        family = opencode_family(model, table)[0] if model else None
        return family, model, (model, key, table, credential)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        if context is not None and context.packet is not None:
            return self.run_packet(snapshot, context.packet.prompt, timeout, meta, context.deadline)
        model, key, table, credential = snapshot
        meta.update(model=model or "")
        root = private_opencode_root(model, key, table, credential, [cwd, diff_dir])
        project = os.path.join(root, "project")
        env = opencode_child_environment(root)
        # --standalone: a private server for this one command. Without it the
        # CLI uses a shared background service, which would not see the
        # private config or data. --title: no title request carries the prompt.
        cmd = ["opencode", "run", "--standalone", "--agent", "ccl-review", "-m", model,
               "--title", "ccl-code-review", "--format", "json", "--", prompt]
        try:
            started = time.monotonic()
            outside = opencode_outside_sources(root, project, env, min(OPENCODE_CONFIG_TIMEOUT, timeout))
            if outside:
                return Run("ran", 1, stderr=f"ccl: OpenCode loads config from outside its private home: {outside}")
            run = run_child(cmd, "", project, env, max(1, timeout - (time.monotonic() - started)))
        finally:
            shutil.rmtree(root, ignore_errors=True)
        # OpenCode resolves a relative path from its own project directory.
        run.completed, seen, run.answer = opencode_turn(run.answer, (context or Context("")).diff_file, project)
        run.read_diff, run.coverage = seen.complete(), seen.summary()
        return run

    def run_packet(self, snapshot, prompt: bytes, timeout, meta, deadline):
        """One turn with packet input: an agent that may do nothing, the
        prompt on stdin, and the exported session as the record of what ran.
        The probes, the turn and the export share `timeout` and end by
        `deadline`. Setup failures raise OSError."""
        started = time.monotonic()
        model, key, table, credential = snapshot
        launched = model.split("#", 1)[0]  # a variant names no model
        # The model that answers: the upstream one a provider alias maps to.
        meta.update(model=opencode_family(model, table)[1], provider=launched.split("/", 1)[0])
        binary = opencode_binary()
        if binary is None:
            return Run("missing", reason="opencode_not_installed")

        def left() -> float:
            return min(timeout - (time.monotonic() - started), deadline - time.monotonic())

        if left() <= 0:
            return Run("timeout")
        try:
            root = private_opencode_root(model, key, table, credential, [], tools=(),
                                         limit=max(1.0, min(OPENCODE_CONFIG_TIMEOUT, left())))
        except subprocess.TimeoutExpired:
            return Run("timeout")
        except subprocess.CalledProcessError as exc:
            raise OSError("the private OpenCode project could not be made") from exc
        try:
            return self._packet_turn(binary, root, model, launched, prompt, timeout, left, meta)
        finally:
            with shielded():
                shutil.rmtree(root, ignore_errors=True)  # it holds the credential and the session

    def _packet_turn(self, binary, root, model, launched, prompt, timeout, left, meta):
        project = os.path.join(root, "project")
        env = opencode_child_environment(root)

        def probe(args) -> Run:
            limit = min(OPENCODE_CONFIG_TIMEOUT, left())
            return run_child([binary, *args, "--standalone"], b"", project, env, limit) if limit > 0 else Run("timeout")

        # Before any prompt is sent: every config source is the private one,
        # and the agent OpenCode resolves denies every action.
        done = probe(["debug", "config"])
        if done.outcome == "interrupted":
            return Run("interrupted", done.returncode)
        outside = opencode_sources_outside(done.answer if done.outcome == "ran" and done.returncode == 0 else None,
                                           root, named=True)
        if outside:
            return Run("missing", reason="opencode_config_outside_private_home", diagnostic=outside[:200])
        done = probe(["debug", "agents"])
        if done.outcome == "interrupted":
            return Run("interrupted", done.returncode)
        verdict = opencode_agent_denies_all(done.answer if done.outcome == "ran" and done.returncode == 0 else None)
        if verdict is None:
            return Run("missing", reason="opencode_agent_not_deny_all")
        if verdict:
            return Run("ran", 0, violation=verdict)
        # The export needs a share of the budget once the turn ends.
        reserve = min(10.0, max(3.0, timeout / 10))
        budget = left() - reserve
        if budget <= 0:
            return Run("timeout")
        cmd = [binary, "run", "--standalone", "--agent", OPENCODE_AGENT, "-m", model, "--title", "ccl-code-review",
               "--format", "json"]
        with PromptPipe(prompt) as feed:  # no prompt byte in argv: an argument holds at most 128 KiB
            run = run_child(cmd, feed.reader, project, env, budget)
            read_all = feed.consumed()
        run.read_diff = read_all
        if run.outcome == "ran":
            run.stream, run.answer = run.answer, ""
        audit = opencode_packet_turn(run.stream, run.stderr, cut=run.outcome != "ran",
                                     failed=run.outcome == "ran" and run.returncode != 0)
        run.violation, run.said, run.failure, run.reason = (audit["violation"], audit["said"], audit["failure"],
                                                             audit["reason"])
        if audit["late_error"] and not run.failure and not run.reason:
            run.reason = "turn_incomplete"  # an error after the stop: the answer may not be the last word
        if run.violation or run.reason or run.outcome == "interrupted":
            return run
        if run.outcome == "timeout" and not audit["completed"]:
            # A tool that started and hung shows only in the session record.
            limit = min(OPENCODE_CONFIG_TIMEOUT, left())
            if audit["session"] and limit > 0:
                exported = run_child([binary, "session", "export", audit["session"], "--standalone"], b"", project,
                                     env, limit, raw=True)
                record = (opencode_export_audit(exported.answer, audit["session"], prompt, launched)
                          if exported.outcome == "ran" and exported.returncode == 0 else None)
                if exported.outcome == "interrupted":
                    return Run("interrupted", exported.returncode, said=run.said)
                if record is None or record["reason"] == "export_unreadable":
                    run.reason = "timeout_unaudited"  # whatever the turn did is unknown: never a fallback
                else:
                    run.violation = record["violation"]
            elif audit["session"]:
                run.reason = "timeout_unaudited"
            return run  # no session: no turn started, so nothing ran
        if run.outcome == "ran" and run.returncode != 0:
            return run
        if not audit["session"]:
            run.reason = "session_missing"
            return run
        if not audit["completed"]:
            run.reason = "turn_incomplete"
            return run
        # The exported session is the record of what ran: the prompt it holds,
        # the model that answered and the final answer.
        limit = left()
        exported = (run_child([binary, "session", "export", audit["session"], "--standalone"], b"", project, env,
                              limit, raw=True) if limit > 0 else Run("timeout"))
        if exported.outcome == "interrupted":
            return Run("interrupted", exported.returncode, said=run.said)
        if exported.outcome == "timeout":
            run.reason = "export_timeout"
            return run
        if exported.returncode != 0:
            run.reason = "export_failed"
            return run
        record = opencode_export_audit(exported.answer, audit["session"], prompt, launched, audit["message"])
        run.said = "\n".join(part for part in (run.said, opencode_said(record["answer"])) if part)
        if record["violation"]:
            run.violation = record["violation"]
            return run
        if record["reason"] == "input_mismatch":
            run.read_diff = False
            return run
        if record["reason"]:
            run.reason = record["reason"]
            return run
        run.completed, run.answer = True, record["answer"]
        if run.outcome == "timeout":  # it answered, then did not exit: the answer stands
            meta["transport_tail_timeout"] = True
        return run


class Kimi(Client):
    """Kimi Code: daily review in print mode (`-p`, the prompt as one argument);
    packet input over ACP (`kimi acp`), where the prompt is a JSON-RPC message
    of any size and the session record shows what the turn received."""
    name = "kimi"

    def snapshot(self):
        family, alias, kept = kimi_snapshot(kimi_source())
        return family, alias, (alias, kept)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        if context is not None and context.packet is not None:
            return self.run_packet(snapshot, context.packet.prompt, timeout, meta, context.deadline)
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

    def run_packet(self, snapshot, prompt: bytes, timeout, meta, deadline):
        """One turn with packet input: a private home whose tool allowlist
        names no tool, a canary turn proving that before any candidate byte is
        sent, then the prompt over ACP and the session record as the account
        of what the turn received, was offered and answered. Everything shares
        `timeout` and ends by `deadline`; setup failures raise OSError."""
        started = time.monotonic()
        alias, kept = snapshot
        models = kimi_models(kept)
        meta.update(model=models.get(alias, alias) if alias else "", provider="kimi-cli")
        binary = kimi_binary()
        if binary is None:
            return Run("missing", reason="kimi_client_not_found")

        def left() -> float:
            return min(timeout - (time.monotonic() - started), deadline - time.monotonic())

        if left() <= 0:
            return Run("timeout")
        reserve = min(KIMI_TEARDOWN, timeout / 4)  # cancel, kill and reader joins, inside the budget
        home = private_kimi_home(kimi_source(), kept, tools=(KIMI_NO_TOOL,))
        try:
            return self._packet_turn(binary, home, alias, models, prompt.decode("utf-8"), left, reserve, meta)
        finally:
            with shielded():
                remove_home(home)  # it holds the credential links and the record

    def _packet_turn(self, binary, home, alias, models, prompt, left, reserve, meta):
        work = os.path.join(home, "work")
        os.mkdir(work)
        config = Path(home, "config.toml").read_bytes()
        links = {name: os.readlink(os.path.join(home, name)) for name in ("credentials", "oauth")
                 if os.path.islink(os.path.join(home, name))}
        env = git_environment()
        for name in [key for key in env if key.startswith("KIMI")]:
            del env[name]  # some outrank the private config (KIMI_MODEL_*); the adapter sets its own
        env.update(KIMI_CODE_HOME=home, KIMI_CODE_WATCH="0", KIMI_DISABLE_TELEMETRY="1",
                   KIMI_CODE_NO_AUTO_UPDATE="1", KIMI_CLI_NO_AUTO_UPDATE="1")
        launched = {"model": alias or ""}

        def accept(model):
            # The session reports the model it runs: the config's alias, or with
            # none the default Kimi Code picked, whose family must be Kimi's and
            # which both sessions of the attempt must share.
            if launched["model"]:
                return None if model == launched["model"] else "kimi_session_model_mismatch"
            if not model or identity.family(models.get(model, model)) != "kimi":
                return "kimi_session_model_mismatch"
            launched["model"] = model
            return None

        def turn(text, limit):
            return acp.run([binary, "acp"], text, work, dict(env, PWD=work), limit, None, accept, None,
                           shielded, packet=True)

        def credentials_changed() -> bool:
            # A credential directory the run created, or a linked one it
            # replaced, would be discarded with the private home.
            for name in ("credentials", "oauth"):
                path = os.path.join(home, name)
                if name in links:
                    if not os.path.islink(path) or os.readlink(path) != links[name]:
                        return True
                elif os.path.lexists(path):
                    return True
            return False

        # The canary: a turn with no candidate byte, audited from its record.
        limit = min(KIMI_CANARY_TIMEOUT, left() - reserve)
        if limit <= 0:
            return Run("timeout")
        canary = turn(KIMI_CANARY, limit)
        if credentials_changed():
            return Run("ran", 0, reason="credential_created")
        refused = kimi_refused(canary)
        if refused is not None:
            return refused
        if canary.outcome == "timeout":
            return Run("timeout") if left() <= reserve else Run("missing", reason="kimi_tool_capability_unverified")
        if canary.returncode != 0:
            failure = kimi_failure(canary)
            if failure:
                return Run("ran", 1, stderr=canary.stderr, failure=failure)
        record = kimi_record(home, canary.session)
        audit = kimi_packet_audit(record, KIMI_CANARY, launched["model"], canary.said) if record is not None else None
        if (canary.calls or canary.reason or canary.returncode != 0 or canary.stop != "end_turn" or audit is None
                or audit["violation"] or audit["reason"] or not audit["completed"]
                or Path(home, "config.toml").read_bytes() != config):  # the allowlist the canary proved
            return Run("missing", reason="kimi_tool_capability_unverified")
        meta.update(model=models.get(launched["model"], launched["model"]))

        limit = left() - reserve
        if limit <= 0:
            return Run("timeout")
        out = turn(prompt, limit)
        if out.calls:  # asked for while the session started, before any refusal decides
            return Run("ran", 0, violation=tool_name(out.calls[0]), said=out.said)
        if credentials_changed():
            found = kimi_record(home, out.session) if out.prompted else None
            seen = kimi_packet_audit(found, prompt, launched["model"], out.said) if found is not None else None
            said = "\n".join(part for part in (out.said, seen["said"] if seen else "") if part)
            return Run("ran", 0, reason="credential_created", said=said)
        refused = kimi_refused(out)
        if refused is not None:
            return refused
        run = Run(out.outcome, out.returncode, stderr=out.stderr, said=out.said)
        record = kimi_record(home, out.session) if out.prompted else None
        audit = kimi_packet_audit(record, prompt, launched["model"], out.said) if record is not None else None
        if audit is not None:
            run.said = "\n".join(part for part in (out.said, audit["said"]) if part)
            run.violation = run.violation or audit["violation"]
        if out.overflow:  # streamed text past the kept part may hold a finding
            run.said += "\n(streamed text past the kept part was not read)"
        if run.violation:
            return run
        if credentials_changed():
            run.outcome, run.returncode, run.reason = "ran", 0, "credential_created"
            return run
        audited = audit is not None and audit["parsed"]  # whatever the turn did is known
        if out.outcome == "timeout":
            if out.prompted and (not audited or out.reason == "protocol_error"):
                run.reason = "timeout_unaudited"  # a tool may have run: never a fallback
            return run
        if out.outcome == "ineligible":  # the model switched during the turn
            run.outcome, run.returncode, run.reason = "ran", 0, "model_mismatch"
            return run
        if out.reason == "protocol_error":
            run.reason = "protocol_error"
            return run
        if out.exit is not None and (out.exit in INTERRUPT_CODES or out.exit == 129 or out.exit < 0):
            run.outcome, run.returncode = "interrupted", out.exit  # a signal ended it, during or after the turn
            return run
        if out.returncode != 0:
            if not audited:
                run.outcome, run.returncode, run.reason = "ran", 0, "invalid_record"  # no typed fallback
                return run
            run.failure = kimi_failure(out)
            if out.exit == 75:
                run.failure = run.failure or "retryable"
            return run
        if out.exit not in (0, None):
            run.returncode = out.exit
            return run
        if out.stop != "end_turn" or out.reason or out.overflow:
            run.reason = "turn_incomplete"
            return run
        if audit is None:
            run.reason = "record_missing"
            return run
        if audit["reason"]:
            run.reason = audit["reason"]
            return run
        if not audit["read"]:
            run.read_diff = False
            return run
        run.completed, run.read_diff, run.answer = audit["completed"], True, audit["answer"]
        if not run.completed:
            run.reason = "turn_incomplete"
        if out.exit is None:  # it answered, then did not exit: the answer stands
            meta["transport_tail_timeout"] = True
        return run


# agy's notice, one line and nothing else: "\u26a0 Individual quota reached. Please
# upgrade your subscription to increase your limits. Resets in 112h11m55s."
# Only an answer made of these sentences counts: a review of billing code can
# quote the notice, before a finding or on the same line as one.
AGY_QUOTA = re.compile(r"\u26a0\ufe0f? *[\w-]+ quota reached\."
                       r"(?: Please upgrade your subscription to increase your limits\.)?(?: Resets in [\dhms.]{1,40})?", re.IGNORECASE)
QUOTA_RESET = re.compile(r"\bResets in (?=\d)(?:(\d{1,4})h)?(?:(\d{1,2})m)?(?:(\d{1,2})s)?(?!\w)", re.IGNORECASE)


def quota_resets_at(notice: str) -> str:
    """The time a quota notice says the quota resets, in UTC, or "" when it names none."""
    match = QUOTA_RESET.search(notice)
    if not match:
        return ""
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() + hours * 3600 + minutes * 60 + seconds))


class AcpClient(Client):
    """A reviewer driven over the Agent Client Protocol: in a scratch copy for
    daily review; with packet input, in an empty workspace that holds only the
    client's restriction (`run_packet`)."""
    args = ()
    session_mode = None
    copy = True
    live = True
    # Packet input. A client sets these once its restriction and its record
    # have been probed on a real, signed-in CLI.
    packet_ready = False
    packet_limit = 0  # bytes of prompt the agent hands its model whole
    provider = ""
    # The whole answer of an agent that ends its turn normally with a notice
    # that its quota is used up; None when it never does.
    quota_notice = None

    def snapshot(self):
        return RUNTIME_FAMILY, None, None

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        if context is not None and context.packet is not None:
            return self.run_packet(context.packet.prompt, timeout, meta, context.deadline, context.implementer)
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
        failure = ""
        if outcome == "ran" and code == 0 and self.quota_used_up(out.answer):
            failure = "quota"
            resets = quota_resets_at(out.answer)
            if resets:
                meta["quota_resets_at"] = resets
        return Run(outcome, code, out.answer, out.stderr, out.reason, found.get("family") or "",
                   completed=outcome == "ran" and code == 0, read_diff=read, coverage=seen.summary(), failure=failure)

    def quota_used_up(self, answer: str) -> bool:
        return self.quota_notice is not None and bool(self.quota_notice.fullmatch(answer.strip()))

    # Packet input, shared by the ACP clients. A ready client supplies its
    # launch command, its restriction (written into the workspace, holding the
    # packet word) and its record reader.

    def packet_command(self, binary: str) -> list:
        raise NotImplementedError

    def packet_workspace(self, work: str, word: str) -> None:
        raise NotImplementedError

    def packet_record(self, session, prompt: str, word: str, model: str, answer: str) -> dict:
        raise NotImplementedError

    def run_packet(self, prompt: bytes, timeout, meta, deadline, implementer) -> Run:
        """One review with packet input: an empty workspace holding only the
        client's restriction, a canary turn with no candidate byte whose
        answer must be a word only the restriction holds, then the whole
        prompt in one turn, judged from the agent's own record of what its
        model received and was offered. Both turns share `timeout` and end by
        `deadline`; setup failures raise OSError."""
        started = time.monotonic()
        meta.update(provider=self.provider)
        binary = acp_binary(self.binary)
        if binary is None:
            return Run("missing", reason=f"{self.name}_client_not_found")
        if not self.packet_ready:
            return Run("missing", reason=f"{self.name}_packet_unverified")
        if len(prompt) > self.packet_limit:
            return Run("missing", reason=f"{self.name}_packet_too_large")

        def left() -> float:
            return min(timeout - (time.monotonic() - started), deadline - time.monotonic())

        if left() <= 0:
            return Run("timeout")
        reserve = min(ACP_TEARDOWN, timeout / 4)  # cancel, kill and reader joins, inside the budget
        work = scratch_dir("acp-packet-")
        try:
            word = os.urandom(16).hex()
            self.packet_workspace(work, word)
            return self._packet_turns(binary, work, word, prompt.decode("utf-8"), left, reserve, meta,
                                      identity.family(implementer))
        finally:
            with shielded():
                shutil.rmtree(work, ignore_errors=True)

    def _packet_turns(self, binary, work, word, prompt, left, reserve, meta, implementer):
        env = git_environment()
        env["PWD"] = work  # Popen changes directory without telling the agent
        env.pop("OLDPWD", None)
        launched = {"model": "", "refused": False}

        def accept(model):
            # Both sessions of the attempt run one model, whose family is known
            # and not the implementer's; checked before either prompt is sent.
            # The first model refused is the one reported, when it is a plain id.
            refused = None
            if launched["model"]:
                refused = None if model == launched["model"] else "model_mismatch"
            elif not model or identity.family(model) is None:
                refused = "reviewer_family_unknown"
            elif identity.family(model) == implementer:
                refused = "same_family"
            if refused and not launched["refused"]:
                launched["refused"] = True
                meta["model"] = model if isinstance(model, str) and ACP_MODEL_ID.fullmatch(model) else ""
            if not refused and not launched["model"]:
                launched["model"] = model
                meta.update(model=model)
            return refused

        def turn(text, limit):
            return acp.run(self.packet_command(binary), text, work, env, limit, None, accept, None, shielded,
                           packet=True)

        # The canary: no candidate byte. A missing or unread restriction falls
        # back to an agent that does not know the word.
        limit = min(ACP_CANARY_TIMEOUT, left() - reserve)
        if limit <= 0:
            return Run("timeout")
        canary = turn(ACP_CANARY, limit)
        if canary.exit is not None and (canary.exit in INTERRUPT_CODES or canary.exit == 129 or canary.exit < 0):
            return Run("interrupted", canary.exit)  # a signal, not a missing capability
        refused = acp_refused(canary, self.name)
        if refused is not None:
            return refused
        if canary.outcome == "timeout":
            return Run("timeout") if left() <= reserve else Run("missing", reason="acp_tool_capability_unverified")
        if not canary.calls and canary.returncode == 0 and self.quota_used_up(canary.answer):
            return Run("missing", reason=f"{self.name}_quota")
        audit = (self.packet_record(canary.session, ACP_CANARY, word, launched["model"], canary.answer)
                 if canary.prompted and launched["model"] else None)
        if (canary.calls or canary.reason or canary.returncode != 0 or canary.stop != "end_turn"
                or canary.exit not in (0, None) or canary.overflow or canary.answer.strip() != word
                or canary.said != canary.answer
                or audit is None or audit["reason"] or not audit["read"]):
            return Run("missing", reason="acp_tool_capability_unverified")

        limit = left() - reserve
        if limit <= 0:
            return Run("timeout")
        out = turn(prompt, limit)
        if out.calls:  # asked for while the session started or the turn ran, before anything else decides
            return Run("ran", 0, violation=acp_tool_category(out.calls[0]), said=out.said)
        if out.overflow:  # streamed text past the kept part may hold a finding
            return Run("ran", 0, reason="said_overflow",
                       said=out.said + "\n(streamed text past the kept part was not read)")
        if out.outcome == "ineligible" or out.reason == "model_mismatch":
            # The canary's model was accepted; another one now is a binding
            # failure, whether before the prompt or after it.
            return Run("ran", 0, reason="model_mismatch", said=out.said)
        refused = acp_refused(out, self.name)
        if refused is not None:
            return refused
        run = Run(out.outcome, out.returncode, stderr=out.stderr, said=out.said)
        if out.exit is not None and (out.exit in INTERRUPT_CODES or out.exit == 129 or out.exit < 0):
            run.outcome, run.returncode = "interrupted", out.exit  # a signal ended it, during or after the turn
            return run
        if out.outcome == "timeout":
            # Before the prompt nothing was sent. After it, agy may have cut
            # the prompt or run a tool before it wrote either down: never a
            # fallback.
            if out.prompted:
                run.reason = "timeout_unaudited"
            return run
        if out.reason == "protocol_error":
            run.reason = "protocol_error"
            return run
        audit = self.packet_record(out.session, prompt, word, launched["model"], out.answer)
        if out.returncode != 0:
            return run  # the prompt itself failed: unclassified
        if out.exit not in (0, None):
            run.returncode = out.exit  # answered, then failed
            return run
        if out.stop != "end_turn" or out.reason:
            run.reason = "turn_incomplete"
            return run
        if audit["reason"]:
            run.reason = audit["reason"]
            return run
        if not audit["read"]:
            run.read_diff = False
            return run
        if out.said != out.answer:  # text streamed outside the answer the record holds
            run.reason = "stream_mismatch"
            return run
        run.completed, run.read_diff, run.answer = True, True, out.answer
        if out.exit is None:  # it answered, then did not exit: the answer stands
            meta["transport_tail_timeout"] = True
        return run


class Gemini(AcpClient):
    # Antigravity offers Gemini and other families; the session's model decides.
    name, binary = "gemini", "agy"
    args = ("acp", "--sandbox")  # shell commands restricted
    session_mode = "plan"  # a mitigation only: edits in other modes need no permission
    packet_ready = True
    packet_limit = AGY_PROMPT_LIMIT
    provider = "antigravity"
    quota_notice = AGY_QUOTA

    def packet_command(self, binary):
        # The project agent replaces the default one, which reads any file
        # without asking. An agent name agy cannot find falls back to the
        # default silently; the canary and the record catch that.
        return [binary, "acp", "--sandbox", "--agent", AGY_AGENT]

    def packet_workspace(self, work, word):
        folder = os.path.join(work, ".agents", "agents", AGY_AGENT)
        os.makedirs(folder, mode=0o700)
        write_private(os.path.join(folder, "agent.md"), AGY_AGENT_FILE.format(name=AGY_AGENT, word=word))

    def packet_record(self, session, prompt, word, model, answer):
        return agy_record(session, prompt, word, model, answer)


class Grok(AcpClient):
    name, binary = "grok", "grok"
    # The command-line permission mode outranks the user's config (which may
    # auto-approve), so every write asks and is refused; the read-only sandbox
    # blocks writes outside Grok's own home and temp dirs.
    args = ("--sandbox", "read-only", "--permission-mode", "dontAsk", "agent", "--no-leader", "stdio")
    # Packet input stays off: which tools Grok offers under its restriction
    # flags, whether it cuts a long prompt and what its session record holds
    # have not been observed on a signed-in CLI (slice-8e.md, "Grok").


class Dsh(Client):
    """dsh, headless. Opt-in: not in CLIENT_ORDER.

    dsh loads the user's own profile, so the runner cannot give it a
    credential-only home. A patch turns off every tool but read, glob and
    grep, the result pruner, the session-log upload and telemetry, keeps
    sessions, storage and spill files in the attempt's directory and pins the
    model config judged at snapshot; a composed config that still enables
    another tool plugin is skipped before launch. dsh starts in an empty
    directory (it reads a `.env` from where it starts) and reads the repository
    by path, in its read-only sandbox with approval requests never made. The
    verdict rests on the session record, which shows what the model was
    offered and ran, never on stdout, whose tool results are cut.

    With packet input (the packet controller) the file tools are off as
    well, so the reviewer has no tool: the patched config is dumped and
    checked before the prompt is sent, the prompt goes in on stdin, and the
    record must show it whole and no tool offered or used."""
    name = "dsh"

    def snapshot(self, limit: float = 0, binary: str = "dsh"):
        """With `limit` (packet input) both dumps share it; without, each dump
        gets DSH_PROBE_TIMEOUT, as the daily path always has."""
        scratch = scratch_dir("dsh-")
        try:
            os.makedirs(os.path.join(scratch, "work"))
            shared = bool(limit)
            limit = min(limit, DSH_PROBE_TIMEOUT) if limit else DSH_PROBE_TIMEOUT
            started = time.monotonic()
            # The profile as it is, without the runner's patch: a patch entry
            # replaces a plugin's whole config, so a patched dump would no
            # longer show the profile's own settings carried into the launch.
            done = dsh_dump([binary, "--profile", "headless", "--dump-config"], scratch, limit)
            composed = dsh_composed(done)
            # The shipped composition, without the user's layer or the patch,
            # in what is left of the same budget.
            if shared:
                limit -= time.monotonic() - started
                if limit <= 0:
                    raise OSError(f"dsh --dump-config took over {DSH_PROBE_TIMEOUT:.0f}s")
            shipped = dsh_dump([binary, "--profile", "headless", "--dump-default-config"], scratch, limit)
            default = dsh_composed(shipped)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        extra = dsh_extra_plugins(composed, default)
        if extra:
            raise Unavailable("boundary_unverified", extra)
        config = dsh_model_config(composed)
        if config is None:
            raise Unavailable("model_unresolved")
        return identity.family(config["model"]), config["model"], (config, dsh_plain(composed, "tool-fs"), default)

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        if context is not None and context.packet is not None:
            return self.run_packet(snapshot, context.packet.prompt, timeout, meta, context.deadline)
        config, fs = snapshot[:2]
        meta.update(model=config["model"], provider=config["provider"])
        home = scratch_dir("dsh-")
        try:
            patch = os.path.join(home, "patch.json")
            write_private(patch, dsh_patch(home, config, fs))
            work = os.path.join(home, "work")
            os.makedirs(work)
            env = git_environment()
            env.update(DSH_PERMISSION_MODE="read-only", PWD=work)
            env.pop("OLDPWD", None)
            cmd = ["dsh", "--profile", "headless", "--patch", patch, "--json",
                   "--permission-mode", "read-only", "--approval-policy", "never", "-"]
            run = run_child(cmd, prompt, work, env, timeout)
            seen, why = Coverage(""), ""
            run.completed, run.answer = False, ""
            if run.outcome == "ran":  # a killed run's record is never read
                # dsh resolves a relative path from its own working directory.
                run.completed, seen, run.answer, why = dsh_record(
                    os.path.join(home, "sessions"), prompt, config, (context or Context("")).diff_file, work)
        finally:
            shutil.rmtree(home, ignore_errors=True)
        run.read_diff, run.coverage = seen.complete(), seen.summary()
        if why:
            run.stderr = (run.stderr + f"\nccl: the session record does not prove the review: {why}").strip()
        return run

    def run_packet(self, snapshot, prompt: bytes, timeout, meta, deadline):
        """One turn with packet input: no file tool, the prompt on stdin, and
        the session record as the proof of what the turn received, was
        offered and ran. The patched-config dump and the turn share `timeout`
        and end by `deadline`. Setup failures raise OSError."""
        started = time.monotonic()
        config, fs, default = snapshot
        meta.update(model=config["model"], provider=config["provider"])
        binary = dsh_binary()
        if binary is None:
            return Run("missing", reason="dsh_client_not_found")

        def left() -> float:
            return min(timeout - (time.monotonic() - started), deadline - time.monotonic())

        if left() <= 0:
            return Run("timeout")
        home = scratch_dir("dsh-")
        try:
            return self._packet_turn(binary, home, config, fs, default, prompt, left)
        finally:
            with shielded():
                remove_home(home)  # it holds the session record, which quotes the packet

    def _packet_turn(self, binary, home, config, fs, default, prompt, left):
        patch = os.path.join(home, "patch.json")
        write_private(patch, dsh_patch(home, config, fs, packet=True))
        work = os.path.join(home, "work")
        os.makedirs(work)
        env = git_environment()
        env.update(DSH_PERMISSION_MODE="read-only", PWD=work)
        env.pop("OLDPWD", None)
        # Before any prompt is sent: the composition dsh will boot with the
        # patch loads no tool but the executor and pins the judged model.
        limit = min(DSH_PROBE_TIMEOUT, left())
        if limit <= 0:
            return Run("timeout")
        began = time.monotonic()
        dumped = run_child([binary, "--profile", "headless", "--patch", patch, "--dump-config"], b"", work, env, limit,
                           raw=True)
        if dumped.outcome == "interrupted":
            return Run("interrupted", dumped.returncode)
        if dumped.outcome == "timeout" or time.monotonic() - began >= limit:  # as in dsh_dump
            return Run("timeout")
        try:
            text = dumped.answer.decode("utf-8") if dumped.outcome == "ran" and dumped.returncode == 0 else None
        except (AttributeError, UnicodeDecodeError):
            text = None
        problem = dsh_packet_boundary(text, config, default, home)
        if problem:
            return Run("missing", reason="dsh_packet_boundary_unverified", diagnostic=problem[:200])
        budget = left()
        if budget <= 0:
            return Run("timeout")
        cmd = [binary, "--profile", "headless", "--patch", patch, "--json", "--permission-mode", "read-only",
               "--approval-policy", "never", "-"]
        with PromptPipe(prompt) as feed:  # no prompt byte in argv: an argument holds at most 128 KiB
            run = run_child(cmd, feed.reader, work, env, budget)
            drained = feed.consumed()
        if run.outcome == "missing":
            return Run("missing", reason="dsh_client_not_found")
        if run.outcome == "ran":
            run.stream, run.answer = run.answer, ""
        # A killed turn's record is read too: a tool in it still decides.
        record = dsh_packet_record(os.path.join(home, "sessions"))
        audit = dsh_packet_audit(record, prompt.decode("utf-8", "surrogateescape"), config)
        run.said = "\n".join(part for part in (audit["said"], dsh_stream_text(run.stream)) if part)
        run.violation = audit["violation"] or dsh_stream_violation(run.stream)
        if run.violation:
            return run
        if run.outcome == "timeout":
            # dsh batches its record writes, so a killed turn's record can end
            # before a tool request it made: only a turn that never started
            # (no record, nothing at all on the stream) may fall back.
            if record is not None or (run.stream or "").strip():
                run.reason = "timeout_unaudited"
            return run
        if run.outcome == "interrupted":
            return run
        if (audit["reason"] in ("invalid_record", "model_mismatch") or dsh_stream_damaged(run.stream)
                or (record is not None and dsh_stream_finals(run.stream) != [dsh_json(audit["final"])])):
            run.reason = audit["reason"] if audit["reason"] in ("invalid_record", "model_mismatch") else "invalid_record"
            return run
        if record is None:
            run.reason = "record_missing"
            return run
        run.read_diff = audit["read"] and drained
        # A typed failure falls back only for a turn that took the whole prompt off the pipe.
        run.failure = audit["failure"] if run.read_diff else ""
        if not drained:
            run.reason = "prompt_undrained"  # what the record shows is not what dsh read
            return run
        if audit["reason"]:
            run.reason = audit["reason"]
            return run
        run.completed, run.answer = bool(run.read_diff) and run.returncode == 0, audit["answer"]
        return run


def dsh_dump(cmd: list, scratch: str, limit: float) -> str:
    """The stdout of one config dump, run in its own process group from the
    scratch directory's `work`; the group is killed when it runs over
    `limit`. Raises OSError for a dump that did not finish with exit 0."""
    started = time.monotonic()
    done = run_child(cmd, b"", os.path.join(scratch, "work"), git_environment(), limit, raw=True)
    # A launcher that exited while a helper held its stdout past the limit
    # reads as ended once the reap drains the pipe: its output may be cut.
    if done.outcome == "timeout" or time.monotonic() - started >= limit:
        raise OSError(f"{cmd[-1]} took over {limit:.0f}s")
    if done.outcome != "ran" or done.returncode != 0:
        raise OSError(f"{cmd[-1]} exited {done.returncode}")
    try:
        return done.answer.decode("utf-8")
    except (AttributeError, UnicodeDecodeError) as exc:
        raise OSError(f"{cmd[-1]} printed text that is not UTF-8") from exc


def dsh_binary() -> Optional[str]:
    """`dsh` on PATH, absolute entries only: a relative one would run
    whatever `dsh` the caller's directory holds."""
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry)]
    found = shutil.which("dsh", path=os.pathsep.join(entries))
    return os.path.abspath(found) if found else None


def dsh_packet_boundary(text: Optional[str], config: dict, default: dict, home: str) -> str:
    """'' when the patched composition dsh dumped (`--patch ... --dump-config`)
    shows the whole packet patch in force: no `tool-*` plugin enabled but the
    executor, nothing naming MCP, every DSH_OFF plugin and both file tools
    off, the session-log upload off, the session, storage and spill roots in
    the attempt's directory `home`, no persona, no plugin the shipped
    composition `default` lacks or ships as another package, and the judged
    model pinned; else what is wrong. Only a literal `disabled: true` counts
    as off: a computed value may enable the plugin when dsh runs."""
    if text is None:
        return "the patched config could not be dumped"
    try:
        composed = dsh_composed(text)
    except ValueError as exc:
        return str(exc)
    grouped = [plugin for plugin, entry in composed.items() if entry.get("group") or isinstance(entry.get("config"), list)]
    if grouped:
        # A group row is enabled with all it holds, and the rows it holds are not checked here.
        return "group rows: " + ", ".join(sorted(grouped))
    enabled = [plugin for plugin, entry in composed.items() if entry.get("disabled") is not True and (
        (plugin.startswith("tool-") and plugin != DSH_EXECUTOR)
        or "mcp" in f"{plugin} {entry.get('name') or ''}".lower()
        or plugin in DSH_OFF + DSH_PACKET_OFF)]
    if enabled:
        return "still enabled: " + ", ".join(sorted(enabled))
    extra = dsh_extra_plugins(composed, default)
    if extra:
        return "not shipped: " + extra
    if dsh_plain(composed, "session-log-deepseek").get("enabled") is not False:
        return "the session-log upload is not off"
    for plugin, folder in DSH_PACKET_ROOTS.items():
        root = dsh_plain(composed, plugin).get("root")
        if root != os.path.join(home, folder):  # exactly where the record is read and the home removed
            return f"{plugin} keeps its files elsewhere"
    if dsh_plain(composed, "session-persistence-jsonl").get("compression") != "none":
        return "the session record is compressed"
    persona = dsh_plain(composed, "system-prompt")
    if persona.get("personaPrefix") or persona.get("personaSuffix") or (composed.get("system-prompt") or {}).get(
            "config") not in (None, {}):
        return "the system prompt carries a persona"
    pinned = dsh_model_config(composed)
    if pinned is None or (pinned.get("provider"), pinned.get("model")) != (config["provider"], config["model"]):
        return "the patched config pins another model"
    return ""


def dsh_packet_record(root: str) -> Optional[dict]:
    """The attempt's one session record: None when there is none; else
    {"raw": bytes or None}, None for more than one, one that is not a regular
    file, or one over DSH_RECORD_LIMIT. Nothing is followed through a link."""
    if not os.path.lexists(root):
        return None
    if os.path.islink(root) or not os.path.isdir(root):
        return {"raw": None}  # something is there that is not the record directory
    found, unreadable = [], []
    for top, dirs, files in os.walk(root, onerror=unreadable.append):  # never into linked directories
        found += [os.path.join(top, name) for name in files if name.startswith("session") and name.endswith(".jsonl")]
    if unreadable:
        return {"raw": None}  # a directory it could not list may hold the record
    if not found:
        return None
    if len(found) > 1:
        return {"raw": None}
    try:
        fd = os.open(found[0], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return {"raw": None}
    try:
        with os.fdopen(fd, "rb") as fh:
            if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                return {"raw": None}
            raw = fh.read(DSH_RECORD_LIMIT + 1)
    except OSError:
        return {"raw": None}
    return {"raw": None if len(raw) > DSH_RECORD_LIMIT else raw}


def dsh_packet_audit(record: Optional[dict], prompt: str, config: dict) -> dict:
    """Judge the session record of one dsh packet turn.

    violation: a request offering a tool, a tool call or result, or the
    sandbox or approval policy other than read-only and never once the turn
    started; reason: invalid_record (a line that is not a JSON object with a
    string `type`, a repeated key, compaction, an event of another turn, a
    second turn, a user message of a source other than the user's and dsh's
    own runtime note), model_mismatch (a request naming another provider or
    model), or turn_incomplete (no single `turn/end` that completed, or an
    event of the turn after it); read: exactly one user message from the
    user, holding exactly one text part equal to the prompt; failure: the
    class of a failed turn's typed error code, never from text; answer: the
    text of every assistant message; parsed: every line read."""
    out = {"violation": "", "reason": "", "read": False, "answer": "", "said": "", "failure": "", "parsed": False,
           "final": None}
    if record is None:
        return out
    try:
        text = record["raw"].decode("utf-8") if record["raw"] is not None else None
    except UnicodeDecodeError:
        text = None
    if text is None:
        out["reason"] = "invalid_record"
        return out
    events, damaged = [], False
    for line in text.split("\n"):  # a JSON string may hold U+2028 and other breaks
        if not line.strip():
            continue
        try:
            event = _strict(line)
        except (ValueError, RecursionError):
            damaged = True
            continue
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            damaged = True
            continue
        events.append(event)
    # dsh numbers every event after the session header from 0, in order: a
    # gap, a missing number or a later start is an event left out.
    numbered = events[1:] if events and events[0]["type"] == "session" and "seq" not in events[0] else events
    seqs = [event.get("seq") for event in numbered]
    if seqs != list(range(len(seqs))) or any(type(seq) is not int for seq in seqs):
        damaged = True
    sandbox = policy = None
    starts, prompts, requests, ends, texts, attempts = 0, 0, 0, [], [], []
    read, other_model, after_end, last_text, last_reason = False, False, False, "", None
    pinned = (config["provider"], config["model"])
    for event in events:
        kind = event["type"]
        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        turn = data.get("turn")
        if isinstance(turn, bool) or (turn is not None and turn != 1):
            damaged = True
        if event.get("surfaceOp", "append") != "append":
            damaged = True  # a positional rewrite of the history the request is built from
        if ends and kind in DSH_PACKET_TURN_EVENTS:
            after_end = True
        if not starts and kind in DSH_PACKET_TURN_EVENTS and kind != "turn/start":
            damaged = True  # the turn's content must sit inside its one turn
        if kind.startswith("compaction"):
            damaged = True
        elif kind == "request/context":
            if (data.get("provider"), data.get("model")) != pinned:
                other_model = True
        elif kind == "request/header":
            header = data.get("header") if isinstance(data.get("header"), dict) else {}
            tools = header.get("tools", [])  # a request offering no tool omits the field
            if tools != []:
                first = tools[0] if isinstance(tools, list) and tools else None
                out["violation"] = out["violation"] or dsh_tool(first.get("name") if isinstance(first, dict) else None)
            used = header.get("config") if isinstance(header.get("config"), dict) else {}
            requests += 1
            if not prompts:
                damaged = True  # a request before the prompt: its answer is not about the packet
            if (used.get("provider"), used.get("model")) != pinned:
                other_model = True
        elif kind == "tool/call":
            out["violation"] = out["violation"] or dsh_tool(data.get("name"))
        elif kind == "tool/result":
            out["violation"] = out["violation"] or "unrecognized tool"
        elif kind == "sandbox/mode":
            sandbox = data.get("mode")
            if starts and sandbox != "read-only":
                out["violation"] = out["violation"] or "sandbox"
        elif kind == "approval/policy":
            policy = data.get("policy")
            if starts and policy != "never":
                out["violation"] = out["violation"] or "sandbox"
        elif kind == "turn/start":
            starts += 1
            if sandbox != "read-only" or policy != "never":
                out["violation"] = out["violation"] or "sandbox"
        elif kind == "user/message":
            source = data.get("source") if isinstance(data.get("source"), dict) else {}
            if source.get("kind") == "user":
                prompts += 1
                content = data.get("content")
                read = (prompts == 1 and isinstance(content, list) and len(content) == 1
                        and isinstance(content[0], dict) and content[0].get("type") == "text"
                        and content[0].get("text") == prompt)
            elif source.get("kind") != "runtime-context":
                damaged = True
        elif kind == "assistant/attempt":
            # A response a failure cut off, which dsh may retry within the turn:
            # what it said is evidence, never part of a verdict.
            attempts.append(dsh_attempt_text(data.get("stream")))  # whole: bounded only as evidence
        elif kind == "assistant/message":
            if not prompts:
                damaged = True
            message = data.get("message") if isinstance(data.get("message"), dict) else {}
            other_model = other_model or dsh_other_model(message, pinned)
            parts = message.get("content") if isinstance(message.get("content"), list) else []
            texts.append("".join(part["text"] for part in parts if isinstance(part, dict)
                                 and part.get("type") == "text" and isinstance(part.get("text"), str)))
            last_text = texts[-1] or last_text
        elif kind == "turn/end":
            ends.append(data.get("reason") if isinstance(data.get("reason"), dict) else {})
            last_reason = data.get("reason")
    out["said"] = dsh_bounded("\n".join(part for part in attempts + texts if part))
    # What dsh's `--json` stream ends with: the turn's end reason and its last
    # nonempty answer (dsh-headless summarize).
    out["final"] = {"reason": last_reason, "text": last_text}
    if out["violation"]:
        return out
    if damaged or starts > 1:
        out["reason"] = "invalid_record"
        return out
    out["parsed"] = True
    if other_model:
        out["reason"] = "model_mismatch"
        return out
    out["read"] = read and prompts == 1
    inside = starts == 1 and len(ends) == 1 and not after_end
    if inside and ends[0].get("kind") == "error":
        # A failed turn: its typed code classifies it; an untyped one is a failed run.
        error = ends[0].get("error") if isinstance(ends[0].get("error"), dict) else {}
        if out["read"]:  # a typed failure falls back only for the turn that got the whole prompt
            out["failure"] = DSH_FAILURES.get(error.get("code"), "") if isinstance(error.get("code"), str) else ""
        out["reason"] = "run_failed" if out["read"] else "turn_incomplete"
        return out
    if not inside or requests == 0 or ends[0].get("kind") != "completed":
        out["reason"] = "turn_incomplete"
        return out
    if any(part.strip() for part in attempts):
        out["reason"] = "retried"  # dsh retried a cut answer: the turn's verdict is not one answer
        return out
    out["answer"] = "".join(texts)
    return out


def dsh_events(stream: str):
    """The JSON objects of dsh's `--json` stream, in order. A line that is not
    one, however deeply nested, is skipped here and left to
    dsh_stream_damaged."""
    for line in (stream or "").split("\n"):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(event, dict):
            yield event


def dsh_json(value) -> str:
    """A JSON value as compared across the record and the stream: `true` and
    `1` differ, as they do in JSON."""
    return json.dumps(value, sort_keys=True)


def dsh_stream_text(stream: str) -> str:
    """The text events of dsh's `--json` stream, at most DSH_SAID_LIMIT
    characters: what the reviewer said even when no record shows it."""
    said = []
    for event in dsh_events(stream):
        if event.get("type") == "text" and isinstance(event.get("text"), str):
            said.append(event["text"])
    return dsh_bounded("\n".join(said))


class _Pairs(list):
    """A JSON object's key-value pairs in order, repeated keys kept: never an
    array, which loads as a plain list."""


def dsh_stream_violation(stream: str) -> str:
    """The tool a `tool_call` or `tool_result` event of dsh's `--json` stream
    names, else ''. A line with a repeated key is read with every key; a line
    that is not an object is left to dsh_stream_damaged."""
    for line in (stream or "").split("\n"):
        try:
            pairs = json.loads(line, object_pairs_hook=_Pairs) if line.strip() else []
        except (ValueError, RecursionError):
            continue
        if isinstance(pairs, _Pairs) and any(key == "type" and value in ("tool_call", "tool_result")
                                             for key, value in pairs):
            return dsh_tool(next((value for key, value in pairs if key == "tool"), None))
    for event in dsh_events(stream):
        if event.get("type") in ("tool_call", "tool_result"):
            return dsh_tool(event.get("tool"))
    return ""


def dsh_stream_damaged(stream: str) -> bool:
    """Whether a line of dsh's `--json` stream is not a JSON object with
    unique keys: an unreadable or ambiguous line could be a tool event."""
    for line in (stream or "").split("\n"):
        if not line.strip():
            continue
        try:
            if not isinstance(_strict(line), dict):
                return True
        except (ValueError, RecursionError):
            return True
    return False


def dsh_stream_finals(stream: str) -> list:
    """The `final` events of dsh's `--json` stream, each as dsh_json of its
    reason and text, and None last when the stream does not end with one. A
    turn dsh finished prints exactly one, as its last line."""
    events = list(dsh_events(stream))
    finals = [dsh_json({"reason": event.get("reason"), "text": event.get("text")})
              for event in events if event.get("type") == "final"]
    return finals if events and events[-1].get("type") == "final" else finals + [None]


def dsh_bounded(text: str) -> str:
    """Text within DSH_SAID_LIMIT characters: a longer text keeps its head and
    its tail, so padding cannot push a finding out of the evidence."""
    if len(text) <= DSH_SAID_LIMIT:
        return text
    half = DSH_SAID_LIMIT // 2
    # The note keeps clipped text from reading as blank when padding fills
    # both ends: unread text before a failure holds the lane.
    return text[:half] + f"\n[ccl: {len(text) - 2 * half} characters not kept]\n" + text[-half:]


def dsh_attempt_text(stream) -> str:
    """The whole answer text in the compact stream of an `assistant/attempt`, as dsh
    joins it (@deepseek-ai/dsh-llm joinAssistantStreamText): every
    `text-chunks` record's `texts` and every raw `text-delta` chunk."""
    parts = []
    for record in stream if isinstance(stream, list) else ():
        if not isinstance(record, dict):
            continue
        if record.get("type") == "text-chunks" and isinstance(record.get("texts"), list):
            parts += [text for text in record["texts"] if isinstance(text, str)]
        elif record.get("type") == "chunk" and isinstance(record.get("chunk"), dict) \
                and record["chunk"].get("type") == "text-delta" and isinstance(record["chunk"].get("text"), str):
            parts.append(record["chunk"]["text"])
    return "".join(parts)


def dsh_tool(name) -> str:
    """A tool name fit for a result: one of dsh's file tools, else a fixed
    label, since a model-chosen name could carry text from the packet."""
    return name if name in DSH_TOOLS else "unrecognized tool"


def dsh_patch(home: str, config=None, fs=None, packet: bool = False) -> str:
    """The patch overlay for an attempt whose private directory is `home`
    (JSON, which dsh reads as YAML). An entry's config replaces the plugin's
    whole config, so the file tools keep the profile's own plain settings
    (read limits) with writing turned off; with packet input they are turned
    off instead. A launch pins the model config judged at snapshot."""
    files = dict(fs or {})
    files.update(read=True, readImage=False, write=False, edit=False, applyPatch=False)
    entries = ([{"id": name, "disabled": True} for name in DSH_PACKET_OFF] + [{"id": "system-prompt", "config": {}}]
               if packet else [{"id": "tool-fs", "config": files}])
    entries += [{"id": name, "disabled": True} for name in DSH_OFF]
    entries += [{"id": "session-log-deepseek", "config": {"enabled": False}},
                {"id": "storage-json", "config": {"root": os.path.join(home, "storage")}},
                {"id": "spill-local", "config": {"root": os.path.join(home, "spill")}},
                {"id": "session-persistence-jsonl",
                 "config": {"root": os.path.join(home, "sessions"), "compression": "none"}}]
    if config:
        entries.append({"id": "agent-default-model", "config": config})
    return json.dumps(entries)


class _Computed(str):
    """A `!!js` value in dsh's dumped config: worked out when dsh runs."""


def dsh_composed(text: str) -> dict:
    """The composed config dsh dumped, as {id: entry}, the last entry for an id
    winning. Computed (`!!js`) values are kept as such, never evaluated.
    Raises ValueError for a dump it cannot read."""
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("reading dsh's config needs PyYAML") from exc

    class Loader(yaml.SafeLoader):
        pass

    Loader.add_multi_constructor("tag:yaml.org,2002:js", lambda loader, suffix, node: _Computed(
        loader.construct_scalar(node) if isinstance(node, yaml.ScalarNode) else ""))
    try:
        entries = yaml.load(text, Loader=Loader)  # noqa: S506 - a SafeLoader subclass
    except yaml.YAMLError as exc:
        raise ValueError("dsh's config is not YAML") from exc
    if not isinstance(entries, list):
        raise ValueError("dsh's config is not a list of plugins")
    return {entry["id"]: entry for entry in entries if isinstance(entry, dict) and isinstance(entry.get("id"), str)}


def dsh_extra_plugins(composed: dict, default: dict) -> str:
    """The enabled plugins of the unpatched profile the patch does not turn off
    and does not account for: one the shipped
    composition lacks or ships as another package (the user's layer added or
    swapped it, and could add any tool or channel through it), an enabled
    `tool-*` plugin outside DSH_TOOL_PLUGINS, or one naming MCP. Checked
    against the shipped set, not a list of names to avoid, so a new channel
    the user's profile adds is refused before the prompt is sent; a profile
    changed after this check is caught afterwards, by the session record."""
    extra = []
    for plugin, entry in composed.items():
        if entry.get("disabled") is True or plugin in DSH_OFF:  # the patch turns DSH_OFF off
            continue
        shipped = default.get(plugin)
        label = f"{plugin} {entry.get('name') or ''}".lower()
        if (shipped is None or (entry.get("name") and entry.get("name") != shipped.get("name"))
                or (plugin.startswith("tool-") and plugin not in DSH_TOOL_PLUGINS) or "mcp" in label):
            extra.append(plugin)
    return ", ".join(sorted(extra))


def dsh_plain(composed: dict, plugin: str) -> dict:
    """The plain (not computed) scalar settings of one plugin's composed config."""
    config = (composed.get(plugin) or {}).get("config")
    if not isinstance(config, dict):
        return {}
    return {key: value for key, value in config.items()
            if not isinstance(value, _Computed) and isinstance(value, (str, int, float, bool))}


def dsh_model_config(composed: dict):
    """The plain values of `agent-default-model`'s config, or None unless its
    provider and model are plain strings. A computed value is dropped: the
    pinned launch then uses the plugin's default for it."""
    if (composed.get("agent-default-model") or {}).get("disabled") is True:
        return None
    plain = dsh_plain(composed, "agent-default-model")
    for key in ("provider", "model"):
        if not isinstance(plain.get(key), str) or not plain[key].strip():
            return None
    return plain


def dsh_record(root: str, prompt: str, config: dict, diff_file: str, cwd: str):
    """(completed, read_diff, answer, why) from the attempt's session records.

    The turn counts as completed only when there is exactly one record, every
    line of it parses, and it shows: one turn, started in the read-only
    sandbox with approval requests never made and never left them; a user
    message whose text block is exactly the prompt; every request naming the
    pinned provider and model and offering no tool but read, glob and grep; no
    answer naming another provider or model family; no other tool called; an
    assistant message with text after the last tool result; and a `turn/end`
    that completed, with nothing of the turn after it.
    `why` says what failed. The answer is that last assistant text; when the
    turn does not count it is everything any assistant message said, so a
    finding said before a failure still ends the run. Reads are read and grep
    calls on the diff with their full results, a result over one page not
    counting, as the prompt says."""
    seen, said, problems = Coverage(diff_file), [], []
    records = []
    for top, _dirs, files in os.walk(root):
        records += [os.path.join(top, name) for name in files if name.startswith("session") and name.endswith(".jsonl")]
    if len(records) != 1:
        problems.append(f"{len(records)} session records")
    events = []
    for record in sorted(records):
        try:
            text = Path(record).read_text(encoding="utf-8")
        except (OSError, ValueError):
            problems.append("a session record could not be read")
            continue
        for line in text.split("\n"):  # a JSON string may hold U+2028 and other breaks
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                problems.append("a session record line is not JSON")
                continue
            if isinstance(event, dict):
                events.append(event)
    sandbox = policy = None
    turns, ends, requests, prompted = 0, [], 0, False
    other, calls, last_result, last_answer, answer = set(), set(), -1, -1, ""
    wanted = prompt.strip()
    for index, event in enumerate(events):
        try:
            sandbox, policy, turns, requests, prompted, last_result, last_answer, answer = _dsh_event(
                index, event, ends, other, calls, seen, said, wanted, config, diff_file, cwd,
                (sandbox, policy, turns, requests, prompted, last_result, last_answer, answer))
        except (TypeError, AttributeError, ValueError, KeyError):
            other.add("a session record event of an unexpected shape")
    problems += sorted(other)
    if turns != 1:
        problems.append(f"{turns} turns")
    if not prompted:
        problems.append("no user message is the prompt")
    if not requests:
        problems.append("no model request")
    if len(ends) != 1 or ends[0][1] != "completed":
        problems.append("no single completed turn end")
    else:
        start = next((i for i, event in enumerate(events) if event.get("type") == "turn/start"), None)
        if start is None or any(event.get("type") in DSH_TURN_EVENTS for event in events[ends[0][0] + 1:]):
            problems.append("events of the turn after it ended")
        if start is None or any(event.get("type") in DSH_TURN_EVENTS and event.get("type") != "turn/start"
                                for event in events[:start]):
            problems.append("events of the turn before it started")
    if last_answer < last_result or not answer.strip():
        problems.append("no answer after the last tool result")
    if problems:
        return False, seen, "\n".join(said), "; ".join(problems)
    return True, seen, answer, ""


def dsh_other_model(message: dict, pinned: tuple) -> bool:
    """Whether an assistant message names another model than the pinned
    (provider, model): as its source, or, by family, as what answered."""
    source = message.get("source") if isinstance(message.get("source"), dict) else {}
    if source and (source.get("provider"), source.get("model")) != pinned:
        return True
    replay = source.get("replayState") if isinstance(source.get("replayState"), dict) else {}
    response = replay.get("response") if isinstance(replay.get("response"), dict) else {}
    # What a pi-ai adapter says the provider ran. dsh's native DeepSeek adapter
    # writes the requested model here, so for it this repeats the request
    # check: no record shows the model on the wire.
    return any(isinstance(response.get(key), str) and identity.family(response[key]) != identity.family(pinned[1])
               for key in ("model", "responseModel"))


def _dsh_event(index, event, ends, other, calls, seen, said, wanted, config, diff_file, cwd, state):
    """Fold one session record event into dsh_record's state; raises on a
    payload of an unexpected shape."""
    sandbox, policy, turns, requests, prompted, last_result, last_answer, answer = state
    kind = event.get("type")
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    turn = data.get("turn")
    if turns and isinstance(turn, int) and not isinstance(turn, bool) and turn != 1:
        other.add(f"an event of turn {turn}")
    if isinstance(kind, str) and kind.startswith("compaction"):
        other.add("a compaction event")
    if kind == "sandbox/mode":
        sandbox = data.get("mode")
        if turns and sandbox != "read-only":
            other.add(f"sandbox {sandbox} during the turn")
    elif kind == "approval/policy":
        policy = data.get("policy")
        if turns and policy != "never":
            other.add(f"approval policy {policy} during the turn")
    elif kind == "turn/start":
        turns += 1
        if sandbox != "read-only" or policy != "never":
            other.add(f"turn started with sandbox {sandbox} and approval policy {policy}")
    elif kind == "user/message":
        parts = data.get("content") if isinstance(data.get("content"), list) else []
        prompted = prompted or any(isinstance(part, dict) and isinstance(part.get("text"), str)
                                   and part["text"].strip() == wanted for part in parts)
    elif kind == "request/header":
        header = data.get("header") if isinstance(data.get("header"), dict) else {}
        used = header.get("config") if isinstance(header.get("config"), dict) else {}
        requests += 1
        if used.get("provider") != config["provider"] or used.get("model") != config["model"]:
            other.add(f"model {used.get('provider')}/{used.get('model')}")
        tools = header.get("tools", [])  # a request offering no tool omits the field
        if not isinstance(tools, list):
            other.add("a tool set that is not a list")
            tools = []
        for tool in tools:
            name = tool.get("name") if isinstance(tool, dict) else None
            if name not in DSH_TOOLS:
                other.add(f"tool {name} offered")
    elif kind == "tool/call":
        name, call = data.get("name"), data.get("callId")
        if name not in DSH_TOOLS:
            other.add(f"tool {name} called")
        try:
            given = json.loads(data.get("arguments") or "{}")
        except (TypeError, ValueError):
            given = {}
        if (name in ("read", "grep") and isinstance(call, str) and isinstance(given, dict)
                and names_file(given.get("file_path") or given.get("path"), diff_file, cwd)):
            calls.add(call)
    elif kind == "tool/result":
        last_result = index
        message = data.get("message") if isinstance(data.get("message"), dict) else {}
        call = message.get("toolCallId")
        if isinstance(call, str) and call in calls:
            calls.discard(call)  # one result per call
            output = _text(message.get("content"))
            if len(output.encode("utf-8", "surrogatepass")) <= CODEX_PAGE or "\n" not in output.strip():
                seen.add(output)
    elif kind == "assistant/message":
        message = data.get("message") if isinstance(data.get("message"), dict) else {}
        if dsh_other_model(message, (config["provider"], config["model"])):
            other.add("an answer from another model")
        text = "".join(part.get("text", "") for part in message.get("content") or ()
                       if isinstance(part, dict) and part.get("type") == "text"
                       and isinstance(part.get("text"), str))
        if text:
            said.append(text)
        last_answer, answer = index, text
    elif kind == "turn/end":
        reason = data.get("reason") if isinstance(data.get("reason"), dict) else {}
        ends.append((index, reason.get("kind")))
    return sandbox, policy, turns, requests, prompted, last_result, last_answer, answer


# Events of a packet turn: none may come before its turn/start or after its turn/end.
DSH_PACKET_TURN_EVENTS = ("turn/start", "step/start", "step/end", "system/message", "user/message", "request/header",
                          "request/context", "assistant/message", "assistant/attempt", "tool/call", "tool/result")
# After the turn ends nothing of the turn may follow.
DSH_TURN_EVENTS = ("turn/start", "step/start", "user/message", "request/header", "assistant/message",
                   "tool/call", "tool/result")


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


# A character that would make a relative path part of a longer one, so
# `sub/../change.diff` and `../change.diff.orig` do not name `../change.diff`.
PATH_CHAR = r"[\w./~$*?{}\[\]-]"


def mentions_file(text, diff_file: str, cwd: str = "") -> bool:
    """Whether a shell command names the saved diff: by its full path, or by
    its path from `cwd`, the directory the reviewer was started in, standing
    as a whole path (a leading `./` aside). Nothing the reviewer typed is run
    or looked up, so a `cd` in the command is not followed; the name only
    selects an output, which then counts by the diff lines it holds."""
    if not diff_file or not isinstance(text, str):
        return False
    if any(form in text for form in {diff_file, os.path.realpath(diff_file)}):
        return True
    if not cwd:
        return False
    forms = set()
    for target, start in ((diff_file, cwd), (os.path.realpath(diff_file), os.path.realpath(cwd))):
        try:
            forms.add(os.path.relpath(target, start))
        except ValueError:  # no relative path between them
            pass
    return any(re.search(rf"(?<!{PATH_CHAR})(?:\./)?{re.escape(form)}(?!{PATH_CHAR})", text) for form in forms)


def codex_turn(stream: str, diff_file: str, cwd: str = ""):
    """(completed, read_diff) from `codex exec --json`: the last turn event must
    be `turn.completed` (a top-level `error` is a retried stream failure), and
    commands that name the diff and exited 0 must have printed all of it. `cwd`
    is the directory Codex was started in, for a diff named relative to it."""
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
                    and mentions_file(item.get("command"), diff_file, cwd)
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


# Packet input and consult (Claude). Isolation is read from the stream Claude
# emits, with parse_probe_result.py's own shape rules, so the drift and
# vocabulary policy in scripts/AGENTS.md lives in one place. Routing reads the
# sets that parser returns, never a reason string.
CLAUDE_REQUIRED = ("--tools", "--strict-mcp-config", "--mcp-config", "--setting-sources", "--safe-mode",
                   "--output-format", "--verbose", "--json-schema")
CLAUDE_REPOSITORY = ("--add-dir", "--permission-mode")
CLAUDE_PACKET_TOOLS = ("structuredoutput",)
CLAUDE_CONSULT_TOOLS = ("read", "grep", "glob", "structuredoutput")
_PROBE = {}


def probe_parser(path: Optional[Path] = None) -> ModuleType:
    """parse_probe_result.py, loaded by path (another copy for the policy matrix)."""
    path = path or Path(__file__).resolve().parent / "parse_probe_result.py"
    key = str(path)
    if key not in _PROBE:
        _PROBE[key] = _load_by_path(path, "ccl_parse_probe_result", (
            "init_surface_state", "init_declared_tools", "invoked_tool_names", "envelope_structurally_clean",
            "loads_strict",
            "api_status_int", "is_truthy_error", "envelope_error_values", "has_auth_marker", "QUOTA",
            "safe_identifier"))
    return _PROBE[key]


class PromptPipe:
    """A prompt fed to a child through a pipe, with proof that it was read.

    A writer thread puts the prompt into the pipe and closes its end, so the
    child sees end of input; this side keeps the read end open, so a child
    that stops reading never breaks the writer early, and afterwards the
    unread byte count (FIONREAD) shows whether anything was left. consumed()
    is True only when the writer got every byte in and none was left."""

    def __init__(self, prompt: bytes):
        import threading
        self.prompt = prompt
        read_fd, self._write_fd = os.pipe()
        os.set_blocking(self._write_fd, False)
        self.reader = os.fdopen(read_fd, "rb", buffering=0)
        self._written = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._write, daemon=True)

    def _write(self):
        import select
        try:
            room = select.poll()  # not select(), which refuses descriptors past 1023
            room.register(self._write_fd, select.POLLOUT)
            view = memoryview(self.prompt)
            while view and not self._stop.is_set():
                # Wait for room, but never past the turn: a descendant that holds
                # the read end and never reads must not keep this thread alive.
                if room.poll(200):
                    try:
                        view = view[os.write(self._write_fd, view):]
                    except BlockingIOError:
                        continue
            self._written = not view
        except OSError:
            pass
        finally:
            os.close(self._write_fd)

    def __enter__(self):
        self._thread.start()
        return self

    def consumed(self) -> bool:
        import fcntl
        import termios
        self._thread.join(timeout=0.5)
        if not self._written:
            return False
        unread = bytearray(4)
        try:
            fcntl.ioctl(self.reader.fileno(), termios.FIONREAD, unread)
        except OSError:
            return False
        return int.from_bytes(unread, sys.byteorder) == 0

    def __exit__(self, *exc):
        with shielded():
            self._stop.set()
            self.reader.close()
            self._thread.join(timeout=5)


def claude_binary() -> Optional[str]:
    """`claude` on PATH, absolute entries only: a relative one would run
    whatever `claude` the caller's directory holds."""
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry)]
    found = shutil.which("claude", path=os.pathsep.join(entries))
    return os.path.abspath(found) if found else None


def claude_help_flags(text: str) -> set:
    """The flags a help text lists, read as tokens (`--tools,` and `--tools=x` count)."""
    return {token.rstrip(",").split("=", 1)[0] for token in (text or "").split() if token.startswith("--")}


def claude_plugin_ok(root: str) -> bool:
    """Whether the CCL plugin at `root` declares nothing but its skills: a
    regular manifest file (not a link) with `skills` at ./skills and no
    agents, commands, hooks or MCP servers, which would add surfaces the
    pinned tool set does not describe."""
    path = os.path.join(root, ".claude-plugin", "plugin.json")
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return False
        manifest = json.loads(_regular_bytes(path))
    except (OSError, ValueError):
        return False
    return (isinstance(manifest, dict) and not {"agents", "commands", "hooks", "mcpServers"} & set(manifest)
            and manifest.get("skills") in ("./skills", "./skills/"))


# Auth failures stated as text the parser's marker list does not hold.
CLAUDE_AUTH_TEXT = re.compile(r"failed to authenticate|api error:\s*401\b", re.IGNORECASE)


def _api_status(event: dict):
    """A result's `api_error_status`: None when absent or null, the number
    when it is a whole number (or its digits), else -1: present but no status
    a reader can trust, never rounded into one."""
    value = event.get("api_error_status")
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,3}", value.strip()):
        return int(value.strip())
    return -1


# The content blocks a turn may hold. Any other block (a server-side tool, a
# tool result of a kind the turn did not call) is activity the audit cannot
# bound, so it is a violation, named by its type.
CLAUDE_BLOCKS = {"assistant": ("text", "thinking", "redacted_thinking", "tool_use"),
                 "user": ("text", "tool_result")}


def _outside(value, scope: str) -> bool:
    """Whether a path a read tool was given resolves outside `scope`, read as
    the CLI reads it (trimmed, `~` expanded); a value that is no path at all
    (an embedded NUL) counts as outside."""
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        value = os.path.expanduser(value.strip())
        path = os.path.realpath(value if os.path.isabs(value) else os.path.join(scope, value))
        root = os.path.realpath(scope)
    except (ValueError, OSError):
        return True
    return path != root and not path.startswith(root.rstrip(os.sep) + os.sep)


def _glob_base(pattern) -> str:
    """The directory an absolute or `~` glob pattern searches from."""
    if not isinstance(pattern, str) or not pattern.strip().startswith(("/", "~")):
        return ""
    base = re.split(r"[*?\[{]", pattern.strip(), maxsplit=1)[0]
    return base if base.endswith("/") else os.path.dirname(base) or "/"


def claude_packet_turn(stream: str, stderr: str = "", cut: bool = False, expected=CLAUDE_PACKET_TOOLS,
                       parser: Optional[ModuleType] = None, scope: str = "") -> dict:
    """The audit below, and an unreadable stream if a record breaks it."""
    try:
        return _claude_packet_turn(stream, stderr, cut, expected, parser, scope)
    except Exception:  # a record shaped so the audit cannot read it
        return {"violation": "", "reason": "invalid_event_stream", "failure": "", "said": "", "answer": "",
                "completed": False, "model": ""}


def _claude_packet_turn(stream: str, stderr: str, cut: bool, expected, parser: Optional[ModuleType],
                        scope: str) -> dict:
    """Audit a turn's `claude --output-format stream-json` stream.

    Returns `violation` (a declared or invoked tool outside `expected`, a
    non-empty MCP server list, an unsafe permission mode or permission
    denials; it decides first), `reason` (why the turn is no answer:
    invalid_event_stream, init_unverifiable, no_init, init_drift,
    lifecycle_failed, incomplete), `failure` (quota or auth, from transport
    fields only), `said` (what the reviewer wrote, concern evidence only),
    `model` (the model that answered, else the one the init reports),
    `answer` and `completed`. With `scope` (a repository consult) a read
    tool given a path outside it is a violation too.

    Every line must be one JSON object without duplicate keys; with `cut` (a
    killed run) only a last line that does not parse at all is excused. A
    verdict needs a final result that says success positively (subtype
    `success`, `is_error` false, no API status), completed, and ended on a
    turn end or the structured-output call. Drift (an unrecognized surface
    or authority field, nothing breached) is reported only for a turn that
    otherwise completed."""
    probe = parser or probe_parser()
    result = {"violation": "", "reason": "", "failure": "", "said": "", "answer": "", "completed": False,
              "model": ""}
    lines = stream.split("\n")
    if cut and not stream.endswith("\n"):
        try:  # a last line that parses is a whole record, judged as one
            json.loads(lines[-1])
        except (ValueError, RecursionError):
            lines = lines[:-1]
    events, loose = [], []
    for line in lines:
        if not line.strip():
            continue
        try:
            event = probe.loads_strict(line)
        except (ValueError, RecursionError):
            event = None
        if isinstance(event, dict):
            events.append(event)
        else:
            loose.append(line)  # judged after the boundary: a damaged line must not hide a tool
    inits = [event for event in events if event.get("type") == "system" and event.get("subtype") == "init"]
    results = [event for event in events if event.get("type") == "result"]
    final = results[-1] if results else None
    for event in inits:
        if isinstance(event.get("model"), str) and event["model"]:
            result["model"] = event["model"]
    answering = ""
    for event in events:  # the model that answered outranks the one the init named
        message = event.get("message") if event.get("type") == "assistant" else None
        if isinstance(message, dict) and isinstance(message.get("model"), str) and message["model"]:
            result["model"] = message["model"]
            content = message.get("content") if isinstance(message.get("content"), list) else []
            if any(isinstance(block, dict) and block.get("name") == "StructuredOutput" for block in content):
                answering = message["model"]
    result["model"] = answering or result["model"]  # the message that gave the verdict decides

    # What the reviewer said, as concern evidence: its text, and the findings
    # of any structured answer, not the verdict's shape (a clean answer's
    # concern_results must not read as evidence, or every unverifiable run
    # would stop the lane). A result's text repeats a structured answer whole,
    # so only a prose result's text counts.
    said = []

    def stated(answer) -> None:
        if isinstance(answer, dict) and isinstance(answer.get("answer"), str):
            said.append(answer["answer"])  # a consult's answer is what it said
        findings = answer.get("findings") if isinstance(answer, dict) else answer
        for item in findings if isinstance(findings, list) else [findings] if findings else []:
            if isinstance(item, dict) and "file" in item:  # severity, file:line, what fails: one line
                said.append(" ".join(str(part) for part in (
                    item.get("severity") or "finding", f"{item.get('file')}:{item.get('line')}",
                    item.get("failure_path") or "", item.get("smallest_fix") or "") if part))
            if not (isinstance(item, dict) and set(item) <= {"severity", "file", "line", "failure_path",
                                                               "smallest_fix"}):
                said.append(json.dumps(item, ensure_ascii=False))  # whatever else it holds, on one line

    for event in events:
        message = event.get("message") if event.get("type") == "assistant" else None
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else ():
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                said.append(block["text"])
            elif isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "StructuredOutput":
                stated(block.get("input"))
    for event in results:
        if isinstance(event.get("structured_output"), dict):
            stated(event["structured_output"])
        elif isinstance(event.get("result"), str):
            said.append(event["result"])
    result["said"] = "\n".join(part for part in said if part.strip())

    # Transport failures: stderr, lines that are not JSON, and the status and
    # text of a result that does not say success. Never what the model wrote.
    surface, statuses = [stderr, *loose], []
    for event in results:
        status = _api_status(event)
        if event.get("is_error") is not False or event.get("subtype") != "success" or status is not None:
            statuses.append(status)
            surface += [event.get("result") if isinstance(event.get("result"), str) else "",
                        *probe.envelope_error_values(event)]
    text = "\n".join(part for part in surface if part)
    if 429 in statuses or probe.QUOTA.search(text):
        result["failure"] = "quota"
    elif 401 in statuses or probe.has_auth_marker(text) or CLAUDE_AUTH_TEXT.search(text):
        result["failure"] = "auth"

    # The boundary, over every event, even when the init cannot be read whole.
    expected = set(expected)
    invoked = probe.invoked_tool_names(events)
    declared = probe.init_declared_tools(events)
    try:
        state = probe.init_surface_state(events)
    except Exception:  # a malformed init value the parser cannot read
        state = "unreadable"
    breach = sorted(invoked - expected) + sorted((declared or set()) - expected)
    calls = set()
    for event in events:
        kind_of_event = event.get("type") if isinstance(event.get("type"), str) else ""
        message = event.get("message") if kind_of_event in CLAUDE_BLOCKS else None
        for block in message.get("content") if isinstance(message, dict) and isinstance(
                message.get("content"), list) else ():
            kind = block.get("type") if isinstance(block, dict) else None
            if not isinstance(kind, str):
                breach.append("block:invalid")  # nothing of a wrongly typed block is reported
            elif kind not in CLAUDE_BLOCKS[kind_of_event]:
                breach.append(f"block:{kind}")
            elif kind == "tool_use":
                calls.add(block.get("id"))
                given = block.get("input") if isinstance(block.get("input"), dict) else {}
                if scope and (any(_outside(given.get(key), scope) for key in ("file_path", "path"))
                              or _outside(_glob_base(given.get("pattern")), scope)):
                    breach.append("outside_scope")
            elif kind == "tool_result" and block.get("tool_use_id") not in calls:
                breach.append("orphan_tool_result")
    if isinstance(state, tuple):
        missing, nonempty, declared_set, unknown, unsafe, unverifiable = state
        breach += sorted(nonempty) + sorted(unsafe)
        if not missing and not breach and declared_set != expected:
            breach.append("missing:" + ",".join(sorted(expected - declared_set)))
    if any(event.get("permission_denials") for event in results):
        breach.append("permission_denials")
    if breach:
        result["violation"] = probe.safe_identifier(breach[0])
        return result
    # A startup failure prints before any event and before any record; a line
    # that looks like a record but does not parse may have held a tool.
    startup = not events and not any("{" in line for line in loose)
    if loose and not (result["failure"] and startup):
        result["reason"] = "invalid_event_stream"
        return result
    if events and (not inits or not isinstance(state, tuple) or state[0]):
        result["reason"] = "init_unverifiable"  # a turn got past startup without proving its isolation
        return result
    if not inits:
        result["reason"] = "no_init"
        return result
    try:
        if final is None:
            result["reason"] = "incomplete"
        elif final.get("subtype") != "success" or final.get("is_error") is not False or _api_status(final) is not None:
            result["reason"] = "lifecycle_failed"
        else:
            structured = final.get("structured_output")
            answer = (json.dumps(structured, ensure_ascii=False) if isinstance(structured, dict)
                      else final.get("result") if isinstance(final.get("result"), str) else "")
            if (not probe.envelope_structurally_clean(final, "", stderr, ignore_reply_text=True)
                    or final.get("terminal_reason") not in (None, "completed")
                    # A structured answer ends its turn on the StructuredOutput call.
                    or final.get("stop_reason") not in (None, "end_turn", "tool_use") or not answer.strip()):
                result["reason"] = "incomplete"
            else:
                result["answer"] = answer
    except Exception:  # result metadata the parser cannot read
        result["reason"], result["answer"] = "incomplete", ""
    if result["reason"]:
        return result
    if state[3] or state[5]:  # an unrecognized surface or authority field, and nothing breached
        result["reason"], result["answer"] = "init_drift", ""
        return result
    result["completed"] = True
    return result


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
    so a finding said before the cut still ends the run. A completed tool the
    agent's permissions deny means those permissions did not hold, so that
    turn does not count as finished either."""
    last_reason, seen, step_text, said, forbidden = None, Coverage(diff_file), [], [], False
    for event in _events(stream):
        part = event.get("part") if isinstance(event.get("part"), dict) else {}
        kind = event.get("type")
        if kind == "step_start":
            if step_text:
                said.append("".join(step_text))
            step_text, last_reason = [], None  # a step without its own finish did not finish
        elif kind == "text" and isinstance(part.get("text"), str):
            step_text.append(part["text"])
        elif kind == "tool_use":
            state = part.get("state") if isinstance(part.get("state"), dict) else {}
            given = state.get("input") if isinstance(state.get("input"), dict) else {}
            if state.get("status") == "completed" and part.get("tool") not in OPENCODE_TOOLS:
                forbidden = True
            elif part.get("tool") in ("read", "grep") and state.get("status") == "completed" and names_file(
                    given.get("filePath") or given.get("path"), diff_file, cwd):
                seen.add(state.get("output"))
        elif kind == "step_finish":
            last_reason = part.get("reason")
        elif kind == "error":
            last_reason = "error"
    completed = last_reason == "stop" and not forbidden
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


CLIENTS = {client.name: client for client in (Codex(), Claude(), OpenCode(), Kimi(), Gemini(), Grok(), Dsh())}


# Process control.

def _decoded(value) -> str:
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or "")


def run_child(cmd: list, stdin, cwd: str, env: dict, timeout: float, raw: bool = False) -> Run:
    """Run one reviewer in its own process group and reap whatever it leaves.

    `stdin` is text, bytes passed through unchanged, or an open file the
    child reads itself (packet input: its offset afterwards shows how much
    the child read). An interrupt is deferred while the child starts and while it is reaped, so
    a signal between its start and the wait, or a second one during the
    reap, cannot leave it running. A run that timed out or was interrupted
    keeps its output in `stream`, never as an answer. With `raw` (bytes
    `stdin`) a run that ended keeps its stdout as bytes in `answer`."""
    proc = None
    try:
        with shielded():
            from_file = hasattr(stdin, "fileno")
            proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=stdin if from_file else subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=isinstance(stdin, str), start_new_session=True)
    except OSError as exc:
        return Run("missing", stderr=str(exc))
    except (Interrupted, KeyboardInterrupt):  # Ctrl-C before a caller installed its handler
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
    except (Interrupted, KeyboardInterrupt):
        with shielded():
            reap(proc)
        raise
    else:
        with shielded():
            reap(proc)  # descendants left in the reviewer's group
    out, err = (out if raw and isinstance(out, bytes) else _decoded(out)), _decoded(err)
    if proc.returncode in INTERRUPT_CODES or proc.returncode < 0:
        out = _decoded(out)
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
SCRATCH_PREFIXES = ("acp-copy-", "acp-packet-", "claude-work-", "codex-home-", "diff-", "dsh-", "kimi-home-",
                    "opencode-", "orca-answer-")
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


KIMI_CANARY = "Reply with the single word OK."  # the canary turn's whole prompt: no candidate byte
KIMI_NO_TOOL = "ccl-packet-no-tool"  # the packet allowlist's one entry, a name no tool has
KIMI_CANARY_TIMEOUT = 60  # seconds for the canary turn
KIMI_TEARDOWN = 12  # seconds kept from a packet turn's budget for cancel, kill and reader joins
KIMI_RECORD_LIMIT = 16 * 1024 * 1024  # bytes of one session record
KIMI_SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")
# What the wrapper read from a failed run's stderr, never from the model's text.
KIMI_LOCK = re.compile(r"Unable to prepare OAuth refresh lock.*(EPERM|EACCES)|operation not permitted.*oauth refresh "
                       r"lock|permission denied.*oauth refresh lock", re.IGNORECASE)
KIMI_EMFILE = re.compile(r"EMFILE|too many open files", re.IGNORECASE)
# A bare 429 is not enough: a decode error at byte offset 429 is no quota.
KIMI_QUOTA = re.compile(r"too many requests|rate.?limit|quota|(?:status|http|code)\D{0,5}429(?!\d)", re.IGNORECASE)
KIMI_AUTH = re.compile(r"unauthori[sz]ed|authentication|login|required credential", re.IGNORECASE)
ACP_AUTH_REQUIRED = -32000  # ACP's error code for a request that needs authentication


def kimi_binary() -> Optional[str]:
    """The Kimi Code CLI: `KIMI_BIN` when it names an absolute executable file
    (set but not that: none); else `kimi` on PATH, absolute entries only; else
    `bin/kimi` in the source home or in ~/.kimi-code."""
    named = os.environ.get("KIMI_BIN")
    if named is not None:
        return named if os.path.isabs(named) and os.path.isfile(named) and os.access(named, os.X_OK) else None
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry)]
    found = shutil.which("kimi", path=os.pathsep.join(entries))
    if found:
        return os.path.abspath(found)
    for home in (kimi_source(), Path.home() / ".kimi-code"):
        candidate = home / "bin" / "kimi"
        if candidate.is_absolute() and candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def remove_home(home: str) -> None:
    """Remove a private home; directories the CLI left read-only are made
    writable first (never following a link), so the record does not stay."""
    if os.path.islink(home):
        os.unlink(home)  # replaced by a link: remove the link, touch nothing it points at
        return
    shutil.rmtree(home, ignore_errors=True)
    if not os.path.lexists(home):
        return
    try:
        os.chmod(home, 0o700)  # an unreadable home cannot be walked
    except OSError:
        pass
    for root, dirs, _ in os.walk(home):
        for name in dirs:
            path = os.path.join(root, name)
            if not os.path.islink(path):
                try:
                    os.chmod(path, 0o700)
                except OSError:
                    pass
    try:
        os.chmod(home, 0o700)
    except OSError:
        pass
    shutil.rmtree(home, ignore_errors=True)


def kimi_models(kept: list) -> dict:
    """alias -> the model id its `[models.<alias>]` entry selects, from the
    carried config subset (an alias with no entry maps to nothing)."""
    try:
        import tomllib
        data = tomllib.loads("\n".join(kept))
    except (ImportError, ValueError):
        return {}
    table = data.get("models")
    return {alias: entry["model"] for alias, entry in (table.items() if isinstance(table, dict) else ())
            if isinstance(entry, dict) and isinstance(entry.get("model"), str) and entry["model"]}


def kimi_refused(out) -> Optional[Run]:
    """The Run for an ACP turn that ended before its prompt was sent, else
    None. Nothing is read from stderr here but the OAuth refresh lock and
    EMFILE: a startup message can hold any number."""
    if out.prompted or out.outcome == "timeout":
        return None
    if out.exit is not None and (out.exit in INTERRUPT_CODES or out.exit == 129 or out.exit < 0):
        return Run("interrupted", out.exit)  # a signal, not a missing capability
    if out.outcome == "ineligible":
        return Run("missing", reason="kimi_session_model_mismatch")
    if KIMI_LOCK.search(out.stderr):
        return Run("ran", 1, failure="auth_path")
    if out.code == ACP_AUTH_REQUIRED:
        return Run("ran", 1, failure="auth")
    if out.reason == "protocol_version":
        return Run("missing", reason="kimi_protocol_unsupported")
    if KIMI_EMFILE.search(out.stderr):
        return Run("ran", 1, failure="resource")
    return Run("missing", reason="kimi_acp_unsupported")  # no ACP agent answered


def acp_binary(name: str) -> Optional[str]:
    """An ACP client's CLI: `name` on PATH, absolute entries only."""
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry)]
    found = shutil.which(name, path=os.pathsep.join(entries))
    return os.path.abspath(found) if found else None


def acp_tool_category(name) -> str:
    """What an ACP tool request did, in a fixed word: a tool's title can carry
    text from the packet, which must not reach the result."""
    title = str(name or "").split(" ", 1)[0].lower()
    for category, titles in ACP_TOOL_CATEGORIES.items():
        if title in titles:
            return category
    return "unrecognized tool"


def acp_refused(out, name: str) -> Optional[Run]:
    """The Run for an ACP packet turn that ended before its prompt was sent,
    else None: nothing of the candidate reached the agent."""
    if out.prompted or out.outcome == "timeout":
        return None
    if out.exit is not None and (out.exit in INTERRUPT_CODES or out.exit == 129 or out.exit < 0):
        return Run("interrupted", out.exit)  # a signal, not a missing capability
    if out.outcome == "ineligible":
        return Run("ineligible", reason=out.reason)
    if out.code == ACP_AUTH_REQUIRED:
        return Run("ran", 1, failure="auth")
    return Run("missing", reason=f"{name}_acp_unsupported")  # no ACP agent answered


def wire_fields(data: bytes) -> list:
    """One protobuf message in wire format as (field, wire type, value):
    bytes for a length-delimited field, an int for a varint. Raises
    ValueError for anything else: groups, a cut field, field 0 or a field
    number or varint out of range, more than WIRE_FIELD_LIMIT fields."""
    fields, i = [], 0

    def varint(i):
        value = shift = 0
        while True:
            if i >= len(data) or shift > 63:
                raise ValueError("cut varint")
            byte = data[i]
            value |= (byte & 0x7F) << shift
            i, shift = i + 1, shift + 7
            if not byte & 0x80:
                if value >= 1 << 64:
                    raise ValueError("varint out of range")
                return value, i

    while i < len(data):
        if len(fields) >= WIRE_FIELD_LIMIT:
            raise ValueError("too many fields")
        key, i = varint(i)
        number, kind = key >> 3, key & 7
        if not 0 < number < 1 << 29:
            raise ValueError("field number out of range")
        if kind == 0:
            value, i = varint(i)
        elif kind == 1 or kind == 5:
            size = 8 if kind == 1 else 4
            if i + size > len(data):
                raise ValueError("cut fixed field")
            value, i = data[i:i + size], i + size
        elif kind == 2:
            size, i = varint(i)
            if i + size > len(data):
                raise ValueError("cut field")
            value, i = data[i:i + size], i + size
        else:
            raise ValueError(f"wire type {kind}")
        fields.append((number, kind, value))
    return fields


def _only(fields: list, number: int, kind: int = 2):
    """The value of a field that occurs exactly once with that wire type."""
    found = [value for field_number, field_kind, value in fields if field_number == number]
    if len(found) != 1 or [k for n, k, _ in fields if n == number] != [kind]:
        raise ValueError(f"field {number}")
    return found[0]


def agy_trailer(text: bytes) -> bool:
    """Whether what follows the user request is only agy's own metadata, as
    agy 1.5.24 writes it: the local time, then the model the session picked."""
    rest = text
    for tag, body in AGY_TRAILER:
        head, tail = b"\n<" + tag + b">\n", b"\n</" + tag + b">"
        if not rest.startswith(head):
            continue
        end = rest.find(tail, len(head))
        if end < 0 or not body.fullmatch(rest[len(head):end]):
            return False
        rest = rest[end + len(tail):]
    return rest in (b"", b"\n")


def agy_record(session, prompt: str, word: str, model: str, answer: str) -> dict:
    """What agy's own record says of one packet session.

    agy 1.5.24 keeps a session in ~/.gemini/antigravity-cli/conversations/
    <sessionId>.db: `steps` (a turn with no tool is a user step 14 and a
    response step 15) and `gen_metadata`, one row per generation holding the
    model request in protobuf wire format: 1.1 the system prompt, 1.2 the
    messages (2 role, 3 text), 1.8 the declared tools (1 name), 1.19 the
    model, without its effort suffix. Returns `reason` ("" or
    `record_missing`, `invalid_record`, `model_mismatch`) and `read`: the one
    generation received the whole prompt and nothing else but agy's own
    metadata, from the agent with the packet word, offered no tool but
    `manage_task`, on the session's model, and answered what the stream said."""
    result = {"reason": "", "read": False}
    if not isinstance(session, str) or not AGY_SESSION.fullmatch(session):
        return dict(result, reason="invalid_record")
    path = Path.home() / ".gemini" / "antigravity-cli" / "conversations" / f"{session}.db"
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return dict(result, reason="record_missing")
    except OSError:
        return dict(result, reason="invalid_record")
    size = info.st_size if stat.S_ISREG(info.st_mode) else None
    try:
        log = os.lstat(f"{path}-wal")
        size = size + log.st_size if size is not None and stat.S_ISREG(log.st_mode) else None
    except FileNotFoundError:
        pass
    except OSError:
        size = None
    if size is None or size > AGY_RECORD_LIMIT:
        return dict(result, reason="invalid_record")
    try:
        db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=1)
        try:
            steps = [row[0] for row in db.execute("select step_type from steps order by idx")]
            rows = [row[0] for row in db.execute("select data from gen_metadata order by idx")]
        finally:
            db.close()
    except (sqlite3.Error, OSError, ValueError):
        return dict(result, reason="invalid_record")
    if steps != [AGY_USER_STEP, AGY_RESPONSE_STEP] or len(rows) != 1 or not isinstance(rows[0], bytes):
        return dict(result, reason="invalid_record")  # a tool step, another turn, another generation
    try:
        request = wire_fields(_only(wire_fields(rows[0]), 1))
        if any(number in (2, 8) and kind != 2 for number, kind, _ in request):
            raise ValueError("message or tool not a message")
        system = _only(request, 1)
        if [number for number, _, _ in request].count(2) != 2 or [n for n, _, _ in request].count(8) > AGY_TOOL_LIMIT:
            raise ValueError("not one exchange")  # counted before any nested message is decoded
        messages = [wire_fields(value) for number, kind, value in request if number == 2]
        roles = [_only(message, 2, 0) for message in messages]
        texts = [_only(message, 3) for message in messages]
        tools = [_only(wire_fields(value), 1) for number, kind, value in request if number == 8]
        used = _only(request, 19).decode("utf-8")
        said = texts[1].decode("utf-8") if len(texts) == 2 else None
    except (ValueError, UnicodeDecodeError):
        return dict(result, reason="invalid_record")
    expected = f"<{AGY_AGENT}>\n{AGY_AGENT_PROMPT.format(word=word)}\n</{AGY_AGENT}>".encode()
    if (system != expected or roles != [1, 2] or not set(tools) <= {t.encode() for t in AGY_TOOLS}
            or not {number for number, _, _ in messages[0]} <= AGY_USER_FIELDS):
        return dict(result, reason="invalid_record")  # another agent, another tool, another turn or input
    if model != used and not (model.startswith(used + "-") and model[len(used) + 1:] in AGY_EFFORTS):
        return dict(result, reason="model_mismatch")
    if said != answer:
        return dict(result, reason="invalid_record")  # the stream did not carry this generation's answer
    head = b"<USER_REQUEST>\n" + prompt.encode("utf-8") + b"\n</USER_REQUEST>"
    return dict(result, read=texts[0].startswith(head) and agy_trailer(texts[0][len(head):]))


def kimi_failure(out) -> str:
    """The class of a session/prompt that failed: the OAuth refresh lock first,
    then the typed auth code, then the wrapper's stderr patterns."""
    text = out.stderr or ""
    if KIMI_LOCK.search(text):
        return "auth_path"
    if out.code == ACP_AUTH_REQUIRED:
        return "auth"
    for pattern, failure in ((KIMI_EMFILE, "resource"), (KIMI_QUOTA, "quota"), (KIMI_AUTH, "auth")):
        if pattern.search(text):
            return failure
    return ""


def kimi_record(home: str, session) -> Optional[dict]:
    """The session record of `session` in the private `home`: None when there
    is none; else {"raw": bytes or None, "reason", "violation"}. The id must be
    a plain token, it is looked up by name (never as a pattern), and nothing on
    the way is followed through a link."""
    if not isinstance(session, str) or not KIMI_SESSION.fullmatch(session):
        return {"raw": None, "reason": "invalid_record", "violation": ""}
    try:
        top = open_dir_beneath(home, "sessions")
    except OSError:
        return None
    try:
        found = []
        with os.scandir(top) as entries:
            for entry in entries:
                if not entry.is_dir(follow_symlinks=False):
                    continue
                try:
                    info = os.stat(f"{entry.name}/{session}", dir_fd=top, follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(info.st_mode):
                    found.append(entry.name)
    finally:
        os.close(top)
    if not found:
        return None
    if len(found) > 1:
        return {"raw": None, "reason": "invalid_record", "violation": ""}
    agents = f"sessions/{found[0]}/{session}/agents"
    try:
        fd = open_dir_beneath(home, agents)
    except OSError:
        return {"raw": None, "reason": "invalid_record", "violation": ""}
    try:
        names = os.listdir(fd)
    finally:
        os.close(fd)
    if [name for name in names if name != "main"]:
        return {"raw": None, "reason": "", "violation": "subagent"}  # only the Agent tool starts one
    root = os.open(home, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fh = open_beneath(root, f"{agents}/main/wire.jsonl")
    finally:
        os.close(root)
    if fh is None:
        return {"raw": None, "reason": "invalid_record", "violation": ""}
    with fh:
        raw = fh.read(KIMI_RECORD_LIMIT + 1)
    if len(raw) > KIMI_RECORD_LIMIT:
        return {"raw": None, "reason": "invalid_record", "violation": ""}
    return {"raw": raw, "reason": "", "violation": ""}


KIMI_LOOP_EVENTS = ("step.begin", "content.part", "step.end", "tool.call", "tool.result")


def kimi_packet_audit(record: dict, prompt: str, launched: str, streamed: str = "") -> dict:
    """Judge a Kimi Code session record (wire.jsonl) of one packet turn.

    violation: a tool offered to the model, called, or answered, a content part
    other than thinking or text, or a second agent; reason: invalid_record (a
    line that does not parse, a repeated key, a step with no empty tool
    snapshot, compaction, text other than what was streamed) or
    model_mismatch; read: exactly one turn.prompt and the first user context
    message, each exactly the prompt; completed: the last step ended with
    end_turn, then turn.ended and prompt.completed, nothing after; answer: the
    text of every step; parsed: every line was a JSON object (a timed-out turn
    with a parsed record and no tool may fall back)."""
    result = {"violation": record.get("violation", ""), "reason": record.get("reason", ""), "read": False,
              "completed": False, "answer": "", "said": "", "parsed": False}
    raw = record.get("raw")
    if result["violation"] or raw is None:
        result["reason"] = result["reason"] if result["violation"] else "invalid_record"
        return result
    try:
        lines = raw.decode("utf-8").split("\n")
        damaged = False
    except UnicodeDecodeError:
        lines, damaged = [], True
    items = []
    for line in lines:
        if not line.strip():
            continue
        try:
            item = _strict(line)
        except (ValueError, RecursionError):
            damaged = True
            continue
        if not isinstance(item, dict) or not isinstance(item.get("type"), str):
            damaged = True
            continue
        items.append(item)
    bad, violation, texts, steps = damaged, "", [], []
    prompts, contexts, binds, usages = [], [], [], []
    ended = completed_at = last_loop = last_end = prompted_at = turn_id = None
    for index, item in enumerate(items):
        kind = item["type"]
        if "compact" in kind or "truncat" in kind:
            bad = True
        if kind in ("context.append_loop_event", "llm.tools_snapshot") and (prompted_at is None or not contexts):
            bad = True  # a step before the prompt and its context message answers something else
        if kind in ("turn.prompt", "context.append_message") and item.get("agentId") != "main":
            bad = True  # another agent's input is not what the main agent saw
        if kind == "turn.prompt":
            prompts.append(item.get("input"))
            prompted_at = index if prompted_at is None else prompted_at
        elif kind == "context.append_message":
            message = item.get("message")
            if isinstance(message, dict) and message.get("role") == "user":
                contexts.append(message.get("content"))
        elif kind == "profile.bind":
            binds.append(item.get("modelAlias"))
        elif kind == "usage.record":
            usages.append(item.get("model"))
        elif kind == "llm.tools_snapshot":
            tools = item.get("tools")
            if not isinstance(tools, list):
                bad = damaged = True  # no evidence of what the step was offered
            elif tools:
                first = tools[0]
                violation = violation or tool_name(first.get("name") if isinstance(first, dict) else first)
            elif item.get("agentId") != "main" or not steps or not steps[-1]["open"] or steps[-1]["parts"]:
                bad = True  # the snapshot must belong to the main agent's step, before its output
            else:
                steps[-1]["snapshot"] = True
        elif kind == "turn.ended":
            if str(item.get("turnId")) != str(turn_id):
                bad = True  # the end of another turn
            ended = index if item.get("reason") == "completed" and ended is None else ended
        elif kind == "prompt.completed":
            completed_at = index if item.get("reason") == "completed" else completed_at
        elif kind == "context.append_loop_event":
            event = item.get("event")
            if not isinstance(event, dict) or event.get("type") not in KIMI_LOOP_EVENTS:
                bad = True
                continue
            last_loop, name = index, event["type"]
            turn_id = event.get("turnId") if turn_id is None else turn_id
            if not isinstance(event.get("turnId"), (str, int)) or str(event.get("turnId")) != str(turn_id):
                bad = True  # every step of the packet turn names the same turn
            if name == "step.begin":
                if steps and steps[-1]["open"]:
                    bad = True  # a step that never ended
                if not isinstance(event.get("uuid"), str) or not event["uuid"]:
                    bad = True  # a step without its id cannot be matched to its end or its parts
                steps.append({"open": True, "snapshot": False, "finish": None, "parts": 0, "uuid": event.get("uuid")})
            elif name == "step.end":
                if not steps or not steps[-1]["open"] or event.get("uuid") != steps[-1]["uuid"]:
                    bad = True  # it must end the step that is open, by that step's id
                else:
                    steps[-1].update(open=False, finish=event.get("finishReason"))
                    last_end = index
            elif name == "content.part":
                part = event.get("part")
                if steps:
                    steps[-1]["parts"] += 1
                if not steps or not steps[-1]["open"] or event.get("stepUuid") != steps[-1]["uuid"]:
                    bad = True  # a part outside the open step
                if not isinstance(part, dict):
                    bad = True
                elif part.get("type") == "text":
                    if isinstance(part.get("text"), str):
                        texts.append(part["text"])
                    else:
                        bad = True
                elif part.get("type") != "think":
                    violation = violation or tool_name(part.get("name") or part.get("type"))
            elif name == "tool.call":
                violation = violation or tool_name(event.get("name"))
            else:  # tool.result
                violation = violation or "unnamed tool"
    # parsed: every line read, every snapshot a list, and the prompt recorded
    # once, so a turn that failed or timed out can be told free of tools.
    # A step with no tool evidence is unproven, unless it is the last one, still
    # open and silent (it failed before its request was built).
    unproven = any(not step["snapshot"] and (step["parts"] or not step["open"] or step is not steps[-1])
                   for step in steps)
    # bad covers damage and structure (an unknown loop event, compaction, a misplaced snapshot).
    result["said"], result["parsed"] = "\n".join(texts), not bad and len(prompts) == 1 and not unproven
    if violation:
        result["violation"] = violation
        return result
    answer = "".join(texts)
    if bad or not steps or any(not step["snapshot"] or step["open"] for step in steps) or answer != streamed:
        result["reason"] = "invalid_record"
        return result
    expected = [{"type": "text", "text": prompt}]
    result["read"] = prompts == [expected] and bool(contexts) and contexts[0] == expected
    if not binds or any(value != launched for value in binds + usages):
        result["reason"] = "model_mismatch"
        return result
    result["answer"] = answer
    result["completed"] = (steps[-1]["finish"] == "end_turn" and ended is not None and last_end is not None
                           and last_end < ended and completed_at is not None and completed_at > ended
                           and last_loop < ended)
    return result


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
    try:
        family, alias = identity.kimi_config_family(data, os.environ)
    except (TypeError, AttributeError) as exc:  # a table value of the wrong type
        raise ValueError(f"the Kimi Code config has a value of the wrong type: {exc}") from None
    return family, alias, kept


def private_kimi_home(source: Path, kept: list, tools=READ_TOOLS):
    """Return the home for a Kimi Code run offered `tools` only (read tools for
    daily review, a name no tool has for packet input) and no hooks, MCP or skills."""
    home = scratch_dir("kimi-home-")
    try:
        for name in KIMI_LINKS:
            link_if_present(Path(source).absolute() / name, os.path.join(home, name))
        kept = list(kept)
        # A non-empty enabled list is Kimi Code's global tool allowlist.
        kept += ["", "[tools]", "enabled = " + json.dumps(list(tools))]
        write_private(os.path.join(home, "config.toml"), "\n".join(kept) + "\n")
        os.mkdir(os.path.join(home, "no-skills"))
    except BaseException:
        with shielded():
            shutil.rmtree(home, ignore_errors=True)  # it may hold credential links already
        raise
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
    return parse_jsonc(path.read_text(encoding="utf-8", errors="replace"))


def parse_jsonc(text: str):
    """load_jsonc for text already read."""
    return json.loads(_outside_strings(_outside_strings(text, _comment), _trailing_comma))


def opencode_environment() -> dict:
    """The environment an OpenCode process starts from: Git's scrubbed and every
    inherited OPENCODE_* variable removed, since some of them (config paths,
    config content, permissions, project-config switches) outrank the private
    config. The caller sets the ones it means."""
    env = git_environment()
    for name in [key for key in env if key.startswith("OPENCODE_")]:
        del env[name]
    return env


def opencode_child_environment(root: str) -> dict:
    """The environment of an OpenCode process confined to the private `root`."""
    env = opencode_environment()
    env.update(XDG_CONFIG_HOME=os.path.join(root, "config"), XDG_DATA_HOME=os.path.join(root, "data"),
               XDG_STATE_HOME=os.path.join(root, "state"), XDG_CACHE_HOME=os.path.join(root, "cache"),
               OPENCODE_DISABLE_PROJECT_CONFIG="1",
               OPENCODE_DISABLE_DEFAULT_PLUGINS="1", OPENCODE_DISABLE_CLAUDE_CODE="1",
               OPENCODE_DISABLE_AUTOUPDATE="1", OPENCODE_DISABLE_SHARE="1", OPENCODE_PURE="1")
    return env


def opencode_binary() -> Optional[str]:
    """`opencode` on PATH, absolute entries only: a relative one would run
    whatever `opencode` the caller's directory holds."""
    entries = [entry for entry in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(entry)]
    found = shutil.which("opencode", path=os.pathsep.join(entries))
    return os.path.abspath(found) if found else None


def opencode_outside_sources(root: str, project: str, env: dict, limit: float) -> str:
    """'' when `opencode debug config` lists only sources inside the private
    `root`, else what lies outside: a system-wide config, a project config
    above the private project, or anything else OpenCode would layer in. The
    review prompt is sent only after this check, so such a source never sees
    it. A failure to list the sources is reported the same way."""
    try:
        done = subprocess.run(["opencode", "debug", "config", "--standalone"], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, cwd=project, env=env, timeout=limit)
    except subprocess.TimeoutExpired:
        return "its config sources could not be listed in time"
    return opencode_sources_outside(done.stdout if done.returncode == 0 else None, root)


def opencode_sources_outside(listing: Optional[str], root: str, named: bool = False) -> str:
    """'' when `listing` (the output of `opencode debug config`) names only
    sources inside `root`, else what lies outside or why it cannot be told.
    With `named` (packet input) the listing must name at least one source."""
    try:
        sources = json.loads(listing) if listing is not None else None
    except ValueError:
        sources = None
    if not isinstance(sources, list) or (named and not sources):
        return "its config sources could not be listed"
    inside = os.path.realpath(root) + os.sep
    outside = []
    for source in sources:
        path = source.get("path") if isinstance(source, dict) else None
        if not isinstance(path, str) or not path or not (os.path.realpath(path) + os.sep).startswith(inside):
            outside.append(path if isinstance(path, str) and path else "a source with no path")
    return ", ".join(outside)


TOOL_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
# The message kinds of a turn with no tool. `synthetic` is OpenCode's own
# continuation notice, accepted only right after an answer cut at the output
# limit (`finish: length`).
OPENCODE_EXPORT_MESSAGES = ("user", "assistant", "idle", "synthetic")
# Events `opencode run --format json` writes for a turn with no tool; `retry`
# is a provider retry OpenCode scheduled itself.
OPENCODE_TURN_EVENTS = ("step_start", "text", "reasoning", "step_finish", "error", "retry")
OPENCODE_AUTH = re.compile(r"(?<!\d)40[13](?!\d)|unauthori[sz]ed|authentication|not logged in|invalid api key",
                           re.IGNORECASE)
OPENCODE_QUOTA = re.compile(r"(?<!\d)4(?:02|29)(?!\d)|rate.?limit|quota|insufficient.?balance", re.IGNORECASE)


def tool_name(value) -> str:
    """A tool name fit for a result record, or `unnamed tool`."""
    return value if isinstance(value, str) and TOOL_NAME.fullmatch(value) else "unnamed tool"


def _strict(text: str):
    """JSON in which a repeated key is an error: a later key could hide an earlier one."""
    def pairs(items):
        keys = [key for key, _ in items]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate key")
        return dict(items)
    return json.loads(text, object_pairs_hook=pairs)


def opencode_agent_denies_all(listing: Optional[str]):
    """Read `opencode debug agents`: '' when the `ccl-review` agent's resolved
    permissions end in a `*`/`*` deny followed only by denies, so the last
    matching rule denies every action; the action a later rule allows (or `*`
    when nothing denies all) when they do not; None when the listing cannot
    show it."""
    try:
        agents = _strict(listing) if listing is not None else None
    except (ValueError, RecursionError):
        return None
    if isinstance(agents, dict):
        agents = list(agents.values())
    if not isinstance(agents, list):
        return None
    found = [agent for agent in agents if isinstance(agent, dict) and OPENCODE_AGENT in (agent.get("name"), agent.get("id"))]
    rules = found[0].get("permissions") if len(found) == 1 else None
    if not isinstance(rules, list) or not all(
            isinstance(rule, dict) and all(isinstance(rule.get(k), str) for k in ("action", "resource", "effect"))
            for rule in rules):
        return None
    last = max((i for i, rule in enumerate(rules) if (rule["action"], rule["resource"], rule["effect"]) == ("*", "*", "deny")),
               default=None)
    if last is None:
        return "*"
    for rule in rules[last + 1:]:
        if rule["effect"] != "deny":
            return tool_name(rule["action"])
    return ""


def _opencode_failure(error) -> str:
    """`auth`, `quota` or `error` for an `error` event's payload: its status and type, never its message.
    OpenCode names usage limits by type (`provider.quota`, `provider.rate-limit`,
    `provider.free-limit`, `provider.model-budget-limit`, ...), with or without a status."""
    if not isinstance(error, dict):
        return "error"
    status, kind = error.get("status"), error.get("type")
    status = status if isinstance(status, int) and not isinstance(status, bool) else None
    kind = kind.lower() if isinstance(kind, str) else ""
    if status in (401, 403) or "auth" in kind:
        return "auth"
    if status in (402, 429) or "quota" in kind or "limit" in kind:
        return "quota"
    return "error"


def opencode_said(text: str) -> str:
    """What a step's text says as concern evidence: a JSON answer (fenced or
    not) says only its findings, since its concern conclusions read like
    finding lines; any other text says itself."""
    found = re.fullmatch(r"\s*```(?:json)?[ \t]*\n(.*?)\n?```\s*", text or "", re.DOTALL)
    try:
        answer = _strict(found.group(1) if found else text)  # a repeated key could hide a finding
    except (ValueError, RecursionError):
        return text
    if not isinstance(answer, dict):
        return text
    findings = answer.get("findings")
    return json.dumps(findings) if findings else ""


OPENCODE_SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")


def opencode_packet_turn(stream: str, stderr: str = "", cut: bool = False, failed: bool = False) -> dict:
    """Audit `opencode run --format json` under packet input.

    Returns `violation` (a tool the turn used, or `background job`, found even
    after a line that cannot be read), `reason` (`invalid_event_stream` for a
    line, event or session id that cannot be audited), `failure` (`auth` or
    `quota` from a typed `error` event, else, for a `failed` run only, from
    stderr), `completed` (the last event is a `step-finish` part with reason
    `stop`), `late_error` (an `error` came after a `stop`), `session` (the one
    session id), and `said` (the text of every step; a finding said before a
    failure is concern evidence)."""
    out = {"violation": "", "reason": "", "failure": "", "completed": False, "late_error": False, "session": "",
           "said": "", "message": ""}
    lines = stream.split("\n")
    sessions, steps, step, last, failures, stopped = set(), [], [], None, [], False
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            event = _strict(line)
        except (ValueError, RecursionError):
            event = None
        if not isinstance(event, dict):
            if cut and index == len(lines) - 1:  # the unterminated tail of a killed run
                continue
            out["reason"] = "invalid_event_stream"
            continue  # nothing after it counts, but a boundary breach still decides first
        kind, part = event.get("type"), event.get("part")
        part = part if isinstance(part, dict) else {}
        if kind == "tool_use":
            out["violation"] = tool_name(part.get("tool"))
            break
        if kind == "background_wait":
            out["violation"] = "background job"
            break
        if out["reason"]:
            continue
        sid = event.get("sessionID")
        if kind not in OPENCODE_TURN_EVENTS or not isinstance(sid, str) or not OPENCODE_SESSION.fullmatch(sid):
            out["reason"] = "invalid_event_stream"
            continue
        sessions.add(sid)
        if kind == "step_start":
            if step:
                steps.append("".join(step))
            step, last = [], "start"
        elif kind == "text":
            if isinstance(part.get("text"), str):
                step.append(part["text"])
            last = "text"
        elif kind == "reasoning":
            last = "reasoning"
        elif kind == "step_finish":
            if part.get("type") != "step-finish" or not isinstance(part.get("messageID"), str) or not part["messageID"]:
                out["reason"] = "invalid_event_stream"
                continue
            last = "stop" if part.get("reason") == "stop" else "finish"
            out["message"] = part["messageID"]
            stopped = stopped or last == "stop"
        elif kind == "error":
            failures.append(_opencode_failure(event.get("error")))
            out["late_error"] = out["late_error"] or stopped
            last = "error"
        elif kind == "retry":  # a provider retry still to come: the turn is not over
            last = "retry"
    if len(sessions) > 1:
        out["reason"] = "invalid_event_stream"
    out["said"] = "\n".join(part for part in map(opencode_said, steps + ["".join(step)]) if part)
    if failures:
        out["failure"] = "auth" if "auth" in failures else "quota" if "quota" in failures else ""
    elif failed and OPENCODE_QUOTA.search(stderr or ""):
        out["failure"] = "quota"
    elif failed and OPENCODE_AUTH.search(stderr or ""):
        out["failure"] = "auth"
    out["session"] = next(iter(sessions)) if len(sessions) == 1 else ""
    out["completed"] = last == "stop" and not out["reason"] and not out["violation"]
    return out


def opencode_export_audit(raw: bytes, session: str, prompt: bytes, launched: str, finished: str = "") -> dict:
    """Audit `opencode session export`: the record of the session that ran.

    `violation` names a tool part in an answer; `reason` is `export_unreadable`
    (not UTF-8 JSON of the expected shape), `export_session_mismatch` (another
    session), `model_mismatch` (an answer from a model other than `launched`),
    `input_mismatch` (anything but one user message equal to the prompt, with
    no files) or `export_incomplete` (no last answer finished with `stop`, or
    an outcome other than `succeeded`); `answer` is the last answer's text."""
    out = {"violation": "", "reason": "", "answer": ""}
    try:
        data = _strict((raw if isinstance(raw, bytes) else raw.encode()).decode("utf-8"))
    except (ValueError, RecursionError):
        data = None
    info = data.get("info") if isinstance(data, dict) else None
    messages = data.get("messages") if isinstance(data, dict) else None
    if (not isinstance(info, dict) or not isinstance(messages, list)
            or not all(isinstance(m, dict) and m.get("type") in OPENCODE_EXPORT_MESSAGES for m in messages)):
        out["reason"] = "export_unreadable"
        return out
    if any(m["type"] == "synthetic" and (i == 0 or messages[i - 1]["type"] != "assistant"
                                         or messages[i - 1].get("finish") != "length")
           for i, m in enumerate(messages)):
        out["reason"] = "export_unreadable"
        return out
    users = [m for m in messages if m["type"] == "user"]
    answers = [m for m in messages if m["type"] == "assistant"]
    for message in answers:
        content = message.get("content")
        if not isinstance(content, list) or not all(isinstance(p, dict) for p in content):
            out["reason"] = "export_unreadable"
            return out
        for part in content:
            if part.get("type") not in ("text", "reasoning"):
                out["violation"] = tool_name(part.get("name") or part.get("tool"))
                return out
            if not isinstance(part.get("text"), str):
                out["reason"] = "export_unreadable"
                return out
    # The answers belong to this turn: after its one prompt, from the agent
    # whose permissions were proven.
    first_user = next((i for i, m in enumerate(messages) if m["type"] == "user"), len(messages))
    if any(m["type"] == "assistant" and (i < first_user or m.get("agent") != OPENCODE_AGENT)
           for i, m in enumerate(messages)):
        out["reason"] = "export_session_mismatch"
        return out
    if info.get("id") != session:
        out["reason"] = "export_session_mismatch"
        return out
    for message in answers:
        model = message.get("model")
        named = (f"{model.get('providerID')}/{model.get('id')}" if isinstance(model, dict)
                 and isinstance(model.get("providerID"), str) and isinstance(model.get("id"), str) else None)
        if named != launched:
            out["reason"] = "model_mismatch"
            return out
    try:
        expected = prompt.decode("utf-8")
    except UnicodeDecodeError:
        expected = None
    if len(users) != 1 or users[0].get("files") != [] or users[0].get("text") != expected:
        out["reason"] = "input_mismatch"
        return out
    if not answers or answers[-1].get("finish") != "stop" or info.get("outcome", "succeeded") != "succeeded":
        out["reason"] = "export_incomplete"
        return out
    if answers[-1].get("id") != finished:  # the answer the stream finished, not an earlier one
        out["reason"] = "export_session_mismatch"
        return out
    out["answer"] = "".join(p["text"] for p in answers[-1]["content"]
                            if p.get("type") == "text" and isinstance(p.get("text"), str))
    return out


def opencode_release(version: str):
    """(major, minor) when `version` is one the adapter runs, else None."""
    found = re.match(r"(\d+)\.(\d+)(?:\.\d+)?(-)?", version)
    if not found or found.group(3):  # a pre-release sorts below its own release; build metadata does not
        return None
    release = (int(found.group(1)), int(found.group(2)))
    return release if release[0] == OPENCODE_VERSIONS[0] and release >= OPENCODE_VERSIONS else None


class ProbeInterrupted(OSError):
    """A setup probe was ended by a signal: an interrupt, not an unusable client."""


def opencode_version(limit: float = OPENCODE_PROBE_TIMEOUT) -> str:
    """The version `opencode --version` prints, e.g. `2.4.4`. Raises OSError when
    it cannot run, fails, runs out of time or names none, ProbeInterrupted when
    a signal ended it. It runs from `/`, so a relative PATH entry never
    resolves into the checkout under review, in its own process group, reaped
    whole at `limit` seconds."""
    binary = opencode_binary()  # the one the turn will run, never a relative PATH entry
    if binary is None:
        raise OSError("opencode is not installed")
    done = run_child([binary, "--version"], "", "/", opencode_environment(), limit)
    if done.outcome == "interrupted":
        raise ProbeInterrupted("opencode --version was interrupted")
    if done.outcome == "timeout":
        raise OSError(f"opencode --version took over {limit:.0f}s")
    if done.outcome == "missing":
        raise OSError("opencode --version could not start")
    text = done.answer or ""
    # The version OpenCode names itself with wins over any other number a
    # launcher prints first (`Runtime 1.0`, then `opencode v2.4.4`).
    found = (re.search(r"(?i)\bopencode\s+v?(\d+\.\d+[0-9A-Za-z.+-]*)", text)
             or re.search(r"(\d+\.\d+[0-9A-Za-z.+-]*)", text))
    if done.returncode != 0 or not found:
        raise OSError("opencode --version named no version")
    return found.group(1)[:40]


def _model_ref(value):
    """A model reference as `provider/model[#variant]`: OpenCode 2 also takes an
    object with `providerID`, `model` (or `id`) and an optional `variant`."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        provider, model = value.get("providerID"), value.get("model") or value.get("id")
        if isinstance(provider, str) and provider and isinstance(model, str) and model:
            variant = value.get("variant")
            return f"{provider}/{model}" + (f"#{variant}" if isinstance(variant, str) and variant else "")
    return None


MODEL_REF = re.compile(r"[A-Za-z0-9._:@+-]+/[A-Za-z0-9._:@+/-]+(?:#[A-Za-z0-9._:@+-]+)?")


def _checked_model(data: dict, path: Path):
    """The model `data` names, or None when it names none; a `model` that is
    set but is no `provider/model[#variant]` reference refuses, rather than
    leaving an earlier file's model in force."""
    if "model" not in data:
        return None
    model = _model_ref(data["model"])
    if model is None or len(model) > 200 or not MODEL_REF.fullmatch(model):
        raise ValueError(f"{path.name} names a model that is not a provider/model reference")
    return model


def _merged(old, new):
    """`new` laid over `old`, object by object, as OpenCode layers config files."""
    if not isinstance(old, dict) or not isinstance(new, dict):
        return new
    out = dict(old)
    for key, value in new.items():
        out[key] = _merged(old.get(key), value)
    return out


def opencode_config():
    """Return (model, provider key, provider table) from the user's global OpenCode config.

    OpenCode 2 reads `opencode.json` then `opencode.jsonc` from its global
    config directory, then `$OPENCODE_CONFIG`; a later file overrides an
    earlier one, object by object. The model is the `ccl-review` agent's
    (`agent`, or OpenCode 2's `agents`) when one is set, else the top-level
    `model`, either as a string or as an object. The provider table is that
    model's own, from `provider` or OpenCode 2's `providers`, with the key it
    was found under."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode"
    paths = [base / name for name in ("opencode.json", "opencode.jsonc")]
    if os.environ.get("OPENCODE_CONFIG"):
        override = Path(os.environ["OPENCODE_CONFIG"])
        if override.exists() and not override.is_file():
            raise ValueError("$OPENCODE_CONFIG is not a regular file")
        paths.append(override)
    model, agent_model, tables, disabled, enabled = None, None, {}, set(), []
    for path in paths:
        if not path.is_file():
            continue
        # A config file that is there but cannot be read refuses: skipping it
        # would launch with an earlier file's model instead of the user's.
        data = load_jsonc(path)
        if not isinstance(data, dict):
            raise ValueError(f"{path.name} is not a JSON object")
        model = _checked_model(data, path) or model
        for key in ("agent", "agents"):
            agents = data.get(key)
            entry = agents.get(OPENCODE_AGENT) if isinstance(agents, dict) else None
            if isinstance(entry, dict):
                agent_model = _checked_model(entry, path) or agent_model
        for key in ("provider", "providers"):
            if isinstance(data.get(key), dict):
                for name, table in data[key].items():
                    _, earlier = tables.get(name, (key, None))
                    tables[name] = (key, _merged(earlier, table))
        if isinstance(data.get("disabled_providers"), list):
            disabled |= {name for name in data["disabled_providers"] if isinstance(name, str)}
        if isinstance(data.get("enabled_providers"), list):
            enabled.append({name for name in data["enabled_providers"] if isinstance(name, str)})
    model = agent_model or model
    provider = model.split("/", 1)[0] if model else None
    # OpenCode drops a disabled provider's models; the private config would not.
    # Entries may be patterns; a provider passes only when no disabled entry
    # matches it and every enabled list has one that does.
    import fnmatch
    if provider and (any(fnmatch.fnmatchcase(provider, name) for name in disabled)
                     or any(not any(fnmatch.fnmatchcase(provider, name) for name in names) for names in enabled)):
        raise Unavailable("provider_disabled", provider)
    key, table = tables.get(provider, (None, None)) if model else (None, None)
    return model, key, table


def opencode_upstream_models(model: str, table) -> list:
    """The model ids a provider table may send upstream for `model`
    (`provider/name[#variant]`): a `models` entry may map the catalog name to
    another model through `modelID` (OpenCode 2) or `id`."""
    name = model.split("#", 1)[0].split("/", 1)[1] if model and "/" in model else None
    models = table.get("models") if isinstance(table, dict) else None
    entry = models.get(name) if isinstance(models, dict) and name else None
    if not isinstance(entry, dict):
        return []
    return [entry[key] for key in ("modelID", "id") if isinstance(entry.get(key), str) and entry[key]]


def opencode_family(model: str, table):
    """(family, the model that answers): the catalog name and every upstream id
    that names a family must name the same one, else the family is unknown;
    the answering model is the upstream one when the table names it."""
    upstream = opencode_upstream_models(model, table)
    base = model.split("#", 1)[0]
    families = {identity.family(name) for name in [base, *upstream]} - {None}
    answering = f"{base.split('/', 1)[0]}/{upstream[0]}" if upstream else base
    return (families.pop() if len(families) == 1 else None), answering


def opencode_credential(model):
    """The selected provider's entry in the user's OpenCode auth.json, to import.

    OpenCode 2 copies auth.json into its own database the first time it starts
    with an empty data directory, and a reviewer's data directory is private
    and deleted afterwards. An OAuth token refreshed there would be lost, and
    the refresh can invalidate the user's stored login, so only an API key is
    imported (Unavailable otherwise). None when there is no entry."""
    if not model or "/" not in model:
        return None
    provider = model.split("/", 1)[0]
    path = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "opencode" / "auth.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data.get(provider) if isinstance(data, dict) else None
    if entry is None:
        return None
    if not isinstance(entry, dict) or entry.get("type") != "api":
        raise Unavailable("credential_import_unsafe", provider)
    return entry


def opencode_rule(action: str, resource: str, effect: str) -> dict:
    return {"action": action, "resource": resource, "effect": effect}


def private_opencode_root(model: str, key, table, credential, read_dirs: list, tools=OPENCODE_TOOLS,
                          limit: Optional[float] = None) -> str:
    """Return the root of a private XDG layout and project for an OpenCode run with read tools only.

    OpenCode imports `.opencode/plugin` code from its project directory and each
    parent up to the git root, whatever its config says, so its project is an
    empty git repository here and the reviewed repository is an outside
    directory it may only read. The config holds only the model, its provider
    table and one agent; the data directory's auth.json holds only the
    credential approved at snapshot, written rather than linked, so a login
    changed since then is never imported. With no `tools` the agent may do
    nothing at all (packet input). `limit` bounds the `git init`."""
    root = scratch_dir("opencode-")
    try:
        _fill_opencode_root(root, model, key, table, credential, read_dirs, tools, limit)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)  # it may hold a credential already
        raise
    return root


def _fill_opencode_root(root: str, model: str, key, table, credential, read_dirs: list, tools, limit) -> None:
    provider = model.split("/", 1)[0]
    # Ordered: the last matching rule decides.
    permissions = [opencode_rule("*", "*", "deny")]
    if tools:
        permissions += [opencode_rule(tool, "*", "allow") for tool in tools]
        permissions.append(opencode_rule("external_directory", "*", "deny"))
        permissions += [opencode_rule("external_directory", d + "/*", "allow") for d in read_dirs]
    config = {"model": model, "small_model": model, "share": "disabled", "autoupdate": False,
              "agents": {OPENCODE_AGENT: {"mode": "primary", "description": "Read-only code review",
                                          "permissions": permissions}}}
    if key and isinstance(table, dict):
        config[key] = {provider: table}
    for sub in ("config/opencode", "data/opencode", "state", "cache", "project"):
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
        timeout=limit,
    )
    write_private(os.path.join(root, "config", "opencode", "opencode.json"), json.dumps(config))
    write_private(os.path.join(root, "data", "opencode", "auth.json"),
                  json.dumps({provider: credential} if credential else {}))
