#!/usr/bin/env python3
"""Freeze one review packet and run the bounded provider fallback state machine."""

from __future__ import annotations

# The parts listed in CONTROLLER_PARTS run in this module's globals and use these imports,
# so a linter reports some of them as unused when they are not.
import argparse
import errno
import hashlib
import json
import math
import os
import re
from pathlib import Path, PurePosixPath
import signal
import stat
import subprocess
import sys
import tempfile
import time
from types import ModuleType
from typing import Any
import unicodedata


MAX_PACKET_BYTES = 200_000
# Codex's default project_doc_max_bytes: the size a host already loads.
REPOSITORY_CONTRACT_MAX_BYTES = 32_768
REPOSITORY_CONTRACT_FRAMING_RESERVE = 1_024
REPOSITORY_CONTRACT_NAMES = (
    ("AGENTS.override.md", "AGENTS.md"),
    ("CLAUDE.md",),
    (".claude/CLAUDE.md",),
)
REPOSITORY_CONTRACT_SOURCES_NOT_READ = (
    "CLAUDE.local.md and untracked files",
    "@path imports",
    ".claude/rules",
    "host-configured fallback filenames",
)
MAX_PLAN_BYTES = 32_000
MAX_PROFILE_BYTES = 40_000
MAX_RESULT_BYTES = 1_000_000
MAX_BOUND_SOURCE_FILE_BYTES = 1_048_576
MAX_SELECTED_SKILL_PACKAGE_BYTES = 8_388_608
MAX_CONTROLLER_RUNTIME_BYTES = 8_388_608
CONTROLLER_HEADROOM_SECONDS = 10
MAX_CHALLENGE_BUDGET = 4


class GateError(RuntimeError):
    def __init__(self, reason: str, reason_code: str = "invalid_input") -> None:
        super().__init__(reason)
        self.reason = reason
        self.reason_code = reason_code


class CompletionFindingsError(GateError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason, "completion_checkpoint_invalid")


class GateArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise GateError(message)

    def parse_known_args(self, *parse_args: Any, **parse_kwargs: Any) -> Any:  # type: ignore[override]
        """Resolve the mode-dependent challenge index at the parser boundary.

        Overriding the lower entry point, not ``parse_args``: argparse's
        ``parse_args`` delegates to ``parse_known_args``, so hooking the latter
        covers both and leaves no caller able to observe the unresolved value.
        Doing it here rather than in ``main`` keeps one invariant for every
        caller — what comes out of the parser always carries an int.
        """

        namespace, remaining = super().parse_known_args(*parse_args, **parse_kwargs)
        namespace.challenge_index = resolve_challenge_index(namespace)
        return namespace, remaining


# ``--cwd`` is the one repository identity for base-mode review. Git otherwise
# lets ambient variables replace its refs, objects, index, or worktree despite
# every command also supplying ``-C``. Diff-specific hooks are excluded too:
# review packet construction must never execute an ambient helper.
_GIT_ENV: ModuleType | None = None
# reviewer_identity.py: the one table of reviewer model families, shared with
# the diff-first runner.
_IDENTITY: ModuleType | None = None
# review_receipt.py: the worktree receipt, written by both review runners under
# one lock; hooks/remind-review-covers-head.sh reads it.
_RECEIPT: ModuleType | None = None
# review_diff_clients.py: the client adapters both runners share; the packet
# controller drives Codex through its adapter with packet input.
_CLIENTS: ModuleType | None = None
# concern_excerpt.py: the concern evidence a malformed reply carries.
_CONCERNS: ModuleType | None = None


def _load_helper(filename: str, module_name: str, required: tuple[str, ...]) -> ModuleType:
    """Load a helper next to this file by path, never via sys.path, and write no bytecode.

    A missing, oversized or broken helper is a ``local_tool_failure`` gate
    failure, never a crash.
    """
    path = Path(__file__).resolve().parent / filename
    source = read_bounded_regular_file(
        path,
        label=path.name,
        maximum=MAX_BOUND_SOURCE_FILE_BYTES,
        regular_error=f"{path.name} next to {Path(__file__).name} must be a regular file; "
        "reinstall the code-review skill so all its files are present",
        oversized_error=f"{path.name} exceeds {MAX_BOUND_SOURCE_FILE_BYTES} bytes",
        reason_code="local_tool_failure",
    )
    try:
        module = ModuleType(module_name)
        module.__file__ = str(path)
        exec(compile(source, str(path), "exec", dont_inherit=True), module.__dict__)
        for name in required:
            if not callable(getattr(module, name, None)):
                raise ImportError(f"{path.name} does not define {name}")
    except Exception as exc:  # a broken helper is a gate failure, never a crash
        raise GateError(
            f"cannot load {path.name} next to {Path(__file__).name}: {exc}; "
            "reinstall the code-review skill so all its files are present",
            "local_tool_failure",
        ) from exc
    return module


def load_git_env() -> ModuleType:
    """Load git_env.py by path, never via sys.path, and write no bytecode.

    ``main()`` calls this first, so a partial install fails the gate as a
    structured ``local_tool_failure``. Several callers of ``git_environment()``
    degrade on ``GateError`` instead of failing, so the first load must not
    happen inside them.
    """
    global _GIT_ENV
    if _GIT_ENV is None:
        _GIT_ENV = _load_helper("git_env.py", "ccl_git_env", ("scrub_git_env",))
    return _GIT_ENV


def load_reviewer_identity() -> ModuleType:
    """Load reviewer_identity.py by path; ``main()`` loads it right after git_env.py."""
    global _IDENTITY
    if _IDENTITY is None:
        _IDENTITY = _load_helper(
            "reviewer_identity.py",
            "ccl_reviewer_identity",
            ("family", "reviewer_family", "packet_word", "claude_env_family"),
        )
    return _IDENTITY


def load_review_receipt() -> ModuleType:
    """Load review_receipt.py by path; ``main()`` loads it right after reviewer_identity.py."""
    global _RECEIPT
    if _RECEIPT is None:
        _RECEIPT = _load_helper("review_receipt.py", "ccl_review_receipt", ("update", "read", "ReceiptLocked"))
    return _RECEIPT


def load_review_clients() -> ModuleType:
    """Load review_diff_clients.py by path; ``main()`` loads it after review_receipt.py."""
    global _CLIENTS
    if _CLIENTS is None:
        _CLIENTS = _load_helper(
            "review_diff_clients.py",
            "ccl_review_diff_clients",
            ("run_failure", "run_child", "codex_binary", "claude_binary", "probe_parser", "Packet", "Context",
             "shielded", "interrupt"),
        )
        # The Claude adapter audits its stream with parse_probe_result.py, which
        # it loads when a turn starts; a partial install fails here instead.
        _load_helper("parse_probe_result.py", "ccl_parse_probe_result_check",
                     ("init_surface_state", "invoked_tool_names", "loads_strict"))
    return _CLIENTS


def load_concern_excerpt() -> ModuleType:
    """Load concern_excerpt.py by path; ``main()`` loads it after review_diff_clients.py."""
    global _CONCERNS
    if _CONCERNS is None:
        _CONCERNS = _load_helper(
            "concern_excerpt.py", "ccl_concern_excerpt", ("concern_fields", "bounded_reason_detail")
        )
    return _CONCERNS


def git_environment() -> dict[str, str]:
    return load_git_env().scrub_git_env(isolate_config=True)


def git_command(repo: Path, args: list[str]) -> list[str]:
    """Build a Git command with deterministic non-executable config."""

    return [
        "git",
        "--no-pager",
        "-c",
        "core.fsmonitor=false",
        "-c",
        f"core.attributesFile={os.devnull}",
        "-C",
        str(repo),
        *args,
    ]


def git_output(
    repo: Path,
    args: list[str],
    ok_codes: set[int] | None = None,
    *,
    deadline: float,
) -> bytes:
    result = run(
        git_command(repo, args),
        timeout_seconds=remaining_preflight_seconds(deadline),
        environment=git_environment(),
    )
    accepted = ok_codes or {0}
    if result.returncode not in accepted:
        detail = result.stderr.decode("utf-8", "replace").strip().splitlines()
        suffix = f": {detail[0][:200]}" if detail else ""
        raise GateError(f"git {' '.join(args[:2])} failed{suffix}")
    return result.stdout


def validate_paths(paths: list[str]) -> list[str]:
    validated: list[str] = []
    for value in paths:
        path = PurePosixPath(value)
        if not value or path.is_absolute() or ".." in path.parts:
            raise GateError(f"invalid review path: {value}")
        validated.append(value)
    return validated


def read_bounded_regular_file(
    path_value: str | Path,
    *,
    label: str,
    maximum: int,
    regular_error: str,
    oversized_error: str,
    reason_code: str = "invalid_input",
    root: Path | None = None,
    metadata_out: list[os.stat_result] | None = None,
) -> bytes:
    """Read one pathname once, without following links or trusting its size.

    Path predicates followed by ``Path.read_bytes()`` leave a check/use window in
    which the pathname can be replaced with a symlink.  Open first with
    ``O_NOFOLLOW`` and make every type/link/size decision from that descriptor.
    The read itself is capped at ``maximum + 1`` so a file that grows after
    ``fstat`` cannot turn the gate into an unbounded reader.
    """

    if (
        not hasattr(os, "O_NOFOLLOW")
        or not hasattr(os, "O_NONBLOCK")
        or (root is not None and not hasattr(os, "O_DIRECTORY"))
    ):
        raise GateError(
            f"this platform cannot safely open {label} without following links or blocking on special files",
            reason_code,
        )
    file_flags = (
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK
        | getattr(os, "O_CLOEXEC", 0)
    )
    directory_flags = (
        os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0)
        | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0)
    )
    source = Path(path_value)
    relative_parts: tuple[str, ...] | None = None
    directory_fds: list[int] = []
    fd = -1
    try:
        if root is None:
            fd = os.open(source, file_flags)
        else:
            relative = PurePosixPath(str(path_value))
            if (
                relative.is_absolute()
                or not relative.parts
                or ".." in relative.parts
                or "." in relative.parts
            ):
                raise GateError(regular_error, reason_code)
            relative_parts = relative.parts
            directory_fds.append(os.open(root, directory_flags))
            for component in relative_parts[:-1]:
                directory_fds.append(
                    os.open(component, directory_flags, dir_fd=directory_fds[-1])
                )
            fd = os.open(relative_parts[-1], file_flags, dir_fd=directory_fds[-1])
    except (GateError, OSError) as exc:
        # The cleanup below runs only once a file is open; a walk that fails
        # part-way must release the directories it already holds.
        for directory_fd in reversed(directory_fds):
            try:
                os.close(directory_fd)
            except OSError:
                pass
        if isinstance(exc, GateError):
            raise
        raise GateError(f"cannot read {label}: {exc}", reason_code) from exc

    try:
        metadata = os.fstat(fd)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise GateError(regular_error, reason_code)
        if metadata.st_size > maximum:
            raise GateError(oversized_error, reason_code)

        chunks: list[bytes] = []
        remaining = maximum + 1
        while remaining > 0:
            chunk = os.read(fd, min(65_536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)

        final_metadata = os.fstat(fd)
        if (
            not stat.S_ISREG(final_metadata.st_mode)
            or final_metadata.st_nlink != 1
            or final_metadata.st_size != metadata.st_size
            or final_metadata.st_mtime_ns != metadata.st_mtime_ns
            or final_metadata.st_ctime_ns != metadata.st_ctime_ns
        ):
            raise GateError(
                f"{label} changed while it was being read",
                reason_code,
            )

        try:
            if root is None:
                current_metadata = source.lstat()
            else:
                assert relative_parts is not None
                verification_fds = [os.open(root, directory_flags)]
                try:
                    for component in relative_parts[:-1]:
                        verification_fds.append(
                            os.open(
                                component,
                                directory_flags,
                                dir_fd=verification_fds[-1],
                            )
                        )
                    current_metadata = os.stat(
                        relative_parts[-1],
                        dir_fd=verification_fds[-1],
                        follow_symlinks=False,
                    )
                finally:
                    for verification_fd in reversed(verification_fds):
                        try:
                            os.close(verification_fd)
                        except OSError:
                            pass
        except OSError as exc:
            raise GateError(
                f"{label} changed while it was being read", reason_code
            ) from exc
        if (
            not stat.S_ISREG(current_metadata.st_mode)
            or current_metadata.st_nlink != 1
            or current_metadata.st_dev != metadata.st_dev
            or current_metadata.st_ino != metadata.st_ino
            or current_metadata.st_mode != final_metadata.st_mode
            or current_metadata.st_size != final_metadata.st_size
            or current_metadata.st_mtime_ns != final_metadata.st_mtime_ns
            or current_metadata.st_ctime_ns != final_metadata.st_ctime_ns
        ):
            raise GateError(
                f"{label} changed while it was being read",
                reason_code,
            )
        if metadata_out is not None:
            metadata_out.append(metadata)
    except OSError as exc:
        raise GateError(f"cannot read {label}: {exc}", reason_code) from exc
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        for directory_fd in reversed(directory_fds):
            try:
                os.close(directory_fd)
            except OSError:
                pass

    encoded = b"".join(chunks)
    if len(encoded) > maximum:
        raise GateError(oversized_error, reason_code)
    return encoded


# Parts of this controller kept in sibling files, so each concern can be read
# and reviewed on its own (specs/wp4b-script-modularization/plan.md).
# A part runs in this module's namespace: its functions resolve GateError,
# git_output and the other helpers here, and names from other parts, at call
# time, as they did when the code lived in this file, and replacing a helper on
# this module reaches the moved code too. Parts load by path next to this file,
# never through sys.path, are read once from a regular file, and write no
# bytecode. What main() needs to report a part failure (GateError, emit,
# load_git_env, load_reviewer_identity, read_bounded_regular_file) stays in this file.
CONTROLLER_PARTS: dict[str, tuple[str, ...]] = {
    "review_gate_egress.py": (
        "EGRESS_SECRET_PATTERNS",
        "_SECRET_ASSIGNMENT",
        "_SECRET_ASSIGNMENT_PLACEHOLDER_PREFIXES",
        "_SECRET_ASSIGNMENT_PLACEHOLDERS",
        "scan_egress_secrets",
    ),
    "review_gate_packet.py": (
        "decode_git_c_path",
        "candidate_paths_from_packet",
        "_validate_untracked_path_text",
        "render_untracked_file",
        "untracked_packet",
        "base_derived_candidate",
        "repository_contract_section",
        "freeze_packet",
        "verify_packet",
    ),
    "review_gate_clients.py": (
        "SUPPORTED_CLIENTS",
        "PACKET_CLIENTS",
        "ACP_CLIENTS",
        "PROSE_CLIENTS",
        "WRAPPERS_WITHOUT_MODEL",
        "CANDIDATE_LOCAL_CODES",
        "CONTROLLER_OWNED_FIELDS",
        "MAX_CONCERN_ID_LENGTH",
        "ALPHANUMERIC_UNICODE_CATEGORIES",
        "NON_TEXT_UNICODE_CATEGORIES",
        "normalize_family",
        "default_client_family",
        "client_order",
        "decode_wrapper",
        "normalize_concern_results",
        "record_attempt",
        "record_skip",
        "PACKET_PROMPT_LIMIT",
        "PACKET_CHALLENGE_CHECKS",
        "PACKET_READING",
        "_PACKET_FINDINGS_SCHEMA",
        "PACKET_SCHEMA",
        "CODEX_KEPT_DIAGNOSTIC",
        "CODEX_UNKEPT_DIAGNOSTIC",
        "PACKET_EXIT_INTERRUPTS",
        "packet_payload",
        "packet_prompt",
        "packet_invalid",
        "packet_contract",
        "codex_keep_streams",
        "packet_concerns",
        "codex_judge",
        "CLAUDE_UNKEPT_DIAGNOSTIC",
        "CLAUDE_LENS",
        "claude_judge",
        "OPENCODE_UNKEPT_DIAGNOSTIC",
        "OPENCODE_FINDING_LIKE",
        "_PUNCT",
        "OPENCODE_CLEAN_ASSERTION",
        "OPENCODE_STOPS",
        "OPENCODE_CLEAN_MAX",
        "OPENCODE_SCAN_LINES",
        "OPENCODE_SCAN_WIDTH",
        "OPENCODE_SCAN_MAX",
        "_clipped",
        "opencode_scanned",
        "opencode_unclear",
        "opencode_unclear_fields",
        "opencode_concerns",
        "opencode_unfenced",
        "opencode_judge",
        "prose_answer",
        "KIMI_UNKEPT_DIAGNOSTIC",
        "KIMI_STOPS",
        "kimi_judge",
        "DSH_UNKEPT_DIAGNOSTIC",
        "DSH_STOPS",
        "dsh_judge",
        "ACP_UNKEPT_DIAGNOSTIC",
        "ACP_STOPS",
        "acp_judge",
        "harness_scope_refusal",
        "packet_attempt",
    ),
    "review_gate_process.py": (
        "signal_reviewer_process_group",
        "run",
        "remaining_gate_seconds",
        "invocation_timeout_seconds",
        "invocation_count_for_mode",
        "reviewer_lane_timeout_seconds",
        "remaining_preflight_seconds",
        "apply_gate_timeout",
        "emit_with_gate_deadline",
    ),
    "review_gate_plan.py": (
        "_bounded_text",
        "_load_review_plan",
        "_default_review_plan",
        "_canonical_digest",
        "_review_scope_digest",
        "_canonical_review_scope",
        "_unique_json_object",
        "_load_prior_review_result",
        "_stable_binding_matches",
        "_validate_chain_succession",
        "validate_completion_checkpoint",
        "validate_finding_dispositions",
        "resolve_challenge_index",
    ),
    "review_gate_result.py": (
        "self_review_gate",
        "local_review_anchor",
        "stable_review_anchor",
        "open_directory_without_links",
        "REVIEW_CHECKPOINT_RUNS",
        "RECEIPT_LOCK_GRACE",
        "continuation_checkpoint",
        "record_local_review",
        "warn_receipt_not_updated",
        "record_unsettled_review",
        "emit_concern_stop",
        "CHALLENGE_SLOT_ID",
        "builds_synthetic_slot",
        "composite_base",
    ),
    "review_gate_profile.py": (
        "_walk_selected_regular_files",
        "_hash_skill_package",
        "STAGE_CONCERNS",
        "REPOSITORY_CONTRACT_CONCERN",
        "HIGH_RISK_TAGS",
        "PLACEHOLDER_TEXT",
        "FILE_TYPE_OWNERS",
        "derive_owner_selection",
        "freeze_review_profile",
    ),
    "review_gate_wording.py": (
        "MAX_WORDING_ONLY_PROOF_BYTES",
        "_wording_only_error",
        "_decode_canonical_git_path",
        "_split_canonical_git_paths",
        "_validate_wording_markdown_path",
        "_advance_frontmatter_state",
        "_validate_changed_markdown_line",
        "_leading_markdown_indent",
        "_strip_markdown_indent",
        "_split_markdown_list_item",
        "_fence_marker",
        "_advance_fenced_code_state",
        "_HTML_CODE_CONTAINER",
        "_PLAIN_PROSE_BLOCK_PREFIX",
        "_PLAIN_PROSE_FORBIDDEN",
        "_advance_html_code_state",
        "_MEANING_PUNCTUATION",
        "_anchored_meaning_marks",
        "_numeric_token_signature",
        "_plain_prose_punctuation_change",
        "_parse_canonical_wording_packet",
        "_load_wording_only_proof",
    ),
}


def _load_controller_parts(namespace: dict[str, Any]) -> GateError | None:
    """Run each part in ``namespace`` and return the first failure, not raise it.

    A part must bind exactly its listed names: anything else it binds, such as
    a module docstring replacing ``__doc__`` (the ``--help`` text), would change
    the controller silently. Loading is all or nothing: when any part fails,
    no moved name from any part stays bound. An importer that needs no moved
    name still loads. ``main()`` raises a stored failure as a
    ``local_tool_failure`` result, and an importer that reads a moved name
    (``review_diff.py`` reads the egress patterns) gets an ``AttributeError``.
    """

    hint = "reinstall the code-review skill so all its files are present"
    script_dir = Path(__file__).resolve().parent
    initial = dict(namespace)
    # Bound before any part runs: a broken part may rebind these names in the
    # namespace the handlers below would otherwise look them up in.
    gate_error = GateError
    load_errors = (Exception, SystemExit)

    def rollback() -> None:
        for key in namespace.keys() - initial.keys():
            del namespace[key]
        namespace.update(initial)

    for name, required in CONTROLLER_PARTS.items():
        path = script_dir / name
        try:
            source = read_bounded_regular_file(
                path,
                label=name,
                maximum=MAX_BOUND_SOURCE_FILE_BYTES,
                regular_error=f"{name} next to {Path(__file__).name} must be a regular file; {hint}",
                oversized_error=f"{name} exceeds {MAX_BOUND_SOURCE_FILE_BYTES} bytes",
                reason_code="local_tool_failure",
            )
        except gate_error as exc:
            rollback()
            return exc
        except load_errors as exc:
            rollback()
            return gate_error(
                f"cannot read {name} next to {Path(__file__).name}: "
                f"{type(exc).__name__}: {exc}; {hint}",
                "local_tool_failure",
            )
        before = dict(namespace)
        try:
            exec(compile(source, str(path), "exec", dont_inherit=True), namespace)
            bound = {
                key
                for key, value in namespace.items()
                if key not in before or before[key] is not value
            }
            missing = sorted(set(required) - bound)
            if missing:
                raise ImportError(f"{name} does not define {', '.join(missing)}")
            # Python 3.14 compiles module-level annotations with a bookkeeping
            # set, __conditional_annotations__; the interpreter binds it, not
            # the part, and nothing in the controller reads it.
            unexpected = sorted(
                (bound - set(required) - {"__conditional_annotations__"})
                | (before.keys() - namespace.keys())
            )
            if unexpected:
                raise ImportError(f"{name} binds names it does not own: {', '.join(unexpected)}")
        # A broken part is a gate failure, never a crash: SystemExit and a
        # GateError raised by the part's own code become this part's failure.
        except load_errors as exc:
            rollback()
            return gate_error(
                f"cannot load {name} next to {Path(__file__).name}: "
                f"{type(exc).__name__}: {exc}; {hint}",
                "local_tool_failure",
            )
    return None


_CONTROLLER_PART_ERROR = _load_controller_parts(globals())


def emit(payload: dict[str, Any], code: int) -> int:
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = GateArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", required=True, choices=("review", "challenge", "complete")
    )
    parser.add_argument("--cwd", required=True, type=os.path.realpath)
    parser.add_argument("--base")
    parser.add_argument("--diff-file")
    parser.add_argument("--paths", nargs="*", default=[])
    parser.add_argument("--implementer-family", required=True)
    parser.add_argument("--review-plan-file")
    parser.add_argument("--wording-only-proof-file")
    parser.add_argument("--stage", choices=tuple(STAGE_CONCERNS), default="build")
    parser.add_argument("--risk-tag", action="append", default=[])
    parser.add_argument("--challenge-budget", type=int)
    # No argparse default: 0 is illegal in challenge mode and required outside
    # it, so a single static default is wrong for one of the two. main() derives
    # the omitted value from the invocation instead -- see resolve_challenge_index.
    parser.add_argument("--challenge-index", type=int)
    parser.add_argument("--review-chain-id")
    parser.add_argument("--autonomous-review-index", type=int)
    parser.add_argument("--prior-review-result-file", action="append", default=[])
    parser.add_argument("--predecessor-chain-result-file", default=None)
    parser.add_argument("--completion-review-result-file")
    parser.add_argument("--finding-dispositions-file")
    parser.add_argument("--allow-fallback-egress", action="store_true")
    parser.add_argument("--host-remediation-attempted", action="store_true")
    parser.add_argument("--review-harness", action="store_true")
    parser.add_argument("--focus")
    parser.add_argument("--challenge-classes")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--total-timeout", type=int, default=2400)
    return parser


PRINT_REQUIRED_CONCERNS_FLAG = "--print-required-concerns"


def _print_required_concerns(argv: list[str]) -> int:
    """Print the concern ids a review plan must cover, one per line.

    The plan's required set is derived from the stage and the risk tags, and a
    caller that hardcodes its own copy of that list drifts the moment the set
    changes -- measured as five suites whose fixtures stopped satisfying the gate
    when one concern was added, none of which the fast lane could report because
    the runner aborts at its first failing target. The list has exactly one owner;
    this prints it so callers derive instead of duplicating.

    Deliberately narrower than the reviewer's concern set: this answers what the
    PLAN owes, so the synthetic challenge slot and the wording-only boundary --
    which the controller adds for the reviewer, never for the plan -- are absent.
    """
    parser = argparse.ArgumentParser(prog="review_gate.py", add_help=True)
    parser.add_argument(PRINT_REQUIRED_CONCERNS_FLAG, action="store_true", required=True)
    parser.add_argument("--stage", choices=("explore", "build", "release"), default="build")
    parser.add_argument("--risk-tag", action="append", default=[])
    args = parser.parse_args(argv)
    # The same tag validation the run path applies. Without it the printer answers for
    # inputs the enforcer refuses, which is the printer/enforcer divergence this export
    # exists to remove -- a caller deriving from a malformed tag would get a list where
    # the real round fails closed.
    for index, tag in enumerate(args.risk_tag):
        if not tag or len(tag) > 80 or any(ch.isspace() for ch in tag):
            parser.error(f"invalid risk tag at index {index}")
    stage_rank = {"explore": 0, "build": 1, "release": 2}
    depth = "release" if HIGH_RISK_TAGS.intersection(args.risk_tag) else args.stage
    if stage_rank[depth] < stage_rank[args.stage]:
        depth = args.stage
    ids = [concern_id for concern_id, _ in STAGE_CONCERNS[depth]]
    if HIGH_RISK_TAGS.intersection(args.risk_tag):
        ids.append("high_risk_boundary")
    for concern_id in ids:
        print(concern_id)
    return 0


def main(argv: list[str] | None = None) -> int:
    # On a partial install the concern tables may have been rolled back.
    # Let the normal pre-parser error path report the stored load failure.
    if _CONTROLLER_PART_ERROR is None and PRINT_REQUIRED_CONCERNS_FLAG in (
        sys.argv[1:] if argv is None else argv
    ):
        # Answered before the run parser, which requires --mode/--cwd/--implementer-family
        # for an actual review; asking what a plan owes needs none of them.
        return _print_required_concerns(sys.argv[1:] if argv is None else argv)
    script_dir = Path(__file__).resolve().parent
    packet_path: Path | None = None
    profile_path: Path | None = None
    gate_started_at = time.monotonic()
    gate_deadline: float | None = None
    try:
        load_git_env()
        load_reviewer_identity()
        load_review_receipt()
        load_review_clients()
        load_concern_excerpt()
        if _CONTROLLER_PART_ERROR is not None:
            raise _CONTROLLER_PART_ERROR
        args = build_parser().parse_args(argv)
        if args.timeout < 5 or args.timeout > 1200:
            raise GateError("--timeout must be between 5 and 1200 seconds")
        if args.total_timeout < 5 or args.total_timeout > 3600:
            raise GateError("--total-timeout must be between 5 and 3600 seconds")
        gate_deadline = gate_started_at + args.total_timeout
        order = client_order()
        implementer_family = normalize_family(args.implementer_family)
        if implementer_family is None:
            raise GateError(
                f"unmapped implementer family: {args.implementer_family}",
                "unmapped_implementer_family",
            )
        # Only a candidate derived from the whole worktree says what HEAD holds:
        # a bare --diff-file packet or a --paths slice may cover less than HEAD.
        # A completion checkpoint records too: it is what turns a findings
        # receipt into a passed one once every finding is disposed.
        anchors_wanted = (
            args.mode in {"review", "challenge", "complete"}
            and bool(args.base)
            and not args.paths
        )
        anchor_before = (
            local_review_anchor(Path(args.cwd), gate_deadline)
            if anchors_wanted
            else None
        )
        (
            packet_path,
            packet_hash,
            candidate_hash,
            candidate_bytes,
            candidate_paths,
            egress_secret_categories,
            repository_contract,
        ) = freeze_packet(args, gate_deadline)
        # Sampled on both sides of the freeze: a HEAD or cleanliness change
        # while the packet was built means the receipt cannot say which state
        # the reviewer read, so nothing is recorded.
        anchor_after = (
            local_review_anchor(Path(args.cwd), gate_deadline)
            if anchors_wanted
            else None
        )
        review_anchor = stable_review_anchor(anchor_before, anchor_after)
        profile_path, profile_hash, profile, synthetic_slot = freeze_review_profile(
            args,
            script_dir,
            packet_path,
            packet_hash,
            candidate_hash,
            candidate_bytes,
            candidate_paths,
            repository_contract,
        )
        # The rendered review profile (intent/acceptance/evidence/self-review
        # text) egresses to the non-Claude reviewer alongside the diff packet, so
        # a secret pasted into an explicit plan must gate egress too. Union the
        # profile's scan with the packet's before any egress decision.
        frozen_profile_bytes = read_bounded_regular_file(
            profile_path,
            label="frozen review profile",
            maximum=MAX_PROFILE_BYTES,
            regular_error="frozen review profile is not a single-link regular file",
            oversized_error=f"frozen review profile exceeds {MAX_PROFILE_BYTES} bytes",
            reason_code="binding_mismatch",
        )
        egress_secret_categories = sorted(
            set(egress_secret_categories)
            | set(scan_egress_secrets(frozen_profile_bytes))
        )
    except GateError as exc:
        for temporary_path in (profile_path, packet_path):
            if temporary_path is not None:
                try:
                    temporary_path.unlink()
                except OSError:
                    pass
        mode = getattr(locals().get("args"), "mode", None)
        payload = {
            "schema_version": 3,
            "mode": mode,
            "status": "inconclusive",
            "reason": exc.reason,
            "reason_code": exc.reason_code,
            "fallback_eligible": False,
            "selected_attempt_index": None,
            "findings": [],
            "completion_gated": True,
            "next_action": "stop_reviewer_lane",
        }
        if exc.reason_code == "gate_timeout":
            apply_gate_timeout(payload)
        elif exc.reason_code == "self_review_incomplete":
            trigger = (
                "before_completion_claim"
                if mode == "complete"
                else "before_external_review"
            )
            payload.update(
                next_action="deep_self_review",
                self_review_gate=self_review_gate(
                    required_triggers=[trigger],
                    blocks=(
                        ["completion_claim"]
                        if mode == "complete"
                        else ["external_review", "completion_claim"]
                    ),
                    allowed_next_actions=[
                        "deep_self_review",
                        "continue_implementation",
                    ],
                ),
            )
        elif exc.reason_code == "review_scope_changed":
            payload.update(
                next_action="deep_self_review_and_request_task_reframe",
                self_review_gate=self_review_gate(
                    required_triggers=["risk_or_scope_escalation"],
                    blocks=["external_review", "completion_claim"],
                    allowed_next_actions=[
                        "deep_self_review",
                        "continue_implementation",
                        "request_human_decision",
                    ],
                ),
            )
        return emit(payload, 2)

    try:
        result = composite_base(
            args, packet_hash, profile_hash, profile, order, egress_secret_categories
        )
        if args.mode == "complete":
            try:
                if args.finding_dispositions_file:
                    completion_result_hash, completed_review, completion_metadata = validate_finding_dispositions(
                        args, packet_hash, profile
                    )
                else:
                    completion_result_hash, completed_review = validate_completion_checkpoint(
                        args, packet_hash, profile
                    )
                    completion_metadata = {"completion_basis": "external_pass"}
            except GateError as exc:
                resolve_findings = isinstance(exc, CompletionFindingsError) or bool(args.finding_dispositions_file)
                result.update(
                    reason=exc.reason,
                    reason_code=exc.reason_code,
                    next_action=("resolve_review_findings" if resolve_findings else "run_external_review_for_current_candidate"),
                    review_state="self_reviewing",
                    self_review_gate=self_review_gate(
                        required_triggers=(["findings_returned", "before_completion_claim"] if resolve_findings else ["material_candidate_change"]),
                        satisfied_triggers=profile["self_review_satisfied_triggers"],
                        blocks=["completion_claim"],
                        allowed_next_actions=[
                            "deep_self_review",
                            "continue_implementation",
                            "resolve_review_findings" if resolve_findings else "run_external_review_after_self_review",
                        ],
                    ),
                )
                return emit(result, 2)
            result.update(
                status="passed",
                review_state="self_reviewed",
                completion_gated=False,
                completion_review_result_sha256=completion_result_hash,
                review_chain_tracked=completed_review["review_chain_tracked"],
                review_chain_id=completed_review["review_chain_id"],
                review_scope_sha256=completed_review["review_scope_sha256"],
                prior_review_result_sha256=completed_review[
                    "prior_review_result_sha256"
                ],
                prior_challenge_focuses=completed_review["prior_challenge_focuses"],
                autonomous_review_budget=completed_review["autonomous_review_budget"],
                autonomous_review_index=completed_review["autonomous_review_index"],
                autonomous_reviews_remaining=completed_review[
                    "autonomous_reviews_remaining"
                ],
                autonomous_review_allowed=False,
                next_action="complete",
                self_review_gate=self_review_gate(
                    satisfied_triggers=["before_completion_claim"]
                ),
            )
            result.update(completion_metadata)
            record_local_review(review_anchor, result, gate_deadline)
            return emit(result, 0)
        last_reason_code = "no_independent_reviewer_available"
        for client in order:
            # Only a client whose wrapper reports no model is judged here by
            # its default model; the others are judged by the model they launch.
            client_family = default_client_family(client)
            if client in WRAPPERS_WITHOUT_MODEL and client_family is None:
                record_skip(
                    result,
                    client,
                    "missing_or_unmapped_reviewer_family",
                    f"{client} runs a model of unknown family (ANTHROPIC_MODEL or an alias override)",
                    "preflight",
                )
                last_reason_code = "missing_or_unmapped_reviewer_family"
                continue
            if client_family == implementer_family:
                record_skip(
                    result,
                    client,
                    "same_family_as_implementer",
                    f"{client} belongs to the implementer model family",
                    "preflight",
                )
                continue

            # Every client runs through its adapter (review_diff_clients.py),
            # which reports a missing CLI itself.
            # The tripwire spares only a Claude client that runs a Claude model;
            # one pointed at another family's model crosses a provider boundary.
            if (
                (client != "claude" or client_family != "claude")
                and egress_secret_categories
                and not args.allow_fallback_egress
            ):
                record_skip(
                    result,
                    client,
                    "egress_denied",
                    f"{client} egress blocked: diff carries potential secrets/PII "
                    f"({', '.join(egress_secret_categories)}); scrub the values or "
                    f"pass --allow-fallback-egress to approve non-Claude egress",
                    "preflight",
                )
                last_reason_code = "egress_denied"
                continue

            try:
                verify_packet(
                    packet_path,
                    packet_hash,
                    label="frozen review packet",
                    maximum=MAX_PACKET_BYTES,
                )
                verify_packet(
                    profile_path,
                    profile_hash,
                    label="frozen review profile",
                    maximum=MAX_PROFILE_BYTES,
                )
                assert gate_deadline is not None
                remaining_seconds = remaining_gate_seconds(gate_deadline)
                wrapper_timeout = invocation_timeout_seconds(
                    args.timeout, remaining_seconds, args.mode
                )
                if wrapper_timeout < 5:
                    apply_gate_timeout(result)
                    return emit(result, 2)
                review_skills = [
                    item["name"]
                    for item in profile["selected_skills"]
                    if item["name"] != "code-review"
                ]
                completed = packet_attempt(
                    script_dir,
                    client,
                    args,
                    packet_path,
                    profile_path,
                    wrapper_timeout,
                    gate_deadline,
                    script_dir.parent.parent,
                    review_skills,
                )
                verify_packet(
                    packet_path,
                    packet_hash,
                    label="frozen review packet",
                    maximum=MAX_PACKET_BYTES,
                )
                verify_packet(
                    profile_path,
                    profile_hash,
                    label="frozen review profile",
                    maximum=MAX_PROFILE_BYTES,
                )
            except GateError as exc:
                record_attempt(
                    result,
                    client,
                    {
                        "mode": args.mode,
                        "status": "inconclusive",
                        "reason": exc.reason,
                        "reason_code": exc.reason_code,
                        "packet_sha256": packet_hash,
                    },
                )
                if exc.reason_code == "timeout":
                    record_skip(result, client, "timeout", exc.reason, "attempt")
                    last_reason_code = "timeout"
                    continue
                raise
            payload = decode_wrapper(client, completed)
            # A wrapper must still SAY what happened to the owner-skill binding:
            # `established` or `unavailable` are both attested outcomes, while
            # a missing receipt means the wrapper never considered it.
            if (
                completed.returncode == 0
                and payload.get("status") in {"passed", "findings"}
                and len(profile["selected_skills"]) > 1
                and payload.get("native_skill_binding")
                not in {"established", "unavailable"}
            ):
                payload.update(
                    status="inconclusive",
                    reason="review wrapper did not attest the native owner-skill binding",
                    reason_code="binding_mismatch",
                    fallback_eligible=False,
                    next_action="stop_reviewer_lane",
                )
            payload["packet_sha256"] = packet_hash
            recorded_attempt = record_attempt(result, client, payload)

            status = payload.get("status")
            reason_code = payload.get("reason_code")
            # The family the reply names, checked against the model it names; a
            # provider says nothing about either. A declared family that is
            # unknown, or that the reply's own model contradicts, is unattributed.
            declared = payload.get("reviewer_family")
            named = normalize_family(declared) if declared else client_family
            by_model = normalize_family(payload.get("model"))
            if declared and named is None:
                reported_family = None
            elif by_model is not None and named is not None and by_model != named:
                reported_family = None
            else:
                reported_family = by_model or named

            candidate_ineligible = (
                reason_code
                in {"same_family_as_implementer", "missing_or_unmapped_reviewer_family"}
                and payload.get("candidate_ineligible") is True
            )
            bound_success = (
                completed.returncode == 0
                and status in {"passed", "findings"}
                and payload.get("mode") == args.mode
            )
            if bound_success:
                if reported_family is None:
                    reason_code = "missing_or_unmapped_reviewer_family"
                    candidate_ineligible = True
                elif reported_family == implementer_family:
                    reason_code = "same_family_as_implementer"
                    candidate_ineligible = True
            if candidate_ineligible:
                payload.update(status="inconclusive", reason_code=reason_code)
                recorded_attempt.update(status="inconclusive", reason_code=reason_code)
                record_skip(
                    result,
                    client,
                    str(reason_code),
                    str(
                        payload.get("reason")
                        or "reviewer is not an independent model family"
                    ),
                    "postflight",
                )
                last_reason_code = str(reason_code)
                continue

            concern_results = (
                normalize_concern_results(
                    payload,
                    profile["required_concerns"],
                    synthetic_slot=synthetic_slot,
                )
                if bound_success
                else None
            )
            if bound_success and concern_results is None:
                findings = payload.get("findings")
                concern_evidence = (
                    isinstance(findings, list) and bool(findings)
                ) or bool(payload.get("concern_results"))
                coverage_failure = {
                    "status": "inconclusive",
                    "reason": "reviewer omitted or mismatched required per-concern conclusions",
                    "reason_code": "invalid_model_output",
                    "concern_evidence": concern_evidence,
                }
                payload.update(coverage_failure)
                recorded_attempt.update(coverage_failure)
                if concern_evidence:
                    result.update(
                        reason_code="invalid_model_output",
                        next_action="stop_reviewer_lane",
                    )
                    return emit_concern_stop(review_anchor, result, gate_deadline)
                record_skip(
                    result,
                    client,
                    "invalid_model_output",
                    coverage_failure["reason"],
                    "attempt",
                )
                last_reason_code = "invalid_model_output"
                continue

            if bound_success:
                if status == "findings":
                    required_self_review_triggers = ["findings_returned"]
                    allowed_self_review_actions = [
                        "deep_self_review",
                        "continue_implementation",
                    ]
                    recurring_findings = profile["prior_findings_rounds"] > 0
                    if result["autonomous_review_allowed"]:
                        next_action = "implementer_self_review"
                        review_state = "findings_pending"
                        human_decision_required = False
                    else:
                        next_action = "triage_findings_and_continue_independent_work"
                        review_state = "post_review_budget"
                        human_decision_required = True
                        required_self_review_triggers.append(
                            "post_review_budget_checkpoint"
                        )
                        allowed_self_review_actions.append("continue_independent_work")
                    allowed_self_review_actions.append("resolve_review_findings")
                    if recurring_findings:
                        # Findings have now come back across rounds. The next patch is
                        # not the default move: decide whether the reviewed surface
                        # should exist in this shape at all. Two rounds of findings need
                        # not share a class, so this over-fires by design -- answering an
                        # inapplicable question is cheap, and the miss it prevents is not.
                        required_self_review_triggers.append(
                            "recurring_findings_design_check"
                        )
                        allowed_self_review_actions.append(
                            "decide_keep_delete_narrow_replace"
                        )
                    current_self_review_gate = self_review_gate(
                        required_triggers=required_self_review_triggers,
                        satisfied_triggers=profile["self_review_satisfied_triggers"],
                        blocks=["external_review", "completion_claim"],
                        allowed_next_actions=allowed_self_review_actions,
                    )
                elif args.mode == "challenge":
                    next_action = (
                        "orchestrator_verify_history"
                        if result["autonomous_reviews_remaining"]
                        else "deep_self_review_before_completion"
                    )
                    review_state = "reviewed"
                    human_decision_required = False
                    current_self_review_gate = self_review_gate(
                        required_triggers=(
                            ["before_completion_claim"]
                            if next_action == "deep_self_review_before_completion"
                            else []
                        ),
                        satisfied_triggers=profile["self_review_satisfied_triggers"],
                        blocks=(
                            ["completion_claim"]
                            if next_action == "deep_self_review_before_completion"
                            else []
                        ),
                        allowed_next_actions=(
                            ["deep_self_review", "continue_implementation"]
                            if next_action == "deep_self_review_before_completion"
                            else []
                        ),
                    )
                elif result["challenge_rounds_remaining"]:
                    next_action = "run_challenge"
                    review_state = "reviewed"
                    human_decision_required = False
                    current_self_review_gate = self_review_gate(
                        satisfied_triggers=profile["self_review_satisfied_triggers"]
                    )
                else:
                    next_action = "deep_self_review_before_completion"
                    review_state = "reviewed"
                    human_decision_required = False
                    current_self_review_gate = self_review_gate(
                        required_triggers=["before_completion_claim"],
                        satisfied_triggers=profile["self_review_satisfied_triggers"],
                        blocks=["completion_claim"],
                        allowed_next_actions=[
                            "deep_self_review",
                            "continue_implementation",
                        ],
                    )
                result.update(
                    status=status,
                    selected_client=client,
                    selected_reviewer=client,
                    selected_attempt_index=len(result["attempts"]) - 1,
                    findings=payload.get("findings", []),
                    concern_results=concern_results,
                    reviewed_concerns=[item["concern"] for item in concern_results],
                    reviewed_skills=[
                        item["name"]
                        for item in profile["selected_skills"]
                        if item["name"] != "code-review"
                        and payload.get("native_skill_binding") == "established"
                    ],
                    native_skill_binding=payload.get("native_skill_binding"),
                    skill_usage_evidence={
                        "mode": (
                            "native-explicit-invocation"
                            if payload.get("native_skill_binding") == "established"
                            else "controller-profile"
                        ),
                        "observed": False,
                        "source": f"{client}-wrapper",
                    },
                    observed_skill_usage=[],
                    findings_require_implementer_self_review=status == "findings",
                    human_decision_required=human_decision_required,
                    review_state=review_state,
                    self_review_gate=current_self_review_gate,
                    challenge_index=(
                        args.challenge_index if args.mode == "challenge" else 0
                    ),
                    completion_gated=next_action != "complete",
                    next_action=next_action,
                )
                # One clock read decides both the verdict and the receipt, so a
                # deadline crossed after recording cannot turn a recorded review
                # into an inconclusive result.
                if time.monotonic() >= gate_deadline:
                    apply_gate_timeout(result)
                    # Validated findings that missed the deadline still say
                    # the change has defects: an earlier pass must not stand.
                    if result.get("unbound_findings"):
                        record_unsettled_review(review_anchor, result, gate_deadline)
                    return emit(result, 2)
                receipt = record_local_review(review_anchor, result, gate_deadline)
                checkpoint = continuation_checkpoint(
                    (receipt or {}).get("conclusive_runs"), (receipt or {}).get("first_recorded_at")
                )
                if checkpoint:
                    result["continuation_checkpoint"] = checkpoint
                return emit(result, 0)
            if completed.returncode == 0 and status in {"passed", "findings"}:
                payload.update(
                    status="inconclusive",
                    reason="review result attribution did not match the requested mode",
                    reason_code="binding_mismatch",
                )
                recorded_attempt.update(
                    status="inconclusive",
                    reason="review result attribution did not match the requested mode",
                    reason_code="binding_mismatch",
                )
                result.update(
                    reason_code="binding_mismatch",
                    next_action="stop_reviewer_lane",
                )
                return emit_with_gate_deadline(result, 2, gate_deadline)

            needs_host_retry = (
                client in {"claude", "kimi"}
                and reason_code == "auth_path_unavailable"
            ) or (
                client == "codex" and reason_code == "host_path_unavailable"
            )
            if needs_host_retry and not args.host_remediation_attempted:
                result.update(reason_code=reason_code, next_action="host_retry")
                return emit_with_gate_deadline(result, 2, gate_deadline)
            eligible = payload.get("cascade_eligible") is True
            if payload.get("concern_evidence") is True:
                eligible = False
            if not (
                eligible
                and isinstance(reason_code, str)
                and reason_code in CANDIDATE_LOCAL_CODES
            ):
                result.update(
                    reason_code=reason_code or "unknown",
                    next_action="stop_reviewer_lane",
                )
                if payload.get("concern_evidence") is True:
                    return emit_concern_stop(review_anchor, result, gate_deadline)
                return emit_with_gate_deadline(result, 2, gate_deadline)
            record_skip(
                result,
                client,
                reason_code,
                str(
                    payload.get("reason") or "review client could not produce a result"
                ),
                "attempt",
            )
            last_reason_code = reason_code

        result.update(
            reason_code=last_reason_code,
            next_action="stop_reviewer_lane",
        )
        assert gate_deadline is not None
        return emit_with_gate_deadline(result, 2, gate_deadline)
    except GateError as exc:
        if exc.reason_code == "gate_timeout":
            apply_gate_timeout(result)
        else:
            result.update(
                status="inconclusive",
                reason=exc.reason,
                reason_code=exc.reason_code,
                fallback_eligible=False,
                next_action="stop_reviewer_lane",
            )
        return emit(result, 2)
    finally:
        for temporary_path in (profile_path, packet_path):
            try:
                temporary_path.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
