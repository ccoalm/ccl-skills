"""The Orca host for review_diff.py: each reviewer runs as a visible Orca worker.

`--host orca` starts every attempt with `orca orchestration worker-start` in
the current worktree, so the review shows up as its own Orca session. The
worker writes its final answer to a private file; this host waits for the
worker to settle, reads that file and releases the worker so its tab closes.
The model's family comes from the start receipt and is checked before the
answer counts.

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
import subprocess
import time
from typing import Optional

# Review client name -> Orca agent id. Kimi has no Orca agent.
AGENTS = {"claude": "claude", "codex": "codex", "gemini": "antigravity", "grok": "grok", "opencode": "opencode"}
# Clients whose family is fixed; the others run whatever model Orca picks.
FIXED_FAMILY = {"claude": "claude", "codex": "codex"}
CALL_TIMEOUT = 60  # seconds for one orca CLI call
POLL_SECONDS = 2
ANSWER_LIMIT = 1024 * 1024
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")


class OrcaError(Exception):
    """An orca CLI call failed or answered something unreadable."""


def cli() -> Optional[list]:
    """The orca CLI command, from ORCA_CLI_COMMAND (set in Orca terminals)."""
    command = os.environ.get("ORCA_CLI_COMMAND", "").strip()
    return shlex.split(command) if command else None


def call(command: list, *args: str, stdin: str = "", deadline: Optional[float] = None) -> dict:
    """One orca CLI call, bounded by CALL_TIMEOUT and by `deadline` when given."""
    limit = CALL_TIMEOUT if deadline is None else max(1.0, min(CALL_TIMEOUT, deadline - time.monotonic()))
    try:
        proc = subprocess.run([*command, *args, "--json"], input=stdin, capture_output=True, text=True,
                              timeout=limit, start_new_session=True)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OrcaError(f"orca {' '.join(args[:2])}: {exc}") from exc
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        data = None
    if proc.returncode != 0 or not isinstance(data, dict) or not data.get("ok", True):
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise OrcaError(f"orca {' '.join(args[:2])} exited {proc.returncode}: {detail[-1] if detail else ''}")
    result = data.get("result")
    return result if isinstance(result, dict) else {}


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
        models[name] = (model, effort)
    return models


def select(clients, order: str, implementer: str, command: list, models: dict):
    """Return (reviewers, skipped) for the Orca host, in the order given."""
    reviewers, skipped = [], []
    for name in (s.strip() for s in order.split(",")):
        if name not in clients.CLIENTS or implementer not in clients.KNOWN_FAMILIES:
            continue
        if name not in AGENTS:
            skipped.append({"client": name, "reason": "not_offered_by_host"})
            continue
        fixed = FIXED_FAMILY.get(name)
        model, effort = models.get(name, (None, None))
        if fixed == implementer:
            skipped.append({"client": name, "reason": "same_family", "model": model or ""})
            continue
        worker = Worker(clients, name, command, model, effort)
        reviewers.append(clients.Reviewer(worker, fixed or clients.RUNTIME_FAMILY, model, None))
    return reviewers, skipped


class Worker:
    """One review client run as an Orca worker; quacks like a clients.Client."""
    copy = False
    live = False

    def __init__(self, clients, name: str, command: list, model: Optional[str], effort: Optional[str]):
        self.clients, self.name, self.command = clients, name, command
        self.binary, self.model, self.effort = name, model, effort

    def run(self, snapshot, prompt, cwd, diff_dir, timeout, meta, context=None):
        clients = self.clients
        deadline = time.monotonic() + timeout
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
        args = ["orchestration", "worker-start", "--spec-file", "-", "--agent", AGENTS[self.name],
                "--worktree", "current", "--task-title", f"code {context.mode} ({self.name})"]
        if self.model:
            args += ["--model", self.model] + (["--effort", self.effort] if self.effort else [])
        # Every exit leaves the worker either released (settled) or stopped.
        dispatch, settled = None, False
        try:
            try:
                receipt = call(self.command, *args, stdin=spec, deadline=deadline)
            except OrcaError as exc:
                return clients.Run("missing", stderr=str(exc))
            dispatch = receipt.get("dispatchId")
            if not isinstance(dispatch, str) or not dispatch:
                return clients.Run("missing", stderr="worker-start returned no dispatchId")
            model = receipt.get("model") if isinstance(receipt.get("model"), str) else ""
            meta.update(model=model or self.model or "")
            family = clients.model_family(model) or FIXED_FAMILY.get(self.name)
            if family is None or family == context.implementer:
                return clients.Run("ineligible", reason="same_family" if family else "reviewer_family_unknown",
                                   family=family or "")
            state = ""
            while True:
                try:
                    shown = call(self.command, "orchestration", "worker-show", "--dispatch", dispatch,
                                 deadline=deadline)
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
                    text = fh.read(ANSWER_LIMIT)
            return clients.Run("ran", 0, text, family=family)
        finally:
            if dispatch:
                # Released once settled (its tab closes now); otherwise stopped,
                # including on timeout, a refused model or an interrupt.
                self.close(dispatch, "worker-release" if settled else "worker-stop")
            shutil.rmtree(box, ignore_errors=True)

    def close(self, dispatch: str, action: str) -> None:
        try:
            call(self.command, "orchestration", action, "--dispatch", dispatch)
        except OrcaError:
            pass
