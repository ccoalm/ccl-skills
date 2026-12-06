#!/usr/bin/env python3
"""Regression tests for version-neutral review-client compatibility."""

from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parent


def required_concerns(stage: str, *risk_tags: str) -> list[str]:
    """The concern ids a plan owes, asked of the controller that enforces them.

    A fixture holding its own copy of this list silently stops satisfying the gate
    when the set changes, and the suite runner aborts at its first failing target,
    so the drift surfaces rounds later. There is one owner; ask it.
    """
    argv = [sys.executable, str(SCRIPT_DIR / "review_gate.py"),
            "--print-required-concerns", "--stage", stage]
    for tag in risk_tags:
        argv += ["--risk-tag", tag]
    printed = subprocess.run(argv, capture_output=True, text=True, check=True).stdout.split()
    assert printed, "the controller printed no required concerns"
    return printed
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import review_gate


class CompletionFindingDispositionTest(unittest.TestCase):
    """Exercise real receipt and completion validation without external models."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.packet = self.root / "candidate.patch"
        self.packet.write_text(
            "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n",
            encoding="utf-8",
        )
        self.plan = self.root / "review-plan.json"
        self.write_json(self.plan, {
            "intent": "Preserve bounded completion after source refutation.",
            "acceptance": ["Every finding occurrence is resolved without adding review authority."],
            "self_review": [
                {"concern": concern,
                 "conclusion": f"The synthetic completion fixture preserves {concern} boundaries.",
                 "evidence_refs": ["fixture"]}
                for concern in required_concerns("build")
            ],
            "evidence": [{"id": "fixture", "result": "Synthetic exact-candidate completion and history fixture."}],
        })
        self.dispositions = self.root / "dispositions.json"
        self.record_receipts()

    def record_receipts(self, final_status: str = "findings", *,
                        duplicate_findings: bool = False, distinct_finding: bool = False) -> None:
        self.final_review_status = final_status
        self.duplicate_findings = duplicate_findings
        self.distinct_finding = distinct_finding
        self.provider_calls: list[list[str]] = []  # (client, mode) of each packet attempt
        self.profiles: list[dict] = []
        self.receipt_paths = [self.root / "review.json", self.root / "challenge.json"]
        self.receipts = []
        for index, mode in enumerate(("review", "challenge"), 1):
            extra = ["--review-chain-id", "source-refutation-fixture",
                     "--autonomous-review-index", str(index)]
            if mode == "challenge":
                extra.extend(["--challenge-index", "1", "--focus", "source-boundary",
                              "--prior-review-result-file", str(self.receipt_paths[0])])
            code, result = self.invoke(mode, extra)
            self.assertEqual(code, 0, result)
            self.assertEqual(result["status"], "findings" if mode == "review" else final_status, result)
            self.receipts.append(result)
            self.write_json(self.receipt_paths[index - 1], result)
        self.original_receipt_bytes = [path.read_bytes() for path in self.receipt_paths]
        self.refresh_dispositions()

    @staticmethod
    def write_json(path: Path, value: object) -> None:
        path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding="utf-8")

    @staticmethod
    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def finding_digest(finding: dict) -> str:
        canonical = json.dumps(finding, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def provider_result(self, script_dir: Path, client: str, args: argparse.Namespace, packet_path: Path,
                        profile_path: Path, *rest: object) -> subprocess.CompletedProcess:
        # Only the provider boundary (the client's packet attempt) is replaced.
        # Packet, profile, chain and completion validation execute normally, and
        # so do the controller's own git reads; no provider subprocess is launched.
        self.assertEqual(client, "kimi")
        self.provider_calls.append([client, args.mode])
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        self.profiles.append(profile)
        mode = args.mode
        payload = {
            "reviewer": "kimi", "reviewer_family": "moonshot", "provider": "kimi-cli",
            "model": "synthetic", "mode": mode, "status": "findings",
            "native_skill_binding": "established",
            "concern_results": [
                {"concern": item["id"], "conclusion": f"Checked {item['id']} against the frozen candidate."}
                for item in profile["required_concerns"]
            ],
            "findings": [{"severity": "P1", "file": "x", "line": 1,
                          "failure_path": "Synthetic missing guard before an action.",
                          "smallest_fix": "Check the guard before the synthetic action."}],
        }
        if mode == "challenge" and self.final_review_status == "passed":
            payload.update(status="passed", findings=[])
        elif self.duplicate_findings:
            payload["findings"].append(dict(reversed(list(payload["findings"][0].items()))))
            if self.distinct_finding:
                payload["findings"].append({**payload["findings"][0],
                                            "failure_path": "A distinct synthetic failure on the same line."})
        return subprocess.CompletedProcess([client], 0, json.dumps(payload).encode("utf-8"), b"")

    base_repo: Path | None = None

    def arguments(self, mode: str) -> list[str]:
        if self.base_repo is not None:
            candidate = ["--cwd", str(self.base_repo), "--base", self.base_commit]
        else:
            candidate = ["--cwd", str(self.root), "--diff-file", str(self.packet)]
        return ["--mode", mode, *candidate,
                "--implementer-family", "openai", "--review-plan-file", str(self.plan),
                "--challenge-budget", "1"]

    def test_source_refuted_completion_records_a_passed_receipt(self) -> None:
        # The chain the pull-request reminder reads: findings recorded on a
        # committed whole-worktree candidate, then disposed through completion.
        repo = self.root / "repo"
        repo.mkdir()
        def git(*command: str) -> str:
            return subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@example.invalid",
                             "-c", "user.name=t", *command],
                            capture_output=True, check=True, text=True).stdout.strip()
        git("init", "-q")
        (repo / "x").write_text("a\n", encoding="utf-8")
        git("add", "x")
        git("commit", "-q", "-m", "base")
        self.base_commit = git("rev-parse", "HEAD")
        (repo / "x").write_text("b\n", encoding="utf-8")
        git("commit", "-q", "-am", "candidate")
        head = git("rev-parse", "HEAD")
        self.base_repo = repo
        self.record_receipts()
        receipt = repo / ".git" / "ccl-code-review" / "last-review.json"
        before = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertEqual((before["mode"], before["status"], before["head"], before["worktree_clean"]),
                         ("challenge", "findings", head, True))

        code, result = self.complete()

        self.assertEqual(code, 0, result)
        self.assertEqual(result["status"], "passed", result)
        after = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertEqual((after["mode"], after["status"], after["head"], after["worktree_clean"]),
                         ("complete", "passed", head, True))

    def invoke(self, mode: str, extra: list[str]) -> tuple[int, dict]:
        output = io.StringIO()
        with (mock.patch.object(review_gate, "packet_attempt", side_effect=self.provider_result),
              mock.patch.object(review_gate, "client_order", return_value=["kimi"]),
              contextlib.redirect_stdout(output)):
            code = review_gate.main(self.arguments(mode) + extra)
        return code, json.loads(output.getvalue())

    def refresh_dispositions(self) -> dict:
        hashes = [self.digest(path) for path in self.receipt_paths]
        receipts = [json.loads(path.read_text(encoding="utf-8")) for path in self.receipt_paths]
        manifest = {
            "schema_version": 1,
            "candidate_sha256": receipts[-1]["candidate_sha256"],
            "review_result_sha256": hashes,
            "dispositions": [
                {"receipt_sha256": receipt_hash,
                 "finding_sha256": self.finding_digest(finding),
                 "disposition": "source_refuted",
                 "evidence": ["Synthetic source x:1 checks the guard before the action; the reported path is unreachable."]}
                for receipt_hash, receipt in zip(hashes, receipts)
                for finding in {self.finding_digest(item): item for item in receipt["findings"]}.values()
            ],
        }
        self.write_json(self.dispositions, manifest)
        return manifest

    def complete(self, *, include_prior: bool = True) -> tuple[int, dict]:
        extra = ["--completion-review-result-file", str(self.receipt_paths[-1]),
                 "--finding-dispositions-file", str(self.dispositions)]
        if include_prior:
            extra.extend(["--prior-review-result-file", str(self.receipt_paths[0])])
        result = self.invoke("complete", extra)
        self.assertEqual(len(self.provider_calls), 2, "completion must never call a reviewer")
        return result

    def assert_rejected(self, *, include_prior: bool = True) -> dict:
        code, result = self.complete(include_prior=include_prior)
        self.assertEqual(code, 2, result)
        self.assertEqual(result["status"], "inconclusive", result)
        self.assertTrue(result["completion_gated"], result)
        return result

    def test_source_refuted_findings_validate_bound_dispositions(self) -> None:
        # Keep the narrower validator exercised independently of CLI parsing.
        args = review_gate.build_parser().parse_args(self.arguments("complete") + [
            "--completion-review-result-file", str(self.receipt_paths[-1])])
        args.finding_dispositions_file = str(self.dispositions)
        args.prior_review_result_file = [str(self.receipt_paths[0])]
        result_hash, prior, metadata = review_gate.validate_finding_dispositions(
            args, self.receipts[-1]["candidate_sha256"], self.profiles[-1])
        self.assertEqual(result_hash, self.digest(self.receipt_paths[-1]))
        self.assertEqual(prior["findings"], self.receipts[-1]["findings"])
        self.assertEqual(metadata["completion_basis"], "source_refuted_findings")

    def test_two_refuted_rounds_complete_without_new_review_or_history_reset(self) -> None:
        code, result = self.complete()
        self.assertEqual(code, 0, result)
        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["completion_gated"])
        self.assertEqual(result["completion_basis"], "source_refuted_findings")
        self.assertEqual(result["finding_dispositions_sha256"], self.digest(self.dispositions))
        manifest = json.loads(self.dispositions.read_text(encoding="utf-8"))
        # A repeated finding in a later round is a separate occurrence even
        # when its canonical finding hash is identical.
        self.assertEqual(len({item["finding_sha256"] for item in manifest["dispositions"]}), 1)
        self.assertEqual(len({item["receipt_sha256"] for item in manifest["dispositions"]}), 2)
        self.assertEqual(result["resolved_finding_occurrences"], [
            {key: item[key] for key in ("receipt_sha256", "finding_sha256")}
            for item in manifest["dispositions"]])
        for field in ("review_chain_id", "review_scope_sha256", "prior_review_result_sha256",
                      "prior_challenge_focuses", "autonomous_review_budget", "autonomous_review_index",
                      "autonomous_reviews_remaining"):
            self.assertEqual(result[field], self.receipts[-1][field], field)
        self.assertEqual(result["autonomous_review_budget"], 2)
        self.assertEqual(result["autonomous_review_index"], 2)
        self.assertEqual(result["autonomous_reviews_remaining"], 0)
        self.assertFalse(result["autonomous_review_allowed"])
        self.assertEqual(result["next_action"], "complete")
        self.assertEqual([path.read_bytes() for path in self.receipt_paths], self.original_receipt_bytes)

    def test_dispositions_file_is_required_and_must_exist(self) -> None:
        code, result = self.invoke("complete", [
            "--completion-review-result-file", str(self.receipt_paths[-1])])
        self.assertEqual(code, 2, result)
        self.assertTrue(result["completion_gated"], result)
        self.dispositions.unlink()
        self.assert_rejected()

    def test_identical_findings_share_identity_without_rewriting_receipts(self) -> None:
        for final_status in ("findings", "passed"):
            with self.subTest(final_status=final_status):
                self.record_receipts(final_status, duplicate_findings=True)
                self.assertEqual(len(self.receipts[0]["findings"]), 2)
                code, result = self.complete()
                self.assertEqual(code, 0, result)
                self.assertEqual(len(result["resolved_finding_occurrences"]),
                                 2 if final_status == "findings" else 1)
                self.assertEqual([path.read_bytes() for path in self.receipt_paths],
                                 self.original_receipt_bytes)

    def test_duplicate_identity_never_hides_a_distinct_finding_or_round(self) -> None:
        self.record_receipts(duplicate_findings=True, distinct_finding=True)
        manifest = self.refresh_dispositions()
        self.assertEqual([len(row["findings"]) for row in self.receipts], [3, 3])
        self.assertEqual(len(manifest["dispositions"]), 4)
        code, result = self.complete()
        self.assertEqual(code, 0, result)
        self.assertEqual(len(result["resolved_finding_occurrences"]), 4)
        for missing in range(4):
            with self.subTest(missing_occurrence=missing):
                incomplete = copy.deepcopy(manifest)
                del incomplete["dispositions"][missing]
                self.write_json(self.dispositions, incomplete)
                self.assert_rejected()

    def test_passed_final_still_requires_valid_historical_finding_dispositions(self) -> None:
        self.record_receipts(final_status="passed")
        code, result = self.complete()
        self.assertEqual(code, 0, result)
        self.assertEqual(result["completion_basis"], "source_refuted_findings")
        self.assertEqual(len(result["resolved_finding_occurrences"]), 1)
        self.assertEqual(result["resolved_finding_occurrences"][0]["receipt_sha256"],
                         self.digest(self.receipt_paths[0]))
        manifest = self.refresh_dispositions()
        manifest["dispositions"][0]["disposition"] = "accepted_risk"
        self.write_json(self.dispositions, manifest)
        rejected = self.assert_rejected()
        self.assertEqual(rejected["next_action"], "resolve_review_findings")
        manifest["dispositions"] = []
        self.write_json(self.dispositions, manifest)
        self.assert_rejected()

    def test_every_historical_finding_occurrence_must_be_covered_once(self) -> None:
        original = self.refresh_dispositions()
        for missing in (0, 1):
            with self.subTest(missing_round=missing):
                manifest = copy.deepcopy(original)
                del manifest["dispositions"][missing]
                self.write_json(self.dispositions, manifest)
                self.assert_rejected()
        manifest = copy.deepcopy(original)
        manifest["dispositions"].append(copy.deepcopy(manifest["dispositions"][0]))
        self.write_json(self.dispositions, manifest)
        self.assert_rejected()

    def test_disposition_candidate_receipt_and_finding_hashes_are_bound(self) -> None:
        original = self.refresh_dispositions()
        for field in ("candidate_sha256", "review_result_sha256", "receipt_sha256", "finding_sha256"):
            with self.subTest(field=field):
                manifest = copy.deepcopy(original)
                if field == "review_result_sha256":
                    manifest[field][0] = "f" * 64
                elif field == "candidate_sha256":
                    manifest[field] = "f" * 64
                else:
                    manifest["dispositions"][0][field] = "f" * 64
                self.write_json(self.dispositions, manifest)
                self.assert_rejected()

    def test_unresolved_or_accepted_risk_cannot_complete(self) -> None:
        original = self.refresh_dispositions()
        for disposition in ("unresolved", "accepted_risk", "accepted_tradeoff", "needs_human_decision"):
            with self.subTest(disposition=disposition):
                manifest = copy.deepcopy(original)
                manifest["dispositions"][0]["disposition"] = disposition
                self.write_json(self.dispositions, manifest)
                self.assert_rejected()

    def test_source_refutation_requires_bounded_nonempty_evidence(self) -> None:
        original = self.refresh_dispositions()
        for evidence in (None, [], [""], ["  \n"], "source x:1", [123], ["x" * 100_000]):
            with self.subTest(evidence_type=type(evidence).__name__, size=len(str(evidence))):
                manifest = copy.deepcopy(original)
                if evidence is None:
                    del manifest["dispositions"][0]["evidence"]
                else:
                    manifest["dispositions"][0]["evidence"] = evidence
                self.write_json(self.dispositions, manifest)
                self.assert_rejected()

    def test_evidence_strings_match_downstream_normalization_and_text_boundary(self) -> None:
        original = self.refresh_dispositions()
        for text in (" leading space", "trailing space ", "line\nbreak", "tab\tinside",
                     "NUL\0inside", "DEL\x7finside", "C1\x85inside", "line\u2028separator",
                     "paragraph\u2029separator", "zero\u200bwidth", "bidi\u202econtrol", "bad\ud800unicode"):
            with self.subTest(text=ascii(text)):
                manifest = copy.deepcopy(original)
                manifest["dispositions"][0]["evidence"] = [text]
                # Escaped JSON can encode an unpaired surrogate even though the
                # decoded string cannot be encoded as valid UTF-8 text.
                self.dispositions.write_text(json.dumps(manifest), encoding="utf-8")
                self.assert_rejected()

    def test_changed_candidate_cannot_use_previous_refutations(self) -> None:
        self.packet.write_text(self.packet.read_text(encoding="utf-8").replace("+b\n", "+c\n"), encoding="utf-8")
        self.assert_rejected()

    def test_stale_historical_candidate_cannot_use_current_refutations(self) -> None:
        historical = copy.deepcopy(self.receipts[0])
        historical["candidate_sha256"] = historical["packet_sha256"] = "f" * 64
        self.write_json(self.receipt_paths[0], historical)
        final = copy.deepcopy(self.receipts[-1])
        final["prior_review_result_sha256"][0] = self.digest(self.receipt_paths[0])
        self.write_json(self.receipt_paths[-1], final)
        # Refresh every outer receipt reference so stale candidate rejection
        # cannot be attributed to an incidental raw-receipt hash mismatch.
        self.refresh_dispositions()
        self.assert_rejected()

    def test_inconclusive_receipt_cannot_be_refuted_into_a_pass(self) -> None:
        for index in (0, 1):
            with self.subTest(round=index):
                for path, raw in zip(self.receipt_paths, self.original_receipt_bytes):
                    path.write_bytes(raw)
                receipt = json.loads(self.receipt_paths[index].read_text(encoding="utf-8"))
                receipt["status"] = "inconclusive"
                self.write_json(self.receipt_paths[index], receipt)
                if index == 0:
                    final = copy.deepcopy(self.receipts[-1])
                    final["prior_review_result_sha256"][0] = self.digest(self.receipt_paths[0])
                    self.write_json(self.receipt_paths[-1], final)
                self.refresh_dispositions()
                self.assert_rejected()

    def test_forged_or_missing_history_cannot_complete(self) -> None:
        self.assert_rejected(include_prior=False)
        receipt = copy.deepcopy(self.receipts[-1])
        receipt["prior_review_result_sha256"][0] = "f" * 64
        self.write_json(self.receipt_paths[-1], receipt)
        self.refresh_dispositions()
        self.assert_rejected()

    def test_original_receipt_metadata_must_match_the_external_round(self) -> None:
        for index in (0, 1):
            for field in ("review_state", "human_decision_required", "gate_required", "gate_triggers"):
                with self.subTest(round=index, field=field):
                    for path, raw in zip(self.receipt_paths, self.original_receipt_bytes):
                        path.write_bytes(raw)
                    receipt = copy.deepcopy(self.receipts[index])
                    if field == "review_state":
                        receipt[field] = "reviewed"
                    elif field == "human_decision_required":
                        receipt[field] = not receipt[field]
                    elif field == "gate_required":
                        receipt["self_review_gate"]["required"] = False
                    else:
                        receipt["self_review_gate"]["required_triggers"] = []
                    self.write_json(self.receipt_paths[index], receipt)
                    if index == 0:
                        final = copy.deepcopy(self.receipts[-1])
                        final["prior_review_result_sha256"][0] = self.digest(self.receipt_paths[0])
                        self.write_json(self.receipt_paths[-1], final)
                    self.refresh_dispositions()
                    self.assert_rejected()

    def test_receipt_order_is_part_of_the_disposition_binding(self) -> None:
        manifest = self.refresh_dispositions()
        manifest["review_result_sha256"].reverse()
        self.write_json(self.dispositions, manifest)
        self.assert_rejected()


class ClientOrderDefaultTest(unittest.TestCase):
    """One default client order: the diff-first runner's, narrowed for the packet controller."""

    EXPECTED = ("claude", "codex", "gemini", "grok", "kimi", "opencode")

    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("CODE_REVIEW_CLIENT_ORDER", None)
        self.adapters = review_gate.load_review_clients()

    def test_runner_default_order(self) -> None:
        self.assertEqual(self.adapters.CLIENT_ORDER, self.EXPECTED)  # the opt-in client is not in it

    def test_packet_default_is_the_runner_default_narrowed(self) -> None:
        narrowed = [c for c in self.adapters.CLIENT_ORDER if c in review_gate.SUPPORTED_CLIENTS]
        self.assertEqual(review_gate.client_order(), narrowed)
        # Every packet client but the opt-in one, which only an explicit order
        # names: since slice 8e the ACP clients are packet clients too, so the
        # narrowed default is the whole runner default.
        self.assertEqual(sorted(narrowed), sorted(set(review_gate.SUPPORTED_CLIENTS) - {"dsh"}))
        self.assertEqual(tuple(narrowed), self.EXPECTED)
        self.assertIn("dsh", review_gate.SUPPORTED_CLIENTS)

    def test_packet_default_follows_the_runner_default(self) -> None:
        reordered = ("opencode", "gemini", "kimi", "codex", "grok", "claude")
        with mock.patch.object(self.adapters, "CLIENT_ORDER", reordered):
            self.assertEqual(review_gate.client_order(), list(reordered))

    def test_adapters_without_a_default_order_fail_the_gate(self) -> None:
        with mock.patch.object(self.adapters, "CLIENT_ORDER", None):
            with self.assertRaises(review_gate.GateError) as caught:
                review_gate.client_order()
        self.assertEqual(caught.exception.reason_code, "local_tool_failure")

    def test_packet_order_suites_ignore_an_exported_order(self) -> None:
        # A developer's exported order must not replace the default these
        # suites test: each unsets the variable before its first gate run.
        for name in ("test_review_client_order.sh", "test_review_gate.sh"):
            text = (SCRIPT_DIR / name).read_text(encoding="utf-8")
            unset = text.find("\nunset CODE_REVIEW_CLIENT_ORDER\n")
            self.assertGreater(unset, 0, name)
            self.assertLess(unset, text.find("run_gate"), name)

    def test_environment_still_overrides_the_default(self) -> None:
        os.environ["CODE_REVIEW_CLIENT_ORDER"] = "kimi,grok,codex"
        self.assertEqual(review_gate.client_order(), ["kimi", "grok", "codex"])


if __name__ == "__main__":
    unittest.main()
