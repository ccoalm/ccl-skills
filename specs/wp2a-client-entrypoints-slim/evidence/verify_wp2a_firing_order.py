#!/usr/bin/env python3
"""Verify decision-stage firing-point order, target existence, and self-pointer hygiene for WP-2a."""

from __future__ import annotations

import argparse
import hashlib
import os
import posixpath
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable


SKILLS = ("app-cross-platform-dev", "miniapp-product-dev", "web-react-dev")
REGULAR_GIT_MODES = {"100644", "100755"}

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
            "FAIL[miniapp_step4_flag_safeguard]",
            "FAIL[web_conformance_routing]",
            "FAIL[web_step1_boundary_triggers]",
            "FAIL[web_step2_preedit_tc_liveness]",
            "FAIL[web_step4_workbench_and_lifecycle_triggers]",
        ),
    ),
)

_BULLET_START = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(.*)$")
_MD_LINK = re.compile(
    r"\[[^\]]*\]\(\s*(?:<([^>\n]+)>|([^)\s]+))(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)"
)
_MD_REF_DEF_MULTILINE = re.compile(
    r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*(?:\r?\n[ \t]*)?(?:<([^>\r\n]+)>|([^\s]+))",
    re.MULTILINE,
)
_BACKTICK = re.compile(r"`([^`\n]+)`")
_PROSE_REF_TOKEN = re.compile(
    r"(?<![A-Za-z0-9_./-])((?:\./|\.\./)*references/[A-Za-z0-9_.-]+\.md)(?![A-Za-z0-9_.-])"
)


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


def resolve_rev(repo: Path, rev: str | None) -> tuple[str | None, str]:
    if rev is None:
        head_sha = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").strip()
        porcelain = _git(repo, "status", "--porcelain", "--untracked-files=normal")
        dirty_lines = [ln for ln in porcelain.splitlines() if ln.strip()]
        state = "clean" if not dirty_lines else f"dirty={len(dirty_lines)}"
        return None, f"WORKTREE (HEAD {head_sha}, {state})"
    commit_sha = _git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").strip()
    tree_sha = _git(repo, "rev-parse", "--verify", f"{commit_sha}^{{tree}}").strip()
    return commit_sha, f"{commit_sha} (tree {tree_sha})"


def _require_regular_worktree_file(path: Path, label: str) -> str:
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise RuntimeError(f"missing or unreadable file in worktree ({label}): {exc}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise RuntimeError(f"non-regular file in worktree ({label}): mode={oct(st.st_mode)}")
    return path.read_text(encoding="utf-8")


def _require_regular_worktree_dir(path: Path, label: str) -> None:
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise RuntimeError(f"missing or unreadable directory in worktree ({label}): {exc}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise RuntimeError(f"non-regular directory in worktree ({label}): mode={oct(st.st_mode)}")


def parse_ls_tree_regular_blobs(
    raw_ls_tree: str,
    skill_rel: str,
    ref_dir_rel: str,
) -> list[str]:
    entries: dict[str, tuple[str, str]] = {}
    for record in raw_ls_tree.split("\0"):
        if not record:
            continue
        if "\t" not in record:
            raise RuntimeError(f"malformed ls-tree record: {record!r}")
        meta, path = record.split("\t", 1)
        parts = meta.split()
        if len(parts) != 3:
            raise RuntimeError(f"malformed ls-tree metadata: {meta!r}")
        mode, obj_type, _oid = parts
        entries[path] = (mode, obj_type)

    if skill_rel not in entries:
        raise RuntimeError(f"missing skill entrypoint in git tree: {skill_rel}")
    s_mode, s_type = entries[skill_rel]
    if s_type != "blob" or s_mode not in REGULAR_GIT_MODES:
        raise RuntimeError(f"non-regular git entry for {skill_rel}: mode={s_mode} type={s_type}")

    ref_rels: list[str] = []
    for path, (mode, obj_type) in sorted(entries.items()):
        if path == skill_rel:
            continue
        if posixpath.dirname(path) != ref_dir_rel or not path.endswith(".md"):
            continue
        if obj_type != "blob" or mode not in REGULAR_GIT_MODES:
            raise RuntimeError(f"non-regular git entry for {path}: mode={mode} type={obj_type}")
        ref_rels.append(path)
    return ref_rels


def _external_target_exists(repo: Path, commit_sha: str | None, norm_rel: str) -> bool:
    if commit_sha is None:
        cur = repo
        for part in norm_rel.split("/"):
            cur = cur / part
            try:
                st = os.lstat(cur)
            except OSError:
                return False
            if stat.S_ISLNK(st.st_mode):
                return False
        return stat.S_ISREG(st.st_mode)
    listed = _git(repo, "ls-tree", "-z", commit_sha, "--", norm_rel)
    for record in listed.split("\0"):
        if not record or "\t" not in record:
            continue
        meta, path = record.split("\t", 1)
        parts = meta.split()
        if path == norm_rel and len(parts) == 3 and parts[1] == "blob" and parts[0] in REGULAR_GIT_MODES:
            return True
    return False


def build_corpus(repo: Path, commit_sha: str | None) -> dict[str, str]:
    corpus: dict[str, str] = {}
    for slug in SKILLS:
        skill_dir_rel = f"skills/{slug}"
        skill_rel = f"{skill_dir_rel}/SKILL.md"
        ref_dir_rel = f"{skill_dir_rel}/references"
        if commit_sha is None:
            _require_regular_worktree_dir(repo / "skills", "skills")
            _require_regular_worktree_dir(repo / skill_dir_rel, skill_dir_rel)
            _require_regular_worktree_dir(repo / ref_dir_rel, ref_dir_rel)
            corpus[skill_rel] = _require_regular_worktree_file(repo / skill_rel, skill_rel)
            ref_rels: list[str] = []
            for child in sorted((repo / ref_dir_rel).iterdir(), key=lambda p: p.name):
                if not child.name.endswith(".md"):
                    continue
                rel = f"{ref_dir_rel}/{child.name}"
                corpus[rel] = _require_regular_worktree_file(child, rel)
                ref_rels.append(rel)
            if not ref_rels:
                raise RuntimeError(f"no reference markdown files found for {slug}")
        else:
            listed = _git(
                repo,
                "ls-tree",
                "-z",
                commit_sha,
                "--",
                skill_rel,
                f"{ref_dir_rel}/",
            )
            ref_rels = parse_ls_tree_regular_blobs(listed, skill_rel, ref_dir_rel)
            if not ref_rels:
                raise RuntimeError(f"no reference markdown files found for {slug}")
            corpus[skill_rel] = _git(repo, "show", f"{commit_sha}:{skill_rel}")
            for rel in ref_rels:
                corpus[rel] = _git(repo, "show", f"{commit_sha}:{rel}")
    return corpus


def corpus_digest(corpus: dict[str, str]) -> str:
    h = hashlib.sha256()
    for key in sorted(corpus):
        h.update(key.encode("utf-8"))
        h.update(b"\0")
        h.update(corpus[key].encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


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


def _clean_link_target(raw_ref: str) -> str:
    cleaned = raw_ref.strip()
    if cleaned.startswith("<") and cleaned.endswith(">"):
        cleaned = cleaned[1:-1].strip()
    return cleaned.split("#", 1)[0].split("?", 1)[0].strip()


def _resolves_to_self(rel_path: str, candidate_ref: str) -> bool:
    target = _clean_link_target(candidate_ref)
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
    hit_lines: set[int] = set()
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
            for m in _BACKTICK.finditer(line):
                token = m.group(1).strip()
                if token.endswith(".md") or ".md#" in token or ".md?" in token:
                    if _resolves_to_self(rel_path, token):
                        matched = True
                        break
        if matched:
            hit_lines.add(line_no)

    for m_def in _MD_REF_DEF_MULTILINE.finditer(content):
        dest = m_def.group(1) if m_def.group(1) is not None else m_def.group(2)
        if dest and _resolves_to_self(rel_path, dest):
            line_no = content.count("\n", 0, m_def.start()) + 1
            hit_lines.add(line_no)

    return [f"{rel_path}:{ln}" for ln in sorted(hit_lines)]


def _extract_skill_md_candidates(skill_text: str) -> list[str]:
    candidates: list[str] = []
    for m in _PROSE_REF_TOKEN.finditer(skill_text):
        candidates.append(m.group(1))
    for m in _BACKTICK.finditer(skill_text):
        tok = _clean_link_target(m.group(1))
        if tok.endswith(".md") and ("/" in tok) and not ("<" in tok or ">" in tok or "*" in tok):
            if tok.startswith(("references/", "./", "../")):
                candidates.append(tok)
    for m in _MD_LINK.finditer(skill_text):
        dest = _clean_link_target(m.group(1) if m.group(1) is not None else (m.group(2) or ""))
        if dest.endswith(".md") and "://" not in dest and not dest.startswith(("mailto:", "#")):
            candidates.append(dest)
    for m in _MD_REF_DEF_MULTILINE.finditer(skill_text):
        dest = _clean_link_target(m.group(1) if m.group(1) is not None else (m.group(2) or ""))
        if dest.endswith(".md") and "://" not in dest and not dest.startswith(("mailto:", "#")):
            candidates.append(dest)
    return candidates


def find_missing_skill_ref_targets(
    corpus: dict[str, str],
    external_exists: Callable[[str], bool] | None = None,
) -> list[str]:
    missing: list[str] = []
    for slug in SKILLS:
        skill_dir = f"skills/{slug}"
        skill_rel = f"{skill_dir}/SKILL.md"
        skill_text = corpus[skill_rel]
        seen: set[str] = set()
        for raw_cand in _extract_skill_md_candidates(skill_text):
            if raw_cand.startswith("/"):
                norm = posixpath.normpath(raw_cand.lstrip("/"))
            else:
                norm = posixpath.normpath(posixpath.join(skill_dir, raw_cand))
            if norm in seen:
                continue
            seen.add(norm)
            if norm.startswith(f"{skill_dir}/references/"):
                if norm not in corpus:
                    missing.append(f"{skill_rel}->{norm}")
            elif external_exists is not None and norm.startswith("skills/"):
                if not external_exists(norm):
                    missing.append(f"{skill_rel}->{norm}")
    return missing


def evaluate_corpus(
    corpus: dict[str, str],
    external_exists: Callable[[str], bool] | None = None,
) -> list[str]:
    failures: list[str] = []

    missing_targets = find_missing_skill_ref_targets(corpus, external_exists=external_exists)
    if missing_targets:
        failures.append(
            f"FAIL[skill_reference_targets_exist]: referenced files missing or non-regular: {', '.join(missing_targets)}"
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
    mini_caps = corpus.get("skills/miniapp-product-dev/references/platform-capabilities.md", "")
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
            "per-message/per-call signed WebView bridge and plugin API grants (privileged/user-scoped)",
            "references/platform-capabilities.md",
        )
        and "Plugin APIs invoked outside a WebView" in mini_caps
        and "server-signed per-call capability grant" in mini_caps
        and "unauthenticated/public local plugin operations before sign-in" in mini_caps
    ):
        failures.append(
            "FAIL[miniapp_step4_flag_safeguard]: Step 4 or platform-capabilities.md lacks signed WebView/privileged-plugin grant rules, public-plugin carve-out, or feature-flag-off no-op + deferred SDK safeguard"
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


def run_self_tests(
    repo: Path,
    target_corpus: dict[str, str],
    require_historical_controls: bool = False,
) -> tuple[list[str], str]:
    errors: list[str] = []
    clean_failures = evaluate_corpus(target_corpus)
    if clean_failures:
        errors.append(f"target candidate failed unexpectedly before mutation walk: {clean_failures}")
        return errors, "aborted"

    # Unit check: Git ls-tree parser rejects symlink (120000) entries fail-closed
    symlink_ls_tree = (
        "100644 blob 1111111111111111111111111111111111111111\tskills/web-react-dev/SKILL.md\0"
        "120000 blob 2222222222222222222222222222222222222222\tskills/web-react-dev/references/web-ui-quality.md\0"
    )
    try:
        parse_ls_tree_regular_blobs(
            symlink_ls_tree,
            "skills/web-react-dev/SKILL.md",
            "skills/web-react-dev/references",
        )
        errors.append("parse_ls_tree_regular_blobs accepted a 120000 symlink entry")
    except RuntimeError:
        pass

    mutants: list[tuple[str, str, Callable[[dict[str, str]], None]]] = [
        (
            "deleted_referenced_file",
            "FAIL[skill_reference_targets_exist]",
            lambda c: c.pop("skills/web-react-dev/references/web-quality-release.md", None),
        ),
        (
            "dot_slash_missing_reference",
            "FAIL[skill_reference_targets_exist]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace(
                    "`references/source-evidence-map.md`",
                    "[source map](./references/missing-source-map.md)",
                    1,
                ),
            ),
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
            "miniapp_step4_unsigned_reversal",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/SKILL.md",
                c["skills/miniapp-product-dev/SKILL.md"].replace(
                    "per-message/per-call signed WebView bridge and plugin API grants (privileged/user-scoped)",
                    "per-message/per-call unsigned WebView bridge and plugin API grants (privileged/user-scoped)",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_missing_plugin_grant_rule",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    "server-signed per-call capability grant",
                    "local unverified callback",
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
            "multiline_refdef_self_link",
            "FAIL[reference_self_pointer_free]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/references/web-ui-quality.md",
                c["skills/web-react-dev/references/web-ui-quality.md"]
                + "\n[selfref]:\n  ../references/web-ui-quality.md#rendered-surface-checks\n",
            ),
        ),
    ]

    for name, expected_prefix, mutate in mutants:
        trial = dict(target_corpus)
        mutate(trial)
        res = evaluate_corpus(trial)
        if not any(item.startswith(expected_prefix) for item in res):
            errors.append(f"mutant {name} did not trigger {expected_prefix}: got {res}")

    verified_hist = 0
    for hist_rev, exact_prefixes in HISTORICAL_CONTROLS:
        try:
            sha, _ = resolve_rev(repo, hist_rev)
            hist_corpus = build_corpus(repo, sha)
        except RuntimeError as exc:
            if require_historical_controls:
                errors.append(f"historical branch commit {hist_rev} unavailable: {exc}")
            continue
        verified_hist += 1
        hist_failures = evaluate_corpus(hist_corpus)
        got_prefixes = tuple(item.split(":", 1)[0] for item in hist_failures)
        if got_prefixes != exact_prefixes:
            errors.append(
                f"historical control {hist_rev} failure-prefix set mismatch: expected {exact_prefixes}, got {got_prefixes}"
            )

    hist_summary = (
        f"historical_branch_controls={verified_hist}/{len(HISTORICAL_CONTROLS)}"
        if verified_hist == len(HISTORICAL_CONTROLS)
        else f"historical_branch_controls=skipped_unreachable({verified_hist}/{len(HISTORICAL_CONTROLS)})"
    )
    return errors, f"{len(mutants)}/{len(mutants)} differential mutants + 1/1 symlink-mode guard ({hist_summary})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Repository root")
    parser.add_argument("--rev", default=None, help="Optional Git revision to inspect (defaults to live worktree)")
    parser.add_argument("--self-test", action="store_true", help="Run self-contained differential mutation suite on target corpus")
    parser.add_argument(
        "--require-historical-controls",
        action="store_true",
        help="Require pre-squash feature-branch commits in local object store during --self-test",
    )
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        commit_sha, resolved_label = resolve_rev(repo, args.rev)
        corpus = build_corpus(repo, commit_sha)
        digest = corpus_digest(corpus)
        ext_check = lambda norm: _external_target_exists(repo, commit_sha, norm)
        print(f"wp2a_firing_order_target: {resolved_label} corpus_sha256={digest}")
        failures = evaluate_corpus(corpus, external_exists=ext_check)
        if failures:
            for item in failures:
                print(item)
            print(f"wp2a_firing_order_failed: {len(failures)}/12 checks failed")
            return 1
        if args.self_test:
            errors, summary = run_self_tests(
                repo,
                corpus,
                require_historical_controls=args.require_historical_controls,
            )
            if errors:
                for err in errors:
                    print(f"SELF_TEST_FAIL: {err}")
                return 1
            print(f"wp2a_firing_order_self_test_ok: {summary}")
    except RuntimeError as exc:
        print(f"wp2a_firing_order_error: {exc}", file=sys.stderr)
        return 2

    print("wp2a_firing_order_ok: 12/12 checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
