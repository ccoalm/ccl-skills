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
skipped. The model in the start receipt is classified again (the requested
model when the receipt names none), and one of the implementer's or of no
known family, or no model at all, voids the attempt.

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
"""
# Loaded by path and never registered in sys.modules, so no string annotations
# (and no `from __future__ import annotations`) in dataclasses here.
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
from typing import Optional

# Review client name -> Orca agent id. Kimi has no Orca agent.
AGENTS = {"claude": "claude", "codex": "codex", "gemini": "antigravity", "grok": "grok", "opencode": "opencode"}
CALL_TIMEOUT = 60  # seconds for one orca CLI call
CLOSE_RESERVE = 20  # seconds of an attempt held back for stopping or releasing its worker
REAP_TIMEOUT = 5  # seconds to drain a killed call's pipes
POLL_SECONDS = 2
ANSWER_LIMIT = 1024 * 1024
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")


class OrcaError(Exception):
    """An orca CLI call failed or answered something unreadable; `payload` is
    its parsed JSON output, when it printed any."""

    def __init__(self, message: str, payload=None):
        super().__init__(message)
        self.payload = payload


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
        drain = REAP_TIMEOUT if deadline is None else min(REAP_TIMEOUT, max(0.5, deadline - time.monotonic()))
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


def host(clients, command: list, models: dict):
    """The Orca host for clients.select_reviewers: offers a Worker per client
    Orca can start, with the model requested for it."""
    def offer(name: str):
        if name not in AGENTS:
            return None, "not_offered_by_host"
        model, effort = models.get(name, (None, None))
        return Worker(clients, name, command, model, effort), None
    return offer


class Worker:
    """One review client run as an Orca worker; quacks like a clients.Client."""
    copy = False
    live = False

    def __init__(self, clients, name: str, command: list, model: Optional[str], effort: Optional[str]):
        self.clients, self.name, self.command = clients, name, command
        self.binary, self.model, self.effort = name, model, effort

    def orca(self, *args: str, **kwargs) -> dict:
        return call(self.command, *args, env=self.clients.git_environment(), **kwargs)

    def snapshot(self):
        """(family, model, requested family): the requested model's family; with
        none requested, the client's default model's family (so selection can
        skip a same-family client before any start) or the runtime marker. Only
        a requested or reported model is credited: Orca may start a client on
        a default of its own."""
        family = self.clients.identity.reviewer_family(self.name, self.model)
        if family is None and not self.model:
            family = self.clients.RUNTIME_FAMILY
        return family, self.model, family if self.model else None

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        clients = self.clients
        # Selection refused a requested model of no or the implementer's family.
        selected = snapshot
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
        args = ["orchestration", "worker-start", "--spec-file", "-", "--agent", AGENTS[self.name],
                "--worktree", "current", "--task-title", f"code {context.mode} ({self.name})"]
        if self.model:
            args += ["--model", self.model] + (["--effort", self.effort] if self.effort else [])
        # Every exit leaves the worker either released (settled) or stopped.
        dispatch, settled = None, False
        try:
            try:
                receipt = self.orca(*args, stdin=spec, deadline=end - reserve / 2)
            except OrcaError as exc:
                dispatch = find_dispatch(exc.payload)  # a failed start can still leave a worker
                if time.monotonic() >= deadline:
                    return clients.Run("timeout")
                return clients.Run("missing", stderr=str(exc))
            except BaseException as exc:  # an interrupt: stop what the start printed, then end the run
                dispatch = find_dispatch(getattr(exc, "orca_payload", None))
                raise
            dispatch = receipt.get("dispatchId")
            if not isinstance(dispatch, str) or not dispatch:
                return clients.Run("missing", stderr="worker-start returned no dispatchId")
            model = receipt.get("model") if isinstance(receipt.get("model"), str) else ""
            meta.update(model=model or self.model or "")
            # The model Orca reports wins over the one requested; one it names
            # but no family matches is unknown, whatever the client, and with
            # neither the family is unknown.
            family = clients.identity.family(model) if model else selected
            if family is None or family == context.implementer:
                return clients.Run("ineligible", reason="same_family" if family else "reviewer_family_unknown",
                                   family=family or "")
            state = ""
            while True:
                if time.monotonic() >= deadline:  # the rest of the attempt is teardown's
                    return clients.Run("timeout", family=family)
                try:
                    shown = self.orca("orchestration", "worker-show", "--dispatch", dispatch, deadline=deadline)
                except OrcaError as exc:
                    if time.monotonic() >= deadline:
                        return clients.Run("timeout", family=family)
                    return clients.Run("ran", 1, stderr=str(exc), family=family)
                state = str(shown.get("state") or "")
                if shown.get("stage") == "settled":
                    settled = True
                    break
                left = deadline - time.monotonic()
                if left <= 0:
                    return clients.Run("timeout", family=family)
                time.sleep(min(POLL_SECONDS, left))
            if state not in ("succeeded", "completed", "done"):
                return clients.Run("ran", 1, stderr=f"worker settled in state {state!r}", family=family)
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

    def close(self, dispatch: str, settled: bool, end: float) -> None:
        """Release a settled worker; stop any other, then try a release in case
        the stop was refused because the worker settled meanwhile. Each call
        ends by `end`; a stop cut there is not followed by a release."""
        reason = None
        for action in ("worker-release",) if settled else ("worker-stop", "worker-release"):
            try:
                self.orca("orchestration", action, "--dispatch", dispatch, deadline=end)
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
