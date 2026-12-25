"""Long-task CLI tests use a throwaway checkout and an offline host."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import long_session as relay

HERE = Path(__file__).resolve().parent
PLAN = "Count tiles. AC1 blue, AC2 green.\n- [ ] blue\n- [ ] green\n"

HOST = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
if args == ["--help"]:
    if not os.getenv("UNSUPPORTED"):
        flags = ("--session-id --resume --safe-mode --restricted --strict-mcp-config --tools "
                 "-p --print --setting-sources --permission-mode dontAsk --output-format "
                 "stream-json --verbose")
        print(flags.replace(os.getenv("MISSING", "none"), ""))
    sys.exit(0)
mode = "--resume" if "--resume" in args else "--session-id"
sid = args[args.index(mode)+1]
home = Path.home()
request = sys.stdin.read()
with (home / "calls").open("a") as stream:
    print(json.dumps([sid, mode, request, args]), file=stream)
item = json.loads(request.splitlines()[-1])["ordinal"]
if os.getenv("HOLD") and item == 2:
    import time
    (home / "started").touch()
    for _ in range(500):
        if (home / "release").exists():
            break
        time.sleep(0.02)
fault = os.getenv("FAULT")
if fault == "exit":
    sys.exit(1)
if fault == "edit":
    Path("input").write_text("during")
def emit(kind, **data):
    print(json.dumps(dict(type=kind, session_id=sid, **data)))
emit("system", subtype="init", tools=["Bash"] if fault=="tools" else [], mcp_servers=[])
usage = {"input_tokens":10,"output_tokens":5,"cache_read_input_tokens":10,
         "cache_creation_input_tokens":10}
emit("assistant", message={"usage":usage})
if fault=="wrong":
    sid = "wrong"
answer = "evidence 19" if fault != "long" else "y"*4000
boundary = os.getenv("BOUNDARY", "ready")
if boundary:
    answer = f"BOUNDARY {item} {boundary}\n" + answer
if fault == "empty":
    answer = f"BOUNDARY {item} finish\n"
emit("result", subtype="success", is_error=False, result=answer, num_turns=1,
     usage={"input_tokens":999}, modelUsage={"sample":{"contextWindow":100}})
'''


class Relay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.repo = self.home / "tree"
        self.repo.mkdir()
        self.env = dict(HOME=temp.name, PATH=temp.name + os.pathsep + os.environ["PATH"],
                        GIT_CONFIG_NOSYSTEM="1", LANG="C.UTF-8")
        host = self.home / "claude"
        host.write_text(HOST)
        host.chmod(0o700)
        self.plan = self.repo / "plan.md"
        self.plan.write_text(PLAN)
        self.source = self.repo / "input"
        self.source.write_text("base")
        self.git("init", "-q", "-b", "topic")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "base")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def cli(self, *args, ok=True, **env):
        result = subprocess.run([sys.executable, "-I", str(HERE / "long_session.py"), *args],
                                cwd=self.repo, env={**self.env, **env},
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.diagnostic = result.stderr
        return result.stdout

    def calls(self):
        return [json.loads(line) for line in (self.home / "calls").read_text().splitlines()]

    def test_original_index_needs_direct_read(self):
        task = self.repo / ".agent/task.yaml"
        task.parent.mkdir()
        for event in ("compact", "resume"):
            def start():
                data = json.dumps({"cwd": str(self.repo), "source": event})
                return subprocess.check_output(["bash", HERE / "session-start.sh"],
                                               cwd=self.repo, env=self.env,
                                               input=data, text=True, timeout=5)
            task.write_text("next: AC1\n")
            first = start()
            self.assertIn(".agent/task.yaml", first)
            task.write_text("next: AC2\n")
            self.assertEqual(first, start())
            self.assertEqual(task.read_text(), "next: AC2\n")
            self.source.write_text(event)
            self.assertNotEqual(first, start())
            self.source.write_text("base")

    def test_progress_in_startup(self):
        data = json.dumps({"cwd": str(self.repo), "source": "compact"})
        context = subprocess.check_output(["bash", HERE / "session-start.sh"],
                                          input=data, text=True, cwd=self.repo, env=self.env)
        self.assertIn("checkpoint", context)
        self.assertIn("pending", context)
        self.assertFalse((self.home / "calls").exists())

    def test_window_boundaries(self):
        usage = dict(input_tokens=28, output_tokens=2, cache_creation_input_tokens=2,
                     cache_read_input_tokens=3)
        for window, expected in ((100, True), (99, True), (101, False), (None, False), (0, False)):
            models = {"one": {"contextWindow": window}}
            self.assertEqual(relay.over_threshold(usage, models, 35), expected)
        self.assertFalse(relay.over_threshold(usage, {}, 35))
        self.assertFalse(relay.over_threshold({}, {"one": {"contextWindow": 1}}, 35))
        models = {"one": {"contextWindow": 100}, "helper": {"contextWindow": 200}}
        self.assertTrue(relay.over_threshold(usage, models, 35, "one"))
        self.assertFalse(relay.over_threshold(usage, models, 35, "helper"))
        self.assertFalse(relay.over_threshold(usage, models, 35))

    def test_busy_worktree_and_closed_preference(self):
        private = self.home / ".ccl-long-session"
        self.cli("on")
        with patch.object(relay, "HOME", private):
            with relay.lock(relay.digest(os.fsencode(self.repo)) + ".lock"):
                self.git("switch", "-qc", "other")
                self.cli("run", "plan.md", ok=False)
        self.assertFalse((self.home / "calls").exists())
        (private / "enabled").write_text("invalid")
        self.cli("run", "plan.md")
        self.assertEqual(self.calls()[-1][1], "--resume")

    def test_status_during_active_run(self):
        self.cli("run", "plan.md", "--one")
        private = self.home / ".ccl-long-session"
        record, = private.glob("*.json")
        state = json.loads(record.read_text())
        state.pop("checksum")
        state["pending"] = "00000000-0000-4000-8000-000000000002"
        record.write_text(json.dumps(dict(state, checksum=relay.checksum(state))))
        key = record.stem
        other = relay.digest(os.fsencode(self.repo) + b"\0" + os.fsencode(self.repo / "b.md"))
        (self.repo / "b.md").write_text(PLAN)
        with patch.object(relay, "HOME", private):
            # The plan's runner is active: the pending item is still shown, and
            # the worktree lock keeps it from being reconciled underneath the runner.
            with relay.owner(key):
                view = json.loads(self.cli("status", "plan.md", "--show-session"))
                self.assertEqual((view["running"], view["uncertain_item"], view["next"]),
                                 (True, 2, "green"))
                self.assertEqual(view["uncertain_session"], state["pending"])
            # The worktree lock alone blocks recovery, even for this plan's marker-free path.
            with relay.lock(relay.digest(os.fsencode(self.repo)) + ".lock"):
                for action in (("reconcile", "plan.md", "2", "done"), ("resume", "plan.md")):
                    self.cli(*action, ok=False)
                    self.assertIn("Worktree busy", self.diagnostic)
                self.assertFalse(json.loads(self.cli("status", "plan.md"))["running"])
            # Concurrent status readers do not see each other as the runner.
            reader = os.open(private / (key + ".task"), os.O_RDWR)
            try:
                fcntl.flock(reader, fcntl.LOCK_SH)
                self.assertFalse(json.loads(self.cli("status", "plan.md"))["running"])
            finally:
                os.close(reader)
            # Status has released the marker before its Git snapshot runs.
            free = []

            def probe_snapshot(plan_path, real=relay.snapshot):
                fd = os.open(private / (key + ".task"), os.O_RDWR)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    free.append(True)
                finally:
                    os.close(fd)
                return real(plan_path)
            cwd = os.getcwd()
            os.chdir(self.repo)
            self.addCleanup(os.chdir, cwd)
            with patch.object(relay, "snapshot", probe_snapshot), \
                    patch.object(sys, "argv", ["long_session.py", "status", "plan.md"]), \
                    patch("sys.stdout"):
                relay.main()
            self.assertEqual(free, [True])
            # A runner retries a briefly held marker, and gives up after its deadline.
            probe = os.open(private / (key + ".task"), os.O_RDWR)
            fcntl.flock(probe, fcntl.LOCK_EX)
            threading.Timer(0.2, os.close, (probe,)).start()
            with relay.owner(key):
                pass
            stuck = os.open(private / (key + ".task"), os.O_RDWR)
            try:
                fcntl.flock(stuck, fcntl.LOCK_EX)
                started = time.monotonic()
                with self.assertRaisesRegex(relay.Stop, "Task busy"):
                    with relay.owner(key):
                        pass
                self.assertLess(time.monotonic() - started, 8)
            finally:
                os.close(stuck)
            # Another plan's runner does not mark this one; before its first checkpoint
            # that plan still answers with the usual fields.
            with relay.owner(other):
                self.assertFalse(json.loads(self.cli("status", "plan.md"))["running"])
                view = json.loads(self.cli("status", "b.md", "--show-session"))
                self.assertEqual(view, dict(fresh=False, running=True, automatic=True, plan=None,
                                            boundary="unknown", results=[], pending=[],
                                            next=None, uncertain_item=None,
                                            uncertain_session=None))
                (private / (other + ".json")).write_text("null")
                self.cli("status", "b.md", ok=False)
                (private / (other + ".json")).unlink()
        view = json.loads(self.cli("status", "plan.md", "--show-session"))
        self.assertEqual((view["running"], view["uncertain_item"]), (False, 2))
        # Status on an unknown plan creates no marker; a damaged marker fails without hanging.
        (self.repo / "c.md").write_text(PLAN)
        self.cli("status", "c.md", ok=False)
        self.assertEqual(sorted(p.stem for p in private.glob("*.task")), sorted((key, other)))
        os.mkfifo(private / (other + ".task.fifo"))
        os.replace(private / (other + ".task.fifo"), private / (other + ".task"))
        self.cli("status", "b.md", ok=False)
        self.assertIn("Invalid task marker", self.diagnostic)
        (private / (other + ".task")).unlink()
        os.link(private / "preferences", private / (other + ".task"))
        for action in (("status", "b.md"), ("run", "b.md")):
            self.cli(*action, ok=False)
            self.assertIn("Invalid task marker", self.diagnostic)
        self.assertEqual(len(self.calls()), 1)

    def test_replay_corrupt_record_and_wrong_task(self):
        (self.repo / "other.md").write_text(PLAN)
        self.cli("run", "plan.md", "--one")
        self.cli("resume", "other.md", ok=False)
        record, = (self.home / ".ccl-long-session").glob("*.json")
        state = json.loads(record.read_text())
        state["results"] = ["altered"]
        record.write_text(json.dumps(state))
        self.cli("resume", "plan.md", ok=False)
        record.write_text("null")
        for action in ("run", "resume", "status"):
            self.cli(action, "plan.md", ok=False)
        self.assertEqual(len(self.calls()), 1)

    def test_mid_run_stop_and_view(self):
        self.cli("run", "plan.md", "--one")
        self.plan.unlink()
        status = json.loads(self.cli("status", "plan.md"))
        self.assertFalse(status["fresh"])
        self.assertEqual(status["results"], ["evidence 19"])

    def test_empty_and_fenced_checklists(self):
        self.plan.write_text("~~~text\n- [ ] example only\n~~~\n- [x] already reviewed\n")
        self.assertEqual(json.loads(self.cli("run", "plan.md"))["pending"], [])
        self.assertFalse((self.home / "calls").exists())

    def test_backtick_inline_code_does_not_hide_tasks(self):
        plan = "\x60\x60\x60make test\x60\x60\x60 passed\n" + PLAN
        plan += "\x60\x60\x60\x60sh\n\x60\x60\x60\n- [ ] example\n\x60\x60\x60\x60\n"
        self.assertEqual(relay.checklist(plan), ["blue", "green"])

    def test_same_session_sends_only_new_work(self):
        self.plan.write_text("X" * 100000 + "\n" + PLAN + "- [ ] red\n")
        self.cli("off")
        self.cli("run", "plan.md", "--one")
        self.cli("resume", "plan.md", FAULT="exit", ok=False)
        self.cli("reconcile", "plan.md", "2", "verified green")
        self.cli("resume", "plan.md")
        first, second, third = self.calls()
        self.assertIn("Count tiles", first[2])
        for call in (second, third):
            self.assertLess(len(call[2]), 1000)
            self.assertNotIn("evidence 19", call[2])
        self.assertIn("verified green", third[2])
        self.assertIn("red", third[2])

    def test_oversize_handoff_keeps_current_session(self):
        self.plan.write_text("X" * (128 * 1024 - 2000) + "\n" + PLAN)
        self.cli("run", "plan.md", "--one", FAULT="long")
        self.cli("resume", "plan.md")
        first, second = self.calls()
        self.assertEqual(second[:2], [first[0], "--resume"])
        self.assertLess(len(second[2]), 1000)

    def test_large_manual_answer_can_be_shortened_before_resume(self):
        self.plan.write_text("X" * (100 * 1024) + "\n" + PLAN)
        self.cli("run", "plan.md", FAULT="exit", ok=False)
        self.cli("reconcile", "plan.md", "1", "Y" * (30 * 1024), ok=False)
        self.assertEqual(json.loads(self.cli("status", "plan.md"))["uncertain_item"], 1)
        self.cli("reconcile", "plan.md", "1", "short checked result")
        self.cli("resume", "plan.md")
        self.assertIn("short checked result", self.calls()[-1][2])

    def test_check_longest_encoded_item_before_delivery(self):
        self.plan.write_text(PLAN + "- [ ] " + '"' * 40000)
        self.cli("run", "plan.md", ok=False)
        self.assertFalse((self.home / "calls").exists())

    def test_no_delivery_without_host_capabilities(self):
        self.cli("run", "plan.md", UNSUPPORTED="1", ok=False)
        for missing in ("--setting-sources", "--verbose", "dontAsk", "stream-json"):
            self.cli("run", "plan.md", MISSING=missing, ok=False)
        self.assertFalse((self.home / "calls").exists())

    def test_fallback_when_only_session_creation_unsupported(self):
        self.cli("run", "plan.md", "--one")
        self.cli("resume", "plan.md", MISSING="--session-id")
        self.assertEqual(self.calls()[-1][:2], [self.calls()[0][0], "--resume"])

    def test_nested_checkout_diagnostic(self):
        self.git("init", "-q", "nested")
        result = subprocess.run([sys.executable, "-I", str(HERE / "long_session.py"),
                                 "run", "plan.md"], cwd=self.repo, env=self.env,
                                capture_output=True, text=True, timeout=10)
        self.assertIn("nested", result.stderr)
        self.assertFalse((self.home / "calls").exists())

    def test_bound_stdout_before_exit(self):
        child = subprocess.Popen([sys.executable, "-c",
                                  "import time; print('x'*5000, flush=True); time.sleep(1)"],
                                 stdout=subprocess.PIPE)
        with patch.object(relay, "MAX_RECORD", 128), self.assertRaises(relay.Stop):
            relay.collect(child)
        self.assertLess(child.returncode, 0)

    def test_timeout_and_interrupt_reap_child(self):
        for fault in (KeyboardInterrupt(), subprocess.TimeoutExpired("host", 300)):
            child = Mock()
            child.poll.return_value = None
            with patch("select.select", side_effect=fault), self.assertRaises(type(fault)):
                relay.collect(child)
            child.kill.assert_called_once()
            child.wait.assert_called_once()

    def test_removed_session_cannot_become_a_new_start(self):
        self.cli("off")
        self.cli("run", "plan.md", "--one")
        record, = (self.home / ".ccl-long-session").glob("*.json")
        state = json.loads(record.read_text())
        state["session"] = None
        state.pop("checksum")
        state["checksum"] = relay.checksum(state)
        record.write_text(json.dumps(state))
        self.cli("resume", "plan.md", ok=False)
        self.assertEqual(len(self.calls()), 1)

    def test_threshold_and_single_takeover(self):
        self.cli("run", "plan.md", BOUNDARY="READY")
        first, second = self.calls()
        self.assertNotEqual(first[0], second[0])
        for expected in ("AC2", "evidence 19", "green"):
            self.assertIn(expected, second[2])
        self.assertEqual(second[3][second[3].index("--tools")+1], "")
        self.assertTrue({"--restricted", "--safe-mode", "--strict-mcp-config"} <= set(second[3]))
        self.cli("run", "plan.md", ok=False)
        self.cli("resume", "plan.md", ok=False)
        self.assertEqual(len(self.calls()), 2)

    def test_task_off_survives_global_on(self):
        self.cli("这次不要自动切换会话", "plan.md")
        self.cli("开启自动会话接力")
        self.cli("run", "plan.md", "--one")
        self.assertEqual(json.loads(self.cli("status", "plan.md"))["next"], "green")
        self.cli("resume", "plan.md")
        first, second = self.calls()
        self.assertEqual(second[:2], [first[0], "--resume"])

    def test_global_off_overrides_checkpoint_then_on(self):
        self.cli("run", "plan.md", "--one")
        self.cli("关闭自动会话接力")
        self.cli("resume", "plan.md")
        self.assertEqual(self.calls()[-1][1], "--resume")
        self.cli("on")
        (self.repo / "other.md").write_text(PLAN)
        self.cli("task-off", "other.md")
        self.cli("task-reset", "other.md")
        self.cli("run", "other.md")
        self.assertEqual(self.calls()[-1][1], "--session-id")

    def test_changed_dirty_bytes_invalidate_evidence(self):
        self.source.write_text("A")
        self.cli("run", "plan.md", "--one")
        self.source.write_text("B")
        self.cli("resume", "plan.md", ok=False)
        self.assertFalse(json.loads(self.cli("status", "plan.md"))["fresh"])
        self.assertEqual(len(self.calls()), 1)

    def test_untrusted_plan_and_invalid_input(self):
        (self.repo / "link.md").symlink_to(self.plan)
        for plan in ("link.md", "../claude", "missing"):
            self.cli("run", plan, ok=False)
        self.cli("run", "plan.md", "--threshold", "0", ok=False)
        self.assertFalse((self.home / "calls").exists())

    def test_unknown_outcome_requires_manual_reconciliation(self):
        self.cli("run", "plan.md", FAULT="exit", ok=False)
        self.cli("resume", "plan.md", ok=False)
        self.assertEqual(len(self.calls()), 1)
        self.cli("reconcile", "plan.md", "1", "checked locally")
        self.cli("reconcile", "plan.md", "1", "duplicate", ok=False)
        self.cli("resume", "plan.md")
        self.assertIn("checked locally", self.calls()[-1][2])

    def test_manual_answer_invalidates_previous_boundary(self):
        self.plan.write_text(PLAN + "- [ ] yellow\n")
        self.cli("run", "plan.md", "--one")
        self.cli("resume", "plan.md", FAULT="exit", ok=False)
        self.cli("reconcile", "plan.md", "2", "verified")
        self.cli("resume", "plan.md")
        first, failed, third = self.calls()
        self.assertNotEqual(failed[0], first[0])
        self.assertEqual(third[:2], [first[0], "--resume"])
        self.assertIn("verified", third[2])

    def test_prompt_shows_each_allowed_first_line_and_no_placeholder(self):
        self.cli("run", "plan.md", "--one", BOUNDARY="dependent")
        self.cli("resume", "plan.md", "--one", BOUNDARY="dependent")
        calls = self.calls()
        self.assertEqual([call[1] for call in calls], ["--session-id", "--resume"])
        for n, call in enumerate(calls, 1):
            self.assertEqual([line for line in call[2].splitlines() if "BOUNDARY" in line],
                             [f"BOUNDARY {n} {word}" for word in ("ready", "dependent", "finish", "unknown")])

    def test_whole_task_and_dependency_veto(self):
        for i, boundary in enumerate(("dependent", "finish", "", "unknown", "invalid",
                                      "LABEL\nready", "LABEL ready")):
            name = f"task{i}.md"
            (self.repo / name).write_text(PLAN)
            status = json.loads(self.cli("run", name, "--one", BOUNDARY=boundary))
            self.assertEqual(status["boundary"], boundary if i < 2 else "unknown")
            self.cli("resume", name)
            first, second = self.calls()[-2:]
            self.assertEqual(second[:2], [first[0], "--resume"])
            self.assertIn("whole plan", first[2])

    def test_machine_limit_and_invalid_setting(self):
        self.assertEqual(self.cli("parallel").strip(), "16")
        self.cli("parallel", "22")
        self.cli("parallel", "0", ok=False)
        self.assertEqual(self.cli("parallel").strip(), "22")
        (self.home / ".ccl-long-session" / "parallel").write_text("null")
        self.cli("run", "plan.md")
        self.assertIn("parallel", self.diagnostic)
        self.assertEqual(self.calls()[-1][1], "--resume")

    def test_no_answer_is_not_progress(self):
        self.cli("run", "plan.md", FAULT="empty", ok=False)
        self.assertEqual(json.loads(self.cli("status", "plan.md"))["uncertain_item"], 1)

    def test_failed_start_returns_capacity(self):
        self.cli("parallel", "1")
        private = self.home / ".ccl-long-session"
        state = dict(session="old", due=True, boundary="ready", results=["blue"], plan=PLAN)
        slot = relay.AutomaticSlot()
        self.addCleanup(slot.close)
        with patch.object(relay, "HOME", private), patch.object(relay, "check_host", return_value=True), \
                patch.object(subprocess, "Popen", side_effect=OSError):
            relay.turn(self.plan, "case", private / "record", state, ["blue", "green"], slot)
            self.assertIsNone(slot.fd)
            self.assertIsNone(state["pending"])

    def test_inherited_descriptor_cannot_reserve_after_normal_exit(self):
        self.cli("parallel", "1")
        with patch.object(relay, "HOME", self.home / ".ccl-long-session"):
            slot = relay.AutomaticSlot()
            self.addCleanup(slot.close)
            self.assertTrue(slot.admit())
            inherited = os.dup(slot.fd)
            self.addCleanup(os.close, inherited)
            slot.close()
            self.assertTrue(slot.admit())

    def test_sixteen_slots_and_lowering_limit_retain_owners(self):
        self.cli("parallel")
        private = self.home / ".ccl-long-session"
        unrelated = private / "active-notes"
        unrelated.write_text("keep")
        with patch.object(relay, "HOME", private):
            slots = [relay.AutomaticSlot() for _ in range(17)]
            try:
                for slot in slots[:-1]:
                    self.assertTrue(slot.admit())
                self.assertFalse(slots[-1].admit())
                self.cli("parallel", "1")
                self.assertFalse(slots[0].admit())
                for slot in slots[:-2]:
                    slot.close()
                self.assertFalse(slots[-1].admit())
                self.assertTrue(slots[-2].admit())
                self.assertEqual(unrelated.read_text(), "keep")
            finally:
                for slot in slots:
                    slot.close()

    def test_auto_limit_across_checkouts_allows_manual_start_and_live_raise(self):
        self.cli("parallel", "1")
        worker = subprocess.Popen([sys.executable, "-I", str(HERE / "long_session.py"),
                                   "run", "plan.md"], cwd=self.repo, env={**self.env, "HOLD": "1"},
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                if (self.home / "started").exists() or worker.poll() is not None:
                    break
                time.sleep(0.02)
            self.assertTrue((self.home / "started").exists())
            view = json.loads(self.cli("status", "plan.md"))
            self.assertEqual((view["running"], view["uncertain_item"], view["next"]),
                             (True, 2, "green"))
            other = self.home / "other"
            self.git("clone", "-q", ".", str(other))
            self.repo = other
            self.cli("run", "plan.md")
            first, second = self.calls()[-2:]
            self.assertEqual(first[1], "--session-id")
            self.assertEqual(second[:2], [first[0], "--resume"])
            self.cli("parallel", "2")
            (other / "more.md").write_text(PLAN + "- [ ] orange\n")
            self.cli("run", "more.md")
            self.assertEqual([call[1] for call in self.calls()[-3:]], ["--session-id"] * 3)
            self.cli("parallel", "1")
        finally:
            (self.home / "release").touch()
            worker.wait(timeout=10)
        self.assertEqual(worker.returncode, 0)
        (other / "again.md").write_text(PLAN)
        self.cli("run", "again.md")
        self.assertEqual(self.calls()[-1][1], "--session-id")

    def test_invalid_receipt_or_mid_turn_edit(self):
        for fault in ("tools", "wrong", "edit"):
            name = fault + ".md"
            (self.repo / name).write_text(PLAN)
            self.cli("run", name, FAULT=fault, ok=False)
            self.cli("resume", name, ok=False)
        self.assertEqual(len(self.calls()), 3)
        status = json.loads(self.cli("status", "edit.md"))
        self.assertNotIn(self.calls()[-1][0], json.dumps(status))
        self.assertEqual(status["results"], [])
        self.assertEqual(status["unverified_answer"], "evidence 19")
        private = json.loads(self.cli("status", "edit.md", "--show-session"))
        self.assertEqual(private["uncertain_session"], self.calls()[-1][0])


if __name__ == "__main__":
    unittest.main()
