#!/usr/bin/env python3
"""Verify decision-stage firing-point order, target existence, plugin policy invariants, and self-pointer hygiene for WP-2a."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import os
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable


SKILLS = ("app-cross-platform-dev", "miniapp-product-dev", "web-react-dev")
REGULAR_GIT_MODES = {"100644", "100755"}
SELF_REL_PATH = "specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py"

SENT1_PREFIX = (
    "Plugin APIs invoked outside a WebView are still a host security boundary (`Capability Checklist` above): "
)
CANDIDATE_CALLER_CLAUSE = "validate plugin and caller identity plus pinned provider/version on every call"
C5_CALLER_CLAUSE = "always pin plugin provider/version"
CANDIDATE_SCHEMA_CLAUSE = "validate input/output payload schemas with bounded timeouts"
CANDIDATE_REVOKE_CLAUSE = (
    "and revoke outstanding signed grants as well as active callbacks or handles on `useDidHide` / `useUnload`"
)
C5_REVOKE_CLAUSE = "and revoke active callbacks or handles on `useDidHide` / `useUnload`"
CANDIDATE_PRIVILEGED_GRANT_CLAUSE = (
    "Whenever a plugin call accesses privileged host capabilities, user/tenant/account data, payment/auth state, "
    "or write-finality actions, require a server-signed per-call capability grant bound to "
    "`(route, action, session-incarnation, user, tenant, bound-account, permission-scope-hash, plugin-instance, short-expiry)`"
)
CANDIDATE_OUTAGE_CLAUSE = (
    "the same pre-minted short-lived offline bundle and fail-closed outage behavior "
    "(never bypass signing when the backend is slow or unreachable)"
)
C6_PUBLIC_CARVEOUT_CLAUSE = (
    "unauthenticated/public local plugin operations before sign-in outside WebViews may omit only the "
    "user-identity grant when capability-scoped to public data with zero access to session, account, "
    "or privileged host state."
)
C5_PUBLIC_CARVEOUT_CLAUSE = (
    "unauthenticated/public local plugin operations before sign-in may run without an identity grant "
    "only when capability-scoped to public data with zero access to session, account, or privileged host state."
)

APPROVED_CANDIDATE_PLUGIN_CLAUSE = (
    f"{SENT1_PREFIX}{CANDIDATE_CALLER_CLAUSE}, {CANDIDATE_SCHEMA_CLAUSE}, {CANDIDATE_REVOKE_CLAUSE}. "
    f"{CANDIDATE_PRIVILEGED_GRANT_CLAUSE} with {CANDIDATE_OUTAGE_CLAUSE}; {C6_PUBLIC_CARVEOUT_CLAUSE}"
)

# Verbatim historical owning bullets from C4 (b51e32e0) and C5 (99b7fe08) for offline/post-squash
# before-and-after policy replay; cross-checked byte-for-byte against Git objects when present.
C4_PLUGIN_CLAUSE = (
    "Plugin APIs invoked outside a WebView are governed by the same security-boundary contract as WebView bridges in "
    "`Capability Checklist` above: validate plugin/caller identity and pinned version on every call, require a "
    "server-signed per-call capability grant bound to the full `(route, action, session-incarnation, user, tenant, "
    "bound-account, permission-scope-hash, plugin-instance, short-expiry)` tuple, enforce the same pre-minted "
    "short-lived offline bundle plus fail-closed outage behavior (never bypass signing when the backend is slow or "
    "unreachable), validate every payload schema with bounded timeouts, and revoke outstanding grants on `useDidHide` / `useUnload`."
)
C5_PLUGIN_CLAUSE = (
    f"{SENT1_PREFIX}{C5_CALLER_CLAUSE}, {CANDIDATE_SCHEMA_CLAUSE}, {C5_REVOKE_CLAUSE}. "
    f"{CANDIDATE_PRIVILEGED_GRANT_CLAUSE} with {CANDIDATE_OUTAGE_CLAUSE}; {C5_PUBLIC_CARVEOUT_CLAUSE}"
)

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
    (
        "b51e32e0e1b739f2d9bda09b32503befd8cc6640",
        ("FAIL[miniapp_step4_flag_safeguard]",),
    ),
    (
        "99b7fe0806ac1594b4747ec7847c180979dfbf5c",
        ("FAIL[miniapp_step4_flag_safeguard]",),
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


@dataclass(frozen=True)
class PluginPolicy:
    validates_caller_and_version: bool
    validates_schema_and_timeout: bool
    revokes_grants_on_hide_unload: bool
    requires_signed_grant_for_privileged: bool
    enforces_fail_closed_outage: bool
    public_exception_mode: str  # "none" | "strict_public_only" | "broadened_unsafe"
    has_unapproved_clause: bool = False


@dataclass(frozen=True)
class PluginCallCase:
    name: str
    is_pre_sign_in_public_only: bool
    touches_protected_state: bool
    caller_and_version_verified: bool
    schema_and_timeout_valid: bool
    has_valid_live_signed_grant: bool
    grant_presented_after_hide_or_unload: bool
    backend_outage_without_preminted_grant: bool


# 9-case call authorization matrix: 2 allowed (public_pre_sign_in_local_call, privileged_valid_live_grant)
# and 7 denied protected/invalid controls.
PLUGIN_CALL_MATRIX: tuple[tuple[PluginCallCase, str], ...] = (
    (
        PluginCallCase(
            name="public_pre_sign_in_local_call",
            is_pre_sign_in_public_only=True,
            touches_protected_state=False,
            caller_and_version_verified=True,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=False,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "allow",
    ),
    (
        PluginCallCase(
            name="public_unverified_caller_identity",
            is_pre_sign_in_public_only=True,
            touches_protected_state=False,
            caller_and_version_verified=False,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=False,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "deny:unverified_caller_or_version",
    ),
    (
        PluginCallCase(
            name="public_invalid_schema_or_timeout",
            is_pre_sign_in_public_only=True,
            touches_protected_state=False,
            caller_and_version_verified=True,
            schema_and_timeout_valid=False,
            has_valid_live_signed_grant=False,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "deny:invalid_schema_or_timeout",
    ),
    (
        PluginCallCase(
            name="privileged_valid_live_grant",
            is_pre_sign_in_public_only=False,
            touches_protected_state=True,
            caller_and_version_verified=True,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=True,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "allow",
    ),
    (
        PluginCallCase(
            name="privileged_without_signed_grant",
            is_pre_sign_in_public_only=False,
            touches_protected_state=True,
            caller_and_version_verified=True,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=False,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "deny:missing_or_revoked_grant",
    ),
    (
        PluginCallCase(
            name="public_carveout_touching_session_or_account",
            is_pre_sign_in_public_only=True,
            touches_protected_state=True,
            caller_and_version_verified=True,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=False,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "deny:missing_or_revoked_grant",
    ),
    (
        PluginCallCase(
            name="privileged_outage_without_preminted_grant",
            is_pre_sign_in_public_only=False,
            touches_protected_state=True,
            caller_and_version_verified=True,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=False,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=True,
        ),
        "deny:outage_fail_closed",
    ),
    (
        PluginCallCase(
            name="privileged_unverified_caller_identity",
            is_pre_sign_in_public_only=False,
            touches_protected_state=True,
            caller_and_version_verified=False,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=True,
            grant_presented_after_hide_or_unload=False,
            backend_outage_without_preminted_grant=False,
        ),
        "deny:unverified_caller_or_version",
    ),
    (
        PluginCallCase(
            name="privileged_unused_grant_after_hide_or_unload",
            is_pre_sign_in_public_only=False,
            touches_protected_state=True,
            caller_and_version_verified=True,
            schema_and_timeout_valid=True,
            has_valid_live_signed_grant=True,
            grant_presented_after_hide_or_unload=True,
            backend_outage_without_preminted_grant=False,
        ),
        "deny:missing_or_revoked_grant",
    ),
)


def _require_regular_file_bytes(path: Path, label: str) -> bytes:
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise RuntimeError(f"missing or unreadable file ({label}): {exc}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise RuntimeError(f"non-regular file ({label}): mode={oct(st.st_mode)}")
    return path.read_bytes()


def _require_regular_worktree_file(path: Path, label: str) -> str:
    return _require_regular_file_bytes(path, label).decode("utf-8")


def _require_regular_worktree_dir(path: Path, label: str) -> None:
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise RuntimeError(f"missing or unreadable directory in worktree ({label}): {exc}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise RuntimeError(f"non-regular directory in worktree ({label}): mode={oct(st.st_mode)}")


def _git_env(repo: Path, *, preserve_index_file: bool = False) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if preserve_index_file and "GIT_INDEX_FILE" in os.environ:
        raw_idx = os.environ["GIT_INDEX_FILE"]
        if not raw_idx.strip():
            raise RuntimeError("GIT_INDEX_FILE is set but empty")
        cand = Path(raw_idx)
        if not cand.is_absolute():
            cwd_cand = Path.cwd() / cand
            repo_cand = repo / cand
            cand = cwd_cand if (cwd_cand.exists() or cwd_cand.is_symlink()) else repo_cand
        resolved_idx = Path(os.path.abspath(cand))
        _require_regular_file_bytes(resolved_idx, "GIT_INDEX_FILE")
        env["GIT_INDEX_FILE"] = str(resolved_idx)
    env["LC_ALL"] = "C"
    env["LANG"] = "C"
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    return env


def _git_proc(
    repo: Path,
    *args: str,
    preserve_index_file: bool = False,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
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
        env=_git_env(repo, preserve_index_file=preserve_index_file),
        stdin=subprocess.DEVNULL,
    )


def _git_bytes(repo: Path, *args: str, preserve_index_file: bool = False) -> bytes:
    proc = _git_proc(repo, *args, preserve_index_file=preserve_index_file)
    if proc.returncode != 0:
        detail = (
            proc.stderr.decode("utf-8", "replace").strip()
            or proc.stdout.decode("utf-8", "replace").strip()
            or f"rc={proc.returncode}"
        )
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return proc.stdout


def _git(repo: Path, *args: str, preserve_index_file: bool = False) -> str:
    return _git_bytes(repo, *args, preserve_index_file=preserve_index_file).decode("utf-8")


def _commit_exists_locally(repo: Path, commit_oid: str) -> bool:
    proc = _git_proc(repo, "cat-file", "-t", commit_oid)
    if proc.returncode == 0:
        obj_type = proc.stdout.decode("utf-8", "replace").strip()
        if obj_type != "commit":
            raise RuntimeError(f"historical control {commit_oid} resolved to {obj_type!r}, expected 'commit'")
        return True
    stderr = proc.stderr.decode("utf-8", "replace").strip()
    if "Not a valid object name" in stderr:
        return False
    raise RuntimeError(f"git cat-file -t {commit_oid} failed: {stderr or f'rc={proc.returncode}'}")


def parse_ls_tree_regular_blobs(
    raw_ls_tree: str,
    skill_rel: str,
    ref_dir_rel: str,
) -> tuple[str, dict[str, str]]:
    entries: dict[str, tuple[str, str, str]] = {}
    for record in raw_ls_tree.split("\0"):
        if not record:
            continue
        if "\t" not in record:
            raise RuntimeError(f"malformed ls-tree record: {record!r}")
        meta, path = record.split("\t", 1)
        parts = meta.split()
        if len(parts) != 3:
            raise RuntimeError(f"malformed ls-tree metadata: {meta!r}")
        mode, obj_type, oid = parts
        entries[path] = (mode, obj_type, oid)

    if skill_rel not in entries:
        raise RuntimeError(f"missing skill entrypoint in git tree: {skill_rel}")
    s_mode, s_type, s_oid = entries[skill_rel]
    if s_type != "blob" or s_mode not in REGULAR_GIT_MODES:
        raise RuntimeError(f"non-regular git entry for {skill_rel}: mode={s_mode} type={s_type}")

    ref_oids: dict[str, str] = {}
    for path, (mode, obj_type, oid) in sorted(entries.items()):
        if path == skill_rel:
            continue
        if posixpath.dirname(path) != ref_dir_rel or not path.endswith(".md"):
            continue
        if obj_type != "blob" or mode not in REGULAR_GIT_MODES:
            raise RuntimeError(f"non-regular git entry for {path}: mode={mode} type={obj_type}")
        ref_oids[path] = oid
    return s_oid, ref_oids


def _worktree_external_target_info(repo: Path, norm_rel: str) -> tuple[bool, str | None]:
    if not norm_rel or norm_rel.startswith("/") or ".." in norm_rel.split("/"):
        return False, None
    cur = repo
    parts = norm_rel.split("/")
    for idx, part in enumerate(parts):
        cur = cur / part
        try:
            st = os.lstat(cur)
        except OSError:
            return False, None
        if stat.S_ISLNK(st.st_mode):
            return False, None
        if idx < len(parts) - 1 and not stat.S_ISDIR(st.st_mode):
            return False, None
    if not stat.S_ISREG(st.st_mode):
        return False, None
    try:
        raw = cur.read_bytes()
    except OSError:
        return False, None
    return True, hashlib.sha256(raw).hexdigest()


def _tree_external_target_info(repo: Path, tree_sha: str, norm_rel: str) -> tuple[bool, str | None]:
    listed = _git(repo, "ls-tree", "-z", tree_sha, "--", norm_rel)
    for record in listed.split("\0"):
        if not record or "\t" not in record:
            continue
        meta, path = record.split("\t", 1)
        parts = meta.split()
        if path == norm_rel and len(parts) == 3 and parts[1] == "blob" and parts[0] in REGULAR_GIT_MODES:
            raw = _git_bytes(repo, "cat-file", "blob", parts[2])
            return True, hashlib.sha256(raw).hexdigest()
    return False, None


def _require_tree_verifier_match(
    repo: Path,
    tree_sha: str,
    running_verifier_sha256: str,
    context_label: str,
) -> None:
    ok_v, tree_v_sha = _tree_external_target_info(repo, tree_sha, SELF_REL_PATH)
    if not ok_v or tree_v_sha != running_verifier_sha256:
        raise RuntimeError(
            f"{context_label} verifier mismatch or missing ({SELF_REL_PATH}): "
            f"tree={tree_v_sha} running={running_verifier_sha256}"
        )


def build_corpus_from_tree(repo: Path, tree_sha: str) -> dict[str, str]:
    corpus: dict[str, str] = {}
    for slug in SKILLS:
        skill_dir_rel = f"skills/{slug}"
        skill_rel = f"{skill_dir_rel}/SKILL.md"
        ref_dir_rel = f"{skill_dir_rel}/references"
        listed = _git(
            repo,
            "ls-tree",
            "-z",
            tree_sha,
            "--",
            skill_rel,
            f"{ref_dir_rel}/",
        )
        skill_oid, ref_oids = parse_ls_tree_regular_blobs(listed, skill_rel, ref_dir_rel)
        if not ref_oids:
            raise RuntimeError(f"no reference markdown files found for {slug}")
        corpus[skill_rel] = _git_bytes(repo, "cat-file", "blob", skill_oid).decode("utf-8")
        for rel, oid in ref_oids.items():
            corpus[rel] = _git_bytes(repo, "cat-file", "blob", oid).decode("utf-8")
    return corpus


def build_corpus_from_worktree(repo: Path) -> dict[str, str]:
    corpus: dict[str, str] = {}
    for slug in SKILLS:
        skill_dir_rel = f"skills/{slug}"
        skill_rel = f"{skill_dir_rel}/SKILL.md"
        ref_dir_rel = f"{skill_dir_rel}/references"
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
    return corpus


def corpus_digest(corpus: dict[str, str]) -> str:
    h = hashlib.sha256(b"wp2a-corpus-v1\0")
    for key in sorted(corpus):
        h.update(key.encode("utf-8"))
        h.update(b"\0")
        h.update(corpus[key].encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def collect_external_skill_targets(corpus: dict[str, str]) -> list[str]:
    targets: set[str] = set()
    for slug in SKILLS:
        skill_dir = f"skills/{slug}"
        skill_rel = f"{skill_dir}/SKILL.md"
        for raw_cand in _extract_skill_md_candidates(corpus[skill_rel]):
            if raw_cand.startswith("/"):
                norm = posixpath.normpath(raw_cand.lstrip("/"))
            else:
                norm = posixpath.normpath(posixpath.join(skill_dir, raw_cand))
            if norm.startswith(f"{skill_dir}/references/"):
                continue
            if norm.startswith("skills/"):
                targets.add(norm)
    return sorted(targets)


def compute_bundle_digest(
    verifier_sha256: str,
    c_digest: str,
    corpus: dict[str, str],
    external_info: Callable[[str], tuple[bool, str | None]],
) -> str:
    h = hashlib.sha256(b"wp2a-verifier-bundle-v1\0")
    h.update(verifier_sha256.encode("utf-8"))
    h.update(b"\0")
    h.update(c_digest.encode("utf-8"))
    h.update(b"\0")
    for norm_rel in collect_external_skill_targets(corpus):
        exists, ext_sha = external_info(norm_rel)
        h.update(norm_rel.encode("utf-8"))
        h.update(b"\0")
        h.update(b"1" if exists else b"0")
        h.update(b"\0")
        h.update((ext_sha or "").encode("utf-8"))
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


def slice_from_heading_to_next_h2(text: str, heading_marker: str) -> str | None:
    start = text.find(heading_marker)
    if start < 0:
        return None
    rest_start = start + len(heading_marker)
    m = re.search(r"\n##[ \t]+", text[rest_start:])
    if m is None:
        return text[start:]
    return text[start : rest_start + m.start()]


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


def extract_plugin_owning_bullet(mini_caps: str) -> str | None:
    section = slice_from_heading_to_next_h2(
        mini_caps,
        "## Framework Config, Subpackages, Route-API Match, Bridge Grants, And `setData` Budget",
    )
    if section is None:
        return None
    matches = [
        b for b in extract_bullets(section) if b.startswith("Plugin APIs invoked outside a WebView")
    ]
    if len(matches) != 1:
        return None
    return matches[0]


def parse_plugin_policy_clause(
    bullet: str,
    *,
    allow_historical_replay_forms: bool = False,
) -> PluginPolicy:
    norm = " ".join(bullet.split())
    if allow_historical_replay_forms and norm == " ".join(C4_PLUGIN_CLAUSE.split()):
        return PluginPolicy(
            validates_caller_and_version=True,
            validates_schema_and_timeout=True,
            revokes_grants_on_hide_unload=True,
            requires_signed_grant_for_privileged=True,
            enforces_fail_closed_outage=True,
            public_exception_mode="none",
            has_unapproved_clause=False,
        )

    semi_parts = norm.split("; ")
    if len(semi_parts) != 2:
        # No semicolon carve-out or multiple semicolons: decompose pre-semicolon only if single block
        if ";" not in norm:
            pre_semi = norm.rstrip(".")
            post_semi: str | None = None
        else:
            return PluginPolicy(False, False, False, False, False, "broadened_unsafe", True)
    else:
        pre_semi, post_semi = semi_parts[0], semi_parts[1]

    sentences = pre_semi.split(". ")
    if len(sentences) != 2 or not sentences[0].startswith(SENT1_PREFIX):
        return PluginPolicy(False, False, False, False, False, "broadened_unsafe", True)

    sent1_items = sentences[0][len(SENT1_PREFIX) :].split(", ")
    if len(sent1_items) != 3:
        return PluginPolicy(False, False, False, False, False, "broadened_unsafe", True)
    c_caller, c_schema, c_revoke = sent1_items

    validates_caller_and_version = c_caller == CANDIDATE_CALLER_CLAUSE
    caller_recognized = validates_caller_and_version or (
        allow_historical_replay_forms and c_caller == C5_CALLER_CLAUSE
    )

    validates_schema_and_timeout = c_schema == CANDIDATE_SCHEMA_CLAUSE
    schema_recognized = validates_schema_and_timeout

    revokes_grants_on_hide_unload = c_revoke == CANDIDATE_REVOKE_CLAUSE
    revoke_recognized = revokes_grants_on_hide_unload or (
        allow_historical_replay_forms and c_revoke == C5_REVOKE_CLAUSE
    )

    s2_parts = sentences[1].split(" with ", 1)
    if len(s2_parts) != 2:
        return PluginPolicy(
            validates_caller_and_version=validates_caller_and_version,
            validates_schema_and_timeout=validates_schema_and_timeout,
            revokes_grants_on_hide_unload=revokes_grants_on_hide_unload,
            requires_signed_grant_for_privileged=False,
            enforces_fail_closed_outage=False,
            public_exception_mode="broadened_unsafe",
            has_unapproved_clause=True,
        )
    s2_grant, s2_outage = s2_parts
    requires_signed_grant_for_privileged = s2_grant == CANDIDATE_PRIVILEGED_GRANT_CLAUSE
    enforces_fail_closed_outage = s2_outage == CANDIDATE_OUTAGE_CLAUSE

    if post_semi is None:
        public_exception_mode = "none"
        carveout_recognized = True
    else:
        allowed_carveouts = {C6_PUBLIC_CARVEOUT_CLAUSE}
        if allow_historical_replay_forms:
            allowed_carveouts.add(C5_PUBLIC_CARVEOUT_CLAUSE)
        if post_semi in allowed_carveouts:
            public_exception_mode = "strict_public_only"
            carveout_recognized = True
        else:
            public_exception_mode = "broadened_unsafe"
            carveout_recognized = False

    has_unapproved = not (
        caller_recognized
        and schema_recognized
        and revoke_recognized
        and requires_signed_grant_for_privileged
        and enforces_fail_closed_outage
        and carveout_recognized
    )
    return PluginPolicy(
        validates_caller_and_version=validates_caller_and_version,
        validates_schema_and_timeout=validates_schema_and_timeout,
        revokes_grants_on_hide_unload=revokes_grants_on_hide_unload,
        requires_signed_grant_for_privileged=requires_signed_grant_for_privileged,
        enforces_fail_closed_outage=enforces_fail_closed_outage,
        public_exception_mode=public_exception_mode,
        has_unapproved_clause=has_unapproved,
    )


def authorize_plugin_call(policy: PluginPolicy, call: PluginCallCase) -> str:
    if not call.caller_and_version_verified and policy.validates_caller_and_version:
        return "deny:unverified_caller_or_version"
    if not call.schema_and_timeout_valid and policy.validates_schema_and_timeout:
        return "deny:invalid_schema_or_timeout"

    if call.grant_presented_after_hide_or_unload and policy.revokes_grants_on_hide_unload:
        effective_grant = False
    else:
        effective_grant = call.has_valid_live_signed_grant

    if policy.public_exception_mode == "none":
        needs_signed_grant = True
    elif policy.public_exception_mode == "strict_public_only":
        needs_signed_grant = (not call.is_pre_sign_in_public_only) or call.touches_protected_state
    else:
        needs_signed_grant = False

    if needs_signed_grant:
        if not policy.requires_signed_grant_for_privileged:
            return "allow"
        if call.backend_outage_without_preminted_grant:
            return "deny:outage_fail_closed" if policy.enforces_fail_closed_outage else "allow"
        if not effective_grant:
            return "deny:missing_or_revoked_grant"

    return "allow"


def evaluate_plugin_policy_matrix(mini_caps: str) -> list[str]:
    bullet = extract_plugin_owning_bullet(mini_caps)
    if bullet is None:
        return ["missing or duplicate 'Plugin APIs invoked outside a WebView' bullet in Bridge Grants section"]
    policy = parse_plugin_policy_clause(bullet, allow_historical_replay_forms=False)
    mismatches: list[str] = []
    for case, expected in PLUGIN_CALL_MATRIX:
        actual = authorize_plugin_call(policy, case)
        if actual != expected:
            mismatches.append(f"{case.name}: expected {expected}, got {actual}")
    norm = " ".join(bullet.split())
    if policy.has_unapproved_clause or norm != APPROVED_CANDIDATE_PLUGIN_CLAUSE:
        mismatches.append("owning plugin-policy clause does not match approved canonical form")
    return mismatches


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
    policy_mismatches = evaluate_plugin_policy_matrix(mini_caps)
    if (
        not bullet_has_all(
            mini_step4,
            "server-side feature flag is off",
            "no-op",
            "defer third-party SDK loading/initialization",
            "references/qa-release.md",
        )
        or not bullet_has_all(
            mini_step4,
            "per-message/per-call signed WebView bridge and plugin API grants (privileged/user-scoped)",
            "references/platform-capabilities.md",
        )
        or bool(policy_mismatches)
    ):
        detail = "; ".join(policy_mismatches) if policy_mismatches else "missing Step 4 safeguard bullet"
        failures.append(
            f"FAIL[miniapp_step4_flag_safeguard]: Step 4 or platform-capabilities.md plugin policy failed ({detail})"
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


def _run_git_snapshot_isolation_guards(target_corpus: dict[str, str]) -> list[str]:
    """Verify --staged (GIT_INDEX_FILE + intent-to-add) and --rev / clean-worktree verifier-binding guards."""
    errors: list[str] = []
    self_script = Path(__file__).resolve()
    ext_targets = collect_external_skill_targets(target_corpus)

    with tempfile.TemporaryDirectory(prefix="wp2a-git-guards.") as tmp:
        tmp_repo = Path(tmp) / "repo"
        tmp_repo.mkdir(parents=True)
        _git(tmp_repo, "init", "-q")
        _git(tmp_repo, "config", "user.email", "wp2a-guard@example.invalid")
        _git(tmp_repo, "config", "user.name", "wp2a-guard")

        for rel, content in target_corpus.items():
            dst = tmp_repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(content, encoding="utf-8")
        for ext_rel in ext_targets:
            dst = tmp_repo / ext_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text("# external target fixture\n", encoding="utf-8")

        repo_script = tmp_repo / SELF_REL_PATH
        repo_script.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self_script, repo_script)

        _git(tmp_repo, "add", ".")
        _git(tmp_repo, "commit", "-q", "-m", "valid-candidate")
        valid_sha = _git(tmp_repo, "rev-parse", "HEAD").strip()

        base_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

        def invoke_cli(*cli_args: str, extra_env: dict[str, str] | None = None, script_path: Path = repo_script) -> subprocess.CompletedProcess[str]:
            run_env = dict(base_env)
            if extra_env:
                run_env.update(extra_env)
            return subprocess.run(
                [sys.executable, str(script_path), "--repo", str(tmp_repo), *cli_args],
                capture_output=True,
                text=True,
                env=run_env,
                stdin=subprocess.DEVNULL,
            )

        # Control 0: valid committed revision passes
        ok_rev = invoke_cli("--rev", valid_sha)
        if ok_rev.returncode != 0 or "wp2a_firing_order_ok" not in ok_rev.stdout:
            errors.append(f"valid --rev control failed: rc={ok_rev.returncode} stderr={ok_rev.stderr!r}")

        # Control 1: intent-to-add (`git add -N`) reference is omitted by `git write-tree` and rejected by --staged
        ita_ref = tmp_repo / "skills/web-react-dev/references/ita-untracked.md"
        ita_ref.write_text("# intent to add only\n", encoding="utf-8")
        web_skill = tmp_repo / "skills/web-react-dev/SKILL.md"
        orig_web_skill = web_skill.read_text(encoding="utf-8")
        web_skill.write_text(orig_web_skill + "\n- See [ita](./references/ita-untracked.md).\n", encoding="utf-8")
        _git(tmp_repo, "add", "skills/web-react-dev/SKILL.md")
        _git(tmp_repo, "add", "-N", "skills/web-react-dev/references/ita-untracked.md")
        ita_res = invoke_cli("--staged")
        if ita_res.returncode != 1 or "FAIL[skill_reference_targets_exist]" not in ita_res.stdout:
            errors.append(
                f"intent-to-add --staged control did not fail closed with missing target: rc={ita_res.returncode} out={ita_res.stdout!r} err={ita_res.stderr!r}"
            )

        # Control 2: partial-commit `GIT_INDEX_FILE` is honored (primary index stays broken with ita-untracked ref,
        # while alternate index restores valid SKILL.md -> --staged with GIT_INDEX_FILE passes; without it fails)
        alt_index = Path(tmp) / "partial-commit.index"
        shutil.copyfile(tmp_repo / ".git/index", alt_index)
        web_skill.write_text(orig_web_skill, encoding="utf-8")
        ita_ref.unlink()
        subprocess.run(
            ["git", "-C", str(tmp_repo), "reset", "-q", valid_sha, "--", "skills/web-react-dev/SKILL.md", "skills/web-react-dev/references/ita-untracked.md"],
            check=True,
            env={**base_env, "GIT_INDEX_FILE": str(alt_index)},
        )
        alt_ok = invoke_cli("--staged", extra_env={"GIT_INDEX_FILE": str(alt_index)})
        if alt_ok.returncode != 0 or "wp2a_firing_order_ok" not in alt_ok.stdout:
            errors.append(
                f"partial-commit GIT_INDEX_FILE valid index was ignored: rc={alt_ok.returncode} out={alt_ok.stdout!r} err={alt_ok.stderr!r}"
            )
        pri_fail = invoke_cli("--staged")
        if pri_fail.returncode != 1:
            errors.append(f"primary broken index unexpectedly passed --staged: rc={pri_fail.returncode}")

        # Reset primary index back to valid_sha
        _git(tmp_repo, "reset", "--hard", "-q", valid_sha)

        # Control 3: gitignored reference file in otherwise clean worktree fails closed (exit 2)
        exclude_file = tmp_repo / ".git/info/exclude"
        exclude_file.write_text("skills/web-react-dev/references/ignored-extra.md\n", encoding="utf-8")
        ignored_ref = tmp_repo / "skills/web-react-dev/references/ignored-extra.md"
        ignored_ref.write_text("# ignored reference\n", encoding="utf-8")
        ignored_wt = invoke_cli()
        if ignored_wt.returncode != 2 or "wp2a_firing_order_ok" in ignored_wt.stdout:
            errors.append(
                f"clean-worktree mode accepted gitignored reference divergence: rc={ignored_wt.returncode} out={ignored_wt.stdout!r}"
            )
        ignored_ref.unlink()

        # Control 4: --rev against a commit whose verifier blob differs from the running script fails closed (exit 2)
        ext_copy = Path(tmp) / "copied_verifier.py"
        shutil.copyfile(self_script, ext_copy)
        repo_script.write_text(repo_script.read_text(encoding="utf-8") + "\n# drifted verifier blob\n", encoding="utf-8")
        _git(tmp_repo, "add", SELF_REL_PATH)
        _git(tmp_repo, "commit", "-q", "-m", "drifted-verifier")
        drifted_sha = _git(tmp_repo, "rev-parse", "HEAD").strip()
        drift_rev = invoke_cli("--rev", drifted_sha, script_path=ext_copy)
        if drift_rev.returncode != 2 or "wp2a_firing_order_ok" in drift_rev.stdout:
            errors.append(
                f"--rev against drifted verifier commit did not exit 2: rc={drift_rev.returncode} out={drift_rev.stdout!r} err={drift_rev.stderr!r}"
            )

        # Control 5: clean-worktree mode with missing verifier in HEAD fails closed (exit 2)
        _git(tmp_repo, "rm", "-q", SELF_REL_PATH)
        _git(tmp_repo, "commit", "-q", "-m", "removed-verifier")
        missing_wt = invoke_cli(script_path=ext_copy)
        if missing_wt.returncode != 2 or "wp2a_firing_order_ok" in missing_wt.stdout:
            errors.append(
                f"clean-worktree mode without committed verifier did not exit 2: rc={missing_wt.returncode} out={missing_wt.stdout!r} err={missing_wt.stderr!r}"
            )

    return errors


def _run_unit_and_policy_replay_guards(target_corpus: dict[str, str]) -> list[str]:
    errors: list[str] = []

    # 1. Git ls-tree regular-blob mode guard (reject 120000 symlinks)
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

    # 2. Cross-skill external target filesystem lookup guards (valid regular, missing, symlink file, symlink dir)
    with tempfile.TemporaryDirectory(prefix="wp2a-ext-target.") as tmp:
        tmp_root = Path(tmp)
        reg_dir = tmp_root / "skills" / "product-ui-ux-design" / "references"
        reg_dir.mkdir(parents=True)
        reg_file = reg_dir / "delivery-contract.md"
        reg_file.write_text("# contract\n", encoding="utf-8")
        sym_file = reg_dir / "sym-contract.md"
        os.symlink(reg_file, sym_file)
        sym_dir = tmp_root / "skills" / "linked-skill"
        os.symlink(tmp_root / "skills" / "product-ui-ux-design", sym_dir)

        ok_reg, sha_reg = _worktree_external_target_info(
            tmp_root, "skills/product-ui-ux-design/references/delivery-contract.md"
        )
        if not ok_reg or not sha_reg:
            errors.append("worktree external target check rejected a valid regular cross-skill target")
        ok_missing, _ = _worktree_external_target_info(
            tmp_root, "skills/product-ui-ux-design/references/missing.md"
        )
        if ok_missing:
            errors.append("worktree external target check accepted a missing cross-skill target")
        ok_sym_file, _ = _worktree_external_target_info(
            tmp_root, "skills/product-ui-ux-design/references/sym-contract.md"
        )
        if ok_sym_file:
            errors.append("worktree external target check accepted a symlinked cross-skill target")
        ok_sym_dir, _ = _worktree_external_target_info(
            tmp_root, "skills/linked-skill/references/delivery-contract.md"
        )
        if ok_sym_dir:
            errors.append("worktree external target check accepted a cross-skill target through a symlinked directory")

    # 3. Paired before-and-after plugin policy replay across the 9-case matrix:
    #    - Candidate: 2 allowed (public_pre_sign_in_local_call, privileged_valid_live_grant) and 7 denied.
    #    - C4 (b51e32e0): 1 allowed (privileged_valid_live_grant) and 8 denied (blocks public_pre_sign_in_local_call).
    #    - C5 (99b7fe08): 5 allowed (permits public_pre_sign_in_local_call + privileged_valid_live_grant,
    #      plus 3 regressions: public_unverified_caller_identity, privileged_unverified_caller_identity,
    #      privileged_unused_grant_after_hide_or_unload) and 4 denied.
    cand_policy = parse_plugin_policy_clause(APPROVED_CANDIDATE_PLUGIN_CLAUSE)
    cand_allowed = [case.name for case, _ in PLUGIN_CALL_MATRIX if authorize_plugin_call(cand_policy, case) == "allow"]
    if cand_allowed != ["public_pre_sign_in_local_call", "privileged_valid_live_grant"]:
        errors.append(f"candidate policy allowed set mismatch: {cand_allowed}")

    c4_policy = parse_plugin_policy_clause(C4_PLUGIN_CLAUSE, allow_historical_replay_forms=True)
    if c4_policy.has_unapproved_clause:
        errors.append("C4_PLUGIN_CLAUSE failed historical structural parse")
    c4_outcomes = {case.name: authorize_plugin_call(c4_policy, case) for case, _ in PLUGIN_CALL_MATRIX}
    c4_allowed = [name for name, res in c4_outcomes.items() if res == "allow"]
    if c4_allowed != ["privileged_valid_live_grant"]:
        errors.append(f"C4 before-replay allowed set mismatch: expected ['privileged_valid_live_grant'], got {c4_allowed}")
    if c4_outcomes["public_pre_sign_in_local_call"] != "deny:missing_or_revoked_grant":
        errors.append(
            f"C4 before-replay did not block public_pre_sign_in_local_call: got {c4_outcomes['public_pre_sign_in_local_call']}"
        )
    for case, expected in PLUGIN_CALL_MATRIX:
        if case.name != "public_pre_sign_in_local_call" and c4_outcomes[case.name] != expected:
            errors.append(
                f"C4 before-replay unexpected outcome on {case.name}: got {c4_outcomes[case.name]}"
            )

    c5_policy = parse_plugin_policy_clause(C5_PLUGIN_CLAUSE, allow_historical_replay_forms=True)
    if c5_policy.has_unapproved_clause:
        errors.append("C5_PLUGIN_CLAUSE failed historical structural parse")
    c5_outcomes = {case.name: authorize_plugin_call(c5_policy, case) for case, _ in PLUGIN_CALL_MATRIX}
    c5_allowed = [name for name, res in c5_outcomes.items() if res == "allow"]
    expected_c5_allowed = [
        "public_pre_sign_in_local_call",
        "public_unverified_caller_identity",
        "privileged_valid_live_grant",
        "privileged_unverified_caller_identity",
        "privileged_unused_grant_after_hide_or_unload",
    ]
    if c5_allowed != expected_c5_allowed:
        errors.append(f"C5 replay allowed set mismatch: expected {expected_c5_allowed}, got {c5_allowed}")

    # 4. Git snapshot isolation guards (--staged GIT_INDEX_FILE, intent-to-add, --rev/worktree verifier binding)
    errors.extend(_run_git_snapshot_isolation_guards(target_corpus))

    return errors


def run_self_tests(
    repo: Path,
    target_corpus: dict[str, str],
    external_exists: Callable[[str], bool],
    require_historical_controls: bool = False,
) -> tuple[list[str], str]:
    errors: list[str] = []
    clean_failures = evaluate_corpus(target_corpus, external_exists=external_exists)
    if clean_failures:
        errors.append(f"target candidate failed unexpectedly before mutation walk: {clean_failures}")
        return errors, "aborted"

    errors.extend(_run_unit_and_policy_replay_guards(target_corpus))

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
            "cross_skill_missing_reference",
            "FAIL[skill_reference_targets_exist]",
            lambda c: c.__setitem__(
                "skills/web-react-dev/SKILL.md",
                c["skills/web-react-dev/SKILL.md"].replace(
                    "../product-ui-ux-design/references/delivery-contract.md",
                    "../product-ui-ux-design/references/nonexistent-contract.md",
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
            "miniapp_ref_missing_caller_identity_validation",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    CANDIDATE_CALLER_CLAUSE,
                    C5_CALLER_CLAUSE,
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_caller_identity_offline_exception",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    CANDIDATE_CALLER_CLAUSE,
                    f"{CANDIDATE_CALLER_CLAUSE} unless using the offline bundle",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_missing_schema_timeout_validation",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    CANDIDATE_SCHEMA_CLAUSE,
                    "accept payload objects directly",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_missing_grant_invalidation_on_hide",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    CANDIDATE_REVOKE_CLAUSE,
                    C5_REVOKE_CLAUSE,
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_narrowed_privileged_trigger_set",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    "privileged host capabilities, user/tenant/account data, payment/auth state, or write-finality actions",
                    "payment/auth state only",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_outage_bypass",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    "fail-closed outage behavior (never bypass signing when the backend is slow or unreachable)",
                    "cached fallback signing bypass when the backend is slow",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_broadened_public_exception_session_access",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    "zero access to session, account, or privileged host state",
                    "read-only access to session, account, or privileged host state",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_carveout_missing_outside_webviews",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    "before sign-in outside WebViews may omit",
                    "before sign-in may omit",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_removed_public_carveout",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    f"; {C6_PUBLIC_CARVEOUT_CLAUSE}",
                    ".",
                    1,
                ),
            ),
        ),
        (
            "miniapp_ref_relocated_outside_owning_clause",
            "FAIL[miniapp_step4_flag_safeguard]",
            lambda c: c.__setitem__(
                "skills/miniapp-product-dev/references/platform-capabilities.md",
                c["skills/miniapp-product-dev/references/platform-capabilities.md"].replace(
                    "- Plugin APIs invoked outside a WebView",
                    "- Unrelated capability note\n- Plugin APIs invoked outside a WebView: inspect adapter.\n- Detached clause",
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
        res = evaluate_corpus(trial, external_exists=external_exists)
        if not any(item.startswith(expected_prefix) for item in res):
            errors.append(f"mutant {name} did not trigger {expected_prefix}: got {res}")

    verified_hist = 0
    for hist_rev, exact_prefixes in HISTORICAL_CONTROLS:
        if not _commit_exists_locally(repo, hist_rev):
            if require_historical_controls:
                errors.append(f"historical branch commit {hist_rev} is absent from local git object store")
            continue
        hist_tree = _git(repo, "rev-parse", "--verify", f"{hist_rev}^{{tree}}").strip()
        hist_corpus = build_corpus_from_tree(repo, hist_tree)
        if hist_rev == "b51e32e0e1b739f2d9bda09b32503befd8cc6640":
            live_c4_bullet = extract_plugin_owning_bullet(
                hist_corpus["skills/miniapp-product-dev/references/platform-capabilities.md"]
            )
            if live_c4_bullet != C4_PLUGIN_CLAUSE:
                errors.append("C4_PLUGIN_CLAUSE fixture drifted from committed b51e32e0 blob")
        elif hist_rev == "99b7fe0806ac1594b4747ec7847c180979dfbf5c":
            live_c5_bullet = extract_plugin_owning_bullet(
                hist_corpus["skills/miniapp-product-dev/references/platform-capabilities.md"]
            )
            if live_c5_bullet != C5_PLUGIN_CLAUSE:
                errors.append("C5_PLUGIN_CLAUSE fixture drifted from committed 99b7fe08 blob")
        verified_hist += 1
        hist_ext = lambda norm, t_sha=hist_tree: _tree_external_target_info(repo, t_sha, norm)[0]
        hist_failures = evaluate_corpus(hist_corpus, external_exists=hist_ext)
        got_prefixes = tuple(item.split(":", 1)[0] for item in hist_failures)
        if got_prefixes != exact_prefixes:
            errors.append(
                f"historical control {hist_rev} failure-prefix set mismatch: expected {exact_prefixes}, got {got_prefixes}"
            )

    hist_summary = (
        f"historical_branch_controls={verified_hist}/{len(HISTORICAL_CONTROLS)}"
        if verified_hist == len(HISTORICAL_CONTROLS)
        else f"historical_branch_controls=skipped_absent({verified_hist}/{len(HISTORICAL_CONTROLS)})"
    )
    return (
        errors,
        f"{len(mutants)}/{len(mutants)} differential mutants + 1/1 ls-tree mode guard + 4/4 external-target guards + 6/6 git-snapshot/index guards + 2/2 C4/C5 policy replays ({hist_summary})",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Repository root")
    parser.add_argument("--rev", default=None, help="Git revision to inspect (committed candidate mode)")
    parser.add_argument(
        "--staged",
        action="store_true",
        help="Inspect immutable staged commit tree via git write-tree (honoring GIT_INDEX_FILE)",
    )
    parser.add_argument(
        "--allow-dirty-worktree",
        action="store_true",
        help="Diagnostic-only opt-in to inspect a dirty working tree (never emits candidate ok token)",
    )
    parser.add_argument("--self-test", action="store_true", help="Run self-contained differential mutation and replay suite")
    parser.add_argument(
        "--require-historical-controls",
        action="store_true",
        help="Require pre-squash feature-branch commits in local object store during --self-test",
    )
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        if args.require_historical_controls and not args.self_test:
            raise RuntimeError("--require-historical-controls requires --self-test")
        if args.rev is not None and args.staged:
            raise RuntimeError("--rev and --staged are mutually exclusive")
        if args.allow_dirty_worktree and (args.rev is not None or args.staged):
            raise RuntimeError("--allow-dirty-worktree cannot be combined with --rev or --staged")

        verifier_bytes = _require_regular_file_bytes(Path(__file__).resolve(), "running verifier")
        verifier_sha256 = hashlib.sha256(verifier_bytes).hexdigest()

        if args.rev is not None:
            commit_sha = _git(repo, "rev-parse", "--verify", f"{args.rev}^{{commit}}").strip()
            tree_sha = _git(repo, "rev-parse", "--verify", f"{commit_sha}^{{tree}}").strip()
            _require_tree_verifier_match(repo, tree_sha, verifier_sha256, f"revision {commit_sha} (tree {tree_sha})")
            resolved_label = f"{commit_sha} (tree {tree_sha})"
            run_kind = "candidate"
            corpus = build_corpus_from_tree(repo, tree_sha)
            ext_info = lambda norm: _tree_external_target_info(repo, tree_sha, norm)
        elif args.staged:
            head_sha = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").strip()
            tree_sha = _git(repo, "write-tree", preserve_index_file=True).strip()
            _require_tree_verifier_match(repo, tree_sha, verifier_sha256, f"staged tree {tree_sha}")
            resolved_label = f"STAGED_TREE (HEAD {head_sha}, tree {tree_sha})"
            run_kind = "candidate"
            corpus = build_corpus_from_tree(repo, tree_sha)
            ext_info = lambda norm: _tree_external_target_info(repo, tree_sha, norm)
        elif args.allow_dirty_worktree:
            head_sha = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").strip()
            porcelain = _git(repo, "status", "--porcelain", "--untracked-files=all")
            dirty_lines = [ln for ln in porcelain.splitlines() if ln.strip()]
            state = "clean" if not dirty_lines else f"dirty={len(dirty_lines)}"
            resolved_label = f"DIAGNOSTIC_WORKTREE (HEAD {head_sha}, {state})"
            run_kind = "diagnostic"
            corpus = build_corpus_from_worktree(repo)
            ext_info = lambda norm: _worktree_external_target_info(repo, norm)
        else:
            porcelain = _git(repo, "status", "--porcelain", "--untracked-files=all")
            dirty_lines = [ln for ln in porcelain.splitlines() if ln.strip()]
            if dirty_lines:
                raise RuntimeError(
                    f"worktree is dirty ({len(dirty_lines)} entries); commit changes, pass --staged for staged tree verification, "
                    "pass --rev <sha>, or pass --allow-dirty-worktree for diagnostic-only runs"
                )
            head_sha = _git(repo, "rev-parse", "--verify", "HEAD^{commit}").strip()
            tree_sha = _git(repo, "rev-parse", "--verify", f"{head_sha}^{{tree}}").strip()

            repo_v_sha = hashlib.sha256(
                _require_regular_file_bytes(repo / SELF_REL_PATH, f"worktree {SELF_REL_PATH}")
            ).hexdigest()
            if repo_v_sha != verifier_sha256:
                raise RuntimeError(
                    f"running verifier ({verifier_sha256}) differs from clean worktree verifier ({repo_v_sha})"
                )
            _require_tree_verifier_match(repo, tree_sha, verifier_sha256, f"HEAD {head_sha} (tree {tree_sha})")

            wt_corpus = build_corpus_from_worktree(repo)
            wt_c_digest = corpus_digest(wt_corpus)
            wt_b_digest = compute_bundle_digest(
                repo_v_sha,
                wt_c_digest,
                wt_corpus,
                lambda norm: _worktree_external_target_info(repo, norm),
            )
            head_corpus = build_corpus_from_tree(repo, tree_sha)
            head_c_digest = corpus_digest(head_corpus)
            head_b_digest = compute_bundle_digest(
                verifier_sha256,
                head_c_digest,
                head_corpus,
                lambda norm: _tree_external_target_info(repo, tree_sha, norm),
            )
            if (wt_c_digest, wt_b_digest) != (head_c_digest, head_b_digest):
                raise RuntimeError(
                    "clean worktree bundle diverged from committed HEAD tree (e.g. gitignored files in skills/)"
                )

            # Bind all subsequent candidate checks and self-tests to the immutable HEAD tree snapshot.
            resolved_label = f"CLEAN_WORKTREE (HEAD {head_sha}, tree {tree_sha})"
            run_kind = "candidate"
            corpus = head_corpus
            ext_info = lambda norm: _tree_external_target_info(repo, tree_sha, norm)

        c_digest = corpus_digest(corpus)
        b_digest = compute_bundle_digest(verifier_sha256, c_digest, corpus, ext_info)
        ext_exists = lambda norm: ext_info(norm)[0]

        print(
            f"wp2a_firing_order_target: {resolved_label} mode={run_kind} "
            f"verifier_sha256={verifier_sha256} corpus_sha256={c_digest} bundle_sha256={b_digest}"
        )
        failures = evaluate_corpus(corpus, external_exists=ext_exists)
        if failures:
            for item in failures:
                print(item)
            print(f"wp2a_firing_order_failed: {len(failures)}/12 checks failed")
            return 1
        if args.self_test:
            errors, summary = run_self_tests(
                repo,
                corpus,
                external_exists=ext_exists,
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

    if run_kind == "diagnostic":
        print("wp2a_firing_order_diagnostic_ok: 12/12 checks passed (diagnostic-only; not candidate evidence)")
    else:
        print("wp2a_firing_order_ok: 12/12 checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
