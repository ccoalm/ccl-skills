#!/usr/bin/env python3
"""Verify decision-stage firing-point order and reference self-pointer hygiene for WP-2a."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


SKILLS = ("app-cross-platform-dev", "miniapp-product-dev", "web-react-dev")


def read_file(repo: Path, rev: str | None, rel_path: str) -> str:
    if rev is None:
        return (repo / rel_path).read_text(encoding="utf-8")
    proc = subprocess.run(
        ["git", "--no-pager", "-C", str(repo), "show", f"{rev}:{rel_path}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def slice_between(text: str, start_marker: str, end_marker: str) -> str:
    start = text.find(start_marker)
    if start < 0:
        return ""
    end = text.find(end_marker, start + len(start_marker))
    if end < 0:
        return text[start:]
    return text[start:end]


def run_checks(repo: Path, rev: str | None) -> list[str]:
    failures: list[str] = []

    app = read_file(repo, rev, "skills/app-cross-platform-dev/SKILL.md")
    app_routing = slice_between(app, "## Routing", "## Core Workflow")
    if "references/mobile-quality-release.md" not in app_routing or "team standards" not in app_routing:
        failures.append(
            "FAIL[app_conformance_routing]: ## Routing does not route team-standard conformance checks to references/mobile-quality-release.md before ## Core Workflow"
        )

    app_step3 = slice_between(
        app,
        "3. Define the client boundary before coding.",
        "4. Keep architecture boring and inspectable.",
    )
    if (
        "references/mobile-platform-boundaries.md" not in app_step3
        or "references/mobile-quality-release.md" not in app_step3
    ):
        failures.append(
            "FAIL[app_step3_boundary_triggers]: Step 3 lacks pre-coding triggers to references/mobile-platform-boundaries.md (finite-value mapping) and references/mobile-quality-release.md (API observability)"
        )

    mini = read_file(repo, rev, "skills/miniapp-product-dev/SKILL.md")
    mini_step4 = slice_between(
        mini,
        "4. Implement with platform constraints visible.",
        "5. Verify in the right environment.",
    )
    if (
        "no-op" not in mini_step4
        or "SDK" not in mini_step4
        or "feature flag" not in mini_step4
    ):
        failures.append(
            "FAIL[miniapp_step4_flag_safeguard]: Step 4 lacks implementation-time feature-flag-off client no-op and deferred SDK initialization safeguard before Step 5"
        )

    web = read_file(repo, rev, "skills/web-react-dev/SKILL.md")
    web_step1 = slice_between(
        web,
        "1. Define the web surface.",
        "2. Analyze the existing web surface.",
    )
    if "references/web-quality-release.md" not in web_step1 or "observability" not in web_step1:
        failures.append(
            "FAIL[web_step1_observability_trigger]: Step 1 lacks pre-implementation central-client API observability pointer to references/web-quality-release.md"
        )

    web_step4 = slice_between(
        web,
        "4. Implement browser behavior deliberately.",
        "5. Debug systematically when behavior is wrong.",
    )
    if "every workbench or complex workspace" not in web_step4:
        failures.append(
            "FAIL[web_step4_all_workbench_trigger]: Step 4 narrows references/complex-workspace-patterns.md away from standalone workbenches"
        )

    self_pointer_hits: list[str] = []
    for slug in SKILLS:
        ref_dir = repo / "skills" / slug / "references"
        for ref_file in sorted(ref_dir.glob("*.md")):
            rel = ref_file.relative_to(repo).as_posix()
            try:
                content = read_file(repo, rev, rel)
            except subprocess.CalledProcessError:
                continue
            self_token = f"references/{ref_file.name}"
            for line_no, line in enumerate(content.splitlines(), 1):
                if re.search(rf"(?<![A-Za-z0-9_./-]){re.escape(self_token)}(?![A-Za-z0-9_.-])", line):
                    self_pointer_hits.append(f"{rel}:{line_no}")
    if self_pointer_hits:
        failures.append(
            f"FAIL[reference_self_pointer_free]: self-referencing paths found in {', '.join(self_pointer_hits)}"
        )

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Repository root")
    parser.add_argument("--rev", default=None, help="Optional git revision to inspect")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    failures = run_checks(repo, args.rev)
    if failures:
        for item in failures:
            print(item)
        print(f"wp2a_firing_order_failed: {len(failures)}/6 checks failed")
        return 1
    print("wp2a_firing_order_ok: 6/6 checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
