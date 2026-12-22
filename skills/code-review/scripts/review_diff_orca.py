"""The Orca host for review_diff.py: each reviewer runs as a visible Orca worker.

`--host orca` starts every attempt with `orca orchestration worker-start` in
the current worktree, so the review shows up as its own Orca session. The
worker writes its final answer to a private file; this host waits for the
worker to settle, reads that file and releases the worker so its tab closes.
Every call pins `--environment local`: the answer file exists only here.
Reviewers are chosen by the runner's own selection (review_diff_clients.
select_reviewers) with this module as the host, so the family rule is the
shared one (reviewer_identity.py): a requested model of the implementer's
family, or of no family it can name, is refused before any start; with no
model requested, a Codex or Claude of the implementer's family by default is
skipped. Orca reports no model for OpenCode, so with none requested OpenCode
is asked for the model the local host runs it on (opencode_model), when Orca
runs it on this machine from the same config. The model Orca reports is classified again: the start receipt's when
it names one, otherwise the one Orca reads from the running agent
(`projection.provider.model` in the full `worker-show`, read on each poll until
it appears, and once more when the worker settles), the requested model
standing in until then. One of the implementer's or of no known family voids
the attempt, and so does no model at all once the worker settles or MODEL_WAIT
passes (`model_reported: false`). An answer is never credited without that
last read: when Orca does not answer it, or no time is left for it, the
attempt fails or times out.

Each attempt holds back part of its budget (CLOSE_RESERVE, at most a quarter)
for teardown: polling ends at the working deadline, the start may run half
the reserve past it so a worker created late is still returned, and the stop
and release calls end with the attempt. A failed or killed start whose output
names a dispatch has that worker stopped. A start killed before it printed
anything cannot be found afterwards and is left to Orca. A stop or release
that cannot be confirmed is reported on stderr.

The boundary is weaker than the local one: Orca starts its agents with their
own approval settings, so read-only rests on the prompt and on the runner's
post-run digest check. That is why this host is opt-in.

A worker never gets an answer to a prompt only a person can answer, such as
Codex's "Hooks need review" in a home whose ccl-skills hooks wait for
approval. Orca reports such a wait on the worker (`waitingOnHuman`); the same
wait seen on two polls in a row stops the worker and passes the reviewer over
at once instead of at its deadline, as `codex_hook_review_pending` for the hook
review (also when Orca reports the start itself blocked on it) and
`reviewer_waits_for_input` otherwise. Orca, not this
host, knows which Codex home, binary and configuration a worker starts with,
so the prompt itself is the signal. Before a Codex worker starts, the plugin's
hook trust sync runs (hooks/codex-hook-trust-sync.py `sync`); it does nothing
unless the user consented to syncing, and this host never enables it.
"""
# Loaded by path and never registered in sys.modules, so no string annotations
# (and no `from __future__ import annotations`) in dataclasses here.
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
from typing import Optional

# Review client name -> Orca agent id. Kimi has no Orca agent.
AGENTS = {"claude": "claude", "codex": "codex", "gemini": "antigravity", "grok": "grok", "opencode": "opencode",
          "dsh": "dsh"}
CALL_TIMEOUT = 60  # seconds for one orca CLI call
CLOSE_RESERVE = 20  # seconds of an attempt held back for stopping or releasing its worker
REAP_TIMEOUT = 5  # seconds to drain a killed call's pipes
DRAIN_FLOOR = 0.5  # seconds a killed call drains at least, even past its deadline
POLL_SECONDS = 2
LAST_LOOK = 1  # seconds before the deadline after which no poll starts: a call is granted at least that
WAKE_EARLY = 0.1  # seconds a poll's sleep ends early, so a late wakeup still polls before LAST_LOOK
MAIL_FLOOR = 1.5  # seconds a mailbox read may take at least: a call's floor and the drain of a killed one
MAIL_POLLS = 3  # read the Run's mailbox on every third poll
MAIL_LIMIT = "200"  # newest messages read from it
MAIL_TIMEOUT = 5  # seconds for one such read
ANSWER_LIMIT = 1024 * 1024
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")
# Seconds (at most a quarter of the working time) a worker may run before Orca
# names its model; one whose family is still unknown then is passed over.
MODEL_WAIT = 45
WAIT_POLLS = 2  # polls in a row a worker must be parked on the same prompt before it is passed over
WAIT_READ_LINES = "40"  # last lines of worker output read when Orca's wait reason does not name the prompt
WAIT_READ_SECONDS = 10  # at most this long for that read
# Orca names the prompt (`codex-hooks-review-prompt`, `agent-hooks-review-prompt`);
# Codex's own heading is "Hooks need review".
HOOK_REVIEW = re.compile(r"hooks?[- ]review|hooks? need review", re.IGNORECASE)
# The hook trust checker in the plugin tree that holds this skill.
TRUST_CHECKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir, os.pardir,
                             "hooks", "codex-hook-trust-sync.py")
SYNC_SECONDS = 60  # at most this much of an attempt goes to the sync
# Seconds a stopped sync gets to stop its own Codex app-server: more than the
# checker's own wait before it kills an app-server that ignores SIGTERM.
TERM_GRACE = 10
# Sync results recorded as they are; anything else is recorded as `unknown`,
# so no free text from the checker reaches the result.
SYNC_STATUSES = ("synced", "in-sync", "no-difference", "needs-approval", "incomplete", "consent-invalid", "busy",
                 "interrupted")


class OrcaError(Exception):
    """An orca CLI call failed or answered something unreadable; `payload` is
    its parsed JSON output, when it printed any."""

    def __init__(self, message: str, payload=None):
        super().__init__(message)
        self.payload = payload


def start_error(payload) -> str:
    """What a failed worker-start says stopped it: `lastError` of its result,
    `message` of its error, and the prompt it was blocked on. Nothing else it
    printed counts: warnings, paths and the command line can hold any text."""
    payload = payload if isinstance(payload, dict) else {}
    result, error = (payload.get(key) if isinstance(payload.get(key), dict) else {} for key in ("result", "error"))
    data = error.get("data") if isinstance(error.get("data"), dict) else {}
    said = (result.get("lastError"), error.get("message"), result.get("blockedReason"), data.get("blockedReason"))
    return "\n".join(text for text in said if isinstance(text, str))


def cli() -> Optional[list]:
    """The orca CLI command, from ORCA_CLI_COMMAND (set in Orca terminals)."""
    command = os.environ.get("ORCA_CLI_COMMAND", "").strip()
    return shlex.split(command) if command else None


def call(command: list, *args: str, env: dict, stdin: str = "", deadline: Optional[float] = None) -> dict:
    """One orca CLI call on this machine, bounded by CALL_TIMEOUT and by
    `deadline` when given. On a timeout or an interrupt the whole process
    group is killed, so a helper holding the pipes cannot outlive it."""
    limit = CALL_TIMEOUT if deadline is None else max(1.0, min(CALL_TIMEOUT, deadline - time.monotonic()))
    name = f"orca {' '.join(args[:2])}"
    try:
        proc = subprocess.Popen([*command, *args, "--environment", "local", "--json"], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                # UTF-8 whatever the locale, so the spec reaches Orca as written;
                                # a cut character in what it prints never fails the cleanup.
                                encoding="utf-8", errors="replace", env=env, start_new_session=True)
    except OSError as exc:
        raise OrcaError(f"{name}: {exc}") from exc
    try:
        stdout, stderr = proc.communicate(stdin, timeout=limit)
    except BaseException as exc:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        # What the call printed before the kill; a timeout carries it too, in
        # case a helper that left the group keeps the pipe open below.
        partial = getattr(exc, "output", None) or ""
        # Draining is bounded by the call's deadline too (at least a moment to
        # collect what the killed call printed), so a helper holding a pipe
        # cannot spend the attempt's teardown reserve.
        drain = REAP_TIMEOUT if deadline is None else min(REAP_TIMEOUT, max(DRAIN_FLOOR, deadline - time.monotonic()))
        try:
            partial = proc.communicate(timeout=drain)[0] or partial
        except subprocess.TimeoutExpired as drained:  # a helper that left the group still holds a pipe
            partial = drained.output or partial  # what was read before the drain gave up
            proc.wait()
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                try:
                    pipe.close()
                except OSError:
                    pass
        # What it printed before the kill can name a worker it created.
        if isinstance(partial, bytes):
            partial = partial.decode("utf-8", "replace")
        try:
            data = json.loads(partial)
        except (ValueError, RecursionError):
            data = None
        data = data if isinstance(data, dict) else None
        if isinstance(exc, subprocess.TimeoutExpired):
            raise OrcaError(f"{name}: {exc}", data) from exc
        # An interrupt keeps its type; the worker it may have started rides on it.
        exc.orca_payload = data
        raise
    try:
        data = json.loads(stdout)
    except (ValueError, RecursionError):
        data = None
    if proc.returncode != 0 or not isinstance(data, dict) or not data.get("ok", True):
        detail = (stderr or stdout or "").strip().splitlines()
        raise OrcaError(f"{name} exited {proc.returncode}: {detail[-1] if detail else ''}",
                        data if isinstance(data, dict) else None)
    result = data.get("result")
    return result if isinstance(result, dict) else {}


def find_dispatch(payload) -> Optional[str]:
    """The first non-empty `dispatchId` anywhere in a parsed JSON payload."""
    if isinstance(payload, dict):
        value = payload.get("dispatchId")
        if isinstance(value, str) and value:
            return value
        payload = list(payload.values())
    if isinstance(payload, list):
        for item in payload:
            found = find_dispatch(item)
            if found:
                return found
    return None


def find_key(payload, key: str, depth: int = 0):
    """The first value stored under `key` anywhere in a parsed JSON payload."""
    if depth > 8:
        return None
    if isinstance(payload, dict):
        if key in payload:
            return payload[key]
        payload = list(payload.values())
    if isinstance(payload, list):
        for item in payload:
            found = find_key(item, key, depth + 1)
            if found is not None:
                return found
    return None


def strings(payload, depth: int = 0):
    """Every string in a parsed JSON payload."""
    if depth > 8:
        return
    if isinstance(payload, str):
        yield payload
    elif isinstance(payload, dict):
        for value in payload.values():
            yield from strings(value, depth + 1)
    elif isinstance(payload, list):
        for value in payload:
            yield from strings(value, depth + 1)


def person_wait(shown: dict) -> Optional[str]:
    """The prompt a worker is parked on that only a person can answer, as
    Orca reports it in `worker-show`, or None. The concise view (the default)
    carries `waitingOnHuman` ("<reason> (via <source>)"; `unknown` when Orca
    could not look, absent when it looked and found none); the full record
    carries `observation.agentWait` ({reason, source})."""
    text = shown.get("waitingOnHuman")
    if isinstance(text, str) and text and text != "unknown":
        return text
    wait = find_key(shown, "agentWait")
    if isinstance(wait, dict):
        return f"{wait.get('reason') or 'interactive prompt'} (via {wait.get('source')})"
    return None


def blocked_on_hook_review(payload) -> bool:
    """Whether a worker-start answer names the hooks review prompt as the
    start's own `blockedReason`: top-level in a receipt, or in a failure's
    `error.data`. A `blockedReason` nested deeper (setup steps) is not the
    worker's."""
    payload = payload if isinstance(payload, dict) else {}
    error = payload.get("error") if isinstance(payload.get("error"), dict) else {}
    data = error.get("data") if isinstance(error.get("data"), dict) else {}
    return any(isinstance(reason, str) and bool(HOOK_REVIEW.search(reason))
               for reason in (payload.get("blockedReason"), data.get("blockedReason")))


def stop_group(proc: subprocess.Popen) -> None:
    """Stop a checker and its process group: SIGTERM first, on which it stops
    the Codex app-server it runs in another session, then SIGKILL to the whole
    group, so a member that outlived the checker goes too."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except OSError:
        pass
    try:
        proc.wait(timeout=TERM_GRACE)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:  # a process in uninterruptible I/O is not reapable at once; never wait on it unbounded
        proc.wait(timeout=REAP_TIMEOUT)
    except subprocess.TimeoutExpired:
        pass  # it was killed; the kernel reaps it once its I/O returns
    if proc.stdout is not None:
        try:
            proc.stdout.close()
        except OSError:
            pass


def run_checker(args: list, env: dict, deadline: float, shielded):
    """(exit code, its JSON object or None) for one hook trust checker call
    ended by `deadline`; the code is None when it ran out of time. A checker
    stopped for time or by an interrupt is stopped under `shielded()`, so a
    second interrupt cannot leave it or its app-server running."""
    left = deadline - time.monotonic()
    if left <= 0:
        return None, None
    proc = None
    try:
        with shielded():  # an interrupt now waits until the handle is held, so cleanup can reach it
            # -I, as the session-start hook runs it: no PYTHONPATH, user site or
            # script-directory import can run code before it reads consent.
            proc = subprocess.Popen([sys.executable, "-I", TRUST_CHECKER, *args], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                    errors="replace", env=env, start_new_session=True)
    except OSError:
        return -1, None
    except BaseException:  # the deferred interrupt, raised once the handle was held
        if proc is not None:
            with shielded():
                stop_group(proc)
        raise
    try:
        stdout, _ = proc.communicate(timeout=left)
    except BaseException as exc:
        with shielded():
            stop_group(proc)
        if isinstance(exc, subprocess.TimeoutExpired):
            return None, None
        raise
    try:
        data = json.loads(stdout)
    except (ValueError, RecursionError):
        data = None
    return proc.returncode, data if isinstance(data, dict) else None


def parse_models(specs: list) -> dict:
    """`NAME=ID[:EFFORT]` -> {name: (id, effort)}; raises ValueError on a bad spec.

    Model ids can contain colons (`qwen3:32b`), so only a known effort level
    after the last colon is read as the effort."""
    models = {}
    for spec in specs or ():
        name, sep, model = (part.strip() for part in spec.partition("="))
        head, _, tail = model.rpartition(":")
        effort = None
        if head and tail in EFFORTS:
            model, effort = head, tail
        if not sep or not name or not model:
            raise ValueError(f"--model {spec!r}: expected NAME=ID or NAME=ID:EFFORT")
        if effort and name == "opencode":
            raise ValueError(f"--model {spec!r}: Orca takes no effort for OpenCode; give NAME=ID")
        models[name] = (model, effort)
    return models


HOST_TIMEOUT = 10  # seconds for asking Orca where the workspace runs its agents
CONFIG_LIMIT = 1024 * 1024  # bytes a project config may hold
# OpenCode project config files, in each directory from where it starts up to
# the worktree root, and the keys in them that change which provider serves a model.
PROJECT_CONFIGS = ("opencode.json", "opencode.jsonc", os.path.join(".opencode", "opencode.json"),
                   os.path.join(".opencode", "opencode.jsonc"))
PROVIDER_KEYS = ("provider", "providers", "disabled_providers", "enabled_providers")


def local_workspace(clients, command: list) -> Optional[str]:
    """The path of the current Orca workspace when Orca says it runs its agents
    on this machine (`worktree show`: `hostId` and `identity.executionHostId`
    both `local`), else None. An SSH host, a WSL distro, a paired server, no
    answer or no path is not this machine."""
    try:
        shown = call(command, "worktree", "show", "--worktree", "current", env=clients.git_environment(),
                     deadline=time.monotonic() + HOST_TIMEOUT)
    except OrcaError:
        return None
    worktree = shown.get("worktree") if isinstance(shown.get("worktree"), dict) else {}
    identity = worktree.get("identity") if isinstance(worktree.get("identity"), dict) else {}
    path = worktree.get("path")
    if worktree.get("hostId") != "local" or identity.get("executionHostId") != "local":
        return None
    return path if isinstance(path, str) and os.path.isabs(path) and "\0" not in path else None


def read_limited(path: str) -> str:
    """The text of `path`, opened once without waiting for a writer; OSError
    unless what was opened is a regular file of at most CONFIG_LIMIT bytes."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))  # no O_NONBLOCK on Windows
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise OSError(f"{path} is no regular file")
        data = fh.read(CONFIG_LIMIT + 1)
    if len(data) > CONFIG_LIMIT:
        raise OSError(f"{path} is larger than {CONFIG_LIMIT} bytes")
    return data.decode("utf-8", "replace")


def project_providers(clients, starts) -> bool:
    """Whether an OpenCode project config in a directory OpenCode may start in
    (each of `starts` up to its worktree root) names providers, or cannot be
    read: one that is no regular file (a FIFO would block the read) or larger
    than CONFIG_LIMIT counts as unreadable. OpenCode lays such a file over the
    user's config, which opencode_config reads alone."""
    for start in starts:
        folder = os.path.realpath(start)
        while True:
            for name in PROJECT_CONFIGS:
                path = os.path.join(folder, name)
                if not os.path.lexists(path):
                    continue
                try:
                    data = clients.parse_jsonc(read_limited(path))
                except (OSError, ValueError, RecursionError):
                    return True
                if not isinstance(data, dict) or any(key in data for key in PROVIDER_KEYS):
                    return True
            parent = os.path.dirname(folder)
            if os.path.lexists(os.path.join(folder, ".git")) or parent == folder:
                break
            folder = parent
    return False


def opencode_model(clients, command: list, starts) -> Optional[str]:
    """The model the local host runs OpenCode on (the user's `ccl-review`
    agent's, else the top-level one), when Orca runs OpenCode on this machine
    from the same config. None when the user's config cannot be read or names
    no model; when the model names no known family, or its provider maps it to
    an upstream id of another or of no known family; when config content is
    given inline; when Orca runs the workspace's agents elsewhere or cannot say
    where; and when a project config there or around `starts` names providers.
    Orca starts OpenCode on the config's top-level default and never reports
    which model runs, so this is the model to ask for."""
    if os.environ.get("OPENCODE_CONFIG_CONTENT"):
        return None
    try:
        model, _, table = clients.opencode_config()
    except (OSError, ValueError, RecursionError, clients.Unavailable):
        return None
    # The catalog name decides, not a `#variant`, and the full id the worker
    # is judged by must name the same family.
    family = clients.identity.family(model.split("#", 1)[0]) if model else None
    upstream = clients.opencode_upstream_models(model, table) if family else []
    if family is None or any(clients.identity.family(name) != family for name in [model, *upstream]):
        return None
    workspace = local_workspace(clients, command)
    if workspace is None or project_providers(clients, [workspace, *starts]):
        return None
    return model


def host(clients, command: list, models: dict, agents: dict, classify, cwd: Optional[str] = None):
    """The Orca host for clients.select_reviewers: offers a Worker per client
    Orca can start, with the model requested for it (for OpenCode, without
    one, the model of opencode_model, looked up once). `agents` holds the
    user's settings by name: the Orca agent of one that is not built in, and a
    declared family. `cwd` is the reviewed checkout."""
    found = []

    def offer(name: str):
        own = agents.get(name)
        agent = AGENTS.get(name) or (own.orca_agent if own else None)
        if not agent:
            return None, "not_offered_by_host"
        model, effort = models.get(name, (None, None))
        if model is None and name == "opencode":
            if not found:
                found.append(opencode_model(clients, command, [os.getcwd(), *([cwd] if cwd else [])]))
            model = found[0]
        return Worker(clients, name, command, model, effort, agent, own.family if own else None, classify), None
    return offer


def worker_error(messages, dispatch: str) -> Optional[str]:
    """The error Orca reported for this worker's turn, or None. Such a worker
    stays unsettled in `worker-show`; only its escalation says it stopped."""
    for message in messages if isinstance(messages, list) else ():
        if not isinstance(message, dict) or message.get("type") != "escalation":
            continue
        payload = message.get("payload")
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except (ValueError, RecursionError):
                continue
        if isinstance(payload, dict) and payload.get("dispatchId") == dispatch:
            error = payload.get("error")
            if isinstance(error, str) and error:
                return error
    return None


class Worker:
    """One review client run as an Orca worker; quacks like a clients.Client."""
    copy = False
    live = False

    def __init__(self, clients, name: str, command: list, model: Optional[str], effort: Optional[str],
                 agent: Optional[str] = None, declared: Optional[str] = None, classify=lambda text: None):
        self.clients, self.name, self.command = clients, name, command
        self.binary, self.model, self.effort = name, model, effort
        self.agent, self.declared, self.classify = agent or AGENTS[name], declared, classify

    def orca(self, *args: str, **kwargs) -> dict:
        return call(self.command, *args, env=self.clients.git_environment(), **kwargs)

    def identify(self, reported: str = ""):
        """(family, where it comes from) for the model Orca reported, else the
        one requested, else the client's own. The model Orca reports wins; one
        no family matches is unknown, whatever the client. A family the user
        declared counts only where neither model names one."""
        identity = self.clients.identity
        family = identity.reviewer_family(self.name, reported or self.model)
        if family:
            return family, "reported" if reported else "model" if self.model else "default"
        if self.declared and not identity.family(reported) and not identity.family(self.model):
            return self.declared, "declared"
        return None, None

    def snapshot(self):
        """(family, model, None). With no model requested, a client's default
        model's family lets selection skip a same-family client before any
        start; a family that cannot be told yet is the runtime marker."""
        family, _ = self.identify()
        return family or (None if self.model else self.clients.RUNTIME_FAMILY), self.model, None

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        clients = self.clients
        end = time.monotonic() + timeout
        reserve = min(CLOSE_RESERVE, timeout / 4)
        deadline = end - reserve  # polling and the answer; the rest is teardown's
        box = clients.scratch_dir("orca-answer-")
        answer = os.path.join(box, "answer.md")
        # The worker opens in the caller's Orca workspace (where the user is
        # watching); the reviewed checkout need not be one Orca manages, so the
        # spec names it and every command runs there.
        spec = (prompt + f"\nThe repository under review is {os.path.realpath(cwd)}: change into that "
                "directory first and run every command there.\n"
                "Do not modify anything except one file: when you are done, "
                f"write your final answer to this file: {answer}\n"
                "Write only the answer in the output format above to that file, then stop.\n")
        if self.name in clients.MENTION_READERS and "@" in spec:
            # The runner checked the prompt; this checks what the worker adds
            # (the repository's real path, the answer file).
            shutil.rmtree(box, ignore_errors=True)
            return clients.Run("ineligible", reason="prompt_names_file")
        args = ["orchestration", "worker-start", "--spec-file", "-", "--agent", self.agent,
                "--worktree", "current", "--task-title", f"code {context.mode} ({self.name})"]
        if self.model:
            args += ["--model", self.model] + (["--effort", self.effort] if self.effort else [])
        if deadline - LAST_LOOK <= time.monotonic():
            # No poll could follow the start: a worker started now could
            # never be credited.
            shutil.rmtree(box, ignore_errors=True)
            return clients.Run("timeout")
        # Every exit leaves the worker either released (settled) or stopped.
        dispatch, settled = None, False
        try:
            if self.name == "codex":
                self.sync_hook_trust(meta, deadline)
                if deadline - LAST_LOOK <= time.monotonic():  # the sync took the last poll
                    return clients.Run("timeout")
            try:
                receipt = self.orca(*args, stdin=spec, deadline=end - reserve / 2)
            except OrcaError as exc:
                dispatch = find_dispatch(exc.payload)  # a failed start can still leave a worker
                if blocked_on_hook_review(exc.payload):
                    meta["waiting_on"] = "hook-review"
                    return clients.Run("ineligible", reason="codex_hook_review_pending")
                failure = self.classify(start_error(exc.payload)) or ""
                if time.monotonic() >= deadline:
                    return clients.Run("timeout", failure=failure)
                return clients.Run("missing", stderr=str(exc), failure=failure)
            except BaseException as exc:  # an interrupt: stop what the start printed, then end the run
                dispatch = find_dispatch(getattr(exc, "orca_payload", None))
                raise
            dispatch = receipt.get("dispatchId")
            if not isinstance(dispatch, str) or not dispatch:
                return clients.Run("missing", stderr="worker-start returned no dispatchId")
            if blocked_on_hook_review(receipt):  # a live worker Orca already saw parked on it
                meta["waiting_on"] = "hook-review"
                return clients.Run("ineligible", reason="codex_hook_review_pending")
            model = receipt.get("model") if isinstance(receipt.get("model"), str) else ""
            reported = bool(model)
            meta.update(model=model or self.model or "")
            family, refused = self.judge(model, meta, context.implementer)
            if refused:
                return refused
            state, waits, last_wait, polls = "", 0, None, 0
            # No Orca call starts after `last_poll`: each is granted at least
            # LAST_LOOK, and the rest of the attempt is teardown's.
            last_poll = deadline - LAST_LOOK
            # A worker whose family is still unknown is passed over once this
            # passes: Orca reads an agent's model within seconds of its start.
            model_by = time.monotonic() + min(MODEL_WAIT, (deadline - time.monotonic()) / 4)
            while True:
                if time.monotonic() > last_poll:
                    return clients.Run("timeout", family=family)
                if family is None and time.monotonic() >= model_by:
                    meta["model_reported"] = False
                    return clients.Run("ineligible", reason="reviewer_family_unknown")
                try:
                    shown = self.orca("orchestration", "worker-show", "--dispatch", dispatch, deadline=deadline)
                except OrcaError as exc:
                    if time.monotonic() >= deadline:
                        return clients.Run("timeout", family=family)
                    return clients.Run("ran", 1, stderr=str(exc), family=family)
                state = str(shown.get("state") or "")
                # The model Orca reads from the running agent wins over the
                # receipt's and a requested one; with neither it is the only
                # way to learn the family. It is read on each poll until Orca
                # names one or the wait ends, so polls do not double for good,
                # and no read starts after the wait or the last poll.
                seen = None  # what this poll's full read said: None when it did not run or failed
                if not reported and time.monotonic() < min(model_by, last_poll):
                    # Bounded by the wait while the family is unknown, so a
                    # stalled read cannot spend the working time.
                    seen = self.running_model(dispatch, min(deadline, model_by) if family is None else deadline)
                    if seen:
                        reported = True
                        meta["model"] = seen
                        family, refused = self.judge(seen, meta, context.implementer)
                        if refused:
                            return refused
                if family is None and (shown.get("stage") == "settled" or time.monotonic() >= model_by):
                    # Its answer, if any, cannot be credited to a family.
                    meta["model_reported"] = False
                    return clients.Run("ineligible", reason="reviewer_family_unknown")
                if shown.get("stage") == "settled":
                    settled = True
                    break
                # A mailbox read must end before the last poll, or a worker that
                # settles meanwhile is timed out unseen.
                mail = polls % MAIL_POLLS == 0 and last_poll - time.monotonic() >= MAIL_FLOOR
                error = self.reported_error(receipt.get("runId"), dispatch, last_poll) if mail else None
                polls += 1
                if error:
                    return clients.Run("ran", 1, stderr=error, family=family, failure=self.classify(error) or "")
                # Only the same wait seen on WAIT_POLLS polls in a row counts, so
                # a prompt Orca answers itself, or one replaced by another, passes.
                wait = person_wait(shown)
                waits = waits + 1 if wait is not None and wait == last_wait else 1 if wait is not None else 0
                last_wait = wait
                if waits >= WAIT_POLLS:
                    return self.passed_over_waiting(dispatch, wait, meta, deadline, family)
                left = last_poll - time.monotonic()
                if left <= 0:
                    return clients.Run("timeout", family=family)
                time.sleep(min(POLL_SECONDS, left - WAKE_EARLY if left > WAKE_EARLY else left))
            if state not in ("succeeded", "completed", "done"):
                error = shown.get("lastError")
                if (not isinstance(error, str) or not error) and deadline - time.monotonic() >= MAIL_FLOOR:
                    error = self.reported_error(receipt.get("runId"), dispatch, deadline) or ""
                error = error if isinstance(error, str) else ""
                return clients.Run("ran", 1, stderr=f"worker settled in state {state!r}: {error}", family=family,
                                   failure=self.classify(error) or "")
            if seen is None:
                # Before an answer is credited, the model Orca reports for the
                # settled worker decides once more: the agent may have switched,
                # and a requested or declared family may have stood in. Like the
                # start, this read may use half the teardown reserve; with no
                # time for it, or no answer from Orca, nothing is credited.
                # Less the half second a timed-out call spends draining its pipes.
                check_by = end - reserve / 2 - DRAIN_FLOOR
                if check_by - time.monotonic() < LAST_LOOK:
                    return clients.Run("timeout", family=family)
                seen = self.running_model(dispatch, check_by)
                if seen is None:
                    return clients.Run("ran", 1, stderr="orca worker-show --full gave no model check for the settled "
                                       "worker", family=family)
                if seen:
                    meta["model"] = seen
                    family, refused = self.judge(seen, meta, context.implementer)
                    if refused:
                        return refused
            text = ""
            if os.path.isfile(answer) and not os.path.islink(answer):
                with open(answer, encoding="utf-8", errors="replace") as fh:
                    text = fh.read(ANSWER_LIMIT + 1)
            if len(text) > ANSWER_LIMIT:
                return clients.Run("ran", 1, stderr=f"answer longer than {ANSWER_LIMIT} characters", family=family)
            # The worker's turn is not visible here: it finished, but whether it
            # read the saved diff is unknown, so the result is not a formal pass.
            return clients.Run("ran", 0, text, family=family, completed=True, read_diff=None)
        finally:
            with clients.shielded():  # a second interrupt must not leave the worker running
                if dispatch:
                    # Released once settled (its tab closes now); otherwise stopped,
                    # including on timeout, a refused model or an interrupt.
                    self.close(dispatch, settled, end)
                shutil.rmtree(box, ignore_errors=True)

    def judge(self, model: str, meta: dict, implementer: str):
        """(family, None) for a worker that may go on, (None, the run) for one
        passed over. With no model requested or reported the family stays
        unknown for now: Orca may start a client on a default of its own. A
        default model's family only lets selection skip a same-family client
        before start. A model of no known family, or the implementer's, voids
        the attempt."""
        family, source = self.identify(model)
        if source == "default":
            return None, None
        if family:
            meta["family_source"] = source
        if family is None and (model or self.model):
            meta.pop("family_source", None)  # a family an earlier model gave no longer holds
            return None, self.clients.Run("ineligible", reason="reviewer_family_unknown")
        if family is not None and family == implementer:
            return None, self.clients.Run("ineligible", reason="same_family", family=family)
        return family, None

    def running_model(self, dispatch: str, deadline: float) -> Optional[str]:
        """The model Orca reads from the running agent (`projection.provider.
        model` in the full `worker-show`), "" when it names none (an agent
        started on its own default shows its model only once it runs), or
        None when Orca did not answer or answered without a provider."""
        try:
            shown = self.orca("orchestration", "worker-show", "--dispatch", dispatch, "--full", deadline=deadline)
        except OrcaError:
            return None
        projection = shown.get("projection")
        provider = projection.get("provider") if isinstance(projection, dict) else None
        if not isinstance(provider, dict):
            return None
        model = provider.get("model")
        return model.strip() if isinstance(model, str) else ""

    def reported_error(self, run_id, dispatch: str, deadline: float) -> Optional[str]:
        """This worker's error in the Run's mailbox, or None. `inbox` leaves
        the mail unread for the session that owns it; an Orca that cannot
        answer costs the attempt nothing but the early exit. Only the
        coordinator's mailbox is read, not the mail of every worker."""
        if not isinstance(run_id, str) or not run_id:
            return None
        now = time.monotonic()
        try:
            mail = self.orca("orchestration", "inbox", "--terminal", f"run:{run_id}", "--full", "--limit", MAIL_LIMIT,
                             deadline=now + min(MAIL_TIMEOUT, (deadline - now) / 4))
        except OrcaError:
            return None
        return worker_error(mail.get("messages"), dispatch)

    def sync_hook_trust(self, meta: dict, deadline: float) -> None:
        """Run the plugin's hook trust sync before a Codex worker starts, so an
        approval the user gave in one Codex home reaches the others when the
        user consented to syncing; without consent it reports `disabled`,
        starts no Codex and writes nothing. Bounded by SYNC_SECONDS and by the
        deadline less the time a stopped sync needs; the worker starts either
        way, and a worker that then stops on the prompt is passed over."""
        if not os.path.isfile(TRUST_CHECKER):
            meta["hook_trust_sync"] = "checker-missing"
            return
        # A quarter of the working time at most, so the review keeps the rest,
        # and never so late that stopping and reaping the sync would pass the deadline.
        now = time.monotonic()
        budget = min(SYNC_SECONDS, (deadline - now) / 4, deadline - now - TERM_GRACE - REAP_TIMEOUT)
        if budget < 1:
            meta["hook_trust_sync"] = "skipped"
            return
        code, report = run_checker(["sync", "--json"], self.clients.git_environment(), now + budget,
                                   self.clients.shielded)
        status = report.get("status") if report else None
        if code is None:
            meta["hook_trust_sync"] = "timeout"
        elif status == "disabled":
            meta["hook_trust_sync"] = "not-enabled"
        else:
            meta["hook_trust_sync"] = status if status in SYNC_STATUSES else "failed" if code else "unknown"

    def passed_over_waiting(self, dispatch: str, wait: str, meta: dict, deadline: float, family):
        """The run for a worker parked on a prompt only a person can answer,
        which a review never gets; the caller's cleanup stops the worker. The
        prompt is a hook review when Orca's reason names one; when its reason
        names no prompt, the last lines of the worker's output decide."""
        hook = bool(HOOK_REVIEW.search(wait))
        # The read is skipped when it could not end by the deadline (MAIL_FLOOR).
        if not hook and not re.search(r"-prompt\b", wait) and deadline - time.monotonic() >= MAIL_FLOOR:
            try:
                output = self.orca("orchestration", "worker-read", "--dispatch", dispatch, "--source", "terminal",
                                   "--limit", WAIT_READ_LINES,
                                   deadline=min(deadline, time.monotonic() + WAIT_READ_SECONDS))
            except OrcaError:
                output = {}
            hook = any(HOOK_REVIEW.search(text) for text in strings(output))
        meta["waiting_on"] = "hook-review" if hook else "input"
        reason = "codex_hook_review_pending" if hook else "reviewer_waits_for_input"
        # Only Orca's own reason code (`agent-sign-in-prompt`) names a failure;
        # a prompt's text can quote anything.
        code = wait.split(" (via ", 1)[0]
        failure = self.classify(code) if re.fullmatch(r"[a-z0-9-]+-prompt", code) else None
        return self.clients.Run("ineligible", reason=reason, family=family, failure=failure or "")

    def close(self, dispatch: str, settled: bool, end: float) -> None:
        """Release a settled worker; stop any other, then try a release in case
        the stop was refused because the worker settled meanwhile. Each call
        ends by `end`; a stop cut there is not followed by a release. Stopping
        a worker that had already failed closes nothing, so it is released too."""
        reason = None
        for action in ("worker-release",) if settled else ("worker-stop", "worker-release"):
            try:
                done = self.orca("orchestration", action, "--dispatch", dispatch, deadline=end)
                if not done.get("alreadySettled") or action == "worker-release":
                    return
            except OrcaError as exc:
                reason = exc
            if time.monotonic() >= end:
                break
        warn(f"  orca: worker {dispatch} may still be running: {reason}")


def warn(text: str) -> None:
    """One line on stderr that can neither fail the run nor reach stdout."""
    if sys.stderr is None:  # closed at start; print(file=None) would write to stdout
        return
    try:
        print(text, file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass
