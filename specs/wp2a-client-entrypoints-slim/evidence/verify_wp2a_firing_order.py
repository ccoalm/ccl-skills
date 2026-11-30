#!/usr/bin/env python3
"""Verify decision-stage firing-point order, target existence, and self-pointer hygiene for WP-2a."""

from __future__ import annotations

import argparse
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable


SKILLS = ("app-cross-platform-dev", "miniapp-product-dev", "web-react-dev")
HISTORICAL_CONTROLS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "69f50cb47a99e20486ef0e1d56900d0c2e91b68d",
        (
            "FAIL[app_conformance_routing]",
            "FAIL[app_step2_preedit_tc_liveness]",
            "FAIL[app_step3_boundary_triggers]",
            "FAIL[app_step5_media_review_trigger]",
            "FAIL[miniapp_step2_preedit_tc_liveness]",
            "FAIL[miniapp_step4_flag_safeguard]",
            "FAIL[web_conformance_routing]",
            "FAIL[web_step1_boundary_triggers]",
            "FAIL[web_step2_preedit_tc_liveness]",
            "FAIL[web_step4_workbench_and_lifecycle_triggers]",
            "FAIL[reference_self_pointer_free]",
        ),
    ),
    (
        "9702ee522812dd080cd4dd4306c75a7ecc8056c2",
        (
            "FAIL[app_step2_preedit_tc_liveness]",
            "FAIL[app_step3_boundary_triggers]",
            "FAIL[app_step5_media_review_trigger]",
            "FAIL[miniapp_step2_preedit_tc_liveness]",
            "FAIL[web_conformance_routing]",
            "FAIL[web_step1_boundary_triggers]",
            "FAIL[web_step2_preedit_tc_liveness]",
            "FAIL[web_step4_workbench_and_lifecycle_triggers]",
        ),
    ),
)

_BULLET_START = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(.*)$")
_MD_LINK = re.compile(r"\[[^\]]*\]\(\s*(?:<([^>\n]+)>|([^)\s]+))(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)")
_MD_REF_DEF = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*(?:<([^>\n]+)>|([^\s]+))")
_BACKTICK = re.compile(r"`([^`\n]+)`")
_LOCAL_REF_TOKEN = re.compile(r"(?<![A-Za-z0-9_./-])(references/[A-Za-z0-9_.-]+\.md)(?![A-Za-z0-9_.-])")


def _git_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    return env


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        [
            "git",
            "--no-pager",
            "--no-replace-objects",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.hooksPath=/dev/null",
            "-C",
            str(repo),
            *args,
        ],
        capture_output=True,
        text=True,
        env=_git_env(),
        stdin=subprocess.DEVNULL,
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"rc={proc.returncode}"
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return proc.stdout


def resolve_rev(repo: Path, rev: str | None) -> tuple[str | None, str, bool]:
    if rev is None:
        head_sha = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").strip()
        porcelain = _git(repo, "status", "--porcelain", "--untracked-files=normal")
        dirty_lines = [ln for ln in porcelain.splitlines() if ln.strip()]
        is_clean = len(dirty_lines) == 0
        state = "clean" if is_clean else f"dirty={len(dirty_lines)}"
        return None, f"WORKTREE (HEAD {head_sha}, {state})", is_clean
    commit_sha = _git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").strip()
    tree_sha = _git(repo, "rev-parse", "--verify", f"{commit_sha}^{{tree}}").strip()
    return commit_sha, f"{commit_sha} (tree {tree_sha})", True


def build_corpus(repo: Path, commit_sha: str | None) -> dict[str, str]:
    corpus: dict[str, str] = {}
    for slug in SKILLS:
        skill_rel = f"skills/{slug}/SKILL.md"
        if commit_sha is None:
            skill_file = repo / skill_rel
            if not skill_file.is_file():
                raise RuntimeError(f"missing file in worktree: {skill_rel}")
            corpus[skill_rel] = skill_file.read_text(encoding="utf-8")
            ref_dir = repo / "skills" / slug / "references"
            if not ref_dir.is_dir():
                raise RuntimeError(f"missing reference directory in worktree: {ref_dir}")
            ref_rels = sorted(
                p.relative_to(repo).as_posix()
                for p in ref_dir.iterdir()
                if p.is_file() and p.name.endswith(".md")
            )
        else:
            corpus[skill_rel] = _git(repo, "show", f"{commit_sha}:{skill_rel}")
            listed = _git(
                repo,
                "ls-tree",
                "-z",
                "--name-only",
                commit_sha,
                "--",
                f"skills/{slug}/references/",
            )
            ref_rels = sorted(
                entry
                for entry in listed.split("\0")
                if entry.endswith(".md") and posixpath.dirname(entry) == f"skills/{slug}/references"
            )
        if not ref_rels:
            raise RuntimeError(f"no reference markdown files found for {slug}")
        for rel in ref_rels:
            if commit_sha is None:
                corpus[rel] = (repo / rel).read_text(encoding="utf-8")
            else:
                corpus[rel] = _git(repo, "show", f"{commit_sha}:{rel}")
    return corpus


def slice_between(text: str, start_marker: str, end_marker: str) -> str | None:
    start = text.find(start_marker)
    if start < 0:
        return None
    end = text.find(end_marker, start + len(start_marker))
    if end < 0:
        return None
    return text[start:end]


def extract_bullets(section: str) -> list[str]:
    bullets: list[list[str]] = []
    current_indent = 0
    for raw in section.splitlines():
        if not raw.strip():
            continue
        m = _BULLET_START.match(raw)
        if m:
            current_indent = len(m.group(1).expandtabs(4))
            bullets.append([m.group(2).strip()])
            continue
        lead = len(raw[: len(raw) - len(raw.lstrip(" \t"))].expandtabs(4))
        if bullets and lead > current_indent:
            bullets[-1].append(raw.strip())
    return [" ".join(parts) for parts in bullets]


def bullet_has_all(section: str | None, *needles: str) -> bool:
    if section is None:
        return False
    for bullet in extract_bullets(section):
        if all(needle in bullet for needle in needles):
            return True
    return False


def _resolves_to_self(rel_path: str, candidate_ref: str) -> bool:
    cleaned = candidate_ref.strip()
    if cleaned.startswith("<") and cleaned.endswith(">"):
        cleaned = cleaned[1:-1].strip()
    target = cleaned.split("#", 1)[0].split("?", 1)[0].strip()
    if not target or "://" in target or target.startswith("mailto:"):
        return False
    rel_dir = posixpath.dirname(rel_path)
    self_name = posixpath.basename(rel_path)
    if target == f"references/{self_name}":
        return True
    if target.startswith("/"):
        norm = posixpath.normpath(target.lstrip("/"))
    else:
        norm = posixpath.normpath(posixpath.join(rel_dir, target))
    return norm == rel_path


def find_self_pointers(rel_path: str, content: str) -> list[str]:
    self_name = posixpath.basename(rel_path)
    direct_token = f"references/{self_name}"
    hits: list[str] = []
    for line_no, line in enumerate(content.splitlines(), 1):
        matched = False
        if re.search(rf"(?<![A-Za-z0-9_./-]){re.escape(direct_token)}(?![A-Za-z0-9_.-])", line):
            matched = True
        if not matched:
            for m in _MD_LINK.finditer(line):
                dest = m.group(1) if m.group(1) is not None else m.group(2)
                if dest and _resolves_to_self(rel_path, dest):
                    matched = True
                    break
        if not matched:
            m_def = _MD_REF_DEF.match(line)
            if m_def:
                dest = m_def.group(1) if m_def.group(1) is not None else m_def.group(2)
                if dest and _resolves_to_self(rel_path, dest):
                    matched = True
        if not matched:
            for m in _BACKTICK.finditer(line):
                token = m.group(1).strip()
                if token.endswith(".md") or ".md#" in token:
                    if _resolves_to_self(rel_path, token):
                        matched = True
                        break
        if matched:
            hits.append(f"{rel_path}:{line_no}")
    return hits


def find_missing_skill_ref_targets(corpus: dict[str, str]) -> list[str]:
    missing: list[str] = []
    for slug in SKILLS:
        skill_rel = f"skills/{slug}/SKILL.md"
        skill_text = corpus[skill_rel]
        seen: set[str] = set()
        for m in _LOCAL_REF_TOKEN.finditer(skill_text):
            ref_sub = m.group(1)
            full_rel = f"skills/{slug}/{ref_sub}"
            if full_rel not in corpus and full_rel not in seen:
                seen.add(full_rel)
                missing.append(f"{skill_rel}->{full_rel}")
        for m in _MD_LINK.finditer(skill_text):
            dest = (m.group(1) if m.group(1) is not None else m.group(2) or "").split("#", 1)[0].split("?", 1)[0].strip()
            if dest.startswith("references/") and dest.endswith(".md"):
                full_rel = f"skills/{slug}/{dest}"
                if full_rel not in corpus and full_rel not in seen:
                    seen.add(full_rel)
                    missing.append(f"{skill_rel}->{full_rel}")
    return missing


def evaluate_corpus(corpus: dict[str, str]) -> list[str]:
    failures: list[str] = []

    missing_targets = find_missing_skill_ref_targets(corpus)
    if missing_targets:
        failures.append(
            f"FAIL[skill_reference_targets_exist]: referenced files missing from corpus: {', '.join(missing_targets)}"
        )

    app = corpus["skills/app-cross-platform-dev/SKILL.md"]
    app_routing = slice_between(app, "## Routing", "## Core Workflow")
    if not bullet_has_all(app_routing, "team standards", "references/mobile-quality-release.md"):
        failures.append(
            "FAIL[app_conformance_routing]: ## Routing lacks a single bullet routing team-standards conformance checks to references/mobile-quality-release.md before ## Core Workflow"
        )

    app_step2 = slice_between(
        app,
        "2. Analyze the existing client surface.",
        "3. Define the client boundary before coding.",
    )
    if not bullet_has_all(
        app_step2,
        "tcTest",
        "before adding/changing tests",
        "deprecation liveness rules in `references/mobile-quality-release.md` before deleting deprecated coverage",
    ):
        failures.append(
            "FAIL[app_step2_preedit_tc_liveness]: Step 2 lacks a single pre-edit bullet requiring tcTest lookup before adding/changing tests and deprecation liveness rules in references/mobile-quality-release.md before deleting deprecated coverage"
        )

    app_step3 = slice_between(
        app,
        "3. Define the client boundary before coding.",
        "4. Keep architecture boring and inspectable.",
    )
    if not (
        bullet_has_all(
            app_step3,
            "hybrid/WebView",
            "precision workspace",
            "references/mobile-platform-boundaries.md",
            "before route, storage, or native-vs-hosted ownership decisions",
        )
        and bullet_has_all(
            app_step3,
            "finite-value mapping",
            "references/mobile-platform-boundaries.md",
        )
        and bullet_has_all(
            app_step3,
            "API observability",
            "references/mobile-quality-release.md",
        )
    ):
        failures.append(
            "FAIL[app_step3_boundary_triggers]: Step 3 lacks co-located pre-coding bullets for hybrid/WebView+precision-workspace boundaries, finite-value mapping, and central-client API observability"
        )

    app_step5 = slice_between(
        app,
        "5. Implement by platform.",
        "6. Debug systematically when behavior is wrong.",
    )
    if not bullet_has_all(
        app_step5,
        "media/upload/scan/annotation/review",
        "references/mobile-platform-boundaries.md",
    ):
        failures.append(
            "FAIL[app_step5_media_review_trigger]: Step 5 lacks media/upload/scan/annotation/review trigger bound to references/mobile-platform-boundaries.md"
        )

    mini = corpus["skills/miniapp-product-dev/SKILL.md"]
    mini_step2 = slice_between(
        mini,
        "2. Analyze the existing client surface before editing.",
        "3. Define the miniapp contract before coding.",
    )
    if not bullet_has_all(
        mini_step2,
        "createTcSuite",
        "before adding/changing tests",
        "5-surface deprecation liveness rules in `references/qa-release.md` before deleting deprecated coverage",
    ):
        failures.append(
            "FAIL[miniapp_step2_preedit_tc_liveness]: Step 2 lacks a single pre-edit bullet requiring createTcSuite lookup before adding/changing tests and 5-surface deprecation liveness rules in references/qa-release.md before deleting deprecated coverage"
        )

    mini_step4 = slice_between(
        mini,
        "4. Implement with platform constraints visible.",
        "5. Verify in the right environment.",
    )
    if not (
        bullet_has_all(
            mini_step4,
            "server-side feature flag is off",
            "no-op",
            "defer third-party SDK loading/initialization",
            "references/qa-release.md",
        )
        and bullet_has_all(
            mini_step4,
            "WebView bridge and plugin API grants",
            "references/platform-capabilities.md",
        )
    ):
        failures.append(
            "FAIL[miniapp_step4_flag_safeguard]: Step 4 lacks co-located implementation-time bullets for feature-flag-off client no-op + deferred SDK initialization (references/qa-release.md) and signed WebView bridge + plugin API grants (references/platform-capabilities.md)"
        )

    web = corpus["skills/web-react-dev/SKILL.md"]
    web_routing = slice_between(web, "## Routing", "## Core Workflow")
    if not bullet_has_all(web_routing, "team standards", "references/web-quality-release.md"):
        failures.append(
            "FAIL[web_conformance_routing]: ## Routing lacks a single bullet routing team-standards conformance checks to references/web-quality-release.md before ## Core Workflow"
        )

    web_step1 = slice_between(
        web,
        "1. Define the web surface.",
        "2. Analyze the existing web surface.",
    )
    if not (
        bullet_has_all(web_step1, "finite-value mapping", "references/react-architecture.md")
        and bullet_has_all(
            web_step1,
            "API observability",
            "envelope-coverage",
            "references/web-quality-release.md",
        )
    ):
        failures.append(
            "FAIL[web_step1_boundary_triggers]: Step 1 lacks co-located pre-implementation bullets for centralized finite-value mapping (references/react-architecture.md) and API observability + envelope-coverage rules (references/web-quality-release.md)"
        )

    web_step2 = slice_between(
        web,
        "2. Analyze the existing web surface.",
        "3. Structure React code by ownership.",
    )
    if not bullet_has_all(
        web_step2,
        "createTcSuite",
        "before adding/changing tests",
        "`madge` import-graph deprecation liveness rules in `references/web-quality-release.md` before deleting deprecated coverage",
    ):
        failures.append(
            "FAIL[web_step2_preedit_tc_liveness]: Step 2 lacks a single pre-edit bullet requiring createTcSuite lookup before adding/changing tests and madge deprecation liveness rules in references/web-quality-release.md before deleting deprecated coverage"
        )

    web_step4 = slice_between(
        web,
        "4. Implement browser behavior deliberately.",
        "5. Debug systematically when behavior is wrong.",
    )
    if not (
        bullet_has_all(
            web_step4,
            "every workbench or complex workspace",
            "standalone batch-operations workbenches",
            "references/complex-workspace-patterns.md",
        )
        and bullet_has_all(
            web_step4,
            "chart/canvas/image/PDF/annotation, dense table/card/menu, browser-storage, and cross-tab lifecycle cleanup",
            "references/web-ui-quality.md",
        )
    ):
        failures.append(
            "FAIL[web_step4_workbench_and_lifecycle_triggers]: Step 4 lacks co-located bullets for all-workbench complex-workspace-patterns.md loading and widened lifecycle cleanup in references/web-ui-quality.md"
        )

    self_pointer_hits: list[str] = []
    for rel_path in sorted(corpus):
        if "/references/" not in rel_path:
            continue
        self_pointer_hits.extend(find_self_pointers(rel_path, corpus[rel_path]))
    if self_pointer_hits:
        failures.append(
            f"FAIL[reference_self_pointer_free]: self-referencing paths found in {', '.join(self_pointer_hits)}"
        )

    return failures


def run_self_tests(repo: Path, target_corpus: dict[str, str]) -> list[str]:
    errors: list[str] = []
    clean_failures = evaluate_corpus(target_corpus)
    if clean_failures:
        errors.append(f"target candidate failed unexpectedly before mutation walk: {clean_failures}")
        return errors

    mutants: list[tuple[str, str, Callable[[dict[str, str]], None]]] = [
        (
            "deleted_referenced_file",
            "FAIL[skill_reference_targets_exist]",
            lambda c: c.pop("skills/web-react-dev/references/web-quality-release.md", None),
        ),
        (
            "missing_end_marker",
            "FAIL[app_conformance_routing]",
            lambda c: c.__setitem__(
                "skills/app-cross-platform-dev/SKILL.md",
                c["skills/app-cross-platform-dev/SKILL.md"].replace("## Core Workflow", "## Workflow Renamed", 1),
            ),
        ),
        (
            "split_bullet_decoy",
            "FAIL[app_conformance_routing]",
            lambda c: c.__setitem__(
                "skills/app-cross-platform-dev/SKILL.md",
                c["skills/app-cross-platform-dev/SKILL.md"].replace(
                    "- For checking a cross-platform app against team standards (deterministic vs agent review split), read `references/mobile-quality-release.md`.",
                    "- For checking a cross-platform app against team standards, inspect the repo.\n- Unrelated note mentioning `references/mobile-quality-release.md`.",
                    1,
                ),
            ),
        ),
        (
            "app_step2_after_edit_inversion",
            "FAIL[app_step2_preedit_tc_liveness]",
            lambda c: c.__setitem__(
                "skills/app-cross-platform-dev/SKILL.md",
                c["skills/app-cross-platform-dev/SKILL.md"].replace(
                    "before adding/changing tests",
                    "after adding/changing tests",
                    1,
                ),
            ),
        ),
        (
            "app_step3_missing_shell",
            "FAIL[app_step3_boundary_triggers]",
            lambda c: c.__setitem__(
                "skills/app-cross-platform-dev/SKILL.md",
                c["skills/app-cross-platform-dev/SKILL.md"].replace("hybrid/WebView", "native-only", 1),
            ),
        ),
        (
            "app_step5_missing_review",
            "FAIL[app_step5_media_review_trigger]",
            lambda c: c.__setitem__(
                "skills/app-cross-platform-dev/SKILL.md",
                c["skills/app-cross-platform-dev/SKILL.md"].replace(
                    "media/upload/scan/annotation/review",
                    "media/upload/scan/annotation",
                    1,
                ),
            ),
        ),
        (
            "miniapp_step2_after_delete_inversion",
            "FAIL[miniapp_step2_preedit_tc_liveness]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/SKILL.md",
                c["skills/miniapp-product-dev/SKILL.md"].replace(
                    "before deleting deprecated coverage",
                    "after deleting deprecated coverage",
                    1,
                ),
            ),
        ),
        (
            "miniapp_step4_missing_plugin_grants",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/SKILL.md",
                c["skills/miniapp-product-dev/SKILL.md"].replace(
                    "WebView bridge and plugin API grants",
                    "WebView bridge grants",
                    1,
                ),
            ),
        ),
        (
            "web_routing_missing",
            "FAIL[web_conformance_routing]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace(
                    "- For checking a React project against team standards (deterministic vs agent review split), read `references/web-quality-release.md`.\n",
                    "",
                    1,
                ),
            ),
        ),
        (
            "web_step1_missing_finite_value",
            "FAIL[web_step1_boundary_triggers]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace(
                    "Apply centralized finite-value mapping in `references/react-architecture.md`",
                    "Apply local string literals",
                    1,
                ),
            ),
        ),
        (
            "web_step1_missing_envelope_coverage",
            "FAIL[web_step1_boundary_triggers]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace(
                    "and envelope-coverage rules",
                    "rules",
                    1,
                ),
            ),
        ),
        (
            "web_step2_missing_madge",
            "FAIL[web_step2_preedit_tc_liveness]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace("`madge`", "manual", 1),
            ),
        ),
        (
            "web_step4_missing_path",
            "FAIL[web_step4_workbench_and_lifecycle_triggers]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace(
                    "references/complex-workspace-patterns.md",
                    "references/react-architecture.md",
                    1,
                ),
            ),
        ),
        (
            "angle_bracket_self_link",
            "FAIL[reference_self_pointer_free]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/qa-release.md",
                c["skills/miniapp-product-dev/references/qa-release.md"]
                + "\n- Angle self link: [guide](<./qa-release.md#release-checklist>)\n",
            ),
        ),
        (
            "refdef_and_backtick_self_link",
            "FAIL[reference_self_pointer_free]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/references/web-ui-quality.md",
                c["skills/web-react-dev/references/web-ui-quality.md"]
                + "\n[selfref]: ../references/web-ui-quality.md\n",
            ),
        ),
    ]

    for name, expected_prefix, mutate in mutants:
        trial = dict(target_corpus)
        mutate(trial)
        res = evaluate_corpus(trial)
        if not any(item.startswith(expected_prefix) for item in res):
            errors.append(f"mutant {name} did not trigger {expected_prefix}: got {res}")

    for hist_rev, required_prefixes in HISTORICAL_CONTROLS:
        try:
            sha, _, _ = resolve_rev(repo, hist_rev)
            hist_corpus = build_corpus(repo, sha)
        except RuntimeError as exc:
            errors.append(f"historical pre-fix control {hist_rev} unavailable (unshallow history required): {exc}")
            continue
        hist_failures = evaluate_corpus(hist_corpus)
        for req_prefix in required_prefixes:
            if not any(item.startswith(req_prefix) for item in hist_failures):
                errors.append(
                    f"historical control {hist_rev} missed expected {req_prefix}: got {hist_failures}"
                )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Repository root")
    parser.add_argument("--rev", default=None, help="Git revision to inspect (required for candidate-bound attestation)")
    parser.add_argument("--self-test", action="store_true", help="Run differential mutation + historical control self-tests on target corpus")
    parser.add_argument("--allow-dirty-worktree", action="store_true", help="Allow --self-test on a dirty worktree when --rev is omitted")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        commit_sha, resolved_label, is_clean = resolve_rev(repo, args.rev)
        if args.self_test and commit_sha is None and not is_clean and not args.allow_dirty_worktree:
            print(
                f"wp2a_firing_order_error: refusing --self-test on dirty worktree without --rev ({resolved_label})",
                file=sys.stderr,
            )
            return 2
        corpus = build_corpus(repo, commit_sha)
        print(f"wp2a_firing_order_target: {resolved_label}")
        failures = evaluate_corpus(corpus)
        if failures:
            for item in failures:
                print(item)
            print(f"wp2a_firing_order_failed: {len(failures)}/12 checks failed")
            return 1
        if args.self_test:
            errors = run_self_tests(repo, corpus)
            if errors:
                for err in errors:
                    print(f"SELF_TEST_FAIL: {err}")
                return 1
            print(
                "wp2a_firing_order_self_test_ok: 15/15 differential mutants + 2/2 historical pre-fix controls verified"
            )
    except RuntimeError as exc:
        print(f"wp2a_firing_order_error: {exc}", file=sys.stderr)
        return 2

    print("wp2a_firing_order_ok: 12/12 checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
