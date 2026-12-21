#!/usr/bin/env python3
"""Tests for the user's review agents: config, consent, availability and
worker errors on the Orca host (specs/review-agent-registry/plan.md).

Run directly: python3 test_review_agents.py
"""
import contextlib
import json
import time
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import review_agents as agents  # noqa: E402
import review_diff as runner  # noqa: E402
import review_diff_orca as orca  # noqa: E402
from test_review_diff_acp import Fixture  # noqa: E402

BUILTIN = ("claude", "codex", "gemini", "grok", "kimi", "opencode", "dsh")
KEY = ("orca", "grok", "m:")
TAKEN = {agent: name for name, agent in orca.AGENTS.items()}


class ConfigTests(unittest.TestCase):
    def load(self, value):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "code-review.json"
            path.write_text(value if isinstance(value, str) else json.dumps(value))
            return agents.load_config(path, BUILTIN, TAKEN, {"claude", "codex", "deepseek", "qwen"})

    def test_absent_file_changes_nothing(self):
        config = agents.load_config(Path("/nonexistent/code-review.json"), BUILTIN, TAKEN, {"claude"})
        self.assertEqual((config.host, config.order, config.agents), (None, None, {}))

    def test_path_follows_xdg_and_ignores_a_relative_one(self):
        self.assertEqual(agents.config_path({"XDG_CONFIG_HOME": "/x", "HOME": "/h"}),
                         Path("/x/ccl-skills/code-review.json"))
        self.assertEqual(agents.config_path({"XDG_CONFIG_HOME": "x", "HOME": "/h"}),
                         Path("/h/.config/ccl-skills/code-review.json"))

    def test_reads_builtin_and_custom_agents(self):
        config = self.load({"host": "orca", "order": ["codex", "mine"], "agents": {
            "codex": {"model": "gpt-x", "effort": "high"},
            "mine": {"orca_agent": "someagent", "family": "qwen", "ask_first": True}}})
        self.assertEqual((config.host, config.order), ("orca", ["codex", "mine"]))
        self.assertEqual((config.agents["codex"].model, config.agents["codex"].effort), ("gpt-x", "high"))
        self.assertEqual(config.agents["mine"].orca_agent, "someagent")
        self.assertTrue(config.agents["mine"].ask_first)

    def test_an_orca_agent_id_may_be_longer_than_a_name(self):
        long = "company-product-security-reviewer-01"
        self.assertEqual(self.load({"agents": {"mine": {"orca_agent": long}}}).agents["mine"].orca_agent, long)

    def test_a_repeated_key_is_refused_so_none_is_dropped(self):
        with self.assertRaisesRegex(agents.ConfigError, "'dsh' twice"):
            self.load('{"agents": {"dsh": {"ask_first": true}, "dsh": {}}}')

    def test_a_lost_link_or_special_file_is_refused_not_read_as_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            link, pipe = Path(tmp) / "link.json", Path(tmp) / "pipe.json"
            link.symlink_to(Path(tmp) / "gone.json")
            os.mkfifo(pipe)
            for path in (link, pipe):
                with self.subTest(path=path.name), self.assertRaisesRegex(agents.ConfigError, "regular file"):
                    agents.load_config(path, BUILTIN, TAKEN, {"claude"})

    def test_a_directory_link_to_nothing_is_refused_not_read_as_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "ccl-skills"
            folder.symlink_to(Path(tmp) / "gone")
            with self.assertRaisesRegex(agents.ConfigError, "link to nothing"):
                agents.load_config(folder / "code-review.json", BUILTIN, TAKEN, {"claude"})

    def test_a_directory_that_cannot_be_searched_is_refused(self):
        with mock.patch.object(agents.os, "lstat", side_effect=PermissionError(13, "Permission denied")), \
                self.assertRaisesRegex(agents.ConfigError, "cannot be read"):
            agents.load_config(Path("/x/code-review.json"), BUILTIN, TAKEN, {"claude"})

    def test_bad_settings_are_refused_and_named(self):
        for value, named in (
                ("{", "JSON"), ([], "object"), ({"ordr": []}, "ordr"), ({"order": "codex"}, "order"),
                ({"order": []}, "order"), ({"order": ["nope"]}, "nope"), ({"order": ["codex", "codex"]}, "codex"),
                ({"host": "cloud"}, "host"), ({"agents": []}, "agents"),
                ({"agents": {"mine": {"model": "x"}}}, "orca_agent"),
                ({"agents": {"codex": {"orca_agent": "other"}}}, "orca_agent"),
                ({"agents": {"codex": {"modle": "x"}}}, "modle"),
                ({"agents": {"codex": {"model": 3}}}, "model"),
                ({"agents": {"codex": {"effort": "high"}}}, "effort"),
                ({"agents": {"codex": {"model": "x", "effort": "huge"}}}, "effort"),
                ({"agents": {"opencode": {"model": "x", "effort": "high"}}}, "effort"),
                ({"agents": {"dsh": {"ask_first": "yes"}}}, "ask_first"),
                ({"agents": {"dsh": {"family": "deepseek"}}}, "takes no 'family'"),
                ({"agents": {"mine": {"orca_agent": "x", "family": "nope"}}}, "family"),
                ({"agents": {"fast": {"orca_agent": "dsh"}}}, "configure it under that name"),
                ({"agents": {"fast": {"orca_agent": "antigravity"}}}, "'gemini'"),
                ({"agents": {"mine": {"orca_agent": "x", "model": " "}}}, "control character"),
                ({"agents": {"mine": {"orca_agent": "x\u0000y"}}}, "control character"),
                ({"agents": {"mine": {"orca_agent": "GROK"}}}, "lower-case"),
                ({"agents": {"My Agent": {"orca_agent": "x"}}}, "My Agent")):
            with self.subTest(value=value), self.assertRaisesRegex(agents.ConfigError, named):
                self.load(value)


class AvailabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "state" / "a.sqlite3"
        self.warned = []
        self.store = agents.Availability(self.path, self.warned.append)

    def tearDown(self):
        self.tmp.cleanup()

    def test_classify(self):
        for text, want in (
                ("Insufficient Balance (request_id: 1)", "quota"),
                ("API error (status 402 Payment Required): personal-team-blocked:spending-limit", "quota"),
                ("You've hit your usage limit.", "quota"), ("429 Too Many Requests", "rate_limit"),
                ("401 Unauthorized", "login"), ("Not logged in", "login"),
                ("Couldn't set model 'x': Invalid params: \"unknown model id\"", "model"),
                ("connection reset", None), ("", None), ("line 4020 of the file", None),
                ("connection reset after 402 ms", None), ("failed at line 429", None),
                ("authentication service temporarily unavailable", None), ("quota service timed out", None),
                ("HTTP 401", "login"), ("code: 402", "quota"), ("Quota exceeded for this key", "quota"),
                ("You are out of quota", "quota"), ("Unsupported model: foo", "model"),
                ("The 'm-1' model is not supported when using this account", "model"), ("Please log in", "login"),
                ("agent-sign-in-prompt", "login"), ("model m-1: file not found", None),
                ("model_not_found", "model"), ("You are not signed in", "login"), ("Invalid model response", None),
                ("You have exhausted your quota", "quota"), ("Your credit balance is too low", "quota"),
                ("Model service is unavailable", None), ("Failed to generate limited preview", None),
                ("Model m-1: image input is not supported", None),
                ("Invalid model ID: grok-old", "model"), ("invalid_model", "model"),
                ("Model provider/qwen3 is not available", "model"), ("Model serverless-gpt-6 is unavailable", "model"),
                ("Retries exhausted: quota service timed out", None), ("quota service timed out; retries exhausted", None),
                ("Quota for gpt-4.1 exceeded", "quota"), ("Quota of 1,000 tokens exceeded", "quota"),
                ("You exceeded your current quota, please check your plan", "quota"),
                ("Retries exhausted\nQuota service timed out", None),
                ("Model gpt_4o is not supported", "model"), ("model deepseek_v4_flash was not found", "model"),
                ("Invalid model input: too many tokens", None), ("invalid_model_parameters", None),
                ("ERR_RATE_LIMIT", "rate_limit"), ("API_RATE_LIMIT_EXCEEDED", "rate_limit"),
                ("Model service error: code 503, server not available", None), ("authentication_error: invalid x-api-key", "login"),
                # A request's own fault, or the model's host, is no missing model.
                ("Unsupported model parameter: temperature", None), ("Model file not found", None),
                ("Model endpoint is unavailable", None), ("Quota check failed: retries exhausted", None),
                # A word inside a path or file name the worker quotes counts for nothing.
                ("permission denied: docs/unauthorized.md", None), ("worker exited while reading tests/rate_limit.py", None),
                ("cannot open C:\\src\\quota_exceeded.txt", None), ("reading insufficient_balance.json failed", None),
                ("Rate limit exceeded.", "rate_limit"), ("Error: Unauthorized.", "login"),
                ("rate_limit_error: slow down", "rate_limit"), ("GET /v1/messages: 429 Too Many Requests", "rate_limit"),
                ("Model gpt-4.1 is not supported", "model"), ("Model qwen2.5 was not found", "model"),
                ("Model openai/gpt-4.1 not found", "model"), ("Insufficient balance/credits", "quota"),
                ("HTTP 401/Unauthorized", "login"), ("rate_limit_exceeded/retry", "rate_limit"),
                ("cannot open unauthorized.MD", None),
                ("cannot open unauthorized.markdown", None), ("Model parameter is not supported", None),
                ("Invalid model endpoint", None), ("Invalid model file format", None),
                ("Unsupported model parameter is not supported", None),
                ("Retries exhausted during quota check", None), ("Deadline exceeded during quota lookup", None),
                ("x" * 20000 + " Insufficient Balance", "quota"), ("Unauthorized " + "y" * 20000, "login"),
                ('{"error": "Insufficient balance. Top up at https://example.invalid/billing"}', "quota"),
                ('{"error": "Rate limit reached, see https://example.invalid/docs/limits.html"}', "rate_limit"),
                ('"Unauthorized: check the key in config.yaml"', "login"),
                # Only the characters right beside a match tell a file name; a neighbouring JSON field does not.
                ('{"url":"https://example.com", "message":"Unauthorized","type":"auth.failed"}', "login"),
                ('{"error":"Insufficient balance","help":"https://example.org/docs.html"}', "quota"),
                ('"HTTP/1.1 401 Unauthorized. See config.yaml"', "login"),
                ('{"error":"rate_limit_exceeded/retry"}', "rate_limit"), ("Model parametric not found", "model"),
                ("Model /srv/model.gguf not found", None), ("Model ./weights/m.bin was not found", None),
                ("cannot open docs/unauthorized.md:17", None), ("cannot open docs/unauthorized/test", None),
                ("cannot open docs/unauthorized.md:42:1", None), ("Invalid model request is not supported", None),
                ("x" * 3996 + "HTTP" + "y" * 500 + "429" + "z" * 3997, None),
                # The whole path word decides, not only the characters next to the match.
                ("cannot read '/srv/x/unauthorized'", None), ("cannot read ./rate_limit_exceeded.json", None),
                ("cannot open tests/rate_limit_exceeded.json", None), ("cannot open docs/unauthorized-test.md", None),
                ("401/Unauthorized.", "login"), ("Invalid model parameter_name is not supported", None),
                ('Model "/srv/model.gguf" not found', None), ("Model C:\\weights\\model.gguf not found", None),
                # Only the words a match starts and ends in, split at `:`, can be a file; a model id is one
                # only with an extension or a path start.
                ("Model publishers/google/models/gemini-2.5-pro not found", "model"),
                ("Quota for api.openai.com exceeded", "quota"), ("HTTP 429:https://api.example.com", "rate_limit"),
                ("Unauthorized:https://api.example.com", "login"), ("cannot open docs/unauthorized.md:17-20", None),
                ("cannot read docs/unauthorized.md~", None), ("Model C:\\weights\\model.gguf~ not found", None),
                # Only text outside the match can show a file; a local disk quota is no provider's.
                ("authentication.failed:invalid credentials", "login"), ("Model [weights.gguf] not found", None),
                ('Model "weights.gguf": not found', None), ("Model weights.gguf: not found", None),
                ("Model C:/weights/model not found", None), ("Disk quota for /srv/cache exceeded", None),
                ("OSError: [Errno 122] Disk quota exceeded", None), ("You exceeded your disk quota", None)):
            with self.subTest(text=text):
                self.assertEqual(agents.classify(text), want)

    def test_a_long_error_is_classified_in_bounded_time(self):
        for text in ("a" * 64000, "/" + "a" * 64000, '"' * 20000, ("x." * 32000)):
            started = time.perf_counter()
            agents.classify(text)
            self.assertLess(time.perf_counter() - started, 0.5, text[:10])

    def test_record_skip_expire_and_clear(self):
        self.assertIsNone(self.store.blocked(KEY))
        self.store.record(KEY, "quota", now=1000)
        self.assertEqual(self.store.blocked(KEY, now=1001), ("quota", 1300))
        # Another host, agent or model is judged on its own.
        for key in (("local", "grok", "m:"), ("orca", "codex", "m:"), ("orca", "grok", "n:")):
            self.assertIsNone(self.store.blocked(key, now=1001))
        self.assertIsNone(self.store.blocked(KEY, now=1300))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.warned, [])

    def waits(self, *times):
        """Minutes the agent is passed over after a failure at each of `times`."""
        waits = []
        for at in times:
            self.store.record(KEY, "quota", now=at)
            waits.append((self.store.blocked(KEY, now=at)[1] - at) / 60)
        return waits

    def test_each_failure_in_a_row_waits_longer_up_to_an_hour(self):
        at, waits = 1000, []
        for _ in range(7):
            waits += self.waits(at)
            at = self.store.blocked(KEY, now=at)[1]  # tried again as soon as it may be
        self.assertEqual(waits, [5, 10, 15, 30, 60, 60, 60])
        self.assertEqual(self.warned, [])

    def test_a_failure_during_the_wait_restarts_it_and_does_not_lengthen_it(self):
        self.assertEqual(self.waits(1000, 1000, 1299, 1598, 1898), [5, 5, 5, 5, 10])
        self.assertEqual(self.waits(2298, 2898), [10, 15])  # past five minutes of a longer wait

    def test_an_answer_after_the_wait_starts_over(self):
        now = time.time()
        self.assertEqual(self.waits(now - 2000, now - 1000), [5, 10])
        self.assertIsNone(self.store.blocked(KEY))
        self.store.clear(KEY, now - 10)
        self.assertEqual(self.waits(now), [5])

    def test_a_day_without_a_failure_starts_over(self):
        self.assertEqual(self.waits(1000, 1300, 1300 + 86399.5, 1300 + 86399.5 + 86400), [5, 10, 15, 5])

    def test_a_row_ahead_of_the_clock_or_with_an_odd_wait_starts_over(self):
        self.assertEqual(self.waits(90000, 90300, 80000), [5, 10, 5])  # back by more than the wait, less than a day
        for value in ("long", 0, -5, 10 ** 9):
            with self.subTest(value=value):
                with contextlib.closing(sqlite3.connect(self.path)) as db, db:
                    db.execute("update unavailable set failed_at = 1000, wait = ?", (value,))
                self.assertIsNone(self.store.blocked(KEY, now=1001))
                self.assertEqual(self.waits(2000), [5])
        for column, value in (("reason", "some text"), ("failed_at", "1000 or so"), ("failed_at", b"1000")):
            with self.subTest(column=column):
                with contextlib.closing(sqlite3.connect(self.path)) as db, db:
                    db.execute(f"update unavailable set failed_at = 1000, wait = 3600, {column} = ?", (value,))
                self.assertEqual(self.waits(2000), [5])

    def test_a_clock_set_back_within_the_wait_starts_over(self):
        self.assertEqual(self.waits(1000, 1300, 1200), [5, 10, 5])

    def test_an_answer_clears_a_failure_ahead_of_the_clock(self):
        now = time.time()
        self.waits(now + 100, now + 400)
        self.store.clear(KEY, now)
        self.assertEqual(self.waits(now + 1000), [5])

    def test_parallel_failures_count_once_in_the_order_they_are_written(self):
        start = time.time()
        self.store.record(KEY, "quota", now=start - 301)
        threads = [threading.Thread(target=agents.Availability(self.path, self.warned.append).record,
                                    args=(KEY, "quota")) for _ in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(self.warned, [])
        reason, until = self.store.blocked(KEY)
        self.assertEqual(reason, "quota")
        self.assertTrue(start + 600 <= until <= time.time() + 600, until - start)

    def test_a_failure_is_judged_once_the_store_is_held(self):
        self.store.record(KEY, "quota", now=1000)
        clock = mock.Mock(return_value=1300.0)
        with contextlib.closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("begin immediate")
            with mock.patch.object(agents.time, "time", clock):
                writer = threading.Thread(target=self.store.record, args=(KEY, "quota"))
                writer.start()
                time.sleep(0.3)
                self.assertEqual(clock.call_count, 0)
                db.execute("update unavailable set wait = 900, failed_at = 400")
                db.execute("commit")
                writer.join()
        self.assertEqual(self.store.blocked(KEY, now=1300), ("quota", 1300 + 1800), self.warned)

    def test_an_answer_clears_only_a_failure_seen_before_its_review_began(self):
        now = int(time.time())
        self.store.record(KEY, "quota")
        self.store.clear(KEY, now - 60)
        self.assertIsNotNone(self.store.blocked(KEY))
        self.store.clear(KEY, now + 60)
        self.assertIsNone(self.store.blocked(KEY))

    def test_an_unknown_reason_or_key_is_no_reason_and_no_error(self):
        self.store.record(KEY, "quota")
        with sqlite3.connect(self.path) as db:
            db.execute("update unavailable set reason = 'some text'")
        self.assertIsNone(self.store.blocked(KEY))
        self.assertIsNone(self.store.blocked(("orca", "grok", "grok-\udcff:")))

    def test_a_failure_later_in_the_same_second_stays(self):
        second = int(time.time()) - 5
        self.store.record(KEY, "quota", now=second + 0.8)
        self.store.clear(KEY, second + 0.1)
        self.assertIsNotNone(self.store.blocked(KEY))

    def test_a_store_path_that_is_a_pipe_is_not_opened(self):
        self.path.parent.mkdir(parents=True)
        os.mkfifo(self.path)
        self.assertIsNone(self.store.blocked(KEY))

    def test_nothing_is_written_to_a_path_that_is_no_regular_file(self):
        self.path.parent.mkdir(parents=True)
        os.mkfifo(self.path)
        with mock.patch.object(agents.os, "open", side_effect=AssertionError("opened")):
            self.store.record(KEY, "quota")
        self.assertIn("not a regular file", self.warned[0])

    def test_a_store_path_that_is_a_link_is_neither_read_nor_written(self):
        other = Path(self.tmp.name) / "other.sqlite3"
        agents.Availability(other, self.warned.append).record(KEY, "quota")
        self.path.parent.mkdir(parents=True)
        self.path.symlink_to(other)
        self.assertIsNone(self.store.blocked(KEY))
        self.store.record(("orca", "y", ":"), "quota")
        self.assertIsNone(agents.Availability(other, self.warned.append).blocked(("orca", "y", ":")))
        self.assertTrue(any("link" in text for text in self.warned), self.warned)

    def test_a_whole_second_is_a_time_whatever_the_column_type(self):
        self.path.parent.mkdir(parents=True)
        with sqlite3.connect(self.path) as db:
            db.execute("create table unavailable (host TEXT, agent TEXT, model TEXT, reason TEXT NOT NULL, "
                       "failed_at INTEGER NOT NULL, wait INTEGER NOT NULL, PRIMARY KEY (host, agent, model))")
        self.store.record(KEY, "login", now=1000.0)
        self.assertEqual(self.store.blocked(KEY, now=1001), ("login", 1300))

    def test_a_row_that_holds_no_usable_time_is_ignored(self):
        self.store.record(KEY, "quota", now=1000)
        for value in ("later", 10 ** 18):
            with sqlite3.connect(self.path) as db:
                db.execute("update unavailable set failed_at = ?", (value,))
            self.assertIsNone(self.store.blocked(KEY, now=1001))

    def test_reading_creates_nothing(self):
        self.store.blocked(KEY)
        self.store.clear(KEY, 0)
        self.assertFalse(self.path.exists())

    def test_a_broken_store_warns_and_never_raises(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("not a database, and long enough to be read as a damaged header" * 20)
        self.assertIsNone(self.store.blocked(KEY))
        self.store.record(KEY, "quota")
        self.assertTrue(self.warned)

    def test_concurrent_writers_keep_every_row(self):
        threads = [threading.Thread(target=agents.Availability(self.path, self.warned.append).record,
                                    args=(("orca", f"a{i}", ""), "quota")) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("select count(*) from unavailable").fetchone()[0], 12, self.warned)


class StartErrorTests(unittest.TestCase):
    def test_only_the_fields_that_name_the_error_count(self):
        refused = {"ok": False, "result": {"lastError": "unknown model id", "warning": "usage limit", "workspace": "/q"}}
        self.assertEqual(orca.start_error(refused), "unknown model id")
        self.assertEqual(orca.start_error({"error": {"message": "x", "data": {"blockedReason": "agent-sign-in-prompt"}}}),
                         "x\nagent-sign-in-prompt")
        for payload in (None, {}, {"error": "usage limit"}, {"result": {"lastError": 3}}, {"result": []}):
            self.assertEqual(orca.start_error(payload), "")


class WorkerTests(unittest.TestCase):
    """One Worker.run() on a clock of its own, so no case waits or races."""

    def attempt(self, answers, timeout=8, oversleep=0.0, model="grok-4", malformed=False):
        """`answers(command, now)` -> (seconds it takes, its result or an OrcaError)."""
        clock, asked = [100.0], []
        self.shows = []

        def call(command, *args, **kwargs):
            if args[1] in ("worker-stop", "worker-release"):
                return {}
            asked.append(args[1])
            if args[1] in ("worker-show", "inbox", "worker-read"):
                self.shows.append((args[1], clock[0] - 100))
            if args[1] == "worker-start":
                self.answer_file = kwargs["stdin"].split("write your final answer to this file: ")[1].split("\n")[0]
            took, result = answers(args[1], clock[0] - 100)
            if "--full" in args and isinstance(result, dict) and "projection" not in result and not malformed:
                # A full view names the agent's provider; its model is unknown here.
                result = {**result, "projection": {"provider": {"id": "grok", "model": None}}}
            limit = max(1.0, kwargs["deadline"] - clock[0])
            clock[0] += min(took, limit)
            if took > limit:
                raise orca.OrcaError("timed out")
            if isinstance(result, Exception):
                raise result
            return result

        def sleep(seconds):
            clock[0] += seconds + oversleep

        worker = orca.Worker(runner.clients, "grok", ["orca"], model, None, classify=agents.classify)
        context = mock.Mock(mode="review", implementer="claude")
        with mock.patch.object(orca, "call", call), \
                mock.patch.object(orca, "time", mock.Mock(monotonic=lambda: clock[0], sleep=sleep)):
            run = worker.run(None, "p", str(HERE), str(HERE), timeout, {}, context)
            self.ended = clock[0] - 100
            return run, asked

    def test_a_refusal_that_arrives_as_time_runs_out_is_classified(self):
        refused = orca.OrcaError("refused", {"result": {"lastError": "unknown model id"}})
        run, _ = self.attempt(lambda command, now: (6.5, refused))
        self.assertEqual((run.outcome, run.failure), ("timeout", "model"))

    def test_a_settled_failure_without_its_error_is_looked_up_in_the_mailbox(self):
        mail = {"messages": [{"type": "escalation", "payload": {"dispatchId": "d", "error": "Insufficient Balance"}}]}
        answers = {"worker-start": {"dispatchId": "d", "runId": "r"}, "inbox": mail,
                   "worker-show": {"stage": "settled", "state": "failed"}}
        run, asked = self.attempt(lambda command, now: (0.1, answers[command]))
        # The second worker-show is the full one that looks for the model Orca
        # reports, which the receipt does not name.
        self.assertEqual((run.returncode, run.failure, asked),
                         (1, "quota", ["worker-start", "worker-show", "worker-show", "inbox"]))

    def test_no_answer_is_credited_without_time_for_the_model_check(self):
        # The worker is seen settled with too little time left to read the
        # model Orca reports, so its answer is not credited.
        def answers(command, now):
            if command == "worker-start":
                return 0.1, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return 0.1, {"messages": []}
            if now < 1.5:
                return 0, {"stage": "running", "state": "running"}
            Path(self.answer_file).write_text("No findings.")
            return 1.0, {"stage": "settled", "state": "succeeded"}
        run, _ = self.attempt(answers, timeout=4)
        self.assertEqual(run.outcome, "timeout")

    def test_the_final_model_check_leaves_time_for_a_drain(self):
        # Seen settled 1.1 s before the reserve's halfway point: a read could
        # start, but one cut at its deadline would drain into the teardown.
        def answers(command, now):
            if command == "worker-start":
                return 0.1, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return 0.1, {"messages": []}
            if now < 1.5:
                return 0, {"stage": "running", "state": "running"}
            Path(self.answer_file).write_text("No findings.")
            return 0.5, {"stage": "settled", "state": "succeeded"}
        run, asked = self.attempt(answers, timeout=4)
        self.assertEqual(run.outcome, "timeout")
        self.assertEqual(asked.count("worker-show"), 3, asked)  # two default views and one full, no final read

    def test_a_settled_view_without_a_provider_is_no_model_check(self):
        answers = {"worker-start": {"dispatchId": "d", "runId": "r"}, "inbox": {"messages": []},
                   "worker-show": {"stage": "settled", "state": "succeeded"}}
        run, _ = self.attempt(lambda command, now: (0.1, answers[command]), malformed=True)
        self.assertEqual((run.outcome, run.returncode), ("ran", 1))

    def test_a_worker_of_unknown_family_starts_no_poll_after_the_wait(self):
        # Fast polls that find no model: the poll after the wait does not start.
        def answers(command, now):
            if command == "worker-start":
                return 0.1, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return 0.1, {"messages": []}
            return 0, {"stage": "running", "state": "running"}
        run, asked = self.attempt(answers, timeout=20, model=None)
        self.assertEqual((run.outcome, run.reason), ("ineligible", "reviewer_family_unknown"))
        shows = [(name, when) for name, when in self.shows if name == "worker-show"]
        self.assertLess(max(when for _, when in shows), 3.8, shows)  # the wait: a quarter of 15 s after the start

    def test_no_model_read_starts_after_the_last_poll(self):
        # A slow start leaves the last poll before the end of the wait; the
        # default view that ends between the two is followed by no full read.
        def answers(command, now):
            if command == "worker-start":
                return 4.8, {"dispatchId": "d", "runId": "r"}
            return 0.25, {"stage": "running", "state": "running"}
        run, asked = self.attempt(answers, model=None)
        self.assertEqual(asked, ["worker-start", "worker-show"])

    def test_the_state_is_read_once_more_before_time_runs_out(self):
        def answers(command, now):
            if command == "worker-start":
                return 1, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return 2.8, {"messages": []}
            if now < 5:
                return 0, {"stage": "running", "state": "running"}
            Path(self.answer_file).write_text("No findings.")
            return 0, {"stage": "settled", "state": "succeeded"}
        run, _ = self.attempt(answers)
        self.assertEqual((run.outcome, run.answer), ("ran", "No findings."))


    def settles_at(self, start, inbox, done):
        def answers(command, now):
            if command == "worker-start":
                return start, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return inbox, {"messages": []}
            if now < done:
                return 0, {"stage": "running", "state": "running"}
            Path(self.answer_file).write_text("No findings.")
            return 0, {"stage": "settled", "state": "succeeded"}
        return answers

    def test_the_last_poll_is_one_call_floor_before_the_deadline(self):
        # An 8 s attempt polls until 6 s; a call is granted at least LAST_LOOK.
        run, _ = self.attempt(self.settles_at(1, 0.5, 4.9))
        self.assertEqual((run.outcome, run.answer), ("ran", "No findings."))
        run, _ = self.attempt(self.settles_at(1, 0.5, 5.3))
        self.assertEqual(run.outcome, "timeout")
        self.assertLessEqual(max(at for _, at in self.shows), 6 - orca.LAST_LOOK)

    def test_the_state_is_read_again_after_a_late_mailbox_read(self):
        run, _ = self.attempt(self.settles_at(4.5, 0.7, 5))
        self.assertEqual((run.outcome, run.answer), ("ran", "No findings."))

    def test_no_orca_call_starts_after_the_last_poll(self):
        # The polling deadline of an 8 s attempt is 6 s; every call is granted LAST_LOOK.
        for start, oversleep in ((5.5, 0), (1, 0.1), (1, 0.3)):
            with self.subTest(start=start, oversleep=oversleep):
                run, _ = self.attempt(self.settles_at(start, 0.5, 99), oversleep=oversleep)
                self.assertEqual(run.outcome, "timeout")
                self.assertTrue(all(at <= 6 - orca.LAST_LOOK for _, at in self.shows), self.shows)

    def test_a_settled_failure_reads_the_mailbox_only_with_mail_floor_left(self):
        # 1.2 s left after the show: more than LAST_LOOK, less than MAIL_FLOOR.
        def answers(command, now):
            if command == "worker-start":
                return 4.6, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return 0.1, {"messages": []}
            return 0.2, {"stage": "settled", "state": "failed"}
        run, asked = self.attempt(answers)
        self.assertEqual((run.returncode, "inbox" in asked), (1, False), asked)

    def test_no_worker_starts_when_the_hook_sync_took_the_last_poll(self):
        worker = orca.Worker(runner.clients, "codex", ["orca"], None, None, classify=agents.classify)
        clock = [100.0]

        def sync(meta, deadline):
            clock[0] = deadline - orca.LAST_LOOK + 0.1
        context = mock.Mock(mode="review", implementer="claude")
        with mock.patch.object(orca, "call", mock.Mock(side_effect=AssertionError("an Orca call"))), \
                mock.patch.object(worker, "sync_hook_trust", sync), \
                mock.patch.object(orca, "time", mock.Mock(monotonic=lambda: clock[0], sleep=lambda s: None)):
            run = worker.run(None, "p", str(HERE), str(HERE), 22, {}, context)
        self.assertEqual(run.outcome, "timeout")

    def test_no_worker_starts_when_no_poll_could_follow(self):
        run, asked = self.attempt(lambda command, now: (0, {"dispatchId": "d", "runId": "r"}), timeout=1)
        self.assertEqual((run.outcome, asked), ("timeout", []))

    def test_a_late_settled_failure_does_not_read_the_mailbox_past_the_deadline(self):
        def answers(command, now):
            if command == "worker-start":
                return 1, {"dispatchId": "d", "runId": "r"}
            if command == "inbox":
                return 0.1, {"messages": []}
            if now < 4.9:
                return 0, {"stage": "running", "state": "running"}
            return 0.3, {"stage": "settled", "state": "failed"}
        run, _ = self.attempt(answers)
        self.assertEqual(run.returncode, 1)
        inbox = [at for name, at in self.shows if name == "inbox"]
        self.assertTrue(all(at <= 6 - orca.MAIL_FLOOR for at in inbox), self.shows)

    def test_a_late_wait_does_not_read_the_terminal_past_the_deadline(self):
        def answers(command, now):
            if command == "worker-start":
                return 3.5, {"dispatchId": "d", "runId": "r"}
            if command == "worker-read":
                return 0, {"lines": []}
            return 0, {"stage": "running", "state": "running", "waitingOnHuman": "approval (via prompt-text)"}
        run, _ = self.attempt(answers)
        self.assertEqual(run.reason, "reviewer_waits_for_input")
        self.assertTrue(all(at <= 6 - orca.MAIL_FLOOR for name, at in self.shows if name == "worker-read"), self.shows)

    def test_a_worker_that_never_finishes_still_times_out_by_the_deadline(self):
        run, asked = self.attempt(self.settles_at(1, 0.5, 99))
        self.assertEqual(run.outcome, "timeout")
        self.assertLessEqual(self.ended, 6)
        self.assertLessEqual(max(at for _, at in self.shows), 6 - orca.LAST_LOOK)

class DshModelTests(unittest.TestCase):
    def test_the_family_that_answered_is_compared_with_the_pinned_one(self):
        pinned = ("gateway", "qwen3")
        for response, other in (({"model": "qwen3", "responseModel": "deepseek-v4.1"}, True),
                                ({"model": "deepseek-v4.1"}, True), ({"responseModel": "qwen3-max"}, False), ({}, False)):
            source = {"provider": "gateway", "model": "qwen3", "replayState": {"response": response}}
            with self.subTest(response=response):
                self.assertEqual(runner.clients.dsh_other_model({"source": source}, pinned), other)
        self.assertTrue(runner.clients.dsh_other_model({"source": {"provider": "x", "model": "qwen3"}}, pinned))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()
        self.fx.plugin_tree()

    def tearDown(self):
        self.fx.close()

    def config(self, value):
        path = self.fx.root / "home" / ".config" / "ccl-skills" / "code-review.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def run_review(self, *args, **env):
        return self.fx.run(*args, ORCA_CLI_COMMAND=str(self.fx.bin / "orca"), **env)

    def starts(self):
        return [c for c in self.fx.orca_calls() if isinstance(c, list) and c[:2] == ["orchestration", "worker-start"]]

    def agents_started(self):
        return [c[c.index("--agent") + 1] for c in self.starts()]

    def skipped(self, result):
        return [(s["client"], s["reason"]) for s in result["skipped"]]

    def test_config_supplies_host_order_and_model(self):
        self.config({"host": "orca", "order": ["codex"], "agents": {"codex": {"model": "gpt-6.3", "effort": "high"}}})
        proc, result = self.run_review()
        self.assertEqual((result["host"], result["selected_client"]), ("orca", "codex"), proc.stderr)
        start = self.starts()[0]
        self.assertEqual((start[start.index("--model") + 1], start[start.index("--effort") + 1]), ("gpt-6.3", "high"))

    def test_flags_and_environment_win_over_the_config(self):
        self.config({"host": "local", "order": ["grok"], "agents": {"codex": {"model": "gpt-a"}}})
        proc, result = self.run_review("--client-order", "codex", "--model", "codex=gpt-b", CODE_REVIEW_HOST="orca")
        self.assertEqual(result["selected_client"], "codex", proc.stderr)
        start = self.starts()[0]
        self.assertEqual(start[start.index("--model") + 1], "gpt-b")

    def test_bad_config_stops_the_run_and_names_the_key(self):
        self.config({"agents": {"codex": {"modle": "x"}}})
        proc, result = self.run_review()
        self.assertEqual((proc.returncode, result), (2, None))
        self.assertIn("modle", proc.stderr)

    def test_custom_agent_runs_on_orca_and_not_locally(self):
        self.config({"order": ["mine"], "agents": {"mine": {"orca_agent": "someagent", "family": "qwen"}}})
        proc, result = self.run_review("--host", "orca", FAKE_ORCA_MODEL="")
        self.assertEqual((result["status"], result["selected_client"], result["reviewer_family"]),
                         ("passed", "mine", "qwen"), proc.stderr)
        self.assertEqual(self.agents_started(), ["someagent"])
        self.assertEqual(result["attempts"][0]["family_source"], "declared")
        proc, result = self.run_review("--host", "local")
        self.assertEqual(self.skipped(result), [("mine", "not_offered_by_host")], proc.stderr)

    def test_a_declared_family_never_hides_a_reported_or_requested_one(self):
        self.config({"order": ["mine"], "agents": {"mine": {"orca_agent": "x", "family": "qwen"}}})
        proc, result = self.run_review("--host", "orca", FAKE_ORCA_MODEL="claude-opus-5-5")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--model", "mine=claude-opus-5-5", FAKE_ORCA_MODEL="")
        self.assertEqual(self.skipped(result), [("mine", "same_family")], proc.stderr)

    def test_declared_family_of_the_implementer_is_skipped_before_start(self):
        self.config({"order": ["mine"], "agents": {"mine": {"orca_agent": "x", "family": "claude"}}})
        proc, result = self.run_review("--host", "orca", FAKE_ORCA_MODEL="")
        self.assertEqual(self.skipped(result), [("mine", "same_family")], proc.stderr)
        self.assertEqual(self.starts(), [])

    def test_ask_first_needs_allow_even_when_the_order_names_it(self):
        self.config({"agents": {"dsh": {"ask_first": True}}})
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", FAKE_ORCA_MODEL="")
        self.assertEqual(self.skipped(result), [("dsh", "needs_consent")], proc.stderr)
        self.assertEqual(self.starts(), [])
        self.assertIn("--allow", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", "--allow", "dsh",
                                       FAKE_ORCA_MODEL="deepseek-v4.1")
        self.assertEqual((result["status"], self.agents_started()), ("passed", ["dsh"]), proc.stderr)
        self.assertEqual((result["reviewer_family"], result["attempts"][0]["family_source"]), ("deepseek", "reported"))

    def test_dsh_is_never_credited_a_family_by_its_name_alone(self):
        # dsh can pin any provider's model, so a worker with no model requested
        # or reported may run the implementer's own family.
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", FAKE_ORCA_MODEL="")
        self.assertEqual(self.agents_started(), ["dsh"], proc.stderr)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown", proc.stderr)
        self.assertNotEqual(result["status"], "passed", proc.stderr)
        self.assertNotEqual(result["reviewer_family"], "deepseek", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", FAKE_ORCA_MODEL="claude-opus-5")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)

    def test_a_dsh_that_fails_to_start_is_credited_no_family(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", FAKE_ORCA_START="fail")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_launch_failed", proc.stderr)
        self.assertEqual(result["reviewer_family"], "", proc.stderr)

    def test_dsh_is_judged_by_the_model_it_runs(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", FAKE_ORCA_MODEL="qwen3")
        self.assertEqual((result["status"], result["reviewer_family"]), ("passed", "qwen"), proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh",
                                       "--implementer-family", "deepseek", FAKE_ORCA_MODEL="deepseek-v4.1")
        self.assertEqual(result["attempts"][0]["status"], "same_family", proc.stderr)

    def test_worker_error_ends_the_attempt_and_cools_the_agent_down(self):
        order = ("--host", "orca", "--client-order", "grok,codex")
        error = {"FAKE_ORCA_ERROR": "Insufficient Balance", "FAKE_ORCA_ERROR_AGENT": "grok"}
        proc, result = self.run_review(*order, **error)
        self.assertEqual([(a["client"], a["status"]) for a in result["attempts"]],
                         [("grok", "reviewer_failed"), ("codex", "passed")], proc.stderr)
        self.assertLess(result["attempts"][0]["elapsed_seconds"], 15)
        self.assertNotIn("Insufficient", json.dumps(result))
        stops = [c for c in self.fx.orca_calls() if isinstance(c, list) and c[:2] == ["orchestration", "worker-stop"]]
        self.assertEqual(len(stops), 1)
        proc, result = self.run_review(*order, **error)  # the next run does not start it again
        self.assertEqual(self.skipped(result), [("grok", "cooling_down")], proc.stderr)
        self.assertIn("quota until", proc.stderr)
        self.assertEqual(self.agents_started(), ["grok", "codex", "codex"])
        proc, result = self.run_review(*order, "--ignore-cooldown", FAKE_ORCA_MODEL="gpt-6")
        self.assertEqual(result["selected_client"], "grok", proc.stderr)
        proc, result = self.run_review(*order, FAKE_ORCA_MODEL="gpt-6")  # its answer cleared the entry
        self.assertEqual(result["selected_client"], "grok", proc.stderr)

    def test_an_error_of_another_dispatch_is_ignored(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "codex",
                                       FAKE_ORCA_ERROR="Insufficient Balance", FAKE_ORCA_ERROR_DISPATCH="ctx_other")
        self.assertEqual(result["status"], "passed", proc.stderr)
        mail = [c for c in self.fx.orca_calls() if isinstance(c, list) and c[:2] == ["orchestration", "inbox"]]
        self.assertTrue(mail, "the mailbox was never read")
        self.assertEqual(mail[0][mail[0].index("--terminal") + 1], "run:run_1")  # not the mail of every worker

    def test_consent_covers_every_name_of_one_orca_agent(self):
        self.config({"host": "orca", "order": ["first", "second"], "agents": {
            "first": {"orca_agent": "x", "ask_first": True}, "second": {"orca_agent": "x", "model": "qwen3"}}})
        proc, result = self.run_review()
        self.assertEqual(self.skipped(result), [("first", "needs_consent"), ("second", "needs_consent")], proc.stderr)
        self.assertEqual(self.starts(), [])
        proc, result = self.run_review("--client-order", "second", "--allow", "first", FAKE_ORCA_MODEL="qwen3")
        self.assertEqual(result["selected_client"], "second", proc.stderr)

    def test_text_no_encoding_takes_does_not_lose_the_answer(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "grok", "--model", "grok=grok-\udcff",
                                       FAKE_ORCA_MODEL="")
        self.assertEqual(result and result["status"], "passed", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "grok,codex", FAKE_ORCA_ERROR="x \\ud800",
                                       FAKE_ORCA_ERROR_AGENT="grok", FAKE_ORCA_ERROR_JSON="1")
        self.assertEqual(result and result["selected_client"], "codex", proc.stderr)

    def test_a_worker_waiting_for_a_sign_in_is_remembered(self):
        wait = {"FAKE_ORCA_WAIT": "always", "FAKE_ORCA_WAIT_REASON": "agent-sign-in-prompt"}
        proc, result = self.run_review("--host", "orca", "--client-order", "codex", **wait)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_waits_for_input", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "codex")
        self.assertEqual(self.skipped(result), [("codex", "cooling_down")], proc.stderr)

    def test_the_text_of_a_prompt_is_not_read_as_a_failure(self):
        wait = {"FAKE_ORCA_WAIT": "always", "FAKE_ORCA_WAIT_REASON": "Raise the usage limit of this repository?"}
        proc, result = self.run_review("--host", "orca", "--client-order", "codex", **wait)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_waits_for_input", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "codex")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_a_prompt_code_that_is_not_orcas_is_not_read_as_a_failure(self):
        wait = {"FAKE_ORCA_WAIT": "always", "FAKE_ORCA_WAIT_REASON": "usage-limit"}
        proc, result = self.run_review("--host", "orca", "--client-order", "codex", **wait)
        self.assertEqual(result["attempts"][0]["status"], "reviewer_waits_for_input", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "codex")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_a_second_name_is_skipped_even_when_the_store_cannot_be_written(self):
        self.config({"host": "orca", "order": ["first", "second", "codex"], "agents": {
            "first": {"orca_agent": "x", "model": "qwen3"}, "second": {"orca_agent": "x", "model": "qwen3"}}})
        store = self.fx.root / "home" / ".local" / "state" / "ccl-skills" / "review-availability.sqlite3"
        store.parent.mkdir(parents=True, exist_ok=True)
        store.symlink_to(self.fx.root / "elsewhere.sqlite3")
        proc, result = self.run_review(FAKE_ORCA_MODEL="qwen3", FAKE_ORCA_ERROR="Insufficient Balance",
                                       FAKE_ORCA_ERROR_AGENT="x")
        self.assertEqual(self.agents_started(), ["x", "codex"], proc.stderr)

    def test_ignore_cooldown_does_not_ignore_a_failure_in_this_run(self):
        self.config({"host": "orca", "order": ["first", "second", "codex"], "agents": {
            "first": {"orca_agent": "x", "model": "qwen3"}, "second": {"orca_agent": "x", "model": "qwen3"}}})
        proc, result = self.run_review("--ignore-cooldown", FAKE_ORCA_MODEL="qwen3",
                                       FAKE_ORCA_ERROR="Insufficient Balance", FAKE_ORCA_ERROR_AGENT="x")
        self.assertEqual(self.agents_started(), ["x", "codex"], proc.stderr)

    def test_a_second_name_of_an_agent_that_just_failed_is_not_started(self):
        self.config({"host": "orca", "order": ["first", "second", "codex"], "agents": {
            "first": {"orca_agent": "x", "model": "qwen3"}, "second": {"orca_agent": "x", "model": "qwen3"}}})
        proc, result = self.run_review(FAKE_ORCA_MODEL="qwen3", FAKE_ORCA_ERROR="Insufficient Balance",
                                       FAKE_ORCA_ERROR_AGENT="x")
        self.assertEqual(self.agents_started(), ["x", "codex"], proc.stderr)
        self.assertIn(("second", "cooling_down"), self.skipped(result), proc.stderr)

    def test_the_key_names_the_orca_agent_the_model_and_the_effort(self):
        config = agents.Config(agents={"mine": agents.Agent(orca_agent="x")})
        args = mock.Mock(host="orca", config=config, models={"mine": ("m", "high")})
        gate = runner.Gate(args, None)
        self.assertEqual(gate.key("mine", "m"), ("orca", "x", "m:high"))
        self.assertEqual(gate.key("gemini", None), ("orca", "antigravity", ":"))

    def test_a_refused_start_is_remembered_until_the_setting_changes(self):
        order = ("--host", "orca", "--client-order", "grok,codex")
        proc, result = self.run_review(*order, "--model", "grok=grok-old", FAKE_ORCA_START="refused")
        self.assertEqual([(a["client"], a["status"]) for a in result["attempts"]],
                         [("grok", "reviewer_launch_failed"), ("codex", "passed")], proc.stderr)
        proc, result = self.run_review(*order, "--model", "grok=grok-old")
        self.assertEqual(self.skipped(result), [("grok", "cooling_down")], proc.stderr)
        self.assertIn("model until", proc.stderr)
        proc, result = self.run_review(*order, "--model", "grok=grok-new", FAKE_ORCA_MODEL="grok-new")
        self.assertEqual(result["selected_client"], "grok", proc.stderr)

    def test_an_error_that_comes_later_in_the_turn_is_seen(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "codex",
                                       FAKE_ORCA_ERROR="stream closed", FAKE_ORCA_MAIL_AFTER="1")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)
        self.assertLess(result["attempts"][0]["elapsed_seconds"], 25)

    def test_a_mailbox_that_hangs_does_not_cost_the_answer(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "codex", "--timeout", "20",
                                       FAKE_ORCA_ERROR="x", FAKE_ORCA_ERROR_DISPATCH="ctx_other", FAKE_ORCA_MAIL="hang")
        self.assertEqual(result["status"], "passed", proc.stderr)

    def test_dsh_with_a_model_of_another_family_reviews(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", "--model", "dsh=qwen3",
                                       FAKE_ORCA_MODEL="qwen3")
        self.assertEqual(result["selected_client"], "dsh", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "dsh", "--model", "dsh=deepseek-v4",
                                       "--implementer-family", "deepseek")
        self.assertEqual(self.skipped(result), [("dsh", "same_family")], proc.stderr)
        self.assertEqual(self.starts()[1:], [])

    def test_a_declared_family_never_covers_for_a_receipt_that_contradicts_the_model(self):
        self.config({"agents": {"mine": {"orca_agent": "x", "model": "gpt-6", "family": "qwen"}}})
        proc, result = self.run_review("--host", "orca", "--client-order", "mine", FAKE_ORCA_MODEL="house-proxy")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_family_unknown", proc.stderr)

    def test_a_worker_that_had_already_failed_is_released(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "codex",
                                       FAKE_ORCA_ERROR="stream closed", FAKE_ORCA_STOP="settled")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)
        calls = [c[:2] for c in self.fx.orca_calls() if isinstance(c, list)]
        self.assertEqual(calls[-2:], [["orchestration", "worker-stop"], ["orchestration", "worker-release"]])

    def test_an_unclassified_error_is_not_remembered(self):
        proc, result = self.run_review("--host", "orca", "--client-order", "codex", FAKE_ORCA_ERROR="stream closed")
        self.assertEqual(result["attempts"][0]["status"], "reviewer_failed", proc.stderr)
        proc, result = self.run_review("--host", "orca", "--client-order", "codex")
        self.assertEqual(result["status"], "passed", proc.stderr)


class InstalledTreeTests(unittest.TestCase):
    def test_a_run_writes_no_bytecode_into_the_installed_tree(self):
        # The npm installer refuses to update a tree holding a file it did not put there.
        load_patterns = "import runpy, sys; runpy.run_path(sys.argv[1])['_secret_patterns']()"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "code-review"
            shutil.copytree(HERE.parent, skill, ignore=shutil.ignore_patterns("__pycache__", "test_*"))
            scripts = skill / "scripts"
            scripts.chmod(0o755)  # copied from a read-only checkout, no cache could be written at all
            subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import git_env",
                            str(scripts)], timeout=60, check=True, env=env, cwd=tmp)
            self.assertTrue(list(skill.rglob("*.pyc")), "control: this interpreter writes no bytecode here")
            shutil.rmtree(scripts / "__pycache__")
            for args in ([str(scripts / "review_diff.py"), "--help"],
                         ["-c", load_patterns, str(scripts / "review_diff.py")],
                         [str(scripts / "verify_native_skill_binding.py"), "--help"]):
                with self.subTest(args=args[0] if args[0] != "-c" else "_secret_patterns"):
                    done = subprocess.run([sys.executable, *args], capture_output=True, text=True,
                                          timeout=60, check=False, env=env, cwd=tmp)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    written = sorted(p.name for p in skill.rglob("*.pyc"))
                    for cache in list(skill.rglob("__pycache__")):
                        shutil.rmtree(cache)
                    self.assertEqual(written, [])


if __name__ == "__main__":
    unittest.main()
