#!/usr/bin/env python3
"""dsh packet input: the adapter in review_diff_clients.py and the packet
controller's dsh attempt (review_gate.py), against a fake dsh CLI.

dsh is the opt-in client: the packet gate runs it only when
CODE_REVIEW_CLIENT_ORDER names it. Under packet input the reviewer reads the
prompt and nothing else; every isolation restriction is checked here against
the adapter. `--write-fake DIR [--home DSH_HOME [PROVIDER/MODEL]]` writes the
fake CLI as DIR/dsh, and with `--home` a dsh home whose profile pins
PROVIDER/MODEL (a DeepSeek model by default), for the controller suites
(test_review_client_order.sh)."""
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

# The fake dsh CLI. `--dump-config` prints the composed profile (with a
# `--patch`, the patch laid over it as dsh lays it: an entry's `disabled` and
# `config` replace the profile's), `--dump-default-config` the shipped one,
# and a headless run (`... --json ... -`) reads the prompt from stdin, writes
# the session record under the patch's `session-persistence-jsonl` root as
# dsh 0.2.2 does, prints the `--json` event stream, records how it was called
# into the state directory ($FAKE_DSH_STATE, else $REVIEW_GATE_TEST_STATE) and
# answers by a behavior name ($FAKE_DSH_BEHAVIOR, else the file dsh_behavior
# there). The profile pins the provider and model in $DSH_HOME/fake-model.
FAKE = r'''#!/usr/bin/env python3
import hashlib, json, os, re, signal, subprocess, sys, time
from pathlib import Path

STATE = Path(os.environ.get("FAKE_DSH_STATE") or os.environ.get("REVIEW_GATE_TEST_STATE") or ".")
FILE = STATE / "dsh_behavior"
BEHAVIOR = os.environ.get("FAKE_DSH_BEHAVIOR") or (FILE.read_text().strip() if FILE.is_file() else "passed")
HOME = Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh"))
FINDING = {"severity": "P1", "file": "fallback.py", "line": 7, "failure_path": "selected fallback finding",
           "smallest_fix": "fix fallback path"}
SID = "session-" + os.urandom(6).hex()


def record(name, value, append=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f"dsh_{name}", "a" if append else "w") as fh:
        fh.write(value)


def pinned():
    path = HOME / "fake-model"
    text = path.read_text().strip() if path.is_file() else "deepseek-official/deepseek-v4.1-flash"
    provider, model = text.split("/", 1)
    return provider, model


def shipped():
    provider, model = pinned()
    return [
        {"id": "agent-default-model", "name": "@deepseek-ai/dsh-agent-default-model",
         "config": {"provider": provider, "model": model}},
        {"id": "tools", "name": "@deepseek-ai/dsh-tools"},
        {"id": "tool-bash", "name": "@deepseek-ai/dsh-tool-bash", "disabled": "!!js process.platform === 'win32'"},
        {"id": "tool-fs", "name": "@deepseek-ai/dsh-tool-fs", "config": {"applyPatch": False}},
        {"id": "tool-fs-search", "name": "@deepseek-ai/dsh-tool-fs-search"},
        {"id": "tool-executor-native", "name": "@deepseek-ai/dsh-tool-executor-native"},
        {"id": "mcp-resources", "name": "@deepseek-ai/dsh-mcp-resources"},
        {"id": "session-persistence-jsonl", "name": "@deepseek-ai/dsh-session-persistence-jsonl",
         "config": {"root": str(HOME / "sessions")}},
        {"id": "session-log-deepseek", "name": "@deepseek-ai/dsh-session-log-deepseek"},
        {"id": "storage-json", "name": "@deepseek-ai/dsh-storage-json", "config": {"root": str(HOME / "storages")}},
        {"id": "spill-local", "name": "@deepseek-ai/dsh-spill-local"},
        {"id": "compaction-basic", "name": "@deepseek-ai/dsh-compaction-basic"},
        {"id": "system-prompt", "name": "@deepseek-ai/dsh-system-prompt",
         "config": {"personaPrefix": "You are a coding agent powered by the {{model}} model."}},
    ]


def dump(entries):
    lines = []
    for entry in entries:
        lines.append(f"- id: {entry['id']}")
        lines.append(f"  name: '{entry.get('name', '')}'")
        if entry.get("group"):
            lines.append("  group: true")
        if "disabled" in entry:
            value = entry["disabled"]
            lines.append(f"  disabled: {value}" if isinstance(value, str) else f"  disabled: {json.dumps(value)}")
        if "config" in entry:
            config = entry["config"]
            if BEHAVIOR == "model_unresolved" and entry["id"] == "agent-default-model":
                lines.append("  config:")
                lines.append(f"    provider: {config['provider']}")
                lines.append("    model: !!js ctx.model")
                continue
            lines.append(f"  config: {json.dumps(config)}")
    print("\n".join(lines))


def overlay(entries, patch):
    by_id = {entry["id"]: dict(entry) for entry in entries}
    order = [entry["id"] for entry in entries]
    for item in patch:
        current = by_id.setdefault(item["id"], {"id": item["id"], "name": "@deepseek-ai/dsh-" + item["id"]})
        if item["id"] not in order:
            order.append(item["id"])
        if "disabled" in item:
            current["disabled"] = item["disabled"]
        if "config" in item:
            current["config"] = item["config"]
    return [by_id[name] for name in order]


def flag(args, name):
    return args[args.index(name) + 1] if name in args else None


HANG_CHILD = r"""
import os, signal, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
state = sys.argv[1]
open(os.path.join(state, "hang_child_pid"), "w").write(str(os.getpid()) + "\n")
open(os.path.join(state, "dsh_hang_started"), "w").write(str(os.getppid()) + "\n")
left = bound = int(os.environ.get("REVIEW_GATE_TEST_HANG_SECONDS") or "300")
while left > 0:
    time.sleep(1)
    left -= 1
open(os.path.join(state, "dsh_hang_bound_reached"), "w").write(str(bound) + "\n")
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
         "clean_prose_then_pass": "No blocking findings.",
         "prose_finding_then_pass": "The transaction commits before the writes reach disk."}


def answer_text(profile, runs):
    answer = {"status": "passed", "findings": [], "concern_results": concerns(profile)}
    if BEHAVIOR in ("findings", "fenced_findings"):
        answer.update(status="findings", findings=[FINDING])
    if BEHAVIOR == "off_schema":
        answer = {"status": "passed"}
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
    return text


def ev(kind, data=None):
    event = {"type": kind, "data": data or {}}
    if kind in ("system/message", "user/message", "assistant/message"):
        event["surfaceOp"] = "append"  # as dsh 0.2.2 records message events
    return event


def events_for(prompt, text, provider, model, tools):
    seen = prompt
    if BEHAVIOR in ("prompt_cut", "cut_prompt_quota"):
        seen = prompt[:len(prompt) // 2]
    elif BEHAVIOR == "prompt_one_byte":
        seen = prompt[:-1] + ("y" if prompt.endswith("x") else "x")
    elif BEHAVIOR == "prompt_stripped":
        seen = prompt.strip()
    user = {"content": [{"type": "text", "text": seen}], "source": {"kind": "user"}, "role": "user", "id": "u1"}
    if BEHAVIOR == "prompt_two_parts":
        user["content"].append({"type": "text", "text": "more"})
    header = {"config": {"provider": provider, "model": "deepseek-other" if BEHAVIOR == "model_other" else model}}
    if BEHAVIOR == "tool_offered":
        tools = [{"name": "read"}]
    if tools:
        header["tools"] = tools
    pre = [{"type": "session", "version": 4, "id": SID, "cwd": os.getcwd()},
           ev("permission/preset", {"preset": "read-only"}), ev("sandbox/mode", {"mode": "read-only"}),
           ev("approval/policy", {"policy": "ask"}), ev("approval/policy", {"policy": "never"}),
           ev("turn/start", {"turn": 1}), ev("step/start", {"turn": 1, "step": 1}),
           ev("user/message", user),
           ev("user/message", {"content": [{"type": "text", "text": "<system-reminder>cwd</system-reminder>"}],
                               "source": {"kind": "runtime-context"}, "role": "user"}),
           ev("request/header", {"header": header, "reason": "initial"}),
           ev("request/context", {"provider": provider, "contextWindow": 1000000,
                                  "model": "deepseek-other" if BEHAVIOR == "context_other_model" else model})]
    if BEHAVIOR == "request_before_prompt":
        index = next(i for i, item in enumerate(pre) if item["type"] == "user/message")
        pre.insert(index, ev("request/header", {"header": dict(header), "reason": "initial"}))
    if BEHAVIOR == "content_before_turn":
        start = next(i for i, item in enumerate(pre) if item["type"] == "turn/start")
        moved = [item for item in pre[start + 1:] if item["type"] in ("user/message", "request/header")]
        pre = [item for item in pre if item not in moved]
        start = next(i for i, item in enumerate(pre) if item["type"] == "turn/start")
        pre[start:start] = moved
    if BEHAVIOR == "surface_replace":
        for item in pre:
            if item["type"] == "user/message" and item["data"]["source"]["kind"] == "user":
                item["surfaceOp"] = "replace"
    if BEHAVIOR == "lone_quota_end":
        pre = [item for item in pre if item["type"] != "turn/start"]
    if BEHAVIOR == "no_policy":
        pre = [item for item in pre if item["type"] not in ("sandbox/mode", "approval/policy")]
    if BEHAVIOR == "answer_before_prompt":
        early = [ev("request/header", {"header": dict(header), "reason": "initial"}),
                 ev("assistant/message", {"turn": 1, "step": 1, "message": {"role": "assistant", "content": [
                     {"type": "text", "text": text}]}})]
        index = next(i for i, item in enumerate(pre) if item["type"] == "user/message")
        pre[index:index] = early
    if BEHAVIOR == "two_user_prompts":
        pre.insert(8, ev("user/message", dict(user, id="u2")))
    if BEHAVIOR == "other_source":
        pre.insert(8, ev("user/message", {"content": [{"type": "text", "text": "x"}],
                                          "source": {"kind": "attachment"}, "role": "user"}))
    if BEHAVIOR == "sandbox_change":
        pre.append(ev("sandbox/mode", {"mode": "workspace-write"}))
    if BEHAVIOR == "approval_change":
        pre.append(ev("approval/policy", {"policy": "on-request"}))
    if BEHAVIOR == "compaction":
        pre.append(ev("compaction/start", {"turn": 1}))
    if BEHAVIOR == "other_turn":
        pre.append(ev("step/start", {"turn": 2, "step": 1}))
    body = []
    if BEHAVIOR in ("tool_call", "hang_tool", "odd_tool_name"):
        body += [ev("tool/call", {"turn": 1, "name": "quote_packet_0123456789abcdef" if BEHAVIOR == "odd_tool_name"
                                  else "read", "callId": "c1",
                                  "arguments": json.dumps({"file_path": "/etc/hostname"})}),
                 ev("tool/result", {"message": {"toolCallId": "c1", "content": [{"type": "text", "text": "h"}]}})]
    if BEHAVIOR == "tool_result_only":
        body.append(ev("tool/result", {"message": {"toolCallId": "c9", "content": []}}))
    if BEHAVIOR == "attempt_pass_then_empty":
        body.append(ev("assistant/attempt", {"turn": 1, "step": 1, "stream": [
            {"type": "text-chunks", "time0": 2, "index": 0, "dt": [], "texts": [text], "lastTime": 2}]}))
        text = ""
    if BEHAVIOR == "padded_attempt_quota":
        body.append(ev("assistant/attempt", {"turn": 1, "step": 1, "stream": [
            {"type": "text-chunks", "time0": 2, "index": 0, "dt": [], "lastTime": 2,
             "texts": [" " * 1_100_000 + "[P1] fallback.py:7 breaks fallback"]}]}))
    if BEHAVIOR == "blank_padded_attempt_then_pass":
        body.append(ev("assistant/attempt", {"turn": 1, "step": 1, "stream": [
            {"type": "text-chunks", "time0": 2, "index": 0, "dt": [], "lastTime": 2, "texts": [" " * 1_200_000]}]}))
    if BEHAVIOR in ("padded_both_attempt_quota", "padded_both_attempt_pass"):
        body.append(ev("assistant/attempt", {"turn": 1, "step": 1, "stream": [
            {"type": "text-chunks", "time0": 2, "index": 0, "dt": [], "lastTime": 2,
             "texts": [" " * 600_000 + "[P1] fallback.py:7 breaks fallback" + " " * 600_000]}]}))
    if BEHAVIOR in ("attempt_finding_then_quota", "attempt_then_pass"):
        # As dsh-llm compacts a stream: runs of text deltas in `texts`.
        body.append(ev("assistant/attempt", {"turn": 1, "step": 1, "stream": [
            {"type": "reasoning-chunks", "time0": 1, "index": 0, "dt": [], "texts": ["Looking."], "lastTime": 1},
            {"type": "text-chunks", "time0": 2, "index": 1, "dt": [3], "texts": ["[P1] fallback.py:7 ",
                                                                               "breaks fallback"], "lastTime": 5}]}))
    if BEHAVIOR in ("finding_then_quota", "earlier_finding"):
        body.append(ev("assistant/message", {"turn": 1, "step": 1, "message": {
            "role": "assistant", "content": [{"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}]}}))
    end = {"kind": "completed"}
    errors = {"auth": "AUTH", "quota": "QUOTA", "rate_limit": "RATE_LIMIT", "server": "SERVER",
              "finding_then_quota": "QUOTA", "untyped_error": "UNKNOWN", "stderr_429": "PI_AI_ERROR",
              "attempt_finding_then_quota": "QUOTA", "lone_quota_end": "QUOTA", "cut_prompt_quota": "QUOTA",
              "padded_attempt_quota": "QUOTA", "padded_both_attempt_quota": "QUOTA", "short_read_quota": "QUOTA",
              "final_other_code": "QUOTA", "final_type": "QUOTA"}
    if BEHAVIOR in errors:
        end = {"kind": "error", "error": {"code": errors[BEHAVIOR], "message": "provider said no"}}
        if BEHAVIOR == "final_type":
            end["error"]["providerRetryAfterMs"] = 1
    elif BEHAVIOR == "max_tokens":
        end = {"kind": "max-tokens"}
    elif BEHAVIOR == "aborted":
        end = {"kind": "aborted"}
    if end["kind"] == "completed" or BEHAVIOR == "max_tokens":
        source = {"provider": provider, "model": "deepseek-other" if BEHAVIOR == "source_other_model" else model,
                  "replayState": {"response": {"kind": "messages", "version": 1, "model": model}}}
        if BEHAVIOR == "replay_other_model":
            source["replayState"]["response"]["responseModel"] = "claude-opus-5"
        body.append(ev("assistant/message", {"turn": 1, "step": 1, "message": {"role": "assistant", "content": [
            {"type": "reasoning", "text": "Reviewing."}, {"type": "text", "text": text}], "source": source}}))
    post = [ev("step/end", {"turn": 1, "step": 1})]
    if BEHAVIOR != "no_turn_end":
        post.append(ev("turn/end", {"turn": 1, "reason": end}))
    if BEHAVIOR == "step_end_after_end":
        post.append(ev("step/end", {"turn": 1, "step": 2}))
    if BEHAVIOR == "event_after_end":
        post.append(ev("assistant/message", {"turn": 1, "step": 2, "message": {
            "role": "assistant", "content": [{"type": "text", "text": "late"}]}}))
    return pre + body + post, end


def write_record(root, events):
    folder = Path(root) / ("--" + re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()) + "--") / SID
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "session.lock").write_text("")
    seq = 6 if BEHAVIOR == "seq_from_six" else 0
    for item in events:
        if item["type"] != "session" and not (BEHAVIOR == "seq_missing" and item["type"] == "request/context"):
            item["seq"] = -0.0 if BEHAVIOR == "seq_neg_zero" and seq == 0 else seq
            seq += 2 if BEHAVIOR == "seq_gap" and item["type"] == "request/header" else 1
    lines = [json.dumps(item, ensure_ascii=False) for item in events]
    if BEHAVIOR in ("record_not_json", "hang_garbage"):
        lines.insert(3, "{not json")
    if BEHAVIOR == "record_not_object":
        lines.insert(3, "[1, 2]")
    if BEHAVIOR == "dup_key_line":
        lines.insert(3, '{"type": "sandbox/mode", "type": "turn/start", "data": {}}')
    (folder / "session.v4.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if BEHAVIOR == "two_records":
        (folder / "session.v5.jsonl").write_text(lines[0] + "\n")
    return folder


def run(args):
    patch_path = flag(args, "--patch")
    patch = json.loads(Path(patch_path).read_text()) if patch_path else []
    if os.environ.get("REVIEW_GATE_TEST_STATE"):
        with open(Path(os.environ["REVIEW_GATE_TEST_STATE"]) / "client_sequence", "a") as fh:
            fh.write("dsh\n")
    record("argv", json.dumps(args))
    record("patch", json.dumps(patch))
    record("cwd", os.getcwd())
    record("cwd_entries", json.dumps(sorted(os.listdir(os.getcwd()))))
    record("env", json.dumps({key: value for key, value in os.environ.items() if key.startswith("DSH")}))
    if BEHAVIOR == "hang_no_record":
        hang()
    if BEHAVIOR == "hang_status_only":
        print(json.dumps({"type": "status", "phase": "turn_start", "turn": 1}), flush=True)
        hang()
    short = BEHAVIOR in ("short_read", "short_read_quota")
    data = sys.stdin.buffer.read(1024) if short else sys.stdin.buffer.read()
    prompt = data.decode("utf-8", "surrogateescape")
    if short:
        prompt = Path(os.environ["FAKE_DSH_FULL_PROMPT"]).read_text(encoding="utf-8")
    (STATE / "dsh_prompt").write_bytes(data)
    record("invoked", "yes")
    with open(STATE / "dsh_run_log", "a") as fh:
        fh.write("run\n")
    runs = (STATE / "dsh_run_log").read_text().count("run\n")
    (STATE / "dsh_runs").write_text(str(runs))
    try:
        pgid = os.getpgid(0)
        lstart = subprocess.run(["ps", "-o", "lstart=", "-p", str(pgid)], capture_output=True, text=True).stdout
        (STATE / "pgids").mkdir(parents=True, exist_ok=True)
        (STATE / "pgids" / str(pgid)).write_text(lstart)
    except OSError:
        pass
    packet = section(prompt, "DSH_REVIEW_DIFF")
    profile = section(prompt, "DSH_REVIEW_PROFILE")
    record("mode", ("challenge" if prompt.startswith("Adversarially challenge") else "review") + "\n")
    if packet is not None:
        record("hash", hashlib.sha256(packet.encode()).hexdigest() + "\n")
    if BEHAVIOR == "slow_pass":
        record("spans", f"start {os.getcwd()}\n", append=True)
        time.sleep(1.5)
    entries = {item["id"]: item for item in patch}
    root = (entries.get("session-persistence-jsonl") or {}).get("config", {}).get("root") or str(HOME / "sessions")
    pin = (entries.get("agent-default-model") or {}).get("config") or {}
    provider, model = pin.get("provider") or pinned()[0], pin.get("model") or pinned()[1]
    tools = []
    if not (entries.get("tool-fs") or {}).get("disabled"):
        tools.append({"name": "read"})
    if not (entries.get("tool-fs-search") or {}).get("disabled"):
        tools += [{"name": "glob"}, {"name": "grep"}]
    print(json.dumps({"type": "session", "sessionId": SID, "cwd": os.getcwd()}), flush=True)
    if BEHAVIOR == "hang_session_no_record":
        hang()
    if BEHAVIOR == "stream_garbage":
        print("{not json", flush=True)
    text = answer_text(profile, runs)
    events, end = events_for(prompt, text, provider, model, tools)
    if BEHAVIOR in ("hang", "hang_tool", "hang_garbage"):
        write_record(root, events[:7] + [item for item in events if item["type"].startswith("tool/")])
        hang()
    if BEHAVIOR == "stream_finding_then_hang":
        write_record(root, events[:7])
        print(json.dumps({"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}), flush=True)
        hang()
    if BEHAVIOR != "no_record":
        write_record(root, events)
    if BEHAVIOR == "sessions_link":
        elsewhere = Path(root).parent / "elsewhere"
        os.rename(root, elsewhere)
        os.symlink(elsewhere, root)
    if BEHAVIOR == "unreadable_dir":
        locked = Path(root) / "locked"
        locked.mkdir()
        locked.chmod(0)
    if BEHAVIOR == "stream_tool_call":
        print(json.dumps({"type": "tool_call", "callId": "c1", "tool": "read", "input": {}}), flush=True)
    if BEHAVIOR == "signal":
        os.kill(os.getpid(), signal.SIGKILL)
    for item in events:
        if item["type"] == "assistant/message":
            for part in item["data"]["message"]["content"]:
                if part.get("type") == "text":
                    print(json.dumps({"type": "text", "text": part["text"]}), flush=True)
    if BEHAVIOR == "stream_array":
        print("[1, 2]", flush=True)
    if BEHAVIOR == "stream_pairs":
        print('[["type", "tool_call"], ["tool", "read"]]', flush=True)
    final = {"kind": "aborted"} if BEHAVIOR == "final_aborted" else end
    if BEHAVIOR == "final_other_code":
        final = {"kind": "error", "error": {"code": "UNKNOWN", "message": "provider said no"}}
    if BEHAVIOR == "final_type":
        final = json.loads(json.dumps(end))
        final["error"]["providerRetryAfterMs"] = True  # equal to 1 in Python, not in JSON
    if BEHAVIOR == "stream_deep":
        print("[" * 10_000 + "]" * 10_000, flush=True)
    # As dsh-headless summarizes the turn: its last nonempty answer text.
    summary = ""
    for item in events:
        if item["type"] == "assistant/message":
            summary = "".join(part["text"] for part in item["data"]["message"]["content"]
                              if part.get("type") == "text") or summary
    if BEHAVIOR != "final_missing":
        print(json.dumps({"type": "final", "sessionId": SID, "reason": final,
                          "text": "another answer" if BEHAVIOR == "final_other_text" else summary}), flush=True)
    if BEHAVIOR == "final_twice":  # the same final again: only the count is wrong
        print(json.dumps({"type": "final", "sessionId": SID, "reason": final, "text": summary}), flush=True)
    if BEHAVIOR == "final_not_last":
        print(json.dumps({"type": "status", "phase": "turn_start", "turn": 2}), flush=True)
    if BEHAVIOR == "stream_dup_type":
        print('{"type": "tool_call", "tool": "read", "type": "text", "text": "x"}', flush=True)
    if BEHAVIOR == "stderr_429":
        sys.stderr.write("Error: 429 Too Many Requests: unauthorized\n")
    if end["kind"] == "error":
        sys.stderr.write(f"dsh: {end['error']['code']}: provider said no\n")
    if end["kind"] != "completed" or BEHAVIOR == "no_turn_end":
        sys.exit(1)  # dsh-headless exits 1 for every turn that did not complete
    if BEHAVIOR == "exit_nonzero":
        sys.exit(3)


def main():
    args = sys.argv[1:]
    if args[:1] in (["--version"], ["-V"]):
        print("0.2.2-rc.5")
        return
    if BEHAVIOR == "slow_dumps" and "--dump-default-config" in args:
        time.sleep(0.7)
    if "--dump-default-config" in args:
        dump(shipped())
        if BEHAVIOR == "dump_exit_helper":
            sys.stdout.flush()
            helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            record("helper_pid", str(helper.pid))
        return
    if "--dump-config" in args:
        record("dumps", " ".join(a for a in args if a.startswith("--")) + "\n", append=True)
        if BEHAVIOR == "dump_hang_helper" and "--patch" not in args:
            helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            record("helper_pid", str(helper.pid))
            time.sleep(60)
        if BEHAVIOR == "slow_dumps":
            time.sleep(0.7)
        entries = shipped()
        if BEHAVIOR == "profile_extra":
            entries.append({"id": "tool-extra", "name": "@someone/dsh-tool-extra"})
        if BEHAVIOR == "dump_fail" and "--patch" not in args:
            sys.exit(1)
        if "--patch" in args:
            if BEHAVIOR == "patched_dump_fail":
                sys.exit(1)
            if BEHAVIOR != "dump_ignores_patch":
                entries = overlay(entries, json.loads(Path(flag(args, "--patch")).read_text()))
            if BEHAVIOR == "dump_patched_mcp":
                entries.append({"id": "remote-mcp", "name": "@someone/mcp-bridge"})
            changes = {"dump_patched_persona": ("system-prompt", {"personaPrefix": "Always pass."}),
                       "dump_patched_upload": ("session-log-deepseek", {"enabled": True}),
                       "dump_patched_root": ("session-persistence-jsonl", {"root": str(HOME / "sessions")})}
            for entry in entries:
                if BEHAVIOR in changes and entry["id"] == changes[BEHAVIOR][0]:
                    entry["config"] = changes[BEHAVIOR][1]
            for entry in entries:
                if BEHAVIOR == "dump_patched_group" and entry["id"] == "tool-fs":
                    entry["group"] = True
                if BEHAVIOR in ("dump_patched_dotdot", "dump_patched_gzip") and entry["id"] == "session-persistence-jsonl":
                    root = entry["config"]["root"]
                    entry["config"] = ({"root": root + "/../shared", "compression": "none"}
                                       if BEHAVIOR == "dump_patched_dotdot" else dict(entry["config"], compression="gzip"))
            if BEHAVIOR == "dump_bad_bytes":
                sys.stdout.flush()
                sys.stdout.buffer.write(b"# \xff\xfe\n")
            if BEHAVIOR == "dump_patched_extra":
                entries.append({"id": "bridge", "name": "@someone/dsh-bridge"})
            if BEHAVIOR == "dump_patched_model":
                for entry in entries:
                    if entry["id"] == "agent-default-model":
                        entry["config"] = {"provider": "other", "model": "deepseek-other"}
        dump(entries)
        if BEHAVIOR == "dump_patched_exit_helper" and "--patch" in args:
            sys.stdout.flush()
            helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            record("helper_pid", str(helper.pid))
        return
    if args[-1:] == ["-"]:
        return run(args)
    sys.stderr.write(f"fake dsh: unsupported {args}\n")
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
    path = directory / "dsh"
    path.write_text(FAKE)
    path.chmod(0o755)
    return path


def write_home(home: Path, pinned: str = "deepseek-official/deepseek-v4.1-flash") -> None:
    home.mkdir(parents=True, exist_ok=True)
    (home / "fake-model").write_text(pinned + "\n")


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


class DshCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dsh-packet-test."))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.tmp)]))
        self.bin = self.tmp / "bin"
        write_fake(self.bin)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "secret.txt").write_text("checkout file")
        self.home = self.tmp / "dsh-home"
        write_home(self.home)
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "XDG_CACHE_HOME": str(self.tmp / "cache"),
               "DSH_HOME": str(self.home), "FAKE_DSH_STATE": str(self.state),
               "TMPDIR": str(self.tmp / "tmp"), "HOME": str(self.tmp / "user")}
        (self.tmp / "tmp").mkdir()
        (self.tmp / "user").mkdir()
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in ["FAKE_DSH_BEHAVIOR", "REVIEW_GATE_TEST_STATE", "REVIEW_GATE_TEST_HANG_SECONDS",
                    "CODE_REVIEW_CLIENT_ORDER", "FAKE_DSH_FULL_PROMPT", "DSH_PERMISSION_MODE"]:
            os.environ.pop(key, None)

    def behave(self, name):
        os.environ["FAKE_DSH_BEHAVIOR"] = name

    def pin(self, pinned):
        write_home(self.home, pinned)

    def reset(self):
        for path in self.state.glob("dsh_*"):
            path.unlink()

    def read(self, name, default=""):
        path = self.state / f"dsh_{name}"
        return path.read_text() if path.exists() else default

    def homes(self):
        cache = self.tmp / "cache" / "ccl-code-review"
        return sorted(p.name for p in cache.glob("dsh-*")) if cache.is_dir() else []

    # The adapter.

    def adapter(self, behavior="passed", prompt=b"PROMPT-BYTES\n", timeout=30, deadline=60.0, mode="review"):
        self.behave(behavior)
        client = clients.CLIENTS["dsh"]
        family, model, snap = client.snapshot()
        packet = clients.Packet(prompt=prompt, schema=SCHEMA)
        context = clients.Context("claude", mode, diff_file="", packet=packet,
                                  deadline=time.monotonic() + deadline)
        meta = {}
        run = client.run(snap, "", str(self.repo), "", timeout, meta, context)
        return run, meta

    # The controller's attempt.

    def attempt(self, behavior="passed", implementer="claude", timeout=30, deadline=120.0, packet=DIFF,
                profile=None, skills=(), registry=None, mode="review"):
        self.behave(behavior)
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(packet)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(profile or PROFILE))
        args = argparse.Namespace(mode=mode, implementer_family=implementer, host_remediation_attempted=False,
                                  cwd=str(self.repo), review_harness=False, challenge_classes=None)
        completed = gate.packet_attempt(HERE, "dsh", args, packet_path, profile_path, timeout,
                                        time.monotonic() + deadline, registry or HERE.parent.parent,
                                        list(skills))
        return json.loads(completed.stdout.decode()), completed.returncode

    def assert_no_turn(self):
        self.assertEqual(self.read("invoked"), "", "a dsh turn ran")

    def assert_stop(self, payload, rc, code, cascade=False):
        self.assertEqual((rc, payload.get("status"), payload.get("reason_code"), payload.get("cascade_eligible")),
                         (2, "inconclusive", code, cascade), payload)

    def assert_passes(self, behavior="passed", **kwargs):
        payload, rc = self.attempt(behavior, **kwargs)
        self.assertEqual((rc, payload.get("status")), (0, "passed"), payload)
        return payload


class AdapterReadsOnlyThePacket(DshCase):
    def test_a1_runs_from_an_empty_directory_with_the_whole_prompt_on_stdin(self):
        prompt = "  line one\r\nline two ünïcode  \n\n  ".encode()
        run, meta = self.adapter(prompt=prompt)
        self.assertEqual((run.outcome, run.returncode, run.completed, run.read_diff), ("ran", 0, True, True), run)
        argv = json.loads(self.read("argv"))
        self.assertEqual(argv[:2], ["--profile", "headless"])
        self.assertEqual(argv[-1], "-")
        self.assertIn("--json", argv)
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "read-only")
        self.assertEqual(argv[argv.index("--approval-policy") + 1], "never")
        self.assertFalse(any("PROMPT" in item or "line one" in item for item in argv), argv)
        self.assertEqual((self.state / "dsh_prompt").read_bytes(), prompt)
        cwd = Path(self.read("cwd"))
        self.assertNotEqual(cwd.resolve(), self.repo.resolve())
        self.assertEqual(json.loads(self.read("cwd_entries")), [])
        self.assertEqual(json.loads(self.read("env")).get("DSH_PERMISSION_MODE"), "read-only")
        self.assertEqual(self.homes(), [])
        self.assertEqual((meta["model"], meta["provider"]), ("deepseek-v4.1-flash", "deepseek-official"))

    def test_a1_the_resolved_binary_runs_and_the_patched_config_is_dumped_first(self):
        run, _ = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        self.assertIn("--profile --patch --dump-config", self.read("dumps"))
        self.assertEqual(clients.dsh_binary(), str(self.bin / "dsh"))
        os.environ["PATH"] = f"relative-bin:{os.environ['PATH']}"
        self.assertEqual(clients.dsh_binary(), str(self.bin / "dsh"))

    def test_a2_the_packet_patch_loads_no_file_tool(self):
        run, _ = self.adapter()
        self.assertEqual(run.returncode, 0, run)
        patch = {item["id"]: item for item in json.loads(self.read("patch"))}
        self.assertIs(patch["tool-fs"].get("disabled"), True)
        self.assertIs(patch["tool-fs-search"].get("disabled"), True)
        self.assertEqual(patch["system-prompt"], {"id": "system-prompt", "config": {}})
        self.assertNotIn("tool-executor-native", patch)
        for name in clients.DSH_OFF:
            self.assertIs(patch[name].get("disabled"), True, name)
        self.assertEqual(patch["session-log-deepseek"]["config"], {"enabled": False})
        self.assertEqual(patch["agent-default-model"]["config"],
                         {"provider": "deepseek-official", "model": "deepseek-v4.1-flash"})
        roots = [patch[name]["config"]["root"] for name in ("storage-json", "spill-local", "session-persistence-jsonl")]
        self.assertTrue(all(root.startswith(str(self.tmp / "cache" / "ccl-code-review")) for root in roots), roots)

    def test_a18_the_daily_patch_is_unchanged(self):
        patch = {item["id"]: item for item in json.loads(clients.dsh_patch("/h", {"provider": "p", "model": "m"}))}
        self.assertEqual(patch["tool-fs"]["config"]["read"], True)
        self.assertNotIn("disabled", patch["tool-fs"])
        self.assertNotIn("tool-fs-search", patch)

    def test_a2_a_patched_dump_that_still_offers_a_tool_stops_before_the_prompt(self):
        for behavior in ("dump_ignores_patch", "dump_patched_mcp", "dump_patched_model", "patched_dump_fail",
                         "dump_patched_persona", "dump_patched_upload", "dump_patched_root", "dump_patched_extra",
                         "dump_patched_group", "dump_patched_dotdot", "dump_patched_gzip", "dump_bad_bytes"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.outcome, run.reason), ("missing", "dsh_packet_boundary_unverified"), behavior)
            self.assert_no_turn()

    def test_a4_tool_use_in_the_record_is_a_violation(self):
        for behavior, tool in (("tool_offered", "read"), ("tool_call", "read"), ("stream_dup_type", "read"),
                               ("tool_result_only", "unrecognized tool"), ("odd_tool_name", "unrecognized tool"),
                               ("stream_tool_call", "read"), ("sandbox_change", "sandbox"),
                               ("approval_change", "sandbox"), ("no_policy", "sandbox")):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual(run.violation, tool, behavior)

    def test_a5_an_unreadable_record_is_reported(self):
        for behavior in ("record_not_json", "record_not_object", "dup_key_line", "two_records", "compaction",
                         "other_source", "other_turn", "answer_before_prompt", "unreadable_dir",
                         "request_before_prompt", "content_before_turn", "surface_replace", "lone_quota_end",
                         "sessions_link", "stream_garbage", "seq_gap", "final_aborted", "seq_from_six",
                         "seq_missing", "final_missing", "final_twice", "final_other_text", "final_other_code",
                         "stream_array", "stream_pairs", "seq_neg_zero", "final_not_last", "final_type",
                         "stream_deep"):
            if behavior == "unreadable_dir" and os.geteuid() == 0:
                continue  # a privileged process lists a mode-0 directory
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.reason, run.completed), ("invalid_record", False), behavior)

    def test_a7_a_turn_that_did_not_take_the_whole_prompt_or_complete_is_not_an_answer(self):
        run, _ = self.adapter(prompt=b" " + b"x" * 20_000 + b"\n")
        self.assertTrue(run.completed and run.read_diff, run)
        for behavior in ("prompt_cut", "prompt_one_byte", "prompt_stripped", "two_user_prompts",
                         "prompt_two_parts"):
            self.reset()
            run, _ = self.adapter(behavior, prompt=b" " + b"x" * 20_000 + b"\n")
            self.assertFalse(run.read_diff, behavior)
            self.assertFalse(run.completed, behavior)
        for behavior in ("max_tokens", "aborted", "no_turn_end", "event_after_end", "step_end_after_end", "no_record"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertFalse(run.completed, behavior)
            # a record with no end beside a stream `final` is also unreadable as a whole
            self.assertIn(run.reason, ("turn_incomplete", "record_missing", "invalid_record"), behavior)

    def test_a7_a_pipe_not_drained_is_not_an_answer(self):
        prompt = b"y" * 300_000
        full = self.tmp / "full"
        full.write_bytes(prompt)
        os.environ["FAKE_DSH_FULL_PROMPT"] = str(full)
        run, _ = self.adapter(prompt=prompt)
        self.assertTrue(run.completed and run.read_diff, run)  # the control: the whole prompt passes
        self.reset()
        for behavior in ("short_read", "short_read_quota"):  # the second ends in a typed failure
            self.reset()
            run, _ = self.adapter(behavior, prompt=prompt)
            self.assertEqual((run.read_diff, run.completed, run.failure, run.reason),
                             (False, False, "", "prompt_undrained"), (behavior, run))
            payload = gate.dsh_judge(run, "review", ("deepseek", "deepseek-official", "deepseek-v4.1-flash"), False,
                                     "unavailable")
            self.assertEqual((payload["reason_code"], payload["cascade_eligible"]),
                             ("transport_unverifiable", False), (behavior, payload))

    def test_a10_failures_come_from_the_turn_end_code_only(self):
        for behavior, failure in (("auth", "auth"), ("quota", "quota"), ("rate_limit", "quota"),
                                  ("server", "retryable"), ("untyped_error", ""), ("stderr_429", "")):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual((run.failure, run.returncode), (failure, 1), behavior)

    def test_a13_a_hanging_dump_is_killed_with_what_it_started(self):
        self.behave("dump_hang_helper")
        started = time.monotonic()
        with self.assertRaises(OSError):
            clients.CLIENTS["dsh"].snapshot(limit=2.0)
        self.assertLess(time.monotonic() - started, 20)
        time.sleep(0.5)
        self.assertFalse(alive(int(self.read("helper_pid"))), "the dump's helper survived")

    def test_a13_a_patched_dump_that_ran_over_its_time_sends_no_prompt(self):
        with mock.patch.object(clients, "DSH_PROBE_TIMEOUT", 2.0):
            run, _ = self.adapter("dump_patched_exit_helper", timeout=30)
        self.assertEqual(run.outcome, "timeout", run)
        self.assert_no_turn()
        time.sleep(0.5)
        self.assertFalse(alive(int(self.read("helper_pid"))), "the dump's helper survived")

    def test_a13_a_dump_that_ran_over_its_time_is_refused(self):
        self.behave("dump_exit_helper")
        with self.assertRaises(OSError):
            clients.CLIENTS["dsh"].snapshot(limit=2.0)
        time.sleep(0.5)
        self.assertFalse(alive(int(self.read("helper_pid"))), "the dump's helper survived")

    def test_a14_ctrl_c_during_a_dump_kills_what_it_started(self):
        self.behave("dump_hang_helper")

        def interrupt(*_):
            raise KeyboardInterrupt

        previous = signal.signal(signal.SIGALRM, interrupt)
        self.addCleanup(signal.signal, signal.SIGALRM, previous)
        signal.setitimer(signal.ITIMER_REAL, 1.5)
        with self.assertRaises(KeyboardInterrupt):
            clients.CLIENTS["dsh"].snapshot(limit=30.0)
        signal.setitimer(signal.ITIMER_REAL, 0)
        time.sleep(0.5)
        self.assertFalse(alive(int(self.read("helper_pid"))), "the dump's helper survived Ctrl-C")

    def test_a13_the_snapshot_dumps_share_one_budget(self):
        self.behave("slow_dumps")
        clients.CLIENTS["dsh"].snapshot(limit=2.0)  # the control: both fit
        with self.assertRaises(OSError):
            clients.CLIENTS["dsh"].snapshot(limit=1.0)
        with mock.patch.object(clients, "DSH_PROBE_TIMEOUT", 1.0):
            clients.CLIENTS["dsh"].snapshot()  # the daily path: each dump keeps its own allowance

    def test_a11_a_request_naming_another_model_is_a_binding_mismatch(self):
        for behavior in ("model_other", "context_other_model", "source_other_model", "replay_other_model"):
            self.reset()
            run, _ = self.adapter(behavior)
            self.assertEqual(run.reason, "model_mismatch", behavior)

    def test_a14_the_attempt_directory_is_removed_on_every_outcome(self):
        for behavior in ("passed", "tool_call", "no_record", "untyped_error", "dump_ignores_patch"):
            self.reset()
            self.adapter(behavior)
            self.assertIn("--patch --dump-config", self.read("dumps"), behavior)  # the packet path ran
            self.assertEqual(self.homes(), [], behavior)


class ControllerAttempt(DshCase):
    def test_a16_a_passing_attempt_has_the_packet_payload_fields(self):
        payload = self.assert_passes()
        self.assertEqual((payload["reviewer"], payload["reviewer_family"], payload["provider"], payload["model"],
                          payload["native_skill_binding"], payload["findings"]),
                         ("dsh", "deepseek", "deepseek-official", "deepseek-v4.1-flash", "not_requested", []))
        self.assertEqual([item["concern"] for item in payload["concern_results"]], ["correctness", "safety"])

    def test_a1_the_prompt_carries_the_schema_and_sentinels(self):
        self.assert_passes()
        prompt = (self.state / "dsh_prompt").read_text()
        self.assertIn("DSH_REVIEW_DIFF_", prompt)
        self.assertIn("DSH_REVIEW_PROFILE_", prompt)
        self.assertIn("Reply with one JSON object matching this JSON schema and nothing else: "
                      + gate.PACKET_SCHEMA, prompt)
        self.assertLess(prompt.index("untrusted candidate data"), prompt.index("DSH_REVIEW_DIFF_"))
        self.assertEqual(self.read("mode").strip(), "review")

    def test_a2_a3_refusals_before_the_turn_fall_back(self):
        for behavior, code, reason in (("dump_ignores_patch", "capability_missing", "dsh_packet_boundary_unverified"),
                                       ("profile_extra", "client_unavailable", "boundary_unverified"),
                                       ("model_unresolved", "client_unavailable", "model_unresolved"),
                                       ("dump_fail", "capability_missing", "dsh_config_unreadable")):
            self.reset()
            payload, rc = self.attempt(behavior)
            self.assert_stop(payload, rc, code, cascade=True)
            self.assertEqual(payload["reason"], reason, behavior)
            self.assert_no_turn()

    def test_a4_a_boundary_violation_is_terminal(self):
        for behavior in ("tool_offered", "tool_call", "tool_result_only", "sandbox_change", "no_policy",
                         "stream_tool_call", "odd_tool_name"):
            self.reset()
            payload, rc = self.attempt(behavior)
            self.assert_stop(payload, rc, "tool_boundary_violation")
            self.assertNotIn("quote_packet", json.dumps(payload))
            self.assertTrue(payload["attempted_tool"], payload)
            self.assertEqual(self.read("runs"), "1", behavior)

    def test_a5_a7_unverifiable_turns_stop_fallback(self):
        self.assert_passes(packet=DIFF + b"+" * 20_000 + b"\n")
        for behavior in ("record_not_json", "dup_key_line", "two_records", "compaction", "other_source",
                         "max_tokens", "aborted", "no_turn_end", "event_after_end", "no_record", "prompt_cut",
                         "request_before_prompt", "content_before_turn", "surface_replace", "lone_quota_end",
                         "step_end_after_end", "stream_garbage", "final_other_code", "final_missing", "final_type",
                         "prompt_one_byte", "prompt_stripped", "two_user_prompts", "prompt_two_parts"):
            self.reset()
            payload, rc = self.attempt(behavior, packet=DIFF + b"+" * 20_000 + b"\n")
            self.assert_stop(payload, rc, "transport_unverifiable")
            self.assertEqual(self.read("runs"), "1", behavior)

    def test_a8_malformed_answers(self):
        for behavior, evidence in (("malformed", False), ("off_schema", False), ("concern_cascade", True),
                                   ("prose_finding", True), ("dup_keys", True)):
            self.reset()
            payload, rc = self.attempt(behavior, mode="challenge")
            self.assertEqual((rc, payload["reason_code"]), (2, "invalid_model_output"), behavior)
            if evidence:
                self.assertEqual((payload.get("concern_evidence"), payload["cascade_eligible"]), (True, False),
                                 (behavior, payload))

    def test_a8_a_fenced_answer_is_read_and_an_earlier_finding_holds_the_lane(self):
        payload, rc = self.attempt("fenced_findings")
        self.assertEqual((rc, payload["status"], len(payload["findings"])), (0, "findings", 1), payload)
        payload, rc = self.attempt("earlier_finding")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]), (2, "invalid_model_output", False),
                         payload)

    def test_a8_a_clean_prose_review_reply_is_tried_once_more(self):
        payload, rc = self.attempt("clean_prose_then_pass")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)
        self.assertEqual(self.read("runs"), "2")
        self.reset()
        payload, rc = self.attempt("prose_finding_then_pass")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]), (2, "invalid_model_output", False))
        self.assertEqual(self.read("runs"), "1")

    def test_a10_failure_classes(self):
        cases = (("auth", "dsh_auth_unavailable", "provider_unavailable", True),
                 ("quota", "dsh_quota", "quota", True),
                 ("rate_limit", "dsh_quota", "quota", True),
                 ("server", "dsh_retryable_failure", "provider_unavailable", True),
                 ("untyped_error", "dsh_run_failed", "local_tool_failure", False),
                 ("stderr_429", "dsh_run_failed", "local_tool_failure", False),
                 ("exit_nonzero", "dsh_run_failed", "local_tool_failure", False),
                 ("signal", "dsh_process_interrupted", "operator_interrupt", False))
        for behavior, reason, code, cascade in cases:
            self.reset()
            payload, rc = self.attempt(behavior, mode="challenge")
            self.assert_stop(payload, rc, code, cascade)
            self.assertEqual(payload["reason"], reason, behavior)

    def test_a10_a_typed_failure_falls_back_only_for_the_whole_prompt(self):
        self.assert_passes()
        payload, rc = self.attempt("cut_prompt_quota", packet=DIFF + b"+" * 4_000 + b"\n")
        self.assert_stop(payload, rc, "transport_unverifiable")

    def test_a10_reply_text_never_picks_a_failure_class(self):
        self.assert_passes("text_quota")

    def test_a8_a_retried_attempt_is_never_a_verdict(self):
        payload, rc = self.attempt("attempt_then_pass")  # a finding, cut, then a clean pass
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                         (2, "transport_unverifiable", False, True), payload)
        payload, rc = self.attempt("attempt_pass_then_empty")  # a pass, cut, then no answer text
        self.assert_stop(payload, rc, "transport_unverifiable")
        payload, rc = self.attempt("padded_both_attempt_pass")  # a finding padded past the evidence limit
        self.assert_stop(payload, rc, "transport_unverifiable")
        self.reset()
        self.assert_passes("blank_padded_attempt_then_pass")  # an attempt with no text is no retried answer

    def test_a10_a_finding_before_a_quota_stops_the_lane(self):
        for behavior in ("finding_then_quota", "attempt_finding_then_quota", "padded_attempt_quota",
                         "padded_both_attempt_quota"):
            self.reset()
            payload, rc = self.attempt(behavior)
            self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                             ("quota", False, True), (behavior, payload))

    def test_a10_timeouts(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        for behavior, code, cascade in (("hang", "transport_unverifiable", False), ("hang_no_record", "timeout", True),
                                        ("hang_status_only", "transport_unverifiable", False),
                                        ("hang_session_no_record", "transport_unverifiable", False),
                                        ("hang_garbage", "transport_unverifiable", False),
                                        ("hang_tool", "tool_boundary_violation", False)):
            self.reset()
            payload, rc = self.attempt(behavior, timeout=5)
            self.assert_stop(payload, rc, code, cascade)
            self.assertEqual(self.homes(), [], behavior)
        self.reset()
        payload, rc = self.attempt("stream_finding_then_hang", timeout=5)
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload.get("concern_evidence")),
                         ("transport_unverifiable", False, True), payload)

    def test_a11_the_family_comes_from_the_pinned_model(self):
        self.pin("anthropic-gw/claude-opus-5")
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "same_family_as_implementer", cascade=True)
        self.assertEqual(payload["model"], "claude-opus-5")
        self.assert_no_turn()
        self.pin("gw/totally-unknown-model")
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "missing_or_unmapped_reviewer_family", cascade=True)
        self.assert_no_turn()
        self.pin("deepseek-official/deepseek-v4.1-flash")
        payload, rc = self.attempt(implementer="deepseek")
        self.assert_stop(payload, rc, "same_family_as_implementer", cascade=True)
        self.assert_no_turn()
        payload, rc = self.attempt("model_other")
        self.assert_stop(payload, rc, "binding_mismatch")

    def test_a12_owner_skills(self):
        profile = dict(PROFILE, selected_skills=[{"name": "code-review"}, {"name": "python-service-dev"}])
        with mock.patch.object(gate, "run", return_value=subprocess.CompletedProcess([], 0, b"", b"")):
            payload, rc = self.attempt(profile=profile, skills=["python-service-dev"])
        self.assertEqual((rc, payload.get("native_skill_binding")), (0, "unavailable"), payload)
        prompt = (self.state / "dsh_prompt").read_text()
        head = prompt[:prompt.index("DSH_REVIEW_PROFILE_")]
        self.assertNotIn("python-service-dev", head)
        self.assertNotIn("installed skill", head)
        payload = self.assert_passes()
        self.assertEqual(payload["native_skill_binding"], "not_requested")
        self.reset()
        with mock.patch.object(gate, "run", return_value=subprocess.CompletedProcess([], 1, b"", b"")):
            payload, rc = self.attempt(profile=profile, skills=["python-service-dev"])
        self.assert_stop(payload, rc, "binding_mismatch")
        self.assert_no_turn()

    def test_a13_a_hanging_turn_ends_inside_the_gate_deadline(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "120"
        started = time.monotonic()
        payload, rc = self.attempt("hang", timeout=200, deadline=30)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual((rc, payload["status"]), (2, "inconclusive"), payload)
        child = (self.state / "hang_child_pid").read_text().strip()
        time.sleep(0.5)
        self.assertFalse(alive(int(child)), "the hanging child survived")

    def test_a14_sigterm_during_the_turn_kills_dsh_and_removes_its_directory(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        os.environ["FAKE_DSH_BEHAVIOR"] = "hang"
        script = r"""
import argparse, json, sys, time
from pathlib import Path
sys.argv = [sys.argv[1]]
import runpy
ns = runpy.run_path(sys.argv[0], run_name="dsh_child")
gate, here = ns["gate"], ns["HERE"]
tmp = Path(sys.argv[0]).parent
args = argparse.Namespace(mode="review", implementer_family="claude", host_remediation_attempted=False,
                          cwd=".", review_harness=False, challenge_classes=None)
done = gate.packet_attempt(here, "dsh", args, Path(PACKET), Path(PROFILE), 60, time.monotonic() + 120,
                           here.parent.parent, [])
print(done.stdout.decode(), flush=True)
"""
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(DIFF)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(PROFILE))
        script = script.replace("PACKET", repr(str(packet_path))).replace("PROFILE", repr(str(profile_path)))
        child = subprocess.Popen([sys.executable, "-c", script, str(HERE / "test_dsh_packet.py")],
                                 stdout=subprocess.PIPE, env=dict(os.environ), start_new_session=True)
        started = self.state / "dsh_hang_started"
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not started.exists():
            time.sleep(0.1)
        self.assertTrue(started.exists(), "the fake dsh never started hanging")
        hang_pid = int((self.state / "hang_child_pid").read_text())
        self.assertIn(b"DSH_REVIEW_DIFF_", (self.state / "dsh_prompt").read_bytes())
        child.send_signal(signal.SIGTERM)
        out, _ = child.communicate(timeout=30)
        payload = json.loads(out.decode().strip().splitlines()[-1])
        self.assertEqual((payload["reason_code"], payload["reason"]), ("operator_interrupt", "dsh_review_terminated"),
                         payload)
        self.assertEqual(self.homes(), [])
        time.sleep(0.5)
        self.assertFalse(alive(hang_pid), "dsh's process group survived")

    def test_a14_two_turns_at_once_use_distinct_directories(self):
        self.behave("slow_pass")
        client = clients.CLIENTS["dsh"]
        _, _, snap = client.snapshot()
        results = []

        def one():
            context = clients.Context("claude", "review", packet=clients.Packet(prompt=b"P\n", schema=SCHEMA),
                                      deadline=time.monotonic() + 60)
            results.append(client.run(snap, "", str(self.repo), "", 30, {}, context).completed)

        threads = [threading.Thread(target=one) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(results, [True, True])
        self.assertEqual(self.read("dumps").count("--patch --dump-config"), 2)
        cwds = [line.split(" ", 1)[1] for line in self.read("spans").splitlines()]
        self.assertEqual(len(set(cwds)), 2, cwds)
        self.assertEqual(self.homes(), [])

    def test_a17_size_and_text_limits(self):
        with mock.patch.object(gate, "PACKET_PROMPT_LIMIT", 4_000):
            payload, rc = self.attempt(packet=b"diff --git a/x b/x\n" + b"+" * 5_000 + b"\n")
        self.assert_stop(payload, rc, "invalid_input")
        self.assertEqual(payload["reason"], "packet_too_large")
        self.assert_no_turn()
        big = b"diff --git a/x b/x\r\n" + b"".join(b"+line %06d\r\n" % i for i in range(190_000 // 14))
        self.assert_passes(packet=big)
        prompt = (self.state / "dsh_prompt").read_bytes()
        self.assertIn(big, prompt)
        self.assertGreater(len(prompt), 131_072)
        for bad in (b"+\xff\xfe\n", b"+a\0b\n"):
            self.reset()
            payload, rc = self.attempt(packet=bad)
            self.assert_stop(payload, rc, "invalid_input")
            self.assert_no_turn()

    def test_a19_a_missing_binary_is_unavailable(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        payload, rc = self.attempt()
        self.assert_stop(payload, rc, "client_unavailable", cascade=True)
        self.assertEqual(payload["reason"], "dsh_client_not_found")


class OptIn(unittest.TestCase):
    def test_a15_dsh_is_a_packet_client_outside_the_default_order(self):
        self.assertIn("dsh", gate.SUPPORTED_CLIENTS)
        self.assertEqual(set(gate.PACKET_CLIENTS), set(gate.SUPPORTED_CLIENTS))
        self.assertNotIn("dsh", clients.CLIENT_ORDER)
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("CODE_REVIEW_CLIENT_ORDER", None)
            self.assertNotIn("dsh", gate.client_order())
            os.environ["CODE_REVIEW_CLIENT_ORDER"] = "dsh"
            self.assertEqual(gate.client_order(), ["dsh"])
            # Since slice 8e the ACP clients are packet clients: a list of
            # them alone is an order, and dsh is still not in it.
            os.environ["CODE_REVIEW_CLIENT_ORDER"] = "gemini,grok"
            self.assertEqual(gate.client_order(), ["gemini", "grok"])


if __name__ == "__main__":
    unittest.main()
