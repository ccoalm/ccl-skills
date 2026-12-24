"""Exercise the real scheduler and worker against a disposable Git repo and fake Orca."""
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock


def fake_orca():
    args = sys.argv[1:]
    directory = Path(os.environ["FIXTURE"])
    tree = directory / "tree"
    case = os.environ["CASE"]
    agent = os.environ["PROVIDER"]
    worktree = "git::" + str(tree)
    closed = (directory / "closed").exists()
    calls = directory / "calls"
    with calls.open("a") as stream:
        print(" ".join(args), file=stream)
    n = calls.read_text().count("worktree ps")
    receipt = directory / "receipt"
    if n > 1 and not receipt.exists():
        for _ in range(100):
            if receipt.exists():
                break
            time.sleep(.01)
    suffix = receipt.read_text() if receipt.exists() else ""
    command = args[:2]
    assert args[-1] == "--json"
    if command == ["worktree", "ps"]:
        ready = n > 1 and case != "working"
        if n == 2:
            if case == "late":
                (tree / "ignored").write_text("new")
            if case == "newfile":
                (tree / "new").touch()
            if case == "ignored":
                (tree / "extra").touch()
                os.utime(tree / "extra", (1, 1))
            if case == "commit":
                subprocess.run(["git", "-C", tree, "commit", "--allow-empty", "-qm", "new"], check=True)
            if case == "lock":
                subprocess.run(["git", "-C", directory, "worktree", "lock", tree], check=True)
        message = "proposed-next: done — verified " + suffix
        if case == "long":
            message = "report " * 400 + "\n" + message
        if case == "multiple":
            message = "proposed-next: later\n" + message
        if case == "followup":
            message = "proposed-next: keep working " + suffix
        if case == "quote":
            message = "> " + message
        if case == "stale":
            message = "proposed-next: done — old"
        row = dict(agentType=agent, hasLivePty=True, interrupted=case == "interrupted",
                   paneKey="tab:leaf", orcaSessionId="s", state="done" if ready else "working",
                   stateStartedAt=2 if ready else 1, lastAssistantMessage=message if ready else "")
        if case == "no-message" and n > 1:
            del row["lastAssistantMessage"]
        if case == "no-interrupted" and n > 1:
            del row["interrupted"]
        if case == "initial" and n == 1:
            row["state"] = "done"
        agents = [] if closed or case == "unknown" or (directory / "gone").exists() else [row]
        if case == "slow-exit" and closed and not (directory / "listed").exists():
            (directory / "listed").touch()
            agents = [row]
        if n > 1 and (case == "chat" or (case == "joined" and closed)):
            agents.append(dict(row, paneKey="chat"))
        workspace = dict(path=str(tree), branch="refs/heads/topic", worktreeId=worktree,
                         workspaceKind="git", hostId="local", isMainWorktree=False, defaultBranch=False,
                         childWorktreeIds=[], address=dict(environment="local", worktree="identity:test"),
                         agents=agents, liveTerminalCount=int(not closed), unverifiableTerminalCount=0)
        if case == "child":
            workspace["childWorktreeIds"] = ["dependent"]
        if case == "reuse" and n > 1:
            workspace["address"]["worktree"] = "identity:other"
        rows = [workspace] if tree.exists() else []
        result = dict(truncated=case == "partial", worktrees=rows, totalCount=len(rows))
    elif command == ["terminal", "list"]:
        assert args[2:4] == ["--worktree", "identity:test"]
        terminal = dict(handle="term_x", worktreeId=worktree, worktreePath=str(tree),
                        tabId="tab", leafId="leaf", agentIdentity=agent, executionHostId="local",
                        connected=True, orphaned=False, writable=True, verdict="live",
                        incarnationId="old")
        if case == "replacement" and n > 1:
            terminal["incarnationId"] = "new"
        if case == "other-pane":
            terminal["leafId"] = "other"
        rows = [] if closed else [terminal]
        if n > 1 and case == "second":
            rows.append(dict(terminal, handle="term_y"))
        result = dict(truncated=case == "truncated", totalCount=len(rows), terminals=rows)
    elif command == ["terminal", "close"]:
        assert args == ["terminal", "close", "--terminal", "term_x", "--json"]
        if case == "close-failed":
            sys.exit(1)
        (directory / "closed").touch()
        for _ in range(100):
            if not (directory / "pane").exists():
                break
            time.sleep(.05)
        result = {} if case == "close-shape" else dict(close=dict(ptyKilled=True, handle="term_x"))
    elif command == ["terminal", "wait"]:
        assert args[2:6] == ["--terminal", "term_x", "--for", "exit"] and closed
        result = dict(wait=dict(condition="exit", handle="bad" if case == "wrong-exit" else "term_x",
                                status="exited", satisfied=True))
        if case == "after-close":
            (tree / "ignored").write_text("new")
    elif command == ["worktree", "rm"]:
        assert closed and args[2:] == ["--worktree", "identity:test", "--delete-branch", "--json"]
        if case == "async":
            subprocess.Popen(["sh", "-c", 'sleep 0.3 && git worktree remove "$1" && git branch -d topic',
                              "remove", tree], cwd=directory, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            result = dict(removing=True, stopsCaller=True)
        else:
            if case != "false-success":
                for op in [["worktree", "remove", str(tree)], ["branch", "-d", "topic"]]:
                    subprocess.run(["git", "-C", directory, *op], check=True, stdout=subprocess.DEVNULL)
            result = dict(removed=True, branchDeleted=True)
    else:
        sys.exit(99)
    print(json.dumps(dict(ok=True, result=result)))


# Stands in for an agent that stays in its pane until Orca closes it. It has no children of its own.
PANE = """
import os, signal, sys, time
open("pane", "w").close()
for _ in range(300):
    if os.path.exists("closed") or "kept " in open(".git/worktree-self-cleanup.log").read():
        break
    time.sleep(.05)
try:
    os.kill(int(sys.argv[1]), signal.SIGKILL)
except ProcessLookupError:
    pass
os.remove("pane")
"""


class Cleanup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Shared by all probes: a copy made while another thread forks cannot be executed yet.
        cls.bin = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.bin)
        # A runner under nohup would pass its ignored SIGHUP on and hide a lost worker.
        cls.addClassCleanup(signal.signal, signal.SIGHUP, signal.signal(signal.SIGHUP, signal.SIG_DFL))
        shutil.copy("/bin/bash", cls.bin / "orca-terminal-host")
        (cls.bin / "orca").write_text("#!/usr/bin/env python3\n" + Path(__file__).read_text())
        (cls.bin / "orca").chmod(0o700)

    def probe(self, case, provider="codex", edit=None, reason=None, waiting=False):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            main = root / "main"
            tree = main / "tree"
            main.mkdir()
            env = dict(os.environ, ORCA_TERMINAL_HANDLE="term_x", ORCA_CLI_COMMAND=str(self.bin / "orca"),
                       ORCA_PANE_KEY="other" if case == "pane" else "tab:leaf",
                       ORCA_WORKTREE_ID="git::" + str(tree), CASE=case, PROVIDER=provider,
                       FIXTURE=str(main))
            env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null",
                       GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
            for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
                env.pop(key, None)

            def git(*args):
                subprocess.run(["git", "-C", main, *args], env=env, check=True, stdout=subprocess.DEVNULL)
            git("init", "-q", "-b", "main")
            (main / ".gitignore").write_text("ignored\nextra\ntree/\n")
            git("add", ".gitignore")
            git("commit", "-qm", "base")
            git("worktree", "add", "-qb", "topic", str(tree))
            (tree / "ignored").write_text("cache")
            src = Path(__file__).resolve().parent
            worker = src / "orca_cleanup.py"
            if worker.exists():
                body = worker.read_text().replace("WAIT_SECONDS = 180", "WAIT_SECONDS = " + ("5" if case == "slow-exit" else "0.5")).replace(
                    "POLL_SECONDS = 5", "POLL_SECONDS = 0.05")
                if edit:
                    self.assertIn(edit, body)
                    body = body.replace(edit, "False" if case in ("outside", "detached", "interrupted") else "True", 1)
                (root / worker.name).write_text(body)
            script = root / "worktree-self-cleanup.sh"
            shutil.copy(src / script.name, script)
            process = None
            if case == "external":
                process = subprocess.Popen(["sleep", "30"], cwd=tree)
                self.addCleanup(process.wait)
                self.addCleanup(process.terminate)
            cmd = ["bash", script, "--ignored-reviewed", tree]
            if case == "nested":
                # Let the PTY hang up before the worker runs anything after fork.
                helper = script.with_name("orca_cleanup.py")
                fork = "        if os.fork():\n"
                source = helper.read_text()
                self.assertEqual(source.count(fork), 1)
                helper.write_text(source.replace(
                    fork, "        pid = os.fork()\n        pid or time.sleep(1)\n        if pid:\n"))
                cmd = ["script", "-qec", shlex.join(map(str, cmd)), "/dev/null"]
            if case in ("background", "outside", "detached"):
                # The pane outlives the script. "background" ends its job before the session is done.
                stop = 'kill "$p"; ' if case == "background" else ""
                cmd = ["bash", "-c", 'cd ..; prefix=""; if [ "$CASE" = detached ]; then prefix=setsid; fi; '
                       '$prefix sleep 30 </dev/null >/dev/null 2>&1 & p=$!; '
                       'out=$("$@") || exit; echo "$out"; ' + stop +
                       'echo "$out" | grep -o "cleanup-[a-f0-9]\\{12\\}" >receipt; '
                       'exec python3 -c "$PANE" "$p"', "launch", *cmd]
                env["PANE"] = PANE
            if case == "missing":
                env.pop("ORCA_PANE_KEY")
            cmd = [self.bin / "orca-terminal-host", "-c", '"$@"; exit $?', "host", *cmd]
            result = subprocess.run(cmd, env=env, cwd=tree, capture_output=True, text=True,
                                    start_new_session=True, timeout=20)
            log = main / ".git/worktree-self-cleanup.log"
            if result.returncode == 0:
                token = re.search(r"cleanup-[a-f0-9]{12}", result.stdout)
                self.assertTrue(token, result.stdout)
                (main / "receipt").write_text(token[0])
                if waiting:
                    time.sleep(2)  # four times the wait after a final reply
                    self.assertNotRegex(log.read_text(), "removed |kept |incomplete ")
                    self.assertNotIn("terminal close", (main / "calls").read_text())
                    (main / "gone").touch()
                for _ in range(300):
                    if re.search("removed |kept |incomplete ", log.read_text()):
                        break
                    time.sleep(.05)
                else:
                    self.fail(log.read_text())
            else:
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertIn(case, ["partial", "pane", "other-pane", "truncated", "initial", "unknown", "missing"],
                              result.stderr)
            calls = (main / "calls").read_text() if (main / "calls").exists() else ""
            self.assertNotIn("verified", log.read_text())
            # A missing lock guard loses the terminal, but Git still rejects removal.
            attempted = case in ("done", "async", "nested", "long", "background", "slow-exit") or edit is not None
            removed = attempted and case != "lock"
            close = attempted or case in ("joined", "wrong-exit", "after-close", "close-failed",
                                          "false-success", "close-shape")
            self.assertEqual(calls.count("terminal close"), int(close), (log.read_text(), calls))
            self.assertEqual(calls.count("worktree rm"), int(attempted or case == "false-success"), calls)
            self.assertEqual(tree.exists(), not removed, log.read_text())
            self.assertEqual((main / ".git/refs/heads/topic").exists(), not removed)
            self.assertEqual("removed " in log.read_text(), removed, log.read_text())
            self.assertFalse(list((main / ".git").glob("worktree-self-cleanup.??????")))
            if reason:
                self.assertIn(reason, log.read_text())
            elif case not in ("close-shape", "no-message", "no-interrupted"):
                self.assertNotIn("Error", log.read_text())

    def each(self, cases, probe):
        """Run probes side by side: they only wait, and each has its own repository."""
        with ThreadPoolExecutor(4) as pool:
            running = [(case, pool.submit(probe, case)) for case in cases]
        for case, future in running:
            with self.subTest(case=case):
                future.result()

    def test_agents(self):
        for agent in ("codex", "claude", "other"):
            with self.subTest(agent=agent):
                self.probe("done", agent)

    def test_asynchronous_removal(self):
        self.probe("async")

    def test_mutations(self):
        self.each([
            ("outside", "int(fields[3]) == session"),
            ("detached", "parent in pane"),
            ("initial", 'self.worked > 0'),
            ("multiple", 'reply.count("proposed-next:") == 1'),
            ("quote", 're.fullmatch(r"proposed-next: done — .+ " + self.receipt, reply.splitlines()[-1])'),
            ("interrupted", 'agent["interrupted"] is True'),
            ("child", 'row["childWorktreeIds"] == []'),
            ("partial", 'data["truncated"] is False'),
            ("second", 'len(terms) == count'),
            ("chat", 'len(row["agents"]) == count'),
            ("other-pane", 'terminal["tabId"] + ":" + terminal["leafId"] == self.pane'),
            ("replacement", "self.agent == session"),
            ("wrong-exit", 'wait["handle"] == self.handle'),
            ("lock", 'not (self.gitdir / "locked").exists()'),
        ], lambda pair: self.probe(pair[0], edit=pair[1]))

    def test_background(self):
        self.probe("background", reason="removed ")
        for case in ("outside", "detached", "external"):
            with self.subTest(case=case):
                self.probe(case, reason=": another process uses the tree or terminal")

    def test_nested_pty(self):
        self.probe("nested")

    def test_agent_listed_for_a_moment_after_its_pane_closed(self):
        self.probe("slow-exit", reason="removed ")

    def test_long_reply(self):
        self.probe("long", reason="removed ")

    def test_unfinished_session_is_waited_for(self):
        self.each(("working", "followup", "stale", "quote", "multiple", "interrupted"),
                  lambda case: self.probe(case, reason=": the session is gone", waiting=True))

    def test_kept(self):
        self.each(("initial", "child", "unknown", "missing", "pane", "other-pane", "partial", "chat", "second",
                   "truncated", "late", "ignored", "newfile", "commit", "lock", "reuse", "replacement",
                   "close-failed", "close-shape", "no-message", "no-interrupted", "wrong-exit", "after-close", "joined", "false-success"),
                  self.probe)


class Wait(unittest.TestCase):
    """Drive the wait with a fake clock: each answer is what one look at the session returns."""
    def run_wait(self, answers, check=None, occupants=None, latest="cleanup-1"):
        module = load_worker()
        clock = [0]
        module["time"] = type("Clock", (), {
            "monotonic": staticmethod(lambda: clock[0]),
            "sleep": staticmethod(lambda seconds: clock.__setitem__(0, clock[0] + seconds))})
        job = object.__new__(module["Cleanup"])
        job.own = {}
        looks = []

        def completed():
            answer = answers[min(len(looks), len(answers) - 1)]
            looks.append(clock[0])
            job.seen = len(looks), []
            if answer == "error":
                raise module["Retain"]("Orca worktree ps failed or timed out")
            return answer
        job.completed = completed
        job.receipt = "cleanup-1"
        job.latest = type("Latest", (), {"read_text": lambda self: latest})()
        job.check_occupants = occupants or (lambda count, row, terms: None)
        job.check_tree = check or (lambda own: None)
        job.check_processes = lambda own: None
        try:
            job.wait_until_done()
        except module["Retain"] as error:
            return clock[0], str(error)
        return clock[0], None

    def test_three_minutes_after_the_final_reply(self):
        self.assertEqual(self.run_wait(["a"]), (180, None))
        self.assertEqual(self.run_wait([None] * 5000 + ["a"]), (25000 + 180, None))

    def test_a_new_turn_starts_the_wait_over(self):
        self.assertEqual(self.run_wait(["a"] * 30 + [None] + ["b"]), (155 + 180, None))
        # A whole turn between two looks still changes the finished turn.
        self.assertEqual(self.run_wait(["a"] * 30 + ["b"]), (150 + 180, None))
        # 37 looks fill the first wait; the 38th follows the tree check.
        self.assertEqual(self.run_wait(["a"] * 37 + [None] + ["b"]), (185 + 180, None))

    def test_orca_errors(self):
        self.assertEqual(self.run_wait([None] + ["error"] * 36 + ["a"]), (185 + 180, None))
        self.assertEqual(self.run_wait([None] + ["error"]), (185, "Orca worktree ps failed or timed out"))

    def test_a_later_run_takes_over(self):
        self.assertEqual(self.run_wait(["a"], latest="cleanup-2"), (180, "a later run of the script took over"))

    def test_occupants_are_judged_on_the_last_look(self):
        # Look 37 completes the wait. Look 38 follows the tree scan and must be the one judged.
        judged = []

        def joined(count, look, terms):
            judged.append(look)
            if len(judged) == 1:
                raise KeyError("a second chat")
        self.assertEqual(self.run_wait(["a"], occupants=joined), (185, None))
        self.assertEqual(judged, [38, 40])

    def test_only_the_latest_run_may_act(self):
        module = load_worker()
        job = object.__new__(module["Cleanup"])
        job.branch, job.workspace_id, job.receipt = "topic", "id", "cleanup-1"
        row = dict(workspaceKind="git", hostId="local", isMainWorktree=False, defaultBranch=False,
                   branch="refs/heads/topic", worktreeId="id", childWorktreeIds=[], liveTerminalCount=0,
                   unverifiableTerminalCount=0, agents=[])
        for latest in ("cleanup-1", "cleanup-2"):
            job.latest = type("Latest", (), {"read_text": lambda self: latest})()
            if latest == job.receipt:
                job.check_occupants(0, row, [])
            else:
                with self.assertRaisesRegex(module["Retain"], "a later run"):
                    job.check_occupants(0, row, [])

    def test_a_failed_check_is_repeated_before_giving_up(self):
        checks = []

        def busy_until(count):
            def check(own):
                checks.append(own)
                if len(checks) <= count:
                    raise subprocess.TimeoutExpired("find", 30)
            checks.clear()
            return check
        self.assertEqual(self.run_wait(["a"], busy_until(3)), (180 + 15, None))
        with self.assertRaises(subprocess.TimeoutExpired):
            self.run_wait(["a"], busy_until(1000))
        self.assertEqual(len(checks), 37)
        # The resumed turn that made the check fail finishes again: a full new wait.
        self.assertEqual(self.run_wait(["a"] * 37 + [None] + ["b"], busy_until(1)), (190 + 180, None))

    def test_a_finished_turn_is_told_from_the_ones_before_it(self):
        module = load_worker()
        job = object.__new__(module["Cleanup"])
        job.handle, job.pane, job.receipt, job.agent, job.worked = "term_x", "tab:leaf", "cleanup-1", None, 0
        terminal = dict(handle="term_x", tabId="tab", leafId="leaf", agentIdentity="claude", incarnationId="i",
                        verdict="live", connected=True, orphaned=False)

        def look(state, started, **changed):
            agent = dict(paneKey="tab:leaf", agentType="claude", orcaSessionId="s", state=state,
                         stateStartedAt=started, interrupted=False,
                         lastAssistantMessage="proposed-next: done — verified cleanup-1")
            job.workspace = lambda: dict(agents=[agent])
            job.terminals = lambda: [dict(terminal, **changed)] if changed != dict(error=1) else 1 / 0
            return job.completed()
        self.assertIsNone(look("working", 1))
        first = look("done", 2)
        self.assertEqual(look("done", 2), first)
        self.assertNotEqual(look("done", 4), first)  # the same words in a later turn
        with self.assertRaises(ZeroDivisionError):
            look("working", 5, error=1)  # the new turn counts even when the terminal list fails
        for state, started, changed in (("done", 4, {}), ("done", 6, dict(verdict="unknown")),
                                        ("done", 6, dict(connected=False)), ("done", 6, dict(orphaned=True))):
            with self.subTest(changed=changed), self.assertRaises(module["Retain"]):
                look(state, started, **changed)
        self.assertIsNotNone(look("done", 6))


# Each fake helper is a renamed bash copy, so /proc reports its exe as node, bun or deno.
# With BUN set it starts the same script under bun, as Claude's context-mode plugin does.
HELPER = 'if [ -n "$BUN" ]; then BUN= "$BUN" "$0" <&0 & fi\nread -r -t 30 _ || true\n'
PLUGIN = ("home", "plugins", "cache", "context-mode", "context-mode", "1.0.0")


def load_worker(edit=None):
    source = (Path(__file__).resolve().parent / "orca_cleanup.py").read_text()
    if edit:
        assert source.count(edit) == 1, edit
        source = source.replace(edit, "True")
    module = {"__name__": "orca_cleanup_under_test"}
    exec(compile(source, "orca_cleanup.py", "exec"), module)
    return module


class Transport(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        self.plugin = self.root.joinpath(*PLUGIN)
        self.other = self.root / "other"
        for directory in (self.plugin, self.other, self.root / "bin"):
            directory.mkdir(parents=True)
        for name in ("start.mjs", "server.mjs"):
            (self.plugin / name).write_text(HELPER)
        (self.other / "start.mjs").write_text(HELPER)
        (self.other / "wait.sh").write_text("sleep 30\n")
        (self.plugin.parent.parent / "start.mjs").write_text(HELPER)
        for name in ("node", "bun", "deno"):
            shutil.copy("/bin/bash", self.root / "bin" / name)
        self.tree = self.root / "tree"
        self.tree.mkdir()
        self.worker = load_worker()
        # The kernel sets a new command line a moment after the program has started. Here it
        # stays empty for more looks than the worker takes, so a test that does not wait fails.
        read_bytes, looks = Path.read_bytes, Counter()

        def empty_at_first(path):
            data = read_bytes(path)
            looks[path] += 1
            return b"" if path.name == "cmdline" and looks[path] <= 5 else data
        patch = mock.patch.object(Path, "read_bytes", empty_at_first)
        patch.start()
        self.addCleanup(patch.stop)

    def started(self, pid, seconds=10):
        """Return the PID once its command line can be read; Popen returns before that."""
        deadline = time.monotonic() + seconds
        while not Path(f"/proc/{pid}/cmdline").read_bytes():
            if time.monotonic() > deadline:
                self.fail(f"process {pid} still has no command line after {seconds} s")
            time.sleep(.001)
        return pid

    def spawn(self, args, cwd=None, exe="node", stdin="socket", bun=False, argv0=None):
        env = dict(os.environ, BUN=str(self.root / "bin/bun") if bun else "")
        if stdin == "socket":
            ours, theirs = socket.socketpair()
            self.addCleanup(ours.close)
            stream = theirs
        else:
            stream = subprocess.PIPE
        process = subprocess.Popen([argv0 or exe, *map(str, args)], executable=self.root / "bin" / exe,
                                   cwd=cwd or self.plugin, stdin=stream, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        if stdin == "socket":
            theirs.close()
        else:
            self.addCleanup(process.stdin.close)
        return self.started(process.pid)

    def check(self, users, own):
        self.worker["occupants"] = lambda tree, session: users
        cleanup = object.__new__(self.worker["Cleanup"])
        cleanup.tree, cleanup.session = self.tree, 0
        cleanup.check_processes(own)

    def child(self, pid):
        children = Path(f"/proc/{pid}/task/{pid}/children")
        for _ in range(200):
            kids = children.read_text().split()
            if kids and Path(os.readlink(f"/proc/{kids[0]}/exe")).name == "bun":
                self.addCleanup(lambda: os.kill(int(kids[0]), signal.SIGKILL))
                return self.started(int(kids[0]))
            time.sleep(.01)
        self.fail("no bun child")

    def allowed(self, pid, worker=None, tree=None):
        return (worker or self.worker)["tool_transport"](pid, os.getpid(), tree or self.tree)

    def negatives(self):
        """Each case differs from the allowed node helper in one input."""
        script = self.plugin / "start.mjs"
        # A relative path that names the plugin from the plugin directory through a link.
        (self.plugin / "home").symlink_to(self.root / "home")
        relative = Path(*PLUGIN, "start.mjs")
        return {
            "exe": lambda: self.spawn([script], exe="deno"),
            "argv": lambda: self.spawn([script, "--x"]),
            "layout": lambda: self.spawn([self.other / "start.mjs"], cwd=self.other),
            "name": lambda: self.spawn([self.plugin / "server.mjs"]),
            "cwd": lambda: self.spawn([script], cwd=self.root),
            "absolute": lambda: self.spawn([relative]),
            # `..` as the version runs a script from outside the version directory.
            "traversal": lambda: self.spawn([self.plugin.parent / ".." / "start.mjs"],
                                            cwd=self.plugin.parent.parent),
            "pipe": lambda: self.spawn([script], stdin="pipe"),
            # The same layout inside the tree being removed.
            "tree": lambda: self.spawn([script]),
        }

    def test_wait_for_a_command_line_has_an_end(self):
        # An exited process that nobody has collected yet keeps an empty command line.
        gone = subprocess.Popen(["true"])
        self.addCleanup(gone.wait)
        os.waitid(os.P_PID, gone.pid, os.WEXITED | os.WNOWAIT)
        with self.assertRaisesRegex(self.failureException, f"process {gone.pid} still has no command line"):
            self.started(gone.pid, seconds=.05)

    def test_context_mode_helper_and_bun_child_are_allowed(self):
        node = self.spawn([self.plugin / "start.mjs"], bun=True)
        self.assertTrue(self.allowed(node))
        self.assertTrue(self.worker["tool_transport"](self.child(node), node, self.tree))

    def test_lookalikes_are_rejected(self):
        os.chdir(self.plugin)
        self.addCleanup(os.chdir, Path(__file__).resolve().parent)
        for case, start in self.negatives().items():
            with self.subTest(case=case):
                self.assertFalse(self.allowed(start(), tree=self.root if case == "tree" else None))
        with self.subTest(case="tree root"):
            self.assertFalse(self.allowed(self.spawn([self.plugin / "start.mjs"]), tree=self.plugin))

    def test_each_predicate_is_needed(self):
        # Dropping a predicate must let exactly its near miss through.
        os.chdir(self.plugin)
        self.addCleanup(os.chdir, Path(__file__).resolve().parent)
        starts = self.negatives()
        for case, predicate in [
            ("exe", 'exe in ("node", "bun")'),
            ("argv", "len(args) == 3 and not args[2]"),
            ("layout", 'path.parts[-6:-2] == ("plugins", "cache", "context-mode", "context-mode")'),
            ("name", 'path.name == "start.mjs"'),
            ("cwd", "cwd == path.parent.resolve()"),
            ("absolute", "path.is_absolute()"),
            ("traversal", '".." not in path.parts'),
            ("tree", "tree != cwd and tree not in cwd.parents"),
        ]:
            with self.subTest(predicate=predicate):
                tree = self.root if case == "tree" else None
                self.assertTrue(self.allowed(starts[case](), load_worker(predicate), tree))

    def test_node_and_bun_child_pass_together(self):
        me = os.getpid()
        node = self.spawn([self.plugin / "start.mjs"], bun=True)
        bun = self.child(node)
        users = {me: (os.getppid(), "0"), node: (me, "0"), bun: (node, "0")}
        self.worker["occupants"] = lambda tree, session: users
        self.assertEqual(self.worker["strangers"](self.tree, 0, {me: users[me]}), set())
        # The same PID with another start time is another process.
        self.assertEqual(self.worker["strangers"](self.tree, 0, {me: (1, "1")}), {me, node, bun})

    def test_refusal_names_the_process_without_later_arguments(self):
        me = os.getpid()
        node = self.spawn([self.plugin / "start.mjs"])
        stray = self.spawn([self.other / "start.mjs", "--token", "SECRET"], cwd=self.other,
                           argv0="evil\nline" + "A" * 200)
        uri = self.spawn([self.other / "start.mjs"], cwd=self.other, argv0="db://alice:hun@ter2@host/x")
        users = {me: (os.getppid(), "0"), node: (me, "0"), stray: (me, "0"), uri: (me, "0")}
        with self.assertRaises(self.worker["Retain"]) as caught:
            self.check(users, {me: users[me]})
        message = str(caught.exception)
        self.assertIn(f"another process uses the tree or terminal: {stray} node [evil?line", message)
        self.assertIn(str(self.other / "start.mjs"), message)
        self.assertIn("A" * 71 + " ", message)
        self.assertNotIn("A" * 72, message)
        self.assertNotIn("SECRET", message)
        self.assertNotIn("\n", message)
        self.assertNotIn(f"{node} ", message)
        self.assertIn(f"{uri} node [db://***@host/x ", message)
        self.assertNotIn("ter2", message)

    def test_occupant_without_stdin_is_named(self):
        me = os.getpid()
        stray = subprocess.Popen(["node", self.other / "wait.sh"], executable=self.root / "bin/node",
                                 preexec_fn=lambda: os.close(0), start_new_session=True)
        self.addCleanup(stray.wait)
        self.addCleanup(os.killpg, stray.pid, signal.SIGKILL)  # and the sleep it started
        self.started(stray.pid)
        users = {me: (os.getppid(), "0"), stray.pid: (me, "0")}
        with self.assertRaises(self.worker["Retain"]) as caught:
            self.check(users, {me: users[me]})
        self.assertIn(f"{stray.pid} node [node ", str(caught.exception))

    def test_many_occupants_are_listed_and_cut(self):
        # A PID that was ours but started at another time is another process.
        stray = self.spawn([self.other / "start.mjs"], cwd=self.other)
        gone = range(4194305, 4194312)
        with self.assertRaises(self.worker["Retain"]) as caught:
            self.check({stray: (1, "1"), **{pid: (1, "0") for pid in gone}}, {stray: (1, "0")})
        message = str(caught.exception)
        self.assertTrue(message.startswith("another process uses the tree or terminal: "), message)
        self.assertIn(f"{stray} node [node {self.other / 'start.mjs'}]", message)
        self.assertIn("4194305 (gone)", message)
        self.assertIn("+3 more", message)
        self.check({}, {})


if __name__ == "__main__":
    if Path(__file__).name == "orca":
        fake_orca()
    else:
        unittest.main()
