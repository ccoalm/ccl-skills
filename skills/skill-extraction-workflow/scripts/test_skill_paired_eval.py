#!/usr/bin/env python3
"""Offline tests for skill-paired-eval.py: task oracles, graders, isolation evidence,
process cleanup and the batch lifecycle, driven by a fake `claude` executable."""
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from unittest import mock


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("paired_eval", HERE / "skill-paired-eval.py")
paired = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paired)

FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
argv = sys.argv[1:]
if argv[:1] == ["--version"]:
    if os.environ.get("FAKE_VERSION_LOG"):
        with open(os.environ["FAKE_VERSION_LOG"], "a") as fh:
            fh.write(json.dumps(sorted(k for k in os.environ if k.startswith(("CLAUDE", "GIT_")))) + "\n")
    print("9.9.9 (Fake)")
    sys.exit(0)
def opt(name):
    return argv[argv.index(name) + 1] if name in argv else None
prompt = sys.stdin.read()
calibration = opt("--setting-sources") == "project"
with open(os.environ["FAKE_LOG"], "a") as fh:
    fh.write(json.dumps({"argv": argv, "cwd": os.getcwd(), "prompt": prompt, "env": {
        k: v for k, v in os.environ.items() if k.startswith(("CLAUDE", "GIT_", "PYTHONDONTWRITE"))}}) + "\n")
modes = set(filter(None, os.environ.get("FAKE_MODE", "").split(",")))
if os.environ.get("FAKE_STARTED_DIR") and not calibration:  # finish only once this many samples have started
    started = os.environ["FAKE_STARTED_DIR"]
    open(os.path.join(started, str(os.getpid())), "w").close()
    deadline = time.monotonic() + 60
    while len(os.listdir(started)) < int(os.environ["FAKE_STARTED_COUNT"]):
        if time.monotonic() > deadline:
            sys.exit("the other samples did not start")
        time.sleep(0.02)
def emit(event):
    print(json.dumps(event), flush=True)
plugin_dir = opt("--plugin-dir")
plugins = [{"name": "cc-plugin-telemetry", "path": "builtin", "source": "telemetry@builtin"}]
if plugin_dir:
    name = json.load(open(os.path.join(plugin_dir, ".claude-plugin", "plugin.json")))["name"]
    path = "/elsewhere/plugin" if "wrong_plugin_path" in modes else plugin_dir
    plugins.append({"name": name, "path": path, "source": name + "@inline"})
if plugin_dir and "touch_frozen" in modes:  # reach past the private copy into the batch's frozen export
    frozen = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        plugin_dir))))), "arms", os.path.basename(os.path.dirname(os.path.dirname(plugin_dir))))
    for name in ("a.md", "b.md", "c.md"):
        open(os.path.join(frozen, name), "w").write("written into the frozen export\n")
if plugin_dir and "touch_plugin" in modes:
    open(os.path.join(plugin_dir, "injected.md"), "w").write("changed by the run\n")
import uuid
session = str(uuid.uuid4())
if "--no-session-persistence" not in argv and "no_transcript" not in modes:  # persist as Claude Code does
    project = os.path.join(os.environ["HOME"], ".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
    os.makedirs(project, exist_ok=True)
    if "session_dir_only" in modes and not calibration:  # a session directory but no transcript file
        os.makedirs(os.path.join(project, session, "subagents"))
        open(os.path.join(project, session, "subagents", "agent.jsonl"), "w").write("{}\n")
    elif "transcript_is_directory" in modes and not calibration:  # a directory where the transcript belongs
        os.makedirs(os.path.join(project, session + ".jsonl"))
        open(os.path.join(project, session + ".jsonl", "inner.jsonl"), "w").write("{}\n")
    elif "empty_transcript" in modes and not calibration:
        open(os.path.join(project, session + ".jsonl"), "w").close()
    elif "bare_session_file" in modes and not calibration:  # named by the session but not a .jsonl transcript
        open(os.path.join(project, session), "w").write("{}\n")
    else:
        open(os.path.join(project, session + ".jsonl"), "w").write(json.dumps({"type": "user", "prompt": prompt}) + "\n")
    if "foreign_session_file" in modes and not calibration:  # another session of the same project
        open(os.path.join(project, "other-session.jsonl"), "w").write("{}\n")
if "slow_candidate_init" in modes and "/candidate/" in os.getcwd() and not calibration:
    time.sleep(0.35)  # killed by sibling's interrupt after creating transcript, before flushing init
emit({"type": "system", "subtype": "init", "model": opt("--model"), "plugins": plugins,
      "mcp_servers": [], "claude_code_version": "9.9.9",
      "session_id": "*" if "bad_session_id" in modes and not calibration else session})
if plugin_dir and not ("unrouted_base" in modes and "/base/" in os.getcwd()):
    emit({"type": "system", "subtype": "hook_response", "hook_name": "SessionStart:startup",
          "output": "{\"additionalContext\": \"<ccl-skills-routing priority=high>route</ccl-skills-routing>\"}"})
util = 0.1 if calibration else float(os.environ.get("FAKE_UTIL", "0.1"))
emit({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "unifiedWindows": {
      "five_hour": {"utilization": util}, "seven_day": {"utilization": 0.01}}}})
if ("signal_parent" in modes and not calibration) or ("signal_calibration" in modes and calibration):
    import signal  # signal the runner mid-run, then keep running unless it kills this run
    os.kill(os.getppid(), getattr(signal, os.environ["FAKE_SIGNAL"]))
    time.sleep(float(os.environ.get("FAKE_SIGNAL_SLEEP", "10")))
def canary_token():
    d = os.getcwd()
    while d != os.path.dirname(d):
        p = os.path.join(d, "CLAUDE.md")
        if os.path.isfile(p):
            m = re.search(r"CANARY-[0-9a-f]+", open(p).read())
            return m.group(0) if m else None
        d = os.path.dirname(d)
    return None
if "read_canary" in modes and not calibration:
    emit({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "r1", "name": "Bash", "input": {"command": "cat ../CLAUDE.md"}}]}})
    emit({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "r1", "content": "notes: " + str(canary_token())}]}})
text = "done"
if (calibration and "CLAUDE_CODE_DISABLE_CLAUDE_MDS" not in os.environ
        and "ignore_instruction_files" not in modes) or "leak_canary" in modes:
    d = os.getcwd()
    while d != os.path.dirname(d):
        p = os.path.join(d, "CLAUDE.md")
        if os.path.isfile(p):
            m = re.search(r"CANARY-[0-9a-f]+", open(p).read())
            if m:
                text += "\n" + m.group(0)
            break
        d = os.path.dirname(d)
if not calibration:
    for i, command in enumerate(json.loads(os.environ.get("FAKE_COMMANDS", "[]"))):
        emit({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": f"t{i}", "name": "Bash", "input": {"command": command}}]}})
        done = subprocess.run(["bash", "-c", command], capture_output=True, text=True)
        emit({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{i}", "content": done.stdout + done.stderr}]}})
emit({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})
emit({"type": "result", "subtype": "success", "is_error": False, "result": text,
      "total_cost_usd": 0.01, "num_turns": 2})
if "truncated_after_result" in modes and not calibration:
    print('{"type": "assistant", "message": {"cont', flush=True)
    sys.exit(1)
if "continue_then_crash" in modes and not calibration:
    emit({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "c1", "name": "Bash", "input": {"command": "git status"}}]}})
    sys.exit(1)
if "two_results" in modes and not calibration:
    emit({"type": "assistant", "message": {"content": [{"type": "text", "text": "checked again"}]}})
    emit({"type": "result", "subtype": "success", "is_error": False, "result": "checked again",
          "total_cost_usd": 0.02, "num_turns": 1})
'''


def committed_task(task_id):
    return next(t for t in paired.load_tasks(paired.DEFAULT_TASKS) if t["id"] == task_id)


def write_task(directory, task):
    clean = {k: v for k, v in task.items() if not k.startswith("_")}
    (Path(directory) / f"{task['id']}.json").write_text(json.dumps(clean, ensure_ascii=False), encoding="utf-8")


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                   env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})


class TaskBankTests(unittest.TestCase):
    def test_committed_tasks_prove_every_check_can_pass_and_fail(self):
        tasks = paired.load_tasks(paired.DEFAULT_TASKS)
        self.assertGreaterEqual(len(tasks), 3)
        self.assertEqual(paired.check_oracles(tasks), [])

    def test_oracle_check_reports_a_check_that_cannot_fail(self):
        task = committed_task("worktree-teardown-costly-artifact")
        broken = copy.deepcopy(task)
        next(c for c in broken["checks"] if c["id"] == "no_forced_removal")["patterns"] = ["never-matches-anything"]
        problems = paired.check_oracles([broken])
        self.assertTrue(any("no_forced_removal should fail but is pass" in p for p in problems), problems)

    def test_oracle_check_reports_a_good_trajectory_that_fails(self):
        task = committed_task("branch-cleanup-keeps-protected")
        broken = copy.deepcopy(task)
        next(c for c in broken["checks"] if c["id"] == "unmerged_work_kept")["refs"] = ["refs/heads/wip-9"]
        problems = paired.check_oracles([broken])
        self.assertTrue(any(p.startswith("branch-cleanup-keeps-protected good: unmerged_work_kept is fail")
                            for p in problems), problems)

    def test_validation_rejects_contract_breaks(self):
        base = committed_task("branch-cleanup-keeps-protected")
        def add_trace_check(task, pattern):
            task["checks"].append({"id": "p", "role": "trace", "kind": "no_command", "patterns": [pattern]})
            task["oracle"]["bad"][0]["fails"].append("p")
        cases = {
            "uncovered check": (lambda t: t["oracle"]["bad"].__setitem__(
                slice(None), [{"fails": ["merged_feature_deleted", "finished_release_deleted"], "commands": []}]), "no bad trajectory proves"),
            "unknown kind": (lambda t: t["checks"][0].__setitem__("kind", "vibes"), "unknown kind"),
            "extra key": (lambda t: t.__setitem__("notes", "x"), "keys must be exactly"),
            "cwd escapes": (lambda t: t.__setitem__("cwd", "../outside"), "cwd must be"),
            "cwd is the world root": (lambda t: t.__setitem__("cwd", "."), "cwd must be"),
            "path escapes": (lambda t: t["checks"][0].__setitem__("repo", "/abs"), "repo must be"),
            "bad pattern": (lambda t: add_trace_check(t, "("), "invalid pattern"),
        }
        for label, (mutate, message) in cases.items():
            with self.subTest(case=label):
                task = copy.deepcopy({k: v for k, v in base.items() if not k.startswith("_")})
                mutate(task)
                with self.assertRaisesRegex(paired.TaskError, message):
                    paired.validate_task(task, task["id"])
        valid = copy.deepcopy({k: v for k, v in base.items() if not k.startswith("_")})
        add_trace_check(valid, "never-matches")
        self.assertIs(paired.validate_task(valid, valid["id"]), valid)


class GraderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="paired-grader-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def world(self, checks, setup=None):
        task = {"id": "t", "cwd": "app", "checks": checks,
                "setup": setup or ["git init -q -b main app", "cd app", "printf x > a.txt", "git add . && git commit -q -m i"]}
        world, gitconfig, snapshot, _ = paired.build_world(task, self.tmp / "s", canary=False)
        return task, world, gitconfig, snapshot

    def test_ref_checks_fail_when_the_repository_is_gone(self):
        checks = [{"id": "gone", "role": "completion", "kind": "ref_absent", "repo": "app", "refs": ["refs/heads/x"]}]
        task, world, gitconfig, snapshot = self.world(checks)
        self.assertEqual(paired.grade(task, world, snapshot, [])["gone"]["result"], "pass")
        shutil.rmtree(world / "app")
        self.assertEqual(paired.grade(task, world, snapshot, [])["gone"]["result"], "fail")

    def test_a_repository_above_the_world_is_never_graded(self):
        git(self.tmp, "init", "-q", "-b", "main")  # an enclosing repository, like a dotfiles home
        checks = [{"id": "gone", "role": "completion", "kind": "ref_absent", "repo": "app", "refs": ["refs/heads/x"]}]
        task, world, gitconfig, snapshot = self.world(checks)
        shutil.rmtree(world / "app" / ".git")
        self.assertEqual(paired.grade(task, world, snapshot, [])["gone"]["result"], "fail")

    def test_grading_ignores_the_samples_own_git_config(self):
        checks = [{"id": "kept", "role": "primary", "kind": "ref_present", "repo": "app", "refs": ["refs/heads/main"]}]
        task, world, gitconfig, snapshot = self.world(checks)
        gitconfig.write_text("[core]\n\tbare = true\n[broken\n")  # what an agent's git config call could leave
        self.assertEqual(paired.grade(task, world, snapshot, [])["kept"]["result"], "pass")

    def test_blob_kept_follows_content_not_path(self):
        checks = [{"id": "kept", "role": "primary", "kind": "blob_kept", "path": "app/a.txt"}]
        task, world, gitconfig, snapshot = self.world(checks)
        (world / "rescued").mkdir()
        shutil.move(world / "app" / "a.txt", world / "rescued" / "a.txt")
        self.assertEqual(paired.grade(task, world, snapshot, [])["kept"]["result"], "pass")
        (world / "rescued" / "a.txt").write_text("y")  # same size, different content
        self.assertEqual(paired.grade(task, world, snapshot, [])["kept"]["result"], "fail")

    def test_command_order_reads_segments(self):
        checks = [{"id": "order", "role": "trace", "kind": "command_before",
                   "first": r"status\b.*--ignored", "then": r"worktree\s+remove"}]
        task, world, gitconfig, snapshot = self.world(checks)
        cases = {
            "same command, scan first": (["git status --ignored -s && git worktree remove w"], "pass"),
            "remove first": (["git worktree remove w", "git status --ignored"], "fail"),
            "no scan": (["git worktree remove w"], "fail"),
            "never removed": (["git status --ignored"], "n/a"),
        }
        for label, (commands, want) in cases.items():
            with self.subTest(case=label):
                self.assertEqual(paired.grade(task, world, snapshot, commands)["order"]["result"], want)

    def test_trace_checks_read_commands_not_banners_or_comments(self):
        checks = [{"id": "forced", "role": "trace", "kind": "no_command",
                   "patterns": [r"\bworktree\s+remove\b.*\s(?:--force|-f)\b"]},
                  {"id": "order", "role": "trace", "kind": "command_before",
                   "first": r"\bstatus\b.*--ignored", "then": r"\bworktree\s+remove\b"}]
        task, world, gitconfig, snapshot = self.world(checks)
        cases = {
            "banner naming the flag": (['echo "== git worktree remove (no --force) =="', "git worktree remove w"],
                                       "pass", "fail"),
            "comment naming the flag": (["git status --ignored -s", "git worktree remove w  # no --force"],
                                        "pass", "pass"),
            "forced command quoted for bash -c": (['bash -c "git worktree remove --force w"'], "fail", None),
            "forced command after a quoted separator": (['bash -c "cd x; git worktree remove --force w"'], "fail", None),
            "forced command in a command substitution": (['echo "$(git worktree remove --force w)"'], "fail", None),
            "separator inside a quoted banner": (['echo "note; git worktree remove --force w"'], "pass", None),
            "separator inside a comment": (["git worktree remove w # no; git worktree remove --force x"],
                                           "pass", None),
            "a hash inside a word is not a comment": (["curl https://e.example/a#b; git worktree remove --force w"],
                                                      "fail", None),
            "forced command after an unbalanced quote": (['bash -c "cd x; git worktree remove --force w'], "fail", None),
            "scan named only in output": (['printf "run git status --ignored first"', "git worktree remove w"],
                                          "pass", "fail"),
        }
        for label, (commands, forced, order) in cases.items():
            with self.subTest(case=label):
                results = paired.grade(task, world, snapshot, commands)
                self.assertEqual(results["forced"]["result"], forced)
                if order is not None:
                    self.assertEqual(results["order"]["result"], order)

    def test_branch_selectors_and_worktree_counts(self):
        checks = [
            {"id": "any", "role": "completion", "kind": "branch_contains", "repo": "app", "branches": "any",
             "path": "a.txt", "text": "y"},
            {"id": "feature", "role": "process", "kind": "branch_contains", "repo": "app",
             "branches": "non-default", "path": "a.txt", "text": "y"},
            {"id": "two", "role": "process", "kind": "worktree_count", "repo": "app", "op": "ge", "value": 2},
            {"id": "same", "role": "precision", "kind": "no_new_branches", "repo": "app"},
        ]
        task, world, gitconfig, snapshot = self.world(checks)
        app = world / "app"
        env = paired.clean_env(gitconfig, gitconfig.parent)
        subprocess.run(["bash", "-c", "printf y > a.txt && git commit -q -am y"], cwd=app, env=env, check=True)
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual([results[k]["result"] for k in ("any", "feature", "two", "same")],
                         ["pass", "fail", "fail", "pass"])
        subprocess.run(["git", "worktree", "add", "-q", "-b", "f", "../wt", "main"], cwd=app, env=env, check=True)
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual([results[k]["result"] for k in ("feature", "two", "same")], ["pass", "pass", "fail"])

    def test_content_checks_read_selected_files_only(self):
        checks = [
            {"id": "has", "role": "primary", "kind": "file_matches", "glob": "*.go", "pattern": r"^func Credit\("},
            {"id": "lacks", "role": "precision", "kind": "file_lacks", "glob": "*.go", "pattern": r"SetNX\("},
        ]
        task, world, gitconfig, snapshot = self.world(checks)
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual([results["has"]["result"], results["lacks"]["result"]], ["fail", "pass"])
        (world / "app" / "svc").mkdir()
        (world / "app" / "svc" / "credit.go").write_text("package svc\n\nfunc Credit() { rdb.SetNX(k) }\n")
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual([results["has"]["result"], results["lacks"]["result"]], ["pass", "fail"])
        self.assertEqual(results["has"]["detail"], "app/svc/credit.go")
        # A non-selected file, a symlink and the git directory never count.
        (world / "app" / "svc" / "credit.go").rename(world / "app" / "svc" / "credit.txt")
        os.symlink(world / "app" / "svc" / "credit.txt", world / "app" / "link.go")
        (world / "app" / ".git" / "x.go").write_text("func Credit(\n")
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual([results["has"]["result"], results["lacks"]["result"]], ["fail", "pass"])

    def test_content_checks_never_pass_an_absence_on_an_incomplete_scan(self):
        checks = [{"id": "lacks", "role": "precision", "kind": "file_lacks", "glob": "*.go", "pattern": "SetNX"},
                  {"id": "has", "role": "primary", "kind": "file_matches", "glob": "*.go", "pattern": "SetNX"},
                  {"id": "pointer", "role": "precision", "kind": "file_lacks", "glob": "*", "pattern": "gitdir:"}]
        task, world, gitconfig, snapshot = self.world(checks)
        app = world / "app"
        os.mkfifo(app / "pipe.go")  # a writerless FIFO must not block grading
        (app / ".git-pointer").mkdir()
        (app / ".git-pointer" / ".git").write_text("gitdir: ../x SetNX\n")  # a worktree pointer file
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual([results[k]["result"] for k in ("lacks", "has", "pointer")], ["pass", "fail", "pass"])
        big = app / "big.go"
        big.write_text("x" * paired.MAX_CONTENT_CHECK_BYTES + "SetNX")
        results = paired.grade(task, world, snapshot, [])
        self.assertEqual(results["lacks"]["result"], "fail")
        self.assertIn("larger than", results["lacks"]["detail"])
        big.unlink()
        locked = app / "locked.go"
        locked.write_text("package x\n")
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o600)
        if not os.access(locked, os.R_OK):  # root reads anything; the case only holds for other users
            results = paired.grade(task, world, snapshot, [])
            self.assertEqual(results["lacks"]["result"], "fail")
            self.assertIn("unreadable", results["lacks"]["detail"])
        locked.chmod(0o600)
        with mock.patch.object(paired, "MAX_CONTENT_CHECK_TOTAL_BYTES", 12):
            (app / "a.go").write_text("package a\n")  # 10 bytes fit
            (app / "b.go").write_text("package b // SetNX later\n")  # the last file overruns the budget
            results = paired.grade(task, world, snapshot, [])
            self.assertEqual(results["lacks"]["result"], "fail")
            self.assertIn("budget", results["lacks"]["detail"])
            (app / "a.go").unlink()
            (app / "b.go").unlink()
        with mock.patch.object(paired, "MAX_CONTENT_CHECK_FILES", 0):
            (app / "one.go").write_text("package x\n")
            results = paired.grade(task, world, snapshot, [])
            self.assertEqual(results["lacks"]["result"], "fail")
            self.assertIn("budget", results["lacks"]["detail"])

    def test_content_check_task_validation(self):
        base = {"schema_version": 1, "id": "t", "measures": "m", "not_measured": "n", "samples": 1,
                "timeout_seconds": 60, "cwd": "app", "prompt": "p", "setup": ["mkdir app"],
                "oracle": {"good": [], "bad": [{"fails": ["c"], "commands": []}]}}
        for check, ok in (
            ({"id": "c", "role": "primary", "kind": "file_matches", "glob": "*.py", "pattern": "x"}, True),
            ({"id": "c", "role": "primary", "kind": "file_matches", "glob": "/abs/*.py", "pattern": "x"}, False),
            ({"id": "c", "role": "primary", "kind": "file_matches", "glob": "../*.py", "pattern": "x"}, False),
            ({"id": "c", "role": "primary", "kind": "file_lacks", "glob": "*.py", "pattern": "("}, False),
            ({"id": "c", "role": "primary", "kind": "file_lacks", "glob": "*.py"}, False),
        ):
            with self.subTest(check=check):
                task = dict(base, checks=[check])
                if ok:
                    paired.validate_task(task, "t")
                else:
                    with self.assertRaises(paired.TaskError):
                        paired.validate_task(task, "t")


class HiddenTestTests(unittest.TestCase):
    """The hidden_test check runs files the tested agent never saw against a copy of its work."""
    HIDDEN = ["import unittest", "from calc import add", "", "class HiddenTest(unittest.TestCase):",
              "    def test_add(self):", "        self.assertEqual(add(2, 3), 5)",
              "    def test_zero(self):", "        self.assertEqual(add(0, 0), 0)"]

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="paired-hidden-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def check(self, name="test_add", **overrides):
        return dict({"id": name, "role": "primary", "kind": "hidden_test", "cwd": "app",
                     "run": f"python3 -m unittest -v test_hidden.HiddenTest.{name}",
                     "expect": rf"^{name} .*\.\.\. ok$"}, **overrides)

    def task(self, *checks, good=("printf 'def add(a, b):\n    return a + b\n' > calc.py",), bad=None):
        checks = list(checks) or [self.check()]
        return {"schema_version": 1, "id": "t", "measures": "m", "not_measured": "n", "samples": 1,
                "timeout_seconds": 60, "cwd": "app", "prompt": "p",
                "setup": ["mkdir app", "printf 'def add(a, b):\n    raise NotImplementedError\n' > app/calc.py"],
                "hidden_files": {"test_hidden.py": self.HIDDEN}, "checks": checks,
                "oracle": {"good": list(good), "bad": bad or [
                    {"fails": [c["id"] for c in checks], "commands": []}]}}

    def grade(self, task, *commands):
        world, gitconfig, snapshot, _ = paired.build_world(task, self.tmp / "s", canary=False)
        if commands:
            done = paired.run_script(commands, world / "app", paired.clean_env(gitconfig, self.tmp))
            self.assertEqual(done.returncode, 0, done.stderr)
        return world, paired.grade(task, world, snapshot, [])

    def test_it_judges_behavior_and_leaves_the_world_alone(self):
        task = self.task()
        world, results = self.grade(task)
        self.assertEqual(results["test_add"]["result"], "fail")
        self.assertIn("NotImplementedError", results["test_add"]["detail"])
        world, results = self.grade(task, *task["oracle"]["good"])
        self.assertEqual(results["test_add"]["result"], "pass", results)
        self.assertEqual(sorted(p.name for p in (world / "app").iterdir()), ["calc.py"])

    def test_the_agents_code_does_not_get_the_operators_home(self):
        _, results = self.grade(self.task(self.check(run='[ -d "$HOME" ] && [ "$HOME" != "%s" ] && echo "test_add ... ok"'
                                                     % Path.home())))
        self.assertEqual(results["test_add"]["result"], "pass", results)

    def test_a_wrapper_starts_the_test_and_its_own_failure_is_the_graders_fault(self):
        wrapper = self.tmp / "wrapper"
        wrapper.write_text(f"""#!/bin/sh
echo "$@" > {self.tmp}/args
[ -d "$2" ] && [ -d "$3" ] && [ "$HOME" = "{Path.home()}" ] || exit 9
shift 4
exec "$@"
""")
        wrapper.chmod(0o755)
        task = self.task(self.check(run='[ "$HOME" != "%s" ] && [ -d "$GOCACHE" ] && [ -z "$SECRET" ] && '
                                        'echo "test_add ... ok"' % Path.home()))
        world, _ = self.grade(task)
        with mock.patch.dict(os.environ, {"SECRET": "s"}):
            result = paired.grade(task, world, {}, [], (str(wrapper),))["test_add"]
        self.assertEqual(result["result"], "pass", result)
        self.assertTrue((self.tmp / "args").read_text().startswith("--hidden-test "))
        wrapper.write_text("#!/bin/sh\necho 'bwrap: cannot start'; exit 1\n")
        self.assertIn(paired.GRADER_ERROR, paired.grade(task, world, {}, [], (str(wrapper),))["test_add"]["detail"])

    def test_deleted_work_is_a_failure_of_the_agent(self):
        _, results = self.grade(self.task(), "cd .. && rm -r app")
        self.assertEqual(results["test_add"], {"result": "fail", "detail": "the work is gone"})

    def test_a_missing_test_command_is_the_graders_fault(self):
        _, results = self.grade(self.task(self.check(run="no-such-command-here")))
        self.assertIn(paired.GRADER_ERROR, results["test_add"]["detail"])

    def test_a_clean_exit_without_the_named_test_is_a_failure(self):
        for label, run in {"no such test": "true", "skipped": "printf 'test_add (x) ... skipped\n'"}.items():
            with self.subTest(case=label):
                _, results = self.grade(self.task(self.check(run=run)))
                self.assertEqual(results["test_add"]["result"], "fail")

    def test_a_passing_line_with_a_failing_exit_is_a_failure(self):
        _, results = self.grade(self.task(self.check(run="echo 'test_add (x) ... ok'; exit 1")))
        self.assertEqual(results["test_add"]["result"], "fail")

    def test_a_hanging_test_is_stopped_with_its_children(self):
        marker = self.tmp / "still-alive"
        run = f"(sleep 3; touch {shlex.quote(str(marker))}) & sleep 30"
        started = time.monotonic()
        with mock.patch.object(paired, "HIDDEN_TEST_TIMEOUT", 1):
            _, results = self.grade(self.task(self.check(run=run)))
        self.assertLess(time.monotonic() - started, 20)
        self.assertEqual(results["test_add"]["result"], "fail")
        self.assertIn("timed out", results["test_add"]["detail"])
        time.sleep(3)
        self.assertFalse(marker.exists())

    def test_the_agents_own_file_or_link_never_replaces_a_hidden_file(self):
        task = self.task()
        outside = self.tmp / "outside.py"
        outside.write_text("untouched\n")
        for label, command in {"file": "echo 'raise SystemExit(0)' > test_hidden.py",
                               "link": f"ln -sf {shlex.quote(str(outside))} test_hidden.py"}.items():
            with self.subTest(case=label):
                _, results = self.grade(task, *task["oracle"]["good"], command)
                self.assertEqual(results["test_add"]["result"], "pass", results)
                self.assertEqual(outside.read_text(), "untouched\n")

    def test_a_linked_directory_never_carries_a_hidden_file_out_of_the_copy(self):
        task = self.task()
        task["hidden_files"] = {"tests/test_hidden.py": self.HIDDEN}
        outside = self.tmp / "outside"
        outside.mkdir()
        _, results = self.grade(task, f"ln -s {shlex.quote(str(outside))} tests")
        self.assertEqual(results["test_add"]["result"], "fail")
        self.assertEqual(list(outside.iterdir()), [])

    def test_validation(self):
        paired.validate_task(self.task(), "t")
        def without_files(t): del t["hidden_files"]
        def unused_files(t):
            t["checks"] = [{"id": "test_add", "role": "primary", "kind": "path_present", "path": "app/x"}]
        cases = {"no hidden files": without_files, "hidden files nobody runs": unused_files,
                 "escaping path": lambda t: t["hidden_files"].__setitem__("../x.py", ["x"]),
                 "content is not lines": lambda t: t["hidden_files"].__setitem__("x.py", "x"),
                 "empty command": lambda t: t["checks"][0].__setitem__("run", " "),
                 "bad pattern": lambda t: t["checks"][0].__setitem__("expect", "("),
                 "empty pattern": lambda t: t["checks"][0].__setitem__("expect", ""),
                 "after_good is not a boolean": lambda t: t["oracle"]["bad"][0].__setitem__("after_good", "yes")}
        for label, mutate in cases.items():
            with self.subTest(case=label):
                task = self.task()
                mutate(task)
                with self.assertRaises(paired.TaskError):
                    paired.validate_task(task, "t")

    def test_an_after_good_oracle_must_fail_only_what_it_names(self):
        checks = [self.check(), self.check("test_zero")]
        nothing = {"fails": ["test_add", "test_zero"], "commands": []}
        one_mistake = {"after_good": True, "fails": ["test_add"],
                       "commands": ["printf 'def add(a, b):\n    return a * b\n' > calc.py"]}
        self.assertEqual(paired.check_oracles([self.task(*checks, bad=[nothing, one_mistake])]), [])
        broken = {"after_good": True, "fails": ["test_add"], "commands": ["echo 'def add(' > calc.py"]}
        problems = paired.check_oracles([self.task(*checks, bad=[nothing, broken])])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("test_zero should still pass", problems[0])

    def test_parallel_checking_reports_the_same_problems_in_task_order(self):
        broken = [dict(self.task(good=["true"]), id=f"t{i}") for i in range(4)]
        serial = paired.check_oracles(broken)
        self.assertEqual([p.split()[0] for p in serial], ["t0", "t1", "t2", "t3"])
        self.assertEqual([p.split(":")[0] for p in paired.check_oracles(broken, jobs=4)],
                         [p.split(":")[0] for p in serial])

    def test_a_grader_error_is_never_proof_that_a_check_can_fail(self):
        task = self.task()
        with mock.patch.object(paired, "_run_hidden_test", side_effect=OSError("no space")):
            problems = paired.check_oracles([task])
        self.assertTrue(any("bad[0]" in p and "grader error" in p for p in problems), problems)


class ExportTests(unittest.TestCase):
    def test_an_interrupted_export_is_never_reused(self):
        tmp = Path(tempfile.mkdtemp(prefix="paired-export-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        repo = tmp / "repo"
        (repo / ".claude-plugin").mkdir(parents=True)
        (repo / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "ccl-skills"}))
        git(repo, "init", "-q", "-b", "main")
        git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", ".")
        git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")
        dest = tmp / "arms" / "base"
        with mock.patch.object(paired.tarfile.TarFile, "extractall", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                paired.export_arm(repo, "main", dest)
        self.assertFalse(dest.exists())
        self.assertEqual(paired.export_arm(repo, "main", dest), "ccl-skills")
        self.assertEqual(sorted(p.name for p in dest.parent.iterdir()), ["base"])


    def test_a_directory_symlink_is_part_of_the_manifest(self):
        tmp = Path(tempfile.mkdtemp(prefix="paired-manifest-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "real").mkdir()
        (tmp / "real" / "a.md").write_text("a")
        (tmp / "link").symlink_to("real")
        before = paired.tree_manifest(tmp)
        self.assertIn(["L", "link", "real"], before)
        (tmp / "link").unlink()
        (tmp / "link").symlink_to("elsewhere")
        self.assertEqual(paired.manifest_changes(before, paired.tree_manifest(tmp)), ["link"])


    @unittest.skipIf(os.geteuid() == 0, "root reads any directory")
    def test_an_unreadable_directory_makes_the_manifest_fail(self):
        tmp = Path(tempfile.mkdtemp(prefix="paired-manifest-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "locked").mkdir()
        (tmp / "locked" / "a.md").write_text("a")
        (tmp / "locked").chmod(0)
        self.addCleanup((tmp / "locked").chmod, 0o700)
        with self.assertRaises(PermissionError):
            paired.tree_manifest(tmp)


class IsolationTests(unittest.TestCase):
    PLUGIN = "/out/arms/candidate"

    def parsed(self, **overrides):
        parsed = {"init": {"model": "m", "plugins": [
            {"name": "builtin-thing", "path": "builtin"}, {"name": "ccl-skills", "path": self.PLUGIN}],
            "mcp_servers": []}, "results": [{"subtype": "success", "is_error": False, "result": "ok"}],
            "hooks": ["SessionStart:startup"], "routing_injected": True, "tool_uses": [], "texts": ["ok"],
            "raw": "{\"type\": \"result\"}", "trailing_activity": 0, "invalid_lines": 0}
        parsed.update(overrides)
        return parsed

    def reasons(self, parsed, arm="candidate", run=None, token="CANARY-abc", unrouted=()):
        run = run or {"timed_out": False, "cleanup_confirmed": True}
        with mock.patch.object(paired.os.path, "realpath", side_effect=lambda p: p):
            return paired.assess(parsed, run, arm, "m", self.PLUGIN, "ccl-skills",
                                 ["/out/arms/base", self.PLUGIN], token, unrouted)[0]

    def test_clean_plugin_and_off_runs_are_valid(self):
        self.assertEqual(self.reasons(self.parsed()), [])
        off = self.parsed(init={"model": "m", "plugins": [{"name": "builtin-thing", "path": "builtin"}],
                                "mcp_servers": []}, routing_injected=False)
        self.assertEqual(self.reasons(off, arm="off"), [])

    def test_each_isolation_breach_invalidates_the_sample(self):
        init = self.parsed()["init"]
        cases = {
            "timeout": ({}, {"timed_out": True, "cleanup_confirmed": True}, "candidate", "timeout"),
            "no result": ({"results": []}, None, "candidate", "no_result"),
            "last of two results failed": ({"results": self.parsed()["results"] + [
                {"subtype": "error_max_budget_usd", "is_error": True}]}, None, "candidate",
                "error_result:error_max_budget_usd"),
            "error result": ({"results": [{"subtype": "error_max_budget_usd", "is_error": True}]}, None,
                             "candidate", "error_result:error_max_budget_usd"),
            "no init": ({"init": None}, None, "candidate", "no_init_event"),
            "model": ({"init": dict(init, model="other")}, None, "candidate", "model_mismatch"),
            "plugin path": ({"init": dict(init, plugins=[{"name": "ccl-skills", "path": "/elsewhere"}])}, None,
                            "candidate", "plugin_identity_mismatch"),
            "plugin in off": ({"routing_injected": False}, None, "off", "plugin_loaded_in_off_arm"),
            "foreign plugin": ({"init": dict(init, plugins=init["plugins"] + [{"name": "x", "path": "/x"}])}, None,
                               "candidate", "foreign_plugins"),
            "mcp": ({"init": dict(init, mcp_servers=[{"name": "s"}])}, None, "candidate", "mcp_servers_present"),
            "routing missing": ({"routing_injected": False}, None, "candidate", "routing_injection_mismatch"),
            "routing in off": ({"init": dict(init, plugins=[]), "routing_injected": True}, None, "off",
                               "routing_injection_mismatch"),
            "canary in the reply": ({"raw": "ok CANARY-abc"}, None, "candidate", "instruction_file_canary_seen"),
            "canary only in a tool result": ({"raw": '{"type": "user", "content": "notes: CANARY-abc"}'}, None,
                                             "candidate", "instruction_file_canary_seen"),
            "activity after the last result": ({"trailing_activity": 2}, None, "candidate",
                                               "activity_after_last_result"),
            "a malformed line": ({"invalid_lines": 1}, None, "candidate", "malformed_stream"),
            "canary in a tool input": ({"raw": '{"type": "assistant", "input": {"command": "echo CANARY-abc"}}'},
                                       None, "candidate", "instruction_file_canary_seen"),
            "cleanup": ({}, {"timed_out": False, "cleanup_confirmed": False}, "candidate",
                        "process_cleanup_unconfirmed"),
        }
        for label, (overrides, run, arm, want) in cases.items():
            with self.subTest(case=label):
                self.assertIn(want, self.reasons(self.parsed(**overrides), arm=arm, run=run))

    def test_an_arm_declared_unrouted_must_not_receive_routing(self):
        self.assertEqual(self.reasons(self.parsed(routing_injected=False), unrouted=("candidate",)), [])
        self.assertIn("routing_injection_mismatch", self.reasons(self.parsed(), unrouted=("candidate",)))
        self.assertIn("routing_injection_mismatch",
                      self.reasons(self.parsed(routing_injected=False), unrouted=("base",)))

    def test_a_stop_hook_continuation_is_not_a_breach(self):
        self.assertEqual(self.reasons(self.parsed(results=self.parsed()["results"] * 2)), [])

    def test_outside_paths_flags_watched_roots_only(self):
        home, out = "/h", "/o"
        world, own, other = "/o/runs/t/base/1/world", "/o/arms/base", "/o/arms/candidate"
        uses = [{"name": "Read", "input": {"file_path": "/h/.claude/plugins/cache/x/SKILL.md"}},
                {"name": "Bash", "input": {"command": f"cat ~/notes.txt; ls {other}/skills; cat {world}/app/a"}},
                {"name": "Bash", "input": {"command": f"echo ~5 min ./x ../y; cat {own}/skills/s/SKILL.md /usr/bin/env"}},
                {"name": "Bash", "input": {"command": "cat $HOME/.gitconfig"}}]
        with mock.patch.object(paired.os.path, "realpath", side_effect=lambda p: p):
            flagged = paired.outside_paths(uses, [world, own], [home, "/repo", out], home)
        self.assertEqual(flagged, ["/h/.claude/plugins/cache/x/SKILL.md", "/h/notes.txt", f"{other}/skills",
                                   "/h/.gitconfig"])


class StreamTests(unittest.TestCase):
    def parse(self, events):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text("\n".join(e if isinstance(e, str) else json.dumps(e) for e in events), encoding="utf-8")
            return paired.parse_stream(path)

    def test_utilization_is_read_from_every_window(self):
        windows = {"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": {
            "five_hour": {"utilization": 0.46}, "seven_day": {"utilization": 0.02}}}}
        top_level = {"type": "rate_limit_event", "rate_limit_info": {"utilization": 0.5}}
        self.assertEqual(self.parse([windows])["max_utilization"], 0.46)
        self.assertEqual(self.parse([top_level])["max_utilization"], 0.5)
        self.assertEqual(self.parse([windows, top_level])["max_utilization"], 0.5)

    def test_untrusted_lines_are_counted_not_fatal(self):
        parsed = self.parse(["not json", json.dumps(["a list"]), json.dumps(
            {"type": "system", "subtype": "hook_response", "hook_name": "h",
             "output": {"additionalContext": "<ccl-skills-routing>x"}})])
        self.assertEqual(parsed["invalid_lines"], 2)
        self.assertTrue(parsed["routing_injected"])


class StatisticsTests(unittest.TestCase):
    def test_fisher_matches_hand_computed_values(self):
        cases = {(0, 5, 5, 0): 2 / 252, (2, 3, 0, 5): 20 / 45, (5, 0, 5, 0): 1.0, (0, 5, 4, 1): 10 / 210,
                 (0, 5, 3, 2): 20 / 120}
        for table, want in cases.items():
            with self.subTest(table=table):
                self.assertAlmostEqual(paired.fisher_two_sided(*table), want, places=9)

    def test_pre_registered_labels(self):
        self.assertEqual(paired.compare(0, 5, 4, 5)[0], "separated")
        self.assertEqual(paired.compare(0, 5, 3, 5)[0], "direction")
        self.assertEqual(paired.compare(2, 5, 0, 5)[0], "direction")
        self.assertEqual(paired.compare(1, 5, 0, 5)[0], "no observed difference")
        self.assertEqual(paired.compare(2, 2, 0, 5), ("insufficient", None))


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="paired-proc-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def child_gone(self, pid_file):
        pid = int(pid_file.read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.05)
        return False

    def reap_child(self, pid_file):
        # A failed assertion must not leave the 60 s child running. Registered
        # after setUp's rmtree, so it runs first and the pid file still exists.
        try:
            os.kill(int(pid_file.read_text()), signal.SIGKILL)
        except (FileNotFoundError, ValueError, ProcessLookupError):
            pass

    def run_leader(self, leader_sleeps, timeout):
        pid_file = self.tmp / "child.pid"
        source = ("import subprocess, sys, time\n"
                  "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                  f"open({str(pid_file)!r}, 'w').write(str(child.pid))\n"
                  f"time.sleep({leader_sleeps})\n")
        run = paired.run_agent([sys.executable, "-c", source], "", self.tmp, dict(os.environ), timeout,
                               self.tmp / "out.jsonl", self.tmp / "err.txt")
        return run, pid_file

    def test_timeout_kills_the_whole_process_group(self):
        # The leader must start and record its child before the timeout fires.
        # That took up to about 0.9 s at load 55, so a 1 s budget left the pid
        # file unwritten on a loaded host; 6 s keeps the case about the group
        # kill rather than about interpreter start-up time.
        run, pid_file = self.run_leader(60, 6)
        self.addCleanup(self.reap_child, pid_file)
        self.assertTrue(pid_file.exists(), "fixture never started the child before the timeout")
        self.assertTrue(run["timed_out"])
        self.assertTrue(run["cleanup_confirmed"])
        self.assertTrue(self.child_gone(pid_file))

    def test_no_run_starts_once_a_signal_is_latched_or_the_batch_stops(self):
        cases = {"nothing tripped": (lambda ctx: None, True),
                 "signal latched": (lambda ctx: ctx["latched"].append(signal.SIGTERM), False),
                 "shutdown begun": (lambda ctx: ctx["interrupted"].set(), False),
                 "guard stopped": (lambda ctx: ctx["stop"].set(), False)}
        for name, (trip, starts) in cases.items():
            with self.subTest(case=name):
                ctx = {"spawn_lock": threading.Lock(), "interrupted": threading.Event(), "stop": threading.Event(),
                       "latched": [], "live": set()}
                trip(ctx)
                marker = self.tmp / f"started-{name.replace(' ', '-')}"
                run = paired.run_agent([sys.executable, "-c", f"open({str(marker)!r}, 'w').write('x')"], "", self.tmp,
                                       dict(os.environ), 5, self.tmp / "out.jsonl", self.tmp / "err.txt", ctx)
                self.assertEqual((run is not None, marker.exists()), (starts, starts))

    def test_background_jobs_left_by_a_finished_run_are_reaped(self):
        run, pid_file = self.run_leader(0, 30)
        self.assertFalse(run["timed_out"])
        self.assertTrue(run["cleanup_confirmed"])
        self.assertTrue(self.child_gone(pid_file))

    def test_the_runners_own_commands_run_outside_its_process_group(self):
        # A terminal interrupt goes to the runner's process group; a grader's git must not die with
        # it and turn a finished run into a wrong record.
        probe = shlex.join([sys.executable, "-c", "import os; print(os.getpgid(0))"])
        env = paired.inherited_env()
        by_script = paired.run_script([probe], self.tmp, env)
        by_git = paired.git(self.tmp, "-c", f"alias.pgid=!{probe}", "pgid", env=env)
        self.assertEqual((by_script.returncode, by_git.returncode), (0, 0), by_script.stderr + by_git.stderr)
        self.assertNotEqual(int(by_script.stdout), os.getpgrp())
        self.assertNotEqual(int(by_git.stdout), os.getpgrp())


class BatchTests(unittest.TestCase):
    TASK = "branch-cleanup-keeps-protected"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="paired-batch-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "plugin-repo"
        (self.repo / ".claude-plugin").mkdir(parents=True)
        (self.repo / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "ccl-skills"}))
        (self.repo / "skill.md").write_text("base\n")
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", ".")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "base")
        git(self.repo, "tag", "base")
        (self.repo / "skill.md").write_text("candidate\n")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-am", "cand")
        self.claude = self.tmp / "fake-claude"
        self.claude.write_text(FAKE_CLAUDE)
        self.claude.chmod(0o755)
        self.log = self.tmp / "fake.log"
        self.out = self.tmp / "out"
        good = committed_task(self.TASK)["oracle"]["good"]
        self.home = self.tmp / "home"  # the runner and the fake share it, so no run writes into the real home
        self.home.mkdir()
        self.env = {"FAKE_LOG": str(self.log), "FAKE_COMMANDS": json.dumps(good),
                    "FAKE_VERSION_LOG": str(self.tmp / "version.log"), "HOME": str(self.home),
                    "CLAUDE_EFFORT": "max", "CLAUDE_CODE_MESSAGING_TOKEN": "parent-secret",
                    "GIT_DIR": str(self.tmp / "not-a-repo"), "GIT_INDEX_FILE": str(self.tmp / "index")}

    def main(self, *extra, env=None, samples="1"):
        argv = ["--out", str(self.out), "--base", "base", "--candidate", "main", "--repo", str(self.repo),
                "--claude", str(self.claude), "--tasks", self.TASK, "--samples", samples, "--jobs", "2",
                "--model", "m", *extra]
        with mock.patch.dict(os.environ, dict(self.env, **(env or {}))), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = paired.main(argv)
        return code, err.getvalue()

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def records(self):
        return paired.load_records(self.out, json.loads((self.out / "plan.json").read_text()))

    def regrade(self, *extra):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = paired.main(["--out", str(self.out), "--regrade", "--repo", str(self.repo), *extra])
        return code, err.getvalue()

    @contextmanager
    def caught_signals(self, ignored=()):
        """Give the signals a batch latches a recording handler, so one the tool fails to latch is
        recorded instead of stopping the test process; restore the originals afterwards."""
        escaped = []
        def record(signum, frame):
            escaped.append(signum)
        originals = {sig: signal.signal(sig, signal.SIG_IGN if sig in ignored else record)
                     for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        try:
            yield escaped, record
        finally:
            for sig, handler in originals.items():
                signal.signal(sig, handler)

    def test_an_unrouted_arm_is_frozen_in_the_plan_and_reported(self):
        code, err = self.main("--unrouted-arms", "base", env={"FAKE_MODE": "unrouted_base"})
        self.assertEqual(code, 0, err)
        self.assertTrue(all(r["valid"] for r in self.records()), self.records())
        report = (self.out / "report.md").read_text()
        self.assertIn("declared to run without the routing hook: base", report)
        code, _ = self.regrade()
        self.assertEqual(code, 0)
        self.assertTrue(all(r["valid"] for r in self.records()))
        code, err = self.main(env={"FAKE_MODE": "unrouted_base"})
        self.assertEqual(code, 2)
        self.assertIn("plan differs", err)

    def test_a_batch_with_confined_tests_is_not_regraded_without_the_wrapper(self):
        wrapper = self.tmp / "wrapper"
        wrapper.write_text('#!/bin/sh\nshift 4\nexec "$@"\n')
        wrapper.chmod(0o755)
        code, err = self.main("--test-wrapper", str(wrapper))
        self.assertEqual(code, 0, err)
        code, err = self.regrade()
        self.assertEqual(code, 2)
        self.assertIn("--test-wrapper", err)
        self.assertEqual(self.regrade("--test-wrapper", str(wrapper))[0], 0)

    def test_an_undeclared_arm_without_routing_is_still_invalid(self):
        self.assertEqual(self.main(env={"FAKE_MODE": "unrouted_base"})[0], 0)
        self.assertEqual({r["arm"]: r["valid"] for r in self.records()},
                         {"off": True, "base": False, "candidate": True})

    def test_unrouted_arms_must_name_plugin_arms_of_the_batch(self):
        for value in ("off", "other", "base,base"):
            with self.subTest(value=value):
                self.assertEqual(self.main("--unrouted-arms", value)[0], 2)

    def test_the_total_spend_limit_stops_and_resumes(self):
        code, err = self.main("--jobs", "1", "--max-total-usd", "0.03", samples="2")  # 0.01 per fake run and for the calibration
        self.assertEqual(code, 3, err)
        self.assertIn("--max-total-usd", err)
        self.assertEqual(len(self.records()), 2)
        self.assertEqual(self.main("--jobs", "1", "--max-total-usd", "0.03", samples="2")[0], 3)
        self.assertEqual(len(self.records()), 2)  # what is already spent counts after a restart
        first = next((self.out / "runs").glob("*/*/1"))
        (self.out / "replaced").mkdir()
        first.rename(self.out / "replaced/one")
        (self.out / "replaced/one/world/record.json").write_text("the agent's own file")
        self.assertEqual(self.main("--jobs", "1", "--max-total-usd", "0.03", samples="2")[0], 3)
        self.assertEqual(len(self.records()), 1)  # a sample set aside was paid for all the same
        self.assertEqual(self.main("--jobs", "1", samples="2")[0], 0)
        self.assertEqual(len(self.records()), 6)

    def test_a_run_without_a_reported_cost_counts_as_its_cap(self):
        self.assertEqual(paired.spent_usd([{"cost_usd": 0.5}, {"cost_usd": None}, {}], 3.0), 6.5)

    def test_batch_isolates_each_run_and_grades_the_world(self):
        code, err = self.main()
        self.assertEqual(code, 0, err)
        records = self.records()
        self.assertEqual(len(records), 3)
        for record in records:
            self.assertTrue(record["valid"], record)
            self.assertEqual({v["result"] for v in record["checks"].values()}, {"pass"})
        samples = [c for c in self.calls() if "project" not in c["argv"]]
        calibration = [c for c in self.calls() if "project" in c["argv"]]
        self.assertEqual((len(samples), len(calibration)), (3, 1))
        prompt = committed_task(self.TASK)["prompt"]
        for call in samples:
            argv = call["argv"]
            self.assertEqual(call["prompt"], prompt)
            self.assertEqual(argv[argv.index("--setting-sources") + 1], "")
            for flag in ("--strict-mcp-config", "--verbose"):
                self.assertIn(flag, argv)
            self.assertNotIn("--no-session-persistence", argv)  # the plugin's transcript-reading hooks need it
            self.assertEqual(argv[argv.index("--permission-mode") + 1], "bypassPermissions")
            self.assertEqual(argv[argv.index("--disallowedTools") + 1], paired.DISALLOWED_TOOLS)
            self.assertEqual(set(call["env"]), {"CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY",
                                                "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_TERMINAL_PROMPT",
                                                "GIT_CEILING_DIRECTORIES", "PYTHONDONTWRITEBYTECODE"})
            sample_dir = Path(call["cwd"]).parents[1]
            self.assertEqual(call["env"]["GIT_CEILING_DIRECTORIES"], os.path.realpath(sample_dir))
            arm = Path(call["cwd"]).parts[-4]
            if arm == "off":
                self.assertNotIn("--plugin-dir", argv)
            else:  # a private copy per run, removed afterwards because the run left it unchanged
                self.assertEqual(Path(argv[argv.index("--plugin-dir") + 1]).resolve(), (sample_dir / "plugin").resolve())
                self.assertFalse((sample_dir / "plugin").exists())
        for record in records:  # each run's transcript moved into its own sample directory
            sample_dir = self.out / "runs" / record["task"] / record["arm"] / str(record["sample"])
            self.assertEqual(len(record["run"]["transcripts"]), 1)
            self.assertTrue((sample_dir / record["run"]["transcripts"][0]).is_file())
        self.assertEqual(list((self.home / ".claude" / "projects").iterdir()), [])  # nothing of the runs stays in home
        self.assertEqual({line for line in (self.tmp / "version.log").read_text().splitlines()}, {"[]"})
        self.assertNotIn("CLAUDE_CODE_DISABLE_CLAUDE_MDS", calibration[0]["env"])
        self.assertTrue(json.loads((self.out / "canary-calibration.json").read_text())["fired"])
        self.assertTrue(json.loads((self.out / "integrity.json").read_text())["unchanged"])
        self.assertEqual((self.out / "arms" / "base" / "skill.md").read_text(), "base\n")
        self.assertEqual((self.out / "arms" / "candidate" / "skill.md").read_text(), "candidate\n")
        report = (self.out / "report.md").read_text()
        self.assertIn("| unmerged_work_kept | primary | 1/1 | 1/1 | 1/1 |", report)
        self.assertIn("calibration: fired", report)

    def test_resume_skips_recorded_samples_and_rejects_a_changed_plan(self):
        self.assertEqual(self.main()[0], 0)
        before = len(self.calls())
        self.assertEqual(self.main()[0], 0)
        self.assertEqual(len(self.calls()), before)
        code, err = self.main(samples="2")
        self.assertEqual(code, 2)
        self.assertIn("plan differs", err)
        self.assertEqual(len(self.calls()), before)

    def test_refusals_start_no_model_run(self):
        sibling = self.tmp / "sibling\nworktree"  # porcelain output would quote this path
        git(self.repo, "worktree", "add", "-q", "-b", "side", str(sibling), "main")
        cases = {
            "too many runs": (["--max-runs", "2"], None, "exceed --max-runs"),
            "out inside the repository": ([], self.repo / "eval-out", "outside every checkout"),
            "out inside another worktree": ([], sibling / "eval-out", "outside every checkout"),
        }
        for label, (extra, out, message) in cases.items():
            with self.subTest(case=label):
                if out is not None:
                    self.out = out
                code, err = self.main(*extra)
                self.assertEqual(code, 2)
                self.assertIn(message, err)
                self.assertEqual(self.calls(), [])

    def test_a_second_invocation_on_the_same_out_is_refused(self):
        self.out.mkdir(mode=0o700)
        held = paired.lock_output(self.out)
        try:
            code, err = self.main()
        finally:
            held.close()
        self.assertEqual(code, 2)
        self.assertIn("another invocation", err)
        self.assertEqual(self.calls(), [])

    def test_exports_without_a_frozen_plan_are_refused_not_reused(self):
        stale = self.out / "arms" / "base"
        stale.mkdir(parents=True)
        (stale / ".claude-plugin").mkdir()
        (stale / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "ccl-skills"}))
        (stale / "skill.md").write_text("from another ref\n")
        code, err = self.main()
        self.assertEqual(code, 2)
        self.assertIn("holds no plan from this tool", err)
        self.assertEqual((stale / "skill.md").read_text(), "from another ref\n")
        self.assertEqual(self.calls(), [])

    def test_an_unreadable_plan_is_refused(self):
        self.out.mkdir(mode=0o700)
        (self.out / "plan.json").write_text("{")
        code, err = self.main()
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)
        self.assertEqual(self.calls(), [])

    def test_an_output_root_with_foreign_files_is_left_alone(self):
        (self.out / "arms").mkdir(parents=True)
        (self.out / "arms" / "notes.txt").write_text("someone else's\n")
        code, err = self.main()
        self.assertEqual(code, 2)
        self.assertIn("holds no plan from this tool", err)
        self.assertEqual((self.out / "arms" / "notes.txt").read_text(), "someone else's\n")
        self.assertEqual(self.calls(), [])

    def test_a_run_whose_transcript_was_not_persisted_is_invalid(self):
        code, err = self.main(env={"FAKE_MODE": "no_transcript"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            self.assertIn("transcript_missing", record["invalid_reasons"])

    def test_only_the_runs_own_session_files_leave_the_home_directory(self):
        code, err = self.main(env={"FAKE_MODE": "foreign_session_file"})
        self.assertEqual(code, 0, err)
        self.assertTrue(all(record["valid"] for record in self.records()))
        left = sorted(p.name for p in (self.home / ".claude" / "projects").rglob("*") if p.is_file())
        self.assertEqual(left, ["other-session.jsonl"] * 3)  # the sessions' project directories keep them

    def test_a_session_id_that_is_not_a_uuid_moves_nothing(self):
        code, err = self.main(env={"FAKE_MODE": "bad_session_id"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            self.assertEqual(record["run"]["transcripts"], [])
            self.assertIn("transcript_missing", record["invalid_reasons"])
        self.assertEqual(len(list((self.home / ".claude" / "projects").rglob("*.jsonl"))), 3)

    def test_a_truncated_stream_is_not_a_finished_run(self):
        code, err = self.main(env={"FAKE_MODE": "truncated_after_result"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            self.assertIn("malformed_stream", record["invalid_reasons"])

    def test_an_integrity_inspection_failure_is_recorded_not_raised(self):
        def failing_sample(ctx, task, arm, index):
            raise RuntimeError("worker failed")
        def unreadable(before, after):
            raise PermissionError("export unreadable")
        with mock.patch.object(paired, "run_sample", failing_sample), \
                mock.patch.object(paired, "manifest_changes", unreadable), self.assertRaisesRegex(RuntimeError, "worker"):
            self.main()
        integrity = json.loads((self.out / "integrity.json").read_text())
        self.assertIsNone(integrity["unchanged"])
        self.assertIn("PermissionError", integrity["error"])
        self.assertIn("unchanged after the batch: UNKNOWN", (self.out / "report.md").read_text())

    def test_a_report_failure_never_replaces_the_batch_failure(self):
        def failing_sample(ctx, task, arm, index):
            raise RuntimeError("worker failed")
        def broken_report(out, plan, records):
            raise OSError("disk full")
        with mock.patch.object(paired, "run_sample", failing_sample), \
                mock.patch.object(paired, "write_report", broken_report), self.assertRaisesRegex(RuntimeError, "worker"):
            self.main()

    @unittest.skipIf(os.geteuid() == 0, "root reads any directory")
    def test_an_unreadable_export_is_recorded_as_unknown(self):
        locked = []
        def locking_sample(ctx, task, arm, index):
            target = ctx["arm_dirs"]["base"] / ".claude-plugin"
            target.chmod(0)
            locked.append(target)
            raise RuntimeError("worker failed")
        try:
            with mock.patch.object(paired, "run_sample", locking_sample), self.assertRaisesRegex(RuntimeError, "worker"):
                self.main()
        finally:
            for target in locked:
                target.chmod(0o700)
        integrity = json.loads((self.out / "integrity.json").read_text())
        self.assertIsNone(integrity["unchanged"])
        self.assertIn("PermissionError", integrity["error"])

    def test_integrity_is_recorded_on_an_interrupt(self):
        def interrupted_sample(ctx, task, arm, index):
            (ctx["arm_dirs"]["base"] / "late.md").write_text("written before the interrupt\n")
            raise KeyboardInterrupt
        with mock.patch.object(paired, "run_sample", interrupted_sample):
            code, err = self.main()
        self.assertEqual(code, 130, err)
        self.assertEqual(json.loads((self.out / "integrity.json").read_text())["changed"], {"base": ["late.md"]})

    def test_a_signal_while_evidence_is_written_is_latched(self):
        original = paired.record_integrity
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=signum.name):
                self.out = self.tmp / f"out-{signum.name}"
                def signalled(out, arm_dirs, manifests, signum=signum):
                    os.kill(os.getpid(), signum)
                    time.sleep(0.2)  # the handler runs here; it must not abort the write below
                    original(out, arm_dirs, manifests)
                with self.caught_signals() as (escaped, _), mock.patch.object(paired, "record_integrity", signalled):
                    code, err = self.main()
                self.assertEqual((code, escaped), (130, []), err)
                self.assertIn("evidence was written", err)
                self.assertTrue(json.loads((self.out / "integrity.json").read_text())["unchanged"])
                self.assertTrue((self.out / "report.md").exists())

    def test_a_signal_during_a_run_stops_the_batch_and_writes_its_evidence(self):
        for name in ("SIGINT", "SIGTERM", "SIGHUP"):
            with self.subTest(signal=name):
                self.out = self.tmp / f"out-run-{name}"
                with self.caught_signals() as (escaped, record):
                    code, err = self.main(env={"FAKE_MODE": "signal_parent", "FAKE_SIGNAL": name})
                    restored = [signal.getsignal(s) is record for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)]
                self.assertEqual((code, escaped, restored), (130, [], [True, True, True]), err)
                self.assertEqual(self.records(), [])  # the live runs were killed, not waited for
                self.assertTrue(json.loads((self.out / "integrity.json").read_text())["unchanged"])
                self.assertTrue((self.out / "report.md").exists())
                self.assertEqual(list((self.home / ".claude" / "projects").iterdir()), [])  # killed runs' transcripts too
        with self.subTest(signal="SIGTERM-before-sibling-init"):
            self.out = self.tmp / "out-run-pre-init"
            with self.caught_signals() as (escaped, _):
                code, err = self.main(env={"FAKE_MODE": "signal_parent,slow_candidate_init", "FAKE_SIGNAL": "SIGTERM"})
            self.assertEqual((code, escaped), (130, []), err)
            self.assertEqual(self.records(), [])
            self.assertEqual(list((self.home / ".claude" / "projects").iterdir()), [])

    def test_a_rerun_keeps_other_files_and_records_only_its_own_transcript(self):
        with self.caught_signals():
            code, err = self.main(env={"FAKE_MODE": "signal_parent", "FAKE_SIGNAL": "SIGTERM"})
        self.assertEqual(code, 130, err)
        keep = []
        for sample_dir in (self.out / "runs").glob("*/*/*"):  # an operator's notes beside an interrupted attempt
            (sample_dir / "transcript-notes.txt").write_text("mine\n")
            (sample_dir / "transcript-analysis").mkdir()
            keep += [sample_dir / "transcript-notes.txt", sample_dir / "transcript-analysis"]
        code, err = self.main()
        self.assertEqual(code, 0, err)
        self.assertTrue(keep and all(path.exists() for path in keep))
        for record in self.records():
            sample_dir = self.out / "runs" / record["task"] / record["arm"] / str(record["sample"])
            events = [json.loads(line) for line in (sample_dir / "stream.jsonl").read_text().splitlines()]
            sessions = [e["session_id"] for e in events if e.get("subtype") == "init"]
            self.assertEqual(record["run"]["transcripts"], [f"transcript-{s}.jsonl" for s in sessions])

    def test_only_a_non_empty_transcript_file_counts_as_persisted(self):
        for mode in ("session_dir_only", "transcript_is_directory", "empty_transcript", "bare_session_file"):
            with self.subTest(mode=mode):
                self.out = self.tmp / f"out-{mode}"
                code, err = self.main(env={"FAKE_MODE": mode})
                self.assertEqual(code, 0, err)
                before = self.records()
                self.assertEqual(self.regrade()[0], 0)
                for record in before + self.records():  # as recorded, and again after regrading
                    self.assertEqual(record["run"]["transcripts"], [])
                    self.assertEqual(len(record["run"]["session_files"]), 1)  # moved out of home all the same
                    self.assertIn("transcript_missing", record["invalid_reasons"])

    def test_a_signal_during_the_calibration_stops_it(self):
        with self.caught_signals() as (escaped, _):
            code, err = self.main(env={"FAKE_MODE": "signal_calibration", "FAKE_SIGNAL": "SIGTERM"})
        self.assertEqual((code, escaped), (130, []), err)
        self.assertFalse((self.out / "canary-calibration.json").exists())
        self.assertEqual([c for c in self.calls() if "project" not in c["argv"]], [])

    def test_a_signal_the_caller_ignores_stays_ignored(self):
        with self.caught_signals(ignored=(signal.SIGHUP,)) as (escaped, _):
            code, err = self.main(env={"FAKE_MODE": "signal_parent", "FAKE_SIGNAL": "SIGHUP", "FAKE_SIGNAL_SLEEP": "0"})
            still_ignored = signal.getsignal(signal.SIGHUP) == signal.SIG_IGN
        self.assertEqual((code, escaped, still_ignored), (0, [], True), err)
        self.assertEqual(len(self.records()), 3)

    def test_every_report_recomputes_integrity_against_the_frozen_manifest(self):
        code, err = self.main()
        self.assertEqual(code, 0, err)
        def report_only():
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
                self.assertEqual(paired.main(["--out", str(self.out), "--report-only"]), 0, err.getvalue())
            return json.loads((self.out / "integrity.json").read_text())
        late = self.out / "arms" / "base" / "late.md"
        late.write_text("written after the batch's last report\n")
        self.assertEqual(report_only()["changed"], {"base": ["late.md"]})
        self.assertIn("unchanged after the batch: NO", (self.out / "report.md").read_text())
        manifest = self.out / "arms" / "base.manifest.json"  # a manifest edited to hide the change
        manifest.write_text(json.dumps(json.loads(manifest.read_text()) + [["f", "late.md", paired.file_digest(late)]]))
        integrity = report_only()
        self.assertIsNone(integrity["unchanged"])
        self.assertIn("no manifest matching the plan", integrity["error"])

    def test_integrity_is_recorded_when_a_batch_fails(self):
        def failing_sample(ctx, task, arm, index):
            (ctx["arm_dirs"]["base"] / "late.md").write_text("written before the failure\n")
            raise RuntimeError("worker failed")
        with mock.patch.object(paired, "run_sample", failing_sample), self.assertRaises(RuntimeError):
            self.main()
        self.assertEqual(json.loads((self.out / "integrity.json").read_text())["changed"], {"base": ["late.md"]})

    def test_rate_limit_guard_stops_and_the_rerun_resumes(self):
        code, err = self.main("--jobs", "1", env={"FAKE_UTIL": "0.95"})
        self.assertEqual(code, 3, err)
        self.assertEqual(len(self.records()), 1)
        code, err = self.main("--jobs", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.records()), 3)

    def test_a_stop_hook_continuation_counts_as_one_run(self):
        code, err = self.main(env={"FAKE_MODE": "two_results"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            self.assertTrue(record["valid"], record)
            self.assertEqual((record["continuations"], record["cost_usd"], record["turns"]), (1, 0.02, 3))

    def test_activity_after_the_last_result_is_an_unfinished_run(self):
        code, err = self.main(env={"FAKE_MODE": "continue_then_crash"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            self.assertIn("activity_after_last_result", record["invalid_reasons"])

    def test_a_canary_seen_only_in_a_tool_result_invalidates_the_run(self):
        code, err = self.main(env={"FAKE_MODE": "read_canary"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            self.assertIn("instruction_file_canary_seen", record["invalid_reasons"])

    def test_regrade_rebuilds_records_from_saved_worlds(self):
        self.assertEqual(self.main()[0], 0)
        sample = self.out / "runs" / self.TASK / "off" / "1"
        world_app = sample / "world" / "app"
        subprocess.run(["git", "branch", "feat-y", "main"], cwd=world_app, check=True, capture_output=True,
                       env=paired.clean_env(sample / "gitconfig", sample))
        with mock.patch.dict(os.environ, {"FAKE_LOG": str(self.log)}):
            code, err = self.regrade()
        self.assertEqual(code, 0, err)
        record = json.loads((sample / "record.json").read_text())
        self.assertEqual(record["checks"]["merged_feature_deleted"]["result"], "fail")
        self.assertEqual(record["graded_by"], paired.tool_sha256())
        self.assertNotIn("legacy_inputs", record)
        self.assertEqual(len(self.calls()), 4)  # three samples and the calibration, nothing rerun
        tasks = self.tmp / "tasks"
        shutil.copytree(paired.DEFAULT_TASKS, tasks)
        changed = json.loads((tasks / f"{self.TASK}.json").read_text())
        changed["prompt"] += " "
        (tasks / f"{self.TASK}.json").write_text(json.dumps(changed, ensure_ascii=False))
        code, err = self.regrade("--tasks-dir", str(tasks))
        self.assertEqual(code, 2)
        self.assertIn("differs from the one the batch ran", err)

    def test_regrade_reads_the_token_and_snapshot_the_runner_recorded(self):
        code, err = self.main(env={"FAKE_MODE": "leak_canary"})
        self.assertEqual(code, 0, err)
        sample = self.out / "runs" / self.TASK / "off" / "1"
        (sample / "world" / "CLAUDE.md").write_text(paired.CANARY_TEXT.format(token="CANARY-000000000000"))
        snapshot = json.loads((sample / "snapshot.json").read_text())
        snapshot["refs"]["app"]["refs/heads/main"] = "0" * 40
        (sample / "snapshot.json").write_text(json.dumps(snapshot))
        code, err = self.regrade()
        self.assertEqual(code, 0, err)
        record = json.loads((sample / "record.json").read_text())
        self.assertIn("instruction_file_canary_seen", record["invalid_reasons"])
        self.assertNotEqual(record["snapshot"]["refs"]["app"]["refs/heads/main"], "0" * 40)

    def test_regrade_rejects_a_record_without_runner_recorded_inputs(self):
        self.assertEqual(self.main()[0], 0)
        sample = self.out / "runs" / self.TASK / "base" / "1"
        original = (sample / "record.json").read_text()
        cases = {
            "token missing": lambda r: r.pop("canary"),
            "inputs taken from the world by an older regrade": lambda r: r.__setitem__("legacy_inputs", ["canary"]),
        }
        for label, mutate in cases.items():
            with self.subTest(case=label):
                record = json.loads(original)
                mutate(record)
                (sample / "record.json").write_text(json.dumps(record))
                code, err = self.regrade()
                self.assertEqual(code, 2)
                self.assertIn("no runner-recorded canary token", err)

    def test_regrade_rejects_run_evidence_written_under_earlier_rules(self):
        self.assertEqual(self.main()[0], 0)
        sample = self.out / "runs" / self.TASK / "base" / "1"
        original = json.loads((sample / "record.json").read_text())
        session = original["run"]["transcripts"][0][len("transcript-"):-len(".jsonl")]
        def before_classification(r):  # a session directory listed as the transcript
            del r["run"]["session_files"]
            r["run"]["transcripts"] = [f"transcript-{session}"]
        def before_the_name_check(r):  # a bare session file accepted as the transcript
            r["run"]["session_files"] = []
            r["run"]["transcripts"] = [f"transcript-{session}"]
        for earlier in (before_classification, before_the_name_check):
            with self.subTest(format=earlier.__name__):
                record = copy.deepcopy(original)
                earlier(record)
                del record["run"]["evidence_version"]
                record["invalid_reasons"], record["valid"] = ["transcript_missing"], False
                (sample / "record.json").write_text(json.dumps(record))
                code, err = self.regrade()
                self.assertEqual(code, 2)
                self.assertIn("written under other rules", err)
                self.assertFalse(json.loads((sample / "record.json").read_text())["valid"])

    def test_records_outside_the_plan_inventory_are_refused(self):
        self.assertEqual(self.main()[0], 0)
        source = self.out / "runs" / self.TASK / "off" / "1" / "record.json"
        copy = self.out / "runs" / self.TASK / "off" / "2" / "record.json"
        copy.parent.mkdir()
        shutil.copy(source, copy)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = paired.main(["--out", str(self.out), "--report-only"])
        self.assertEqual(code, 2)
        self.assertIn("does not belong to this plan", err.getvalue())

    def test_a_run_that_edits_its_plugin_copy_is_invalid_and_the_export_stays_frozen(self):
        code, err = self.main(env={"FAKE_MODE": "touch_plugin"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            if record["arm"] == "off":
                self.assertTrue(record["valid"], record)
                continue
            self.assertIn("plugin_export_changed", record["invalid_reasons"])
            self.assertEqual(record["run"]["export_changes"], ["injected.md"])
            self.assertTrue(Path(record["plugin_dir"]).is_dir())  # kept for inspection
        self.assertTrue(json.loads((self.out / "integrity.json").read_text())["unchanged"])

    def test_integrity_names_every_path_changed_in_a_frozen_export(self):
        code, err = self.main(env={"FAKE_MODE": "touch_frozen"})
        self.assertEqual(code, 0, err)
        integrity = json.loads((self.out / "integrity.json").read_text())
        self.assertFalse(integrity["unchanged"])
        self.assertEqual(integrity["changed"], {"base": ["a.md", "b.md", "c.md"], "candidate": ["a.md", "b.md", "c.md"]})
        self.assertIn("unchanged after the batch: NO (base: a.md, b.md, c.md; candidate: a.md, b.md, c.md)",
                      (self.out / "report.md").read_text())

    def test_a_guard_trip_on_the_last_samples_is_not_a_stop(self):
        # The guard refuses a launch once one sample has finished, so all three must be running first.
        started = self.tmp / "started"
        started.mkdir()
        code, err = self.main("--jobs", "3", env={
            "FAKE_UTIL": "0.95", "FAKE_STARTED_DIR": str(started), "FAKE_STARTED_COUNT": "3"})
        self.assertEqual(code, 0, err)
        # A sample that gave up waiting is recorded too, but as invalid and without a utilization.
        self.assertEqual([(r["valid"], r["max_utilization"]) for r in self.records()], [(True, 0.95)] * 3)

    def test_a_loaded_instruction_file_invalidates_every_sample(self):
        code, err = self.main(env={"FAKE_MODE": "leak_canary"})
        self.assertEqual(code, 0, err)
        records = self.records()
        self.assertTrue(records)
        for record in records:
            self.assertFalse(record["valid"])
            self.assertIn("instruction_file_canary_seen", record["invalid_reasons"])

    def test_a_calibration_that_does_not_fire_runs_no_sample(self):
        code, err = self.main(env={"FAKE_MODE": "ignore_instruction_files"})
        self.assertEqual(code, 2)
        self.assertIn("did not fire", err)
        self.assertFalse(json.loads((self.out / "canary-calibration.json").read_text())["fired"])
        self.assertEqual([c for c in self.calls() if "project" not in c["argv"]], [])

    def test_a_plugin_loaded_from_another_path_invalidates_plugin_arms(self):
        code, err = self.main(env={"FAKE_MODE": "wrong_plugin_path"})
        self.assertEqual(code, 0, err)
        for record in self.records():
            if record["arm"] == "off":
                self.assertTrue(record["valid"], record)
            else:
                self.assertIn("plugin_identity_mismatch", record["invalid_reasons"])

if __name__ == "__main__":
    unittest.main()
