#!/usr/bin/env python3
"""Check WP-3 skill-extraction-workflow budgets, pinned anchors, co-located load triggers, and reference hygiene.

Reads the tree under --repo. For `skill-extraction-workflow` it verifies that:
  1. `SKILL.md` stays strictly below `50,000` bytes and at or below `5,000` gate body words;
  2. every non-ledger `references/*.md` file (`!= source-register.md`) stays at or below `500` physical lines;
  3. all externally pinned anchors/phrases (`source-register.md`, `check-ccl-skills.sh`,
     `check-sync-pointers.sh`, regression suites, and cross-skill pointers) survive verbatim
     in unfenced prose (with `- **Firing-point-placement corollary:**` occurring exactly once);
  4. every `###` Core Rules group and `0.`..`6.` Extraction Workflow step keeps co-located
     1-hop `references/*.md` load triggers on the bullets/steps where decisions fire;
  5. every referenced Markdown target in `SKILL.md` and `references/*.md` (outside fenced
     code blocks and excluding historical waived `source-register.md` citations) exists; and
  6. no WP-3 touched `references/*.md` file points at itself.

`--self-test` proves each check can fail in isolation: every generated mutant
must fail ONLY its owning check ID.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path

SLUG = "skill-extraction-workflow"
SKILL_REL = f"skills/{SLUG}/SKILL.md"
LEDGER_REL = f"skills/{SLUG}/references/source-register.md"
HISTORICAL_SELF_REF_ALLOW = frozenset({f"skills/{SLUG}/references/uiux-judgment-extraction.md"})

MAX_SKILL_BYTES = 49_999
MAX_SKILL_WORDS = 5_000
MAX_REF_LINES = 500

HISTORICAL_WAIVED_REFS = frozenset(
    {
        "skills/go-microservice-architecture/references/cross-cutting-concerns.md",
        "skills/python-service-architecture/references/packaging-runtime-readiness.md",
        "skills/go-microservice-architecture/references/architecture-playbook.md",
        "skills/python-service-architecture/references/architecture-playbook.md",
        "skills/skill-creator/SKILL.md",
    }
)

EXACT_ONCE_ANCHOR = "- **Firing-point-placement corollary:**"

PINNED_PHRASES: tuple[str, ...] = (
    "would other teammates hit this",
    "will we forget next time",
    "teamwide recurrence",
    "invoke `code-review` automatically before completion.",
    "a loosening must be checked hardest",
    "Descriptive, not permissive",
    "enumerates what an external source has that we lack",
    "M needs the functional-equivalent check",
    "must define eval/pressure scenarios, baselines, acceptance criteria pre-draft",
    "stays inside the reference line budget",
    "do not make normal users route through a source name",
    "until an operation that could have falsified it",
    "never close a judgment-delta row whose visual direction/tokens fields were not inspected",
    "do not claim design-judgment extraction",
    "a bare mention of runtime or external access is not enough",
    "must cover three axes, not only the executor's canonical phrase",
    "A landed CONCLUSION is a hypothesis until an operation that could have falsified it has been run",
    "Contiguous `ByteOffset` `read_file` tools",
    "continue `ByteOffset` to `E=Z` per range, then `StartLine` to `B=T`",
    "wrapper-debug CLI diagnostics only",
    "reusable routing/process/team failure",
    "memory-only landing as insufficient",
    "tests were run before test cases",
    "target-output map must include `testing-strategy`",
    "coordinating workflow such as `product-rd-workflow`",
    "durable test-case-first prevention rule",
    "recurring cross-project agent failure",
    "within the 800-char cap",
    "review continuation checkpoint",
)

TRIGGER_CHECKS: dict[str, tuple[str, str, tuple[tuple[str, ...], ...]]] = {
    "sanitization_group_triggers": (
        "### Sanitization, provenance & naming（脱敏 / provenance / 命名）",
        "### Evidence, RCA, charter & attribution（证据 / RCA / charter / 出处核实）",
        (
            ("R0", "ccl_skill_check_clean_ok", "references/r0-leakage-audit.md"),
            ("example", "references/example-domain-preselect.md"),
            ("shared skill tree", "references/extraction-lifecycle-handoff.md"),
        ),
    ),
    "evidence_rca_group_triggers": (
        "### Evidence, RCA, charter & attribution（证据 / RCA / charter / 出处核实）",
        "### Triggers, routing surfaces & isolation（触发 / 路由面 / 隔离）",
        (
            ("charter", "references/source-to-skill-extraction.md#extraction-charter"),
            (
                "A blocked source read is not closed by naming the blockage",
                "references/source-to-skill-extraction.md#blocked-verification-and-source-read-remediation",
            ),
            (
                "A landed CONCLUSION is a hypothesis until an operation that could have falsified it has been run",
                "references/validation-and-landing.md",
            ),
            ("external", "references/external-practice-controls.md"),
            ("digest-masks-corpus", "references/coverage-exhaustion-traps.md"),
            ("attribution pending", "references/attribution-verification.md"),
        ),
    ),
    "triggers_routing_group_triggers": (
        "### Triggers, routing surfaces & isolation（触发 / 路由面 / 隔离）",
        "### Owner-generalization, target-output & impact-chain mapping（owner / 目标映射 / impact-chain）",
        (
            ("skill-extraction-workflow", "references/extraction-quickstart.md"),
            ("make eval-routing", "references/eval-routing.md"),
            (
                "must cover three axes, not only the executor's canonical phrase",
                "within the 800-char cap",
                "references/description-authoring.md",
                "references/skill-listing-budget.md",
            ),
        ),
    ),
    "owner_mapping_group_triggers": (
        "### Owner-generalization, target-output & impact-chain mapping（owner / 目标映射 / impact-chain）",
        "### What to extract, content placement & domain (UI/UX) judgment（抽什么 / 内容放置 / 领域判断）",
        (
            ("target-output", "references/l0-l1-l2-routing.md"),
            ("impact-chain", "references/source-register.md"),
        ),
    ),
    "what_to_extract_group_triggers": (
        "### What to extract, content placement & domain (UI/UX) judgment（抽什么 / 内容放置 / 领域判断）",
        "### Retrospectives, corrections & auto-triggered learning（复盘 / 纠正 / 自触发学习）",
        (
            ("stays inside the reference line budget", "references/attention-budget-ratchet.md"),
            (
                "never close a judgment-delta row whose visual direction/tokens fields were not inspected",
                "do not claim design-judgment extraction",
                "references/uiux-routing-map.md",
                "references/uiux-judgment-extraction.md",
            ),
        ),
    ),
    "retrospectives_group_triggers": (
        "### Retrospectives, corrections & auto-triggered learning（复盘 / 纠正 / 自触发学习）",
        "### Validation & the dual-track gate（验证 / dual-track 门）",
        (
            (
                "a bare mention of runtime or external access is not enough",
                "tests were run before test cases",
                "references/correction-routing-map.md",
            ),
            ("analysis-parse-fix-test-challenge", "references/analysis-parse-fix-test-challenge-replay.md"),
            ("Firing-point-placement corollary:", "references/firing-point-placement.md"),
            ("premature-stop", "references/resume-paused-delivery.md"),
            ("Descriptive, not permissive", "references/rule-consolidation.md"),
        ),
    ),
    "validation_dual_track_group_triggers": (
        "### Validation & the dual-track gate（验证 / dual-track 门）",
        "## Do Not Extract When",
        (
            ("RED-baseline", "references/dual-track-review-gate.md"),
            ("a loosening must be checked hardest", "references/dual-track-review-gate.md"),
            ("read-modify-write", "references/validation-and-landing.md"),
        ),
    ),
    "workflow_steps_triggers": (
        "## Extraction Workflow",
        "## Conflict Resolution",
        (
            (
                "On every extraction, retrospective, correction, or shared-skill edit, load",
                "references/extraction-quickstart.md",
                "references/l0-l1-l2-routing.md",
                "references/validation-and-landing.md",
            ),
            ("references/source-to-skill-extraction.md#extraction-charter",),
            ("must define eval/pressure scenarios, baselines, acceptance criteria pre-draft",),
            ("Keep an extraction ledger during analysis", "references/design-and-ledger-extraction.md#extraction-ledger"),
            ("do not make normal users route through a source name",),
            (
                "Record the provenance-to-target diff for any extraction beyond wording-only cleanup.",
                "references/design-and-ledger-extraction.md#decision-persistence",
            ),
            ("references/validation-and-landing.md",),
        ),
    ),
}

BUDGET_BYTES_CHECK = "skill_entrypoint_byte_budget"
BUDGET_WORDS_CHECK = "skill_entrypoint_word_budget"
REF_LINES_CHECK = "reference_files_line_budget"
PINS_CHECK = "pinned_phrases_and_exact_once_anchor"
TARGETS_CHECK = "skill_reference_targets_exist"
SELF_POINTER_CHECK = "reference_self_pointer_free"
RELOCATED_POSITIONAL_CHECK = "relocated_sections_resolve_without_entrypoint_order"
CHECK_COUNT = len(TRIGGER_CHECKS) + 7

# Text moved out of SKILL.md keeps its wording, so a pointer written against the
# entrypoint's order ("bullet B", "the next ladder", "the anchor rule") or naming
# the entrypoint's view of a file ("this reference") loses its target.
_RELOCATED_HEADING = re.compile(r"^## .*\(Relocated Detail\)\s*$", re.MULTILINE)
_ENTRYPOINT_ORDER = re.compile(
    r"\bbullet [A-Z]\b|\bthe next (?:rule|ladder|bullet)\b|\bthe anchor rule\b|\bthis reference\b",
    re.IGNORECASE,
)

_FENCE_OPEN = re.compile(r"^([ \t]*)(`{3,}|~{3,})([^\r\n]*)$")
_BULLET_START = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(.*)$")
_MD_LINK = re.compile(r"\[[^\]]*\]\(\s*(?:<([^>\n]+)>|([^)\s]+))[^)]*\)")
_MD_REF_DEF = re.compile(r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*(?:\n[ \t]*)?<?([^\s>]+)>?", re.MULTILINE)
_BACKTICK = re.compile(r"`([^`\n]+)`")
_PROSE_REF = re.compile(r"(?<![A-Za-z0-9_./-])((?:\./|\.\./)*references/[A-Za-z0-9_.-]+\.md)(?![A-Za-z0-9_.-])")


def _is_han(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x3400 <= cp <= 0x4DBF
        or 0x4E00 <= cp <= 0x9FFF
        or 0xF900 <= cp <= 0xFAFF
        or 0x20000 <= cp <= 0x2EBEF
        or 0x2EBF0 <= cp <= 0x323AF
        or 0x2E80 <= cp <= 0x2EFF
        or 0x3005 <= cp <= 0x3007
    )


def _is_ln_non_han(ch: str) -> bool:
    if _is_han(ch):
        return False
    cat = unicodedata.category(ch)
    return cat[0] in ("L", "N")


def count_gate_body_words(raw_bytes: bytes) -> int:
    """Match check-size-budget.sh WORD_TOKEN_PATTERN exactly."""
    text = raw_bytes.decode("utf-8", errors="replace")
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end >= 0:
            text = text[end + 5 :]
    elif text.startswith("---\r\n"):
        end = text.find("\r\n---\r\n", 5)
        if end >= 0:
            text = text[end + 7 :]

    n = len(text)
    i = 0
    tokens = 0
    joiners = {"'", "\u2019", "_", "-"}
    while i < n:
        ch = text[i]
        if _is_han(ch) or ch == "\ufffd":
            tokens += 1
            i += 1
            continue
        if _is_ln_non_han(ch):
            tokens += 1
            i += 1
            while i < n:
                if _is_ln_non_han(text[i]):
                    i += 1
                elif text[i] in joiners and i + 1 < n and _is_ln_non_han(text[i + 1]):
                    i += 2
                else:
                    break
            continue
        i += 1
    return tokens


def strip_fenced_blocks(text: str) -> str:
    out: list[str] = []
    closer: re.Pattern[str] | None = None
    for raw in text.splitlines():
        if closer is not None:
            if closer.match(raw):
                closer = None
            out.append("")
            continue
        m = _FENCE_OPEN.match(raw)
        if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
            ch = m.group(2)[0]
            n = len(m.group(2))
            closer = re.compile(rf"^[ \t]*{re.escape(ch)}{{{n},}}[ \t]*$")
            out.append("")
            continue
        out.append(raw)
    return "\n".join(out)


def load_corpus(repo: Path) -> dict[str, str]:
    skill_dir = repo / "skills" / SLUG
    paths = [skill_dir / "SKILL.md", *sorted((skill_dir / "references").glob("*.md"))]
    return {path.relative_to(repo).as_posix(): path.read_text(encoding="utf-8") for path in paths}


def slice_between(text: str, start_marker: str, end_marker: str) -> tuple[int, int] | None:
    s_pat = f"\n{start_marker}\n"
    e_pat = f"\n{end_marker}\n"
    start = text.find(s_pat)
    if start < 0:
        return None
    body_start = start + 1
    end = text.find(e_pat, body_start + len(start_marker))
    return None if end < 0 else (body_start, end)


def extract_bullets(section: str) -> list[str]:
    raw_lines = strip_fenced_blocks(section).splitlines()
    items: list[tuple[int, list[str]]] = []
    for raw in raw_lines:
        if not raw.strip():
            continue
        match = _BULLET_START.match(raw)
        if match:
            indent = len(match.group(1).expandtabs(4))
            items.append((indent, [match.group(2).strip()]))
        elif items and len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip()) > items[-1][0]:
            items[-1][1].append(raw.strip())
    flat = [" ".join(parts) for _, parts in items]
    trees: list[str] = []
    idx = 0
    while idx < len(items):
        base_indent, base_parts = items[idx]
        acc = list(base_parts)
        j = idx + 1
        while j < len(items) and items[j][0] > base_indent:
            acc.extend(items[j][1])
            j += 1
        trees.append(" ".join(acc))
        idx += 1
    return flat + trees


def md_targets(text: str) -> list[tuple[str, bool]]:
    """Return (target, is_markdown_link) pairs."""
    un_fenced = strip_fenced_blocks(text)
    tokens = [m.group(1) for m in _BACKTICK.finditer(un_fenced)]
    no_inline_code = _BACKTICK.sub("", un_fenced)
    links = [m.group(1) or m.group(2) for m in _MD_LINK.finditer(no_inline_code)]
    links += [m.group(1) for m in _MD_REF_DEF.finditer(no_inline_code)]
    tokens += [m.group(1) for m in _PROSE_REF.finditer(no_inline_code)]
    targets: list[tuple[str, bool]] = []
    for raw, is_link in [(t, True) for t in links] + [(t, False) for t in tokens]:
        token = raw.strip().split("#", 1)[0]
        if not token.endswith(".md") or "://" in token or set(token) & set("<>* "):
            continue
        if (
            is_link
            or token.startswith(("references/", "./", "../"))
            or "/references/" in token
            or token.endswith("/SKILL.md")
        ):
            targets.append((token, is_link))
    return targets


def resolve_target(rel_path: str, token: str, is_link: bool) -> str:
    """Match check-ccl-skills.sh + check-markdown-links.py target resolution."""
    base_dir = posixpath.dirname(rel_path)
    if is_link:
        return posixpath.normpath(posixpath.join(base_dir, token))
    if token.startswith("skills/"):
        return posixpath.normpath(token)
    if token.startswith("references/"):
        return posixpath.normpath(f"skills/{SLUG}/{token}")
    if token.startswith("../"):
        cand_from_file = posixpath.normpath(posixpath.join(base_dir, token))
        if cand_from_file.startswith("skills/") and not cand_from_file.startswith(f"skills/{SLUG}/"):
            return cand_from_file
        return posixpath.normpath(f"skills/{token.removeprefix('../')}")
    if ("/references/" in token or token.endswith("/SKILL.md")) and not token.startswith(("skills/", "./")):
        return posixpath.normpath(f"skills/{token}")
    return posixpath.normpath(posixpath.join(base_dir, token))


def evaluate(corpus: dict[str, str], external_exists: Callable[[str], bool]) -> list[str]:
    failures: list[str] = []
    skill_text = corpus[SKILL_REL]
    skill_bytes = skill_text.encode("utf-8")

    if len(skill_bytes) > MAX_SKILL_BYTES:
        failures.append(f"FAIL[{BUDGET_BYTES_CHECK}]: {len(skill_bytes)}B > {MAX_SKILL_BYTES}B")

    words = count_gate_body_words(skill_bytes)
    if words > MAX_SKILL_WORDS:
        failures.append(f"FAIL[{BUDGET_WORDS_CHECK}]: {words}w > {MAX_SKILL_WORDS}w")

    over_refs: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        if rel_path in (SKILL_REL, LEDGER_REL):
            continue
        line_count = text.count("\n") + (0 if not text or text.endswith("\n") else 1)
        if line_count > MAX_REF_LINES:
            over_refs.append(f"{rel_path}:{line_count}L")
    if over_refs:
        failures.append(f"FAIL[{REF_LINES_CHECK}]: {', '.join(over_refs)}")

    unfenced_skill = strip_fenced_blocks(skill_text)
    missing_pins = [p for p in PINNED_PHRASES if p not in unfenced_skill]
    exact_count = sum(1 for line in unfenced_skill.splitlines() if EXACT_ONCE_ANCHOR in line)
    if missing_pins or exact_count != 1:
        detail = f"missing={missing_pins[:3]} exact_once_count={exact_count}"
        failures.append(f"FAIL[{PINS_CHECK}]: {detail}")

    for check_id, (start, end, groups) in TRIGGER_CHECKS.items():
        span = slice_between(skill_text, start, end)
        body = skill_text[span[0] + len(start) : span[1]] if span else ""
        bullets = extract_bullets(body) if span else []
        unmet = [g for g in groups if not any(all(n in b for n in g) for b in bullets)]
        if unmet:
            failures.append(f"FAIL[{check_id}]: no bullet between {start!r} and {end!r} carries {unmet[0]}")

    missing_targets: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        if rel_path == LEDGER_REL:
            continue
        for token, is_link in sorted(set(md_targets(text))):
            norm = resolve_target(rel_path, token, is_link)
            if norm == rel_path or norm in HISTORICAL_WAIVED_REFS:
                continue
            in_package = norm.startswith(f"skills/{SLUG}/")
            if not (norm in corpus if in_package else external_exists(norm)):
                missing_targets.append(f"{rel_path}->{norm}")
    if missing_targets:
        failures.append(f"FAIL[{TARGETS_CHECK}]: missing {', '.join(missing_targets)}")

    self_hits: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        if "/references/" not in rel_path or rel_path == LEDGER_REL or rel_path in HISTORICAL_SELF_REF_ALLOW:
            continue
        un_fenced = strip_fenced_blocks(text)
        for line_no, line in enumerate(un_fenced.splitlines(), 1):
            resolved = {resolve_target(rel_path, tok, is_l) for tok, is_l in md_targets(line)}
            if rel_path in resolved:
                self_hits.append(f"{rel_path}:{line_no}")
        for m in _MD_REF_DEF.finditer(un_fenced):
            token = m.group(1).strip().split("#", 1)[0]
            if token.endswith(".md") and "://" not in token:
                norm = resolve_target(rel_path, token, True)
                if norm == rel_path:
                    line_no = un_fenced[: m.start()].count("\n") + 1
                    self_hits.append(f"{rel_path}:{line_no}")
    if self_hits:
        failures.append(f"FAIL[{SELF_POINTER_CHECK}]: {', '.join(sorted(set(self_hits)))}")

    order_hits: list[str] = []
    for rel_path, text in sorted(corpus.items()):
        if "/references/" not in rel_path or rel_path == LEDGER_REL:
            continue
        un_fenced = strip_fenced_blocks(text)
        for head in _RELOCATED_HEADING.finditer(un_fenced):
            nxt = un_fenced.find("\n## ", head.end())
            section = un_fenced[head.end() : nxt if nxt != -1 else len(un_fenced)]
            for m in _ENTRYPOINT_ORDER.finditer(section):
                line_no = un_fenced[: head.end() + m.start()].count("\n") + 1
                order_hits.append(f"{rel_path}:{line_no}:{m.group(0)}")
    if order_hits:
        failures.append(f"FAIL[{RELOCATED_POSITIONAL_CHECK}]: {', '.join(order_hits)}")

    return failures


def failing_ids(failures: list[str]) -> list[str]:
    return sorted(line[len("FAIL[") : line.index("]")] for line in failures)


def _scrub_needle_outside_paths_and_pins(body: str, needle: str) -> str:
    protected: list[str] = []

    def _stash(m: re.Match[str]) -> str:
        protected.append(m.group(0))
        return f"\x00PATH{len(protected) - 1}\x00"

    masked = re.sub(r"references/[A-Za-z0-9_.-]+\.md(?:#[A-Za-z0-9_.-]+)?", _stash, body)
    masked = masked.replace(needle, "")
    for idx, orig in enumerate(protected):
        masked = masked.replace(f"\x00PATH{idx}\x00", orig)
    return masked


def self_test(corpus: dict[str, str], external_exists: Callable[[str], bool]) -> list[str]:
    problems: list[str] = []
    mutants = 0

    def expect(label: str, mutated: dict[str, str], owner: str) -> None:
        nonlocal mutants
        mutants += 1
        got = failing_ids(evaluate(mutated, external_exists))
        if got != [owner]:
            problems.append(f"mutant {label}: expected only {owner} to fail, got {got}")

    byte_pad = "\n```text\n" + (" " * (MAX_SKILL_BYTES + 100)) + "\n```\n"
    expect("skill byte overflow", {**corpus, SKILL_REL: corpus[SKILL_REL] + byte_pad}, BUDGET_BYTES_CHECK)

    word_pad = "\n```text\n" + ("a " * 5005) + "\n```\n"
    expect("skill word overflow", {**corpus, SKILL_REL: corpus[SKILL_REL] + word_pad}, BUDGET_WORDS_CHECK)

    sample_ref = sorted(
        k for k in corpus if "/references/" in k and k != LEDGER_REL and k not in HISTORICAL_SELF_REF_ALLOW
    )[0]
    expect(
        "reference >500 lines",
        {**corpus, sample_ref: corpus[sample_ref] + ("\nline" * 505)},
        REF_LINES_CHECK,
    )

    expect(
        "duplicate Firing-point-placement corollary",
        {**corpus, SKILL_REL: corpus[SKILL_REL] + f"\n{EXACT_ONCE_ANCHOR} extra\n"},
        PINS_CHECK,
    )
    expect(
        "missing pinned phrase",
        {**corpus, SKILL_REL: corpus[SKILL_REL].replace("wrapper-debug CLI diagnostics only", "diagnostics only")},
        PINS_CHECK,
    )

    skill_text = corpus[SKILL_REL]
    for check_id, (start, end, groups) in TRIGGER_CHECKS.items():
        span = slice_between(skill_text, start, end)
        if span is None:
            problems.append(f"{check_id}: slice markers not found")
            continue
        b_start = span[0] + len(start)
        body = skill_text[b_start : span[1]]
        for group in groups:
            ref_needles = [n for n in group if n.startswith("references/")]
            if ref_needles:
                target_needle = ref_needles[0]
                mutated_body = body.replace(target_needle, "references")
                expect(
                    f"{check_id} without {target_needle!r}",
                    {**corpus, SKILL_REL: skill_text[:b_start] + mutated_body + skill_text[span[1] :]},
                    check_id,
                )
            else:
                non_pinned = [n for n in group if n not in PINNED_PHRASES and n not in EXACT_ONCE_ANCHOR]
                if non_pinned:
                    mutated_body = _scrub_needle_outside_paths_and_pins(body, non_pinned[0])
                    expect(
                        f"{check_id} without {non_pinned[0]!r}",
                        {**corpus, SKILL_REL: skill_text[:b_start] + mutated_body + skill_text[span[1] :]},
                        check_id,
                    )

    name = posixpath.basename(sample_ref)
    expect(
        "backticked self pointer",
        {**corpus, sample_ref: corpus[sample_ref] + f"\n- See `references/{name}`.\n"},
        SELF_POINTER_CHECK,
    )
    expect(
        "bare self link",
        {**corpus, sample_ref: corpus[sample_ref] + f"\n- See [this]({name}#top).\n"},
        SELF_POINTER_CHECK,
    )
    relocated_ref = next(
        k for k in sorted(corpus) if "/references/" in k and k != LEDGER_REL and _RELOCATED_HEADING.search(corpus[k])
    )
    relocated_text = corpus[relocated_ref]
    section_start = _RELOCATED_HEADING.search(relocated_text).end()
    next_heading = relocated_text.find("\n## ", section_start)
    insert_at = next_heading if next_heading != -1 else len(relocated_text)
    expect(
        "entrypoint-order pointer in a relocated section",
        {
            **corpus,
            relocated_ref: relocated_text[:insert_at]
            + "\n- Stays available per bullet A step 3.\n"
            + relocated_text[insert_at:],
        },
        RELOCATED_POSITIONAL_CHECK,
    )
    expect(
        "dangling reference target",
        {**corpus, SKILL_REL: corpus[SKILL_REL] + "\n- See `references/no-such-file.md`.\n"},
        TARGETS_CHECK,
    )

    if not problems:
        print(f"wp3_firing_order_self_test_ok: {mutants}/{mutants} mutants failed only their owning check")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".", help="repository root")
    parser.add_argument("--self-test", action="store_true", help="prove each check can fail in isolation")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        corpus = load_corpus(repo)
    except OSError as exc:
        print(f"wp3_firing_order_error: cannot read skill corpus: {exc}", file=sys.stderr)
        return 2

    def external_exists(norm: str) -> bool:
        return (repo / norm).is_file()

    failures = evaluate(corpus, external_exists)
    if args.self_test and not failures:
        failures = self_test(corpus, external_exists)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"wp3_firing_order_ok: {CHECK_COUNT}/{CHECK_COUNT} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
