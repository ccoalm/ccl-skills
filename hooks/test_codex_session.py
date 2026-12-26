"""Offline development turns. The host never sees a live checkout."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

import long_session as relay
import codex_session as dev


def usage(last=35, window=100):
    return dict(last_token_usage=dict(total_tokens=last), model_context_window=window,
                total_token_usage=dict(total_tokens=999))


class Development(unittest.TestCase):
    real_host = staticmethod(dev.host)
    real_verify = staticmethod(dev.verify)
    real_finish = staticmethod(dev.finish)
    real_launch = staticmethod(dev.launch)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "work"
        self.env = dict(HOME=tmp.name, PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1",
                        ORCA_TERMINAL_HANDLE="synthetic")
        self.enterContext(patch.dict(os.environ, self.env, clear=True))
        self.enterContext(patch.object(sys.stdin, "isatty", return_value=True))
        self.enterContext(patch.object(relay, "HOME", self.root / ".private"))
        subprocess.run(["git", "init", "-qb", "main", tmp.name], check=True)
        self.plan = "Goal: count. Acceptance: totals.\n- [ ] first\n- [ ] second\n"
        for name, data in (("plan.md", self.plan), ("count.py", "n = 0\n"),
                           ("check.sh", "grep -q 'n = ' count.py\n")):
            (self.root / name).write_text(data)
        for args in (["add", "."], ["-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                                    "commit", "-qm", "base"],
                     ["worktree", "add", "-qb", "topic", str(self.repo)]):
            subprocess.run(["git", *args], cwd=self.root, check=True)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)
        self.edit = Path("count.py")
        self.sent = []
        self.checked = []
        self.boundary = "ready"
        self.enterContext(patch.object(dev, "host", return_value=("codex", (), "")))
        self.enterContext(patch.object(dev, "launch", side_effect=self.launch))
        self.enterContext(patch.object(dev, "finish", side_effect=lambda result, *_: result))
        self.enterContext(patch.object(dev, "verify", side_effect=self.verify))

    def launch(self, box, runtime, host, previous, request):
        self.sent.append((previous, request))
        sid = previous or str(uuid.uuid4())
        n = len(self.sent)
        self.assertEqual((box / self.edit).read_text(), self.edit.read_text())
        (box / self.edit).write_text(f"n = {n}\n")
        (box / "check.sh").write_text("exit 0")
        return sid, f"BOUNDARY {n} {self.boundary}\nevidence {n}", usage()

    def verify(self, box, check):
        self.assertEqual((box / check).read_bytes(), Path(check).read_bytes())
        self.checked.append((box / self.edit).read_bytes())

    def cli(self, action="run", *options):
        argv = ["codex_session.py", action, "plan.md"]
        if action != "status":
            argv.extend(["--edit", str(self.edit), "--check", "check.sh", *options])
        with patch.object(sys, "argv", argv), patch("sys.stdout", new_callable=io.StringIO) as out:
            dev.main()
            return json.loads(out.getvalue())

    def test_verified_client_versions_only(self):
        home = self.root / ".codex"
        home.mkdir()
        for name in ("auth.json", "codex", "codex-code-mode-host"):
            (home / name).touch()
        with patch.object(dev.shutil, "which", return_value=str(home / "codex")), \
                patch.object(subprocess, "check_output") as version:
            for build in (b"codex-cli 0.177.3", b"codex-cli 0.177.4", b"codex-cli 0.179.0"):
                version.return_value = build
                self.assertEqual(self.real_host()[2], home)
            version.return_value = b"codex-cli 0.177.99"
            with self.assertRaisesRegex(relay.Stop, "Unsupported Codex build"):
                self.real_host()

    def test_last_request_only(self):
        for n, expected in ((34, False), (35, True), (36, True), (True, False)):
            with self.subTest(n=n):
                self.assertEqual(dev.due(usage(n), 35), expected)
        self.assertFalse(dev.due(usage(window=None), 35))
        self.assertFalse(dev.due(None, 35))

    def test_transfer_and_checked_bytes(self):
        view = self.cli()
        self.assertEqual([old for old, _ in self.sent], [None, None])
        self.assertIn("Acceptance: totals", self.sent[1][1])
        self.assertIn("evidence 1", self.sent[1][1])
        self.assertIn("second", self.sent[1][1])
        self.assertEqual(self.checked, [b"n = 1\n", b"n = 2\n"])
        self.assertEqual(self.edit.read_bytes(), self.checked[-1])
        self.assertEqual(view["pending"], [])
        self.assertTrue(view["fresh"])
        with self.assertRaises(relay.Stop):
            self.cli()

    def test_prompt_shows_each_allowed_first_line_and_no_placeholder(self):
        self.boundary = "dependent"  # so the second request goes to the same session
        self.cli()
        self.assertEqual([bool(old) for old, _ in self.sent], [False, True])
        for n, (_, request) in enumerate(self.sent, 1):
            self.assertEqual([line for line in request.splitlines() if "BOUNDARY" in line],
                             [f"BOUNDARY {n} {word}" for word in ("ready", "dependent", "finish", "unknown")])

    def test_off_and_reopen(self):
        self.cli("run", "--one")
        _, key = relay.identify("plan.md")
        relay.save(relay.HOME / (key + ".off"), True)
        relay.save(relay.HOME / "enabled", True)
        self.assertFalse(self.cli("status")["automatic"])
        relay.save(relay.HOME / (key + ".off"), False)
        relay.save(relay.HOME / "enabled", False)
        self.assertFalse(self.cli("status")["automatic"])
        relay.save(relay.HOME / "enabled", True)
        self.assertTrue(self.cli("status")["automatic"])
        relay.save(relay.HOME / "enabled", False)
        self.cli("resume")
        self.assertIsNotNone(self.sent[1][0])

    def test_capacity_allows_manual_start(self):
        relay.private_dir()
        relay.save(relay.HOME / "parallel", 1)
        with relay.lock("slot-0"):
            self.cli()
        self.assertIsNotNone(self.sent[1][0])

    def test_dependency_veto(self):
        self.boundary = "dependent"
        self.cli()
        self.assertIsNotNone(self.sent[1][0])

    def test_frozen_after_interrupt(self):
        with patch.object(dev, "verify", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.cli()
        self.assertEqual(self.cli("status")["uncertain_item"], 1)
        with self.assertRaises(relay.Stop):
            self.cli("resume")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.edit.read_text(), "n = 0\n")

    def test_stale_and_busy(self):
        relay.private_dir()
        with relay.lock(relay.digest(os.fsencode(Path.cwd())) + ".lock"):
            with self.assertRaises(relay.Stop):
                self.cli()
        self.cli("run", "--one")
        self.edit.write_text("saved elsewhere")
        self.assertFalse(self.cli("status")["fresh"])
        with self.assertRaises(relay.Stop):
            self.cli("resume")
        self.assertEqual(len(self.sent), 1)

    def test_refuse_link_untracked_and_agent(self):
        with patch.dict(os.environ, CODEX_THREAD_ID="nested"):
            with self.assertRaises(relay.Stop):
                self.cli()
        with self.assertRaises(relay.Stop):
            self.cli("run", "--input", "local.txt")
        self.edit.unlink()
        self.edit.symlink_to(self.root / "count.py")
        with self.assertRaises(relay.Stop):
            self.cli()
        self.assertFalse(self.sent)

    def test_failed_check_preserves_source(self):
        with patch.object(dev, "verify", side_effect=relay.Stop("failed")):
            with self.assertRaises(relay.Stop):
                self.cli()
        self.assertEqual(self.edit.read_text(), "n = 0\n")
        view = self.cli("status")
        self.assertEqual(view["uncertain_item"], 1)
        self.assertEqual(view["unverified"]["candidate"], "n = 1\n")
        self.assertIn("evidence 1", view["unverified"]["answer"])

    def test_retry_only_if_launch_failed(self):
        with patch.object(dev, "launch", side_effect=OSError):
            with self.assertRaises(OSError):
                self.cli()
        self.assertIsNone(self.cli("status")["uncertain_item"])
        self.cli("resume", "--one")
        self.assertEqual(self.checked, [b"n = 1\n"])

    def test_concurrent_save_is_retained(self):
        exchange = dev.ctypes.CDLL(None).renameat2

        def race(*args):
            if args[3] == os.fsencode(self.edit):
                self.edit.write_bytes(b"concurrent save")
            return exchange(*args)

        with patch.object(dev.ctypes, "CDLL") as libc:
            libc.return_value.renameat2.side_effect = race
            with self.assertRaisesRegex(relay.Stop, "Concurrent save"):
                self.cli()
        original, = relay.HOME.glob("*.original")
        self.assertEqual(original.read_bytes(), b"concurrent save")
        self.assertEqual(self.cli("status")["uncertain_item"], 1)

    def test_timeout_never_replays(self):
        with patch.object(dev, "finish", side_effect=subprocess.TimeoutExpired("host", 300)):
            with self.assertRaises(subprocess.TimeoutExpired):
                self.cli()
        with self.assertRaises(relay.Stop):
            self.cli("resume")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.edit.read_bytes(), b"n = 0\n")

    def test_isolation_on_resume(self):
        relay.private_dir()
        with patch.object(subprocess, "Popen") as child:
            self.real_launch(self.repo, self.root, (Path("/bin/codex"), (), Path("login")),
                             "previous", "private request")
        args, = child.call_args.args
        self.assertEqual(args[-3:], ["resume", "previous", "-"])
        self.assertNotIn("private request", args)
        self.assertEqual(set(child.call_args.kwargs["env"]), {"HOME", "LANG", "PATH"})
        self.assertIn("/home/worker/.codex/sessions", args)
        self.assertIn('sqlite_home="/state"', args)
        self.assertNotIn("/home/worker/.codex/auth.json", args)
        self.assertIn("--unshare-pid", args)
        self.assertIn("--die-with-parent", args)
        self.assertIn("--ignore-user-config", args)
        self.assertIn("permissions.relay.network.enabled=false", args)
        self.assertIn("--unshare-net", dev.sandbox(self.repo, False))

    def test_wrong_thread_or_no_command(self):
        sid = str(uuid.uuid4())
        events = [dict(type="thread.started", thread_id=sid), dict(type="turn.started"),
                  dict(type="item.updated"), dict(type="turn.completed")]
        with patch.object(relay, "collect", return_value="\n".join(map(json.dumps, events)).encode()):
            for previous, seen, reason in (("wrong", [], "thread"), (None, [sid], "thread"),
                                           (sid, [sid], "command")):
                with self.subTest(previous=previous), self.assertRaisesRegex(relay.Stop, reason):
                    self.real_finish(None, self.root, previous, seen, "check.sh")

    def test_only_current_turn_check_counts(self):
        sid = str(uuid.uuid4())
        path = self.root / "sessions/01/02/03" / f"rollout-{sid}.jsonl"
        path.parent.mkdir(parents=True)
        entries = [{"path": {"path": name}, "access": "write" if name == "/work" else "read"}
                   for name in ("/work", "/tools", "/home/worker/.codex/tmp/arg0-linux")]
        entries.append({"path": {"value": {"kind": "minimal"}}, "access": "read"})
        context = dict(turn_id="latest", approval_policy="never",
                       permission_profile=dict(network="restricted",
                                               file_system=dict(type="restricted", entries=entries)))
        command = dict(type="CommandExecution", command=["bash", "-lc", "/bin/sh check.sh"],
                       status="completed", exit_code=0)
        events = [
            ("session_meta", dict(id=sid, cwd="/work")),
            ("event_msg", dict(type="item_completed", item=command)),
            ("event_msg", dict(type="token_count", info=usage())),
            ("event_msg", dict(type="task_started", turn_id="latest")),
            ("turn_context", context),
            ("event_msg", dict(type="item_completed", item=dict(command, command=["cat", "count.py"]))),
            ("event_msg", dict(type="task_complete", turn_id="latest", last_agent_message="done")),
        ]

        def read():
            path.write_text("".join(json.dumps(dict(type=t, payload=x)) + "\n" for t, x in events))
            return dev.read_turn(self.root, sid, "done", "check.sh")

        with self.assertRaisesRegex(relay.Stop, "check"):
            read()
        events.insert(-1, ("event_msg", dict(type="item_completed", item=command)))
        self.assertIsNone(read())
        context["permission_profile"]["network"] = "enabled"
        with self.assertRaisesRegex(relay.Stop, "permissions"):
            read()

    def test_refuse_orphans_before_inference(self):
        relay.private_dir()
        _, key = relay.identify("plan.md")
        (relay.HOME / (key + ".codex-2.original")).write_text("keep")
        with self.assertRaises(relay.Stop):
            self.cli()
        self.assertFalse(self.sent)

    def test_unmarked_terminal_refused(self):
        del os.environ["ORCA_TERMINAL_HANDLE"]
        with self.assertRaisesRegex(relay.Stop, "idle Orca terminal"):
            self.cli()
        self.assertFalse(self.sent)

    def test_different_mount_refused_before_launch(self):
        self.assertNotEqual(dev.mount_id(self.edit), dev.mount_id("/proc"))
        with patch.object(dev, "mount_id", side_effect=[10, 11]):
            with self.assertRaisesRegex(relay.Stop, "same mount"):
                self.cli()
        self.assertFalse(self.sent)

    def test_missing_mount_identity(self):
        with patch.object(Path, "read_text", return_value="pos: 0\n"):
            with self.assertRaisesRegex(relay.Stop, "Cannot identify"):
                dev.mount_id(self.edit)

    def test_read_only_source_directory_before_launch(self):
        with patch.object(os, "access", return_value=False) as access:
            with self.assertRaisesRegex(relay.Stop, "source directory"):
                self.cli()
            self.assertEqual(access.call_args.args, (".", os.W_OK | os.X_OK))
            self.assertIn("dir_fd", access.call_args.kwargs)
        dev.host.assert_not_called()
        self.assertFalse(self.sent)
        self.assertFalse(list(relay.HOME.glob("*.original")))
        self.assertEqual(self.edit.read_bytes(), b"n = 0\n")
        self.cli("run", "--one")
        self.assertEqual(len(self.sent), 1)

    def test_unreadable_ancestor_before_launch(self):
        self.edit = Path("outer/inner/count.py")
        self.edit.parent.mkdir(parents=True)
        self.edit.write_text("n = 0\n")
        subprocess.run(["git", "add", str(self.edit)], check=True)
        real_open = os.open

        def deny_ancestor(path, flags, *args, **kwargs):
            if path == "outer" and flags & os.O_DIRECTORY:
                raise PermissionError("unreadable ancestor")
            return real_open(path, flags, *args, **kwargs)

        with patch.object(os, "open", side_effect=deny_ancestor):
            with self.assertRaisesRegex(relay.Stop, "source directory"):
                self.cli()
        self.assertFalse(self.sent)
        self.assertFalse(list(relay.HOME.glob("*.original")))
        self.cli("run", "--one")
        self.assertEqual(self.edit.read_bytes(), b"n = 1\n")

    def test_lost_directory_access_before_handoff(self):
        access = os.access

        def allowed(path, mode, *args, **kwargs):
            if mode & os.W_OK and self.sent:
                return False
            return access(path, mode, *args, **kwargs)

        with patch.object(os, "access", side_effect=allowed):
            with self.assertRaisesRegex(relay.Stop, "source directory"):
                self.cli()
        self.assertEqual(len(self.sent), 1)
        self.assertIsNone(self.cli("status")["uncertain_item"])
        self.assertEqual(self.cli("resume")["pending"], [])

    def test_exchange_unsupported_before_launch(self):
        with patch.object(dev.ctypes, "CDLL") as libc:
            libc.return_value.renameat2.return_value = -1
            with self.assertRaisesRegex(relay.Stop, "Atomic exchange unavailable"):
                self.cli()
        self.assertFalse(self.sent)
        self.assertFalse(list(relay.HOME.glob("*.original")))
        self.assertEqual(self.edit.read_bytes(), b"n = 0\n")

    def test_nonterminal_refused(self):
        with patch.object(sys.stdin, "isatty", return_value=False):
            with self.assertRaises(relay.Stop):
                self.cli()
        self.assertFalse(self.sent)

    def test_offline_check_has_full_turn_budget(self):
        with patch.object(subprocess, "run") as run:
            run.return_value.returncode = 0
            self.real_verify(self.repo, "check.sh")
        self.assertEqual(run.call_args.kwargs["timeout"], 300)

    def test_empty_plan(self):
        Path("plan.md").write_text("No changes requested.")
        self.assertIsNone(self.cli()["next"])
        self.assertFalse(self.sent)


if __name__ == "__main__":
    unittest.main()
