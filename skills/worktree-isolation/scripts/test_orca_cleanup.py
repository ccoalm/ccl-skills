"""Exercise the real scheduler and worker against a disposable Git repo and fake Orca."""
import json
import os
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
        ready = n > 1 and case != "timeout"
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
        if case == "multiple":
            message = "proposed-next: later\n" + message
        if case == "followup":
            message = "proposed-next: keep working " + suffix
        if case == "quote":
            message = "> " + message
        if case == "stale":
            message = "proposed-next: done — old"
        if case in ("continued", "stale-wait") and n >= 3:
            ready = False
        reopened = case == "sent-back" and (directory / "read").exists()
        row = dict(agentType=agent, hasLivePty=True, interrupted=case == "interrupted",
                   paneKey="tab:leaf", orcaSessionId="s", state="done" if ready else "working",
                   stateStartedAt=2 if ready else 1, lastAssistantMessage=message if ready else "")
        if reopened:
            # A Stop hook sent the turn back after the receipt reply.
            row.update(state="working", stateStartedAt=3)
        if case == "no-pty" and n > 1:
            del row["hasLivePty"]
        if case in ("no-message", "stale-wait") and n == 2:
            del row["lastAssistantMessage"]
        if case == "initial" and n == 1:
            row["state"] = "done"
        if case == "unchanged":
            row["stateStartedAt"] = 1
        agents = [] if closed or case == "unknown" else [row]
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
        if case == "no-address" and n > 1:
            workspace["address"] = None
        rows = [workspace] if tree.exists() else []
        result = dict(truncated=case == "partial", worktrees=rows, totalCount=len(rows))
    elif command == ["terminal", "list"]:
        assert args[2:4] == ["--worktree", "identity:test"]
        terminal = dict(handle="term_x", worktreeId=worktree, worktreePath=str(tree),
                        tabId="tab", leafId="leaf", agentIdentity=agent, executionHostId="local",
                        connected=True, orphaned=False, writable=True, verdict="live",
                        incarnationId="old", lastOutputAt=12)
        if case == "replacement" and n > 1:
            terminal["incarnationId"] = "new"
        if case == "input" and n > 2:
            terminal["lastOutputAt"] += n
        if case == "changed-unknown" and calls.read_text().count("agent read") == 1:
            # Only the recheck that also lacks a state sees new output; later reads look unchanged.
            terminal["lastOutputAt"] += 1
        if case == "no-output-time" and n > 1:
            del terminal["lastOutputAt"]
        rows = [] if closed else [terminal]
        if n > 1 and case == "second":
            rows.append(dict(terminal, handle="term_y"))
        result = dict(truncated=case == "truncated", totalCount=len(rows), terminals=rows)
    elif command == ["agent", "read"]:
        assert args[2] == "orca_session_id:s"
        text = "proposed-next: done — verified " + suffix
        if case == "old-history":
            text = "old final reply"
        result = dict(orcaSessionId="s", kind="chat" if case == "kind" else "terminal",
                      entries=[dict(role="assistant", kind="message", text=text)],
                      state="working" if case == "hook" else "done")
        reads = calls.read_text().count("agent read")
        if (case in ("unknown-state", "chat-unknown") and reads == 1) \
                or (case in ("late-unknown", "changed-unknown") and reads == 2) \
                or case in ("sent-back", "unknown-forever"):
            # Orca leaves out state while the transcript does not show a finished turn.
            del result["state"]
            (directory / "read").touch()
        if case == "chat-unknown" and reads == 1:
            result["kind"] = "chat"
        if case == "null-state":
            result["state"] = None
    elif command == ["terminal", "close"]:
        assert args == ["terminal", "close", "--terminal", "term_x", "--json"]
        if case == "close-failed":
            sys.exit(1)
        (directory / "closed").touch()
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


def default_hangup():
    # A runner under nohup would pass its ignored SIGHUP on and hide a lost worker.
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGHUP})


class Cleanup(unittest.TestCase):
    def probe(self, case, provider="codex", edit=None, reason=None):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            main = root / "main"
            tree = main / "tree"
            main.mkdir()
            cli = root / "orca"
            cli.write_text("#!/usr/bin/env python3\n" + Path(__file__).read_text())
            cli.chmod(0o700)
            env = dict(os.environ, ORCA_TERMINAL_HANDLE="term_x", ORCA_CLI_COMMAND=str(cli),
                       ORCA_PANE_KEY="other" if case == "pane" else "tab:leaf",
                       ORCA_WORKTREE_ID="git::" + str(tree), CASE=case, PROVIDER=provider,
                       WORKTREE_SELF_CLEANUP_TIMEOUT_MS="2000" if case in ("timeout", "unknown-forever", "null-state",
                                                                    "stale-wait")
                       else "20000",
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
                body = worker.read_text().replace("QUIET_SECONDS = 5", "QUIET_SECONDS = 0.03")
                if edit:
                    self.assertIn(edit, body)
                    body = body.replace(edit, "False" if case in ("outside", "detached") else "True", 1)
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
                cmd = ["bash", "-c", 'if [ "$CASE" != background ]; then cd ..; fi; '
                       'prefix=""; if [ "$CASE" = detached ]; then prefix=setsid; fi; '
                       '$prefix sleep 20 </dev/null >/dev/null 2>&1 & p=$!; '
                       '"$@"; rc=$?; kill "$p"; wait "$p"; exit "$rc"', "launch", *cmd]
            if case == "missing":
                env.pop("ORCA_PANE_KEY")
            host = root / "orca-terminal-host"
            shutil.copy("/bin/bash", host)
            cmd = [host, "-c", '"$@"; exit $?', "host", *cmd]
            result = subprocess.run(cmd, env=env, cwd=tree, capture_output=True, text=True,
                                    start_new_session=True, timeout=12, preexec_fn=default_hangup)
            log = main / ".git/worktree-self-cleanup.log"
            if result.returncode == 0:
                token = re.search(r"cleanup-[a-f0-9]{12}", result.stdout)
                self.assertTrue(token, result.stdout)
                (main / "receipt").write_text(token[0])
                for _ in range(300):
                    if re.search("removed |kept |incomplete ", log.read_text()):
                        break
                    time.sleep(.05)
                else:
                    self.fail(log.read_text())
            else:
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertIn(case, ["partial", "pane", "truncated", "interrupted", "external", "initial",
                                     "child", "unknown", "background", "outside", "detached", "missing"],
                              result.stderr)
                if case in ("outside", "background", "detached"):
                    self.assertIn("another process uses the tree or terminal", result.stderr)
            calls = (main / "calls").read_text() if (main / "calls").exists() else ""
            self.assertNotIn("verified", log.read_text())
            # A missing lock guard loses the terminal, but Git still rejects removal.
            attempted = (case in ("done", "async", "nested", "unknown-state", "late-unknown", "no-message")
                         or edit is not None)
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
            elif case != "close-shape":
                self.assertNotIn("Error", log.read_text())

    def test_agents(self):
        for agent in ("codex", "claude", "other"):
            with self.subTest(agent=agent):
                self.probe("done", agent)

    def test_asynchronous_removal(self):
        self.probe("async")

    def test_mutations(self):
        for case, check in [
            ("outside", "int(fields[3]) == session"),
            ("detached", "parent in pane"),
            ("initial", 'agent["state"] == "working"'),
            ("unchanged", 'agent["stateStartedAt"] > self.started'),
            ("multiple", 'reply.count("proposed-next:") == 1'),
            ("child", 'row["childWorktreeIds"] == []'),
            ("kind", 'history["kind"] == "terminal"'),
            ("partial", 'data["truncated"] is False'),
            ("second", 'len(terms) == count'),
            ("chat", 'len(agents) == count'),
            ("pane", 'terminal["tabId"] + ":" + terminal["leafId"] == self.pane == agent["paneKey"]'),
            ("replacement", "self.identity == identity"),
            ("wrong-exit", 'wait["handle"] == self.handle'),
            ("interrupted", 'agent.get("interrupted") is False'),
            ("hook", 'history["state"] == "done"'),
            ("changed-unknown", "all(seen is None or seen == known for seen, known in zip(self.seen, final))"),
            ("lock", 'not (self.gitdir / "locked").exists()'),
        ]:
            with self.subTest(guard=check):
                self.probe(case, edit=check)

    def test_background(self):
        self.probe("background")
        self.probe("outside")
        self.probe("detached")

    def test_nested_pty(self):
        self.probe("nested")

    def test_optional_fields(self):
        # Orca leaves out fields it cannot establish; each case must end in a readable outcome.
        for case, reason in [
            ("unknown-state", "removed "),
            ("no-message", "removed "),
            ("sent-back", ": another turn started"),
            ("unknown-forever", ": timeout while the transcript state is unknown"),
            ("null-state", ": timeout while the transcript state is unknown"),
            ("late-unknown", "removed "),
            ("changed-unknown", ": new output or follow-up"),
            ("chat-unknown", ": turn still active or unknown"),
            ("stale-wait", ": timeout\n"),
            ("no-output-time", ": cannot verify originating terminal"),
            ("no-pty", ": cannot verify originating terminal"),
            ("no-address", ": workspace changed or has children"),
            ("close-shape", ": KeyError 'close'"),
        ]:
            with self.subTest(case=case):
                self.probe(case, reason=reason)

    def test_old_history(self):
        self.probe("old-history")

    def test_kept(self):
        for case in ("initial", "unchanged", "kind", "multiple", "child", "unknown", "missing",
                     "pane", "partial", "interrupted", "external", "chat", "second", "truncated",
                     "late", "ignored", "newfile", "commit", "lock", "continued", "hook",
                     "followup", "timeout", "quote", "stale", "reuse", "input", "replacement",
                     "close-failed", "wrong-exit", "after-close", "joined", "false-success"):
            with self.subTest(case=case):
                self.probe(case)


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
        return process.pid

    def child(self, pid):
        children = Path(f"/proc/{pid}/task/{pid}/children")
        for _ in range(200):
            kids = children.read_text().split()
            if kids and Path(os.readlink(f"/proc/{kids[0]}/exe")).name == "bun":
                self.addCleanup(lambda: os.kill(int(kids[0]), signal.SIGKILL))
                return int(kids[0])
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
        self.assertEqual(self.worker["own_processes"](self.tree, 0, {me}), users)

    def test_refusal_names_the_process_without_later_arguments(self):
        me = os.getpid()
        node = self.spawn([self.plugin / "start.mjs"])
        stray = self.spawn([self.other / "start.mjs", "--token", "SECRET"], cwd=self.other,
                           argv0="evil\nline" + "A" * 200)
        uri = self.spawn([self.other / "start.mjs"], cwd=self.other, argv0="db://alice:hun@ter2@host/x")
        users = {me: (os.getppid(), "0"), node: (me, "0"), stray: (me, "0"), uri: (me, "0")}
        self.worker["occupants"] = lambda tree, session: users
        with self.assertRaises(self.worker["Retain"]) as caught:
            self.worker["own_processes"](self.tree, 0, {me})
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
                                 preexec_fn=lambda: os.close(0))
        self.addCleanup(stray.wait)
        self.addCleanup(stray.kill)
        users = {me: (os.getppid(), "0"), stray.pid: (me, "0")}
        self.worker["occupants"] = lambda tree, session: users
        with self.assertRaises(self.worker["Retain"]) as caught:
            self.worker["own_processes"](self.tree, 0, {me})
        self.assertIn(f"{stray.pid} node [node ", str(caught.exception))

    def test_late_occupant_is_named(self):
        cleanup = object.__new__(self.worker["Cleanup"])
        cleanup.tree, cleanup.session = self.root, 0
        stray = self.spawn([self.other / "start.mjs"], cwd=self.other)
        cleanup.users = {stray: (1, "0")}
        gone = range(4194305, 4194312)
        self.worker["occupants"] = lambda tree, session: {
            stray: (1, "1"), **{pid: (1, "0") for pid in gone}}
        with self.assertRaises(self.worker["Retain"]) as caught:
            cleanup.check_processes()
        message = str(caught.exception)
        self.assertTrue(message.startswith("another process uses this tree or terminal: "), message)
        self.assertIn(f"{stray} node [node {self.other / 'start.mjs'}]", message)
        self.assertIn("4194305 (gone)", message)
        self.assertIn("+3 more", message)
        cleanup.users = {}
        self.worker["occupants"] = lambda tree, session: {}
        cleanup.check_processes(empty=True)


if __name__ == "__main__":
    if Path(__file__).name == "orca":
        fake_orca()
    else:
        unittest.main()
