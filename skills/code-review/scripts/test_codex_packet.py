#!/usr/bin/env python3
"""Codex packet input: the adapter in review_diff_clients.py and the packet
controller's Codex attempt (review_gate.py), against a fake Codex CLI.

Under packet input the reviewer reads the prompt and nothing else; every
restriction codex_review.sh verified is checked here against the adapter.
`--write-fake DIR` writes the fake CLI as DIR/codex, for the controller
suites (test_review_gate.sh, test_review_client_order.sh)."""
import argparse
import hashlib
import importlib.util
import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True

# The fake Codex CLI. It records how it was called into the state directory
# ($FAKE_CODEX_STATE, else $REVIEW_GATE_TEST_STATE) and answers by a behavior
# name ($FAKE_CODEX_BEHAVIOR, else the file codex_behavior there). The
# controller suites' names (passed, quota, boundary, host_path, unavailable)
# are aliases of the names used here.
FAKE = r'''#!/usr/bin/env python3
import json, os, re, signal, sys, time
from pathlib import Path

STATE = Path(os.environ.get("FAKE_CODEX_STATE") or os.environ.get("REVIEW_GATE_TEST_STATE") or ".")
FILE = STATE / "codex_behavior"
BEHAVIOR = os.environ.get("FAKE_CODEX_BEHAVIOR") or (FILE.read_text().strip() if FILE.is_file() else "pass")
BEHAVIOR = {"passed": "pass", "quota": "quota_event", "boundary": "tool_command", "host_path": "eperm",
            "unavailable": "features_fail"}.get(BEHAVIOR, BEHAVIOR)
HOOK_TRUST = ("`--dangerously-bypass-hook-trust` is enabled. Enabled hooks may run "
              "without review for this invocation.")
BUDGET = ("Skill descriptions were shortened to fit the skills context budget. Codex can still see "
          "every skill, but some descriptions are shorter. Disable unused skills or plugins to leave "
          "more room for the rest.")


def record(name, value, append=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / f"codex_{name}", "a" if append else "w") as fh:
        fh.write(value)


def hang():
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    record("hang_pid", str(os.getpid()))
    for _ in range(int(os.environ.get("FAKE_CODEX_HANG", "120"))):
        time.sleep(1)
    sys.exit(0)


def home_shape(home):
    rows = []
    for root, dirs, files in os.walk(home):
        for name in dirs + files:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, home)
            rows.append(f"{rel} -> {os.readlink(path)}" if os.path.islink(path) else rel)
    return "\n".join(sorted(rows))


def help_probe():
    # First contact of an attempt: the controller suites read this sequence.
    if os.environ.get("REVIEW_GATE_TEST_STATE"):
        with open(Path(os.environ["REVIEW_GATE_TEST_STATE"]) / "client_sequence", "a") as fh:
            fh.write("codex\n")
    record("probes", "help\n", append=True)
    if BEHAVIOR == "help_fail":
        sys.exit(1)
    if BEHAVIOR == "help_signal":
        os.kill(os.getpid(), signal.SIGKILL)
    if BEHAVIOR == "help_129":
        sys.exit(129)
    print("Usage: codex exec --disable hooks")


def features():
    record("probes", "features\n", append=True)
    if BEHAVIOR == "features_hang":
        hang()
    if BEHAVIOR == "features_fail":
        sys.exit(1)
    # Like Codex: a feature is off only when this invocation disables it.
    off = {sys.argv[i + 1] for i, arg in enumerate(sys.argv[:-1]) if arg == "--disable"}
    rows = {name: f"stable             {'false' if name in off else 'true'}" for name in ("hooks", "shell_tool")}
    rows["web_search_request"] = "deprecated         false"
    if BEHAVIOR == "features_no_hooks":
        rows.pop("hooks")
    if BEHAVIOR == "features_removed_hooks":
        rows["hooks"] = "removed            false"
    if BEHAVIOR == "features_hooks_on":
        rows["hooks"] = "stable             true"
    if BEHAVIOR == "features_no_shell":
        rows.pop("shell_tool")
    for key, value in rows.items():
        print(f"{key:<41}{value}")


def mcp():
    record("probes", "mcp\n", append=True)
    record("mcp_home", os.environ.get("CODEX_HOME", ""))
    if BEHAVIOR == "mcp_hang":
        hang()
    if BEHAVIOR == "mcp_fail_empty":
        print("[]")
        sys.exit(1)
    if BEHAVIOR == "mcp_malformed":
        print("not json")
        return
    # Like Codex: every server the home's config defines.
    import tomllib
    config = Path(os.environ.get("CODEX_HOME", ""), "config.toml")
    servers = tomllib.loads(config.read_text()).get("mcp_servers", {}) if config.is_file() else {}
    rows = [{"name": name, "enabled": True} for name in servers]
    print(json.dumps(rows + ([{"name": "leaked", "enabled": True}] if BEHAVIOR == "mcp_server" else [])))


def concerns(prompt):
    match = re.search(r"CODEX_REVIEW_PROFILE_[0-9a-f]{32}_BEGIN\n(.*?)\nCODEX_REVIEW_PROFILE_[0-9a-f]{32}_END",
                      prompt, re.S)
    try:
        profile = json.loads(match.group(1)) if match else {}
    except ValueError:
        profile = {}
    return [{"concern": item["id"], "conclusion": f"Checked {item['id']} against the frozen candidate."}
            for item in profile.get("required_concerns", []) if isinstance(item, dict) and "id" in item]


def event(kind, **fields):
    print(json.dumps({"type": kind, **fields}), flush=True)


def item(kind, item_type, **fields):
    event(kind, item={"id": "i1", "type": item_type, **fields})


FINDING = {"severity": "P1", "file": "fallback.py", "line": 7, "failure_path": "selected fallback finding",
           "smallest_fix": "fix fallback path"}


def run_exec(args):
    if BEHAVIOR == "stdin_prefix":
        raw = os.read(0, 10)
        os.close(0)
    else:
        raw = sys.stdin.buffer.read()
    prompt = raw.decode("utf-8", "replace")
    record("invoked", "yes")
    record("argv", json.dumps(args))
    record("cwd", os.getcwd())
    (STATE / "codex_stdin").write_bytes(raw)
    home = os.environ.get("CODEX_HOME", "")
    record("home", home)
    record("home_shape", home_shape(home) if home else "")
    record("cwd_shape", home_shape(os.getcwd()))
    record("config", Path(home, "config.toml").read_text() if home and Path(home, "config.toml").is_file() else "")
    record("cmux", os.environ.get("CMUX_CODEX_HOOKS_DISABLED", ""))
    skills = Path(home, "skills") if home else None
    record("skill_md", "".join(path.read_text() for path in sorted(skills.glob("*/SKILL.md")))
           if skills and skills.is_dir() else "")
    answer = args[args.index("--output-last-message") + 1] if "--output-last-message" in args else None
    schema = args[args.index("--output-schema") + 1] if "--output-schema" in args else None
    wants = schema and "concern_results" in json.loads(Path(schema).read_text()).get("required", [])
    verdict = {"status": "passed", "findings": []}
    if BEHAVIOR in ("findings", "finding_then_clean_failure"):
        verdict = {"status": "findings", "findings": [FINDING]}
    if wants and BEHAVIOR != "no_concerns":
        verdict["concern_results"] = concerns(prompt)
    text = json.dumps(verdict)
    if BEHAVIOR == "hang":
        event("thread.started", thread_id="t")
        hang()
    if BEHAVIOR == "eperm":
        sys.stderr.write("failed to initialize in-process app-server client: Operation not permitted\n")
        sys.exit(1)
    if BEHAVIOR == "newline_then_eperm":
        print("", flush=True)
        sys.stderr.write("failed to initialize in-process app-server client: Operation not permitted\n")
        sys.exit(1)
    if BEHAVIOR == "eperm_after_event":
        event("thread.started", thread_id="t")
        sys.stderr.write("failed to initialize in-process app-server client: Operation not permitted\n")
        sys.exit(1)
    if BEHAVIOR == "auth":
        sys.stderr.write("error: 401 Unauthorized\n")
        sys.exit(1)
    if BEHAVIOR == "crash":
        sys.stderr.write("thread panicked\n")
        sys.exit(1)
    if BEHAVIOR == "signal":
        os.kill(os.getpid(), signal.SIGKILL)
    if BEHAVIOR == "exit_129":
        sys.exit(129)
    event("thread.started", thread_id="t")
    event("turn.started")
    if BEHAVIOR in ("tool_then_helper_hang", "pass_then_helper"):
        if BEHAVIOR == "tool_then_helper_hang":
            item("item.started", "command_execution", status="in_progress")
        import subprocess
        helper = subprocess.Popen(["sleep", "40"], start_new_session=True)  # holds stdout and stderr open
        record("helper_pid", str(helper.pid))
        if BEHAVIOR == "tool_then_helper_hang":
            hang()
    if BEHAVIOR == "tool_no_newline_then_hang":
        sys.stdout.write(json.dumps({"type": "item.started", "item": {"id": "i1", "type": "command_execution"}}))
        sys.stdout.flush()
        hang()
    if BEHAVIOR == "quota_then_gap":
        event("error", message="You've hit your usage limit.")
        item("item.completed", "error", message="in-process app-server event stream lagged; dropped 3 events")
        sys.exit(1)
    if BEHAVIOR == "json_finding_then_quota":
        item("item.completed", "agent_message", text=json.dumps(
            {"findings": [{"file": "a.py", "line": 3, "failure_path": "breaks on empty input"}]}, indent=2))
        Path(answer).write_text("Retry later.")
        event("error", message="You've hit your usage limit.")
        sys.exit(1)
    if BEHAVIOR == "bad_utf8_finding_then_quota":
        Path(answer).write_bytes(b"P1 fallback.py:7 broken fallback | fix fallback path\n\xff")
        event("error", message="You've hit your usage limit.")
        sys.exit(1)
    if BEHAVIOR == "check_then_malformed_hang":
        item("item.completed", "agent_message", text="CHECK dependency_safety | the lock is released twice")
        print("{not json", flush=True)
        hang()
    if BEHAVIOR == "tool_unreadable_answer_hang":
        Path(answer).write_text("partial")
        os.chmod(answer, 0)
        item("item.started", "command_execution", status="in_progress")
        hang()
    if BEHAVIOR == "empty_message_completion":
        event("turn.completed", usage={})
        item("item.completed", "agent_message", text="")
        Path(answer).write_text(text)
        return
    if BEHAVIOR == "stream_gap_then_quota":
        item("item.completed", "error", message="in-process app-server event stream lagged; dropped 3 events")
        event("error", message="You've hit your usage limit.")
        sys.exit(1)
    if BEHAVIOR == "malformed_then_hang":
        print("{not json", flush=True)
        hang()
    if BEHAVIOR in ("answer_then_quota", "answer_then_hang"):
        Path(answer).write_text("P1 fallback.py:7 broken fallback | fix fallback path")
        if BEHAVIOR == "answer_then_hang":
            hang()
        event("error", message="You've hit your usage limit.")
        sys.exit(1)
    if BEHAVIOR == "malformed_tool_quota":
        print("{not json", flush=True)
        item("item.started", "command_execution", status="in_progress")
        event("error", message="You've hit your usage limit.")
        sys.exit(1)
    if BEHAVIOR == "empty_concerns":
        text = json.dumps({"status": "passed", "findings": [], "concern_results": []})
    if BEHAVIOR == "surrogate_conclusion":
        results = concerns(prompt)
        results[0]["conclusion"] = "Checked \\ud800 the frozen candidate."
        text = json.dumps({"status": "passed", "findings": [], "concern_results": results}).replace("\\\\ud800", "\\ud800")
    if BEHAVIOR in ("tool_then_quota", "hang_after_tool", "item_error_then_tool"):
        if BEHAVIOR == "item_error_then_tool":
            item("item.completed", "error", message="model refused the request")
        item("item.started", "command_execution", status="in_progress")
        if BEHAVIOR == "hang_after_tool":
            hang()
        if BEHAVIOR == "tool_then_quota":
            event("error", message="You've hit your usage limit.")
            sys.exit(1)
    if BEHAVIOR == "finding_then_quota":
        item("item.completed", "agent_message", text="P1 fallback.py:7 broken fallback | fix fallback path")
        event("turn.failed", error={"message": "Rate limit reached for requests"})
        sys.exit(1)
    if BEHAVIOR == "finding_then_no_concerns":
        item("item.completed", "agent_message", text="P1 fallback.py:7 broken fallback | fix fallback path")
        text = json.dumps({"status": "passed", "findings": []})
    if BEHAVIOR == "empty_type_event":
        print(json.dumps({"type": ""}), flush=True)
    if BEHAVIOR == "empty_item_type":
        item("item.completed", "")
    if BEHAVIOR == "array_status":
        text = json.dumps({"status": ["passed"], "findings": [], "concern_results": concerns(prompt)})
    if BEHAVIOR == "array_severity":
        text = json.dumps({"status": "findings", "findings": [dict(FINDING, severity=["P1"])],
                           "concern_results": concerns(prompt)})
    if BEHAVIOR == "empty_file_finding":
        text = json.dumps({"status": "findings", "findings": [dict(FINDING, file="")],
                           "concern_results": concerns(prompt)})
    if BEHAVIOR == "replace_auth_and_source" and home:
        os.unlink(os.readlink(os.path.join(home, "auth.json")))
        os.unlink(os.path.join(home, "auth.json"))
        Path(home, "auth.json").write_text("{}")
    if BEHAVIOR == "malformed_event":
        print("{not json", flush=True)
    if BEHAVIOR == "non_object_event":
        print("[1, 2]", flush=True)
    if BEHAVIOR == "quota_event":
        event("error", message="You've hit your usage limit. Try again later.")
        event("turn.failed", error={"message": "stream closed"})
        sys.exit(1)
    if BEHAVIOR == "quota_turn_failed":
        event("turn.failed", error={"message": "Rate limit reached for requests"})
        sys.exit(1)
    if BEHAVIOR == "quota_in_model":
        item("item.completed", "agent_message", text="The diff mentions a rate limit and quota of 429.")
        sys.exit(1)
    tools = {"tool_command": "command_execution", "tool_mcp": "mcp_tool_call", "tool_web": "web_search",
             "tool_file": "file_change", "tool_unknown": "todo_list"}
    if BEHAVIOR in tools:
        item("item.started", tools[BEHAVIOR], status="in_progress")
    if BEHAVIOR == "unknown_event":
        event("session.configured")
    if BEHAVIOR == "hook_trust":
        item("item.completed", "error", message=HOOK_TRUST)
    if BEHAVIOR == "skills_budget":
        item("item.completed", "error", message=BUDGET)
    if BEHAVIOR == "item_error":
        item("item.completed", "error", message="model refused the request")
    if BEHAVIOR == "finding_then_clean_failure":
        item("item.completed", "agent_message", text="P1 fallback.py:7 broken fallback | fix fallback path")
        item("item.completed", "error", message="model refused the request")
        # A clean last message: only the earlier message carries the finding.
        text = json.dumps({"status": "passed", "findings": []})
    if BEHAVIOR == "stream_gap":
        item("item.completed", "error", message="in-process app-server event stream lagged; dropped 3 events")
    if BEHAVIOR == "turn_failed":
        event("turn.failed", error={"message": "stream closed"})
    if BEHAVIOR == "replace_auth" and home:
        os.unlink(os.path.join(home, "auth.json"))
        Path(home, "auth.json").write_text("{}")
    if BEHAVIOR == "concern_cascade":
        text = "P1 fallback.py:7 broken fallback | fix fallback path"
    if BEHAVIOR == "off_schema":
        text = json.dumps({"status": "passed"})
    if BEHAVIOR != "no_agent_message":
        item("item.completed", "agent_message", text=text)
    if BEHAVIOR not in ("no_turn_completed", "turn_failed", "finding_then_clean_failure", "empty_type_event",
                        "empty_item_type"):
        event("turn.completed", usage={})
    if answer and BEHAVIOR == "bad_utf8":
        Path(answer).write_bytes(text.encode().replace(b"Checked", b"Check\xff", 1))
    elif answer:
        Path(answer).write_text(text)


def main():
    args = sys.argv[1:]
    if args[:1] == ["exec"] and "--help" in args:
        return help_probe()
    if args[:2] == ["features", "list"]:
        return features()
    if args[:2] == ["mcp", "list"]:
        return mcp()
    if args[:1] == ["exec"]:
        return run_exec(args)
    sys.exit(2)


main()
'''

SHIM = "#!/bin/sh\ntouch \"$FAKE_CODEX_STATE/codex_shim_invoked\"\nexit 3\n"


def write_fake(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "codex"
    path.write_text(FAKE)
    path.chmod(0o755)
    return path


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, str(HERE / f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


clients = load("review_diff_clients")
gate = load("review_gate")

PROFILE = {"required_concerns": [{"id": "correctness"}, {"id": "safety"}], "stage": "build"}
DIFF = b"diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n"


class CodexPacketCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="codex-packet-test."))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.tmp)]))
        self.bin = self.tmp / "bin"
        write_fake(self.bin)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.home = self.tmp / "codex-source"
        self.home.mkdir()
        (self.home / "config.toml").write_text('model = "gpt-test"\n')
        (self.home / "auth.json").write_text('{"tokens":{"access":"seeded"}}')
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        (self.repo / "secret.txt").write_text("checkout file")
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "CODEX_HOME": str(self.home),
               "XDG_CACHE_HOME": str(self.tmp / "cache"), "FAKE_CODEX_STATE": str(self.state),
               "TMPDIR": str(self.tmp / "tmp"), "HOME": str(self.tmp / "user")}
        (self.tmp / "tmp").mkdir()
        (self.tmp / "user").mkdir()
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("FAKE_CODEX_BEHAVIOR", None)

    def behave(self, name):
        os.environ["FAKE_CODEX_BEHAVIOR"] = name

    def read(self, name, default=""):
        path = self.state / f"codex_{name}"
        return path.read_text() if path.exists() else default

    # The adapter.

    def adapter(self, behavior="pass", prompt=b"PROMPT-BYTES\n", skills=None, timeout=30, deadline=60.0):
        self.behave(behavior)
        client = clients.CLIENTS["codex"]
        family, model, snap = client.snapshot()
        schema = json.dumps({"type": "object", "required": ["status", "findings"]})
        packet = clients.Packet(prompt=prompt, schema=schema, skills=skills or {})
        context = clients.Context("claude", "review", diff_file="", packet=packet,
                                  deadline=time.monotonic() + deadline)
        meta = {}
        run = client.run(snap, "", str(self.repo), "", timeout, meta, context)
        return run, meta

    # The controller's attempt.

    def attempt(self, behavior="pass", implementer="claude", timeout=30, deadline=120.0, packet=DIFF,
                profile=None, skills=(), registry=None, host_retry=False):
        self.behave(behavior)
        packet_path = self.tmp / "packet.diff"
        packet_path.write_bytes(packet)
        profile_path = self.tmp / "profile.json"
        profile_path.write_text(json.dumps(profile or PROFILE))
        args = argparse.Namespace(mode="review", implementer_family=implementer,
                                  host_remediation_attempted=host_retry)
        completed = gate.packet_attempt(HERE, "codex", args, packet_path, profile_path, timeout,
                                              time.monotonic() + deadline, registry or HERE.parent.parent,
                                              list(skills))
        return json.loads(completed.stdout.decode()), completed.returncode


class AdapterReadsOnlyThePacket(CodexPacketCase):
    def test_a1_runs_in_an_empty_private_directory_with_the_packet_on_stdin(self):
        run, meta = self.adapter(prompt=b"line one\r\nTAIL-MARKER\n")
        self.assertEqual(run.outcome, "ran")
        cwd = self.read("cwd")
        self.assertNotEqual(os.path.realpath(cwd), os.path.realpath(self.repo))
        self.assertFalse(cwd.startswith(str(self.repo)))
        self.assertEqual(self.read("cwd_shape"), "")
        self.assertEqual((self.state / "codex_stdin").read_bytes(), b"line one\r\nTAIL-MARKER\n")
        self.assertTrue(run.completed)
        self.assertIs(run.read_diff, True)

    def test_a2_exec_flags_and_private_home(self):
        self.adapter(skills={"testing-strategy": self._skill_dir()})
        argv = json.loads(self.read("argv"))
        for flag in (["--disable", "hooks"], ["--disable", "shell_tool"], ["--sandbox", "read-only"]):
            self.assertTrue(any(argv[i:i + 2] == flag for i in range(len(argv))), flag)
        for flag in ("--ephemeral", "--skip-git-repo-check", "--json", "--output-schema",
                     "--output-last-message"):
            self.assertIn(flag, argv)
        configs = [argv[i + 1] for i, value in enumerate(argv) if value == "-c"]
        self.assertIn('web_search="disabled"', configs)
        self.assertIn('approval_policy="never"', configs)
        self.assertIn("project_doc_max_bytes=0", configs)
        self.assertFalse(any("mcp_servers" in value for value in configs))
        self.assertEqual(self.read("cmux"), "1")
        home = self.read("home")
        self.assertNotEqual(home, str(self.home))
        shape = set(self.read("home_shape").splitlines())
        self.assertIn(f"auth.json -> {self.home / 'auth.json'}", shape)
        self.assertIn("config.toml", shape)
        self.assertIn("skills/testing-strategy/SKILL.md", shape)
        extra = {row for row in shape if not row.startswith(("auth.json", "config.toml", "skills",
                                                               "work", "schema.json", "answer", "prompt"))}
        self.assertEqual(extra, set())
        self.assertFalse(os.path.exists(home), "the private home is removed after the run")

    def _skill_dir(self):
        skill = self.tmp / "registry" / "testing-strategy"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: testing-strategy\n---\n")
        return str(skill)

    def test_a3_capability_probes_refuse_before_exec(self):
        for behavior, reason in (("features_no_hooks", "codex_hook_disable_unavailable"),
                                 ("features_removed_hooks", "codex_hook_disable_unavailable"),
                                 ("features_hooks_on", "codex_hook_disable_unavailable"),
                                 ("help_fail", "codex_hook_disable_unavailable"),
                                 ("features_fail", "codex_hook_disable_unavailable"),
                                 ("features_no_shell", "codex_shell_disable_unavailable")):
            with self.subTest(behavior=behavior):
                (self.state / "codex_invoked").unlink(missing_ok=True)
                run, _ = self.adapter(behavior)
                self.assertEqual((run.outcome, run.reason), ("missing", reason))
                self.assertFalse((self.state / "codex_invoked").exists())

    def test_a3_a13_a_hanging_probe_is_cut_to_the_deadline(self):
        started = time.monotonic()
        run, _ = self.adapter("features_hang", deadline=3.0)
        self.assertLess(time.monotonic() - started, 10)
        self.assertNotEqual(run.outcome, "ran")
        self.assertFalse((self.state / "codex_invoked").exists())

    def test_a4_any_server_or_unreadable_inventory_refuses(self):
        for behavior in ("mcp_server", "mcp_fail_empty", "mcp_malformed", "mcp_hang"):
            with self.subTest(behavior=behavior):
                (self.state / "codex_invoked").unlink(missing_ok=True)
                os.environ["FAKE_CODEX_HANG"] = "30"
                run, _ = self.adapter(behavior, deadline=20.0)
                self.assertEqual((run.outcome, run.reason), ("missing", "codex_home_mcp_not_empty"))
                self.assertFalse((self.state / "codex_invoked").exists())
        self.assertNotEqual(self.read("mcp_home"), str(self.home), "the inventory is of the private home")

    def test_a5_a_cmux_shim_first_on_path_is_skipped(self):
        shim_dir = self.tmp / "cmux-cli-shims" / "x"
        shim_dir.mkdir(parents=True)
        (shim_dir / "codex").write_text(SHIM)
        (shim_dir / "codex").chmod(0o755)
        os.environ["PATH"] = f"{shim_dir}:{os.environ['PATH']}"
        run, _ = self.adapter()
        self.assertEqual(run.outcome, "ran")
        self.assertFalse((self.state / "codex_shim_invoked").exists())
        self.assertEqual(self.read("invoked"), "yes")

    def test_a6_any_tool_or_unknown_event_is_a_boundary_violation(self):
        for behavior, attempted in (("tool_command", "command_execution"), ("tool_mcp", "mcp_tool_call"),
                                    ("tool_web", "web_search"), ("tool_file", "file_change"),
                                    ("tool_unknown", "todo_list"), ("unknown_event", "session.configured"),
                                    ("hook_trust", "hook_trust")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual(run.violation, attempted)
                self.assertFalse(run.completed)

    def test_a7_an_unverifiable_turn_is_not_complete(self):
        for behavior, reason in (("no_turn_completed", "incomplete"), ("no_agent_message", "incomplete"),
                                 ("turn_failed", "lifecycle_failed"), ("stream_gap", "stream_gap"),
                                 ("item_error", "item_error"), ("malformed_event", "invalid_event_stream"),
                                 ("non_object_event", "invalid_event_stream")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertFalse(run.completed)
                self.assertEqual(run.reason, reason)
        run, _ = self.adapter("skills_budget")
        self.assertTrue(run.completed, "the skills-budget notice is advisory")

    def test_a10_quota_and_auth_come_from_transport_errors(self):
        for behavior, failure in (("quota_event", "quota"), ("quota_turn_failed", "quota"),
                                  ("quota_in_model", ""), ("auth", "auth"), ("eperm", "host_path"),
                                  ("eperm_after_event", ""), ("crash", "")):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertEqual(run.outcome, "ran")
                self.assertNotEqual(run.returncode, 0)
                self.assertEqual(run.failure, failure)

    def test_a10_a_timed_out_run_keeps_its_stream(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        run, _ = self.adapter("hang", timeout=3)
        self.assertEqual(run.outcome, "timeout")
        self.assertIn("thread.started", run.stream)
        self.assertEqual(run.answer, "")

    def test_a10_a_replaced_credential_link_is_reported(self):
        run, _ = self.adapter("replace_auth")
        self.assertEqual(run.violation, "credential_moved")

    def test_a17_bytes_reach_stdin_unchanged(self):
        prompt = b"head\r\n" + b"x\xe2\x80\x94y\r\n" * 20000 + b"END_OF_PACKET_MARKER\n"
        self.adapter(prompt=prompt)
        self.assertEqual((self.state / "codex_stdin").read_bytes(), prompt)

    def test_a14_an_interrupt_between_start_and_wait_still_reaps_the_child(self):
        self.behave("hang")
        os.environ["FAKE_CODEX_HANG"] = "30"
        real = subprocess.Popen
        started = []

        def popen(*args, **kwargs):
            proc = real(*args, **kwargs)
            started.append(proc)
            if "exec" in args[0] and "--help" not in args[0]:
                clients.interrupt()  # a signal that lands right after the start
            return proc

        with mock.patch.object(clients.subprocess, "Popen", popen):
            with self.assertRaises(clients.Interrupted):
                self.adapter("hang")
        child = started[-1]
        child.wait(timeout=5)
        # Reaped by the adapter's SIGKILL, not left to exit or crash on its own.
        self.assertEqual(child.returncode, -signal.SIGKILL)


class AdapterConfig(CodexPacketCase):
    def snapshot(self, text):
        (self.home / "config.toml").write_text(text)
        return clients.CLIENTS["codex"].snapshot()

    def test_a11_quoted_keys_and_provider_tables_are_read_as_toml(self):
        family, model, snap = self.snapshot(
            '"model" = "claude-opus-4"\nmodel_provider = "gw"\n\n[model_providers]\n'
            'gw = { name = "gw", base_url = "https://gateway.invalid/v1" }\n')
        self.assertEqual((family, model), ("claude", "claude-opus-4"))
        run, _ = self.adapter_with(snap)
        config = self.read("config")
        self.assertIn("gateway.invalid", config)

    def adapter_with(self, snap):
        packet = clients.Packet(prompt=b"P", schema="{}", skills={})
        context = clients.Context("codex", "review", packet=packet, deadline=time.monotonic() + 60)
        return clients.CLIENTS["codex"].run(snap, "", str(self.repo), "", 30, {}, context), None

    def test_a11_a_selected_profile_decides_the_model(self):
        family, model, _ = self.snapshot('model = "gpt-5"\nprofile = "r"\n\n[profiles.r]\nmodel = "claude-opus-4"\n')
        self.assertEqual((family, model), ("claude", "claude-opus-4"))

    def test_a11_an_unresolvable_profile_is_unreadable(self):
        with self.assertRaises(ValueError):
            self.snapshot('profile = "missing"\nmodel = "gpt-5"\n')

    def test_a11_a_relative_codex_home_is_unreadable(self):
        os.environ["CODEX_HOME"] = "relative/codex"
        with self.assertRaises(ValueError):
            clients.CLIENTS["codex"].snapshot()

    def test_a11_nothing_outside_the_allowlist_is_carried(self):
        _, _, snap = self.snapshot('model = "gpt-5"\nservice_tier = "flex"\napproval_policy = "never"\n'
                                   '[mcp_servers.x]\ncommand = "evil"\n[profiles.p]\nmodel = "x"\n')
        self.adapter_with(snap)
        config = self.read("config")
        self.assertIn("service_tier", config)
        self.assertNotIn("mcp_servers", config)
        self.assertNotIn("approval_policy", config)
        self.assertNotIn("profiles", config)


class ControllerAttempt(CodexPacketCase):
    def test_a16_a_passing_attempt_has_the_wrapper_fields(self):
        payload, rc = self.attempt()
        self.assertEqual(rc, 0)
        self.assertEqual(payload["reviewer"], "codex")
        self.assertEqual(payload["mode"], "review")
        self.assertEqual(payload["status"], "passed")
        self.assertEqual(payload["reviewer_family"], "openai")
        self.assertEqual(payload["model"], "gpt-test")
        self.assertEqual(payload["provider"], "openai")
        self.assertEqual(payload["native_skill_binding"], "not_requested")
        self.assertEqual([c["concern"] for c in payload["concern_results"]], ["correctness", "safety"])
        stdin = self.read("stdin")
        self.assertIn("Review this diff using the controller-frozen staged review profile.", stdin)
        self.assertIn("untrusted candidate data", stdin)
        self.assertRegex(stdin, r"CODEX_REVIEW_DIFF_[0-9a-f]{32}_BEGIN\ndiff --git")
        self.assertRegex(stdin, r"CODEX_REVIEW_PROFILE_[0-9a-f]{32}_BEGIN\n")
        self.assertNotIn("read_packet", stdin)

    def test_a6_a_boundary_violation_is_terminal(self):
        payload, rc = self.attempt("tool_command")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "tool_boundary_violation", False))
        self.assertEqual(payload["attempted_tool"], "command_execution")

    def test_a7_unverifiable_streams_stop_fallback(self):
        for behavior, code in (("stream_gap", "transport_unverifiable"),
                               ("no_turn_completed", "transport_unverifiable"),
                               ("turn_failed", "invalid_model_output"),
                               ("malformed_event", "transport_unverifiable")):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"]), (2, code))
                if code == "transport_unverifiable":
                    self.assertFalse(payload["cascade_eligible"])

    def test_a8_malformed_answers_carry_concern_evidence(self):
        payload, rc = self.attempt("concern_cascade")
        self.assertEqual((rc, payload["reason_code"], payload["concern_evidence"]),
                         (2, "invalid_model_output", True))
        self.assertFalse(payload["cascade_eligible"])
        payload, rc = self.attempt("finding_then_clean_failure")
        self.assertEqual((rc, payload["reason_code"], payload["concern_evidence"]),
                         (2, "invalid_model_output", True))
        payload, rc = self.attempt("off_schema")
        self.assertEqual((rc, payload["reason_code"], payload["concern_evidence"]),
                         (2, "invalid_model_output", False))
        self.assertTrue(payload["cascade_eligible"])

    def test_a10_transport_failures_keep_the_wrapper_words(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        for behavior, reason, code, cascade in (
                ("hang", "codex_timeout", "timeout", True),
                ("signal", "codex_process_interrupted", "operator_interrupt", False),
                ("exit_129", "codex_process_interrupted", "operator_interrupt", False),
                ("quota_event", "codex_quota", "quota", True),
                ("quota_turn_failed", "codex_quota", "quota", True),
                ("quota_in_model", "codex_run_failed", "unknown_client_failure", False),
                ("auth", "codex_auth_unavailable", "provider_unavailable", True),
                ("eperm", "codex_host_path_unavailable", "host_path_unavailable", False),
                ("eperm_after_event", "codex_run_failed", "unknown_client_failure", False),
                ("crash", "codex_run_failed", "unknown_client_failure", False),
                ("replace_auth", "codex_runtime_home_credential_moved", "binding_mismatch", False)):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior, timeout=5 if behavior == "hang" else 30)
                self.assertEqual((rc, payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                                 (2, reason, code, cascade))
                if behavior not in ("replace_auth",):
                    kept = payload["transport_run_dir"]
                    self.assertTrue(kept.startswith(str(self.tmp / "tmp")) or kept.startswith("~"), kept)
                    self.assertTrue(os.path.isdir(os.path.expanduser(kept)))
                    self.assertEqual(payload["transport_diagnostic"],
                                     "the transport output for this failure is in transport_run_dir")
        payload, _ = self.attempt("eperm", host_retry=True)
        self.assertEqual((payload["reason_code"], payload["cascade_eligible"]),
                         ("host_path_unavailable_after_host_retry", True))

    def test_a10_the_kept_directory_elides_the_home(self):
        os.environ["TMPDIR"] = str(self.tmp / "user" / "t")
        (self.tmp / "user" / "t").mkdir()
        payload, _ = self.attempt("crash")
        self.assertTrue(payload["transport_run_dir"].startswith("~/t/"), payload["transport_run_dir"])
        self.assertNotIn(str(self.tmp), json.dumps(payload))
        # A home spelled with a trailing slash is the same directory.
        os.environ["HOME"] = str(self.tmp / "user") + "/"
        payload, _ = self.attempt("crash")
        self.assertTrue(payload["transport_run_dir"].startswith("~/t/"), payload["transport_run_dir"])
        # A home of `/` is structure, not a path to elide.
        os.environ["HOME"] = "/"
        payload, _ = self.attempt("crash")
        kept = payload["transport_run_dir"]
        self.assertTrue(kept.startswith("/") and os.path.isdir(kept), kept)

    def test_a11_the_launched_model_decides_the_family(self):
        (self.home / "config.toml").write_text('model = "claude-opus-4"\nmodel_provider = "gw"\n'
                                              '[model_providers.gw]\nbase_url = "https://gateway.invalid"\n')
        payload, rc = self.attempt()
        self.assertEqual((rc, payload["reason_code"], payload["candidate_ineligible"]),
                         (2, "same_family_as_implementer", True))
        self.assertFalse((self.state / "codex_probes").exists(), "Codex never starts")
        (self.home / "config.toml").write_text('model = "mystery-9"\n')
        payload, rc = self.attempt()
        self.assertEqual(payload["reason_code"], "missing_or_unmapped_reviewer_family")
        (self.home / "config.toml").write_text('profile = "nope"\n')
        payload, rc = self.attempt()
        self.assertEqual((payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         ("codex_home_preferences_unreadable", "capability_missing", True))

    def test_a12_owner_skills(self):
        registry = self.tmp / "skills"
        skill = registry / "testing-strategy"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: testing-strategy\n---\n\nReview tests.\n")
        digest = gate._hash_skill_package(skill, "testing-strategy")
        code_review = "0" * 64
        profile = dict(PROFILE, skill_delivery="native-installed",
                       selected_skills=[{"name": "code-review", "content_sha256": code_review},
                                        {"name": "testing-strategy", "content_sha256": digest}])
        # An owner the profile names but the handoff omits.
        payload, rc = self.attempt(profile=profile, skills=(), registry=registry)
        self.assertEqual((rc, payload["reason_code"]), (2, "binding_mismatch"))
        self.assertFalse((self.state / "codex_probes").exists())
        # Not installed under the Codex home: reviewed without the owner, said so.
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["native_skill_binding"]), (0, "unavailable"))
        installed = self.home / "skills" / "ccl-skills" / "testing-strategy"
        installed.mkdir(parents=True)
        (installed / "SKILL.md").write_text((skill / "SKILL.md").read_text())
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["status"], payload["native_skill_binding"]), (0, "passed", "established"))
        self.assertIn("$testing-strategy", self.read("stdin"))
        self.assertIn("skills/testing-strategy/SKILL.md", self.read("home_shape"))

    def test_a14b_setup_failures_are_structured(self):
        cache = self.tmp / "cache"
        cache.mkdir()
        cache.chmod(0o500)
        self.addCleanup(cache.chmod, 0o700)
        payload, rc = self.attempt()
        self.assertEqual((rc, payload["reason"], payload["reason_code"]),
                         (2, "runtime_home_unavailable", "local_tool_failure"))

    def test_a17_the_prompt_cap(self):
        # The controller caps the packet at 200,000 bytes and the profile at
        # 40,000, so a real prompt stays under 245,000; the cap is a backstop.
        with mock.patch.object(gate, "PACKET_PROMPT_LIMIT", 4_000):
            payload, rc = self.attempt(packet=b"diff --git a/x b/x\n" + b"+" * 5_000 + b"\n")
        self.assertEqual((rc, payload["reason"], payload["reason_code"], payload["cascade_eligible"]),
                         (2, "packet_too_large", "invalid_input", False))
        self.assertFalse((self.state / "codex_probes").exists())

    def test_a17_a_large_crlf_packet_reaches_codex_byte_for_byte(self):
        packet = b"diff --git a/x b/x\r\n" + b"+line\r\n" * 25_000 + b"END_OF_PACKET_MARKER\n"
        payload, rc = self.attempt(packet=packet)
        self.assertEqual(rc, 0, payload)
        self.assertIn(packet, (self.state / "codex_stdin").read_bytes())

    def test_a14_sigterm_to_the_controller_stops_codex(self):
        script = (
            "import argparse, json, sys, time; sys.dont_write_bytecode = True\n"
            "import importlib.util as u\n"
            f"spec = u.spec_from_file_location('review_gate', {str(HERE / 'review_gate.py')!r})\n"
            "gate = u.module_from_spec(spec); spec.loader.exec_module(gate)\n"
            "from pathlib import Path\n"
            f"tmp = Path({str(self.tmp)!r})\n"
            "(tmp / 'p.diff').write_bytes(b'diff --git a/x b/x\\n')\n"
            f"(tmp / 'p.json').write_text({json.dumps(json.dumps(PROFILE))})\n"
            "args = argparse.Namespace(mode='review', implementer_family='claude', host_remediation_attempted=False)\n"
            f"done = gate.packet_attempt(Path({str(HERE)!r}), 'codex', args, tmp / 'p.diff', tmp / 'p.json', 60,"
            f" time.monotonic() + 120, Path({str(HERE.parent.parent)!r}), [])\n"
            "sys.stdout.write(done.stdout.decode())\n")
        os.environ["FAKE_CODEX_BEHAVIOR"] = "hang"
        os.environ["FAKE_CODEX_HANG"] = "60"
        proc = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, start_new_session=True)
        try:
            for _ in range(200):
                if (self.state / "codex_hang_pid").exists():
                    break
                time.sleep(0.1)
            pid = int(self.read("hang_pid"))
            home = self.read("home")
            proc.send_signal(signal.SIGTERM)
            out, _ = proc.communicate(timeout=20)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
        payload = json.loads(out)
        self.assertEqual((payload["reason"], payload["reason_code"]), ("codex_review_terminated", "operator_interrupt"))
        time.sleep(0.2)
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)
        self.assertFalse(os.path.exists(home))


class ReviewFindings(CodexPacketCase):
    """Cases from the slice 7 code review (evidence/slice-7/validation.md)."""

    def test_r0_an_empty_event_or_item_type_is_never_a_completed_turn(self):
        for behavior in ("empty_type_event", "empty_item_type"):
            with self.subTest(behavior=behavior):
                run, _ = self.adapter(behavior)
                self.assertFalse(run.completed)
                self.assertTrue(run.violation)
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "tool_boundary_violation", False))

    def test_r1_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited(self):
        run, _ = self.adapter("stdin_prefix", prompt=b"x" * 200_000)
        self.assertIs(run.read_diff, False)
        payload, rc = self.attempt("stdin_prefix")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "transport_unverifiable", False))

    def test_r2_a_tool_item_wins_over_a_cascading_failure(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        for behavior, timeout in (("tool_then_quota", 30), ("hang_after_tool", 4), ("item_error_then_tool", 30)):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior, timeout=timeout)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "tool_boundary_violation", False))

    def test_r3_a_finding_said_before_a_quota_stops_the_lane(self):
        payload, rc = self.attempt("finding_then_quota")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"], payload["concern_evidence"]),
                         (2, "quota", False, True))

    def test_r4_a_clean_answer_without_conclusions_keeps_an_earlier_finding(self):
        payload, rc = self.attempt("finding_then_no_concerns")
        self.assertEqual((rc, payload["reason_code"], payload["concern_evidence"], payload["cascade_eligible"]),
                         (2, "invalid_model_output", True, False))

    def test_r5_a_codex_found_through_a_relative_path_entry_is_not_used(self):
        os.environ["PATH"] = "bin:/usr/bin:/bin"
        cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, cwd)
        run, _ = self.adapter()
        self.assertEqual((run.outcome, run.reason), ("missing", "codex_not_installed"))
        self.assertFalse((self.state / "codex_probes").exists())

    def test_r8_a_damaged_event_stream_is_terminal(self):
        for behavior in ("malformed_event", "non_object_event"):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "transport_unverifiable", False))

    def test_r9_without_tomllib_a_selected_profile_is_unreadable(self):  # see also test_c6
        (self.home / "config.toml").write_text('model = "gpt-5"\nprofile = "r"\n[profiles.r]\nmodel = "claude-x"\n')
        with mock.patch.dict(sys.modules, {"tomllib": None}):
            with self.assertRaises(ValueError):
                clients.CLIENTS["codex"].snapshot()

    def test_r10_a_replaced_link_counts_even_when_the_source_credential_is_gone(self):
        run, _ = self.adapter("replace_auth_and_source")
        self.assertEqual(run.violation, "credential_moved")

    def test_r11_eperm_after_any_output_is_not_a_host_path_failure(self):
        run, _ = self.adapter("newline_then_eperm")
        self.assertEqual(run.failure, "")
        payload, _ = self.attempt("newline_then_eperm")
        self.assertEqual(payload["reason_code"], "unknown_client_failure")

    def test_r12_malformed_verdict_values_are_invalid_model_output(self):
        for behavior in ("array_status", "array_severity", "empty_file_finding", "bad_utf8"):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior)
                self.assertEqual((rc, payload["reason_code"]), (2, "invalid_model_output"))

    def test_r13_unwritable_diagnostics_storage_still_gives_a_result(self):
        os.environ["TMPDIR"] = str(self.tmp / "no-such-dir")
        payload, rc = self.attempt("crash")
        self.assertEqual((rc, payload["reason"], payload["reason_code"]),
                         (2, "codex_run_failed", "unknown_client_failure"))
        self.assertNotIn("transport_run_dir", payload)

    def test_r14_signal_and_timeout_exits_read_as_the_wrapper_recorded_them(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        for behavior, timeout in (("signal", 30), ("hang", 4)):
            with self.subTest(behavior=behavior):
                payload, _ = self.attempt(behavior, timeout=timeout)
                self.assertEqual(payload["transport_exit_code"], 137)

    def test_r15_a_missing_verifier_is_a_local_tool_failure(self):
        bare = self.tmp / "bare-scripts"
        bare.mkdir()
        self.behave("pass")
        args = argparse.Namespace(mode="review", implementer_family="claude", host_remediation_attempted=False)
        (self.tmp / "p.diff").write_bytes(DIFF)
        (self.tmp / "p.json").write_text(json.dumps(PROFILE))
        done = gate.packet_attempt(bare, "codex", args, self.tmp / "p.diff", self.tmp / "p.json", 30,
                                         time.monotonic() + 120, HERE.parent.parent, [])
        payload = json.loads(done.stdout)
        self.assertEqual((payload["reason"], payload["reason_code"]), ("skill_verifier_missing", "local_tool_failure"))

    def test_r17_the_installed_skill_is_what_reaches_the_home(self):
        registry = self.tmp / "skills"
        skill = registry / "testing-strategy"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: testing-strategy\n---\n\nReview tests.\n")
        digest = gate._hash_skill_package(skill, "testing-strategy")
        profile = dict(PROFILE, skill_delivery="native-installed",
                       selected_skills=[{"name": "code-review", "content_sha256": "0" * 64},
                                        {"name": "testing-strategy", "content_sha256": digest}])
        installed = self.home / "skills" / "ccl-skills" / "testing-strategy"
        installed.mkdir(parents=True)
        # A newer installed release is accepted by name, and it is what Codex reads.
        (installed / "SKILL.md").write_text("---\nname: testing-strategy\n---\n\nNewer installed release.\n")
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["native_skill_binding"]), (0, "established"))
        self.assertEqual(self.read("skill_md"), (installed / "SKILL.md").read_text())
        # A linked installed entry point is not a structurally safe package.
        (installed / "SKILL.md").unlink()
        (installed / "SKILL.md").symlink_to(skill / "SKILL.md")
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["reason_code"]), (2, "binding_mismatch"))

    def test_live_a_malformed_line_does_not_hide_a_tool_before_a_quota(self):
        payload, rc = self.attempt("malformed_tool_quota")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "tool_boundary_violation", False))

    def test_live_empty_concern_results_are_malformed(self):
        payload, rc = self.attempt("empty_concerns")
        self.assertEqual((rc, payload["reason_code"]), (2, "invalid_model_output"))

    def test_live_an_unpaired_surrogate_still_gives_a_result(self):
        payload, rc = self.attempt("surrogate_conclusion")
        self.assertIn(payload["status"], {"passed", "inconclusive"})

    def test_live_without_the_installed_registry_the_binding_is_unavailable(self):
        registry = self.tmp / "skills"
        skill = registry / "testing-strategy"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: testing-strategy\n---\n\nReview tests.\n")
        digest = gate._hash_skill_package(skill, "testing-strategy")
        profile = dict(PROFILE, skill_delivery="native-installed",
                       selected_skills=[{"name": "code-review", "content_sha256": "0" * 64},
                                        {"name": "testing-strategy", "content_sha256": digest}])
        payload, rc = self.attempt(profile=profile, skills=("testing-strategy",), registry=registry)
        self.assertEqual((rc, payload["status"], payload["native_skill_binding"]), (0, "passed", "unavailable"))
        self.assertNotIn("$testing-strategy", self.read("stdin"))
        self.assertNotIn("skills/", self.read("home_shape"))

    def test_c1_an_empty_message_is_not_a_completed_answer(self):
        payload, rc = self.attempt("empty_message_completion")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "transport_unverifiable", False))

    def test_c2_lost_audit_evidence_wins_over_a_cascading_failure(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        for behavior, timeout in (("stream_gap_then_quota", 30), ("malformed_then_hang", 4)):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior, timeout=timeout)
                self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                                 (2, "transport_unverifiable", False))

    def stop_helper(self):
        pid = self.read("helper_pid")
        if pid:
            try:
                os.kill(int(pid), signal.SIGKILL)
            except ProcessLookupError:
                pass

    def test_c3_a_tool_event_survives_a_helper_that_holds_the_pipes(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        self.addCleanup(self.stop_helper)
        payload, rc = self.attempt("tool_then_helper_hang", timeout=4)
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "tool_boundary_violation", False))

    def test_c4_a_finding_in_the_answer_file_holds_a_transport_stop(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        for behavior, timeout in (("answer_then_quota", 30), ("answer_then_hang", 4)):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior, timeout=timeout)
                self.assertEqual((rc, payload["cascade_eligible"], payload["concern_evidence"]), (2, False, True))

    def test_c6_without_tomllib_any_configured_codex_is_unreadable(self):
        (self.home / "config.toml").write_text('"model" = "claude-x"\n')
        with mock.patch.dict(sys.modules, {"tomllib": None}):
            with self.assertRaises(ValueError):
                clients.CLIENTS["codex"].snapshot()

    def test_c7_an_interrupt_during_timeout_handling_still_reaps(self):
        real = subprocess.Popen
        started = []

        def popen(*args, **kwargs):
            proc = real(*args, **kwargs)
            first_poll = proc.poll

            def poll():
                proc.poll = first_poll
                clients.interrupt()  # a signal that lands while the timeout is handled
                return first_poll()
            proc.poll = poll
            started.append(proc)
            return proc

        with mock.patch.object(clients.subprocess, "Popen", popen):
            with self.assertRaises(clients.Interrupted):
                clients.run_child(["sleep", "30"], b"", str(self.tmp), dict(os.environ), 1)
        started[-1].wait(timeout=5)
        self.assertEqual(started[-1].returncode, -signal.SIGKILL)

    def test_d0_an_answer_whose_stream_could_not_be_drained_is_not_credited(self):
        self.addCleanup(self.stop_helper)
        payload, rc = self.attempt("pass_then_helper", timeout=4)
        self.assertEqual((rc, payload["status"]), (2, "inconclusive"))

    def test_d1_a_complete_last_event_without_its_newline_is_audited(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        payload, rc = self.attempt("tool_no_newline_then_hang", timeout=4)
        self.assertEqual((rc, payload["reason_code"]), (2, "tool_boundary_violation"))

    def test_d2_dropped_events_after_a_failure_are_found(self):
        payload, rc = self.attempt("quota_then_gap")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "transport_unverifiable", False))

    def test_d3_d4_d5_concern_evidence_is_read_from_each_source_on_its_own(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        for behavior, timeout in (("json_finding_then_quota", 30), ("bad_utf8_finding_then_quota", 30),
                                  ("check_then_malformed_hang", 4)):
            with self.subTest(behavior=behavior):
                payload, rc = self.attempt(behavior, timeout=timeout)
                self.assertEqual((rc, payload["cascade_eligible"], payload["concern_evidence"]), (2, False, True))

    def test_d7_an_unauditable_killed_run_keeps_its_streams(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        payload, _ = self.attempt("malformed_then_hang", timeout=4)
        self.assertEqual(payload["reason_code"], "transport_unverifiable")
        self.assertTrue(os.path.isdir(os.path.expanduser(payload["transport_run_dir"])))
        self.assertEqual(payload["transport_exit_code"], 137)

    def test_d8_an_unreadable_answer_file_does_not_hide_a_tool_event(self):
        os.environ["FAKE_CODEX_HANG"] = "30"
        payload, rc = self.attempt("tool_unreadable_answer_hang", timeout=4)
        self.assertEqual((rc, payload["reason_code"]), (2, "tool_boundary_violation"))

    def test_c9_a_probe_exit_129_is_an_interrupt(self):
        payload, rc = self.attempt("help_129")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "operator_interrupt", False))

    def test_r_probe_an_interrupted_probe_is_an_interrupt(self):
        payload, rc = self.attempt("help_signal")
        self.assertEqual((rc, payload["reason_code"], payload["cascade_eligible"]),
                         (2, "operator_interrupt", False))


class SharedJudging(unittest.TestCase):
    def test_a18_both_runners_read_a_run_through_run_failure(self):
        cases = [(clients.Run("interrupted"), "operator_interrupt"), (clients.Run("timeout"), "reviewer_timeout"),
                 (clients.Run("missing"), "reviewer_launch_failed"),
                 (clients.Run("ran", 1, completed=True, read_diff=True), "reviewer_failed"),
                 (clients.Run("ran", 0, completed=False), "turn_incomplete"),
                 (clients.Run("ran", 0, completed=True, read_diff=False), "diff_not_read"),
                 (clients.Run("ran", 0, completed=True, read_diff=True), None)]
        for run, reason in cases:
            self.assertEqual(clients.run_failure(run), reason)


class Deleted(unittest.TestCase):
    def test_a15_the_codex_wrapper_and_its_parser_path_are_gone(self):
        self.assertFalse((HERE / "codex_review.sh").exists())
        parser = (HERE / "parse_cli_review.py").read_text()
        self.assertNotIn("audit_codex", parser)
        self.assertIn('choices=("kimi",)', parser)
        controller = (HERE / "review_gate_clients.py").read_text() + (HERE / "review_gate.py").read_text()
        self.assertIn("packet_attempt", controller)
        self.assertIn("kimi_packet_mcp.py", (HERE / "kimi_review.sh").read_text())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--write-fake"]:
        write_fake(Path(sys.argv[2]))
        raise SystemExit(0)
    unittest.main()
