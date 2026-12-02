#!/usr/bin/env python3
"""Refuse a pull request that changes shared skill behavior with no recorded review.

The extraction review lane owes one review and one challenge per non-wording
change (references/dual-track-review-gate.md). The merge-side candidate binding
that used to sit here was retired: it tied every pass to one tree hash, so every
fix voided the passes and restarted the sequence. What it also did — refuse a
landing with no review at all — is the half worth keeping, and it needs no hash.

This gate asks one question: does a pull request that changes `skills/` or
`hooks/` carry at least one conclusive review result added or modified under a
specs/<round>/evidence/ directory?

It deliberately does not require a challenge result. An earlier version did,
with a waiver for wording-only changes; independent review broke that waiver in
four successive forms (a global waiver, a second skill, a later edit to the same
file, a rewritten frontmatter delimiter), because deciding "still wording-only"
means re-parsing diffs this gate does not own. Same-class recurrence is the cue
to delete the capability, so the challenge obligation stays in the review-lane
rule and this gate only catches a round that recorded no external pass at all.

A result is conclusive when it is a schema-3 controller envelope whose status is
`passed` or `findings` and which names the client that ran it. It does not check
which candidate a result reviewed, and it cannot tell a genuine result from a
hand-written one: like the repository's other author-declared gates it catches a
pass that was never recorded, not a forged one.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

SUBJECT_PREFIXES = ("skills/", "hooks/")
CONCLUSIVE = ("passed", "findings")
MAX_EVIDENCE_BYTES = 2_000_000

GIT_REPOSITORY_ROUTING_ENV = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CEILING_DIRECTORIES",
    "GIT_DISCOVERY_ACROSS_FILESYSTEM",
    "GIT_GRAFT_FILE",
    "GIT_SHALLOW_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_QUARANTINE_PATH",
    "GIT_GLOB_PATHSPECS",
    "GIT_NOGLOB_PATHSPECS",
    "GIT_LITERAL_PATHSPECS",
    "GIT_ICASE_PATHSPECS",
    "GIT_EXTERNAL_DIFF",
    "GIT_DIFF_OPTS",
)
GIT_CONFIG_ROUTING_ENV = (
    "GIT_TEMPLATE_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_CONFIG_PARAMETERS",
)
GIT_CONFIG_ROUTING_ENV_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


def git_environment() -> dict[str, str]:
    environment = os.environ.copy()
    for key in tuple(environment):
        if (
            key in GIT_REPOSITORY_ROUTING_ENV
            or key in GIT_CONFIG_ROUTING_ENV
            or key.startswith(GIT_CONFIG_ROUTING_ENV_PREFIXES)
        ):
            environment.pop(key, None)
    return environment


def changed_paths(root: Path, base: str) -> list[str]:
    try:
        result = subprocess.run(
            # No --diff-filter: every change class counts, including a type change
            # (a regular file replaced by a symlink), which a filter list omits.
            [
                "git",
                "--no-pager",
                "--no-replace-objects",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.hooksPath=/dev/null",
                "-C",
                str(root),
                "diff",
                "--name-only",
                "--no-renames",
                "--end-of-options",
                base,
                "HEAD",
            ],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            env=git_environment(),
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(str(exc) or "git diff failed") from exc
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git diff failed")
    return [line for line in result.stdout.splitlines() if line]


def is_evidence_json(path: str) -> bool:
    parts = path.split("/")
    return (
        len(parts) >= 4
        and parts[0] == "specs"
        and "evidence" in parts[2:-1]
        and parts[-1].endswith(".json")
    )


def _resolves_without_symlinks_inside(root: Path, rel_path: str) -> Path | None:
    cur = root
    for part in Path(rel_path).parts:
        if part in ("", ".", ".."):
            return None
        cur = cur / part
        if cur.is_symlink():
            return None
    return cur


def load_result(root: Path, path: str) -> dict | None:
    target = _resolves_without_symlinks_inside(root, path)
    if target is None:
        return None
    try:
        # Reject a non-regular leaf (FIFO, device) before opening, so the open
        # cannot block. O_NOFOLLOW/O_NONBLOCK, where the platform has them, cover
        # a swap between this check and the open; fstat and the bounded read
        # judge the file actually opened.
        if not stat.S_ISREG(os.lstat(target).st_mode):
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(target, flags)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                return None
            data = handle.read(MAX_EVIDENCE_BYTES + 1)
        if len(data) > MAX_EVIDENCE_BYTES:
            return None
        value = json.loads(data.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or value.get("schema_version") != 3:
        return None
    if value.get("mode") not in ("review", "challenge"):
        return None
    if value.get("status") not in CONCLUSIVE or not value.get("selected_client"):
        return None
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--base", required=True)
    args = parser.parse_args(argv)
    root = Path(args.repo_root).resolve()

    try:
        paths = changed_paths(root, args.base)
    except RuntimeError as exc:
        print(f"review_evidence_unevaluated: {exc}")
        return 2

    subjects = [p for p in paths if p.startswith(SUBJECT_PREFIXES)]
    if not subjects:
        print("review_evidence_not_required: no change under skills/ or hooks/")
        return 0

    reviews: list[str] = []
    challenges: list[str] = []
    for path in paths:
        if not is_evidence_json(path):
            continue
        result = load_result(root, path)
        if result is None:
            continue
        (reviews if result["mode"] == "review" else challenges).append(path)

    if not reviews:
        print(
            "review_evidence_missing: this pull request changes "
            f"{len(subjects)} path(s) under skills/ or hooks/ but carries no conclusive "
            "review result under specs/<round>/evidence/"
        )
        print("  fix: commit the controller result JSON of each owed pass "
              "(references/dual-track-review-gate.md, Recording the passes)")
        return 1
    print(f"review_evidence_present_ok: {len(reviews)} review, {len(challenges)} challenge")
    return 0


if __name__ == "__main__":
    sys.exit(main())
