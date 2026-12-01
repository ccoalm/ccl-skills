#!/usr/bin/env python3
"""Check WP-2a load triggers, reference targets, and reference self-pointers.

Reads the working tree under --repo. For the three slimmed client entrypoints it
checks that each relocated rule still has a load trigger in the workflow step
where the decision is made, that every referenced Markdown file exists, and that
no reference file points at itself.

--self-test first proves each check can fail: it removes one required phrase at
a time and expects exactly the owning check to report a failure.

Not checked here: whether an agent follows the trigger (paired behavior eval),
and whether relocated text is complete (governing-chain-diff.py and the
obligation-preservation tables).
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from collections.abc import Callable
from pathlib import Path

SKILLS = ("app-cross-platform-dev", "miniapp-product-dev", "web-react-dev")

# check id -> (skill, slice start marker, slice end marker, needle groups).
# Every group must be satisfied by a single bullet inside the slice.
TRIGGER_CHECKS: dict[str, tuple[str, str, str, tuple[tuple[str, ...], ...]]] = {
    "app_conformance_routing": (
        "app-cross-platform-dev",
        "## Routing",
        "## Core Workflow",
        (("team standards", "references/mobile-quality-release.md"),),
    ),
    "app_step2_preedit_tc_liveness": (
        "app-cross-platform-dev",
        "2. Analyze the existing client surface.",
        "3. Define the client boundary before coding.",
        (
            (
                "tcTest",
                "before adding/changing tests",
                "deprecation liveness rules in `references/mobile-quality-release.md` before deleting deprecated coverage",
            ),
        ),
    ),
    "app_step3_boundary_triggers": (
        "app-cross-platform-dev",
        "3. Define the client boundary before coding.",
        "4. Keep architecture boring and inspectable.",
        (
            (
                "hybrid/WebView",
                "precision workspace",
                "references/mobile-platform-boundaries.md",
                "before route, storage, or native-vs-hosted ownership decisions",
            ),
            ("finite-value mapping", "references/mobile-platform-boundaries.md"),
            ("API observability", "references/mobile-quality-release.md"),
        ),
    ),
    "app_step5_media_review_trigger": (
        "app-cross-platform-dev",
        "5. Implement by platform.",
        "6. Debug systematically when behavior is wrong.",
        (("media/upload/scan/annotation/review", "references/mobile-platform-boundaries.md"),),
    ),
    "miniapp_step2_preedit_tc_liveness": (
        "miniapp-product-dev",
        "2. Analyze the existing client surface before editing.",
        "3. Define the miniapp contract before coding.",
        (
            (
                "createTcSuite",
                "before adding/changing tests",
                "5-surface deprecation liveness rules in `references/qa-release.md` before deleting deprecated coverage",
            ),
        ),
    ),
    "miniapp_step4_safeguards": (
        "miniapp-product-dev",
        "4. Implement with platform constraints visible.",
        "5. Verify in the right environment.",
        (
            (
                "server-side feature flag is off",
                "no-op",
                "defer third-party SDK loading/initialization",
                "references/qa-release.md",
            ),
            (
                "Treat webview bridges and plugin APIs as security boundaries",
                "Capability Checklist",
                "references/platform-capabilities.md",
            ),
        ),
    ),
    "web_conformance_routing": (
        "web-react-dev",
        "## Routing",
        "## Core Workflow",
        (("team standards", "references/web-quality-release.md"),),
    ),
    "web_step1_boundary_triggers": (
        "web-react-dev",
        "1. Define the web surface.",
        "2. Analyze the existing web surface.",
        (
            ("finite-value mapping", "references/react-architecture.md"),
            ("API observability", "envelope-coverage", "references/web-quality-release.md"),
        ),
    ),
    "web_step2_preedit_tc_liveness": (
        "web-react-dev",
        "2. Analyze the existing web surface.",
        "3. Structure React code by ownership.",
        (
            (
                "createTcSuite",
                "before adding/changing tests",
                "`madge` import-graph deprecation liveness rules in `references/web-quality-release.md` before deleting deprecated coverage",
            ),
        ),
    ),
    "web_step4_workbench_and_lifecycle_triggers": (
        "web-react-dev",
        "4. Implement browser behavior deliberately.",
        "5. Debug systematically when behavior is wrong.",
        (
            (
                "every workbench or complex workspace",
                "standalone batch-operations workbenches",
                "references/complex-workspace-patterns.md",
            ),
            (
                "chart/canvas/image/PDF/annotation, dense table/card/menu, browser-storage, and cross-tab lifecycle cleanup",
                "references/web-ui-quality.md",
            ),
        ),
    ),
}
TARGETS_CHECK = "skill_reference_targets_exist"
SELF_POINTER_CHECK = "reference_self_pointer_free"
CHECK_COUNT = len(TRIGGER_CHECKS) + 2

_BULLET_START = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(.*)$")
_MD_LINK = re.compile(r"\[[^\]]*\]\(\s*(?:<([^>\n]+)>|([^)\s]+))[^)]*\)")
_MD_REF_DEF = re.compile(r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*<?([^\s>]+)>?", re.MULTILINE)
_BACKTICK = re.compile(r"`([^`\n]+)`")
_PROSE_REF = re.compile(r"(?<![A-Za-z0-9_./-])((?:\./|\.\./)*references/[A-Za-z0-9_.-]+\.md)(?![A-Za-z0-9_.-])")


def skill_md(slug: str) -> str:
    return f"skills/{slug}/SKILL.md"


def load_corpus(repo: Path) -> dict[str, str]:
    corpus: dict[str, str] = {}
    for slug in SKILLS:
        skill_dir = repo / "skills" / slug
        paths = [skill_dir / "SKILL.md", *sorted((skill_dir / "references").glob("*.md"))]
        for path in paths:
            corpus[path.relative_to(repo).as_posix()] = path.read_text(encoding="utf-8")
    return corpus


def slice_between(text: str, start_marker: str, end_marker: str) -> tuple[int, int] | None:
    start = text.find(start_marker)
    if start < 0:
        return None
    end = text.find(end_marker, start + len(start_marker))
    return None if end < 0 else (start, end)


def extract_bullets(section: str) -> list[str]:
    bullets: list[list[str]] = []
    indent = 0
    for raw in section.splitlines():
        if not raw.strip():
            continue
        match = _BULLET_START.match(raw)
        if match:
            indent = len(match.group(1).expandtabs(4))
            bullets.append([match.group(2).strip()])
        elif bullets and len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip()) > indent:
            bullets[-1].append(raw.strip())
    return [" ".join(parts) for parts in bullets]


def md_targets(text: str) -> list[str]:
    """Relative Markdown paths a text points at, without fragments.

    A link or reference-definition destination is a path as written. A prose or
    backticked token counts only when it starts with `references/`, `./` or
    `../`; `<skill>/references/x.md` names another skill by convention.
    """
    links = [m.group(1) or m.group(2) for m in _MD_LINK.finditer(text)]
    links += [m.group(1) for m in _MD_REF_DEF.finditer(text)]
    tokens = [m.group(1) for m in _PROSE_REF.finditer(text)]
    tokens += [m.group(1) for m in _BACKTICK.finditer(text)]
    targets = []
    for raw, is_link in [(t, True) for t in links] + [(t, False) for t in tokens]:
        token = raw.strip().split("#", 1)[0]
        if not token.endswith(".md") or "://" in token or set(token) & set("<>* "):
            continue
        if is_link or token.startswith(("references/", "./", "../")):
            targets.append(token)
    return targets


def evaluate(corpus: dict[str, str], external_exists: Callable[[str], bool]) -> list[str]:
    """Return one failure line per failing check; empty means all checks pass."""
    failures: list[str] = []

    missing: list[str] = []
    for slug in SKILLS:
        for target in sorted(set(md_targets(corpus[skill_md(slug)]))):
            norm = posixpath.normpath(posixpath.join(f"skills/{slug}", target))
            in_package = norm.startswith(f"skills/{slug}/")
            if not (norm in corpus if in_package else external_exists(norm)):
                missing.append(f"{skill_md(slug)}->{norm}")
    if missing:
        failures.append(f"FAIL[{TARGETS_CHECK}]: missing {', '.join(missing)}")

    for check_id, (slug, start, end, groups) in TRIGGER_CHECKS.items():
        text = corpus[skill_md(slug)]
        span = slice_between(text, start, end)
        bullets = extract_bullets(text[span[0] : span[1]]) if span else []
        unmet = [g for g in groups if not any(all(n in b for n in g) for b in bullets)]
        if unmet:
            failures.append(f"FAIL[{check_id}]: no single bullet between {start!r} and {end!r} carries {unmet[0]}")

    self_hits: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        if "/references/" not in rel_path:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            resolved = {posixpath.normpath(posixpath.join(posixpath.dirname(rel_path), t)) for t in md_targets(line)}
            if rel_path in resolved or f"references/{posixpath.basename(rel_path)}" in md_targets(line):
                self_hits.append(f"{rel_path}:{line_no}")
    if self_hits:
        failures.append(f"FAIL[{SELF_POINTER_CHECK}]: {', '.join(self_hits)}")

    return failures


def failing_ids(failures: list[str]) -> list[str]:
    return sorted(line[len("FAIL[") : line.index("]")] for line in failures)


def self_test(corpus: dict[str, str], external_exists: Callable[[str], bool]) -> list[str]:
    """Apply each mutant and require exactly the owning check to fail."""
    problems: list[str] = []
    mutants = 0

    def expect(label: str, mutated: dict[str, str], exists: Callable[[str], bool], owner: str) -> None:
        nonlocal mutants
        mutants += 1
        got = failing_ids(evaluate(mutated, exists))
        if got != [owner]:
            problems.append(f"mutant {label}: expected only {owner} to fail, got {got}")

    for check_id, (slug, start, end, groups) in TRIGGER_CHECKS.items():
        path = skill_md(slug)
        text = corpus[path]
        span = slice_between(text, start, end)
        if span is None:
            problems.append(f"{check_id}: slice markers not found, cannot build mutants")
            continue
        for needle in sorted({n for group in groups for n in group}):
            section = text[span[0] : span[1]].replace(needle, "")
            mutated = {**corpus, path: text[: span[0]] + section + text[span[1] :]}
            expect(f"{check_id} without {needle!r}", mutated, external_exists, check_id)

    entry = skill_md(SKILLS[0])
    linked = sorted(
        posixpath.normpath(posixpath.join(posixpath.dirname(entry), t))
        for t in md_targets(corpus[entry])
        if t.startswith("references/")
    )
    if not linked:
        return [*problems, f"{entry}: links no in-package reference, cannot build reference mutants"]
    reference = linked[0]
    name = posixpath.basename(reference)
    for label, pointer in (
        ("backticked self pointer", f"\n- See `references/{name}`.\n"),
        ("bare self link", f"\n- See [this file]({name}#top).\n"),
        ("self reference definition", f"\n[self]: {name}\n"),
    ):
        expect(label, {**corpus, reference: corpus[reference] + pointer}, external_exists, SELF_POINTER_CHECK)
    expect("missing in-package reference", {k: v for k, v in corpus.items() if k != reference}, external_exists, TARGETS_CHECK)
    dangling = "\n[gone]: references/no-such-file.md\n"
    expect("reference definition to a missing file", {**corpus, entry: corpus[entry] + dangling}, external_exists, TARGETS_CHECK)
    expect("missing cross-skill target", corpus, lambda _norm: False, TARGETS_CHECK)

    if not problems:
        print(f"wp2a_firing_order_self_test_ok: {mutants}/{mutants} mutants failed only their owning check")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".", help="repository root (working tree is read)")
    parser.add_argument("--self-test", action="store_true", help="prove each check can fail before running them")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        corpus = load_corpus(repo)
    except OSError as exc:
        print(f"wp2a_firing_order_error: cannot read skill corpus: {exc}", file=sys.stderr)
        return 2

    def external_exists(norm: str) -> bool:
        return (repo / norm).is_file()

    failures = evaluate(corpus, external_exists)
    if args.self_test and not failures:
        failures = self_test(corpus, external_exists)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"wp2a_firing_order_ok: {CHECK_COUNT}/{CHECK_COUNT} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
