#!/usr/bin/env python3
"""Tests for review_receipt.py, the one writer of the worktree review receipt.

The packet controller (review_gate.py) and the diff-first runner
(review_diff.py) both write <git-dir>/ccl-code-review/last-review.json
through it. Run directly: python3 test_review_receipt.py
"""
import fcntl
import ast
import importlib.util
import json
import multiprocessing
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def load(name: str):
    spec = importlib.util.spec_from_file_location(f"ccl_test_{name}", str(HERE / f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


receipts = load("review_receipt")
CONCLUSIVE = {"mode": "review", "status": "passed"}


class Store:
    """A git directory with its receipt directory opened, as both runners open it."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.git_dir = os.path.realpath(self.tmp.name)
        self.path = os.path.join(self.git_dir, receipts.DIRECTORY)
        os.mkdir(self.path, 0o700)
        self.fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY)
        self.file = os.path.join(self.path, receipts.FILE)

    def close(self):
        os.close(self.fd)
        self.tmp.cleanup()

    def seed(self, value) -> None:
        if os.path.lexists(self.file):
            os.remove(self.file)
        with open(self.file, "w", encoding="utf-8", errors="surrogatepass") as fh:
            fh.write(value if isinstance(value, str) else json.dumps(value))

    def stored(self) -> dict:
        with open(self.file, encoding="utf-8") as fh:
            return json.load(fh)

    def anchor(self) -> dict:
        st = os.stat(self.git_dir)
        return {"git_dir": self.git_dir, "git_dir_identity": [st.st_dev, st.st_ino],
                "head": "a" * 40, "worktree_clean": True}


def receipt(**fields) -> dict:
    return {"head": "b" * 40, "recorded_at": "2026-12-04T00:00:00+00:00", **CONCLUSIVE, **fields}


class ReceiptRule(unittest.TestCase):
    def setUp(self):
        self.store = Store()

    def tearDown(self):
        self.store.close()

    def update(self, new, **kw):
        kw.setdefault("counts", False)
        return receipts.update(self.store.fd, new, **kw)

    def test_a_packet_pass_counts_and_starts_the_chain(self):
        written = self.update(receipt(), counts=True)
        self.assertEqual(written["conclusive_runs"], 1)
        self.assertEqual(written["first_recorded_at"], "2026-12-04T00:00:00+00:00")
        self.assertEqual(self.store.stored(), written)

    def test_only_a_conclusive_review_or_challenge_counts(self):
        self.store.seed({"mode": "review", "status": "passed", "conclusive_runs": 4})
        for fields in ({"mode": "complete"}, {"status": "inconclusive"}):
            self.assertEqual(self.update(receipt(**fields), counts=True)["conclusive_runs"], 4, fields)
        written = self.update(receipt(mode="challenge", status="findings"), counts=True)
        self.assertEqual(written["conclusive_runs"], 5)

    def test_an_inconclusive_receipt_without_a_count_is_not_a_run(self):  # A2 (D1)
        self.store.seed({"mode": "review", "status": "inconclusive", "recorded_at": "2026-01-01T00:00:00Z"})
        self.assertEqual(self.update(receipt(), counts=True)["conclusive_runs"], 1)

    def test_a_diff_first_receipt_without_a_count_is_not_a_run(self):  # A2 (D1)
        for runner, host in (("review_diff", "orca"), ("review_diff", "local"), ("review_diff", None),
                             (None, "orca")):
            prior = {"mode": "review", "status": "passed"}
            if runner:
                prior["runner"] = runner
            if host:
                prior["host"] = host
            self.store.seed(prior)
            self.assertEqual(self.update(receipt(), counts=True)["conclusive_runs"], 1, host)
            self.store.seed(prior)
            self.assertNotIn("conclusive_runs", self.update(receipt(result_path="r")), host)

    def test_a_packet_verdict_without_a_count_is_one_run(self):
        for prior in ({"mode": "challenge", "status": "findings"}, {"mode": "review"},
                      {"mode": "review", "status": None}):
            self.store.seed(prior)
            self.assertEqual(self.update(receipt(), counts=True)["conclusive_runs"], 2, prior)

    def test_an_invalid_count_is_not_carried(self):  # A5
        for bad in (True, -3, 2.5, "4"):
            self.store.seed({"mode": "review", "status": "passed", "runner": "review_diff", "host": "local",
                             "conclusive_runs": bad})
            written = self.update(receipt(result_path="r"))
            self.assertNotIn("conclusive_runs", written, bad)
            self.assertNotIn("conclusive_runs", self.store.stored(), bad)
            # A packet verdict with a bad count still proves its own one run.
            self.store.seed({"mode": "review", "status": "passed", "conclusive_runs": bad})
            self.assertEqual(self.update(receipt(result_path="r"))["conclusive_runs"], 1, bad)

    def test_a_carrying_run_keeps_a_valid_count(self):
        self.store.seed({"mode": "review", "status": "passed", "conclusive_runs": 5})
        self.assertEqual(self.update(receipt(result_path="r"))["conclusive_runs"], 5)

    def test_the_chain_start_survives_both_writers(self):  # A6
        self.store.seed({"mode": "review", "status": "passed", "recorded_at": "2026-01-01T00:00:00Z"})
        self.assertEqual(self.update(receipt(result_path="r"))["first_recorded_at"], "2026-01-01T00:00:00Z")
        written = self.update(receipt(recorded_at="2026-12-05T00:00:00Z"), counts=True)
        self.assertEqual(written["first_recorded_at"], "2026-01-01T00:00:00Z")

    def test_an_unprintable_chain_start_is_dropped(self):
        for bad in ('"\\udc80"', '"a\\nb"', "7"):
            self.store.seed('{"mode": "review", "status": "passed", "first_recorded_at": %s, "recorded_at": %s}'
                            % (bad, bad))
            written = self.update(receipt(result_path="r"))
            self.assertEqual(written["first_recorded_at"], "2026-12-04T00:00:00+00:00", bad)

    def test_a_transient_failure_keeps_a_verdict(self):
        self.store.seed({"mode": "review", "status": "passed", "result_path": "kept", "conclusive_runs": 3})
        before = Path(self.store.file).read_bytes()
        self.assertIsNone(self.update(receipt(status="inconclusive", result_path="new"), keep_verdict=True))
        self.assertEqual(Path(self.store.file).read_bytes(), before)

    def test_a_transient_failure_that_overwrote_the_kept_result_replaces_it(self):
        self.store.seed({"mode": "review", "status": "passed", "result_path": "same", "conclusive_runs": 3})
        written = self.update(receipt(status="inconclusive", result_path="same"), keep_verdict=True)
        self.assertEqual((written["status"], written["conclusive_runs"]), ("inconclusive", 3))

    def test_a_transient_failure_replaces_no_verdict(self):
        self.store.seed({"mode": "review", "status": "inconclusive", "result_path": "old"})
        written = self.update(receipt(status="inconclusive", result_path="new"), keep_verdict=True)
        self.assertEqual(written["result_path"], "new")

    def test_a_run_that_may_hide_a_finding_replaces_a_verdict(self):
        self.store.seed({"mode": "review", "status": "passed", "conclusive_runs": 3})
        written = self.update(receipt(status="inconclusive", result_path="new"))
        self.assertEqual((self.store.stored()["status"], written["conclusive_runs"]), ("inconclusive", 3))

    def test_unreadable_prior_receipts_read_as_none(self):
        for bad in ("not json", "[1]", json.dumps({"x": "y" * receipts.LIMIT})):
            self.store.seed(bad)
            self.assertEqual(receipts.read(self.store.fd), {}, bad[:20])
        os.remove(self.store.file)
        os.mkfifo(self.store.file)
        self.assertEqual(receipts.read(self.store.fd), {})  # never blocks on a FIFO
        os.remove(self.store.file)
        target = os.path.join(self.store.git_dir, "elsewhere.json")
        Path(target).write_text(json.dumps({"mode": "review", "status": "passed", "conclusive_runs": 40}))
        os.symlink(target, self.store.file)
        self.assertEqual(receipts.read(self.store.fd), {})
        written = self.update(receipt(), counts=True)
        self.assertEqual(written["conclusive_runs"], 1)
        self.assertFalse(os.path.islink(self.store.file))
        self.assertEqual(json.loads(Path(target).read_text())["conclusive_runs"], 40)

    def held(self):
        holder = os.open(self.store.path, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(holder, fcntl.LOCK_EX)
        return holder

    def test_a_held_lock_costs_at_most_the_wait(self):  # A4 (D3)
        self.store.seed({"mode": "review", "status": "passed", "conclusive_runs": 2})
        before = Path(self.store.file).read_bytes()
        holder = self.held()
        try:
            t0 = time.monotonic()
            with self.assertRaises(receipts.ReceiptLocked):
                self.update(receipt(), counts=True, wait=0.5)
            self.assertLess(time.monotonic() - t0, 3)
            with self.assertRaises(receipts.ReceiptLocked):  # one try at zero
                self.update(receipt(), counts=True, wait=0)
            with self.assertRaises(receipts.ReceiptLocked):  # a kept verdict stays kept
                self.update(receipt(status="inconclusive", result_path="n"), keep_verdict=True, wait=0)
        finally:
            os.close(holder)
        self.assertEqual(Path(self.store.file).read_bytes(), before)
        self.assertIsInstance(receipts.ReceiptLocked(), OSError)

    def test_nothing_changes_without_the_lock(self):  # A4
        # A stuck holder may be about to publish; no write or removal happens
        # outside the lock, so it cannot be undone or restored behind it.
        for prior in ({"mode": "review", "status": "passed", "conclusive_runs": 2},
                      {"mode": "review", "status": "inconclusive"}):
            self.store.seed(prior)
            before = Path(self.store.file).read_bytes()
            holder = self.held()
            try:
                with self.assertRaises(receipts.ReceiptLocked):
                    self.update(receipt(status="inconclusive", result_path="n"), wait=0)
            finally:
                os.close(holder)
            self.assertEqual(Path(self.store.file).read_bytes(), before, prior)

    def test_the_default_wait_is_lock_wait(self):
        holder = self.held()
        try:
            with mock.patch.object(receipts, "LOCK_WAIT", 0.3):
                t0 = time.monotonic()
                with self.assertRaises(receipts.ReceiptLocked):
                    self.update(receipt(), counts=True)
                self.assertGreaterEqual(time.monotonic() - t0, 0.25)
        finally:
            os.close(holder)

    def test_no_temporary_file_or_bytecode_is_left_behind(self):
        self.update(receipt(), counts=True)
        self.assertEqual(sorted(os.listdir(self.store.path)), [receipts.FILE])
        self.assertEqual(list(HERE.glob("__pycache__/review_receipt*")), [])


class PacketController(unittest.TestCase):
    """review_gate.record_local_review writes through the module."""

    def setUp(self):
        self.store = Store()
        self.gate = load("review_gate")

    def tearDown(self):
        self.store.close()

    def test_an_inconclusive_receipt_is_not_counted(self):  # A2 (D1)
        self.store.seed({"mode": "review", "status": "inconclusive", "head": "b" * 40})
        written = self.gate.record_local_review(self.store.anchor(), dict(CONCLUSIVE))
        self.assertEqual(written["conclusive_runs"], 1)

    def test_an_informal_pass_is_not_counted(self):  # A2 (D1)
        self.store.seed({"mode": "review", "status": "passed", "runner": "review_diff", "host": "orca"})
        written = self.gate.record_local_review(self.store.anchor(), dict(CONCLUSIVE))
        self.assertEqual(written["conclusive_runs"], 1)

    def test_a_held_lock_waits_no_longer_than_the_gate_deadline(self):  # A4 (D3)
        holder = os.open(self.store.path, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(holder, fcntl.LOCK_EX)
        try:
            t0 = time.monotonic()
            value = self.gate.record_local_review(self.store.anchor(), dict(CONCLUSIVE), deadline=t0 + 0.5)
            elapsed = time.monotonic() - t0
        finally:
            os.close(holder)
        self.assertIsNone(value)
        self.assertLess(elapsed, 3)
        self.assertFalse(os.path.exists(self.store.file))


    def test_a_held_lock_waits_no_longer_than_lock_wait_and_says_so(self):  # A4, review 8
        # A far deadline must not let a stuck holder eat the gate's budget:
        # the wait is the shorter of LOCK_WAIT and the time left.
        import contextlib
        import io
        module = self.gate.load_review_receipt()
        holder = os.open(self.store.path, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(holder, fcntl.LOCK_EX)
        err = io.StringIO()
        try:
            with mock.patch.object(module, "LOCK_WAIT", 0.3), contextlib.redirect_stderr(err):
                t0 = time.monotonic()
                value = self.gate.record_local_review(self.store.anchor(), dict(CONCLUSIVE),
                                                      deadline=t0 + 1000)
                elapsed = time.monotonic() - t0
        finally:
            os.close(holder)
        self.assertIsNone(value)
        self.assertLess(elapsed, 3)
        self.assertIn("the receipt was not updated", err.getvalue())


    def test_a_late_write_gets_through_brief_contention(self):  # challenge 0
        # Past its deadline (late findings), the controller still waits a
        # short grace for a writer that holds the lock for a moment.
        import threading
        self.store.seed({"mode": "review", "status": "passed", "conclusive_runs": 3})
        holder = os.open(self.store.path, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(holder, fcntl.LOCK_EX)
        threading.Timer(0.5, os.close, (holder,)).start()
        value = self.gate.record_local_review(self.store.anchor(), {"mode": "review", "status": "inconclusive"},
                                              deadline=time.monotonic() - 1)
        self.assertIsNotNone(value)
        self.assertEqual((self.store.stored()["status"], self.store.stored()["conclusive_runs"]),
                         ("inconclusive", 3))

    def test_a_receipt_warning_never_reaches_stdout(self):  # challenge 9
        import contextlib
        import io
        holder = os.open(self.store.path, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(holder, fcntl.LOCK_EX)
        out = io.StringIO()
        try:
            with mock.patch.object(self.gate.load_review_receipt(), "LOCK_WAIT", 0.1), \
                    mock.patch.object(sys, "stderr", None), contextlib.redirect_stdout(out):
                self.gate.record_local_review(self.store.anchor(), dict(CONCLUSIVE), deadline=time.monotonic())
        finally:
            os.close(holder)
        self.assertEqual(out.getvalue(), "")

    def test_a_failed_write_says_so(self):  # challenge 6
        import contextlib
        import io
        err = io.StringIO()
        with mock.patch.object(self.gate.load_review_receipt(), "update", side_effect=OSError(28, "No space left")), \
                contextlib.redirect_stderr(err):
            self.assertIsNone(self.gate.record_local_review(self.store.anchor(), dict(CONCLUSIVE)))
        self.assertIn("the receipt was not updated", err.getvalue())


def _packet_writer(git_dir: str, runs: int) -> None:
    gate = load("review_gate")
    st = os.stat(git_dir)
    anchor = {"git_dir": git_dir, "git_dir_identity": [st.st_dev, st.st_ino], "head": "a" * 40,
              "worktree_clean": True}
    for _ in range(runs):
        if gate.record_local_review(anchor, dict(CONCLUSIVE)) is None:
            raise SystemExit("packet receipt not written")


def _diff_first_writer(git_dir: str, runs: int) -> None:
    module = load("review_receipt")
    fd = os.open(os.path.join(git_dir, module.DIRECTORY), os.O_RDONLY | os.O_DIRECTORY)
    for n in range(runs):
        new = receipt(result_path=f"r{n}", runner="review_diff", host="local")
        if module.update(fd, new, counts=False, keep_verdict=False) is None:
            raise SystemExit("diff-first receipt not written")


class Concurrency(unittest.TestCase):
    def test_two_writers_racing_keep_every_count(self):  # A1
        store = Store()
        try:
            runs = 300
            ctx = multiprocessing.get_context("fork")
            workers = [ctx.Process(target=_packet_writer, args=(store.git_dir, runs)),
                       ctx.Process(target=_diff_first_writer, args=(store.git_dir, runs))]
            for w in workers:
                w.start()
            for w in workers:
                w.join(120)
            self.assertEqual([w.exitcode for w in workers], [0, 0])
            self.assertEqual(store.stored()["conclusive_runs"], runs)
        finally:
            store.close()


class OneWriter(unittest.TestCase):
    """Neither runner keeps receipt code of its own (A10)."""

    GONE = ("read_receipt", "lock_receipts", "write_receipt", "prior_local_review", "conclusive_review_runs")

    def test_both_runners_write_through_the_module(self):
        # The controller keeps parts of itself in sibling files (CONTROLLER_PARTS);
        # none of them may hold a receipt writer either.
        tree = ast.parse((HERE / "review_gate.py").read_text(encoding="utf-8"))
        (parts,) = [
            ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == "CONTROLLER_PARTS"
        ]
        self.assertTrue(parts)
        for name in ("review_gate.py", "review_diff.py", *parts):
            source = (HERE / name).read_text(encoding="utf-8")
            for fn in self.GONE:
                self.assertIsNone(re.search(rf"^def {fn}\(", source, re.M), (name, fn))
            self.assertNotIn("fcntl.flock", source, name)
        for name in ("review_gate.py", "review_diff.py"):
            self.assertIn("review_receipt", (HERE / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
