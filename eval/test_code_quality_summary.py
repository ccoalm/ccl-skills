#!/usr/bin/env python3
"""Deterministic tests for eval/code-quality-summary.py. No model is called."""
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

TOOL_PATH = Path(__file__).resolve().parent / "code-quality-summary.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("code_quality_summary", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()


def record(task, arm, sample, passed, reasons=(), cost=1.0, seconds=60, skills=(), suspects=()):
    checks = {f"c{i}": {"result": "pass" if ok else "fail", "detail": ""} for i, ok in enumerate(passed)}
    return {"task": task, "arm": arm, "sample": sample, "valid": not reasons, "invalid_reasons": list(reasons),
            "checks": checks, "cost_usd": cost, "seconds": seconds, "skills_invoked": list(skills),
            "suspect_paths": list(suspects)}


class OutcomeTests(unittest.TestCase):
    def test_a_run_is_right_only_when_every_check_passes(self):
        # Both arms pass each check half the time; only one of them ever gets a whole run right.
        together = [record("t", "off", 1, (1, 1)), record("t", "off", 2, (0, 0))]
        apart = [record("t", "candidate", 1, (1, 0)), record("t", "candidate", 2, (0, 1))]
        cells = TOOL.summarize(together + apart)["cells"]
        self.assertEqual(cells["t"]["off"]["right"], 1)
        self.assertEqual(cells["t"]["candidate"]["right"], 0)

    def test_running_out_of_time_or_money_counts_as_not_right(self):
        rows = [record("t", "candidate", 1, (1, 1), ["timeout", "malformed_stream"], cost=None, seconds=2400),
                record("t", "candidate", 2, (1, 1), ["error_result:error_max_budget_usd"], cost=8.1),
                record("t", "candidate", 3, (1, 1))]
        cell = TOOL.summarize(rows)["cells"]["t"]["candidate"]
        self.assertEqual((cell["right"], cell["runs"], cell["exhausted"], cell["unusable"]), (1, 3, 2, 0))
        self.assertEqual(cell["costs"], [8.1, 1.0])  # an unreported cost is not guessed
        self.assertEqual(cell["median_seconds"], 60)

    def test_any_other_invalid_run_is_left_out_and_reported(self):
        rows = [record("t", "off", 1, (1,), ["model_mismatch"]), record("t", "off", 2, (1,), ["timeout", "foreign_plugins"]),
                record("t", "off", 3, (1,))]
        cell = TOOL.summarize(rows)["cells"]["t"]["off"]
        self.assertEqual((cell["right"], cell["runs"], cell["unusable"]), (1, 1, 2))

    def test_an_ungraded_check_is_not_a_pass(self):
        row = record("t", "off", 1, (1, 1))
        row["checks"]["c1"]["result"] = "n/a"
        self.assertEqual(TOOL.summarize([row])["cells"]["t"]["off"]["right"], 0)


class StatisticsTests(unittest.TestCase):
    def test_one_task_equals_the_two_sided_fisher_test(self):
        self.assertAlmostEqual(TOOL.stratified_p([(4, 4, 0, 4)]), 2 / 70)
        self.assertAlmostEqual(TOOL.stratified_p([(2, 4, 2, 4)]), 1.0)

    def test_task_difficulty_is_not_read_as_an_arm_difference(self):
        # Within each task the arms are identical; only the mix of easy and hard runs differs.
        self.assertAlmostEqual(TOOL.stratified_p([(8, 8, 2, 2), (0, 2, 0, 8)]), 1.0)

    def test_evidence_adds_up_over_tasks(self):
        one, three = TOOL.stratified_p([(4, 4, 1, 4)]), TOOL.stratified_p([(4, 4, 1, 4)] * 3)
        self.assertGreater(one, 0.05)
        self.assertLess(three, 0.05)


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    @staticmethod
    def task(sha, checks=1):
        return {"id": "t", "sha256": sha, "samples": 1, "checks": [{"id": f"c{i}"} for i in range(checks)]}

    def batch(self, name, model, rows, streams=None, **plan):
        out = self.tmp / name
        out.mkdir()
        plan = {"plan_hash": name, "max_budget_usd": 8.0, "model": model, "tasks": [self.task("1")],
                "arms": {"off": {"commit": None}, "base": {"commit": "b"}}, **plan}
        (out / "plan.json").write_text(json.dumps(plan))
        for row in rows:
            run = out / "runs" / row["task"] / row["arm"] / str(row["sample"])
            run.mkdir(parents=True)
            (run / "record.json").write_text(json.dumps(dict(row, plan_hash=name)))
            (run / "stream.jsonl").write_text("\n".join(map(json.dumps, (streams or {}).get(row["arm"], []))))
        return str(out)

    def run_main(self, *outs):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = TOOL.main(list(outs))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_reads_a_batch_and_counts_skills_that_do_not_exist(self):
        call = lambda use, skill: {"type": "tool_use", "id": use, "name": "Skill", "input": {"skill": skill}}
        events = [{"type": "assistant", "message": {"content": [call("1", "p:go-dev"), call("2", "p:gone"), call("3", "go-dev")]}},
                  {"type": "user", "message": {"content": [
                      {"type": "tool_result", "tool_use_id": "1", "content": "Launching skill"},
                      {"type": "tool_result", "tool_use_id": "2", "is_error": True, "content": "Unknown skill"}]}}]
        out = self.batch("one", "m", [record("t", "off", 1, (1, 0), suspects=["/home/x"]), record("t", "base", 1, (1, 1))],
                         {"base": events}, tasks=[self.task("1", 2)])
        code, text, err = self.run_main(out)
        self.assertEqual(code, 0, err)
        self.assertIn("| t | 0/1 | 1/1 |", text)
        self.assertIn("| t: c1 | 1 | 0 |", text)
        for name in ("p:go-dev 1", "p:gone (failed) 1", " go-dev 1"):  # same short name, other skill
            self.assertIn(name, text)
        self.assertIn("claude m t off #1: /home/x", text)

    def test_agents_stay_apart_and_a_missing_cost_is_not_zero(self):
        first = self.batch("one", "opus", [record("t", "off", 1, (1,)), record("t", "base", 1, (1,))])
        second = self.batch("two", "p/other", [record("t", "off", 1, (0,), cost=None), record("t", "base", 1, (1,), cost=None)],
                            host="codex")
        code, text, err = self.run_main(first, second)
        self.assertEqual(code, 0, err)
        self.assertIn("| claude opus | 1/1 | 1/1 |", text)
        self.assertIn("| codex p/other | 0/1 | 1/1 |", text)
        self.assertIn("| **all** | 1/2 | 2/2 |", text)
        self.assertIn("| codex p/other | 1.0 min, no cost reported |", text)

    def test_missing_and_misplaced_records_do_not_pass_for_a_whole_batch(self):
        one = record("t", "off", 1, (1,))
        code, text, _ = self.run_main(self.batch("part", "m", [one]))
        self.assertEqual(code, 0)
        self.assertIn("1 of 2 planned runs are recorded. THE BATCHES ARE NOT COMPLETE", text)
        for name, row in (("sample", record("t", "off", 2, (1,))), ("checks", record("t", "off", 1, ()))):
            code, _, err = self.run_main(self.batch(name, "m", [row]))
            self.assertEqual(code, 2)
            self.assertIn("does not match the plan", err)

    def test_a_grader_that_could_not_run_says_nothing_about_the_agent(self):
        row = record("t", "off", 1, (0,))
        row["checks"]["c0"]["detail"] = "grader error: OSError: disk full"
        self.assertEqual(TOOL.outcome(row), "unusable")

    def test_batches_that_cannot_be_compared_are_refused(self):
        rows = [record("t", "off", 1, (1,))]
        first = self.batch("one", "a", rows)
        for name, plan, words in (("tasks", {"tasks": [self.task("2")]}, "different tasks"),
                                  ("arms", {"arms": {"off": {"commit": None}, "base": {"commit": "x"}}}, "different versions"),
                                  ("same", {}, "same model")):
            with self.subTest(case=name):
                code, _, err = self.run_main(first, self.batch(name, "a" if name == "same" else "z", rows, **plan))
                self.assertEqual(code, 2)
                self.assertIn(words, err)

    def test_a_directory_without_a_plan_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            self.assertEqual(TOOL.main([tmp]), 2)


if __name__ == "__main__":
    unittest.main()
