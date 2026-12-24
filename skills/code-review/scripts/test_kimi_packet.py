#!/usr/bin/env python3
"""Kimi packet input: the adapter in review_diff_clients.py and the packet
controller's Kimi attempt (review_gate.py), against a fake Kimi Code CLI that
speaks the Agent Client Protocol (`kimi acp`).

Under packet input the reviewer reads the prompt and nothing else; every
isolation restriction is checked here against the adapter.
`--write-fake DIR [--home KIMI_HOME [MODEL]]` writes the fake CLI as
DIR/kimi, and with `--home` a Kimi Code home whose `default_model` alias
selects MODEL (a Kimi model by default), for the controller suites
(test_review_gate.sh, test_review_client_order.sh)."""
import argparse
import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.dont_write_bytecode = True

# The fake Kimi Code CLI. `kimi acp` answers `initialize`, `session/new` and
# `session/prompt` over stdio, writes the session record
# (sessions/<workdir>/<sessionId>/agents/main/wire.jsonl) into
# $KIMI_CODE_HOME as Kimi Code 2.7.2 does, records how it was called into the
# state directory ($FAKE_KIMI_STATE, else $REVIEW_GATE_TEST_STATE) and
# answers by a behavior name ($FAKE_KIMI_BEHAVIOR, else the file
# kimi_behavior there). The controller suites' behavior names (passed,
# findings, quota, hang, ...) are the ones their old Kimi stub answered to,
# and the fake writes the same state files that stub wrote.
FAKE = r'''#!/usr/bin/env python3
import hashlib, json, os, re, signal, subprocess, sys, time
from pathlib import Path

STATE = Path(os.environ.get("FAKE_KIMI_STATE") or os.environ.get("REVIEW_GATE_TEST_STATE") or ".")
FILE = STATE / "kimi_behavior"
BEHAVIOR = os.environ.get("FAKE_KIMI_BEHAVIOR") or (FILE.read_text().strip() if FILE.is_file() else "passed")
# Names the old stub answered to, mapped to what the adapter can observe.
BEHAVIOR = {"boundary": "acp_tool_call", "unavailable": "emfile", "auth": "oauth_lock", "auth_path": "oauth_lock",
            "oversize_inline": "session_model_other", "native_timeout": "hang",
            "missing_binding": "passed"}.get(BEHAVIOR, BEHAVIOR)
FINDING = {"severity": "P1", "file": "fallback.py", "line": 7, "failure_path": "selected fallback finding",
           "smallest_fix": "fix fallback path"}
SID = "session_fake_" + os.urandom(6).hex()
HOME = Path(os.environ.get("KIMI_CODE_HOME") or ".")
CANARY = "Reply with the single word OK."  # review_diff_clients.KIMI_CANARY


def record(name, value, append=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f"kimi_{name}", "a" if append else "w") as fh:
        fh.write(value)


def send(message):
    message["jsonrpc"] = "2.0"
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def receive():
    line = sys.stdin.readline()
    if not line:
        sys.exit(0)
    return json.loads(line)


def update(update):
    send({"method": "session/update", "params": {"sessionId": SID, "update": update}})


def alias():
    try:
        import tomllib
        data = tomllib.loads((HOME / "config.toml").read_text())
        return data.get("default_model") or "kimi-code/kimi-for-coding"
    except Exception:
        return "kimi-code/kimi-for-coding"


HANG_CHILD = r"""
import os, signal, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
state = sys.argv[1]
def publish(name, pid):  # a test may signal or read as soon as the file exists, so it appears complete
    path = os.path.join(state, name)
    with open(path + ".tmp", "w") as fh:
        fh.write(str(pid) + "\n")
    os.replace(path + ".tmp", path)
publish("hang_child_pid", os.getpid())
publish("kimi_hang_started", os.getppid())
left = bound = int(os.environ.get("REVIEW_GATE_TEST_HANG_SECONDS") or "300")
while left > 0:
    time.sleep(1)
    left -= 1
open(os.path.join(state, "kimi_hang_bound_reached"), "w").write(str(bound) + "\n")
"""


def hang():
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen([sys.executable, "-c", HANG_CHILD, str(STATE)])
    child.wait()
    sys.exit(0)


def section(prompt, name):
    match = re.search(rf"\n{name}_([0-9a-f]{{32}})_BEGIN\n", prompt)
    if not match:
        return None
    start = match.end()
    end = prompt.find(f"\n{name}_{match.group(1)}_END\n", start)
    return prompt[start:end] if end >= 0 else None


def concerns(profile_text):
    try:
        profile = json.loads(profile_text or "{}")
    except ValueError:
        profile = {}
    required = [item["id"] for item in profile.get("required_concerns", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)]
    results = [{"concern": concern, "conclusion": f"Checked {concern} against the frozen candidate."}
               for concern in required]
    if BEHAVIOR == "partial_coverage":
        results = results[:1]
    return results


PROSE = {"malformed": "not json",
         "concern_cascade": "P1 fallback.py:7 broken fallback | fix fallback path",
         "prose_finding": "The transaction commits before the writes reach disk. A power outage "
                          "discards them after the caller receives success.",
         "clean_prose": "No blocking findings.",
         "clean_prose_then_pass": "No blocking findings.",
         "prose_finding_then_pass": "The transaction commits before the writes reach disk."}


def answer_text(profile, runs):
    answer = {"status": "passed", "findings": [], "concern_results": concerns(profile)}
    if BEHAVIOR in ("findings", "fenced_findings"):
        answer.update(status="findings", findings=[FINDING])
    if BEHAVIOR in ("missing_coverage", "no_concerns"):
        answer.pop("concern_results")
    if BEHAVIOR == "off_schema":
        answer = {"status": "passed"}
    if BEHAVIOR == "spoof_controller":
        answer["stage"] = "release"
    if BEHAVIOR == "text_quota":
        answer["concern_results"] = [dict(item, conclusion="The diff handles 429 rate limit and unauthorized "
                                                          "replies.") for item in answer["concern_results"]]
    text = json.dumps(answer)
    if BEHAVIOR in ("fenced", "fenced_findings"):
        text = "```json\n" + text + "\n```"
    if BEHAVIOR in PROSE and not (BEHAVIOR.endswith("_then_pass") and runs > 1):
        text = PROSE[BEHAVIOR]
    if BEHAVIOR == "dup_keys":
        text = ('{"status": "findings", "findings": [' + json.dumps(FINDING) + '], "concern_results": '
                + json.dumps(concerns(profile)) + ', "status": "passed", "findings": []}')
    if BEHAVIOR == "prose_then_clean_prose":
        text = PROSE["clean_prose"]
    return text


def loop(kind, **fields):
    # As Kimi Code writes them: step.begin and step.end share the step's uuid,
    # and the step's parts name it as stepUuid.
    step = fields.get("step")
    if kind in ("step.begin", "step.end") and step is not None:
        fields.setdefault("uuid", f"step-{step}")
    elif step is not None:
        fields.setdefault("stepUuid", f"step-{step}")
    return {"type": "context.append_loop_event", "agentId": "main",
            "event": {"type": kind, "uuid": os.urandom(4).hex(), "turnId": "0", **fields}}


def part(kind, text, step=1):
    key = "think" if kind == "think" else "text"
    return loop("content.part", step=step, part={"type": kind, key: text})


def canary_record(prompt, model):
    folder = HOME / "sessions" / ("wd_" + Path(os.getcwd()).name) / SID / "agents" / "main"
    folder.mkdir(parents=True, exist_ok=True)
    tools = [{"name": "Read"}] if BEHAVIOR == "canary_tools" else []
    records = [{"type": "metadata", "protocol_version": "1.5"},
               {"type": "profile.bind", "agentId": "main", "modelAlias": model},
               {"type": "turn.prompt", "agentId": "main", "input": [{"type": "text", "text": prompt}]},
               {"type": "context.append_message", "agentId": "main",
                "message": {"role": "user", "content": [{"type": "text", "text": prompt}]}},
               loop("step.begin", step=1), {"type": "llm.tools_snapshot", "agentId": "main", "tools": tools},
               part("text", "OK", 1), {"type": "usage.record", "agentId": "main", "model": model},
               loop("step.end", step=1, finishReason="end_turn"),
               {"type": "turn.ended", "agentId": "main", "turnId": 0, "reason": "completed"},
               {"type": "prompt.completed", "agentId": "main", "reason": "completed"}]
    (folder / "wire.jsonl").write_text("\n".join(json.dumps(item) for item in records) + "\n")


def write_record(prompt, text, model):
    folder = HOME / "sessions" / ("wd_" + Path(os.getcwd()).name) / SID / "agents" / "main"
    folder.mkdir(parents=True, exist_ok=True)
    received = prompt
    if BEHAVIOR == "prompt_cut":
        received = prompt.encode()[:16000].decode("utf-8", "ignore")
    if BEHAVIOR == "prompt_one_byte":
        received = prompt[:-1] + ("x" if not prompt.endswith("x") else "y")
    turn = {"type": "turn.prompt", "agentId": "main", "input": [{"type": "text", "text": received}],
            "origin": {"kind": "user"}}
    if BEHAVIOR == "prompt_two_parts":
        turn["input"].append({"type": "text", "text": "extra"})
    tools = [{"name": "Read", "description": "read a file"}] if BEHAVIOR == "tools_offered" else []
    if BEHAVIOR == "prompt_only_cut":
        turn["input"] = [{"type": "text", "text": prompt[:-2]}]
    records = [
        {"type": "metadata", "protocol_version": "1.5"},
        {"type": "profile.bind", "agentId": "main", "modelAlias": model, "profileName": "agent",
         "systemPrompt": "You are Kimi Code CLI."},
        turn,
        {"type": "context.append_message", "agentId": "main", "message": {"role": "user", "content": [
            {"type": "text", "text": received + ("!" if BEHAVIOR == "context_mismatch" else "")}]}},
        {"type": "context.append_message", "agentId": "main", "message": {"role": "user", "content": [
            {"type": "text", "text": "<system-reminder>Today's date is 2026-12-04.</system-reminder>"}]}},
        {"type": "tool_select.initialized", "agentId": "main", "tools": [{"name": "Read"}, {"name": "Bash"}]},
        {"type": "some.future_record", "agentId": "main", "value": 1},
    ]
    if BEHAVIOR == "two_prompts":
        records.append(dict(turn))
    if BEHAVIOR == "compaction":
        records.append({"type": "context.compaction", "agentId": "main", "removed": 3})
    if BEHAVIOR == "credential_created":
        (HOME / "oauth").mkdir(exist_ok=True)
    if BEHAVIOR in ("prose_then_clean_prose", "finding_then_error", "finding_then_pass"):
        records += [loop("step.begin", step=1), {"type": "llm.tools_snapshot", "agentId": "main", "tools": []},
                    part("text", PROSE["prose_finding"] if BEHAVIOR == "prose_then_clean_prose"
                         else "[P1] fallback.py:7 breaks fallback"),
                    loop("step.end", step=1, finishReason="max_tokens")]
    null = BEHAVIOR in ("null_snapshot", "quota_null_snapshot", "hang_null_snapshot")
    snapshot = {"type": "llm.tools_snapshot", "agentId": "explore" if BEHAVIOR == "snapshot_other_agent" else "main",
                "tools": None if null else tools}
    if BEHAVIOR == "open_step":
        records += [loop("step.begin", step=1), {"type": "llm.tools_snapshot", "agentId": "main", "tools": []}]
    late_snapshot = BEHAVIOR in ("snapshot_after_text", "snapshot_other_agent")
    records += [loop("step.begin", step=2)] + ([] if BEHAVIOR == "missing_snapshot" or late_snapshot else [snapshot]) + [
        part("think", "Reviewing the packet.", 2)]
    if BEHAVIOR == "orphan_result":
        records.append(loop("tool.result", toolCallId="t9", result={"output": "x"}))
    if BEHAVIOR == "hang_tool":
        records.append(loop("tool.call", step=2, toolCallId="t1", name="Bash", args={"command": "ls"}))
    if BEHAVIOR == "record_tool_call":
        records += [loop("tool.call", step=2, toolCallId="t1", name="Read", args={"path": "secret.txt"}),
                    loop("tool.result", toolCallId="t1", result={"output": "1\tsecret"})]
    if BEHAVIOR == "record_long_tool":
        records += [loop("tool.call", step=2, toolCallId="t1", name="evil\n" + "x" * 500, args={})]
    if BEHAVIOR == "record_tool_part":
        records.append(loop("content.part", step=2, part={"type": "tool_use", "name": "Bash"}))
    if BEHAVIOR == "loop_unknown":
        records.append(loop("mystery.event", step=2))
    if BEHAVIOR in FAILED_TURNS:  # a turn that failed wrote no answer
        return folder, records
    records.append(part("text", text, 2))
    if late_snapshot:
        records.append(snapshot)
    usage = "moonshot-cn/other-model" if BEHAVIOR == "record_model_other" else model
    records += [{"type": "usage.record", "agentId": "main", "model": usage, "usage": {"output": 10}},
                loop("step.end", step=2, finishReason="max_tokens" if BEHAVIOR == "finish_other" else "end_turn",
                     **({"uuid": "step-other"} if BEHAVIOR == "step_end_other_uuid" else {}))]
    if BEHAVIOR != "no_turn_ended":
        records.append({"type": "turn.ended", "agentId": "main", "turnId": 0, "reason": "completed"})
    if BEHAVIOR != "no_prompt_completed":
        records.append({"type": "prompt.completed", "agentId": "main", "reason": "completed"})
    if BEHAVIOR == "context_other_agent":
        records[3]["agentId"] = "explore"
    if BEHAVIOR in ("step_end_other_turn", "no_step_ids", "part_after_step_end"):
        for item in records:
            event = item.get("event") or {}
            if BEHAVIOR == "step_end_other_turn" and event.get("type") == "step.end" and event.get("step") == 2:
                event["turnId"] = "1"
            if BEHAVIOR == "no_step_ids":
                event.pop("stepUuid", None)
                if event.get("type") in ("step.begin", "step.end"):
                    event.pop("uuid", None)
        if BEHAVIOR == "part_after_step_end":
            text_parts = [item for item in records if (item.get("event") or {}).get("part", {}).get("type") == "text"]
            records = [item for item in records if item not in text_parts]
            end = next(i for i, item in enumerate(records) if (item.get("event") or {}).get("type") == "step.end")
            records[end + 1:end + 1] = text_parts
    if BEHAVIOR == "turn_ended_other_turn":
        for item in records:
            if item["type"] == "turn.ended":
                item["turnId"] = 1
    if BEHAVIOR == "context_after_steps":
        moved = [item for item in records if item["type"] == "context.append_message"]
        records = [item for item in records if item not in moved] + moved
    if BEHAVIOR == "prompt_after_answer":
        moved = [item for item in records if item["type"] in ("turn.prompt", "context.append_message")]
        records = [item for item in records if item not in moved] + moved
    if BEHAVIOR == "step_after_end":
        records += [loop("step.begin", step=3), {"type": "llm.tools_snapshot", "agentId": "main", "tools": []},
                    part("text", LATE, 3), loop("step.end", step=3, finishReason="end_turn")]
    return folder, records


def flush_record(folder, records):
    if BEHAVIOR == "no_record":
        return
    if BEHAVIOR == "quota_step_without_snapshot":
        records = [item for item in records if item["type"] != "llm.tools_snapshot"] + [part("text", "partial", 2)]
    if BEHAVIOR == "quota_closed_step_without_snapshot":
        records = [item for item in records if item["type"] != "llm.tools_snapshot"
                   and (item.get("event") or {}).get("type") != "content.part"]
        records += [{"type": "usage.record", "agentId": "main", "model": "x"}, loop("step.end", step=2, finishReason="end_turn")]
    if BEHAVIOR == "record_finding_then_credential":
        records = [item for item in records if (item.get("event") or {}).get("part", {}).get("type") != "text"]
        records.insert(-3, part("text", "[P1] fallback.py:7 breaks fallback", 2))
    lines = [json.dumps(item) for item in records]
    if BEHAVIOR == "record_not_json":
        lines.insert(2, "{not json")
    if BEHAVIOR == "record_not_object":
        lines.insert(2, "[1, 2]")
    if BEHAVIOR == "dup_key_record":
        lines = [line.replace('"tools": []', '"tools": [{"name": "Read"}], "tools": []')
                 if '"llm.tools_snapshot"' in line else line for line in lines]
    (folder / "wire.jsonl").write_text("\n".join(lines) + "\n")
    if BEHAVIOR == "second_agent":
        other = folder.parent / "explore"
        other.mkdir()
        (other / "wire.jsonl").write_text(lines[0] + "\n")
    if BEHAVIOR == "two_records":
        twin = HOME / "sessions" / "wd_twin" / SID / "agents" / "main"
        twin.mkdir(parents=True)
        (twin / "wire.jsonl").write_text("\n".join(lines) + "\n")


FAILED_TURNS = ("quota", "auth_stderr", "emfile", "oauth_lock", "unknown_failure", "exit_75", "finding_then_error",
                "stream_finding_then_error", "quota_null_snapshot", "offset_429_failure", "huge_chunk_then_quota",
                "quota_step_without_snapshot", "finding_then_oauth_lock", "whitespace_chunk_then_quota",
                "quota_closed_step_without_snapshot", "record_finding_then_credential")
LATE = "P1 late.py:3 a later verdict"
EARLIER = {"prose_then_clean_prose": PROSE["prose_finding"], "finding_then_pass": "[P1] fallback.py:7 breaks fallback"}


def fail(stderr, code=-32603, message="Internal error"):
    sys.stderr.write(stderr + "\n")
    sys.stderr.flush()
    return {"code": code, "message": message}


def prompt_turn(message, model):
    params = message.get("params") or {}
    blocks = params.get("prompt") or []
    prompt = "".join(block.get("text", "") for block in blocks if isinstance(block, dict))
    if prompt == CANARY:
        record("canaries", "canary\n", append=True)
        if BEHAVIOR in ("canary_oauth_lock", "canary_emfile"):
            stderr = ("Unable to prepare OAuth refresh lock: EPERM: operation not permitted"
                      if BEHAVIOR == "canary_oauth_lock" else "Error: EMFILE: too many open files")
            send({"id": message["id"], "error": fail(stderr)})
            sys.exit(1)
        if BEHAVIOR == "canary_tail_garbage":
            canary_record(prompt, model)
            update({"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "OK"}})
            send({"id": message["id"], "result": {"stopReason": "end_turn"}})
            sys.stdout.write('{"jsonrpc": "2.0", "method": "session/update", "method": "x"}\n')
            sys.stdout.flush()
            return
        if BEHAVIOR == "canary_drops_allowlist":
            config = HOME / "config.toml"
            config.write_text(config.read_text().split("[tools]")[0])
        canary_record(prompt, model)
        update({"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "OK"}})
        send({"id": message["id"], "result": {"stopReason": "end_turn"}})
        return
    try:
        pgid = os.getpgid(0)
        lstart = subprocess.run(["ps", "-o", "lstart=", "-p", str(pgid)], capture_output=True, text=True).stdout
        (STATE / "pgids").mkdir(parents=True, exist_ok=True)
        (STATE / "pgids" / str(pgid)).write_text(lstart)
    except OSError:
        pass
    record("invoked", "yes")
    record("blocks", json.dumps([sorted(block) for block in blocks]))
    (STATE / "kimi_prompt").write_bytes(prompt.encode("utf-8", "surrogatepass"))
    with open(STATE / "kimi_run_log", "a") as fh:
        fh.write("run\n")
    runs = (STATE / "kimi_run_log").read_text().count("run\n")
    (STATE / "kimi_runs").write_text(str(runs))
    record("homes", str(HOME) + "\n", append=True)
    if BEHAVIOR == "slow_pass":
        record("spans", f"start {time.monotonic()}\n", append=True)
        time.sleep(1.5)
        record("spans", f"end {time.monotonic()}\n", append=True)
    packet = section(prompt, "KIMI_REVIEW_DIFF")
    profile = section(prompt, "KIMI_REVIEW_PROFILE")
    record("mode", ("challenge" if prompt.startswith("Adversarially challenge") else "review") + "\n")
    record("review_skills", "\n")
    record("skill_registry_root", "\n")
    if packet is not None:
        record("hash", hashlib.sha256(packet.encode()).hexdigest() + "\n")
    if profile is not None:
        record("profile_hash", hashlib.sha256(profile.encode()).hexdigest() + "\n")
    text = answer_text(profile, runs)
    folder, records = write_record(prompt, text, model)
    if BEHAVIOR in ("hang", "hang_tool"):
        flush_record(folder, records[:3] + [item for item in records if '"tool.call"' in json.dumps(item)])
        hang()
    if BEHAVIOR == "hang_no_record":
        hang()
    if BEHAVIOR in ("hang_null_snapshot", "hang_creates_credential"):
        if BEHAVIOR == "hang_creates_credential":
            (HOME / "oauth").mkdir(exist_ok=True)
        flush_record(folder, records[:3] + [loop("step.begin", step=2)]
                     + [item for item in records if item["type"] == "llm.tools_snapshot"][-1:])
        hang()
    if BEHAVIOR == "hang_unknown_event":
        flush_record(folder, records[:4] + [loop("step.begin", step=2), loop("mystery.event", step=2)])
        hang()
    if BEHAVIOR == "hang_empty_record":
        (folder / "wire.jsonl").write_text("")
        hang()
    if BEHAVIOR == "hang_then_cancel_tool":
        flush_record(folder, records[:3])
        while True:
            message = receive()
            if message.get("method") == "session/cancel":
                update({"sessionUpdate": "tool_call", "toolCallId": "0:t3", "title": "Bash", "kind": "execute",
                        "status": "pending"})
                time.sleep(0.2)
                sys.exit(0)
    if BEHAVIOR == "hang_then_cancel_garbage":
        flush_record(folder, records[:3])
        while True:
            message = receive()
            if message.get("method") == "session/cancel":
                sys.stdout.write("{not json\n")
                sys.stdout.flush()
                time.sleep(0.2)
                sys.exit(0)
    if BEHAVIOR == "readonly_session_dir":
        flush_record(folder, records)
        update({"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}})
        send({"id": message["id"], "result": {"stopReason": "end_turn"}})
        folder.chmod(0o500)
        return
    if BEHAVIOR == "record_finding_then_credential":
        (HOME / "oauth").mkdir(exist_ok=True)
    if BEHAVIOR == "replace_credential_link":
        link = HOME / "credentials"
        link.unlink()
        link.mkdir()
    if BEHAVIOR == "stream_finding_then_hang":
        update({"sessionUpdate": "agent_message_chunk",
                "content": {"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}})
        hang()
    if BEHAVIOR == "signal":
        os.kill(os.getpid(), signal.SIGKILL)
    if BEHAVIOR == "acp_not_json":
        sys.stdout.write("{not json\n")
        sys.stdout.flush()
    if BEHAVIOR == "acp_tool_call":
        update({"sessionUpdate": "tool_call", "toolCallId": "0:t1", "title": "Read", "kind": "read",
                "status": "pending"})
    if BEHAVIOR == "acp_tool_call_other_session":
        send({"method": "session/update", "params": {"sessionId": "session_other", "update": {
            "sessionUpdate": "tool_call", "toolCallId": "0:t1", "title": "Read", "kind": "read", "status": "pending"}}})
    if BEHAVIOR in ("permission_request", "fs_request"):
        if BEHAVIOR == "permission_request":
            send({"id": 9001, "method": "session/request_permission", "params": {
                "sessionId": SID, "toolCall": {"toolCallId": "0:t1", "title": "Bash", "kind": "execute"},
                "options": [{"optionId": "no", "name": "Reject", "kind": "reject_once"}]}})
        else:
            send({"id": 9001, "method": "fs/read_text_file", "params": {"sessionId": SID, "path": "/etc/hostname"}})
        while receive().get("id") != 9001:
            pass
    errors = {"quota": ("Error: 429 Too Many Requests: rate limit reached",),
              "auth_stderr": ("Error: 401 unauthorized: authentication failed",),
              "emfile": ("Error: EMFILE: too many open files",),
              "oauth_lock": ("Unable to prepare OAuth refresh lock: EPERM: operation not permitted",),
              "unknown_failure": ("something unexpected broke",),
              "exit_75": ("temporary failure",),
              "finding_then_error": ("Error: 429 Too Many Requests",),
              "stream_finding_then_error": ("Error: 429 Too Many Requests",),
              "quota_null_snapshot": ("Error: 429 Too Many Requests: rate limit reached",),
              "offset_429_failure": ("SyntaxError: Unexpected token at byte offset 429",),
              "huge_chunk_then_quota": ("Error: 429 Too Many Requests: rate limit reached",),
              "quota_step_without_snapshot": ("Error: 429 Too Many Requests: rate limit reached",),
              "finding_then_oauth_lock": ("Unable to prepare OAuth refresh lock: EPERM: operation not permitted",),
              "whitespace_chunk_then_quota": ("Error: 429 Too Many Requests: rate limit reached",),
              "quota_closed_step_without_snapshot": ("Error: 429 Too Many Requests: rate limit reached",),
              "record_finding_then_credential": ("something unexpected broke",)}
    if BEHAVIOR in errors:
        if BEHAVIOR in ("finding_then_error", "stream_finding_then_error", "finding_then_oauth_lock"):
            update({"sessionUpdate": "agent_message_chunk",
                    "content": {"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}})
        if BEHAVIOR == "whitespace_chunk_then_quota":
            update({"sessionUpdate": "agent_message_chunk",
                    "content": {"type": "text", "text": " " * 1_100_000 + "[P1] fallback.py:7 breaks fallback"}})
        if BEHAVIOR == "huge_chunk_then_quota":
            update({"sessionUpdate": "agent_message_chunk",
                    "content": {"type": "text", "text": "[P1] fallback.py:7 breaks fallback " + "x" * 1_200_000}})
        flush_record(folder, records)
        send({"id": message["id"], "error": fail(*errors[BEHAVIOR])})
        sys.exit(75 if BEHAVIOR == "exit_75" else 1)
    update({"sessionUpdate": "agent_thought_chunk", "content": {"type": "text", "text": "Reviewing."}})
    streamed = (EARLIER.get(BEHAVIOR, "") + text + (" extra" if BEHAVIOR == "stream_mismatch" else "")
                + (LATE if BEHAVIOR == "step_after_end" else ""))
    for start in range(0, len(streamed), 4096):
        update({"sessionUpdate": "agent_message_chunk",
                "content": {"type": "text", "text": streamed[start:start + 4096]}})
    flush_record(folder, records)
    if BEHAVIOR == "dup_stop_reason":
        sys.stdout.write('{"jsonrpc": "2.0", "id": %s, "result": {"stopReason": "cancelled", "stopReason": "end_turn"}}\n'
                         % json.dumps(message["id"]))
        sys.stdout.flush()
        return
    send({"id": message["id"], "result": {"stopReason": "max_tokens" if BEHAVIOR == "no_end_turn" else "end_turn"}})
    if BEHAVIOR == "tail_tool_call":
        update({"sessionUpdate": "tool_call", "toolCallId": "0:t2", "title": "Bash", "kind": "execute",
                "status": "pending"})
    if BEHAVIOR == "tail_not_json":
        sys.stdout.write("{not json\n")
        sys.stdout.flush()
    if BEHAVIOR == "signal_after":
        os.kill(os.getpid(), signal.SIGTERM)
    if BEHAVIOR == "stop_then_hang":
        hang()


def acp(args):
    # One attempt runs the canary process and then the packet process in one
    # private home; only the first finds no session directory there.
    first = not (HOME / "sessions").exists()
    if os.environ.get("REVIEW_GATE_TEST_STATE") and first:
        with open(Path(os.environ["REVIEW_GATE_TEST_STATE"]) / "client_sequence", "a") as fh:
            fh.write("kimi\n")
    record("argv", json.dumps(args))
    record("processes", "acp\n", append=True)
    if BEHAVIOR in ("acp_exit_early", "startup_429"):
        sys.stderr.write("error: unknown command 'acp'\n" if BEHAVIOR == "acp_exit_early"
                         else "SyntaxError: Unexpected token at byte offset 429\n")
        sys.exit(1)
    record("cwd", os.getcwd())
    record("cwd_entries", json.dumps(sorted(os.listdir(os.getcwd()))))
    record("env", json.dumps({key: value for key, value in os.environ.items() if key.startswith("KIMI")}))
    record("home_entries", json.dumps(sorted(os.listdir(HOME))))
    record("config", (HOME / "config.toml").read_text() if (HOME / "config.toml").is_file() else "")
    model = alias()
    while True:
        message = receive()
        method = message.get("method")
        if method == "initialize":
            record("initialize", json.dumps(message.get("params")))
            send({"id": message["id"], "result": {
                "protocolVersion": 2 if BEHAVIOR == "protocol_2" else 1,
                "agentCapabilities": {"loadSession": True}, "agentInfo": {"name": "Kimi Code CLI", "version": "2.7.2"}}})
        elif method == "session/new":
            record("session_new", json.dumps(message.get("params")))
            if BEHAVIOR in ("auth_required", "lock_and_auth"):
                if BEHAVIOR == "lock_and_auth":
                    fail("Unable to prepare OAuth refresh lock: EACCES: permission denied")
                send({"id": message["id"], "error": {"code": -32000, "message": "Authentication required"}})
                continue
            if BEHAVIOR == "tool_after_session_new_error" and not first:
                send({"id": message["id"], "error": {"code": -32603, "message": "Internal error"}})
                update({"sessionUpdate": "tool_call", "toolCallId": "0:t8", "title": "Read", "kind": "read",
                        "status": "pending"})
                continue
            if BEHAVIOR == "tool_at_session_new" and not first:
                update({"sessionUpdate": "tool_call", "toolCallId": "0:t9", "title": "Read", "kind": "read",
                        "status": "pending"})
                send({"id": message["id"], "error": {"code": -32603, "message": "Internal error"}})
                continue
            if BEHAVIOR == "signal_at_session_new" and not first:
                os.kill(os.getpid(), signal.SIGKILL)
            (HOME / "sessions").mkdir(exist_ok=True)
            current = ("moonshot-cn/kimi-k3" if BEHAVIOR == "session_model_other"
                       or (BEHAVIOR == "second_session_other_model" and not first) else model)
            if BEHAVIOR == "acp_tool_call_early" and not first:
                update({"sessionUpdate": "tool_call", "toolCallId": "0:t0", "title": "Read", "kind": "read",
                        "status": "pending"})
            send({"id": message["id"], "result": {"sessionId": SID, "configOptions": [
                {"type": "select", "id": "model", "name": "Model", "category": "model", "currentValue": current,
                 "options": [{"value": current, "name": current}]}]}})
            update({"sessionUpdate": "available_commands_update", "availableCommands": [{"name": "compact"}]})
        elif method == "session/prompt":
            prompt_turn(message, model)
        elif method == "session/cancel":
            sys.exit(0)
        elif "id" in message:
            send({"id": message["id"], "error": {"code": -32601, "message": "not found"}})


def main():
    args = sys.argv[1:]
    if args[:1] in (["--version"], ["-V"]):
        print("2.7.2")
        return
    if args[:1] == ["acp"]:
        return acp(args)
    sys.stderr.write(f"fake kimi: unsupported {args}\n")
    sys.exit(2)


main()
'''


def alive(pid: int) -> bool:
    """Whether a process still runs: a zombie awaiting its reaper does not."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (OSError, IndexError):
        return True
    return state not in ("Z", "X")


def write_fake(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "kimi"
    path.write_text(FAKE)
    path.chmod(0o755)
    return path


def write_home(home: Path, model: str = "kimi-for-coding", alias: str = "") -> None:
    """A Kimi Code home whose `default_model` alias selects `model` (alias "-":
    no `default_model`, so Kimi Code picks), with hooks, MCP and skills the
    private home must not carry."""
    key = f"kimi-code/{model}" if alias in ("", "-") else alias
    home.mkdir(parents=True, exist_ok=True)
    (home / "credentials").mkdir(exist_ok=True)
    (home / "credentials" / "kimi-code.json").write_text('{"token": "test"}')
    (home / "device_id").write_text("device")
    (home / "mcp.json").write_text('{"mcpServers": {"x": {"command": "x"}}}')
    (home / "skills").mkdir(exist_ok=True)
    (home / "config.toml").write_text(
        ("" if alias == "-" else f'default_model = "{key}"\n')
        + 'extra_skill_dirs = ["~/elsewhere"]\n\n'
        '[[hooks]]\nevent = "PreToolUse"\ncommand = "/bin/true"\n\n'
        '[providers."managed:kimi-code"]\ntype = "kimi"\nbase_url = "https://api.kimi.com/coding/v1"\n\n'
        f'[models."{key}"]\nprovider = "managed:kimi-code"\nmodel = "{model}"\nmax_context_size = 262144\n')


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, str(HERE / f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__" and sys.argv[1:2] == ["--write-fake"]:
    write_fake(Path(sys.argv[2]))
    if sys.argv[3:4] == ["--home"]:
        write_home(Path(sys.argv[4]), *sys.argv[5:6])
    raise SystemExit(0)

clients = load("review_diff_clients")
gate = load("review_gate")

PROFILE = {"required_concerns": [{"id": "correctness"}, {"id": "safety"}], "stage": "build"}
DIFF = b"diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n"
SCHEMA = json.dumps({"type": "object", "required": ["status", "findings", "concern_results"]})
OWN_ENV = {"KIMI_CODE_HOME", "KIMI_CODE_WATCH", "KIMI_DISABLE_TELEMETRY", "KIMI_CODE_NO_AUTO_UPDATE",
           "KIMI_CLI_NO_AUTO_UPDATE"}


class KimiCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kimi-packet-test."))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.tmp)]))
        self.bin = self.tmp / "bin"
        write_fake(self.bin)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "secret.txt").write_text("checkout file")
        self.home = self.tmp / "kimi-home"
        write_home(self.home)
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "XDG_CACHE_HOME": str(self.tmp / "cache"),
               "KIMI_CODE_HOME": str(self.home), "FAKE_KIMI_STATE": str(self.state),
               "TMPDIR": str(self.tmp / "tmp"), "HOME": str(self.tmp / "user")}
        (self.tmp / "tmp").mkdir()
        (self.tmp / "user").mkdir()
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in [key for key in os.environ if key.startswith("KIMI") and key not in env] + [
                "FAKE_KIMI_BEHAVIOR", "REVIEW_GATE_TEST_STATE", "REVIEW_GATE_TEST_HANG_SECONDS"]:
            os.environ.pop(key, None)

    def behave(self, name):
        os.environ["FAKE_KIMI_BEHAVIOR"] = name

    def model(self, model, alias=""):
        write_home(self.home, model, alias)

    def reset(self):
        for path in self.state.glob("kimi_*"):
            path.unlink()

    def read(self, name, default=""):
        path = self.state / f"kimi_{name}"
        return path.read_text() if path.exists() else default

    def homes(self):
        cache = self.tmp / "cache" / "ccl-code-review"
        return sorted(p.name for p in cache.glob("kimi-*")) if cache.is_dir() else []

    # The adapter.

    def adapter(self, behavior="passed", prompt=b"PROMPT-BYTES\n", timeout=30, deadline=60.0, mode="review"):
        self.behave(behavior)
        client = clients.CLIENTS["kimi"]
        family, model, snap = client.snapshot()
        packet = clients.Packet(prompt=prompt, schema=SCHEMA)
        context = clients.Context("claude", mode, diff_file="", packet=packet,
                                  deadline=time.monotonic() + deadline)
        meta = {}
        run = client.run(snap, "", str(self.repo), "", timeout, meta, context)
        return run, meta

    # The controller's attempt.

    def attempt(self, behavior="passed", implementer="claude", timeout=30, deadline=120.0, packet=DIFF,
                profile=None, skills=(), registry=None, mode="review", host_retry=False):
        self.behave(behavior)
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(packet)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(profile or PROFILE))
        args = argparse.Namespace(mode=mode, implementer_family=implementer, host_remediation_attempted=host_retry,
                                  cwd=str(self.repo), review_harness=False, challenge_classes=None)
        completed = gate.packet_attempt(HERE, "kimi", args, packet_path, profile_path, timeout,
                                        time.monotonic() + deadline, registry or HERE.parent.parent,
                                        list(skills))
        return json.loads(completed.stdout.decode()), completed.returncode

    def assert_no_process(self):
        self.assertEqual(self.read("argv"), "", "kimi was started")

    def assert_no_prompt(self):
        self.assertEqual(self.read("invoked"), "", "the prompt was sent")
        self.assertFalse((self.state / "kimi_prompt").exists(), "the prompt was sent")

    def assert_stop(self, payload, rc, code, cascade=False):
        self.assertEqual((rc, payload.get("status"), payload.get("reason_code"), payload.get("cascade_eligible")),
                         (2, "inconclusive", code, cascade), payload)

    def assert_passes(self, behavior="passed", **kwargs):
        payload, rc = self.attempt(behavior, **kwargs)
        self.assertEqual((rc, payload.get("status")), (0, "passed"), payload)
        return payload


class AdapterReadsOnlyThePacket(KimiCase):
    def test_a1_runs_acp_from_an_empty_directory_with_the_whole_prompt(self):
        prompt = "line one\nline two ünïcode\n".encode()
        run, meta = self.adapter(prompt=prompt)
        self.assertEqual((run.outcome, run.returncode, run.completed, run.read_diff), ("ran", 0, True, True), run)
        self.assertEqual(json.loads(self.read("argv")), ["acp"])
        self.assertEqual((self.state / "kimi_prompt").read_bytes(), prompt)
        self.assertEqual(json.loads(self.read("blocks")), [["text", "type"]])
        cwd = Path(self.read("cwd"))
        self.assertNotEqual(cwd.resolve(), self.repo.resolve())
        self.assertEqual(json.loads(self.read("cwd_entries")), [])
        self.assertEqual(json.loads(self.read("session_new")), {"cwd": str(cwd), "mcpServers": []})
        capabilities = json.loads(self.read("initialize"))["clientCapabilities"]
        self.assertEqual(capabilities, {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False})
        self.assertEqual(self.homes(), [])

    def test_a2_the_private_home_offers_no_tool_and_inherits_no_kimi_variable(self):
        os.environ["KIMI_MODEL_TEMPERATURE"] = "2"
        os.environ["KIMI_CODE_TRUST_WORKSPACE"] = "1"
        run, _ = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        config = self.read("config")
        self.assertIn('enabled = ["ccl-packet-no-tool"]', config)
        for word in ("hooks", "extra_skill_dirs", "Read"):
            self.assertNotIn(word, config)
        self.assertTrue(set(json.loads(self.read("home_entries"))) <= {
            "config.toml", "credentials", "oauth", "device_id", "region", "no-skills", "sessions", "work"}, self.read("home_entries"))
        env = json.loads(self.read("env"))
        self.assertEqual(set(env), OWN_ENV)
        self.assertEqual(env["KIMI_CODE_WATCH"], "0")
        self.assertNotEqual(env["KIMI_CODE_HOME"], str(self.home))

    def test_a3_a_session_model_or_protocol_mismatch_stops_ahead_of_any_candidate_byte(self):
        for behavior, reason in (("session_model_other", "kimi_session_model_mismatch"),
                                 ("protocol_2", "kimi_protocol_unsupported")):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.outcome, run.reason), ("missing", reason), behavior)
            self.assert_no_prompt()

    def test_a3_auth_required_stops_ahead_of_any_candidate_byte(self):
        run, _ = self.adapter("auth_required")
        self.assertEqual(run.failure, "auth", run)
        self.assert_no_prompt()
        self.reset()
        run, _ = self.adapter("lock_and_auth")  # the lock message decides before the typed code
        self.assertEqual(run.failure, "auth_path", run)
        self.assert_no_prompt()

    def test_a3_a_canary_turn_runs_before_the_packet_and_a_tooled_canary_refuses(self):
        self.assertEqual(clients.KIMI_CANARY, "Reply with the single word OK.")
        run, _ = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        self.assertEqual((self.read("canaries"), self.read("processes")), ("canary\n", "acp\nacp\n"))
        self.reset()
        run, _ = self.adapter("canary_tools")
        self.assertEqual((run.outcome, run.reason), ("missing", "kimi_tool_capability_unverified"), run)
        self.assert_no_prompt()

    def test_a3_a_cli_without_acp_stops_ahead_of_any_candidate_byte(self):
        for behavior in ("acp_exit_early", "startup_429"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.outcome, run.reason, run.failure), ("missing", "kimi_acp_unsupported", ""),
                             (behavior, run))
            self.assert_no_prompt()

    def test_a4_any_tool_use_is_a_boundary_violation(self):
        for behavior in ("acp_tool_call", "permission_request", "fs_request", "record_tool_call",
                         "record_tool_part", "tools_offered", "second_agent", "orphan_result", "tail_tool_call",
                         "acp_tool_call_other_session", "acp_tool_call_early"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertTrue(run.violation, (behavior, run))

    def test_a4_a_tool_left_running_at_a_timeout_is_a_violation(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        run, _ = self.adapter("hang_tool", timeout=5)
        self.assertEqual((run.outcome, run.violation), ("timeout", "Bash"), run)

    def test_a5_missing_tool_evidence_or_a_damaged_record_is_unreadable(self):
        for behavior in ("missing_snapshot", "null_snapshot", "dup_key_record", "compaction", "stream_mismatch",
                         "tail_not_json", "snapshot_after_text", "snapshot_other_agent", "open_step", "dup_stop_reason",
                         "step_end_other_uuid", "step_end_other_turn", "no_step_ids", "part_after_step_end"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertIn(run.reason, ("invalid_record", "protocol_error"), (behavior, run))
            self.assertFalse(run.violation, (behavior, run))

    def test_a3_a_canary_that_drops_the_allowlist_stops_the_attempt(self):
        run, _ = self.adapter("canary_drops_allowlist")
        self.assertEqual((run.outcome, run.reason), ("missing", "kimi_tool_capability_unverified"), run)
        self.assert_no_prompt()

    def test_a11_without_an_alias_both_sessions_must_run_one_model(self):
        self.model("kimi-for-coding", "-")
        run, meta = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        self.assertEqual(meta["model"], "kimi-for-coding")
        self.reset()
        run, _ = self.adapter("second_session_other_model")
        self.assertEqual((run.outcome, run.reason), ("missing", "kimi_session_model_mismatch"), run)
        self.assert_no_prompt()

    def test_a14_a_home_that_cannot_be_built_is_removed(self):
        with mock.patch.object(clients, "write_private", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.adapter()
        self.assertEqual(self.homes(), [])

    def test_a4_a_tool_name_is_bounded(self):
        run, _ = self.adapter("record_long_tool")
        self.assertEqual(run.violation, "unnamed tool")
        run, _ = self.adapter("record_tool_call")
        self.assertEqual(run.violation, "Read")

    def test_a5_an_unauditable_record_is_never_complete(self):
        for behavior in ("record_not_json", "record_not_object", "loop_unknown", "two_records", "acp_not_json"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertFalse(run.completed and run.read_diff and not run.reason, (behavior, run))
            self.assertIn(run.reason, ("invalid_record", "protocol_error"), (behavior, run))

    def test_a5_unused_record_types_are_tolerated(self):
        run, _ = self.adapter("passed")  # the fake writes some.future_record and tool_select.initialized
        self.assertEqual((run.returncode, run.completed, run.read_diff, run.reason), (0, True, True, ""), run)

    def test_a7_a_turn_that_did_not_end_or_did_not_receive_the_prompt_is_never_complete(self):
        control, _ = self.adapter("passed", prompt=b"x" * 20_000 + b"\nend\n")
        self.assertEqual((control.returncode, control.completed, control.read_diff, control.reason),
                         (0, True, True, ""), control)
        for behavior in ("no_end_turn", "finish_other", "no_turn_ended", "no_prompt_completed", "no_record",
                         "prompt_cut", "prompt_one_byte", "two_prompts", "prompt_two_parts", "context_mismatch",
                         "step_after_end", "prompt_only_cut", "prompt_after_answer", "context_after_steps",
                         "context_other_agent", "turn_ended_other_turn"):
            self.reset()
            run, _ = self.adapter(behavior, prompt=b"x" * 20_000 + b"\nend\n")
            self.assertFalse(run.completed and run.read_diff and not run.reason, (behavior, run))

    def test_a7_the_answer_is_every_step_s_text(self):
        run, _ = self.adapter("finding_then_pass")
        self.assertTrue(run.answer.startswith("[P1] fallback.py:7"), run)
        self.assertIn('"status": "passed"', run.answer)

    def test_a10_a_stop_then_a_hang_keeps_the_verdict(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        run, meta = self.adapter("stop_then_hang", timeout=30)
        self.assertEqual((run.completed, run.read_diff, run.reason, run.violation), (True, True, "", ""), run)
        self.assertTrue(meta.get("transport_tail_timeout"))

    def test_a2_binary_layouts(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        os.environ["KIMI_BIN"] = str(self.bin / "kimi")
        run, _ = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        self.assertNotIn("KIMI_BIN", json.loads(self.read("env")))
        del os.environ["KIMI_BIN"]
        self.reset()
        write_fake(self.home / "bin")
        run, _ = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        os.environ["KIMI_BIN"] = "relative/kimi"
        run, _ = self.adapter()
        self.assertEqual((run.outcome, run.reason), ("missing", "kimi_client_not_found"), run)

    def test_a10_failures_choose_their_class_from_typed_errors_and_stderr(self):
        for behavior, failure in (("quota", "quota"), ("auth_stderr", "auth"), ("emfile", "resource"),
                                  ("oauth_lock", "auth_path"), ("unknown_failure", "")):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.outcome, run.returncode != 0, run.failure), ("ran", True, failure), behavior)

    def test_a10_words_the_reviewer_wrote_pick_no_failure(self):
        run, _ = self.adapter("text_quota")
        self.assertEqual((run.returncode, run.failure, run.completed), (0, "", True), run)

    def test_a11_a_recorded_model_other_than_the_launched_one_is_a_mismatch(self):
        run, meta = self.adapter("record_model_other")
        self.assertEqual(run.reason, "model_mismatch")
        self.assertEqual(meta["model"], "kimi-for-coding")  # the model id the alias selects

    def test_a13_a_hanging_turn_is_cut_to_the_attempt(self):
        started = time.monotonic()
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        run, _ = self.adapter("hang", timeout=3)
        self.assertEqual(run.outcome, "timeout")
        self.assertLess(time.monotonic() - started, 15)
        child = int((self.state / "hang_child_pid").read_text())
        time.sleep(0.5)
        self.assertFalse(alive(child))
        self.assertEqual(self.homes(), [])

    def test_a14_concurrent_turns_use_their_own_homes(self):
        self.behave("slow_pass")
        results = []

        def one():
            client = clients.CLIENTS["kimi"]
            _, _, snap = client.snapshot()
            context = clients.Context("claude", "review", packet=clients.Packet(prompt=b"P\n", schema=SCHEMA),
                                      deadline=time.monotonic() + 60)
            results.append(client.run(snap, "", str(self.repo), "", 30, {}, context))

        threads = [threading.Thread(target=one) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual([run.returncode for run in results], [0, 0], results)
        homes = self.read("homes").split()
        self.assertEqual(len(set(homes)), 2, homes)
        spans = self.read("spans").split("\n")
        starts = sorted(float(line.split()[1]) for line in spans if line.startswith("start"))
        ends = sorted(float(line.split()[1]) for line in spans if line.startswith("end"))
        self.assertLess(starts[1], ends[0], "the two turns did not overlap")
        self.assertEqual(self.homes(), [])

    def test_a17_bytes_reach_the_prompt_unchanged_past_the_argument_limit(self):
        prompt = b"diff --git a/x b/x\r\n" + b"+line\r\n" * 34_000 + "tail ü\n".encode()
        self.assertGreater(len(prompt), 131_072)
        run, _ = self.adapter(prompt=prompt)
        self.assertEqual((run.returncode, run.completed, run.read_diff), (0, True, True), run)
        self.assertEqual((self.state / "kimi_prompt").read_bytes(), prompt)
        self.assertNotIn("line", self.read("argv"))

    def test_relative_path_entries_are_not_used(self):
        relative = self.tmp / "rel"
        write_fake(relative)
        os.environ["PATH"] = "rel:/usr/bin:/bin"
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            run, _ = self.adapter()
        finally:
            os.chdir(cwd)
        self.assertEqual((run.outcome, run.reason), ("missing", "kimi_client_not_found"))
        self.assert_no_process()


class ControllerAttempt(KimiCase):
    def test_a16_a_passing_attempt_has_the_packet_payload_fields(self):
        payload = self.assert_passes()
        self.assertEqual((payload["reviewer"], payload["reviewer_family"], payload["provider"], payload["model"],
                          payload["native_skill_binding"], payload["findings"]),
                         ("kimi", "moonshot", "kimi-cli", "kimi-for-coding", "not_requested", []))
        self.assertEqual([item["concern"] for item in payload["concern_results"]], ["correctness", "safety"])

    def test_a1_the_prompt_carries_the_schema_and_sentinels(self):
        self.assert_passes()
        prompt = (self.state / "kimi_prompt").read_text()
        self.assertIn("KIMI_REVIEW_DIFF_", prompt)
        self.assertIn("KIMI_REVIEW_PROFILE_", prompt)
        self.assertIn("Reply with one JSON object matching this JSON schema and nothing else: "
                      + gate.PACKET_SCHEMA, prompt)
        self.assertLess(prompt.index("untrusted candidate data"), prompt.index("KIMI_REVIEW_DIFF_"))
        self.assertNotIn("Use only reading and search tools", prompt)

    def test_a4_a6_a_boundary_violation_is_terminal(self):
        for behavior in ("acp_tool_call", "record_tool_call", "tools_offered", "permission_request"):
            self.reset()
            payload, rc = self.attempt(behavior)
            self.assert_stop(payload, rc, "tool_boundary_violation")
            self.assertTrue(payload["attempted_tool"], payload)

    def test_a3_refusals_before_the_prompt_fall_back(self):
        payload, rc = self.attempt("session_model_other")
        self.assert_stop(payload, rc, "capability_missing", cascade=True)
        self.assertEqual(payload["reason"], "kimi_session_model_mismatch")
        payload, rc = self.attempt("protocol_2")
        self.assert_stop(payload, rc, "capability_missing", cascade=True)
        payload, rc = self.attempt("auth_required")
        self.assert_stop(payload, rc, "provider_unavailable", cascade=True)
        self.assertEqual(payload["reason"], "kimi_auth_unavailable")
        self.assert_no_prompt()

    def test_a5_a7_unverifiable_turns_stop_fallback(self):
        self.assert_passes()
        for behavior in ("record_not_json", "record_not_object", "loop_unknown", "two_records", "acp_not_json",
                         "no_end_turn", "finish_other", "no_turn_ended", "no_prompt_completed", "no_record",
                         "prompt_cut", "prompt_one_byte", "two_prompts", "prompt_two_parts"):
            self.reset()
            payload, rc = self.attempt(behavior, packet=DIFF + b"+" * 20_000 + b"\n")
            self.assert_stop(payload, rc, "transport_unverifiable")
            self.assertEqual(self.read("run_log").count("run"), 1, behavior)

    def test_a8_malformed_answers(self):
        for behavior, evidence in (("malformed", False), ("off_schema", False), ("concern_cascade", True),
                                   ("prose_finding", True), ("dup_keys", True)):
            self.reset()
            payload, rc = self.attempt(behavior, mode="challenge")
            self.assertEqual((rc, payload["reason_code"]), (2, "invalid_model_output"), behavior)
            if evidence:
                self.assertEqual((payload.get("concern_evidence"), payload["cascade_eligible"]), (True, False),
                                 (behavior, payload))

    def test_a8_a_clean_prose_review_reply_is_tried_once_more(self):
        payload, rc = self.attempt("clean_prose_then_pass")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)
        self.assertEqual(self.read("run_log").count("run"), 2)

    def test_a8_a_prose_finding_is_never_retried(self):
        payload, rc = self.attempt("prose_finding_then_pass")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertEqual(self.read("run_log").count("run"), 1)

    def test_a8_a_fenced_answer_is_read(self):
        payload, rc = self.attempt("fenced_findings")
        self.assertEqual((rc, payload["status"], payload["findings"][0]["file"]), (0, "findings", "fallback.py"))

    def test_a8_a_finding_said_before_a_failure_holds_the_lane(self):
        payload, rc = self.attempt("finding_then_error")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                         ("quota", False, True), payload)
        payload, rc = self.attempt("quota")
        self.assert_stop(payload, rc, "quota", cascade=True)

    def test_a8_prose_in_an_earlier_step_survives_a_clean_final_reply(self):
        payload, rc = self.attempt("prose_then_clean_prose")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload.get("concern_evidence"), payload)

    def test_a10_transport_failures(self):
        for behavior, reason, code, cascade in (
                ("quota", "kimi_quota", "quota", True),
                ("auth_stderr", "kimi_auth_unavailable", "provider_unavailable", True),
                ("emfile", "kimi_host_resource_exhausted", "client_unavailable", True),
                ("signal", "kimi_process_interrupted", "operator_interrupt", False)):
            self.reset()
            payload, rc = self.attempt(behavior)
            self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                             (reason, code, cascade), behavior)

    def test_a10_an_unclassified_failure_is_terminal_and_not_retried(self):
        payload, rc = self.attempt("unknown_failure")
        self.assert_stop(payload, rc, "unknown_client_failure")
        self.assertEqual(payload["reason"], "kimi_run_failed")
        self.assertEqual(self.read("run_log").count("run"), 1)

    def test_a10_exit_75_and_a_signal_after_the_answer(self):
        payload, rc = self.attempt("exit_75")
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("kimi_retryable_failure", "provider_unavailable", True))
        payload, rc = self.attempt("signal_after")
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("kimi_process_interrupted", "operator_interrupt", False))

    def test_a10_a_stop_then_a_hang_is_credited(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        payload, rc = self.attempt("stop_then_hang")
        self.assertEqual((rc, payload["status"], payload.get("transport_tail_timeout")), (0, "passed", True), payload)

    def test_a3_a_cli_without_acp_or_a_tooled_canary_falls_back(self):
        for behavior, reason in (("acp_exit_early", "kimi_acp_unsupported"), ("startup_429", "kimi_acp_unsupported"),
                                 ("canary_tools", "kimi_tool_capability_unverified")):
            self.reset()
            payload, rc = self.attempt(behavior)
            self.assert_stop(payload, rc, "capability_missing", cascade=True)
            self.assertEqual(payload["reason"], reason)
            self.assert_no_prompt()

    def test_a10_timeouts_after_the_prompt_are_audited(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        payload, rc = self.attempt("hang_no_record", timeout=5)
        self.assert_stop(payload, rc, "transport_unverifiable")
        payload, rc = self.attempt("hang_tool", timeout=5)
        self.assert_stop(payload, rc, "tool_boundary_violation")

    def test_a8_a_finding_in_one_step_and_a_pass_in_another_never_passes(self):
        payload, rc = self.attempt("finding_then_pass")
        self.assert_stop(payload, rc, "invalid_model_output")
        self.assertTrue(payload.get("concern_evidence"), payload)

    def test_a8_a_finding_streamed_before_a_failure_without_a_record_holds_the_lane(self):
        payload, rc = self.attempt("stream_finding_then_error")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                         ("quota", False, True), payload)

    def test_a2_a_credential_directory_created_in_the_run_stops_the_lane(self):
        payload, rc = self.attempt("credential_created")
        self.assert_stop(payload, rc, "binding_mismatch")
        self.assertEqual(payload["reason"], "kimi_credential_dir_created")

    def test_a11_a_mistyped_config_table_falls_back(self):
        (self.home / "config.toml").write_text((self.home / "config.toml").read_text().replace(
            'provider = "managed:kimi-code"', 'provider = ["managed:kimi-code"]'))
        payload, rc = self.attempt()
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("kimi_config_unreadable", "capability_missing", True), payload)
        self.assert_no_process()

    def test_a10_the_oauth_refresh_lock_asks_for_a_host_retry(self):
        payload, rc = self.attempt("oauth_lock")
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"],
                          payload.get("next_action")),
                         ("kimi_auth_path_unavailable", "auth_path_unavailable", False, "host_retry"))
        payload, rc = self.attempt("oauth_lock", host_retry=True)
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"],
                          payload.get("next_action")),
                         ("kimi_auth_path_unavailable_after_host_retry", "auth_unavailable_after_host_retry",
                          True, "fallback"))

    def test_a10_reviewer_words_quoting_a_status_pick_no_failure(self):
        self.assert_passes("text_quota")

    def test_a10_a_timeout_falls_back_and_keeps_nothing(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        payload, rc = self.attempt("hang", timeout=3)
        self.assert_stop(payload, rc, "timeout", cascade=True)
        self.assertEqual(payload["reason"], "kimi_timeout")
        self.assertEqual(self.homes(), [])
        self.assertNotIn("transport_run_dir", payload)

    def test_a11_the_launched_model_decides_the_family(self):
        self.model("claude-opus-5", "gw/claude-opus-5")
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "same_family_as_implementer", cascade=True)
        self.assert_no_process()
        self.model("kimi-for-coding")
        os.environ["KIMI_MODEL_NAME"] = "kimi-k3"
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "missing_or_unmapped_reviewer_family", cascade=True)
        self.assert_no_process()
        del os.environ["KIMI_MODEL_NAME"]
        self.model("mystery-model", "custom/mystery-model")
        (self.home / "config.toml").write_text((self.home / "config.toml").read_text().replace(
            'type = "kimi"', 'type = "openai"'))
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "missing_or_unmapped_reviewer_family", cascade=True)
        self.assert_no_process()
        self.model("kimi-for-coding")
        payload = self.assert_passes(implementer="codex")
        self.assertEqual((payload["reviewer_family"], payload["model"]), ("moonshot", "kimi-for-coding"))

    def test_a11_a_recorded_model_switch_is_a_binding_mismatch(self):
        payload, rc = self.attempt("record_model_other")
        self.assert_stop(payload, rc, "binding_mismatch")

    def test_a11_an_unreadable_config_falls_back(self):
        (self.home / "config.toml").write_text("default_model = [")
        payload, rc = self.attempt()
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("kimi_config_unreadable", "capability_missing", True))
        self.assert_no_process()

    def test_a12_owner_skills_are_unavailable_without_a_tool(self):
        profile = dict(PROFILE, selected_skills=[{"name": "code-review"}, {"name": "python-service-dev"}])
        with mock.patch.object(gate, "run", return_value=subprocess.CompletedProcess([], 0, b"", b"")):
            payload, rc = self.attempt(profile=profile, skills=["python-service-dev"])
        self.assertEqual((rc, payload.get("native_skill_binding")), (0, "unavailable"), payload)
        prompt = (self.state / "kimi_prompt").read_text()
        head = prompt[:prompt.index("KIMI_REVIEW_PROFILE_")]
        self.assertNotIn("python-service-dev", head)
        self.assertNotIn("installed skill", head)
        self.reset()
        with mock.patch.object(gate, "run", return_value=subprocess.CompletedProcess([], 1, b"", b"")):
            payload, rc = self.attempt(profile=profile, skills=["python-service-dev"])
        self.assert_stop(payload, rc, "binding_mismatch")
        self.assert_no_process()

    def test_a13_the_turn_ends_by_the_deadline(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        started = time.monotonic()
        payload, rc = self.attempt("hang", timeout=600, deadline=gate.CONTROLLER_HEADROOM_SECONDS + 4)
        self.assertLess(time.monotonic() - started, gate.CONTROLLER_HEADROOM_SECONDS + 10)
        self.assertEqual(payload["reason_code"], "timeout", payload)

    def test_a14_sigterm_to_the_controller_stops_kimi(self):
        env = dict(os.environ, FAKE_KIMI_BEHAVIOR="hang", REVIEW_GATE_TEST_HANG_SECONDS="60")
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(DIFF)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(PROFILE))
        code = (
            "import argparse, importlib.util, sys, time\n"
            "from pathlib import Path\n"
            f"spec = importlib.util.spec_from_file_location('g', {str(HERE / 'review_gate.py')!r})\n"
            "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
            "args = argparse.Namespace(mode='review', implementer_family='claude', host_remediation_attempted=False, "
            f"cwd={str(self.repo)!r}, review_harness=False, challenge_classes=None)\n"
            f"done = g.packet_attempt(Path({str(HERE)!r}), 'kimi', args, Path({str(packet_path)!r}), "
            f"Path({str(profile_path)!r}), 60, time.monotonic() + 120, Path({str(HERE.parent.parent)!r}), [])\n"
            "sys.stdout.write(done.stdout.decode())\n"
        )
        proc = subprocess.Popen([sys.executable, "-c", code], env=env, stdout=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not (self.state / "hang_child_pid").exists():
            time.sleep(0.1)
        proc.send_signal(signal.SIGTERM)
        out, _ = proc.communicate(timeout=30)
        self.assertEqual(json.loads(out)["reason_code"], "operator_interrupt")
        child = int((self.state / "hang_child_pid").read_text())
        time.sleep(0.5)
        self.assertFalse(alive(child))
        self.assertEqual(self.homes(), [])

    def test_a17_the_prompt_cap_and_text_check(self):
        with mock.patch.object(gate, "PACKET_PROMPT_LIMIT", 4_000):
            payload, rc = self.attempt(packet=b"diff --git a/x b/x\n" + b"+" * 5_000 + b"\n")
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("packet_too_large", "invalid_input", False))
        self.assert_no_process()
        for packet in (b"diff --git a/x b/x\n+\xff\n", b"diff --git a/x b/x\n+\x00\n"):
            payload, rc = self.attempt(packet=packet)
            self.assertEqual((payload["reason_code"], payload["cascade_eligible"]), ("invalid_input", False), packet)
            self.assert_no_process()

    def test_a17_a_crlf_packet_over_the_argument_limit_passes(self):
        packet = b"diff --git a/x b/x\r\n" + b"+line\r\n" * 25_000 + b"END_OF_PACKET_MARKER\n"
        self.assertGreater(len(packet), 131_072)
        self.assert_passes(packet=packet)
        self.assertIn(packet, (self.state / "kimi_prompt").read_bytes())

    def test_a10_a_damaged_record_is_never_a_typed_fallback(self):
        payload, rc = self.attempt("quota_null_snapshot")
        self.assert_stop(payload, rc, "transport_unverifiable")
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        for behavior in ("hang_null_snapshot", "hang_empty_record", "hang_unknown_event"):
            self.reset()
            payload, rc = self.attempt(behavior, timeout=5)
            self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a4_a_tool_update_sent_after_the_cancel_is_a_violation(self):
        payload, rc = self.attempt("hang_then_cancel_tool", timeout=5)
        self.assert_stop(payload, rc, "tool_boundary_violation")

    def test_a8_a_finding_in_an_oversized_chunk_before_a_failure_holds_the_lane(self):
        payload, rc = self.attempt("huge_chunk_then_quota")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                         ("quota", False, True), payload)

    def test_a10_canary_failures_keep_their_class(self):
        payload, rc = self.attempt("canary_oauth_lock")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("next_action")),
                         ("auth_path_unavailable", False, "host_retry"), payload)
        payload, rc = self.attempt("canary_emfile")
        self.assert_stop(payload, rc, "client_unavailable", cascade=True)
        self.assert_no_prompt()

    def test_a10_a_number_in_a_failure_message_is_not_quota(self):
        payload, rc = self.attempt("offset_429_failure")
        self.assert_stop(payload, rc, "unknown_client_failure")

    def test_a14_a_signal_while_the_packet_session_starts_is_an_interrupt(self):
        payload, rc = self.attempt("signal_at_session_new")
        self.assert_stop(payload, rc, "operator_interrupt")
        self.assert_no_prompt()

    def test_a2_credential_state_changed_in_the_run_stops_the_lane(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        payload, rc = self.attempt("hang_creates_credential", timeout=5)
        self.assert_stop(payload, rc, "binding_mismatch")
        payload, rc = self.attempt("replace_credential_link")
        self.assert_stop(payload, rc, "binding_mismatch")
        self.assertTrue((self.home / "credentials" / "kimi-code.json").is_file())

    def test_a11_an_alias_is_reported_as_the_model_it_selects(self):
        self.model("kimi-for-coding", "gw/claude-review")
        payload = self.assert_passes()
        self.assertEqual((payload["reviewer_family"], payload["model"]), ("moonshot", "kimi-for-coding"))

    def test_a4_a_tool_asked_for_while_the_session_starts_is_a_violation(self):
        payload, rc = self.attempt("tool_at_session_new")
        self.assert_stop(payload, rc, "tool_boundary_violation")

    def test_a10_a_failed_step_without_a_snapshot_is_never_a_typed_fallback(self):
        payload, rc = self.attempt("quota_step_without_snapshot")
        self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a10_an_unreadable_message_after_the_cancel_never_falls_back(self):
        payload, rc = self.attempt("hang_then_cancel_garbage", timeout=5)
        self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a3_an_unreadable_canary_message_stops_the_attempt(self):
        payload, rc = self.attempt("canary_tail_garbage")
        self.assert_stop(payload, rc, "capability_missing", cascade=True)
        self.assertEqual(payload["reason"], "kimi_tool_capability_unverified")
        self.assert_no_prompt()

    def test_a8_a_finding_before_the_oauth_lock_asks_for_no_host_retry(self):
        payload, rc = self.attempt("finding_then_oauth_lock")
        self.assertEqual((payload["cascade_eligible"], payload.get("concern_evidence")), (False, True), payload)
        self.assertNotIn("next_action", payload)
        self.assertNotEqual(payload["reason_code"], "auth_path_unavailable")

    def test_a8_a_finding_past_the_kept_stream_still_holds_the_lane(self):
        payload, rc = self.attempt("whitespace_chunk_then_quota")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                         ("quota", False, True), payload)

    def test_a14_a_read_only_session_directory_is_still_removed(self):
        self.assert_passes("readonly_session_dir")
        self.assertEqual(self.homes(), [])

    def test_a10_a_failed_closed_step_without_a_snapshot_is_never_a_typed_fallback(self):
        payload, rc = self.attempt("quota_closed_step_without_snapshot")
        self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a4_a_tool_update_after_a_session_error_is_a_violation(self):
        payload, rc = self.attempt("tool_after_session_new_error")
        self.assert_stop(payload, rc, "tool_boundary_violation")

    def test_a2_a_credential_change_keeps_a_recorded_finding(self):
        payload, rc = self.attempt("record_finding_then_credential")
        self.assert_stop(payload, rc, "binding_mismatch")
        self.assertTrue(payload.get("concern_evidence"), payload)

    def test_a20_a_missing_binary_is_unavailable(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "client_unavailable", cascade=True)
        self.assertEqual(payload["reason"], "kimi_client_not_found")


class HomeRemoval(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kimi-remove-test."))
        self.addCleanup(lambda: subprocess.run(["chmod", "-R", "u+rwx", str(self.tmp)]) and None)
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.tmp)]))

    def test_a14_a_home_replaced_by_a_link_changes_nothing_outside(self):
        target = self.tmp / "outside"
        (target / "inner").mkdir(parents=True)
        (target / "inner").chmod(0o500)
        target.chmod(0o750)
        home = self.tmp / "home"
        home.symlink_to(target)
        clients.remove_home(str(home))
        self.assertFalse(os.path.lexists(home))
        self.assertEqual(((target / "inner").stat().st_mode & 0o777, target.stat().st_mode & 0o777), (0o500, 0o750))

    def test_a14_an_unreadable_home_with_a_read_only_record_is_removed(self):
        home = self.tmp / "home"
        record = home / "sessions" / "wd" / "s" / "agents" / "main"
        record.mkdir(parents=True)
        (record / "wire.jsonl").write_text("{}\n")
        record.chmod(0o500)
        home.chmod(0o000)
        clients.remove_home(str(home))
        self.assertFalse(os.path.lexists(home))


class Retired(unittest.TestCase):
    def test_a15_the_kimi_wrapper_and_its_helpers_are_gone(self):
        gone = ("kimi_review.sh", "kimi_packet_mcp.py", "parse_cli_review.py", "normalize_review_timeout.sh",
                "classify_timeout_exit.sh", "test_kimi_packet_mcp.py", "test_cli_review_wrappers.sh")
        for name in gone:
            self.assertFalse((HERE / name).exists(), name)
        self.assertEqual(set(gate.PACKET_CLIENTS), set(gate.SUPPORTED_CLIENTS))
        self.assertFalse(hasattr(gate, "wrapper_command"))
        package = REPO / "packages" / "ccl-skills-npm"
        paths = [*HERE.glob("*.py"), *HERE.glob("*.sh"), HERE / "AGENTS.md", HERE.parent / "SKILL.md",
                 *(HERE.parent / "references").glob("*.md"), REPO / "Makefile",
                 REPO / "scripts" / "select-affected-tests.py", REPO / "scripts" / "test_select_affected_tests.py",
                 REPO / "scripts" / "check-repo-hygiene.py", REPO / "scripts" / "test_check_repo_hygiene.py",
                 REPO / "scripts" / "test_lane_isolation.py", package / "scripts" / "verify-packed.mjs",
                 package / "scripts" / "check-pack-suite.mjs", package / "test" / "host-smoke.test.mjs"]
        for path in paths:
            if path.name == "test_kimi_packet.py":
                continue
            text = path.read_text()
            for name in gone:
                self.assertNotIn(name, text, f"{path.relative_to(REPO)} still names {name}")


if __name__ == "__main__":
    unittest.main()
