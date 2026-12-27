#!/usr/bin/env python3
"""Regression tests for the ACP transport and the Orca host of review_diff.py.

A fake ACP agent and a fake `orca` CLI, written into a temp dir at run time,
stand in for the real tools; FAKE_* variables choose their behavior and they
log what they saw. Run directly: python3 test_review_diff_acp.py
"""
import contextlib
import datetime
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
RUNNER = HERE / "review_diff.py"
sys.path.insert(0, str(HERE))
import review_diff_acp as acp  # noqa: E402

# What agy 1.6.4 answered when its quota was used up.
QUOTA_NOTICE = ("\u26a0 Individual quota reached. Please upgrade your subscription to increase your limits. "
                "Resets in 112h11m55s.")

FAKE_AGENT = r'''
import json, os, sys, time
log = open(os.environ["FAKE_ACP_LOG"], "a")
# FAKE_ACP_AGY / FAKE_ACP_GROK pick one binary's behavior, FAKE_ACP both;
# FAKE_ACP_ANSWER_AGY / FAKE_ACP_ANSWER_GROK and FAKE_ACP_ANSWER its answer.
mode = os.environ.get("FAKE_ACP_" + os.environ["FAKE_ACP_BINARY"].upper(), os.environ.get("FAKE_ACP", "answer"))
model = os.environ.get("FAKE_ACP_MODEL_" + os.environ["FAKE_ACP_BINARY"].upper(),
                       os.environ.get("FAKE_ACP_MODEL", "gemini-4-neon-high"))
answer = os.environ.get("FAKE_ACP_ANSWER_" + os.environ["FAKE_ACP_BINARY"].upper(),
                        os.environ.get("FAKE_ACP_ANSWER", "No findings."))
nid = [1000]
prompts = [0]
def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n"); sys.stdout.flush()
def note(kind, **kw):
    log.write(json.dumps(dict(kind=kind, **kw)) + "\n"); log.flush()
def update(sid, **u):
    extra = {"id": None} if mode == "nullfields" else {}
    send({"jsonrpc": "2.0", **extra, "method": "session/update", "params": {"sessionId": sid, "update": u}})
def ask(method, params):
    nid[0] += 1
    send({"jsonrpc": "2.0", "id": nid[0], "method": method, "params": params})
    while True:
        msg = json.loads(sys.stdin.readline())
        if msg.get("id") == nid[0]:
            return msg
        note("unexpected", msg=msg)
note("argv", argv=sys.argv[1:], cwd=os.getcwd(), pwd=os.environ.get("PWD"), oldpwd=os.environ.get("OLDPWD"))
for line in sys.stdin:
    msg = json.loads(line)
    method, mid = msg.get("method"), msg.get("id")
    note("recv", method=method, params=msg.get("params"))
    if method == "initialize":
        version = 2 if mode == "version2" else 1
        send({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": version, "agentCapabilities": {}}})
    elif method == "session/new":
        if mode == "badconfig":
            send({"jsonrpc": "2.0", "id": mid, "result": {"sessionId": "s1", "configOptions": 5}})
        elif mode == "configmodel":
            send({"jsonrpc": "2.0", "id": mid, "result": {"sessionId": "s1", "models": {"currentModelId": ""},
                  "configOptions": [{"id": "model", "currentValue": model}]}})
        else:
            if mode == "early_switch":  # a switch for the session about to be answered
                update("s1", sessionUpdate="config_option_update",
                       configOptions=[{"id": "model", "currentValue": "claude-opus-5-5"}])
            if mode == "early_other":  # before the session id is known
                update("other", sessionUpdate="config_option_update",
                       configOptions=[{"id": "model", "currentValue": "claude-opus-5-5"}])
                res = ask("session/request_permission", {"sessionId": "other", "toolCall": {"toolCallId": "t7", "kind": "read", "title": "Read w"},
                          "options": [{"optionId": "ok", "kind": "allow_once", "name": "Allow"},
                                      {"optionId": "nope", "kind": "reject_once", "name": "Reject"}]})
                note("permission", result=res.get("result"))
            send({"jsonrpc": "2.0", "id": mid, "error": None,
                  "result": {"sessionId": "s1", "models": {"currentModelId": model}}})
        if mode == "stall":  # stops reading its stdin
            time.sleep(60)
    elif method == "session/set_mode":
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
    elif method == "session/cancel":
        note("cancel")
    elif method == "session/prompt":
        sid = "s1"
        prompts[0] += 1
        first = prompts[0] == 1
        cwd = msg["params"].get("_cwd") or os.getcwd()
        update(sid, sessionUpdate="agent_thought_chunk", content={"type": "text", "text": "thinking about it"})
        update(sid, sessionUpdate="agent_message_chunk", content={"type": "text", "text": "Let me read the diff."})
        # The read names the copy's saved diff and returns its numbered lines,
        # as Antigravity reports it.
        diff = os.path.join(cwd, ".ccl-code-review-change.diff")
        skip = mode == "noread" or (mode == "deny_cancel_noread" and not first)
        read = os.path.join(cwd, "notes.txt") if skip or mode == "rawdesc" else diff
        try:
            text = open(diff if mode == "rawdesc" else read, encoding="utf-8").read()
        except OSError:
            text = ""
        if mode == "partial":
            text = text.split("\n")[0]
        note("read", text=text)
        shown = "\n".join(f"{n}: {line}" for n, line in enumerate(text.split("\n"), 1))
        raw = {"description": diff} if mode == "rawdesc" else {"Path": read}
        update(sid, sessionUpdate="tool_call", toolCallId=f"t1-{prompts[0]}", title="Read change.diff", kind="read",
               status="in_progress", locations=[{"path": read}], rawInput=raw)
        update(sid, sessionUpdate="tool_call_update", toolCallId=f"t1-{prompts[0]}", status="completed",
               rawOutput=shown, content=[{"type": "content", "content": {"type": "text", "text": shown}}])
        if mode == "edit":
            res = ask("session/request_permission", {"sessionId": sid, "toolCall": {"toolCallId": "t2", "kind": "edit", "title": "Edit x"},
                      "options": [{"optionId": "yes", "kind": "allow_once", "name": "Allow"},
                                  {"optionId": "no", "kind": "reject_once", "name": "Reject"}]})
            note("permission", result=res.get("result"))
            res = ask("session/request_permission", {"sessionId": sid, "toolCall": {"toolCallId": "t3", "kind": "read", "title": "Read y"},
                      "options": [{"optionId": "ok", "kind": "allow_once", "name": "Allow"},
                                  {"optionId": "nope", "kind": "reject_once", "name": "Reject"}]})
            note("permission", result=res.get("result"))
        if mode == "fs":
            res = ask("fs/write_text_file", {"sessionId": sid, "path": "outside/x", "content": "x"})
            note("fs", response=res)
        if mode == "switch_deny" and first:  # moves to another model, then a refusal ends the turn
            update(sid, sessionUpdate="config_option_update",
                   configOptions=[{"id": "model", "currentValue": "claude-opus-5-5"}])
        if mode in ("deny_end", "deny_cancel", "deny_cancel_noread", "deny_twice", "switch_deny"):
            if first or mode == "deny_twice":
                res = ask("session/request_permission", {"sessionId": sid, "toolCall": {"toolCallId": "t9", "kind": "execute", "title": "python3 -c x"},
                          "options": [{"optionId": "y", "kind": "allow_once", "name": "Allow"},
                                      {"optionId": "n", "kind": "reject_once", "name": "Reject"}]})
                note("permission", result=res.get("result"))
                send({"jsonrpc": "2.0", "id": mid, "result": {"stopReason": "cancelled" if mode.startswith("deny_cancel") else "end_turn"}})
                continue
        if mode == "write_cwd":
            open("pwned.txt", "w").write("x")
        if mode == "edit_copy":  # "fixes" the defect in its copy, then finds nothing
            open("app.py", "w").write("def f():\n    return 1\n")
        if mode == "switch_model":
            update(sid, sessionUpdate="config_option_update",
                   configOptions=[{"id": "model", "currentValue": "claude-opus-5-5"}])
        if mode == "empty_model_option":  # an unset model option ahead of the real one
            update(sid, sessionUpdate="config_option_update",
                   configOptions=[{"category": "model", "currentValue": ""},
                                  {"id": "model", "currentValue": "claude-opus-5-5"}])
        if mode == "lock_copy":  # a directory nobody can list, left in the copy
            os.makedirs("locked/inner")
            open("locked/inner/f", "w").write("x")
            os.chmod("locked/inner", 0)
        if mode == "other_session":
            update("s2", sessionUpdate="agent_message_chunk", content={"type": "text", "text": "No findings."})
            res = ask("session/request_permission", {"sessionId": "s2", "toolCall": {"toolCallId": "t5", "kind": "read", "title": "Read z"},
                      "options": [{"optionId": "ok", "kind": "allow_once", "name": "Allow"},
                                  {"optionId": "nope", "kind": "reject_once", "name": "Reject"}]})
            note("permission", result=res.get("result"))
            send({"jsonrpc": "2.0", "id": mid, "result": {"stopReason": "end_turn"}})
            continue
        if mode == "fs_end" and first:  # an unoffered request, then an empty end of turn
            res = ask("fs/write_text_file", {"sessionId": sid, "path": "x", "content": "x"})
            send({"jsonrpc": "2.0", "id": mid, "result": {"stopReason": "end_turn"}})
            continue
        if mode == "idonly":  # the request names only the announced tool call
            res = ask("session/request_permission", {"sessionId": sid, "toolCall": {"toolCallId": "t1"},
                      "options": [{"optionId": "ok", "kind": "allow_once", "name": "Allow"},
                                  {"optionId": "nope", "kind": "reject_once", "name": "Reject"}]})
            note("permission", result=res.get("result"))
        if mode == "deep":
            sys.stdout.write("[" * 200000 + "]" * 200000 + "\n"); sys.stdout.flush()
        if mode == "huge_answer":
            answer = "No findings." + " " * (1024 * 1024) + "\n[P0] Hidden — app.py:1\nx"
        if mode == "abspath":
            answer = f"[P1] Return the old value — {os.getcwd()}/app.py:2\nCallers expect 1."
        if mode == "sigterm_self":
            os.kill(os.getpid(), 15)
        if mode == "interrupt_runner":
            os.kill(os.getppid(), 2)
            time.sleep(60)
        if mode == "hang":
            while True:
                line2 = sys.stdin.readline()
                if not line2:
                    time.sleep(60)
                    continue
                if json.loads(line2).get("method") == "session/cancel":
                    note("cancel")
        if mode in ("escape", "escape_answer"):
            import subprocess
            subprocess.Popen(["sleep", "40"], start_new_session=True)  # inherits stdout and stderr
            if mode == "escape":
                while True:
                    time.sleep(60)
        if mode == "crash":
            sys.stderr.write("x" * 50000 + "agent crashed: boom\n"); sys.stderr.flush()
            sys.exit(3)
        if mode == "nonjson":
            sys.stdout.write("this is not json\n"); sys.stdout.flush()
        stop = "cancelled" if mode == "cancelled" else "end_turn"
        for chunk in (answer[: len(answer) // 2], answer[len(answer) // 2 :]):
            update(sid, sessionUpdate="agent_message_chunk", content={"type": "text", "text": chunk})
        send({"jsonrpc": "2.0", "id": mid, "result": {"stopReason": stop}})
'''

FAKE_ORCA = r'''
import json, os, re, subprocess, sys, time
log = open(os.environ["FAKE_ORCA_LOG"], "a")
args = sys.argv[1:]
log.write(json.dumps(args) + "\n"); log.flush()
if "GIT_NAMESPACE" in os.environ:
    log.write(json.dumps({"git_namespace": os.environ["GIT_NAMESPACE"]}) + "\n"); log.flush()
state_file = os.environ["FAKE_ORCA_STATE"]
mode = os.environ.get("FAKE_ORCA", "answer")
def out(obj):
    print(json.dumps({"ok": True, "result": obj}))
def fail(code, **data):
    print(json.dumps({"ok": False, "error": {"code": code, "message": code, "data": data}}))
    sys.exit(1)
if args[:2] == ["orchestration", "worker-start"]:
    spec = sys.stdin.buffer.read().decode("utf-8", "replace")
    log.write(json.dumps({"spec": spec}) + "\n"); log.flush()
    if os.environ.get("FAKE_ORCA_START") == "fail":  # failed, yet the worker exists
        fail("start_failed", stage="failed", residualResources=[{"kind": "dispatch", "dispatchId": "ctx_9"}])
    if os.environ.get("FAKE_ORCA_START") == "refused" and "grok" in args:  # as the real CLI answers
        print(json.dumps({"ok": False, "result": {
            "dispatchId": "ctx_4", "state": "failed", "failedStage": "dispatch_input",
            "lastError": "The dispatch preamble was not delivered (providerRejected): unknown model id."}}))
        sys.stderr.write("warning: something else\n")
        sys.exit(1)
    if os.environ.get("FAKE_ORCA_START") == "hookblocked":  # the start stopped on Codex's hook review
        fail("start_blocked", dispatchId="ctx_8", state="starting", blockedReason="codex-hooks-review-prompt")
    if os.environ.get("FAKE_ORCA_START") == "hookreceipt":  # a live worker parked on it, reported as success
        out({"dispatchId": "ctx_7", "taskId": "task_7", "state": "starting",
             "blockedReason": "codex-hooks-review-prompt", "model": "gpt-6"})
        sys.exit(0)
    if os.environ.get("FAKE_ORCA_START") == "otherblocked":  # a failed start whose text merely mentions hooks
        fail("start_failed", dispatchId="ctx_6", message="hooks need review was dismissed earlier",
             blockedReason="agent-sign-in-prompt")
    if os.environ.get("FAKE_ORCA_START") == "hang":
        time.sleep(30)
    if os.environ.get("FAKE_ORCA_START") == "late":  # creates the worker late, then answers
        time.sleep(float(os.environ.get("FAKE_ORCA_START_DELAY", "0")))
    if os.environ.get("FAKE_ORCA_START") in ("printhang", "printhelper", "printbad"):  # prints, never exits
        open(state_file, "w").write("started")
        out({"dispatchId": "ctx_5", "taskId": "task_5", "state": "ready", "model": "gpt-6"})
        sys.stdout.flush()
        if os.environ["FAKE_ORCA_START"] == "printbad":  # a cut multibyte character on stderr
            sys.stderr.buffer.write(b"\xe2\x82")
            sys.stderr.flush()
        if os.environ["FAKE_ORCA_START"] == "printhelper":  # a helper outside the group keeps the pipe open
            helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], start_new_session=True)
            open(state_file + ".pid", "w").write(str(helper.pid))
        time.sleep(30)
    m = re.search(r"write your final answer to this file: (\S+)", spec)
    if m and mode in ("answer", "long"):
        text = "x" * (1024 * 1024 + 1) if mode == "long" else os.environ.get("FAKE_ORCA_ANSWER", "No findings.")
        open(m.group(1), "w").write(text)
    open(state_file, "w").write("started")
    open(state_file + ".agent", "w").write(args[args.index("--agent") + 1])
    receipt = {"dispatchId": "ctx_1", "taskId": "task_1", "state": "ready", "agent": args[args.index("--agent") + 1]}
    # Like the real CLI, the receipt names no model; FAKE_ORCA_RECEIPT_MODEL
    # stands in for an Orca that does. The model the agent runs is in
    # `worker-show --full` (FAKE_ORCA_MODEL).
    if os.environ.get("FAKE_ORCA_RECEIPT_MODEL"):
        receipt["model"] = os.environ["FAKE_ORCA_RECEIPT_MODEL"]
    if os.environ.get("FAKE_ORCA_ERROR"):  # a real receipt names its Run
        receipt["runId"] = "run_1"
    out(receipt)
elif args[:2] == ["orchestration", "inbox"]:
    # Like the real CLI with --full: the payload is a JSON string.
    started = open(state_file + ".agent").read()
    reads = int(open(state_file + ".mail").read()) if os.path.exists(state_file + ".mail") else 0
    open(state_file + ".mail", "w").write(str(reads + 1))
    if os.environ.get("FAKE_ORCA_MAIL") == "hang":
        time.sleep(30)
    messages = [{"type": "worker_done", "payload": json.dumps({"dispatchId": "ctx_0"})}]
    if os.environ.get("FAKE_ORCA_ERROR_AGENT", started) == started and reads >= int(
            os.environ.get("FAKE_ORCA_MAIL_AFTER", "0")):
        messages.append({"type": "escalation", "payload": json.dumps({
            "dispatchId": os.environ.get("FAKE_ORCA_ERROR_DISPATCH", "ctx_1"),
            # FAKE_ORCA_ERROR_JSON: the text holds JSON escapes, such as half a surrogate pair.
            "error": json.loads('"%s"' % os.environ["FAKE_ORCA_ERROR"]) if "FAKE_ORCA_ERROR_JSON" in os.environ
            else os.environ["FAKE_ORCA_ERROR"]})})
    out({"messages": messages})
elif args[:2] == ["orchestration", "worker-show"]:
    if mode == "straggler":  # a helper keeps the output pipe open after the CLI is killed
        helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        open(state_file + ".pid", "w").write(str(helper.pid))
        time.sleep(60)
    # FAKE_ORCA_WAIT: the worker of FAKE_ORCA_WAIT_AGENT (default: any) is
    # parked on the prompt FAKE_ORCA_WAIT_REASON names ("always"), only on the
    # first poll ("once"), or on a different prompt each poll ("changing").
    # Like the real CLI, the default view reports it as `waitingOnHuman` and
    # `--full` as `observation.agentWait`.
    full = "--full" in args
    if full:
        # The agent's model, as Orca reads it from the running agent
        # (`projection.provider.model`): FAKE_ORCA_MODEL, none when empty, and
        # only from the FAKE_ORCA_MODEL_AFTER-th full read on.
        reads_file = state_file + ".fullreads"
        reads = int(open(reads_file).read()) if os.path.exists(reads_file) else 0
        open(reads_file, "w").write(str(reads + 1))
        model = os.environ.get("FAKE_ORCA_MODEL", "gpt-6")
        if reads < int(os.environ.get("FAKE_ORCA_MODEL_AFTER", "0")):
            model = ""
        if os.environ.get("FAKE_ORCA_FULL") == "fail":
            fail("show_failed")
        if os.environ.get("FAKE_ORCA_FULL") == "slow":
            time.sleep(20)
        projection = {"provider": {"id": "x", "model": model or None}}
        if os.environ.get("FAKE_ORCA_FULL") == "noprovider":  # a view that says nothing about the agent
            projection = {}
    waiting = os.environ.get("FAKE_ORCA_WAIT")
    agent = open(state_file + ".agent").read() if os.path.exists(state_file + ".agent") else ""
    if waiting and os.environ.get("FAKE_ORCA_WAIT_AGENT", agent) == agent:
        polls_file = state_file + ".polls"
        polls = int(open(polls_file).read()) if os.path.exists(polls_file) else 0
        open(polls_file, "w").write(str(polls + 1))
        if waiting in ("always", "changing") or polls == 0:
            reason = os.environ.get("FAKE_ORCA_WAIT_REASON", "agent-approval-prompt")
            if waiting == "changing":
                reason = f"agent-approval-prompt-{polls}"
            view = {"dispatchId": "ctx_1", "state": "running", "stage": "running"}
            if full:
                view["observation"] = {"agentWait": {"source": "prompt-text", "reason": reason}}
                view["projection"] = projection
            else:
                view["waitingOnHuman"] = f"{reason} (via prompt-text)"
            out(view)
            sys.exit(0)
    # A worker whose turn ended in an error stays unsettled.
    failed = os.environ.get("FAKE_ORCA_ERROR") and "FAKE_ORCA_ERROR_DISPATCH" not in os.environ \
        and os.environ.get("FAKE_ORCA_ERROR_AGENT", agent) == agent
    other = False  # another worker's error: this one settles on its second poll
    if "FAKE_ORCA_ERROR_DISPATCH" in os.environ and not full:
        other = not os.path.exists(state_file + ".shown")
        open(state_file + ".shown", "w").close()
    hang = mode == "hang" or failed or other
    if "FAKE_ORCA_SETTLE_AFTER" in os.environ:  # running until the N-th default view; a full one follows the last
        seen_file = state_file + ".views"
        seen = int(open(seen_file).read()) if os.path.exists(seen_file) else 0
        if full:
            seen -= 1
        else:
            open(seen_file, "w").write(str(seen + 1))
        hang = hang or seen < int(os.environ["FAKE_ORCA_SETTLE_AFTER"])
    view = {"dispatchId": "ctx_1", "state": "running" if hang else "succeeded",
            "stage": "running" if hang else "settled"}
    if full:
        if not hang and os.environ.get("FAKE_ORCA_MODEL_FINAL"):  # the agent switched model before it settled
            projection = {"provider": {"id": "x", "model": os.environ["FAKE_ORCA_MODEL_FINAL"]}}
        view["projection"] = projection
    out(view)
elif args[:2] == ["orchestration", "worker-read"]:
    out({"dispatchId": "ctx_1", "source": "terminal",
         "lines": os.environ.get("FAKE_ORCA_SCREEN", "").split("\n")})
elif args[:2] in (["orchestration", "worker-stop"], ["orchestration", "worker-release"]):
    if os.environ.get("FAKE_ORCA_" + args[1].split("-")[1].upper()) == "slow":
        time.sleep(20)
    if os.environ.get("FAKE_ORCA_" + args[1].split("-")[1].upper()) == "fail":
        fail(args[1].split("-")[1] + "_unknown", processAction=None)
    if args[1] == "worker-stop" and os.environ.get("FAKE_ORCA_STOP") == "settled":
        out({"dispatchId": "ctx_1", "state": "failed", "alreadySettled": True, "processAction": "none"})
        sys.exit(0)
    out({"dispatchId": args[args.index("--dispatch") + 1], "status": "ok"})
elif args[:2] == ["worktree", "show"]:
    # Where the workspace is and runs its agents: FAKE_ORCA_HOST for both host
    # fields unless FAKE_ORCA_EXEC_HOST names the execution host apart; "fail" fails.
    host = os.environ.get("FAKE_ORCA_HOST", "local")
    if host == "fail":
        fail("worktree_not_found")
    # An environment value holds no NUL: the escape `\\u0000` stands for one.
    path = os.environ.get("FAKE_ORCA_WORKSPACE", os.getcwd()).replace("\\u0000", "\0")
    out({"worktree": {"path": path, "hostId": host,
                      "identity": {"executionHostId": os.environ.get("FAKE_ORCA_EXEC_HOST", host)}}})
else:
    sys.exit(64)
'''


# Stands in for hooks/codex-hook-trust-sync.py: logs its arguments and answers
# `sync` per FAKE_TRUST* (a sync with consent leaves a state file next to the log).
FAKE_TRUST = r'''
import json, os, sys, time
log_path = os.environ["FAKE_TRUST_LOG"]
args = sys.argv[1:]
with open(log_path, "a") as log:
    log.write(json.dumps(args) + "\n")
with open(os.environ["FAKE_ORCA_LOG"], "a") as log:  # orders the checker among the orca calls
    log.write(json.dumps({"trust": args}) + "\n")
mode = os.environ.get("FAKE_TRUST", "")
if mode == "hang":
    open(log_path + ".pid", "w").write(str(os.getpid()))
    time.sleep(60)
if mode == "fail":
    sys.exit(1)
if args[0] != "sync":
    sys.exit(2)  # the runner runs nothing else
if os.environ.get("FAKE_TRUST_CONSENT") != "1":  # the real sync without consent: reports disabled, changes nothing
    print(json.dumps({"status": "disabled", "writes": 0, "conflicts": 0, "homes": []}))
    sys.exit(0)
open(log_path + ".state", "w").write("synced")
print(json.dumps({"status": os.environ.get("FAKE_TRUST_SYNC_STATUS", "synced"), "writes": 1, "conflicts": 0,
                  "homes": []}))
sys.exit(int(os.environ.get("FAKE_TRUST_SYNC_EXIT", "0")))
'''


def write_exe(path: Path, body: str) -> None:
    path.write_text(f"#!{sys.executable}\n" + body, encoding="utf-8")
    path.chmod(0o755)


class Fixture:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="acp-test-"))
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.agent_log = self.root / "agent.log"
        self.orca_log = self.root / "orca.log"
        self.trust_log = self.root / "trust.log"
        self.runner = RUNNER
        write_exe(self.bin / "fake_agent.py", FAKE_AGENT)
        for name in ("agy", "grok"):
            write_exe(self.bin / name, f"import os, runpy; os.environ['FAKE_ACP_BINARY'] = {name!r}; "
                                       f"runpy.run_path({str(self.bin / 'fake_agent.py')!r}, run_name='__main__')\n")
        write_exe(self.bin / "orca", FAKE_ORCA)
        for tool in ("git",):
            os.symlink(shutil.which(tool), self.bin / tool)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "app.py").write_text("def f():\n    return 1\n")
        self.git("add", "-A")
        self.git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD").strip()
        (self.repo / "app.py").write_text("def f():\n    return 2\n")
        (self.repo / "new.txt").write_text("new file\n")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True, text=True).stdout

    def env(self, **extra):
        env = {"PATH": f"{self.bin}:{os.path.dirname(sys.executable)}:/usr/bin:/bin",
               "HOME": str(self.root / "home"), "XDG_CACHE_HOME": str(self.root / "cache"),
               "FAKE_ACP_LOG": str(self.agent_log), "FAKE_ORCA_LOG": str(self.orca_log),
               "FAKE_ORCA_STATE": str(self.root / "orca-state"), "FAKE_TRUST_LOG": str(self.trust_log)}
        env.update(extra)
        return env

    def run(self, *args, **env):
        out = self.root / "result.json"
        out.unlink(missing_ok=True)  # a run that writes none must not read as the last one's
        cmd = [sys.executable, str(self.runner), "--cwd", str(self.repo), "--base", self.base,
               "--intent", "return 2 instead of 1", "--implementer-family", "claude",
               "--out", str(out), "--timeout", "20", *args]
        # From the fixture root, so no config around the caller's directory reaches the runner.
        proc = subprocess.run(cmd, capture_output=True, text=True, env=self.env(**env), timeout=120, cwd=self.root)
        result = json.loads(out.read_text()) if out.exists() else None
        return proc, result

    def agent_events(self):
        if not self.agent_log.exists():
            return []
        return [json.loads(line) for line in self.agent_log.read_text().splitlines()]

    def orca_calls(self):
        if not self.orca_log.exists():
            return []
        return [json.loads(line) for line in self.orca_log.read_text().splitlines()]

    def trust_calls(self):
        if not self.trust_log.exists():
            return []
        return [json.loads(line) for line in self.trust_log.read_text().splitlines()]

    def plugin_tree(self, checker: bool = True) -> None:
        """Run the runner from a copied plugin tree whose hook trust checker is
        the fake (or absent), as an installed plugin lays the two out."""
        plugin = self.root / "plugin"
        scripts = plugin / "skills" / "code-review" / "scripts"
        scripts.mkdir(parents=True)
        for source in HERE.glob("*.py"):
            shutil.copy2(source, scripts / source.name)
        (plugin / "hooks").mkdir()
        if checker:
            write_exe(plugin / "hooks" / "codex-hook-trust-sync.py", FAKE_TRUST)
        self.runner = scripts / "review_diff.py"

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


class AcpRunnerTests(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()

    def tearDown(self):
        self.fx.close()

    def test_no_findings_pass_through_acp(self):  # A1
        proc, result = self.fx.run("--client-order", "gemini")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["selected_client"], "gemini")
        self.assertEqual(result["reviewer_family"], "gemini")
        self.assertEqual(result["attempts"][0]["model"], "gemini-4-neon-high")
        argv = next(e for e in self.fx.agent_events() if e["kind"] == "argv")
        self.assertEqual(argv["argv"], ["acp", "--sandbox"])

    def test_findings_ignore_narration_before_last_tool_call(self):  # A2
        answer = "[P1] Return the old value — app.py:2\nCallers expect 1 and now get 2."
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP_ANSWER=answer)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(result["status"], "findings")
        self.assertEqual([f["file"] for f in result["findings"]], ["app.py"])
        self.assertIn("[P1] Return the old value", proc.stdout)

    def test_every_permission_request_is_refused(self):  # A3
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="edit")
        self.assertEqual(result["status"], "passed", proc.stderr)
        chosen = [e["result"]["outcome"] for e in self.fx.agent_events() if e["kind"] == "permission"]
        self.assertEqual(chosen, [{"outcome": "selected", "optionId": "no"},
                                  {"outcome": "selected", "optionId": "nope"}])

    def test_client_requests_for_fs_are_refused(self):  # A3
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="fs")
        self.assertEqual(result["status"], "passed", proc.stderr)
        fs = next(e for e in self.fx.agent_events() if e["kind"] == "fs")
        self.assertEqual(fs["response"]["error"]["code"], -32601)

    def test_answer_without_a_read_of_the_diff_is_not_a_verdict(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="noread")
        self.assertEqual((result["status"], result["reason_code"]), ("inconclusive", "diff_not_read"), proc.stderr)

    def test_only_a_read_of_the_whole_diff_counts(self):
        # One page of the diff, and a read whose target is another file but
        # whose input describes the diff.
        for mode in ("partial", "rawdesc"):
            with self.subTest(mode=mode):
                proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP=mode)
                self.assertEqual((result["status"], result["reason_code"]), ("inconclusive", "diff_not_read"),
                                 proc.stderr)

    def test_a_used_up_quota_is_named_as_the_reason(self):
        # agy ends the turn normally and gives this notice as its answer,
        # before it read the diff or after.
        for mode in ("noread", "answer"):
            with self.subTest(mode=mode):
                before = time.time()
                proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP=mode, FAKE_ACP_ANSWER=QUOTA_NOTICE)
                self.assertEqual((proc.returncode, result["status"], result["reason_code"]),
                                 (2, "inconclusive", "quota_used_up"), proc.stderr)
                resets = result["attempts"][0]["quota_resets_at"]
                at = datetime.datetime.strptime(resets, "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
                self.assertAlmostEqual(at.timestamp(), before + 112 * 3600 + 11 * 60 + 55, delta=120)
                last = proc.stderr[proc.stderr.index("inconclusive:"):]
                self.assertIn(f"quota is used up until about {resets}", last)
                self.assertIn("your change is not the cause", last)
                self.assertNotIn("diagnostics file", last)

    def test_a_quota_notice_without_a_readable_reset_names_none(self):
        for text in ("\u26a0 Third-party quota reached.", "\u26a0 Individual quota reached. Resets in 99999999h1m1s.",
                     "\u26a0 Individual quota reached. Resets in ."):
            with self.subTest(text=text):
                proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP_ANSWER=text)
                self.assertEqual(result["reason_code"], "quota_used_up", proc.stderr)
                self.assertNotIn("quota_resets_at", result["attempts"][0])
                self.assertNotIn("until about", proc.stderr)

    def test_the_next_reviewer_runs_after_a_used_up_quota(self):
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP_ANSWER_AGY=QUOTA_NOTICE)
        self.assertEqual((result["status"], result["selected_client"]), ("passed", "grok"), proc.stderr)
        self.assertEqual([a["status"] for a in result["attempts"]], ["quota_used_up", "passed"])
        self.assertRegex(proc.stderr, r"gemini reported that its quota is used up until about \S+, after .*; trying grok")

    def test_a_used_up_quota_is_named_when_a_later_reviewer_is_passed_over(self):
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP_ANSWER_AGY=QUOTA_NOTICE,
                                   FAKE_ACP_MODEL_GROK="claude-opus-5-5")
        self.assertEqual([a["status"] for a in result["attempts"]], ["quota_used_up", "same_family"], proc.stderr)
        self.assertEqual((result["reason_code"], result["selected_client"]), ("quota_used_up", "gemini"))
        self.assertIn("gemini reported that its quota is used up until about "
                      + result["attempts"][0]["quota_resets_at"], proc.stderr[proc.stderr.index("inconclusive:"):])

    def test_a_used_up_quota_keeps_an_earlier_verdict(self):
        # Its own result file: a run that overwrites the verdict's file replaces it.
        self.fx.run("--client-order", "gemini", "--out", str(self.fx.root / "first.json"))
        receipt = self.fx.repo / ".git" / "ccl-code-review" / "last-review.json"
        self.assertEqual(json.loads(receipt.read_text())["status"], "passed")
        _, result = self.fx.run("--client-order", "gemini", FAKE_ACP_ANSWER=QUOTA_NOTICE)
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(json.loads(receipt.read_text())["status"], "passed")

    def test_an_answer_that_talks_about_quotas_is_judged_as_usual(self):
        finding = f"[P1] Stop before the quota is exceeded \u2014 app.py:2\nThe user sees: {QUOTA_NOTICE}"
        for answer, mode, reason in (
                (finding, "answer", None),
                (f"{QUOTA_NOTICE}\n{finding}", "answer", None),
                (finding, "noread", "diff_not_read"),
                (f"The change shows this text: {QUOTA_NOTICE}", "answer", "unparseable_answer"),
                (f"{QUOTA_NOTICE}\nThe change prints this line.", "answer", "unparseable_answer"),
                (f"{QUOTA_NOTICE} The handler in app.py:2 still accepts the request.", "answer", "unparseable_answer"),
                ("\u26a0 Individual quota reached. Please upgrade the handler to reject further requests.", "answer",
                 "unparseable_answer"),
                ("\u26a0 Individual quota reached. The handler in app.py:2 still accepts the request.", "answer",
                 "unparseable_answer"),
                ("Individual quota reached. The check in app.py is wrong.", "answer", "unparseable_answer"),
                ("\u26a0 Quota handling in app.py is wrong: rate limit exceeded.", "noread", "diff_not_read")):
            with self.subTest(answer=answer, mode=mode):
                proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP=mode, FAKE_ACP_ANSWER=answer)
                self.assertEqual((result["status"], result["reason_code"]),
                                 ("inconclusive" if reason else "findings", reason), proc.stderr)

    def test_a_follow_up_keeps_the_read_its_session_already_made(self):
        # The session keeps its context across prompts, so the follow-up after
        # a refused request may answer from the diff the first prompt read.
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="deny_cancel_noread")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_reviewer_runs_in_a_copy_and_cannot_touch_the_repository(self):  # A4
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="write_cwd")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)  # a write voids it
        self.assertFalse((self.fx.repo / "pwned.txt").exists())
        cwd = next(e for e in self.fx.agent_events() if e["kind"] == "argv")["cwd"]
        self.assertNotEqual(os.path.realpath(cwd), os.path.realpath(self.fx.repo))
        self.assertFalse(os.path.exists(cwd), "the scratch copy must be deleted")
        prompt = next(e for e in self.fx.agent_events() if e.get("method") == "session/prompt")
        text = prompt["params"]["prompt"][0]["text"]
        self.assertIn(cwd, text)
        self.assertNotIn(str(self.fx.repo), text)
        new = next(e for e in self.fx.agent_events() if e.get("method") == "session/new")
        self.assertEqual(new["params"], {"cwd": cwd, "mcpServers": []})

    def test_copy_holds_tracked_and_untracked_files_but_no_git_dir(self):  # A4
        tree = acp_copy_tree(self.fx)
        self.assertEqual(sorted(tree), ["app.py", "new.txt"])

    def test_copy_never_holds_a_link_or_reads_through_one(self):  # A4
        repo = self.fx.repo
        outside = self.fx.root / "outside"
        outside.mkdir()
        (outside / "secret").write_text("outside\n")
        os.makedirs(repo / "d1/d2/d3/d4")
        os.symlink("../../../..", repo / "d1/d2/d3/d4/d5")
        os.symlink("d1/d2/d3/d4/d5/../../../escape", repo / "b")
        os.symlink(str(outside / "secret"), repo / "leaf")  # a tracked link to a file outside
        (repo / "pkg").mkdir()
        (repo / "pkg/mod.py").write_text("x = 1\n")
        (repo / "gone").mkdir()
        (repo / "gone/f.txt").write_text("tracked\n")
        self.fx.git("add", "-A")
        self.fx.git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "links")
        shutil.rmtree(repo / "gone")
        (repo / "gone").write_text("now a file\n")  # a tracked dir replaced by a file
        shutil.rmtree(repo / "pkg")
        os.symlink(str(outside), repo / "pkg")  # ...and by a link out of the repo
        (outside / "mod.py").write_text("outside\n")
        tree = acp_copy_tree(self.fx)
        self.assertIn("gone", tree)
        self.assertNotIn("pkg/mod.py", tree)
        self.assertFalse(any(name in tree for name in ("b", "leaf", "d1/d2/d3/d4/d5")), tree)

    def test_timeout_cancels_kills_and_moves_on(self):  # A5
        start = time.time()
        proc, result = self.fx.run("--client-order", "gemini,grok", "--timeout", "3", FAKE_ACP="hang")
        self.assertLess(time.time() - start, 60)
        self.assertEqual([a["status"] for a in result["attempts"]], ["reviewer_timeout", "reviewer_timeout"])
        self.assertEqual(sum(1 for e in self.fx.agent_events() if e["kind"] == "cancel"), 2)
        self.assertEqual(proc.returncode, 2)

    def test_default_order_runs_gemini_then_grok_after_claude_and_codex(self):
        # No --client-order: Claude is the implementer's family, Codex, Kimi and
        # OpenCode are not installed here, so the default order shows as Gemini
        # then Grok tried, and the others skipped in their default places. The
        # PATH holds only the fixture's tools, so no installed reviewer can run.
        proc, result = self.fx.run(FAKE_ACP="crash", PATH=str(self.fx.bin))
        self.assertEqual([a["client"] for a in result["attempts"]], ["gemini", "grok"], proc.stderr)
        self.assertEqual([s["client"] for s in result["skipped"]], ["claude", "codex", "kimi", "opencode"])
        self.assertEqual(proc.returncode, 2)

    def test_failures_are_never_verdicts(self):  # A6
        for mode, status in (("cancelled", "reviewer_failed"), ("crash", "reviewer_failed"),
                             ("nonjson", "reviewer_failed"), ("version2", "reviewer_launch_failed")):
            with self.subTest(mode=mode):
                proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP=mode)
                self.assertEqual(result["status"], "inconclusive", proc.stderr)
                self.assertEqual(result["attempts"][0]["status"], status)
                self.assertEqual(proc.returncode, 2)
                if mode == "crash":  # the stderr tail, bounded, reaches the private diagnostics
                    diag = (self.fx.repo / ".git" / result["diagnostics_path"]).read_text()
                    self.assertIn("agent crashed: boom", diag)
                    self.assertLess(len(diag), 45000)

    def test_refused_request_that_ends_the_turn_gets_one_follow_up(self):  # A6
        for mode in ("deny_end", "deny_cancel"):
            with self.subTest(mode=mode):
                self.fx.agent_log.unlink(missing_ok=True)
                proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP=mode)
                self.assertEqual(result["status"], "passed", proc.stderr)
                prompts = [e for e in self.fx.agent_events() if e.get("method") == "session/prompt"]
                self.assertEqual(len(prompts), 2)
                self.assertIn("refused", prompts[1]["params"]["prompt"][0]["text"])
        self.fx.agent_log.unlink(missing_ok=True)
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="deny_twice")
        self.assertEqual(result["attempts"][0]["status"], "empty_answer", proc.stderr)
        self.assertEqual(sum(1 for e in self.fx.agent_events() if e.get("method") == "session/prompt"), 2)

    def test_prompt_says_there_is_no_shell(self):
        self.fx.run("--client-order", "gemini")
        prompt = next(e for e in self.fx.agent_events() if e.get("method") == "session/prompt")
        self.assertIn("no shell", prompt["params"]["prompt"][0]["text"])

    def test_runtime_model_of_implementer_family_is_skipped_before_prompt(self):  # A7
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP_MODEL="claude-opus-5-5-high")
        self.assertEqual([a["status"] for a in result["attempts"]], ["same_family", "same_family"])
        self.assertFalse(any(e.get("method") == "session/prompt" for e in self.fx.agent_events()))
        self.assertEqual(result["reason_code"], "no_eligible_reviewer")
        self.assertEqual((result["selected_client"], result["reviewer_family"]), ("", ""))
        proc, result = self.fx.run("--client-order", "grok", FAKE_ACP_MODEL="house-model")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown")

    def test_grok_runs_sandboxed_with_a_pinned_permission_mode(self):
        proc, result = self.fx.run("--client-order", "grok", FAKE_ACP_MODEL="grok-4.7-build-fast")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(result["reviewer_family"], "grok")
        argv = next(e for e in self.fx.agent_events() if e["kind"] == "argv")["argv"]
        self.assertEqual(argv, ["--sandbox", "read-only", "--permission-mode", "dontAsk",
                                "agent", "--no-leader", "stdio"])

    def test_prompt_names_no_untracked_file(self):  # slice 8g A1
        # Package and contact-style names are data only, including punctuation.
        names = ["@scope/module.txt", "notes/team@example.invalid", "new.txt"]
        for name, body in zip(names[:2], ("module line", "team line")):
            (self.fx.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.fx.repo / name).write_text(body + "\n")
        for client in ("grok", "gemini"):
            self.fx.agent_log.unlink(missing_ok=True)
            proc, result = self.fx.run("--client-order", client, FAKE_ACP_MODEL="grok-4.7-build-fast")
            self.assertEqual(result["status"], "passed", proc.stderr)
            text = next(e for e in self.fx.agent_events()
                        if e.get("method") == "session/prompt")["params"]["prompt"][0]["text"]
            for name in names:
                self.assertNotIn(name, text, client)
            self.assertNotIn("@", text, client)
            self.assertIn("3 new untracked files", text, client)
            # The diff the reviewer read in its copy still holds each new file.
            read = next(e for e in self.fx.agent_events() if e.get("kind") == "read")["text"]
            parts = {part.split("\n", 1)[0]: part for part in re.split(r"^diff --git ", read, flags=re.M)[1:]}
            for name, body in zip(names, ("module line", "team line", "new file")):
                self.assertIn(f"\n+{body}\n", parts.get(f"a/{name} b/{name}", ""), client)

    def test_grok_is_passed_over_when_its_prompt_holds_an_at_sign(self):  # slice 8g A5
        for extra in (["--focus", "notes for team@example.invalid"], ["--intent", "mail ops@example.com"]):
            self.fx.agent_log.unlink(missing_ok=True)
            proc, result = self.fx.run("--client-order", "grok,gemini", *extra, FAKE_ACP_MODEL="grok-4.7-build-fast")
            self.assertEqual([(a["client"], a["status"]) for a in result["attempts"]],
                             [("grok", "prompt_names_file"), ("gemini", "passed")], proc.stderr)
            self.assertEqual(result["selected_client"], "gemini")
            prompts = [e for e in self.fx.agent_events() if e.get("method") == "session/prompt"]
            self.assertEqual(len(prompts), 1)  # Gemini's alone; Grok was never started
            self.assertFalse(any(e.get("kind") == "argv" and e["argv"][:1] == ["--sandbox"]
                                 for e in self.fx.agent_events()))
        self.assertIn("drop the @", proc.stderr)
        # Refused before the copy is made: a copy that cannot be built (the
        # candidate has its own file of the saved diff's name) does not hide
        # it. An @ in the cache directory would be in the copy's prompt.
        (self.fx.repo / ".ccl-code-review-change.diff").write_text("x\n")
        for extra, env in ((["--focus", "@x"], {}), (["--intent", "@x"], {}),
                           ([], {"XDG_CACHE_HOME": str(self.fx.root / "c@che")})):
            proc, result = self.fx.run("--client-order", "grok", *extra, FAKE_ACP_MODEL="grok-4.7-build-fast", **env)
            self.assertEqual(result["attempts"][0]["status"], "prompt_names_file", (extra, env, proc.stderr))
            self.assertEqual(result["reason_code"], "no_eligible_reviewer")
            self.assertIn("inconclusive: no eligible reviewer for this prompt", proc.stderr)
            self.assertIn("next: remove the @", proc.stderr)
        (self.fx.repo / ".ccl-code-review-change.diff").unlink()
        proc, result = self.fx.run("--client-order", "grok", "--focus", "notes for the team",
                                   FAKE_ACP_MODEL="grok-4.7-build-fast")
        self.assertEqual(result["status"], "passed", proc.stderr)
        # A checkout under an @ directory: Grok runs in a copy, whose prompt
        # never names the checkout.
        moved = self.fx.root / "repo@2"
        self.fx.repo.rename(moved)
        self.fx.repo = moved
        proc, result = self.fx.run("--client-order", "grok", FAKE_ACP_MODEL="grok-4.7-build-fast")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_gemini_session_is_switched_to_plan_mode(self):
        self.fx.run("--client-order", "gemini")
        modes = [e["params"]["modeId"] for e in self.fx.agent_events() if e.get("method") == "session/set_mode"]
        self.assertEqual(modes, ["plan"])

    def test_live_transcript_is_private_and_announced(self):  # A8
        proc, result = self.fx.run("--client-order", "gemini")
        live = [line.split("live: ", 1)[1] for line in proc.stderr.splitlines() if "live: " in line]
        self.assertEqual(len(live), 1, proc.stderr)
        path = Path(live[0])
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        text = path.read_text()
        for expected in ("Read change.diff", "thinking about it", "No findings.", "end_turn"):
            self.assertIn(expected, text)
        self.assertNotIn(str(path), json.dumps(result))
        self.assertNotIn("live", proc.stdout)

    def test_watch_tmux_pane_is_opened_and_closed(self):  # A9
        tmux_log = self.fx.root / "tmux.log"
        write_exe(self.fx.bin / "tmux", textwrap.dedent(f'''
            import os, sys
            line = " ".join(sys.argv[1:])
            if sys.argv[1] == "split-window":
                line += " exists=" + str(os.path.exists(sys.argv[-1]))
                line += " direct=" + str(sys.argv[-5:-1] == ["tail", "-n", "+1", "-F"])
            open({str(tmux_log)!r}, "a").write(line + "\\n")
            if sys.argv[1] == "split-window":
                print("%42")
        '''))
        proc, result = self.fx.run("--client-order", "gemini", "--watch", "auto", TMUX=str(self.fx.root / "tmux-sock") + ",1,0")
        calls = tmux_log.read_text().splitlines()
        self.assertTrue(calls[0].startswith("split-window -d"), calls)
        self.assertIn("tail", calls[0])
        self.assertIn("exists=True", calls[0], "the transcript must exist before the pane follows it")
        self.assertTrue(calls[0].endswith("direct=True"), "tail runs without the user's shell")
        self.assertEqual(calls[-1], "kill-pane -t %42")
        proc, result = self.fx.run("--client-order", "gemini", "--watch", "tmux")
        self.assertIn("not inside tmux", proc.stderr)
        self.assertEqual(result["status"], "passed")

    def test_agent_child_holding_the_pipes_cannot_hang_the_run(self):
        start = time.time()
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="escape_answer")
        self.assertEqual(result["status"], "passed", proc.stderr)
        proc, result = self.fx.run("--client-order", "gemini", "--timeout", "3", FAKE_ACP="escape")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        self.assertLess(time.time() - start, 35)

    def test_null_error_and_null_id_are_tolerated(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="nullfields")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_session_shape_errors_fail_the_attempt_not_the_run(self):
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP="badconfig")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertNotIn("internal error", proc.stderr)
        self.assertEqual(len(result["attempts"]), 2)
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="configmodel")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_reviewer_that_edits_its_copy_gives_no_verdict(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="edit_copy")
        self.assertEqual(result["status"], "inconclusive", proc.stderr)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed")
        self.assertIn("modified its copy", (self.fx.repo / ".git" / result["diagnostics_path"]).read_text())

    def test_agent_that_stops_reading_cannot_block_past_the_deadline(self):
        start = time.time()
        proc, result = self.fx.run("--client-order", "grok", "--timeout", "3", "--intent", "x" * 100000,
                                   FAKE_ACP="stall")
        self.assertLess(time.time() - start, 40)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)

    def test_model_switched_during_the_turn_is_checked(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="switch_model")
        self.assertEqual(result["status"], "inconclusive", proc.stderr)
        self.assertEqual(result["attempts"][0]["status"], "same_family")

    def test_other_sessions_neither_answer_nor_get_permissions(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="other_session")
        self.assertEqual(result["attempts"][0]["status"], "empty_answer", proc.stderr)
        chosen = [e["result"]["outcome"] for e in self.fx.agent_events() if e["kind"] == "permission"]
        self.assertTrue(chosen and all(c.get("optionId") != "ok" for c in chosen), chosen)  # nothing granted

    def test_overlong_answer_is_not_cut_into_a_verdict(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="huge_answer")
        self.assertEqual(result["status"], "inconclusive", proc.stderr)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed")

    def test_deeply_nested_message_fails_only_the_attempt(self):
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP_AGY="deep")
        self.assertEqual([a["status"] for a in result["attempts"]], ["reviewer_failed", "passed"], proc.stderr)

    def test_unoffered_request_that_ends_the_turn_gets_one_follow_up(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="fs_end")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(sum(1 for e in self.fx.agent_events() if e.get("method") == "session/prompt"), 2)

    def test_permission_by_tool_call_id_is_refused_too(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="idonly")
        self.assertEqual(result["status"], "passed", proc.stderr)
        chosen = [e["result"]["outcome"] for e in self.fx.agent_events() if e["kind"] == "permission"]
        self.assertEqual(chosen, [{"outcome": "selected", "optionId": "nope"}])

    def test_messages_before_the_session_exists_are_not_ours(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="early_other")
        self.assertEqual(result["status"], "passed", proc.stderr)  # the other session's model is not ours
        chosen = [e["result"]["outcome"] for e in self.fx.agent_events() if e["kind"] == "permission"]
        self.assertEqual(chosen, [{"outcome": "selected", "optionId": "nope"}])

    def test_unset_model_option_does_not_hide_a_switch(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="empty_model_option")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)

    def test_switched_model_gets_no_follow_up_prompt(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="switch_deny")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        self.assertEqual(sum(1 for e in self.fx.agent_events() if e.get("method") == "session/prompt"), 1)

    def test_locked_directory_fails_the_attempt_and_names_the_copy(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="lock_copy")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)
        left = list((self.fx.root / "cache" / "ccl-code-review").glob("acp-copy-*"))
        self.assertTrue(left)
        self.assertIn(f"the reviewer's copy could not be removed: {left[0]}", proc.stderr)
        for copy in left:
            os.chmod(copy / "locked" / "inner", 0o700)

    def test_model_switch_announced_before_the_session_answer_is_checked(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="early_switch")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        self.assertEqual(sum(1 for e in self.fx.agent_events() if e.get("method") == "session/prompt"), 0)

    def test_copy_prefix_inside_its_real_path_is_stripped_whole(self):
        # The cache path is a link whose target ends with the link's own path.
        link = self.fx.root / "cachelink"
        real = self.fx.root / "r" / str(link).lstrip("/")
        real.mkdir(parents=True)
        link.symlink_to(real)
        for seed in ("0", "1", "2", "3"):
            proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="abspath",
                                       XDG_CACHE_HOME=str(link), PYTHONHASHSEED=seed)
            self.assertEqual([f["file"] for f in result["findings"]], ["app.py"], (seed, proc.stderr))

    def test_copy_paths_in_findings_are_made_relative(self):
        proc, result = self.fx.run("--client-order", "gemini", FAKE_ACP="abspath")
        self.assertEqual(result["status"], "findings", proc.stderr)
        self.assertEqual([f["file"] for f in result["findings"]], ["app.py"])

    def test_reviewer_environment_names_the_copy_not_the_repository(self):
        proc, result = self.fx.run("--client-order", "gemini", PWD=str(self.fx.repo), OLDPWD=str(self.fx.repo))
        argv = next(e for e in self.fx.agent_events() if e["kind"] == "argv")
        self.assertEqual(os.path.realpath(argv["pwd"] or ""), os.path.realpath(argv["cwd"]))
        self.assertIsNone(argv["oldpwd"])

    def test_reviewer_killed_by_a_signal_ends_the_run_as_an_interrupt(self):
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP="sigterm_self")
        self.assertEqual([a["status"] for a in result["attempts"]], ["operator_interrupt"], proc.stderr)

    def test_interrupt_keeps_no_family_from_an_earlier_attempt(self):
        proc, result = self.fx.run("--client-order", "gemini,grok", FAKE_ACP_AGY="crash",
                                   FAKE_ACP_GROK="interrupt_runner")
        self.assertEqual(result["reason_code"], "operator_interrupt", proc.stderr)
        self.assertEqual(result["selected_client"], "grok")
        self.assertFalse(result["reviewer_family"])

    def test_unknown_watch_and_host_values_are_usage_errors(self):
        proc, _ = self.fx.run("--watch", "screen")
        self.assertEqual(proc.returncode, 2)
        proc, _ = self.fx.run("--host", "cloud")
        self.assertEqual(proc.returncode, 2)


class OrcaHostTests(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()
        self.fx.plugin_tree()

    def tearDown(self):
        self.fx.close()

    def orca(self, *args, **env):
        return self.fx.run("--host", "orca", *args, ORCA_CLI_COMMAND=str(self.fx.bin / "orca"), **env)

    def test_worker_answers_and_is_released(self):  # A10
        proc, result = self.orca("--client-order", "codex", "--model", "codex=gpt-6.2-sol:high")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(result["selected_client"], "codex")
        calls = [c for c in self.fx.orca_calls() if isinstance(c, list)]
        start = calls[0]
        self.assertEqual(start[:2], ["orchestration", "worker-start"])
        self.assertEqual(start[start.index("--agent") + 1], "codex")
        self.assertEqual(start[start.index("--model") + 1], "gpt-6.2-sol")
        self.assertEqual(start[start.index("--effort") + 1], "high")
        self.assertEqual(start[start.index("--worktree") + 1], "current")
        self.assertEqual(calls[-1][:2], ["orchestration", "worker-release"])
        spec = next(c["spec"] for c in self.fx.orca_calls() if isinstance(c, dict) and "spec" in c)
        self.assertIn("Do not modify", spec)
        self.assertIn(f"The repository under review is {os.path.realpath(self.fx.repo)}:", spec)

    def test_gemini_maps_to_antigravity_and_receipt_family_is_checked(self):  # A10
        proc, result = self.orca("--client-order", "gemini", FAKE_ORCA_MODEL="claude-opus-5-5")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        calls = [c for c in self.fx.orca_calls() if isinstance(c, list)]
        self.assertEqual(calls[0][calls[0].index("--agent") + 1], "antigravity")
        self.assertIn(["orchestration", "worker-stop"], [c[:2] for c in calls])

    def test_timeout_stops_the_worker(self):  # A10
        proc, result = self.orca("--client-order", "codex", "--timeout", "3", FAKE_ORCA="hang")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        calls = [c[:2] for c in self.fx.orca_calls() if isinstance(c, list)]
        self.assertIn(["orchestration", "worker-stop"], calls)

    def test_missing_answer_file_is_not_a_verdict(self):
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA="silent")
        self.assertEqual(result["attempts"][0]["status"], "empty_answer", proc.stderr)

    def test_kimi_is_not_offered_and_orca_needs_its_cli(self):
        proc, result = self.orca("--client-order", "kimi,codex")
        self.assertEqual(result["skipped"][0], {"client": "kimi", "reason": "not_offered_by_host"})
        proc, result = self.fx.run("--host", "orca", "--client-order", "codex")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("ORCA_CLI_COMMAND", proc.stderr)

    def calls(self):
        return [c for c in self.fx.orca_calls() if isinstance(c, list)]

    def skipped(self, result):
        return [(s["client"], s["reason"]) for s in result["skipped"]]

    def test_requested_model_of_same_family_is_refused_before_start(self):
        # Selection is the local one with Orca as the host: a requested model
        # is classified there, so a refused one is skipped, never started.
        proc, result = self.orca("--client-order", "codex", "--model", "codex=claude-opus-5", FAKE_ORCA_MODEL="")
        self.assertEqual(self.skipped(result), [("codex", "same_family")], proc.stderr)
        self.assertEqual(result["attempts"], [])
        self.assertEqual(self.calls(), [])

    def test_provider_part_of_a_requested_model_says_nothing(self):  # slice 3, A2
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=openai/claude-x", FAKE_ORCA_MODEL="")
        self.assertEqual(self.skipped(result), [("gemini", "same_family")], proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_fixed_client_with_a_model_of_unknown_family_is_refused_before_start(self):  # slice 3, A8
        # The family comes from the model, not the client name: Codex asked to
        # run a model no family matches is not assumed to run a Codex model.
        proc, result = self.orca("--client-order", "codex", "--model", "codex=house-proxy",
                                 "--implementer-family", "kimi")
        self.assertEqual(self.skipped(result), [("codex", "reviewer_family_unknown")], proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_fixed_client_receipt_model_of_unknown_family_voids_the_attempt(self):  # slice 3, A8
        proc, result = self.orca("--client-order", "codex", "--implementer-family", "kimi",
                                 FAKE_ORCA_MODEL="house-proxy")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown", proc.stderr)
        self.assertIn(["orchestration", "worker-stop"], [c[:2] for c in self.calls()])

    def test_default_model_without_a_receipt_model_is_not_credited(self):  # slice 3 review
        # No model requested and none reported: Orca may have started Codex on a
        # default of its own, so the family is unknown, not Codex's default.
        proc, result = self.orca("--client-order", "codex", "--implementer-family", "claude", FAKE_ORCA_MODEL="")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown", proc.stderr)
        self.assertIs(result["attempts"][0].get("model_reported"), False)
        self.assertIn(["orchestration", "worker-stop"], [c[:2] for c in self.calls()])
        self.assertIn("inconclusive: Orca reported no model for codex", proc.stderr)
        self.assertIn("next: name the model Orca starts each with: --model codex=<model-id>", proc.stderr)

    def test_same_family_default_is_skipped_before_start(self):  # slice 3
        proc, result = self.orca("--client-order", "codex", "--implementer-family", "openai")
        self.assertEqual(self.skipped(result), [("codex", "same_family")], proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_fixed_client_receipt_model_of_implementer_family_voids_the_attempt(self):  # slice 3, A8
        proc, result = self.orca("--client-order", "claude", "--implementer-family", "kimi",
                                 FAKE_ORCA_MODEL="kimi-k2")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)

    def test_receipt_without_model_falls_back_to_requested_model(self):
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gpt-6.2-sol", FAKE_ORCA_MODEL="")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_model_orca_reports_for_the_running_agent_names_the_family(self):
        # Orca's receipt names no model; the agent's own model is in
        # `worker-show --full` once it runs, and that decides the family.
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_MODEL="gpt-6.3-astra")
        self.assertEqual(result["status"], "passed", proc.stderr)
        attempt = result["attempts"][0]
        self.assertEqual((attempt["model"], attempt.get("family_source")), ("gpt-6.3-astra", "reported"))
        self.assertIn(["orchestration", "worker-show", "--dispatch", "ctx_1", "--full"],
                      [c[:5] for c in self.calls()])

    def test_model_reported_late_is_waited_for_and_judged(self):
        # Named on the second poll, within the wait (a quarter of the working time).
        proc, result = self.orca("--client-order", "gemini", FAKE_ORCA="hang", FAKE_ORCA_MODEL="claude-opus-5-5",
                                 FAKE_ORCA_MODEL_AFTER="1")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        self.assertEqual(result["attempts"][0]["model"], "claude-opus-5-5")

    def test_a_model_orca_never_reports_is_named_with_the_next_step(self):
        # A worker that keeps running without a model Orca can read is passed
        # over well before the attempt's deadline, saying how to name one.
        t0 = time.monotonic()
        proc, result = self.orca("--client-order", "opencode", FAKE_ORCA="hang", FAKE_ORCA_MODEL="")
        self.assertLess(time.monotonic() - t0, 15, proc.stderr)
        attempt = result["attempts"][0]
        self.assertEqual((attempt["status"], attempt["model"], attempt.get("model_reported")),
                         ("reviewer_family_unknown", "", False), proc.stderr)
        self.assertIn("opencode reported no model to Orca", proc.stderr)
        self.assertIn("--model opencode=", proc.stderr)
        self.assertIn(["orchestration", "worker-stop"], [c[:2] for c in self.calls()])

    def opencode_config(self, text: str) -> None:
        config = self.fx.root / "home" / ".config" / "opencode"
        config.mkdir(parents=True, exist_ok=True)
        (config / "opencode.json").write_text(text)

    def starts(self):
        return [c for c in self.calls() if c[:2] == ["orchestration", "worker-start"]]

    def started_model(self):
        start = self.starts()[0]
        return start[start.index("--model") + 1] if "--model" in start else None

    REVIEW_AGENT = json.dumps({"model": "acme/gemini-3", "agent": {"ccl-review": {"model": "acme/deepseek-v4"}}})

    def test_opencode_starts_on_the_review_agent_model(self):
        # Orca names no model for OpenCode, and its own default is the
        # top-level one; the review agent's model is asked for and judged.
        self.opencode_config(self.REVIEW_AGENT)
        proc, result = self.orca("--client-order", "opencode", FAKE_ORCA_MODEL="")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.started_model(), "acme/deepseek-v4")
        self.assertNotIn("--effort", self.starts()[0])
        # Asked only after Orca said the workspace runs its agents on this machine.
        self.assertEqual(self.calls()[0][:5], ["worktree", "show", "--worktree", "current", "--environment"])
        attempt = result["attempts"][0]
        self.assertEqual((attempt["model"], attempt.get("family_source")), ("acme/deepseek-v4", "model"))

    def test_an_orca_that_echoes_the_requested_model_credits_it_as_reported(self):
        # As the live Orca does: the receipt names the requested model, and the
        # running agent's model stays empty in `worker-show --full`.
        self.opencode_config(self.REVIEW_AGENT)
        proc, result = self.orca("--client-order", "opencode", FAKE_ORCA_MODEL="",
                                 FAKE_ORCA_RECEIPT_MODEL="acme/deepseek-v4")
        self.assertEqual(result["status"], "passed", proc.stderr)
        attempt = result["attempts"][0]
        self.assertEqual((attempt["model"], attempt.get("family_source")), ("acme/deepseek-v4", "reported"))

    def test_the_top_level_model_stands_in_without_a_review_agent(self):
        self.opencode_config(json.dumps({"model": "acme/deepseek-v4"}))
        proc, result = self.orca("--client-order", "opencode", FAKE_ORCA_MODEL="")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.started_model(), "acme/deepseek-v4")

    def test_a_project_config_without_providers_keeps_the_review_agent_model(self):
        self.opencode_config(self.REVIEW_AGENT)
        (self.fx.repo / "opencode.json").write_text(json.dumps({"instructions": ["AGENTS.md"]}))
        proc, result = self.orca("--client-order", "opencode", FAKE_ORCA_MODEL="")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.started_model(), "acme/deepseek-v4")

    def test_review_agent_model_of_the_implementer_family_is_skipped_before_start(self):
        self.opencode_config(self.REVIEW_AGENT)
        proc, result = self.orca("--client-order", "opencode", "--implementer-family", "deepseek")
        self.assertEqual(self.skipped(result), [("opencode", "same_family")], proc.stderr)
        self.assertEqual(self.starts(), [])

    def test_a_named_opencode_model_wins_over_the_review_agent(self):
        self.opencode_config(self.REVIEW_AGENT)
        proc, result = self.orca("--client-order", "opencode", "--model", "opencode=acme/qwen-4", FAKE_ORCA_MODEL="")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.started_model(), "acme/qwen-4")

    def test_a_reported_model_still_wins_over_the_review_agent(self):
        self.opencode_config(self.REVIEW_AGENT)
        proc, result = self.orca("--client-order", "opencode", FAKE_ORCA_MODEL="claude-opus-5-5")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)

    def test_no_usable_opencode_config_model_keeps_the_pass_over(self):
        # Nothing to ask for: the worker starts on Orca's default and is passed
        # over as before, with the hint to name a model.
        # A project config where Orca starts OpenCode is layered over the
        # user's, so one that can change the providers leaves nothing to trust.
        remap = json.dumps({"provider": {"acme": {"models": {"deepseek-v4": {"id": "claude-opus-5"}}}}})
        configs = {"unreadable": ("{not json", None),
                   "no model": (json.dumps({"agent": {"ccl-review": {}}}), None),
                   "bad model": (json.dumps({"agent": {"ccl-review": {"model": "deepseek"}}}), None),
                   "model of no known family": (json.dumps({"model": "acme/house-proxy"}), None),
                   "disabled provider": (json.dumps({"model": "acme/deepseek-v4", "disabled_providers": ["acme"]}),
                                         None),
                   "upstream of another family": (json.dumps(
                       {"model": "acme/deepseek-v4",
                        "provider": {"acme": {"models": {"deepseek-v4": {"id": "claude-opus-5"}}}}}), None),
                   "project config with providers": (self.REVIEW_AGENT, remap),
                   "unreadable project config": (self.REVIEW_AGENT, "{not json"),
                   "inline config": (self.REVIEW_AGENT, "inline"),
                   # The runner reads this machine's config: it says nothing of
                   # an OpenCode that Orca runs elsewhere, or nobody can say where.
                   "agents run on another host": (self.REVIEW_AGENT, {"FAKE_ORCA_HOST": "ssh:devbox"}),
                   "local workspace, agents elsewhere": (self.REVIEW_AGENT, {"FAKE_ORCA_EXEC_HOST": "wsl:dev"}),
                   "workspace elsewhere, local agents": (self.REVIEW_AGENT, {"FAKE_ORCA_HOST": "ssh:devbox",
                                                                            "FAKE_ORCA_EXEC_HOST": "local"}),
                   "no answer where agents run": (self.REVIEW_AGENT, {"FAKE_ORCA_HOST": "fail"}),
                   # The worker opens in Orca's workspace, which can be another checkout.
                   "providers in the Orca workspace": (self.REVIEW_AGENT, "workspace"),
                   "project config that is no file": (self.REVIEW_AGENT, "fifo"),
                   "upstream of no known family": (json.dumps(
                       {"model": "acme/deepseek-v4",
                        "provider": {"acme": {"models": {"deepseek-v4": {"id": "deployment-17"}}}}}), None),
                   "upstream ids that disagree": (json.dumps(
                       {"model": "acme/deepseek-v4", "provider": {"acme": {"models": {
                           "deepseek-v4": {"modelID": "deepseek-v4", "id": "claude-opus-5"}}}}}), None),
                   "family only in the variant": (json.dumps({"model": "gw/review#deepseek"}), None),
                   "project config over 1 MiB": (self.REVIEW_AGENT, "large"),
                   "workspace path with a NUL": (self.REVIEW_AGENT,
                                                 {"FAKE_ORCA_WORKSPACE": f"{self.fx.root}/a\\u0000b"}),
                   "alias only its upstream names": (json.dumps(
                       {"model": "gw/review", "provider": {"gw": {"models": {"review": {"id": "deepseek-v4"}}}}}),
                       None)}
        for label, (text, project) in configs.items():
            with self.subTest(label):
                self.fx.orca_log.unlink(missing_ok=True)
                self.opencode_config(text)
                (self.fx.repo / "opencode.json").unlink(missing_ok=True)
                extra = {"OPENCODE_CONFIG_CONTENT": remap} if project == "inline" else {}
                if isinstance(project, dict):
                    extra, project = project, None
                if project in ("workspace", "fifo", "large"):
                    workspace = self.fx.root / "workspace"
                    shutil.rmtree(workspace, ignore_errors=True)
                    workspace.mkdir()
                    if project == "fifo":  # a read would wait for a writer forever
                        os.mkfifo(workspace / "opencode.json")
                    elif project == "large":  # names no provider, but past the limit
                        (workspace / "opencode.json").write_text(json.dumps({"instructions": ["x" * (1 << 20)]}))
                    else:
                        (workspace / "opencode.json").write_text(remap)
                    extra = {"FAKE_ORCA_WORKSPACE": str(workspace)}
                elif project and project != "inline":
                    (self.fx.repo / "opencode.json").write_text(project)
                proc, result = self.orca("--client-order", "opencode", FAKE_ORCA="hang", FAKE_ORCA_MODEL="", **extra)
                attempt = result["attempts"][0]
                self.assertEqual((attempt["status"], attempt.get("model_reported")),
                                 ("reviewer_family_unknown", False), proc.stderr)
                self.assertIsNone(self.started_model())

    def test_a_worker_on_a_sign_in_prompt_is_passed_over_before_its_model_is_known(self):
        proc, result = self.orca("--client-order", "grok", "--timeout", "60", FAKE_ORCA_MODEL="",
                                 FAKE_ORCA_WAIT="always", FAKE_ORCA_WAIT_REASON="agent-sign-in-prompt")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_waits_for_input", proc.stderr)

    def test_a_requested_model_orca_never_confirms_stops_the_full_reads(self):
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gpt-6.2-sol", "--timeout", "20",
                                 FAKE_ORCA="hang", FAKE_ORCA_MODEL="")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        shows = [c for c in self.calls() if c[:2] == ["orchestration", "worker-show"]]
        full = [c for c in shows if "--full" in c]
        self.assertGreater(len(full), 0)
        self.assertLess(len(full) * 2, len(shows) - len(full), shows)

    def test_a_model_orca_reports_only_at_the_end_is_checked_before_crediting(self):
        # The requested model stands in once the wait is over; the model Orca
        # reports when the worker settles still decides.
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gpt-6.2-sol", "--timeout", "20",
                                 FAKE_ORCA_SETTLE_AFTER="4", FAKE_ORCA_MODEL="claude-opus-5-5",
                                 FAKE_ORCA_MODEL_AFTER="2")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        self.assertEqual(result["attempts"][0]["model"], "claude-opus-5-5")

    def test_a_model_switch_before_the_worker_settles_is_judged(self):
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_SETTLE_AFTER="3", FAKE_ORCA_MODEL="gpt-6",
                                 FAKE_ORCA_MODEL_FINAL="claude-opus-5-5")
        self.assertEqual((result["attempts"][0]["status"], result["attempts"][0]["model"]),
                         ("same_family", "claude-opus-5-5"), proc.stderr)

    def test_a_failed_model_check_credits_no_answer(self):
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gpt-6.2-sol", FAKE_ORCA_FULL="fail",
                                 FAKE_ORCA_MODEL="")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)
        self.assertNotEqual(result["status"], "passed")

    def test_a_view_without_a_provider_credits_no_answer(self):
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gpt-6.2-sol",
                                 FAKE_ORCA_FULL="noprovider", FAKE_ORCA_MODEL="")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)

    def test_a_stalled_model_read_ends_with_the_wait(self):
        t0 = time.monotonic()
        proc, result = self.orca("--client-order", "opencode", "--timeout", "20", FAKE_ORCA="hang",
                                 FAKE_ORCA_MODEL="", FAKE_ORCA_FULL="slow")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown", proc.stderr)
        self.assertLess(time.monotonic() - t0, 10, proc.stderr)

    def test_a_model_in_the_receipt_is_still_read(self):
        proc, result = self.orca("--client-order", "gemini", FAKE_ORCA_RECEIPT_MODEL="claude-opus-5-5",
                                 FAKE_ORCA_MODEL="")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)

    def test_failed_start_that_left_a_worker_stops_it(self):
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_START="fail")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_launch_failed", proc.stderr)
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_9"])

    def test_call_timeout_kills_the_cli_process_group(self):
        proc, result = self.orca("--client-order", "codex", "--timeout", "3", FAKE_ORCA="straggler")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        pid = int(Path(str(self.fx.root / "orca-state") + ".pid").read_text())
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            os.kill(pid, 9)
            self.fail(f"helper {pid} outlived the killed orca call")

    def test_grok_worker_is_passed_over_when_its_prompt_holds_an_at_sign(self):  # slice 8g A5
        proc, result = self.orca("--client-order", "grok,codex", "--focus", "notes for team@example.invalid")
        self.assertEqual([(a["client"], a["status"]) for a in result["attempts"]],
                         [("grok", "prompt_names_file"), ("codex", "passed")], proc.stderr)
        starts = [c for c in self.calls() if "worker-start" in c]
        self.assertEqual([c[c.index("--agent") + 1] for c in starts], ["codex"])
        # With no @ the Grok worker starts.
        proc, result = self.orca("--client-order", "grok", "--focus", "notes for the team",
                                 FAKE_ORCA_MODEL="grok-4.7-build-fast")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(result["selected_client"], "grok")
        # The worker runs in the checkout itself, so a checkout under an @
        # directory is named in its prompt and refused.
        moved = self.fx.root / "repo@2"
        self.fx.repo.rename(moved)
        self.fx.repo = moved
        proc, result = self.orca("--client-order", "grok", FAKE_ORCA_MODEL="grok-4.7-build-fast")
        self.assertEqual(result["attempts"][0]["status"], "prompt_names_file", proc.stderr)

    def test_grok_worker_spec_is_checked_after_the_runner_completes_it(self):  # slice 8g A5
        # The worker's spec adds the repository's real path; one under an @
        # directory (the checkout moved there, its old path a link) is refused
        # before the worker starts.
        target = self.fx.root / "at@dir"
        real = os.path.realpath
        def fake_realpath(path, *a, **k):
            return str(target) if str(path) == str(self.fx.repo) else real(path, *a, **k)
        sys.path.insert(0, str(HERE))
        import review_diff_clients as clients
        import review_diff_orca as orca
        worker = orca.Worker(clients, "grok", ["orca"], None, None)
        meta = {}
        with mock.patch.object(orca.os.path, "realpath", fake_realpath), \
             mock.patch.object(orca, "call", side_effect=AssertionError("worker started")):
            run = worker.run(None, "prompt", str(self.fx.repo), str(self.fx.root), 30, meta,
                             clients.Context("claude", "review", None, ""))
        self.assertEqual((run.outcome, run.reason), ("ineligible", "prompt_names_file"))

    def test_orca_calls_drop_git_routing_and_stay_local(self):
        proc, result = self.orca("--client-order", "codex", GIT_NAMESPACE="leak")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertNotIn({"git_namespace": "leak"}, self.fx.orca_calls())
        for c in self.calls():
            self.assertEqual(c[c.index("--environment") + 1], "local", c)

    # Codex hook trust and prompts only a person can answer (specs/review-runner-hook-trust/plan.md B1-B7).

    def started(self):
        return [c for c in self.calls() if c[:2] == ["orchestration", "worker-start"]]

    def attempt(self, result, client="codex"):
        return next(a for a in result["attempts"] if a["client"] == client)

    def trust_commands(self):
        return [c[0] for c in self.fx.trust_calls()]

    def test_codex_worker_runs_the_sync_before_it_starts(self):  # B1
        proc, result = self.orca("--client-order", "codex", "--timeout", "40")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.trust_commands(), ["sync"])  # never `enable`, never anything else
        log = self.fx.orca_calls()
        sync = log.index({"trust": ["sync", "--json"]})
        start = next(i for i, c in enumerate(log) if isinstance(c, list) and c[:2] == ["orchestration", "worker-start"])
        self.assertLess(sync, start)
        self.assertEqual(self.attempt(result)["hook_trust_sync"], "not-enabled")
        # Without consent the sync changed nothing, as the real one does.
        self.assertFalse(Path(str(self.fx.trust_log) + ".state").exists())

    def test_sync_with_consent_records_its_result(self):  # B2
        proc, result = self.orca("--client-order", "codex", "--timeout", "40", FAKE_TRUST_CONSENT="1")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.attempt(result)["hook_trust_sync"], "synced")
        self.assertTrue(Path(str(self.fx.trust_log) + ".state").exists())

    def test_sync_output_is_recorded_as_a_fixed_word(self):  # B2
        cases = ({"FAKE_TRUST_SYNC_STATUS": "incomplete", "FAKE_TRUST_SYNC_EXIT": "1"}, "incomplete"), \
                ({"FAKE_TRUST_SYNC_STATUS": "/home/someone/private"}, "unknown"), \
                ({"FAKE_TRUST_SYNC_STATUS": "/home/someone/private", "FAKE_TRUST_SYNC_EXIT": "1"}, "failed"), \
                ({"FAKE_TRUST": "fail"}, "failed")
        for env, recorded in cases:
            with self.subTest(**env):
                self.fx.orca_log.unlink(missing_ok=True)
                proc, result = self.orca("--client-order", "codex", "--timeout", "40", FAKE_TRUST_CONSENT="1",
                                         **env)
                self.assertEqual(self.attempt(result)["hook_trust_sync"], recorded, proc.stderr)
                self.assertEqual(len(self.started()), 1)  # a failed sync never stops the worker

    def test_without_the_checker_the_worker_still_starts(self):  # B2
        shutil.rmtree(self.fx.root / "plugin")
        self.fx.plugin_tree(checker=False)
        proc, result = self.orca("--client-order", "codex")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.attempt(result)["hook_trust_sync"], "checker-missing")

    def test_checker_that_cannot_start_is_a_failed_sync(self):  # B2
        import review_diff_orca as orca
        with mock.patch.object(orca.subprocess, "Popen", side_effect=OSError("no interpreter")):
            self.assertEqual(orca.run_checker(["sync"], {}, time.monotonic() + 5, contextlib.nullcontext),
                             (-1, None))

    def test_a_hanging_sync_is_stopped_and_the_worker_still_starts(self):  # B3
        proc, result = self.orca("--client-order", "codex", "--timeout", "30", FAKE_TRUST="hang")
        attempt = self.attempt(result)
        self.assertEqual((result["status"], attempt["hook_trust_sync"]), ("passed", "timeout"), proc.stderr)
        # Working time 22.5 s: the sync gets a quarter of it, 5.6 s.
        self.assertLess(attempt["elapsed_seconds"], 12, proc.stderr)
        pid = int(Path(str(self.fx.trust_log) + ".pid").read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_a_worker_on_the_hook_review_prompt_is_passed_over_at_once(self):  # B4
        proc, result = self.orca("--client-order", "codex,gemini", "--timeout", "60", FAKE_ORCA_WAIT="always",
                                 FAKE_ORCA_WAIT_AGENT="codex", FAKE_ORCA_WAIT_REASON="codex-hooks-review-prompt")
        attempt = self.attempt(result)
        self.assertEqual((attempt["status"], attempt["waiting_on"]), ("codex_hook_review_pending", "hook-review"),
                         proc.stderr)
        self.assertLess(attempt["elapsed_seconds"], 15, proc.stderr)
        self.assertIn(["orchestration", "worker-stop"], [c[:2] for c in self.calls()])
        self.assertNotIn(["orchestration", "worker-read"], [c[:2] for c in self.calls()])  # Orca named it
        self.assertEqual(result["selected_client"], "gemini")
        self.assertIn("Hooks need review", proc.stderr)

    def test_a_hook_review_orca_does_not_name_is_read_from_the_output(self):  # B4
        proc, result = self.orca("--client-order", "codex", "--timeout", "60", FAKE_ORCA_WAIT="always",
                                 FAKE_ORCA_WAIT_REASON="permission",
                                 FAKE_ORCA_SCREEN="Hooks need review\n20 hooks are new or changed")
        self.assertEqual(self.attempt(result)["status"], "codex_hook_review_pending", proc.stderr)
        read = next(c for c in self.calls() if c[:2] == ["orchestration", "worker-read"])
        self.assertEqual(read[read.index("--limit") + 1], "40")

    def test_a_start_blocked_on_the_hook_review_is_passed_over(self):  # B4
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_START="hookblocked")
        attempt = self.attempt(result)
        self.assertEqual((attempt["status"], attempt["waiting_on"]), ("codex_hook_review_pending", "hook-review"),
                         proc.stderr)
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_8"])

    def test_a_successful_start_blocked_on_the_hook_review_is_passed_over(self):  # B4
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_START="hookreceipt")
        self.assertEqual(self.attempt(result)["status"], "codex_hook_review_pending", proc.stderr)
        self.assertNotIn(["orchestration", "worker-show"], [c[:2] for c in self.calls()])
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_7"])

    def test_only_the_blocked_reason_names_a_blocked_start(self):  # B4
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_START="otherblocked")
        self.assertEqual(self.attempt(result)["status"], "reviewer_launch_failed", proc.stderr)

    def test_the_sync_runs_isolated_from_the_caller_environment(self):  # B1
        import review_diff_orca as orca
        with mock.patch.object(orca.subprocess, "Popen", side_effect=OSError("stop here")) as popen:
            orca.run_checker(["sync", "--json"], {}, time.monotonic() + 5, contextlib.nullcontext)
        self.assertEqual(popen.call_args.args[0][:2], [sys.executable, "-I"])

    def test_a_sync_that_cannot_be_reaped_is_left_after_a_bounded_wait(self):  # B3
        import review_diff_orca as orca

        class Stuck:  # SIGKILLed but in uninterruptible I/O: never reapable within the wait
            pid, stdout = 2 ** 22 + 7, None

            def wait(self, timeout=None):
                if timeout is None:
                    raise AssertionError("unbounded wait")
                raise subprocess.TimeoutExpired("sync", timeout)

        with mock.patch.object(orca.os, "killpg") as killpg, mock.patch.object(orca, "TERM_GRACE", 0.01), \
             mock.patch.object(orca, "REAP_TIMEOUT", 0.01):
            orca.stop_group(Stuck())  # returns: the waits are bounded
        self.assertEqual([c.args[1] for c in killpg.call_args_list], [signal.SIGTERM, signal.SIGKILL])

    def test_a_blocked_reason_nested_in_setup_is_not_the_worker_s(self):  # B4
        import review_diff_orca as orca
        self.assertFalse(orca.blocked_on_hook_review(
            {"dispatchId": "ctx_1", "state": "ready", "setup": {"blockedReason": "agent-hooks-review-prompt"}}))
        self.assertTrue(orca.blocked_on_hook_review({"blockedReason": "codex-hooks-review-prompt"}))
        self.assertTrue(orca.blocked_on_hook_review(
            {"ok": False, "error": {"data": {"blockedReason": "codex-hooks-review-prompt"}}}))

    def test_a_worker_on_another_person_prompt_is_passed_over(self):  # B5
        # Orca names the prompt, so an earlier hook heading in the output does not relabel it.
        proc, result = self.orca("--client-order", "gemini", "--timeout", "60", FAKE_ORCA_WAIT="always",
                                 FAKE_ORCA_SCREEN="Hooks need review\n(answered)\nAllow once?")
        attempt = self.attempt(result, "gemini")
        self.assertEqual((attempt["status"], attempt["waiting_on"]), ("reviewer_waits_for_input", "input"),
                         proc.stderr)
        self.assertLess(attempt["elapsed_seconds"], 15, proc.stderr)
        self.assertEqual(result["reason_code"], "no_eligible_reviewer")

    def test_the_full_record_reports_a_wait_too(self):  # B4
        import review_diff_orca as orca
        full = {"state": "running", "observation": {"agentWait": {"source": "prompt-text",
                                                                  "reason": "codex-hooks-review-prompt"}}}
        self.assertEqual(orca.person_wait(full), "codex-hooks-review-prompt (via prompt-text)")
        for clear in ({"state": "running"}, {"waitingOnHuman": "unknown"},
                      {"observation": {"agentWait": None}}):
            self.assertIsNone(orca.person_wait(clear), clear)

    def test_a_wait_seen_once_is_not_acted_on(self):  # B6
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA_WAIT="once",
                                 FAKE_ORCA_WAIT_REASON="codex-hooks-review-prompt")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_a_different_wait_on_each_poll_is_not_acted_on(self):  # B6
        proc, result = self.orca("--client-order", "codex", "--timeout", "8", FAKE_ORCA_WAIT="changing")
        self.assertEqual(self.attempt(result)["status"], "reviewer_timeout", proc.stderr)

    def test_a_short_attempt_skips_the_sync(self):  # B3
        # 16 s: polling ends at 12 s, too soon to stop (10 s) and reap (5 s) a sync before it.
        proc, result = self.orca("--client-order", "codex", "--timeout", "16")
        self.assertEqual(self.attempt(result)["hook_trust_sync"], "skipped", proc.stderr)
        self.assertEqual(self.fx.trust_calls(), [])

    def test_other_workers_run_no_sync(self):  # B7
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gemini-4-neon-high")
        self.assertEqual(result["status"], "passed", proc.stderr)
        self.assertEqual(self.fx.trust_calls(), [])
        self.assertNotIn("hook_trust_sync", self.attempt(result, "gemini"))

    def test_answer_over_the_limit_is_a_failure_not_a_verdict(self):
        proc, result = self.orca("--client-order", "codex", FAKE_ORCA="long")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)

    def test_failed_stop_falls_back_to_release(self):
        proc, result = self.orca("--client-order", "gemini", FAKE_ORCA_MODEL="claude-opus-5-5", FAKE_ORCA_STOP="fail")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        self.assertEqual([c[:2] for c in self.calls()][-2:],
                         [["orchestration", "worker-stop"], ["orchestration", "worker-release"]])
        self.assertNotIn("may still be running", proc.stderr)

    def test_unconfirmed_close_is_reported(self):
        proc, result = self.orca("--client-order", "gemini", FAKE_ORCA_MODEL="claude-opus-5-5",
                                 FAKE_ORCA_STOP="fail", FAKE_ORCA_RELEASE="fail")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        self.assertIn("  orca: worker ctx_1 may still be running: ", proc.stderr)

    def test_requested_model_of_unknown_family_is_refused_before_start(self):
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=house-proxy")
        self.assertEqual(self.skipped(result), [("gemini", "reviewer_family_unknown")], proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_receipt_model_of_unknown_family_voids_the_attempt(self):
        proc, result = self.orca("--client-order", "gemini", "--model", "gemini=gpt-6.2-sol",
                                 FAKE_ORCA_MODEL="house-proxy")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown", proc.stderr)
        self.assertNotIn("family_source", result["attempts"][0])  # the requested model's family no longer holds
        self.assertIn(["orchestration", "worker-stop"], [c[:2] for c in self.calls()])

    def test_slow_stop_ends_near_the_attempt_end(self):  # slice 6, A9
        t0 = time.monotonic()
        proc, result = self.orca("--client-order", "codex", "--timeout", "4", FAKE_ORCA="hang",
                                 FAKE_ORCA_STOP="slow")
        elapsed = time.monotonic() - t0
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        self.assertLess(elapsed, 8, proc.stderr)
        calls = [c[:2] for c in self.calls()]
        self.assertEqual(calls[-1], ["orchestration", "worker-stop"], calls)  # no release after a cut stop
        self.assertIn("  orca: worker ctx_1 may still be running: ", proc.stderr)

    def test_late_start_still_has_its_worker_stopped(self):  # slice 6, A10
        # The start may run past the working deadline, so a worker created
        # late is still returned, and stopped.
        proc, result = self.orca("--client-order", "codex", "--timeout", "8", FAKE_ORCA="hang",
                                 FAKE_ORCA_START="late", FAKE_ORCA_START_DELAY="6.5")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_1"], proc.stderr)

    def test_killed_start_that_printed_its_dispatch_stops_it(self):  # slice 6, A10
        proc, result = self.orca("--client-order", "codex", "--timeout", "4", FAKE_ORCA_START="printhang")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_5"], proc.stderr)

    def test_killed_start_keeps_its_dispatch_when_a_helper_holds_the_pipe(self):  # slice 6 review 3
        try:
            proc, result = self.orca("--client-order", "codex", "--timeout", "4", FAKE_ORCA_START="printhelper")
        finally:
            pid_file = Path(str(self.fx.root / "orca-state") + ".pid")
            if pid_file.exists():
                try:
                    os.kill(int(pid_file.read_text()), 9)
                except ProcessLookupError:
                    pass
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_5"], proc.stderr)
        # Draining the held pipe does not spend the teardown reserve (challenge 1).
        self.assertLess(result["attempts"][0]["elapsed_seconds"], 6.5, proc.stderr)
        self.assertNotIn("may still be running", proc.stderr)

    def test_killed_start_with_a_cut_character_on_stderr_stops_its_worker(self):  # challenge 4
        proc, result = self.orca("--client-order", "codex", "--timeout", "4", FAKE_ORCA_START="printbad")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)
        stops = [c for c in self.calls() if c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual([c[c.index("--dispatch") + 1] for c in stops], ["ctx_5"], proc.stderr)

    def test_the_prompt_reaches_orca_unchanged_under_a_c_locale(self):  # delta 8
        proc, result = self.orca("--client-order", "codex", "--intent", "réviser la clé", LC_ALL="C", LANG="C",
                                 PYTHONUTF8="0")
        spec = next(c["spec"] for c in self.fx.orca_calls() if isinstance(c, dict) and "spec" in c)
        self.assertIn("réviser la clé", spec, proc.stderr)

    def test_an_orca_run_writes_an_informal_receipt(self):  # slice 6, A11
        proc, result = self.orca("--client-order", "codex", "--model", "codex=gpt-6.2-sol:high")
        self.assertEqual(result["status"], "passed", proc.stderr)
        git_dir = subprocess.run(["git", "-C", str(self.fx.repo), "rev-parse", "--absolute-git-dir"],
                                 capture_output=True, text=True, check=True).stdout.strip()
        receipt = json.loads(Path(git_dir, "ccl-code-review", "last-review.json").read_text())
        self.assertEqual((receipt["runner"], receipt["host"], receipt["status"]),
                         ("review_diff", "orca", "passed"))

    def test_start_past_the_deadline_is_a_timeout(self):
        proc, result = self.orca("--client-order", "codex", "--timeout", "3", FAKE_ORCA_START="hang")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_timeout", proc.stderr)

    def test_unconfirmed_close_with_stderr_closed_keeps_stdout_clean(self):
        out = self.fx.root / "result.json"
        cmd = [sys.executable, str(RUNNER), "--cwd", str(self.fx.repo), "--base", self.fx.base,
               "--intent", "return 2 instead of 1", "--implementer-family", "claude", "--out", str(out),
               "--host", "orca", "--client-order", "gemini"]
        env = self.fx.env(ORCA_CLI_COMMAND=str(self.fx.bin / "orca"), FAKE_ORCA_MODEL="claude-opus-5-5",
                          FAKE_ORCA_STOP="fail", FAKE_ORCA_RELEASE="fail")
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, env=env, timeout=120,
                              preexec_fn=lambda: os.close(2))
        self.assertNotIn("may still be running", proc.stdout)
        self.assertEqual(json.loads(proc.stdout.splitlines()[0])["status"], "inconclusive")

    def test_opencode_effort_is_a_usage_error(self):
        proc, _ = self.orca("--client-order", "opencode", "--model", "opencode=deepseek-flash:high")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("effort", proc.stderr)
        self.assertEqual(self.calls(), [])


def acp_copy_tree(fx: Fixture) -> list:
    """Files in the scratch copy the runner builds for an ACP reviewer."""
    sys.path.insert(0, str(HERE))
    import review_diff  # noqa: E402
    candidate = review_diff.Candidate.bind(str(fx.repo), fx.base)
    copy = review_diff.clients.copy_candidate(candidate.root, candidate.git, review_diff.clients.COPY_LIMIT)
    try:
        for p in Path(copy).rglob("*"):
            assert not p.is_symlink(), f"link in the copy: {p}"
        return sorted(str(p.relative_to(copy)) for p in Path(copy).rglob("*") if p.is_file())
    finally:
        shutil.rmtree(copy, ignore_errors=True)


class CodexModelWithoutTomllibTests(unittest.TestCase):
    """Slice 3: where tomllib is missing (Python < 3.11) only a plain model line
    is read; one Codex would decode differently is refused, never guessed."""

    def model(self, *lines):
        sys.path.insert(0, str(HERE))
        import review_diff  # noqa: E402
        clients = review_diff.clients
        kept, top = clients.filter_toml("\n".join(lines), clients.CODEX_KEYS, lambda table, top: False)
        saved = sys.modules.get("tomllib")
        sys.modules["tomllib"] = None  # import tomllib raises ImportError
        try:
            return clients.codex_model(kept, top)
        finally:
            if saved is None:
                sys.modules.pop("tomllib", None)
            else:
                sys.modules["tomllib"] = saved

    def test_plain_model_is_read(self):
        self.assertEqual(self.model('model = "gpt-5"'), "gpt-5")
        self.assertIsNone(self.model('model_provider = "openai" # """ in a comment'))

    def test_a_model_codex_would_decode_differently_is_refused(self):
        for line in ('model = """claude-opus-4"""', 'model = "codestral\\u002fclaude-opus-4"'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                self.model(line)


class OrcaModuleTests(unittest.TestCase):
    def test_model_spec_keeps_colons_in_the_model_id(self):
        sys.path.insert(0, str(HERE))
        import review_diff  # noqa: E402
        parse = review_diff.orca.parse_models
        self.assertEqual(parse(["codex=gpt-6.2-sol:high"]), {"codex": ("gpt-6.2-sol", "high")})
        self.assertEqual(parse(["opencode=qwen3:32b"]), {"opencode": ("qwen3:32b", None)})
        self.assertEqual(parse(["grok=ollama:llama3:high"]), {"grok": ("ollama:llama3", "high")})
        with self.assertRaises(ValueError):
            parse(["codex"])

    def test_opencode_takes_no_effort(self):
        sys.path.insert(0, str(HERE))
        import review_diff  # noqa: E402
        parse = review_diff.orca.parse_models
        self.assertEqual(parse(["opencode=qwen3:32b"]), {"opencode": ("qwen3:32b", None)})
        with self.assertRaisesRegex(ValueError, "effort"):
            parse(["opencode=ollama:llama3:high"])


class AcpModuleTests(unittest.TestCase):
    def test_session_model_fallbacks(self):
        self.assertEqual(acp.session_model({"models": {"currentModelId": ""},
                                            "configOptions": [{"id": "model", "currentValue": "m"}]}), "m")
        self.assertEqual(acp.session_model({"configOptions": 5}), "")
        self.assertEqual(acp.session_model({"models": "x", "configOptions": ["y", {"id": "model"}]}), "")

    def test_answer_is_message_after_last_tool_call(self):
        events = [("message", "narration"), ("tool", None), ("message", "No "), ("message", "findings.")]
        transcript = acp.Transcript(None)
        state = acp.AnswerState()
        for kind, text in events:
            state.tool_call() if kind == "tool" else state.message(text)
        self.assertEqual(state.answer(), "No findings.")
        transcript.close()

    def test_permission_choice(self):
        options = [{"optionId": "a", "kind": "allow_once"}, {"optionId": "r", "kind": "reject_once"}]
        self.assertEqual(acp.permission_outcome(options), {"outcome": "selected", "optionId": "r"})
        self.assertEqual(acp.permission_outcome([{"optionId": "a", "kind": "allow_once"}]), {"outcome": "cancelled"})
        # A remembered refusal would outlive the review in the agent's own settings.
        always = [{"optionId": "a", "kind": "allow_once"}, {"optionId": "r", "kind": "reject_always"}]
        self.assertEqual(acp.permission_outcome(always), {"outcome": "cancelled"})

    def test_session_model_skips_an_unset_option(self):
        self.assertEqual(acp.session_model({"configOptions": [{"category": "model", "currentValue": ""},
                                                              {"id": "model", "currentValue": "m"}]}), "m")

    def test_stderr_drain_owns_its_stream(self):
        import gc
        import threading
        tail = acp.Tail()
        read_end, write_end = os.pipe()
        stream = os.fdopen(read_end, "rb", buffering=0)
        thread = threading.Thread(target=tail.drain, args=(stream,), daemon=True)
        thread.start()
        del stream
        gc.collect()  # only the thread holds the stream now; it must stay open
        os.write(write_end, b"still read")
        os.close(write_end)
        thread.join(timeout=5)
        self.assertEqual(tail.text(), "still read")

    def test_reader_queue_is_bounded(self):
        self.assertGreater(acp.QUEUE_LIMIT, 0)
        self.assertLessEqual(acp.QUEUE_LIMIT * acp.LINE_LIMIT, 512 * 1024 * 1024)

    def test_transcript_limit_counts_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.md")
            saved = acp.TRANSCRIPT_LIMIT
            acp.TRANSCRIPT_LIMIT = 300
            try:
                transcript = acp.Transcript(path)
                for _ in range(5):
                    transcript.write("中" * 100, "reviewer")
                transcript.close()
            finally:
                acp.TRANSCRIPT_LIMIT = saved
            self.assertLessEqual(os.path.getsize(path), 300 + len("\n\n[transcript truncated]\n"))

    def test_interrupt_during_cleanup_waits_for_it(self):
        import review_diff_clients as clients
        with self.assertRaises(clients.Interrupted):
            with clients.shielded():
                clients.interrupt()  # what the signal handler does
                done = True  # the cleanup goes on
        self.assertTrue(done)
        with self.assertRaises(clients.Interrupted):
            clients.interrupt()  # outside cleanup it stops at once


class CopyBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()
        sys.path.insert(0, str(HERE))
        import review_diff  # noqa: E402
        self.review_diff = review_diff
        self.clients = review_diff.clients

    def tearDown(self):
        self.fx.close()

    def test_copy_stops_before_writing_past_the_limit(self):
        (self.fx.repo / "big.bin").write_bytes(b"x" * 100000)
        candidate = self.review_diff.Candidate.bind(str(self.fx.repo), self.fx.base)
        kept = []
        real_scratch = self.clients.scratch_dir
        def scratch(prefix):
            kept.append(real_scratch(prefix))
            return kept[-1]
        keep = lambda *a, **k: None  # leave the partial copy in place to measure it
        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.fx.root / "cache")}), \
                mock.patch.object(self.clients, "scratch_dir", scratch), \
                mock.patch.object(self.clients.shutil, "rmtree", keep):
            with self.assertRaises(OSError):
                self.clients.copy_candidate(candidate.root, candidate.git, 1000)
        written = sum(p.stat().st_size for p in Path(kept[0]).rglob("*") if p.is_file())
        self.assertLessEqual(written, 1000)

    def test_copy_stays_bounded_when_a_file_grows_after_its_size_is_read(self):
        (self.fx.repo / "big.bin").write_bytes(b"x" * 100000)
        candidate = self.review_diff.Candidate.bind(str(self.fx.repo), self.fx.base)
        kept = []
        real_scratch, real_fstat = self.clients.scratch_dir, os.fstat
        def scratch(prefix):
            kept.append(real_scratch(prefix))
            return kept[-1]
        def small_fstat(fd):  # the size as it was before the file grew
            info = real_fstat(fd)
            return os.stat_result((*info[:6], 0, *info[7:]))
        keep = lambda *a, **k: None
        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.fx.root / "cache")}), \
                mock.patch.object(self.clients, "scratch_dir", scratch), \
                mock.patch.object(self.clients.os, "fstat", small_fstat), \
                mock.patch.object(self.clients.shutil, "rmtree", keep):
            with self.assertRaises(OSError):
                self.clients.copy_candidate(candidate.root, candidate.git, 1000)
        written = sum(p.stat().st_size for p in Path(kept[0]).rglob("*") if p.is_file())
        self.assertLessEqual(written, 1000)

    def test_digest_frames_each_entry(self):
        one, two = self.fx.root / "one", self.fx.root / "two"
        for top in (one, two):
            top.mkdir()
        (one / "a").write_bytes(b"x")
        (one / "b").write_bytes(b"y")
        os.chmod(one / "a", 0o644)
        os.chmod(one / "b", 0o644)
        mode = os.lstat(one / "b").st_mode
        (two / "a").write_bytes(b"x" + f"b\0{mode}\0".encode() + b"y")  # b's entry moved into a
        os.chmod(two / "a", 0o644)
        self.assertNotEqual(self.clients.tree_digest(str(one)), self.clients.tree_digest(str(two)))

    def test_digest_does_not_open_a_fifo(self):
        top = self.fx.root / "t"
        top.mkdir()
        os.mkfifo(top / "pipe")
        self.assertTrue(self.clients.tree_digest(str(top)))

    def run_digest(self, top: Path, files: int = 1024) -> subprocess.CompletedProcess:
        """tree_digest in a child with at most `files` descriptors, killed after 20 s."""
        code = ("import resource, sys; sys.path.insert(0, sys.argv[1]); import review_diff; "
                "resource.setrlimit(resource.RLIMIT_NOFILE, (int(sys.argv[3]), int(sys.argv[3]))); "
                "print(review_diff.clients.tree_digest(sys.argv[2]))")
        return subprocess.run([sys.executable, "-c", code, str(HERE), str(top), str(files)],
                              capture_output=True, text=True, timeout=20)

    def test_digest_of_a_fifo_in_place_of_the_copy_fails_without_blocking(self):
        top = self.fx.root / "t"
        os.mkfifo(top)
        proc = self.run_digest(top)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("NotADirectoryError", proc.stderr)

    def test_digest_of_a_deep_tree_needs_few_descriptors(self):
        top = self.fx.root / "t"
        deep = top.joinpath(*["d"] * 80)
        deep.mkdir(parents=True)
        (deep / "f").write_text("x")
        proc = self.run_digest(top, files=40)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_digest_read_error_is_raised_not_recorded(self):
        top = self.fx.root / "t"
        (top / "locked").mkdir(parents=True)
        os.chmod(top / "locked", 0)
        try:
            with self.assertRaises(OSError):
                self.clients.tree_digest(str(top))
        finally:
            os.chmod(top / "locked", 0o700)


if __name__ == "__main__":
    unittest.main()
