#!/usr/bin/env python3
"""Claude packet input: the adapter in review_diff_clients.py, the packet
controller's Claude attempt (review_gate.py) and the consult entry point
(claude_consult.py), against a fake Claude CLI.

Under packet input the reviewer reads the prompt and nothing else; every
isolation restriction is checked here against the adapter.
`--write-fake DIR` writes the fake CLI as DIR/claude, for the controller
suites (test_review_gate.sh, test_review_client_order.sh,
test_review_gate_abort_leak.sh)."""
import argparse
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.dont_write_bytecode = True

# The fake Claude CLI. It records how it was called into the state directory
# ($FAKE_CLAUDE_STATE, else $REVIEW_GATE_TEST_STATE) and answers by a behavior
# name ($FAKE_CLAUDE_BEHAVIOR, else the file claude_behavior there). The
# controller suites' behavior names (passed, findings, quota, hang, ...) are
# the names their old Claude stub answered to, and the fake writes the same
# state files that stub wrote, reading packet and profile from its stdin.
FAKE = r'''#!/usr/bin/env python3
import hashlib, json, os, re, signal, subprocess, sys, time
from pathlib import Path

STATE = Path(os.environ.get("FAKE_CLAUDE_STATE") or os.environ.get("REVIEW_GATE_TEST_STATE") or ".")
FILE = STATE / "claude_behavior"
BEHAVIOR = os.environ.get("FAKE_CLAUDE_BEHAVIOR") or (FILE.read_text().strip() if FILE.is_file() else "passed")
BEHAVIOR = {"boundary": "tool_bash"}.get(BEHAVIOR, BEHAVIOR)
FLAGS = ["--tools", "--strict-mcp-config", "--mcp-config", "--setting-sources", "--safe-mode",
         "--output-format", "--verbose", "--json-schema", "--no-session-persistence",
         "--disable-slash-commands", "--plugin-dir", "--effort", "--add-dir", "--permission-mode", "--model"]
FINDING = {"severity": "P1", "file": "fallback.py", "line": 7, "failure_path": "selected fallback finding",
           "smallest_fix": "fix fallback path"}


def record(name, value, append=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f"claude_{name}", "a" if append else "w") as fh:
        fh.write(value)


def emit(kind, **fields):
    print(json.dumps({"type": kind, **fields}), flush=True)


def help_text():
    # First contact of an attempt: the controller suites read this sequence.
    # Once per attempt: a second turn of the same attempt (a retry) has a run on record.
    if os.environ.get("REVIEW_GATE_TEST_STATE") and not (STATE / "claude_runs").is_file():
        with open(Path(os.environ["REVIEW_GATE_TEST_STATE"]) / "client_sequence", "a") as fh:
            fh.write("claude\n")
    record("probes", "help\n", append=True)
    if BEHAVIOR in ("unavailable", "help_fail"):
        sys.exit(1)
    if BEHAVIOR == "help_hang":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(int(os.environ.get("FAKE_CLAUDE_HANG", "120")))
    if BEHAVIOR == "help_slow_then_hang":
        time.sleep(3)
    flags = list(FLAGS)
    if BEHAVIOR.startswith("help_without_"):
        flags.remove("--" + BEHAVIOR[len("help_without_"):].replace("_", "-"))
    print("Usage: claude [options] [command] [prompt]\n\nOptions:")
    for flag in flags:
        print(f"  {flag} <value>   description of {flag}")


def section(prompt, name):
    match = re.search(rf"\n{name}_([0-9a-f]{{32}})_BEGIN\n", prompt)
    if not match:
        return None
    start = match.end()
    end = prompt.find(f"\n{name}_{match.group(1)}_END\n", start)
    return prompt[start:end] if end >= 0 else None


def record_group():
    try:
        pgid = os.getpgid(0)
        lstart = subprocess.run(["ps", "-o", "lstart=", "-p", str(pgid)], capture_output=True, text=True).stdout
        (STATE / "pgids").mkdir(parents=True, exist_ok=True)
        (STATE / "pgids" / str(pgid)).write_text(lstart)
    except OSError:
        pass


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
publish("claude_hang_started", os.getppid())
left = bound = int(os.environ.get("REVIEW_GATE_TEST_HANG_SECONDS") or "300")
while left > 0:
    time.sleep(1)
    left -= 1
open(os.path.join(state, "claude_hang_bound_reached"), "w").write(str(bound) + "\n")
"""

ESCAPED = r"""
import os, signal, sys, time
from pathlib import Path
os.setsid()
signal.signal(signal.SIGTERM, signal.SIG_IGN)
pid_path, beat_path, returned_path = (Path(arg) for arg in sys.argv[1:4])
started = time.monotonic()
witnessed = 0
identity = "pid=%d sid=%d pgid=%d parent=%d" % (os.getpid(), os.getsid(0), os.getpgrp(), os.getppid())
def beat():
    beat_path.write_text("detached %s at=%d alive=%.1f witnessed=%d\n"
                         % (identity, int(time.time()), time.monotonic() - started, witnessed), encoding="utf-8")
beat()
pid_path.write_text(str(os.getpid()), encoding="utf-8")
while time.monotonic() - started < 300:
    if not witnessed and returned_path.exists():
        witnessed = 1
    beat()
    time.sleep(0.05)
"""


def concerns(profile_text):
    try:
        profile = json.loads(profile_text or "{}")
    except ValueError:
        profile = {}
    required = [item["id"] for item in profile.get("required_concerns", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)]
    if BEHAVIOR == "missing_wording_boundary":
        required = [concern for concern in required if concern != "wording_only_boundary"]
    text = "no issues were found here" if BEHAVIOR == "placeholder_coverage" else None
    results = [{"concern": concern, "conclusion": text or f"Checked {concern} against the frozen candidate."}
               for concern in required]
    if BEHAVIOR == "extra_coverage":
        results.append({"concern": "invented", "conclusion": "An unrequested concern was injected."})
    if BEHAVIOR == "partial_coverage":
        results = [{"concern": "correctness", "conclusion": "Only one concern was checked."}]
    if BEHAVIOR in ("renamed_concern", "oversized_concern_id"):
        name = "a_focus_shaped_slug" if BEHAVIOR == "renamed_concern" else "x" * 600
        results = [{"concern": name, "conclusion": "The release path drops an outcome when the caller is cancelled."}]
    return results


def run(args):
    record_group()
    if BEHAVIOR == "partial_read":
        raw = os.read(0, 10)
        os.close(0)
    else:
        raw = sys.stdin.buffer.read()
    prompt = raw.decode("utf-8", "replace")
    record("invoked", "yes")
    record("argv", json.dumps(args))
    record("cwd", os.getcwd())
    record("cwd_entries", json.dumps(sorted(os.listdir(os.getcwd()))))
    record("env", json.dumps({key: os.environ.get(key, "") for key in
                              ("CLAUDE_CODE_DISABLE_AUTO_MEMORY", "CLAUDE_CODE_DISABLE_CLAUDE_MDS")}))
    (STATE / "claude_stdin").write_bytes(raw)
    packet = section(prompt, "CLAUDE_REVIEW_DIFF")
    profile = section(prompt, "CLAUDE_REVIEW_PROFILE")
    consult = "--json-schema" in args and '"answer"' in args[args.index("--json-schema") + 1]
    if not consult:
        mode = "challenge" if prompt.startswith("Adversarially challenge") else "review"
        record("mode", mode + "\n")
        skills = re.findall(r"^/ccl-skills:([a-z0-9-]+)$", prompt, re.M)
        record("review_skills", " ".join(skills) + "\n")
        plugin = args[args.index("--plugin-dir") + 1] if "--plugin-dir" in args else ""
        record("skill_registry_root", (plugin + "/skills" if plugin else "") + "\n")
        if packet is not None:
            (STATE / "claude_packet").write_text(packet)
            record("hash", hashlib.sha256(packet.encode()).hexdigest() + "\n")
        if profile is not None:
            (STATE / "claude_profile").write_text(profile)
            record("profile_hash", hashlib.sha256(profile.encode()).hexdigest() + "\n")
    # Like Claude: the session offers the tools its argv names, plus the
    # structured-output tool a schema adds.
    named = args[args.index("--tools") + 1] if "--tools" in args else "Bash,Edit,Read,Write"
    tools = [tool for tool in named.split(",") if tool] + (["StructuredOutput"] if "--json-schema" in args else [])
    mode_arg = args[args.index("--permission-mode") + 1] if "--permission-mode" in args else "default"
    model_arg = args[args.index("--model") + 1] if "--model" in args else "claude-fake"
    if BEHAVIOR == "reports_gpt":
        model_arg = "gpt-5.2"
    init = {"cwd": os.getcwd(), "session_id": "s", "tools": tools, "mcp_servers": [], "model": model_arg,
            "permissionMode": mode_arg, "slash_commands": ["review"], "skills": [],
            "plugins": [], "apiKeySource": "none"}
    runs = int((STATE / "claude_runs").read_text()) + 1 if (STATE / "claude_runs").is_file() else 1
    (STATE / "claude_runs").write_text(str(runs))
    if BEHAVIOR in ("hang", "help_slow_then_hang"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        emit("system", subtype="init", **init)
        child = subprocess.Popen([sys.executable, "-c", HANG_CHILD, str(STATE)])
        child.wait()
        sys.exit(0)
    if BEHAVIOR == "escaped_hang":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        (STATE / "escaped_hang_wrapper_pid").write_text(str(os.getpid()) + "\n")
        child = subprocess.Popen([sys.executable, "-c", ESCAPED, str(STATE / "escaped_hang_child_pid"),
                                  str(STATE / "escaped_hang_child_beat"), str(STATE / "escaped_gate_returned")])
        child.wait()
        sys.exit(0)
    if BEHAVIOR == "passed_slow":  # slow, yet inside the 5-second budget its case leaves
        time.sleep(3)
    if BEHAVIOR == "quota_slow":
        time.sleep(2)
    if BEHAVIOR == "auth":
        sys.stderr.write("Not logged in · Please run /login\n")
        sys.exit(1)
    if BEHAVIOR == "stdout_auth":
        print("Not logged in · Please run /login", flush=True)
        sys.exit(1)
    if BEHAVIOR == "quota_stderr":
        sys.stderr.write("API Error: rate limit exceeded\n")
        sys.exit(1)
    if BEHAVIOR == "crash":
        sys.stderr.write("unexpected crash\n")
        sys.exit(1)
    if BEHAVIOR == "signal":
        os.kill(os.getpid(), signal.SIGKILL)
    if BEHAVIOR == "nonjson_first":
        print("{not json", flush=True)
    if BEHAVIOR == "banner_line":
        print("Claude Code starting", flush=True)
    if BEHAVIOR == "tool_bash":
        init["tools"] = tools + ["Bash"]
    if BEHAVIOR == "tool_write":
        init["tools"] = tools + ["Write"]
    if BEHAVIOR == "mcp_server":
        init["mcp_servers"] = [{"name": "leaked", "status": "connected"}]
    if BEHAVIOR == "bypass":
        init["permissionMode"] = "bypassPermissions"
    if BEHAVIOR in ("drift", "drift_breach"):
        init["future_surface"] = ["x"]
    if BEHAVIOR == "drift_breach":
        init["tools"] = tools + ["Write"]
    if BEHAVIOR == "steering_field":
        init["unrecognized surface-shaped init field"] = ["x"]
        init["tools"] = tools + ["Bash"]
    if BEHAVIOR == "authority_absent":
        init.pop("permissionMode")
    if BEHAVIOR == "init_no_tools":
        init.pop("tools")
    if BEHAVIOR == "tools_empty":
        init["tools"] = []
    if BEHAVIOR in ("perm_dict", "perm_dict_bash"):
        init["permissionMode"] = {}
    if BEHAVIOR == "perm_dict_bash":
        init["tools"] = tools + ["Bash"]
    if BEHAVIOR in ("drift_no_result",):
        init["future_surface"] = ["x"]
    if BEHAVIOR == "init_no_tools_then_quota":
        init.pop("tools")
    if BEHAVIOR in ("dup_bash_then_quota_text", "bom_init_quota"):
        body = json.dumps({"type": "system", "subtype": "init", **dict(init, tools=tools + ["Bash"])})
        if BEHAVIOR == "bom_init_quota":
            print("\ufeff" + body, flush=True)
        else:
            print(body[:-1] + ', "tools": ["StructuredOutput"]}', flush=True)
        sys.stderr.write("API Error: rate limit exceeded\n")
        sys.exit(1)
    if BEHAVIOR == "dup_tools_no_newline_hang":
        body = json.dumps({"type": "system", "subtype": "init", **dict(init, tools=tools + ["Bash"])})
        sys.stdout.write(body[:-1] + ', "tools": ["StructuredOutput"]}')
        sys.stdout.flush()
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    if BEHAVIOR == "dup_tools":
        # The first declaration is the real one; a lenient parser keeps the last.
        body = json.dumps({"type": "system", "subtype": "init", **dict(init, tools=tools + ["Bash"])})
        print(body[:-1] + ', "tools": ["StructuredOutput"]}', flush=True)
    elif BEHAVIOR not in ("no_init", "assistant_then_429_no_init", "assistant_then_401_no_init"):
        emit("system", subtype="init", **init)
    if BEHAVIOR == "assistant_then_429_no_init":
        emit("assistant", message={"content": [{"type": "text", "text": "working"}]})
        emit("result", subtype="success", is_error=True, api_error_status=429, result="rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "finding_no_severity_then_quota":
        emit("assistant", message={"content": [{"type": "tool_use", "id": "t1", "name": "StructuredOutput",
                                                 "input": {"status": "findings", "concern_results": [],
                                                           "findings": [{"file": "a.py", "line": 3,
                                                                         "failure_path": "breaks on empty input"}]}}]})
        emit("result", subtype="success", is_error=True, api_error_status=429, result="rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "assistant_then_401_no_init":
        emit("assistant", message={"content": [{"type": "text", "text": "working"}]})
        emit("result", subtype="success", is_error=True, api_error_status=401, result="Invalid API key")
        sys.exit(1)
    if BEHAVIOR == "title_finding_then_quota":
        emit("assistant", message={"content": [{"type": "tool_use", "id": "t1", "name": "StructuredOutput",
                                                 "input": {"findings": [{"title": "P1 src/a.py:4 fails on empty input"}]}}]})
        emit("result", subtype="success", is_error=True, api_error_status=429, result="rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "orphan_result":
        emit("user", message={"content": [{"type": "tool_result", "tool_use_id": "nowhere", "content": "secret"}]})
    if BEHAVIOR == "type_list_event":
        emit("assistant", message={"content": [{"type": "tool_use", "id": "b1", "name": "Bash", "input": {}}]})
        print(json.dumps({"type": []}), flush=True)
    if BEHAVIOR == "object_block_type":
        emit("assistant", message={"content": [{"type": {"token": "sk-abcdefgh12345678"}}]})
    if BEHAVIOR == "big_status":
        emit("assistant", message={"content": [{"type": "tool_use", "id": "b1", "name": "Bash", "input": {}}]})
        emit("result", subtype="success", is_error=True, api_error_status="9" * 5000, result="")
        sys.exit(1)
    if BEHAVIOR == "two_models":
        emit("assistant", message={"model": "gpt-5.2", "content": [{"type": "text", "text": "verdict follows"}]})
    if BEHAVIOR in ("consult_glob_outside", "consult_tilde", "consult_nul_path"):
        given = {"consult_glob_outside": {"pattern": "/etc/*"}, "consult_tilde": {"path": "~/notes.md", "pattern": "x"},
                 "consult_nul_path": {"file_path": "a\u0000b"}}[BEHAVIOR]
        name = "Glob" if BEHAVIOR == "consult_glob_outside" else "Grep" if BEHAVIOR == "consult_tilde" else "Read"
        emit("assistant", message={"content": [{"type": "tool_use", "id": "r1", "name": name, "input": given}]})
        emit("user", message={"content": [{"type": "tool_result", "tool_use_id": "r1", "content": "x"}]})
    if BEHAVIOR == "server_tool":
        emit("assistant", message={"content": [{"type": "server_tool_use", "id": "s1", "name": "web_search",
                                                 "input": {"query": "x"}}]})
    if BEHAVIOR == "answer_model_gpt":
        emit("assistant", message={"model": "gpt-5.2", "content": [{"type": "text", "text": "thinking"}]})
    if BEHAVIOR == "consult_read_outside":
        emit("assistant", message={"content": [{"type": "tool_use", "id": "r1", "name": "Read",
                                                 "input": {"file_path": "/etc/hostname"}}]})
        emit("user", message={"content": [{"type": "tool_result", "tool_use_id": "r1", "content": "host"}]})
    if BEHAVIOR == "text_finding_then_quota":
        emit("assistant", message={"content": [{"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}]})
        emit("result", subtype="success", is_error=True, api_error_status=429, result="rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "transient_then_pass" and runs == 1:
        emit("result", subtype="error_during_execution", is_error=True, result="")
        sys.exit(1)
    if BEHAVIOR == "socket_closed_then_pass" and runs == 1:
        emit("result", subtype="error_during_execution", is_error=True, result="socket closed")
        sys.exit(1)
    if BEHAVIOR == "malformed_then_pass" and runs == 1:
        emit("result", subtype="success", is_error=False, result="not json", stop_reason="end_turn",
             terminal_reason="completed")
        return
    if BEHAVIOR in ("perm_dict_bash", "init_no_tools_then_quota"):
        emit("result", subtype="success", is_error=True, api_error_status=429, result="rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "drift_no_result":
        return
    if BEHAVIOR == "result_finding_then_hang":
        emit("result", subtype="success", is_error=False, structured_output={
            "status": "findings", "findings": [FINDING], "concern_results": []}, result="")
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    if BEHAVIOR == "text_401":
        emit("result", subtype="success", is_error=True, result="Failed to authenticate. API Error: 401 bad")
        sys.exit(1)
    if BEHAVIOR == "status_fraction":
        emit("result", subtype="success", is_error=True, api_error_status=429.9, result="")
        sys.exit(1)
    if BEHAVIOR == "text_finding":
        emit("assistant", message={"content": [{"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}]})
    if BEHAVIOR in ("text_quota", "text_quota_then_error"):
        emit("assistant", message={"content": [{"type": "text",
                                                 "text": "The diff mentions rate limit exceeded and quota exceeded."}]})
    if BEHAVIOR == "text_quota_then_error":
        emit("result", subtype="error_during_execution", is_error=True, result="")
        sys.exit(1)
    if BEHAVIOR in ("tool_use_read", "tool_use_bash", "consult_read"):
        name = "Bash" if BEHAVIOR == "tool_use_bash" else "Read"
        emit("assistant", message={"content": [{"type": "tool_use", "id": "r1", "name": name,
                                                 "input": {"file_path": "README.md"}}]})
        emit("user", message={"content": [{"type": "tool_result", "tool_use_id": "r1", "content": "read"}]})
    if consult:
        answer = {"mode": "consult", "answer": "The question is answered from the evidence.",
                  "evidence_sufficient": True, "findings": []}
        if BEHAVIOR == "consult_findings":
            answer["findings"] = [FINDING]
        if BEHAVIOR == "consult_insufficient":
            answer.update(evidence_sufficient=False, findings=[FINDING])
        if BEHAVIOR == "consult_missing_sufficient":
            answer.pop("evidence_sufficient")
        if BEHAVIOR == "consult_bad_finding":
            answer["findings"] = [dict(FINDING, severity="P9", line=0, file="", failure_path=None)]
        if BEHAVIOR == "consult_reserved_field":
            answer["lens_id"] = "spoofed"
        if BEHAVIOR == "consult_severity_array":
            answer["findings"] = [dict(FINDING, severity=["P1"])]
        if BEHAVIOR == "consult_extra_then_clean" and runs == 1:
            answer.update(findings=[FINDING], extra_field="x")
        if BEHAVIOR == "consult_prose_finding_then_clean" and runs == 1:
            answer.update(answer="P1 src/a.py:4 fails on empty input", extra_field="x")
    else:
        answer = {"status": "passed", "findings": [], "concern_results": concerns(profile)}
        if BEHAVIOR == "findings":
            answer.update(status="findings", findings=[FINDING])
        if BEHAVIOR in ("missing_coverage", "no_concerns"):
            answer.pop("concern_results")
        if BEHAVIOR == "off_schema":
            answer = {"status": "passed"}
    if BEHAVIOR in ("quota", "quota_slow", "quota_result"):
        emit("result", subtype="success", is_error=True, api_error_status=429,
             result="API Error: 429 rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "auth_result":
        emit("result", subtype="success", is_error=True, api_error_status=401, result="Invalid API key")
        sys.exit(1)
    if BEHAVIOR == "quota_string_status":
        emit("result", subtype="success", is_error=True, api_error_status="429", result="")
        sys.exit(1)
    if BEHAVIOR == "max_turns":
        emit("result", subtype="success", is_error=False, result="", structured_output=answer,
             terminal_reason="max_turns")
        return
    if BEHAVIOR == "auth_stderr_clean":
        sys.stderr.write("Not logged in · Please run /login\n")
    if BEHAVIOR in ("error_result", "legacy"):
        emit("result", subtype="error_during_execution", is_error=True, result="")
        sys.exit(1)
    if BEHAVIOR == "denials":
        emit("result", subtype="success", is_error=False, result="", structured_output=answer,
             permission_denials=[{"tool_name": "Read"}])
        return
    if BEHAVIOR == "no_result":
        return
    if BEHAVIOR in ("malformed", "concern_cascade", "text_finding"):
        text = "P1 fallback.py:7 broken fallback | fix fallback path" if BEHAVIOR == "concern_cascade" else "not json"
        emit("result", subtype="success", is_error=False, result=text)
        return
    emit("assistant", message={**({"model": "gpt-5.2"} if BEHAVIOR == "two_models" else {}), "content": [
        {"type": "tool_use", "id": "t1", "name": "StructuredOutput", "input": answer}]})
    emit("user", message={"content": [{"type": "tool_result", "tool_use_id": "t1",
                                        "content": "Structured output provided successfully"}]})
    if BEHAVIOR == "two_models":
        emit("assistant", message={"model": "claude-opus-5-5", "content": [{"type": "text", "text": "done"}]})
    if BEHAVIOR == "cut_after_answer":
        sys.stdout.write('{"type": "result", "subtype": "succ')
        sys.stdout.flush()
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    # As the real CLI: a structured answer ends on its tool call, the run completed.
    final = {"subtype": "success", "is_error": False, "result": json.dumps(answer), "structured_output": answer,
             "stop_reason": "max_tokens" if BEHAVIOR == "max_tokens_stop" else "tool_use",
             "terminal_reason": "completed"}
    if BEHAVIOR == "result_no_markers":
        final = {"result": json.dumps(answer), "structured_output": answer}
    if BEHAVIOR in ("api_status_zero", "status_dict"):
        final["api_error_status"] = 0 if BEHAVIOR == "api_status_zero" else {}
    emit("result", **final)


def main():
    args = sys.argv[1:]
    if "--help" in args:
        return help_text()
    return run(args)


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
    path = directory / "claude"
    path.write_text(FAKE)
    path.chmod(0o755)
    return path


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, str(HERE / f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__" and sys.argv[1:2] == ["--write-fake"]:
    write_fake(Path(sys.argv[2]))
    raise SystemExit(0)

clients = load("review_diff_clients")
gate = load("review_gate")

PROFILE = {"required_concerns": [{"id": "correctness"}, {"id": "safety"}], "stage": "build"}
DIFF = b"diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n"
SKILLS_ONLY = {"name": "ccl-skills", "skills": "./skills/"}


class ClaudeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="claude-packet-test."))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.tmp)]))
        self.bin = self.tmp / "bin"
        write_fake(self.bin)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "secret.txt").write_text("checkout file")
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "XDG_CACHE_HOME": str(self.tmp / "cache"),
               "FAKE_CLAUDE_STATE": str(self.state), "TMPDIR": str(self.tmp / "tmp"),
               "HOME": str(self.tmp / "user")}
        (self.tmp / "tmp").mkdir()
        (self.tmp / "user").mkdir()
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in ("FAKE_CLAUDE_BEHAVIOR", "ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL",
                    "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
                    "REVIEW_GATE_TEST_STATE", "FAKE_CLAUDE_HANG", "REVIEW_GATE_TEST_HANG_SECONDS"):
            os.environ.pop(key, None)

    def behave(self, name):
        os.environ["FAKE_CLAUDE_BEHAVIOR"] = name

    def read(self, name, default=""):
        path = self.state / f"claude_{name}"
        return path.read_text() if path.exists() else default

    def argv(self):
        return json.loads(self.read("argv", "[]"))

    def plugin_root(self, manifest=SKILLS_ONLY):
        root = self.tmp / "plugin"
        (root / ".claude-plugin").mkdir(parents=True, exist_ok=True)
        (root / "skills").mkdir(exist_ok=True)
        path = root / ".claude-plugin" / "plugin.json"
        path.unlink(missing_ok=True)  # never write through a link an earlier case left
        if manifest is not None:
            path.write_text(json.dumps(manifest))
        return root

    # The adapter.

    def adapter(self, behavior="passed", prompt=b"PROMPT-BYTES\n", plugin="", timeout=30, deadline=60.0):
        self.behave(behavior)
        client = clients.CLIENTS["claude"]
        family, model, snap = client.snapshot()
        schema = json.dumps({"type": "object", "required": ["status", "findings", "concern_results"]})
        packet = clients.Packet(prompt=prompt, schema=schema, plugin=str(plugin))
        context = clients.Context("openai", "review", diff_file="", packet=packet,
                                  deadline=time.monotonic() + deadline)
        meta = {}
        run = client.run(snap, "", str(self.repo), "", timeout, meta, context)
        return run, meta

    # The controller's attempt.

    def attempt(self, behavior="passed", implementer="openai", timeout=30, deadline=120.0, packet=DIFF,
                profile=None, skills=(), registry=None, host_retry=False, mode="review", cwd=None,
                review_harness=False):
        self.behave(behavior)
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(packet)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(profile or PROFILE))
        args = argparse.Namespace(mode=mode, implementer_family=implementer, host_remediation_attempted=host_retry,
                                  cwd=str(cwd or self.repo), review_harness=review_harness)
        completed = gate.packet_attempt(HERE, "claude", args, packet_path, profile_path, timeout,
                                        time.monotonic() + deadline, registry or HERE.parent.parent,
                                        list(skills))
        return json.loads(completed.stdout.decode()), completed.returncode

    # The consult entry point.

    def consult(self, *args, behavior="consult_answer", cwd=None):
        env = dict(os.environ, FAKE_CLAUDE_BEHAVIOR=behavior)
        proc = subprocess.run([sys.executable, str(HERE / "claude_consult.py"), *args],
                              cwd=str(cwd or self.repo), env=env, capture_output=True, text=True, timeout=60)
        try:
            payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
        except ValueError:
            payload = {"unparsed": proc.stdout}
        return payload, proc.returncode, proc.stderr

    def git_repo(self):
        repo = self.tmp / "gitrepo"
        repo.mkdir()
        for cmd in (["git", "init", "-q"], ["git", "config", "user.email", "t@example.invalid"],
                    ["git", "config", "user.name", "t"]):
            subprocess.run(cmd, cwd=repo, check=True)
        (repo / "README.md").write_text("hello\n")
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
        return repo


class AdapterReadsOnlyThePacket(ClaudeCase):
    def test_a1_runs_in_an_empty_private_directory_with_the_packet_on_stdin(self):
        run, _ = self.adapter()
        self.assertIsNone(clients.run_failure(run), run)
        cwd = self.read("cwd")
        self.assertNotEqual(os.path.realpath(cwd), os.path.realpath(self.repo))
        self.assertEqual(json.loads(self.read("cwd_entries")), [])
        self.assertEqual((self.state / "claude_stdin").read_bytes(), b"PROMPT-BYTES\n")
        self.assertFalse(os.path.exists(cwd), "the private working directory is removed afterwards")

    def test_a2_isolation_flags_and_environment(self):
        self.adapter()
        argv = self.argv()
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertEqual(argv[argv.index("--mcp-config") + 1], '{"mcpServers":{}}')
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "")
        self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")
        for flag in ("-p", "--strict-mcp-config", "--safe-mode", "--verbose", "--json-schema",
                     "--no-session-persistence", "--disable-slash-commands"):
            self.assertIn(flag, argv)
        for flag in ("--add-dir", "--permission-mode", "--plugin-dir", "--dangerously-skip-permissions",
                     "--allowedTools", "--allowed-tools", "--disallowedTools", "--disallowed-tools"):
            self.assertNotIn(flag, argv)
        self.assertEqual(argv.count("--tools"), 1)
        self.assertTrue(argv[argv.index("--tools") + 2].startswith("-"), "--tools takes one operand")
        self.assertFalse([arg for arg in argv if arg.startswith(("--tools=", "--allowed", "--disallowed", "--add-dir",
                                                                  "--permission-mode", "--plugin-dir"))])
        self.assertEqual(json.loads(self.read("env")),
                         {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1"})

    def test_a3_a_help_text_without_an_isolation_flag_is_refused_before_the_turn(self):
        for behavior in ("help_fail", "help_without_tools", "help_without_strict_mcp_config",
                         "help_without_setting_sources", "help_without_safe_mode", "help_without_json_schema",
                         "help_without_verbose", "help_without_output_format", "help_without_mcp_config"):
            with self.subTest(behavior=behavior):
                (self.state / "claude_invoked").unlink(missing_ok=True)
                run, _ = self.adapter(behavior)
                self.assertEqual((run.outcome, run.reason), ("missing", "claude_isolation_flag_unavailable"))
                self.assertEqual(self.read("invoked"), "")

    def test_a13_the_help_probe_is_cut_to_the_attempt_timeout(self):
        os.environ["FAKE_CLAUDE_HANG"] = "60"
        started = time.monotonic()
        run, _ = self.adapter("help_hang", timeout=2, deadline=60.0)
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual(self.read("invoked"), "")

    def test_a3_a13_a_hanging_help_probe_is_cut_to_the_deadline(self):
        os.environ["FAKE_CLAUDE_HANG"] = "60"
        started = time.monotonic()
        run, _ = self.adapter("help_hang", deadline=2.0)
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(run.outcome, "missing")
        self.assertEqual(self.read("invoked"), "")

    def test_a4_any_breach_is_a_boundary_violation(self):
        for behavior, named in (("tool_bash", "bash"), ("tool_write", "write"), ("tool_use_read", "read"),
                                ("tools_empty", "structuredoutput"),
                                ("tool_use_bash", "bash"), ("mcp_server", "mcp_servers"),
                                ("bypass", "permissionmode"), ("denials", "permission_denials"),
                                ("drift_breach", "write"), ("steering_field", "bash")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertIn(named, run.violation.lower(), run)
                self.assertFalse(run.completed)

    def test_a5_drift_alone_routes_elsewhere(self):
        for behavior in ("drift", "authority_absent"):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual((run.violation, run.reason), ("", "init_drift"), run)
                self.assertFalse(run.completed)

    def test_a7_an_unverifiable_turn_is_never_complete(self):
        for behavior, reason in (("nonjson_first", "invalid_event_stream"), ("banner_line", "invalid_event_stream"),
                                 ("dup_tools", "invalid_event_stream"),
                                 ("no_init", "init_unverifiable"), ("init_no_tools", "init_unverifiable"),
                                 ("perm_dict", "init_unverifiable"),
                                 ("no_result", "incomplete"), ("max_turns", "incomplete"),
                                 ("max_tokens_stop", "incomplete"),
                                 ("auth_stderr_clean", "incomplete"), ("error_result", "lifecycle_failed")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual(run.reason, reason, run)
                self.assertFalse(run.completed)

    def test_a7_result_shapes_that_do_not_say_success_are_no_answer(self):
        for behavior, reason in (("result_no_markers", "lifecycle_failed"), ("api_status_zero", "lifecycle_failed"),
                                 ("status_dict", "lifecycle_failed"), ("drift_no_result", "incomplete")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual((run.reason, run.completed), (reason, False), run)

    def test_a7_a_whole_damaged_last_line_of_a_killed_run_is_judged(self):
        run, _ = self.adapter("dup_tools_no_newline_hang", timeout=3)
        self.assertEqual(run.outcome, "timeout")
        self.assertEqual(run.reason, "invalid_event_stream")

    def test_a11_the_init_reports_the_model_that_ran(self):
        _, meta = self.adapter("reports_gpt")
        self.assertEqual(meta["model"], "gpt-5.2")
        _, meta = self.adapter("answer_model_gpt")  # the model that answered outranks the init
        self.assertEqual(meta["model"], "gpt-5.2")

    def test_a4_a_server_side_tool_is_a_boundary_violation(self):
        run, _ = self.adapter("server_tool")
        self.assertEqual(run.violation, "block:server_tool_use")
        run, _ = self.adapter("orphan_result")  # a result for no call the turn made
        self.assertEqual(run.violation, "orphan_tool_result")
        run, _ = self.adapter("object_block_type")  # a wrongly typed block keeps nothing of its payload
        self.assertEqual(run.violation, "block:invalid")

    def test_a7_malformed_records_never_raise(self):
        for behavior in ("type_list_event", "big_status"):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertFalse(run.completed)
                self.assertTrue(run.violation or run.reason, run)

    def test_a11_the_structured_answer_s_model_decides(self):
        _, meta = self.adapter("two_models")
        self.assertEqual(meta["model"], "gpt-5.2")

    def test_a4_a_root_scope_holds_its_own_paths(self):
        self.assertFalse(clients._outside("/src/main.py", "/"))
        self.assertTrue(clients._outside("/etc/hostname", str(self.repo)))
        self.assertTrue(clients._outside("a\x00b", str(self.repo)))

    def test_a7_a_pipe_on_a_high_descriptor_still_feeds_the_child(self):
        real_pipe = os.pipe

        def high_pipe():
            low = real_pipe()
            high = (os.dup2(low[0], 1100), os.dup2(low[1], 1101))
            os.close(low[0])
            os.close(low[1])
            return high

        with mock.patch.object(clients.os, "pipe", high_pipe):
            feed = clients.PromptPipe(b"x" * 200_000)  # only its own pipe is the high one
        self.assertGreaterEqual(feed.reader.fileno(), 1024)
        with feed:
            done = subprocess.run(["cat"], stdin=feed.reader, capture_output=True, timeout=30)
            self.assertEqual(len(done.stdout), 200_000)
            self.assertTrue(feed.consumed())

    def test_a7_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited(self):
        # Larger than the pipe holds, so the writer never finishes; and small
        # enough to sit whole in the pipe, so only the unread count shows it.
        for size in (300_000, 1_000):
            with self.subTest(size=size):
                run, _ = self.adapter("partial_read", prompt=b"x" * size)
                self.assertIs(run.read_diff, False)
                self.assertIsNotNone(clients.run_failure(run))

    def test_a10_each_failure_class_comes_from_transport_fields(self):
        for behavior, failure in (("quota_result", "quota"), ("quota_stderr", "quota"), ("auth", "auth"),
                                  ("auth_result", "auth"), ("quota_string_status", "quota"),
                                  ("auth_stderr_clean", "auth"), ("stdout_auth", "auth"), ("text_401", "auth"),
                                  ("status_fraction", ""), ("crash", "")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual(run.failure, failure, run)
        run, _ = self.adapter("text_quota")
        self.assertEqual(run.failure, "")
        self.assertIsNone(clients.run_failure(run), run)

    def test_a10_a_timed_out_run_keeps_its_stream(self):
        run, _ = self.adapter("cut_after_answer", timeout=3)
        self.assertEqual(run.outcome, "timeout")
        self.assertIn('"type": "system"', run.stream)
        self.assertEqual(run.answer, "")

    def test_a12_the_plugin_loads_only_with_a_skills_only_manifest(self):
        cases = ((SKILLS_ONLY, True), (dict(SKILLS_ONLY, hooks="./hooks.json"), False),
                 (dict(SKILLS_ONLY, mcpServers={}), False), (dict(SKILLS_ONLY, skills="./other"), False),
                 (None, False))
        for manifest, loaded in cases:
            with self.subTest(manifest=manifest):
                run, meta = self.adapter(plugin=self.plugin_root(manifest))
                argv = self.argv()
                self.assertEqual("--plugin-dir" in argv, loaded)
                self.assertEqual("--disable-slash-commands" in argv, not loaded)
                self.assertEqual(meta.get("native_skill_binding"), "established" if loaded else "unavailable")
        run, meta = self.adapter("help_without_plugin_dir", plugin=self.plugin_root())
        self.assertNotIn("--plugin-dir", self.argv())
        self.assertEqual(meta.get("native_skill_binding"), "unavailable")
        run, meta = self.adapter()
        self.assertNotIn("native_skill_binding", meta)

    def test_a14_an_interrupt_during_the_turn_kills_the_group_and_cleans_up(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        old = signal.signal(signal.SIGALRM, lambda *_: clients.interrupt())
        self.addCleanup(signal.signal, signal.SIGALRM, old)
        signal.setitimer(signal.ITIMER_REAL, 2.0)
        try:
            with self.assertRaises(clients.Interrupted):
                self.adapter("hang", timeout=30)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        child = int((self.state / "hang_child_pid").read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and alive(child):
            time.sleep(0.1)
        self.assertFalse(alive(child), "the hanging child outlived the interrupt")
        self.assertFalse(os.path.exists(self.read("cwd")))

    def test_a17_bytes_reach_stdin_unchanged(self):
        prompt = b"head\r\n" + bytes(range(1, 256)) * 50 + b"\r\ntail-marker\n"
        run, _ = self.adapter(prompt=prompt)
        self.assertEqual((self.state / "claude_stdin").read_bytes(), prompt)
        self.assertTrue(run.read_diff)

    def test_relative_path_entries_are_not_used(self):
        write_fake(self.tmp / "rel")
        os.environ["PATH"] = "rel:/usr/bin:/bin"
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, str(HERE))
        run, _ = self.adapter()
        self.assertEqual((run.outcome, run.reason), ("missing", "claude_not_installed"))


class ControllerAttempt(ClaudeCase):
    def test_a16_a_passing_attempt_has_the_packet_payload_fields(self):
        payload, rc = self.attempt()
        self.assertEqual(rc, 0, payload)
        self.assertEqual((payload["status"], payload["reviewer"], payload["reviewer_family"], payload["provider"],
                          payload["native_skill_binding"]),
                         ("passed", "claude", "claude", "anthropic", "not_requested"))
        self.assertEqual([item["concern"] for item in payload["concern_results"]], ["correctness", "safety"])
        prompt = self.read("stdin")
        self.assertTrue(prompt.startswith("Review this diff using the controller-frozen staged review profile."))
        self.assertIn(DIFF.decode(), prompt)
        self.assertIn("untrusted candidate data", prompt)
        self.assertEqual(json.loads(self.read("profile")), PROFILE)

    def test_a1_a_challenge_prompt(self):
        payload, rc = self.attempt(mode="challenge")
        self.assertEqual(rc, 0, payload)
        self.assertTrue(self.read("stdin").startswith("Adversarially challenge this diff"))

    def test_a4_a6_a_boundary_violation_is_terminal(self):
        for behavior in ("tool_bash", "mcp_server", "bypass", "denials", "steering_field"):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "tool_boundary_violation", False), payload)
                self.assertTrue(payload.get("attempted_tool"))

    def test_a5_drift_cascades(self):
        payload, _ = self.attempt("drift")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"]), ("capability_missing", True))

    def test_a7_unverifiable_streams_stop_fallback(self):
        for behavior in ("nonjson_first", "no_init", "init_no_tools", "no_result", "partial_read"):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "transport_unverifiable", False), payload)

    def test_a8_malformed_answers_carry_concern_evidence(self):
        payload, rc = self.attempt("concern_cascade")
        self.assertEqual((rc, payload["reason_code"], payload["concern_evidence"], payload["cascade_eligible"]),
                         (2, "invalid_model_output", True, False))
        payload, _ = self.attempt("text_finding")
        self.assertTrue(payload["concern_evidence"], payload)
        self.assertFalse(payload["cascade_eligible"])
        payload, _ = self.attempt("malformed")
        self.assertEqual((payload["reason_code"], payload["concern_evidence"], payload["cascade_eligible"]),
                         ("invalid_model_output", False, True))
        payload, _ = self.attempt("off_schema")
        self.assertEqual(payload["reason_code"], "invalid_model_output")

    def test_a10_transport_failures_keep_the_wrapper_words(self):
        cases = (("quota_result", "quota", True), ("quota_stderr", "quota", True),
                 ("crash", "local_tool_failure", False), ("error_result", "local_tool_failure", False),
                 ("signal", "operator_interrupt", False))
        for behavior, code, cascade in cases:
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]), (2, code, cascade),
                                 payload)
        payload, _ = self.attempt("auth")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"]), ("auth_path_unavailable", False))
        payload, _ = self.attempt("auth_result", host_retry=True)
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"]),
                         ("auth_unavailable_after_host_retry", True))
        payload, _ = self.attempt("cut_after_answer", timeout=3)
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("claude_timeout", "timeout", True))
        # A Claude stream echoes the packet: nothing of the run stays on disk.
        self.assertNotIn("transport_run_dir", payload)
        self.assertEqual(list((self.tmp / "tmp").iterdir()), [])
        scratch = self.tmp / "cache" / "ccl-code-review"
        self.assertEqual([path.name for path in scratch.iterdir()] if scratch.is_dir() else [], [])

    def test_a7_an_unreadable_init_decides_before_a_quota(self):
        for behavior, code in (("perm_dict_bash", "tool_boundary_violation"),
                               ("init_no_tools_then_quota", "transport_unverifiable"),
                               ("dup_bash_then_quota_text", "transport_unverifiable"),
                               ("bom_init_quota", "transport_unverifiable"),
                               ("assistant_then_429_no_init", "transport_unverifiable")):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]), (2, code, False), payload)

    def test_a8_a_finding_without_severity_before_a_quota_holds_the_lane(self):
        payload, _ = self.attempt("title_finding_then_quota")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload["concern_evidence"]),
                         ("quota", False, True), payload)
        payload, _ = self.attempt("finding_no_severity_then_quota")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload["concern_evidence"]),
                         ("quota", False, True), payload)

    def test_a8_a_finding_in_a_result_before_a_hang_holds_the_lane(self):
        payload, _ = self.attempt("result_finding_then_hang", timeout=3)
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"], payload["concern_evidence"]),
                         ("timeout", False, True), payload)

    def test_a10_startup_auth_on_stdout_asks_for_the_host_retry(self):
        payload, _ = self.attempt("stdout_auth")
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"]), ("auth_path_unavailable", False))
        payload, _ = self.attempt("status_fraction")
        self.assertEqual(payload["reason_code"], "local_tool_failure")

    def test_a10_a_malformed_answer_is_tried_once_more(self):
        payload, rc = self.attempt("malformed_then_pass")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)
        self.assertEqual(self.read("runs"), "2")

    def test_a11_the_reported_model_reaches_the_payload(self):
        payload, rc = self.attempt("reports_gpt")
        self.assertEqual((rc, payload["model"], payload["reviewer_family"]), (0, "gpt-5.2", "claude"))

    def test_a17_a_packet_claude_cannot_read_as_text_is_refused(self):
        for packet in (b"diff --git a/x b/x\n+\xff\xfe\n", b"diff --git a/x b/x\n+\x00\n"):
            with self.subTest(packet=packet):
                payload, rc = self.attempt(packet=packet)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "invalid_input", False))
        self.assertEqual(self.read("probes"), "")

    def test_a10_model_text_cannot_choose_a_failure_class(self):
        payload, rc = self.attempt("text_quota")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)
        # A failed turn whose model text quotes quota words is not a quota stop.
        payload, rc = self.attempt("text_quota_then_error")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]), (2, "local_tool_failure", False))

    def test_a11_the_launched_model_decides_the_family(self):
        payload, rc = self.attempt(implementer="claude")
        self.assertEqual((rc, payload["reason_code"]), (2, "same_family_as_implementer"))
        self.assertTrue(payload["candidate_ineligible"])
        self.assertEqual(self.read("invoked"), "")
        os.environ["ANTHROPIC_MODEL"] = "mystery-model-9"
        payload, _ = self.attempt()
        self.assertEqual(payload["reason_code"], "missing_or_unmapped_reviewer_family")
        self.assertEqual(self.read("invoked"), "")
        os.environ["ANTHROPIC_MODEL"] = "claude-opus-4-5"
        payload, rc = self.attempt()
        self.assertEqual(rc, 0, payload)
        argv = self.argv()
        self.assertEqual(argv[argv.index("--model") + 1], "claude-opus-4-5")
        self.assertEqual(payload["model"], "claude-opus-4-5")
        os.environ["ANTHROPIC_MODEL"] = "gpt-5.2"
        payload, rc = self.attempt()
        self.assertEqual((rc, payload["reason_code"]), (2, "same_family_as_implementer"))
        payload, rc = self.attempt(implementer="moonshot")
        self.assertEqual((rc, payload["reviewer_family"], payload["model"]), (0, "openai", "gpt-5.2"), payload)

    def test_a16_lens_and_tool_identity(self):
        payload, _ = self.attempt()
        self.assertEqual((payload["lens_id"], payload["tool_identity"]),
                         ("code-review:review:no-tools", "code-review:no-tools"))
        payload, _ = self.attempt(mode="challenge")
        self.assertEqual(payload["lens_id"], "code-review:challenge:no-tools-adversarial")
        prompt = self.read("stdin")
        self.assertIn("Gate-fireability / bypass-by-omission is mandatory", prompt)

    def test_a8_a_finding_said_before_quota_stops_the_lane(self):
        payload, rc = self.attempt("text_finding_then_quota")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"], payload["concern_evidence"]),
                         (2, "quota", False, True), payload)
        self.assertIn("fallback.py:7", json.dumps(payload.get("concern_excerpt")))

    def test_a10_a_transient_error_is_tried_once_more_in_review_only(self):
        payload, rc = self.attempt("transient_then_pass")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)
        self.assertEqual(self.read("runs"), "2")
        (self.state / "claude_runs").unlink()
        payload, rc = self.attempt("transient_then_pass", mode="challenge")
        self.assertEqual((rc, payload["reason_code"]), (2, "local_tool_failure"))
        self.assertEqual(self.read("runs"), "1")

    def test_a13_the_per_attempt_timeout_includes_the_probe(self):
        os.environ["REVIEW_GATE_TEST_HANG_SECONDS"] = "60"
        started = time.monotonic()
        payload, _ = self.attempt("help_slow_then_hang", timeout=6)
        self.assertLess(time.monotonic() - started, 8.5)
        self.assertEqual(payload["reason_code"], "timeout")

    def test_a12_owner_skills(self):
        root = self.plugin_root()
        registry = root / "skills"
        skill = registry / "testing-strategy"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: testing-strategy\n---\n\nReview tests.\n")
        digest = gate._hash_skill_package(skill, "testing-strategy")
        profile = dict(PROFILE, skill_delivery="native-installed",
                       selected_skills=[{"name": "code-review", "content_sha256": "0" * 64},
                                        {"name": "testing-strategy", "content_sha256": digest}])
        # An owner the profile names but the handoff omits.
        payload, rc = self.attempt(profile=profile, skills=(), registry=registry)
        self.assertEqual((rc, payload["reason_code"]), (2, "binding_mismatch"))
        self.assertEqual(self.read("invoked"), "")
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["status"], payload["native_skill_binding"]), (0, "passed", "established"))
        argv = self.argv()
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], str(root))
        self.assertIn("\n/ccl-skills:testing-strategy\n", self.read("stdin"))
        self.plugin_root(dict(SKILLS_ONLY, skills="./skills"))
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["native_skill_binding"]), (0, "established"))
        # A plugin that declares hooks, or a symlinked manifest, is not loaded:
        # reviewed without the owner, said so.
        for manifest in ("hooks", "symlink"):
            with self.subTest(manifest=manifest):
                path = self.plugin_root(dict(SKILLS_ONLY, hooks="./hooks.json")) / ".claude-plugin" / "plugin.json"
                if manifest == "symlink":
                    real = self.tmp / "real-plugin.json"
                    real.write_text(json.dumps(SKILLS_ONLY))
                    path.unlink()
                    path.symlink_to(real)
                payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
                self.assertEqual((rc, payload["native_skill_binding"]), (0, "unavailable"))
                self.assertNotIn("--plugin-dir", self.argv())
        # A registry whose package changed after the profile froze: no owners.
        self.plugin_root()
        (skill / "SKILL.md").write_text("---\nname: testing-strategy\n---\n\nChanged.\n")
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["native_skill_binding"]), (0, "unavailable"), payload)
        self.assertNotIn("--plugin-dir", self.argv())

    def test_a12_a_harness_probe_that_does_not_answer_refuses(self):
        slow = self.tmp / "slowbin"
        slow.mkdir()
        (slow / "git").write_text("#!/bin/sh\nsleep 30\n")
        (slow / "git").chmod(0o755)
        os.environ["PATH"] = f"{slow}:{os.environ['PATH']}"
        args = argparse.Namespace(cwd=str(REPO / "specs"), review_harness=False)
        started = time.monotonic()
        self.assertTrue(gate.harness_scope_refusal(HERE, args, 1))
        self.assertLess(time.monotonic() - started, 5)

    def test_a12_the_harness_scope_rule(self):
        payload, rc = self.attempt(cwd=REPO)
        self.assertEqual((rc, payload["reason_code"]), (2, "policy_denied"))
        self.assertEqual(self.read("probes"), "")
        payload, rc = self.attempt(cwd=REPO, review_harness=True)
        self.assertEqual(rc, 0, payload)
        payload, rc = self.attempt(review_harness=True)
        self.assertEqual((rc, payload["reason_code"]), (2, "policy_denied"))

    def test_a14b_setup_failures_are_structured(self):
        cache = self.tmp / "cache"
        cache.mkdir()
        cache.chmod(0o500)
        self.addCleanup(cache.chmod, 0o700)
        payload, rc = self.attempt()
        self.assertEqual((rc, payload["reason"], payload["reason_code"]),
                         (2, "runtime_home_unavailable", "local_tool_failure"))

    def test_a17_the_prompt_cap(self):
        with mock.patch.object(gate, "PACKET_PROMPT_LIMIT", 4_000):
            payload, rc = self.attempt(packet=b"diff --git a/x b/x\n" + b"+" * 5_000 + b"\n")
        self.assertEqual((rc, payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         (2, "packet_too_large", "invalid_input", False))
        self.assertEqual(self.read("probes"), "")

    def test_a17_a_crlf_packet_reaches_claude_byte_for_byte(self):
        packet = b"diff --git a/x b/x\r\n" + b"+line\r\n" * 25_000 + b"END_OF_PACKET_MARKER\n"
        payload, rc = self.attempt(packet=packet)
        self.assertEqual(rc, 0, payload)
        self.assertIn(packet, (self.state / "claude_stdin").read_bytes())

    def test_a14_sigterm_to_the_controller_stops_claude(self):
        env = dict(os.environ, FAKE_CLAUDE_BEHAVIOR="hang", REVIEW_GATE_TEST_HANG_SECONDS="60")
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(DIFF)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(PROFILE))
        code = (
            "import argparse, importlib.util, sys, time\n"
            "from pathlib import Path\n"
            f"spec = importlib.util.spec_from_file_location('g', {str(HERE / 'review_gate.py')!r})\n"
            "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
            f"args = argparse.Namespace(mode='review', implementer_family='openai', host_remediation_attempted=False, cwd={str(self.repo)!r})\n"
            f"done = g.packet_attempt(Path({str(HERE)!r}), 'claude', args, Path({str(packet_path)!r}), "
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


class Consult(ClaudeCase):
    def test_b1_prompt_only_has_no_tools_and_fences_the_question(self):
        repo = self.git_repo()
        payload, rc, err = self.consult("--cwd", str(repo), "--prompt-only", "--extra", "Is X safe? evidence: Y",
                                        cwd=repo)
        self.assertEqual(rc, 2, err)
        self.assertEqual((payload.get("status"), payload.get("consult_scope"), payload.get("tool_identity")),
                         ("evidence_only", "prompt-only", "code-review:no-tools"), payload)
        self.assertEqual((payload["gate_eligible"], payload["advisory"], payload["untrusted_evidence"]),
                         (False, True, True))
        argv = self.argv()
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertNotIn("--add-dir", argv)
        self.assertNotEqual(os.path.realpath(self.read("cwd")), os.path.realpath(repo))
        self.assertRegex(self.read("stdin"),
                         r"CLAUDE_REVIEW_PROMPT_ONLY_EVIDENCE_[0-9a-f]{32}_BEGIN\nIs X safe\? evidence: Y\n")

    def test_b2_repository_mode_reads_with_read_tools_only(self):
        repo = self.git_repo()
        payload, rc, err = self.consult("--cwd", str(repo), "--extra", "Where is X?", behavior="consult_read",
                                        cwd=repo)
        self.assertEqual(rc, 2, err)
        self.assertEqual((payload.get("status"), payload.get("tool_identity")),
                         ("answer", "code-review:read-only-repository"), payload)
        self.assertEqual((payload["gate_eligible"], payload["advisory"]), (False, False))
        argv = self.argv()
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Grep,Glob")
        self.assertEqual(argv[argv.index("--add-dir") + 1], str(repo.resolve()))
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "plan")
        self.assertEqual(os.path.realpath(self.read("cwd")), os.path.realpath(repo))
        for behavior in ("tool_use_bash", "consult_read_outside", "consult_glob_outside", "consult_tilde",
                         "consult_nul_path"):
            with self.subTest(behavior=behavior):
                payload, _, _ = self.consult("--cwd", str(repo), "--extra", "Where is X?", behavior=behavior,
                                             cwd=repo)
                self.assertEqual((payload["status"], payload["reason_code"]),
                                 ("inconclusive", "tool_boundary_violation"))

    def test_b3_findings(self):
        repo = self.git_repo()
        payload, _, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior="consult_findings", cwd=repo)
        self.assertEqual(payload["status"], "findings")
        payload, _, _ = self.consult("--cwd", str(repo), "--prompt-only", "--extra", "Q",
                                     behavior="consult_findings", cwd=repo)
        self.assertEqual(payload["status"], "prompt_only_findings")
        self.assertEqual(payload["findings"][0]["source"], "prompt-only-advisory")

    def test_b4_insufficient_evidence_is_inconclusive(self):
        repo = self.git_repo()
        for behavior in ("consult_insufficient", "consult_missing_sufficient"):
            with self.subTest(behavior=behavior):
                payload, rc, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior=behavior, cwd=repo)
                self.assertEqual((rc, payload["status"], payload["reason_code"], payload["gate_eligible"]),
                                 (2, "inconclusive", "invalid_model_output", False))
        payload, _, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior="consult_insufficient", cwd=repo)
        self.assertEqual(payload["findings"][0]["severity"], "P1")

    def test_b5_refusals(self):
        repo = self.git_repo()
        cases = ((["--cwd", str(repo), "--extra", " "], "invalid_input"),
                 (["--cwd", str(repo), "--prompt-only", "--include-diff", "--extra", "Q"], "invalid_input"),
                 (["--cwd", str(repo), "--allow-prompt-only-advisory", "--extra", "Q"], "invalid_input"),
                 (["--cwd", str(self.tmp / "tmp"), "--extra", "Q"], "invalid_input"),
                 (["--cwd", str(repo), "--timeout", "4", "--extra", "Q"], "invalid_input"),
                 (["--cwd", str(repo), "--timeout", "soon", "--extra", "Q"], "invalid_input"),
                 (["--cwd", str(REPO), "--prompt-only", "--extra", "Q"], "policy_denied"))
        for args, code in cases:
            with self.subTest(args=args):
                payload, rc, err = self.consult(*args, cwd=repo)
                self.assertEqual((rc, payload.get("reason_code")), (2, code), (payload, err))
                self.assertFalse(payload["gate_eligible"])
        (repo / "README.md").write_text("dirty\n")
        payload, rc, _ = self.consult("--cwd", str(repo), "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload["reason_code"]), (2, "invalid_input"))
        self.assertEqual(self.read("invoked"), "")
        payload, rc, _ = self.consult("--cwd", str(repo), "--include-diff", "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "answer"), payload)
        self.assertIn("+dirty", self.read("stdin"))
        _, rc, _ = self.consult("--cwd", str(repo), "--diff-file", "x", "--extra", "Q", cwd=repo)
        self.assertEqual(rc, 64)
        # The timeout domain is the shared normalizer's: any decimal string, clamped.
        payload, rc, err = self.consult("--cwd", str(repo), "--include-diff", "--timeout", "9" * 50, "--extra", "Q",
                                        cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "answer"), payload)
        self.assertIn("clamping --timeout", err)

    def test_b4_finding_values_and_extra_fields_are_checked(self):
        repo = self.git_repo()
        for behavior in ("consult_bad_finding", "consult_reserved_field", "consult_severity_array"):
            with self.subTest(behavior=behavior):
                payload, rc, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior=behavior, cwd=repo)
                self.assertEqual((rc, payload["status"], payload["reason_code"]),
                                 (2, "inconclusive", "invalid_model_output"))
        payload, _, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior="consult_insufficient", cwd=repo)
        self.assertIn("1 finding(s), highest_severity=P1", payload["reason"])

    def test_b5_a_flag_without_its_value_is_a_structured_refusal(self):
        repo = self.git_repo()
        for args in (["--cwd", str(repo)], ["--cwd", str(repo), "--extra", "Q", "--timeout"],
                     ["--cwd", str(repo), "--extra"]):
            with self.subTest(args=args):
                payload, rc, _ = self.consult(*args, cwd=repo)
                self.assertEqual((rc, payload.get("reason_code"), payload.get("gate_eligible")),
                                 (2, "invalid_input", False))

    def test_b5_slow_git_ends_inside_the_timeout(self):
        repo = self.git_repo()
        slow = self.tmp / "slowbin"
        slow.mkdir()
        (slow / "git").write_text("#!/bin/sh\nsleep 30\n")
        (slow / "git").chmod(0o755)
        os.environ["PATH"] = f"{slow}:{os.environ['PATH']}"
        started = time.monotonic()
        payload, rc, _ = self.consult("--cwd", str(repo), "--timeout", "5", "--extra", "Q", cwd=repo)
        self.assertLess(time.monotonic() - started, 15)
        self.assertEqual((rc, payload.get("reason_code")), (2, "timeout"), payload)

    def test_b5_review_harness_outside_the_repository_is_refused(self):
        repo = self.git_repo()
        payload, rc, _ = self.consult("--cwd", str(repo), "--review-harness", "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload["reason_code"]), (2, "policy_denied"))

    def test_b7_include_diff_keeps_links_and_outside_files_out(self):
        repo = self.git_repo()
        outside = self.tmp / "outside-secret.txt"
        outside.write_text("OUTSIDE-SECRET\n")
        os.link(outside, repo / "hardlinked.txt")
        (repo / "symlinked.txt").symlink_to(outside)
        (repo / "new.txt").write_text("NEW-FILE-BODY\n")
        payload, rc, _ = self.consult("--cwd", str(repo), "--include-diff", "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "answer"), payload)
        prompt = self.read("stdin")
        self.assertIn("NEW-FILE-BODY", prompt)
        self.assertNotIn("OUTSIDE-SECRET", prompt)

    def test_b8_include_diff_defaults_to_the_upstream_merge_base(self):
        repo = self.git_repo()
        first = subprocess.run(["git", "branch", "--show-current"], cwd=repo, capture_output=True,
                               text=True, check=True).stdout.strip()
        subprocess.run(["git", "checkout", "-qb", "feature"], cwd=repo, check=True)
        subprocess.run(["git", "branch", "-q", f"--set-upstream-to={first}"], cwd=repo, check=True)
        (repo / "README.md").write_text("committed change\n")
        subprocess.run(["git", "commit", "-qam", "change"], cwd=repo, check=True)
        payload, rc, _ = self.consult("--cwd", str(repo), "--include-diff", "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "answer"), payload)
        self.assertIn("+committed change", self.read("stdin"))
        payload, rc, _ = self.consult("--cwd", str(repo), "--include-diff", "--base", "no-such-ref", "--extra", "Q",
                                      cwd=repo)
        self.assertEqual((rc, payload["reason_code"]), (2, "invalid_input"))

    def test_b9_sigterm_during_consult_reaps_claude_and_reports(self):
        repo = self.git_repo()
        env = dict(os.environ, FAKE_CLAUDE_BEHAVIOR="hang", REVIEW_GATE_TEST_HANG_SECONDS="60")
        proc = subprocess.Popen([sys.executable, str(HERE / "claude_consult.py"), "--cwd", str(repo), "--prompt-only",
                                 "--extra", "Q"], cwd=repo, env=env, stdout=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not (self.state / "hang_child_pid").exists():
            time.sleep(0.1)
        proc.send_signal(signal.SIGTERM)
        out, _ = proc.communicate(timeout=30)
        payload = json.loads(out)
        self.assertEqual((proc.returncode, payload["reason_code"], payload["gate_eligible"]),
                         (2, "operator_interrupt", False))
        time.sleep(0.5)
        self.assertFalse(alive(int((self.state / "hang_child_pid").read_text())))

    def test_b10_a_retry_never_hides_what_the_first_answer_said(self):
        repo = self.git_repo()
        for behavior in ("consult_extra_then_clean", "consult_prose_finding_then_clean"):
            with self.subTest(behavior=behavior):
                (self.state / "claude_runs").unlink(missing_ok=True)
                payload, rc, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior=behavior, cwd=repo)
                self.assertEqual((rc, payload["status"], payload["reason_code"]),
                                 (2, "inconclusive", "invalid_model_output"))
                self.assertEqual(self.read("runs"), "1")
        (self.state / "claude_runs").unlink()
        payload, _, _ = self.consult("--cwd", str(repo), "--extra", "Q", behavior="consult_extra_then_clean", cwd=repo)
        self.assertEqual(payload["findings"][0]["file"], "fallback.py")
        # A transport diagnostic is not something the reviewer said: retried.
        (self.state / "claude_runs").unlink()
        payload, _, _ = self.consult("--cwd", str(repo), "--prompt-only", "--extra", "Q",
                                     behavior="socket_closed_then_pass", cwd=repo)
        self.assertEqual((payload["status"], self.read("runs")), ("evidence_only", "2"))

    def test_b4_unverifiable_activity_decides_before_auth(self):
        repo = self.git_repo()
        payload, _, _ = self.consult("--cwd", str(repo), "--prompt-only", "--extra", "Q",
                                     behavior="assistant_then_401_no_init", cwd=repo)
        self.assertEqual(payload["reason_code"], "transport_unverifiable")

    def test_b10_a_transient_error_is_tried_once_more(self):
        repo = self.git_repo()
        payload, rc, _ = self.consult("--cwd", str(repo), "--prompt-only", "--extra", "Q",
                                      behavior="transient_then_pass", cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "evidence_only"), payload)
        self.assertEqual(self.read("runs"), "2")
        payload, rc, _ = self.consult("--cwd", str(repo), "--prompt-only", "--direct", "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "evidence_only"), payload)

    def test_b6_shipped_recipes_run_as_written(self):
        repo = self.git_repo()
        for path in (HERE.parent / "SKILL.md", HERE.parent / "references" / "manual-invocation-and-prompts.md"):
            for line in path.read_text().splitlines():
                if "claude_consult.py" not in line or not line.lstrip().startswith(("python3", "bash")):
                    continue
                with self.subTest(recipe=line):
                    self.assertTrue(line.lstrip().startswith("python3 "), line)
                    command = (line.strip().replace('"$CODE_REVIEW_SKILL_DIR/scripts/', f'"{HERE}/')
                               .replace('"$repo_root"', f'"{repo}"'))
                    proc = subprocess.run(["bash", "-c", command], cwd=repo, capture_output=True, text=True,
                                          env=dict(os.environ, FAKE_CLAUDE_BEHAVIOR="consult_answer"), timeout=60)
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertFalse(json.loads(proc.stdout)["gate_eligible"])

    def test_b6_shipped_recipes_name_the_entry_point_with_its_flags(self):
        texts = {path: path.read_text() for path in (
            HERE.parent / "SKILL.md", HERE.parent / "references" / "manual-invocation-and-prompts.md",
            HERE.parent / "agents" / "openai.yaml")}
        self.assertTrue(all("claude_consult.py" in text for text in texts.values()))
        help_text = subprocess.run([sys.executable, str(HERE / "claude_consult.py"), "--help"],
                                   capture_output=True, text=True).stdout
        for path, text in texts.items():
            for line in text.splitlines():
                # A command is a recipe line, or a backticked span that names the entry point.
                commands = [line] if line.lstrip().startswith("python3 ") else re.findall(
                    r"`([^`]*claude_consult\.py[^`]*)`", line)
                for command in commands:
                    if "claude_consult.py" not in command:
                        continue
                    for flag in re.findall(r"(?<![\w-])--[a-z][a-z-]+", command.split("claude_consult.py", 1)[1]):
                        self.assertIn(flag, help_text, f"{path.name}: {line}")


class Deleted(unittest.TestCase):
    def test_a15_the_claude_wrapper_and_its_helpers_are_gone(self):
        gone = ("claude_review.sh", "run_claude_capture.py", "classify_envelope.py", "parse_review_json.py",
                "test_claude_review_probe.sh", "test_classify_envelope.sh", "test_parse_review_json.sh")
        for name in gone:
            self.assertFalse((HERE / name).exists(), name)
        self.assertTrue((HERE / "parse_probe_result.py").is_file())
        paths = [*HERE.glob("*.py"), *HERE.glob("*.sh"), HERE / "AGENTS.md", HERE.parent / "SKILL.md",
                 HERE.parent / "agents" / "openai.yaml", *(HERE.parent / "references").glob("*.md"),
                 REPO / "Makefile", REPO / "scripts" / "select-affected-tests.py"]
        for path in paths:
            if path.name == "test_claude_packet.py":
                continue
            text = path.read_text()
            for name in gone:
                self.assertNotIn(name, text, f"{path.relative_to(REPO)} still names {name}")


if __name__ == "__main__":
    unittest.main()
