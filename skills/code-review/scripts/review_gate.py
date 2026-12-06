#!/usr/bin/env python3
"""Freeze one review packet and run the bounded provider fallback state machine."""

from __future__ import annotations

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
MAX_WORDING_ONLY_PROOF_BYTES = 16_000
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


def _wording_only_error(reason: str) -> None:
    raise GateError(reason, "wording_only_proof_invalid")


def _decode_canonical_git_path(token: str) -> str:
    if not token:
        _wording_only_error("wording-only packet carries an empty path")
    if not token.startswith('"'):
        if any(character.isspace() for character in token):
            _wording_only_error("wording-only packet carries an unquoted path")
        return token
    decoded = decode_git_c_path(token, strict_utf8=True)
    if decoded is None:
        _wording_only_error("wording-only packet carries an invalid Git-quoted path")
    return decoded


def _split_canonical_git_paths(payload: str, expected: int) -> list[str]:
    tokens: list[str] = []
    index = 0
    while index < len(payload):
        while index < len(payload) and payload[index].isspace():
            index += 1
        if index >= len(payload):
            break
        start = index
        if payload[index] == '"':
            index += 1
            escaped = False
            while index < len(payload):
                character = payload[index]
                index += 1
                if escaped:
                    escaped = False
                elif character == "\\":
                    escaped = True
                elif character == '"':
                    break
            else:
                _wording_only_error(
                    "wording-only packet carries an unterminated quoted path"
                )
        else:
            while index < len(payload) and not payload[index].isspace():
                index += 1
        tokens.append(_decode_canonical_git_path(payload[start:index]))
        if len(tokens) > expected:
            break
    if len(tokens) != expected or payload[index:].strip():
        _wording_only_error("wording-only packet carries a non-canonical path header")
    return tokens


def _validate_wording_markdown_path(value: str) -> None:
    path = PurePosixPath(value)
    if (
        not value
        or len(value.encode("utf-8")) > 1000
        or any(unicodedata.category(character)[0] == "C" for character in value)
        or path.is_absolute()
        or str(path) != value
        or ".." in path.parts
        or len(path.parts) < 3
        or path.parts[0] != "skills"
        or path.suffix != ".md"
        or "scripts" in {part.casefold() for part in path.parts}
    ):
        _wording_only_error(
            "wording-only scope must contain only Markdown prose inside exactly one shared skill package"
        )


def _advance_frontmatter_state(
    state: str | None, line_number: int, content: str
) -> tuple[str | None, bool]:
    marker = content.strip() == "---"
    if state == "unseen" and line_number == 1:
        return ("inside", False) if marker else ("outside", True)
    if state == "inside":
        return ("outside", False) if marker else ("inside", False)
    if state == "outside":
        return "outside", True
    return None, False


def _validate_changed_markdown_line(
    state: str | None, line_number: int, content: str
) -> str | None:
    next_state, outside_frontmatter = _advance_frontmatter_state(
        state, line_number, content
    )
    if (
        not outside_frontmatter
        or content.strip() == "---"
        or content.lstrip().casefold().startswith("description:")
    ):
        _wording_only_error(
            "wording-only scope cannot change Markdown frontmatter or description metadata"
        )
    return next_state


def _leading_markdown_indent(content: str) -> tuple[int, int]:
    columns = 0
    index = 0
    while index < len(content) and content[index] in {" ", "\t"}:
        columns += 1 if content[index] == " " else 4 - (columns % 4)
        index += 1
    return columns, index


def _strip_markdown_indent(
    content: str, required: int, *, initial_columns: int = 0
) -> str | None:
    """Remove at least ``required`` Markdown columns, retaining tab overshoot."""

    columns = initial_columns
    target = initial_columns + required
    index = 0
    while (
        columns < target
        and index < len(content)
        and content[index] in {" ", "\t"}
    ):
        columns += 1 if content[index] == " " else 4 - (columns % 4)
        index += 1
    if columns < target:
        return None
    return (" " * (columns - target)) + content[index:]


def _split_markdown_list_item(content: str) -> tuple[int, str] | None:
    """Return a list item's content indent and first-line content when evident."""

    leading_columns, marker_start = _leading_markdown_indent(content)
    if leading_columns > 3 or marker_start >= len(content):
        return None
    marker_end = marker_start
    if content[marker_start] in {"-", "+", "*"}:
        marker_end += 1
    else:
        while marker_end < len(content) and content[marker_end].isdigit():
            marker_end += 1
        digit_count = marker_end - marker_start
        if (
            not 1 <= digit_count <= 9
            or marker_end >= len(content)
            or content[marker_end] not in {".", ")"}
        ):
            return None
        marker_end += 1

    marker_end_column = leading_columns + marker_end - marker_start
    if marker_end == len(content):
        return marker_end_column + 1, ""
    if content[marker_end] not in {" ", "\t"}:
        return None

    content_start = marker_end
    content_column = marker_end_column
    while content_start < len(content) and content[content_start] in {" ", "\t"}:
        content_column += (
            1
            if content[content_start] == " "
            else 4 - (content_column % 4)
        )
        content_start += 1
    padding = content_column - marker_end_column
    if content_start == len(content):
        return marker_end_column + 1, ""
    if padding <= 4:
        return content_column, content[content_start:]

    # CommonMark uses one column of list padding when five or more were given;
    # the remainder stays indentation in the item's content.
    remainder = _strip_markdown_indent(
        content[marker_end:], 1, initial_columns=marker_end_column
    )
    assert remainder is not None
    return marker_end_column + 1, remainder


def _fence_marker(content: str) -> tuple[str, int] | None:
    leading_columns, marker_start = _leading_markdown_indent(content)
    if leading_columns > 3 or marker_start >= len(content):
        return None
    stripped = content[marker_start:]
    marker = stripped[0]
    if marker not in {"`", "~"}:
        return None
    marker_count = len(stripped) - len(stripped.lstrip(marker))
    if marker_count < 3:
        return None
    info = stripped[marker_count:]
    if marker == "`" and "`" in info:
        return None
    return marker, marker_count


def _advance_fenced_code_state(
    state: tuple[str | None, int, int] | None, content: str
) -> tuple[tuple[str | None, int, int] | None, bool]:
    """Track fenced and indented code plus their narrow list context."""

    marker = state[0] if state is not None else None
    minimum = state[1] if state is not None else 0
    container_indent = state[2] if state is not None else 0
    relative = content
    if container_indent:
        if not content.strip(" \t"):
            return state, marker is not None
        relative = _strip_markdown_indent(content, container_indent)
        if relative is None:
            # A non-indented line leaves the list container. An unclosed fence
            # ends with that container; the current line is ordinary top-level
            # Markdown and must be classified again from scratch.
            state = None
            marker = None
            minimum = 0
            container_indent = 0
            relative = content

    if marker is not None:
        closing = _fence_marker(relative)
        if (
            closing is not None
            and closing[0] == marker
            and closing[1] >= minimum
        ):
            _, marker_start = _leading_markdown_indent(relative)
            stripped = relative[marker_start:]
            if not stripped[closing[1] :].strip(" \t"):
                return (
                    (None, 0, container_indent) if container_indent else None,
                    True,
                )
        return state, True

    leading_columns, _ = _leading_markdown_indent(relative)
    if relative.strip(" \t") and leading_columns >= 4:
        return state, True

    opening = _fence_marker(relative)
    if opening is not None:
        return (opening[0], opening[1], container_indent), True

    list_item = _split_markdown_list_item(relative)
    if list_item is not None:
        item_indent, item_content = list_item
        nested_indent = container_indent + item_indent
        opening = _fence_marker(item_content)
        if opening is not None:
            return (opening[0], opening[1], nested_indent), True
        item_columns, _ = _leading_markdown_indent(item_content)
        if item_content.strip(" \t") and item_columns >= 4:
            return (None, 0, nested_indent), True
        return (None, 0, nested_indent), False

    return state, False


_HTML_CODE_CONTAINER = re.compile(
    r"<\s*(/?)\s*(pre|code|script|style|textarea)\b[^>]*>", re.IGNORECASE
)
_PLAIN_PROSE_BLOCK_PREFIX = re.compile(
    r"(?:#{1,6}(?:[ \t]|$)|>(?:[ \t]|$)|(?:[-+*]|\d{1,9}[.)])(?:[ \t]|$))"
)
_PLAIN_PROSE_FORBIDDEN = frozenset("\\`*_{}[]<>()|~")


def _advance_html_code_state(
    state: tuple[str, ...], content: str
) -> tuple[tuple[str, ...], bool]:
    """Conservatively track raw HTML pre/code containers."""

    containers = list(state)
    touches_code = bool(containers)
    for match in _HTML_CODE_CONTAINER.finditer(content):
        touches_code = True
        closing, raw_name = match.groups()
        name = raw_name.casefold()
        if closing:
            for index in range(len(containers) - 1, -1, -1):
                if containers[index] == name:
                    del containers[index:]
                    break
        elif not match.group(0).rstrip().endswith("/>"):
            containers.append(name)
    return tuple(containers), touches_code


# Question marks flip a statement's assertive polarity ("must reject." ->
# "must reject?") and quote marks delimit literals ("passed", not "findings"
# vs "passed, not findings"), so neither may be added, removed, or MOVED by a
# punctuation proof. Exclamation marks keep the assertion and stay in the
# certifiable set (pinned by fixtures). Marks are compared with their anchor —
# the count of non-punctuation characters before them — so a mark sliding
# along an otherwise identical skeleton is rejected too.
_MEANING_PUNCTUATION = frozenset(
    "?？¿؟՞⸮⁇⁈⁉‽﹖\u037e"  # trailing escape: Greek erotimatiko, not ";"
    "\"'“”‘’«»‹›„‚「」『』"
)


def _anchored_meaning_marks(line: str) -> tuple[tuple[str, int], ...]:
    marks: list[tuple[str, int]] = []
    anchor = 0
    for character in line:
        if unicodedata.category(character).startswith("P"):
            if character in _MEANING_PUNCTUATION:
                marks.append((character, anchor))
        else:
            anchor += 1
    return tuple(marks)


def _numeric_token_signature(line: str) -> tuple[str, ...]:
    """Digit runs with their interior punctuation ("5.5", "2,000").

    Stripping punctuation alone would certify "5.5" -> "55" or "5.5" -> "5,5"
    as punctuation-only; numeric tokens must survive the edit byte-for-byte."""

    tokens: list[str] = []
    current: list[str] = []

    def flush() -> None:
        run = "".join(current)
        current.clear()
        trimmed = run.strip("".join(
            character
            for character in run
            if unicodedata.category(character).startswith("P")
        ))
        if any(
            unicodedata.category(character).startswith("N")
            for character in trimmed
        ):
            tokens.append(trimmed)

    for character in line:
        if unicodedata.category(character)[0] in {"N", "P"}:
            current.append(character)
        elif current:
            flush()
    if current:
        flush()
    return tuple(tokens)


def _plain_prose_punctuation_change(
    change_blocks: list[tuple[list[str], list[str]]],
) -> bool:
    """Return whether every edit is punctuation-only on plain prose lines."""

    for removed, added in change_blocks:
        if not removed or len(removed) != len(added):
            return False
        for old_line, new_line in zip(removed, added, strict=True):
            if old_line == new_line:
                return False
            for line in (old_line, new_line):
                if (
                    not line
                    or line[0] in {" ", "\t"}
                    or _PLAIN_PROSE_BLOCK_PREFIX.match(line)
                    or any(character in _PLAIN_PROSE_FORBIDDEN for character in line)
                    or any(
                        unicodedata.category(character).startswith("C")
                        for character in line
                    )
                    or not any(
                        unicodedata.category(character)[0] in {"L", "M", "N"}
                        for character in line
                    )
                ):
                    return False
            old_skeleton = "".join(
                character
                for character in old_line
                if not unicodedata.category(character).startswith("P")
            )
            new_skeleton = "".join(
                character
                for character in new_line
                if not unicodedata.category(character).startswith("P")
            )
            if old_skeleton != new_skeleton:
                return False
            if _numeric_token_signature(old_line) != _numeric_token_signature(
                new_line
            ):
                return False
            # "must reject." -> "must reject?" strips to identical skeletons,
            # but question and quote marks carry meaning: adding, removing,
            # or moving one is not certifiable as punctuation-only.
            if _anchored_meaning_marks(old_line) != _anchored_meaning_marks(
                new_line
            ):
                return False
    return True


def _parse_canonical_wording_packet(packet: bytes) -> dict[str, Any]:
    try:
        text = packet.decode("utf-8")
    except UnicodeError as exc:
        raise GateError(
            "wording-only packet must be canonical UTF-8 text",
            "wording_only_proof_invalid",
        ) from exc
    if not text.endswith("\n") or "\r" in text or "\0" in text:
        _wording_only_error(
            "wording-only packet must be a canonical LF-terminated unified diff"
        )
    lines = text.splitlines(keepends=True)
    index = 0
    changed_files: list[str] = []
    changed_lines: list[str] = []
    change_blocks: list[tuple[list[str], list[str]]] = []
    punctuation_touches_code_container = False
    seen_paths: set[str] = set()
    index_pattern = re.compile(
        r"index [0-9a-f]{4,64}\.\.[0-9a-f]{4,64} (?:100644|100755)\n\Z"
    )
    hunk_pattern = re.compile(
        r"@@ -(\d{1,6})(?:,(\d{1,6}))? \+(\d{1,6})(?:,(\d{1,6}))? @@(?:[^\r\n]*)\n\Z"
    )

    while index < len(lines):
        header = lines[index]
        if not header.startswith("diff --git "):
            _wording_only_error(
                "wording-only proof requires a canonical git unified diff"
            )
        left_header, right_header = _split_canonical_git_paths(
            header[len("diff --git ") : -1], 2
        )
        if (
            not left_header.startswith("a/")
            or not right_header.startswith("b/")
            or left_header[2:] != right_header[2:]
        ):
            _wording_only_error(
                "wording-only proof does not permit add, delete, rename, or cross-path diffs"
            )
        path = left_header[2:]
        _validate_wording_markdown_path(path)
        if path in seen_paths:
            _wording_only_error(
                "wording-only packet repeats a changed path in multiple diff sections"
            )
        seen_paths.add(path)
        changed_files.append(path)
        index += 1

        if index >= len(lines) or not index_pattern.fullmatch(lines[index]):
            _wording_only_error(
                "wording-only proof requires the canonical git index header"
            )
        index += 1
        if index >= len(lines) or not lines[index].startswith("--- "):
            _wording_only_error(
                "wording-only proof requires a canonical old-file header"
            )
        old_path = _split_canonical_git_paths(lines[index][4:-1], 1)[0]
        index += 1
        if index >= len(lines) or not lines[index].startswith("+++ "):
            _wording_only_error(
                "wording-only proof requires a canonical new-file header"
            )
        new_path = _split_canonical_git_paths(lines[index][4:-1], 1)[0]
        index += 1
        if old_path != f"a/{path}" or new_path != f"b/{path}":
            _wording_only_error(
                "wording-only file headers do not bind the diff header path"
            )

        old_frontmatter: str | None = None
        new_frontmatter: str | None = None
        old_fence: tuple[str | None, int, int] | None = None
        new_fence: tuple[str | None, int, int] | None = None
        old_html_code: tuple[str, ...] = ()
        new_html_code: tuple[str, ...] = ()
        old_fence_known = True
        new_fence_known = True
        old_next_line: int | None = None
        new_next_line: int | None = None
        section_changed = False
        section_hunks = 0
        while index < len(lines) and lines[index].startswith("@@ "):
            match = hunk_pattern.fullmatch(lines[index])
            if match is None:
                _wording_only_error(
                    "wording-only proof requires canonical unified hunk headers"
                )
            old_start = int(match.group(1))
            old_count = int(match.group(2)) if match.group(2) is not None else 1
            new_start = int(match.group(3))
            new_count = int(match.group(4)) if match.group(4) is not None else 1
            if old_count < 0 or new_count < 0:
                _wording_only_error("wording-only hunk carries an invalid line count")
            if old_next_line is None:
                old_frontmatter = "unseen" if old_start == 1 else None
                old_fence_known = old_start == 1
            elif old_start < old_next_line:
                _wording_only_error("wording-only hunks overlap or run backwards")
            elif old_start > old_next_line:
                if old_frontmatter == "inside":
                    old_frontmatter = None
                old_fence_known = False
            if new_next_line is None:
                new_frontmatter = "unseen" if new_start == 1 else None
                new_fence_known = new_start == 1
            elif new_start < new_next_line:
                _wording_only_error("wording-only hunks overlap or run backwards")
            elif new_start > new_next_line:
                if new_frontmatter == "inside":
                    new_frontmatter = None
                new_fence_known = False
            index += 1
            section_hunks += 1
            old_line = old_start
            new_line = new_start
            old_seen = 0
            new_seen = 0
            block_old: list[str] = []
            block_new: list[str] = []

            def flush_block() -> None:
                nonlocal block_old, block_new
                if block_old or block_new:
                    change_blocks.append((block_old, block_new))
                    block_old = []
                    block_new = []

            while old_seen < old_count or new_seen < new_count:
                if index >= len(lines):
                    _wording_only_error("wording-only hunk is truncated")
                raw_line = lines[index]
                if not raw_line.endswith("\n") or not raw_line:
                    _wording_only_error(
                        "wording-only hunk contains a non-canonical body line"
                    )
                prefix = raw_line[0]
                content = raw_line[1:-1]
                if prefix == " ":
                    flush_block()
                    if old_seen >= old_count or new_seen >= new_count:
                        _wording_only_error("wording-only hunk exceeds its line counts")
                    old_frontmatter, _ = _advance_frontmatter_state(
                        old_frontmatter, old_line, content
                    )
                    new_frontmatter, _ = _advance_frontmatter_state(
                        new_frontmatter, new_line, content
                    )
                    if old_fence_known:
                        old_fence, _ = _advance_fenced_code_state(old_fence, content)
                        old_html_code, _ = _advance_html_code_state(
                            old_html_code, content
                        )
                    if new_fence_known:
                        new_fence, _ = _advance_fenced_code_state(new_fence, content)
                        new_html_code, _ = _advance_html_code_state(
                            new_html_code, content
                        )
                    if old_frontmatter != new_frontmatter:
                        _wording_only_error(
                            "wording-only scope cannot shift or activate Markdown frontmatter"
                        )
                    old_line += 1
                    new_line += 1
                    old_seen += 1
                    new_seen += 1
                elif prefix == "-":
                    if block_new:
                        _wording_only_error(
                            "wording-only hunk interleaves additions and removals"
                        )
                    if old_seen >= old_count:
                        _wording_only_error("wording-only hunk exceeds its old-line count")
                    old_frontmatter = _validate_changed_markdown_line(
                        old_frontmatter, old_line, content
                    )
                    if not old_fence_known:
                        punctuation_touches_code_container = True
                    else:
                        next_fence, touches_fenced_code = _advance_fenced_code_state(
                            old_fence, content
                        )
                        next_html_code, touches_html_code = _advance_html_code_state(
                            old_html_code, content
                        )
                        if touches_fenced_code or touches_html_code:
                            punctuation_touches_code_container = True
                        old_fence = next_fence
                        old_html_code = next_html_code
                    block_old.append(content)
                    changed_lines.append(content)
                    old_line += 1
                    old_seen += 1
                    section_changed = True
                elif prefix == "+":
                    if new_seen >= new_count:
                        _wording_only_error("wording-only hunk exceeds its new-line count")
                    new_frontmatter = _validate_changed_markdown_line(
                        new_frontmatter, new_line, content
                    )
                    if not new_fence_known:
                        punctuation_touches_code_container = True
                    else:
                        next_fence, touches_fenced_code = _advance_fenced_code_state(
                            new_fence, content
                        )
                        next_html_code, touches_html_code = _advance_html_code_state(
                            new_html_code, content
                        )
                        if touches_fenced_code or touches_html_code:
                            punctuation_touches_code_container = True
                        new_fence = next_fence
                        new_html_code = next_html_code
                    block_new.append(content)
                    changed_lines.append(content)
                    new_line += 1
                    new_seen += 1
                    section_changed = True
                else:
                    _wording_only_error(
                        "wording-only hunk contains compact, binary, or custom diff data"
                    )
                index += 1
            flush_block()
            old_next_line = old_start + old_count
            new_next_line = new_start + new_count

        if section_hunks == 0 or not section_changed:
            _wording_only_error(
                "wording-only diff section must contain at least one canonical changed hunk"
            )
        if old_frontmatter != "outside" or new_frontmatter != "outside":
            _wording_only_error(
                "wording-only packet must prove unchanged frontmatter boundaries from line one"
            )
        if index < len(lines) and not lines[index].startswith("diff --git "):
            _wording_only_error(
                "wording-only packet contains non-canonical diff metadata"
            )

    if not changed_files or not changed_lines:
        _wording_only_error("wording-only packet contains no changed prose")
    return {
        "changed_files": sorted(changed_files),
        "changed_lines": changed_lines,
        "change_blocks": change_blocks,
        "punctuation_touches_code_container": punctuation_touches_code_container,
    }


def _load_wording_only_proof(
    path_value: str,
    packet_path: Path,
    packet_hash: str,
    candidate_paths: list[str],
    review_root: Path,
) -> tuple[str, dict[str, Any]]:
    source = Path(path_value)
    if not source.is_absolute():
        _wording_only_error("--wording-only-proof-file must be absolute")
    try:
        encoded = read_bounded_regular_file(
            source,
            label="wording-only proof",
            maximum=MAX_WORDING_ONLY_PROOF_BYTES,
            regular_error="wording-only proof must be a single-link regular JSON file",
            oversized_error=(
                f"wording-only proof exceeds {MAX_WORDING_ONLY_PROOF_BYTES} bytes"
            ),
            reason_code="wording_only_proof_invalid",
        )
        packet = read_bounded_regular_file(
            packet_path,
            label="frozen wording-only review packet",
            maximum=MAX_PACKET_BYTES,
            regular_error="frozen wording-only review packet is not a regular file",
            oversized_error=f"review packet exceeds {MAX_PACKET_BYTES} bytes",
            reason_code="wording_only_proof_invalid",
        )

        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError(f"duplicate key: {key}")
                result[key] = value
            return result

        def reject_constant(value: str) -> None:
            raise ValueError(f"non-finite JSON value: {value}")

        proof = json.loads(
            encoded.decode("utf-8"),
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_constant,
        )
    except GateError:
        raise
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise GateError(
            f"cannot read wording-only proof: {exc}",
            "wording_only_proof_invalid",
        ) from exc
    if hashlib.sha256(packet).hexdigest() != packet_hash:
        _wording_only_error("frozen wording-only packet binding changed")
    if not isinstance(proof, dict) or set(proof) != {
        "schema_version",
        "candidate_sha256",
        "check",
    }:
        _wording_only_error("wording-only proof has an invalid top-level schema")
    if (
        type(proof["schema_version"]) is not int
        or proof["schema_version"] != 1
        or proof["candidate_sha256"] != packet_hash
    ):
        _wording_only_error("wording-only proof does not bind the exact candidate")

    check = proof["check"]
    if not isinstance(check, dict):
        _wording_only_error("wording-only proof check has an invalid schema")
    kind = check.get("kind")
    if kind == "markdown-punctuation-only":
        if check != {"kind": kind}:
            _wording_only_error(
                "wording-only punctuation proof carries an invalid check schema"
            )
    elif kind == "markdown-token-replacement":
        if set(check) != {
            "kind",
            "old_token",
            "new_token",
            "expected_count",
        }:
            _wording_only_error(
                "wording-only token proof carries an invalid check schema"
            )
        old_token = check["old_token"]
        new_token = check["new_token"]
        expected_count = check["expected_count"]

        def valid_token(value: Any) -> bool:
            if not isinstance(value, str) or not 1 <= len(value) <= 80:
                return False
            try:
                encoded_value = value.encode("utf-8")
            except UnicodeError:
                return False
            return (
                len(encoded_value) <= 240
                and unicodedata.category(value[0])[0] in {"L", "N"}
                and unicodedata.category(value[-1])[0] in {"L", "N"}
                and all(
                    unicodedata.category(character)[0] in {"L", "N"}
                    or character in "._'-"
                    for character in value
                )
            )

        if (
            not valid_token(old_token)
            or not valid_token(new_token)
            or old_token == new_token
            or not isinstance(expected_count, int)
            or isinstance(expected_count, bool)
            or not 1 <= expected_count <= 100
        ):
            _wording_only_error(
                "wording-only token proof must name two bounded distinct tokens and an exact count"
            )
    else:
        _wording_only_error("wording-only proof names an unsupported fixed check")

    parsed = _parse_canonical_wording_packet(packet)
    if parsed["changed_files"] != sorted(candidate_paths):
        _wording_only_error(
            "wording-only parser paths do not reproduce the frozen candidate paths"
        )
    skill_names = {
        PurePosixPath(path).parts[1] for path in parsed["changed_files"]
    }
    if len(skill_names) != 1:
        _wording_only_error(
            "wording-only proof cannot waive the required challenge for a multi-skill candidate"
        )
    skill_name = next(iter(skill_names))
    read_bounded_regular_file(
        (PurePosixPath("skills") / skill_name / "SKILL.md").as_posix(),
        root=review_root,
        label="wording-only target skill entrypoint",
        maximum=MAX_BOUND_SOURCE_FILE_BYTES,
        regular_error=(
            "wording-only proof must target one existing non-linked skill package"
        ),
        oversized_error=(
            "wording-only target skill entrypoint exceeds "
            f"{MAX_BOUND_SOURCE_FILE_BYTES} bytes"
        ),
        reason_code="wording_only_proof_invalid",
    )
    for changed_file in parsed["changed_files"]:
        read_bounded_regular_file(
            changed_file,
            root=review_root,
            label="wording-only changed Markdown file",
            maximum=MAX_BOUND_SOURCE_FILE_BYTES,
            regular_error=(
                "wording-only proof must change existing single-link regular Markdown files"
            ),
            oversized_error=(
                "wording-only changed Markdown file exceeds "
                f"{MAX_BOUND_SOURCE_FILE_BYTES} bytes"
            ),
            reason_code="wording_only_proof_invalid",
        )
    replacement_count = 0
    if kind == "markdown-punctuation-only":
        if parsed["punctuation_touches_code_container"]:
            _wording_only_error(
                "punctuation-only scope cannot change a Markdown code container"
            )
        if not _plain_prose_punctuation_change(parsed["change_blocks"]):
            _wording_only_error(
                "punctuation-only scope must change only punctuation on plain prose lines"
            )
    else:
        if parsed["punctuation_touches_code_container"]:
            _wording_only_error(
                "token-replacement scope cannot change a Markdown code container"
            )
        token_pattern = re.compile(re.escape(check["old_token"]))

        def token_continues(character: str) -> bool:
            category = unicodedata.category(character)
            return (
                category[0] in {"L", "M", "N"}
                or category == "Pc"
                or character in {"\u200c", "\u200d"}
            )

        for removed, added in parsed["change_blocks"]:
            if not removed or len(removed) != len(added):
                _wording_only_error(
                    "token-replacement scope contains an add, delete, or unequal change block"
            )
            for old_line, new_line in zip(removed, added, strict=True):
                matches = [
                    match
                    for match in token_pattern.finditer(old_line)
                    if (
                        match.start() == 0
                        or not token_continues(old_line[match.start() - 1])
                    )
                    and (
                        match.end() == len(old_line)
                        or not token_continues(old_line[match.end()])
                    )
                ]
                cursor = 0
                rebuilt_parts: list[str] = []
                for match in matches:
                    rebuilt_parts.extend(
                        (old_line[cursor : match.start()], check["new_token"])
                    )
                    cursor = match.end()
                rebuilt_parts.append(old_line[cursor:])
                replaced_line = "".join(rebuilt_parts)
                if not matches or replaced_line != new_line:
                    _wording_only_error(
                        "token-replacement scope changes bytes outside the named token"
                    )
                replacement_count += len(matches)
        if replacement_count != check["expected_count"]:
            _wording_only_error(
                "token-replacement scope does not reproduce its exact replacement count"
            )

    result_core = {
        "status": "passed",
        "changed_files": parsed["changed_files"],
        "changed_line_count": len(parsed["changed_lines"]),
        "replacement_count": replacement_count,
    }
    scope_sha256 = _canonical_digest(
        {
            "candidate_sha256": packet_hash,
            "check": check,
            **result_core,
        }
    )
    normalized_scope = {
        "status": "passed",
        "check_kind": kind,
        "changed_files": parsed["changed_files"],
        "changed_line_count": len(parsed["changed_lines"]),
        "replacement_count": replacement_count,
        "scope_sha256": scope_sha256,
    }
    if kind == "markdown-token-replacement":
        normalized_scope.update(
            old_token=check["old_token"],
            new_token=check["new_token"],
            expected_count=check["expected_count"],
        )
    return hashlib.sha256(encoded).hexdigest(), normalized_scope


def emit(payload: dict[str, Any], code: int) -> int:
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = GateArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", required=True, choices=("review", "challenge", "complete")
    )
    parser.add_argument("--cwd", required=True)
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
