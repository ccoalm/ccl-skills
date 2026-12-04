#!/usr/bin/env python3
"""Claude packet input: the adapter in review_diff_clients.py, the packet
controller's Claude attempt (review_gate.py) and the consult entry point
(claude_consult.py), against a fake Claude CLI.

Under packet input the reviewer reads the prompt and nothing else; every
restriction the Claude wrapper verified is checked here against the adapter.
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
    if os.environ.get("REVIEW_GATE_TEST_STATE"):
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
open(os.path.join(state, "hang_child_pid"), "w").write(str(os.getpid()) + "\n")
open(os.path.join(state, "claude_hang_started"), "w").write(str(os.getppid()) + "\n")
left = bound = int(os.environ.get("REVIEW_GATE_TEST_HANG_SECONDS", "300"))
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
    init = {"cwd": os.getcwd(), "session_id": "s", "tools": tools, "mcp_servers": [], "model": "claude-fake",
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
    if BEHAVIOR == "passed_slow":
        time.sleep(5)
    if BEHAVIOR == "quota_slow":
        time.sleep(2)
    if BEHAVIOR == "auth":
        sys.stderr.write("Not logged in · Please run /login\n")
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
    if BEHAVIOR == "perm_dict":
        init["permissionMode"] = {}
    if BEHAVIOR == "dup_tools":
        # The first declaration is the real one; a lenient parser keeps the last.
        body = json.dumps({"type": "system", "subtype": "init", **dict(init, tools=tools + ["Bash"])})
        print(body[:-1] + ', "tools": ["StructuredOutput"]}', flush=True)
    elif BEHAVIOR != "no_init":
        emit("system", subtype="init", **init)
    if BEHAVIOR == "text_finding_then_quota":
        emit("assistant", message={"content": [{"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}]})
        emit("result", subtype="success", is_error=True, api_error_status=429, result="rate limit exceeded")
        sys.exit(1)
    if BEHAVIOR == "transient_then_pass" and runs == 1:
        emit("result", subtype="error_during_execution", is_error=True, result="")
        sys.exit(1)
    if BEHAVIOR == "text_finding":
        emit("assistant", message={"content": [{"type": "text", "text": "[P1] fallback.py:7 breaks fallback"}]})
    if BEHAVIOR == "text_quota":
        emit("assistant", message={"content": [{"type": "text",
                                                 "text": "The diff mentions rate limit exceeded and quota exceeded."}]})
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
    emit("assistant", message={"content": [{"type": "tool_use", "id": "t1", "name": "StructuredOutput",
                                             "input": answer}]})
    emit("user", message={"content": [{"type": "tool_result", "tool_use_id": "t1",
                                        "content": "Structured output provided successfully"}]})
    if BEHAVIOR == "cut_after_answer":
        sys.stdout.write('{"type": "result", "subtype": "succ')
        sys.stdout.flush()
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(120)
    emit("result", subtype="success", is_error=False, result="", structured_output=answer,
         stop_reason="end_turn")


def main():
    args = sys.argv[1:]
    if "--help" in args:
        return help_text()
    return run(args)


main()
'''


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
        if manifest is None:
            path.unlink(missing_ok=True)
        else:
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
        self.assertEqual(json.loads(self.read("env")),
                         {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1"})

    def test_a3_a_help_text_without_an_isolation_flag_refuses_before_the_turn(self):
        for behavior in ("help_fail", "help_without_tools", "help_without_strict_mcp_config",
                         "help_without_setting_sources", "help_without_safe_mode", "help_without_json_schema",
                         "help_without_verbose", "help_without_output_format", "help_without_mcp_config"):
            with self.subTest(behavior=behavior):
                (self.state / "claude_invoked").unlink(missing_ok=True)
                run, _ = self.adapter(behavior)
                self.assertEqual((run.outcome, run.reason), ("missing", "claude_isolation_flag_unavailable"))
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
                                 ("auth_stderr_clean", "incomplete"), ("error_result", "lifecycle_failed")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual(run.reason, reason, run)
                self.assertFalse(run.completed)

    def test_a7_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited(self):
        run, _ = self.adapter("partial_read", prompt=b"x" * 300_000)
        self.assertIs(run.read_diff, False)
        self.assertIsNotNone(clients.run_failure(run))

    def test_a10_failure_classes_come_from_transport_fields(self):
        for behavior, failure in (("quota_result", "quota"), ("quota_stderr", "quota"), ("auth", "auth"),
                                  ("auth_result", "auth"), ("quota_string_status", "quota"),
                                  ("auth_stderr_clean", "auth"), ("crash", "")):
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
        while time.monotonic() < deadline:
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            self.fail("the hanging child outlived the interrupt")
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
                         ("passed", "claude", "anthropic", "anthropic", "not_requested"))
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

    def test_a10_model_text_cannot_choose_a_failure_class(self):
        payload, rc = self.attempt("text_quota")
        self.assertEqual((rc, payload["status"]), (0, "passed"), payload)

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
            "args = argparse.Namespace(mode='review', implementer_family='openai', host_remediation_attempted=False)\n"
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
        with self.assertRaises(ProcessLookupError):
            os.kill(child, 0)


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
        payload, _, _ = self.consult("--cwd", str(repo), "--extra", "Where is X?", behavior="tool_use_bash",
                                     cwd=repo)
        self.assertEqual((payload["status"], payload["reason_code"]), ("inconclusive", "tool_boundary_violation"))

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
        subprocess.run(["git", "checkout", "-qb", "feature"], cwd=repo, check=True)
        subprocess.run(["git", "branch", "-q", "--set-upstream-to=master" if self._branch(repo) == "master"
                        else "--set-upstream-to=main"], cwd=repo, check=False)
        (repo / "README.md").write_text("committed change\n")
        subprocess.run(["git", "commit", "-qam", "change"], cwd=repo, check=True)
        payload, rc, _ = self.consult("--cwd", str(repo), "--include-diff", "--extra", "Q", cwd=repo)
        self.assertEqual((rc, payload.get("status")), (2, "answer"), payload)
        self.assertIn("+committed change", self.read("stdin"))
        payload, rc, _ = self.consult("--cwd", str(repo), "--include-diff", "--base", "no-such-ref", "--extra", "Q",
                                      cwd=repo)
        self.assertEqual((rc, payload["reason_code"]), (2, "invalid_input"))

    @staticmethod
    def _branch(repo):
        default = subprocess.run(["git", "for-each-ref", "--format=%(refname:short)", "refs/heads/"], cwd=repo,
                                 capture_output=True, text=True).stdout.split()
        return "master" if "master" in default else "main"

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
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.state / "hang_child_pid").read_text()), 0)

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
                if "claude_consult.py" in line:
                    for flag in re.findall(r"(?<![\w-])--[a-z][a-z-]+", line.split("claude_consult.py", 1)[1]):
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
