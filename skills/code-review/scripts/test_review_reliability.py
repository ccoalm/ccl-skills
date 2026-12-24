#!/usr/bin/env python3
"""Offline checks of completion, commit snapshots and packet selection."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import check_test_delta as detector
import review_diff as runner
import review_gate as gate

HERE = Path(__file__).resolve().parent
HOOK = HERE.parents[2] / "hooks/remind-review-covers-head.sh"
MODULE = """import unittest

class Checks(unittest.TestCase):
    def test_size(self):
        size = len('abc')
        self.assertGreater(size, 1)
"""
ADDITION = "        self.assertEqual(size, 3)\n"


class Repository(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args])

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD").decode().strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.top = Path(temp.name).resolve()
        self.repo = self.top / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "target")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.flag = self.repo / "flag"
        self.flag.write_text("original\n")
        self.base = self.commit()
        self.git("checkout", "-qb", "topic")
        self.flag.write_text("frozen\n")
        self.testfile = self.repo / "test_size.py"
        self.testfile.write_text(MODULE)
        (self.repo / "link").symlink_to(self.top / "outside")
        self.head = self.commit()
        self.receipt = self.repo / ".git/ccl-code-review/last-review.json"

    def remind(self):
        event = {"cwd": str(self.repo), "tool_input": {"command": "gh pr create --fill"}}
        return subprocess.check_output(["bash", str(HOOK)], input=json.dumps(event), text=True)

    def test_packet_branch_vs_tip(self):
        self.git("checkout", "-q", "target")
        self.flag.write_text("target advanced\n")
        tip = self.commit()
        self.git("checkout", "-q", "topic")
        for ref, expected in (("target", self.base), (tip, tip)):
            with self.subTest(ref=ref):
                args = gate.build_parser().parse_args([
                    "--mode", "review", "--implementer-family", "codex",
                    "--cwd", os.path.relpath(self.repo), "--base", ref, "--paths", "./flag"])
                actual = gate.base_derived_candidate(args, Path(args.cwd), time.monotonic() + 10)
                self.assertEqual(actual, self.git("diff", expected, "--", "flag"))
                self.assertEqual(args.paths, ["./flag"])
                self.assertEqual(args.cwd, str(self.repo))

    def test_location_arguments(self):
        alias = self.top / "alias"
        alias.symlink_to(self.repo)
        args = runner.parse_args(["--cwd", str(alias), "--out", str(alias / "out"),
                                  "--implementer-family", "codex", "--intent", "check"])
        self.assertEqual((args.cwd, args.out), (str(self.repo), str(self.repo / "out")))

    def test_protected_packet_link(self):
        packet = self.top / "packet"
        packet.write_text("private input")
        link = self.top / "link"
        link.symlink_to(packet)
        args = gate.build_parser().parse_args(["--mode", "review", "--implementer-family", "codex",
                                               "--cwd", str(self.repo), "--diff-file", str(link)])
        with self.assertRaises(gate.GateError):
            gate.freeze_packet(args, time.monotonic() + 10)

    def review(self, snapshot, tamper=False, copy=False, move=True):
        out = self.top / "result"
        seen = {}
        client = mock.Mock(copy=copy, live=False)
        client.name = "fixture"

        def select(*unused):
            if move:
                self.flag.write_text("live\n")
                self.git("branch", "-f", "target", self.head)
            return [runner.clients.Reviewer(client, "claude", None, None)], []

        def inspect(config, prompt, cwd, scratch, budget, meta, context):
            file = Path(cwd) / "flag"
            patch = Path(context.diff_file)
            seen.update(root=Path(cwd), flag=file.read_text(), patch=patch.read_bytes(), context=context)
            if snapshot:
                self.assertFalse((Path(cwd) / "link").is_symlink())
                self.assertFalse(file.stat().st_mode & 0o222)
                self.assertFalse(Path(cwd).stat().st_mode & 0o222)
                self.assertNotIn(str(self.repo) + "/", prompt)
                if tamper == "patch":
                    patch.chmod(0o600)
                    patch.write_text("changed patch")
                    self.assertEqual(file.read_text(), "frozen\n")
                elif tamper:
                    file.chmod(0o600)
                    file.write_text("mutated")
            return runner.clients.Run("ran", 0, "No findings.", completed=True, read_diff=True)

        client.run.side_effect = inspect
        # The developer's own review config must not choose this run's host.
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": f"{self.repo}-config", "CODE_REVIEW_HOST": "local"}), \
                mock.patch.object(runner.clients, "select_reviewers", select), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = runner.main(["--mode", "challenge", "--cwd", str(self.repo), "--base", "target",
                              "--out", os.path.relpath(out), "--intent", "check", "--watch", "none",
                              "--implementer-family", "codex"] + (["--snapshot"] if snapshot else []))
        return rc, json.loads(out.read_text()), seen

    def test_live_change_voids_verdict(self):
        rc, result, seen = self.review(False)
        self.assertEqual(seen["flag"], "live\n")
        self.assertEqual((rc, result["reason_code"]), (2, "candidate_changed"))

    def test_snapshot_ignores_live_attributes(self):
        expected = self.git("diff", self.base, self.head)
        (self.repo / ".gitattributes").write_text("flag -diff\n")
        (self.repo / ".git/info/attributes").write_text("test_size.py -diff\n")
        self.assertNotEqual(self.git("diff", self.base, self.head), expected)
        rc, _, seen = self.review(True)
        self.assertEqual(rc, 0)
        self.assertEqual(seen["patch"], expected)

    def test_snapshot_receipt(self):
        rc, result, seen = self.review(True)
        self.assertEqual(rc, 0)
        self.assertEqual(seen["flag"], "frozen\n")
        self.assertEqual(seen["patch"], self.git("diff", self.base, self.head))
        self.assertEqual((result["base"], result["head"]), (self.base, self.head))
        self.assertFalse(seen["root"].exists())
        receipt = json.loads(self.receipt.read_text())
        self.assertEqual(receipt["head"], self.head)
        self.assertIn("The review covers only the commit", self.remind())
        self.flag.write_text("frozen\n")
        self.assertEqual(self.remind(), "")
        self.flag.write_text("later\n")
        self.commit()
        self.assertIn("HEAD", self.remind())

    def test_snapshot_copy_client(self):
        rc, _, seen = self.review(True, copy=True)
        self.assertEqual((rc, seen["flag"]), (0, "frozen\n"))

    def test_codex_checkout_requirement(self):
        clients = runner.clients
        for snapshot in (False, True):
            with self.subTest(snapshot=snapshot):
                rc, _, seen = self.review(snapshot, move=False)
                self.assertEqual(rc, 0)
                home = tempfile.mkdtemp(dir=self.top)
                with mock.patch.object(clients, "private_codex_home", return_value=home), \
                        mock.patch.object(clients, "run_child", return_value=clients.Run("ran", 0, "")) as run:
                    clients.Codex().run((None, [], None, None), "", str(seen["root"]),
                                        str(self.top), 1, {}, seen["context"])
                argv = run.call_args.args[0]
                self.assertEqual("--skip-git-repo-check" in argv, snapshot)
                self.assertEqual(argv[argv.index("-s") + 1], "read-only")

    def test_snapshot_mutation(self):
        rc, result, seen = self.review(True, tamper=True)
        self.assertEqual((rc, result["reason_code"]), (2, "candidate_changed"))
        self.assertFalse(seen["root"].exists())

    def test_snapshot_patch_mutation(self):
        rc, result, seen = self.review(True, tamper="patch")
        self.assertEqual((rc, result["reason_code"]), (2, "candidate_changed"))
        self.assertFalse(seen["root"].exists())

    def test_completion_requires_execution(self):
        # The original test is collected and passes, but never reaches the addition.
        self.testfile.write_text(MODULE + "        if size: return\n")
        self.commit()
        self.assertEqual(self.review(False, move=False)[0], 0)
        self.testfile.write_text(self.testfile.read_text() + ADDITION)
        self.commit()
        with self.assertRaisesRegex(ValueError, "unproven"):
            detector.decide(str(self.repo), True)
        with self.assertRaisesRegex(ValueError, "trusted"):
            detector.decide(str(self.repo), False)
        self.receipt.unlink()
        with self.assertRaisesRegex(ValueError, "challenge"):
            detector.decide(str(self.repo), True)

    def test_timeout_requires_review(self):
        self.assertEqual(self.review(False, move=False)[0], 0)
        self.testfile.write_text(MODULE + ADDITION)
        self.commit()
        with mock.patch.object(runner.Candidate, "materialize", side_effect=runner.DiffExpired):
            with self.assertRaises(runner.DiffExpired):
                detector.decide(str(self.repo), True)

    def test_nested_test_module(self):
        nested = self.repo / "sample-package" / "test_size.py"
        nested.parent.mkdir()
        self.testfile.rename(nested)
        self.commit()
        self.assertEqual(self.review(False, move=False)[0], 0)
        nested.write_text(MODULE + ADDITION)
        self.commit()
        self.assertFalse(detector.decide(str(self.repo), True)["review_required"])

    def test_imports_candidate_module(self):
        (self.repo / "review_diff.py").write_text("SCHEMA_VERSION = 4\n")
        module = "import review_diff\n" + MODULE.replace("len('abc')", "review_diff.SCHEMA_VERSION")
        self.testfile.write_text(module)
        self.commit()
        self.assertEqual(self.review(False, move=False)[0], 0)
        self.testfile.write_text(module + ADDITION)
        self.commit()
        with self.assertRaisesRegex(ValueError, "unproven"):
            detector.decide(str(self.repo), True)
        self.testfile.write_text(module + ADDITION.replace("3", "4"))
        self.commit()
        self.assertFalse(detector.decide(str(self.repo), True)["review_required"])

    def test_mixed_delta(self):
        self.assertEqual(self.review(False, move=False)[0], 0)
        self.testfile.write_text(MODULE + ADDITION)
        self.flag.write_text("mixed\n")
        self.commit()
        with self.assertRaisesRegex(ValueError, "one existing"):
            detector.decide(str(self.repo), True)

    def test_completion(self):
        self.assertEqual(self.review(False, move=False)[0], 0)
        receipt = self.receipt.read_bytes()
        enhanced = MODULE + ADDITION
        for label, text in {
            "green": enhanced,
            "delete": MODULE.split("        self.assert")[0],
            "skip": enhanced.replace("    def", "    @unittest.skip('skip')\n    def"),
            "uncollected": enhanced.replace("test_size", "check_size"),
            "fixture": enhanced.replace("size = len", "if not getattr(self, 'ready', False): return\n        size = len"),
            "xfail": enhanced.replace("    def", "    @unittest.expectedFailure\n    def"),
            "only": enhanced + "    # only\n",
            "tolerance": MODULE.replace("Greater(size, 1)", "AlmostEqual(size, 1, delta=5)"),
            "statuses": MODULE.replace("Greater(size, 1)", "In(size, (1, 3))"),
            "red": MODULE + ADDITION.replace("3", "4"),
            "unknown": MODULE + "        check(size)\n",
            "dirty": enhanced,
        }.items():
            with self.subTest(case=label):
                self.testfile.write_text(text)
                head = self.commit()
                if label == "dirty":
                    self.flag.write_text("not committed")
                self.assertIn("check_test_delta.py", self.remind())
                proc = subprocess.run([sys.executable, str(HERE / "check_test_delta.py"),
                                       "--cwd", str(self.repo), "--run"], text=True, capture_output=True, timeout=15)
                self.assertEqual(proc.returncode, 0 if label == "green" else 1, proc.stderr)
                decision = json.loads(proc.stdout)
                self.assertEqual(decision["review_required"], label != "green")
                if label == "green":
                    self.assertEqual((decision["challenged"], decision["head"]), (self.head, head))
                self.assertEqual(self.receipt.read_bytes(), receipt)


if __name__ == "__main__":
    unittest.main()
