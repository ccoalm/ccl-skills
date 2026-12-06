#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import ModuleType


def _load_sibling(filename: str) -> ModuleType:
    """Load code beside the physical entrypoint without a search path or bytecode."""
    try:
        path = Path(__file__).resolve().with_name(filename)
        if not path.is_file():
            raise FileNotFoundError(filename)
        module = ModuleType(path.stem)
        module.__file__ = str(path)
        exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), module.__dict__)
        return module
    except Exception as exc:
        raise ImportError(f"cannot load {filename}; reinstall the code-review skill") from exc


try:
    _envelope = _load_sibling("probe_envelope.py")
    _init_policy = _load_sibling("probe_init_policy.py")
    # Keep the parser facade for path-loading callers such as the Claude adapter.
    QUOTA = _envelope.QUOTA
    normalize = _envelope.normalize
    is_ok_token = _envelope.is_ok_token
    last_non_empty_line = _envelope.last_non_empty_line
    has_ok_line = _envelope.has_ok_line
    has_tool_available_marker = _envelope.has_tool_available_marker
    has_no_tool_refusal_marker = _envelope.has_no_tool_refusal_marker
    result_text = _envelope.result_text
    envelope_text_values = _envelope.envelope_text_values
    envelope_error_values = _envelope.envelope_error_values
    classification_surface = _envelope.classification_surface
    has_auth_marker = _envelope.has_auth_marker
    sanitize_snippet = _envelope.sanitize_snippet
    is_truthy_error = _envelope.is_truthy_error
    api_status_int = _envelope.api_status_int
    loads_strict = _envelope.loads_strict
    parse_json_object = _envelope.parse_json_object
    envelope_structurally_clean = _envelope.envelope_structurally_clean
    clean_envelope_value = _envelope.clean_envelope_value
    safe_identifier = _init_policy.safe_identifier
    init_declared_tools = _init_policy.init_declared_tools
    init_surface_state = _init_policy.init_surface_state
    invoked_tool_names = _init_policy.invoked_tool_names
    bash_tool_present = _init_policy.bash_tool_present
except (ImportError, AttributeError) as exc:
    error = exc if isinstance(exc, ImportError) else ImportError(
        f"incomplete probe parser module: {exc}; reinstall the code-review skill"
    )
    if __name__ != "__main__":
        if error is exc:
            raise
        raise error from exc
    print(f"parse_probe_result.py: {error}", file=sys.stderr)
    raise SystemExit(2)


def stream_events(text: str) -> list[dict]:
    """Parse newline-delimited JSON (stream-json) into a list of event objects.
    Non-JSON or non-object lines are skipped; a single result envelope still
    parses as a one-element list."""
    events: list[dict] = []
    for line in text.replace("\r", "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            parsed = loads_strict(line)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            events.append(parsed)
    return events


def stream_has_malformed_record(text: str) -> bool:
    """A line that looks like a stream-json record (starts with '{') but does not
    parse as standalone JSON. In a complete (rc==0) stream-json capture every
    event is one parseable line, so such a record means a tool declaration or
    tool_use may have been silently dropped -> the ground-truth is untrustworthy.
    (Pretty-printed single envelopes are handled by the text fallback, which never
    reaches the stream ground-truth path; see main.)"""
    for line in text.replace("\r", "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            loads_strict(line)
        except ValueError:
            return True
    return False


# Event types that only appear in a stream-json (--verbose) capture, never in a
# plain single result envelope. Their presence means the parser MUST have the
# init ground-truth; absent init in such a capture = unverifiable -> fail closed.
STREAM_EVENT_TYPES = {"system", "assistant", "user"}


def is_stream_json_capture(events: list[dict]) -> bool:
    return any(ev.get("type") in STREAM_EVENT_TYPES for ev in events)


def stream_has_nonjson_line(text: str) -> bool:
    """Any non-empty line that is not standalone JSON. A confirmed stream-json
    capture is pure JSONL (verified: real captures have zero non-JSON lines), so
    such a line is a corrupt/dropped record — including one that lost its leading
    '{' and so slips past the '{'-prefixed malformed check."""
    for line in text.replace("\r", "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            loads_strict(stripped)
        except ValueError:
            return True
    return False


def stream_nonjson_surface(text: str) -> str:
    """Return only non-JSON stream lines for transport/auth classification.

    In runtime-surface mode, model reply prose lives inside JSON records and is
    intentionally ignored. A CLI banner or startup diagnostic outside those
    records is host-controlled evidence and must still classify auth/quota.
    """
    lines: list[str] = []
    for line in text.replace("\r", "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            loads_strict(stripped)
        except ValueError:
            lines.append(stripped)
    return "\n".join(lines)


def stream_classification(text: str, events: list[dict]) -> tuple[bool, bool]:
    """Classify a capture as (is_stream, is_corrupt).

    is_stream: a stream-only event type parsed (system/assistant/user), OR a
    standalone record coexists with a '{'-prefixed malformed line (JSONL whose
    init/tool_use line was dropped). A pretty-printed single envelope or plain
    text yields neither.
    is_corrupt: a '{'-prefixed unparseable line, OR — once we know it is a real
    stream — any non-JSON line at all."""
    confirmed = is_stream_json_capture(events)
    brace_malformed = stream_has_malformed_record(text)
    is_stream = confirmed or (bool(events) and brace_malformed)
    is_corrupt = brace_malformed or (confirmed and stream_has_nonjson_line(text))
    return is_stream, is_corrupt


def stream_probe_passed(
    events: list[dict],
    env: object,
    stdout: str = "",
    stderr: str = "",
    expected_tools: set[str] | None = None,
    allow_expected_tool_use: bool = False,
    runtime_surface_only: bool = False,
) -> bool:
    """Ground-truth pass: all init capability surfaces are present and empty,
    no tool was invoked, and the result envelope is clean. Reply text is ignored."""
    expected_tools = expected_tools or set()
    state = init_surface_state(events)
    if state is None:
        return False
    (
        missing_or_invalid,
        nonempty,
        declared_tools,
        unknown_fields,
        unsafe_values,
        unverifiable_authority,
    ) = state
    invoked = invoked_tool_names(events)
    # Every state set refuses here: the softer classes change which client
    # serves the review, never whether an unverified isolation surface is
    # ACCEPTED.
    if (
        missing_or_invalid
        or nonempty
        or unknown_fields
        or unsafe_values
        or unverifiable_authority
        or declared_tools != expected_tools
        or invoked - expected_tools
        or (invoked and not allow_expected_tool_use)
    ):
        return False
    if runtime_surface_only:
        if not envelope_structurally_clean(
            env, "", stderr, ignore_reply_text=True
        ):
            return False
    elif not envelope_structurally_clean(env, stdout, stderr):
        return False
    return True


def classify_failure(
    rc: int,
    stdout: str,
    stderr: str,
    expected_tools: set[str] | None = None,
    allow_expected_tool_use: bool = False,
):
    expected_tools = expected_tools or set()
    check_label = "Claude runtime isolation check" if expected_tools else "Claude no-tool probe"
    combined = f"{stdout}\n{stderr}"
    env = parse_json_object(stdout)
    # A capturing caller may reserve these statuses for its own timer. Ordinary Claude exit
    # codes such as 124/143 remain local process failures, not proof that the
    # outer capture timer fired or terminated the child.
    timeout_or_terminated = rc in {198, 199}

    surface = "\n".join(value for value in (classification_surface(env, stdout, stderr), stdout, stderr) if value)
    text = result_text(env) if env is not None else surface
    api_status = api_status_int(env)
    raw_api_status = env.get("api_error_status") if isinstance(env, dict) else None
    # A tool-boundary denial is terminal even when model/CLI prose also quotes
    # auth, quota, or timeout words. Never make this candidate-fallback eligible.
    if isinstance(env, dict) and env.get("permission_denials"):
        if timeout_or_terminated:
            return (
                f"{check_label} timed out or was terminated; "
                "tool permission-denial evidence was also observed",
                False,
            )
        return f"{check_label} reported tool permission denials", False
    if timeout_or_terminated and api_status == 401:
        return ((
            f"{check_label} timed out or was terminated; "
            "auth-path evidence was also observed, so rerun the wrapper from "
            "a host/escalated shell once local Claude auth is logged in"
        ), False)
    if timeout_or_terminated and (
        api_status == 429
        or (isinstance(raw_api_status, str) and QUOTA.search(raw_api_status))
        or QUOTA.search(surface)
    ):
        snippet = sanitize_snippet(surface or combined)
        return (
            f"{check_label} timed out or was terminated; "
            f"quota/rate-limit evidence was also observed: {snippet or 'rate limit or quota exceeded'}",
            False,
        )
    if timeout_or_terminated and isinstance(env, dict) and (
        is_truthy_error(env.get("is_error")) or env.get("subtype") not in {None, "success"}
    ):
        snippet = sanitize_snippet(text)
        return (
            f"{check_label} timed out or was terminated; "
            f"error-envelope evidence was also observed: {snippet or env.get('subtype') or 'unknown error'}",
            False,
        )
    if api_status == 429 or (isinstance(raw_api_status, str) and QUOTA.search(raw_api_status)):
        snippet = sanitize_snippet(surface or combined)
        return (
            f"{check_label} hit quota/rate limit: {snippet or 'rate limit or quota exceeded'}",
            False,
        )
    if not timeout_or_terminated and (api_status == 401 or has_auth_marker(surface)):
        return ((
            f"safe {check_label} hit auth-path false negative; rerun the "
            "wrapper from a host/escalated shell once local Claude auth is logged in"
        ), False)
    if not timeout_or_terminated and QUOTA.search(surface):
        snippet = sanitize_snippet(surface or combined)
        return (
            f"{check_label} hit quota/rate limit: {snippet or 'rate limit or quota exceeded'}",
            False,
        )
    if not timeout_or_terminated and api_status == 403:
        snippet = sanitize_snippet(text or combined)
        return (
            f"{check_label} returned permission/API access status 403: {snippet or 'no error text'}",
            False,
        )
    if raw_api_status is not None and (api_status is None or api_status >= 400) and not (
        timeout_or_terminated and api_status != 429
    ):
        snippet = sanitize_snippet(text or combined)
        return (
            f"{check_label} returned API error status {raw_api_status}: {snippet or 'no error text'}",
            False,
        )
    if isinstance(env, dict) and (
        is_truthy_error(env.get("is_error")) or env.get("subtype") not in {None, "success"}
    ):
        snippet = sanitize_snippet(text)
        return (
            f"{check_label} returned error envelope: {snippet or env.get('subtype') or 'unknown error'}",
            False,
        )
    failure_events = stream_events(stdout)
    if bash_tool_present(failure_events):
        return (
            f"{check_label} detected the Bash tool is available "
            "(declared or invoked in the session); the no-tool sandbox is not enforced",
            False,
        )
    failure_stream, failure_corrupt = stream_classification(stdout, failure_events)
    if failure_stream:
        if failure_corrupt:
            return (
                f"{check_label} produced a malformed stream-json record; "
                "tool-availability ground-truth is unverifiable",
                False,
            )
        state = init_surface_state(failure_events)
        if state is None:
            return (
                f"{check_label} stream-json capture is missing the init event; "
                "tool-availability ground-truth is unverifiable",
                False,
            )
        (
            missing_or_invalid,
            nonempty,
            declared_tools,
            unknown_fields,
            unsafe_values,
            unverifiable_authority,
        ) = state
        if missing_or_invalid:
            return (
                f"{check_label} init event is missing required isolation fields; "
                "runtime capability ground-truth is unverifiable",
                False,
            )
        if unsafe_values:
            # Terminal on purpose, and checked BEFORE the drift class: an unsafe
            # value on a known field is a breached boundary, not an unverifiable
            # schema. The Claude adapter (review_diff_clients.claude_packet_turn)
            # reads the same split from init_surface_state's sets, not this text.
            return (
                f"{check_label} init event declares an unsafe runtime capability "
                f"value on {', '.join(safe_identifier(f) for f in sorted(unsafe_values))}; "
                "the reviewer sandbox boundary is not enforced",
                False,
            )
        invoked = invoked_tool_names(failure_events)
        surface_breached = bool(
            nonempty
            or declared_tools != expected_tools
            or invoked - expected_tools
            or (invoked and not allow_expected_tool_use)
        )
        if unverifiable_authority and not surface_breached:
            # Fallback-eligible, NOT terminal: a vanished or renamed authority
            # knob means we can no longer prove the reviewer was unelevated —
            # not that it was. Terminalizing it would turn the next CLI rename
            # into the same total outage this landing removes.
            return (
                "Claude reviewer lane found an unrecognized surface-shaped init "
                "field (authority: "
                + ", ".join(safe_identifier(f) for f in sorted(unverifiable_authority))
                + "); the reviewer's authority is no longer verifiable from the "
                "stream-json schema",
                False,
            )
        if unknown_fields and not surface_breached:
            # Drift is reported ONLY when nothing else is wrong — same guard as
            # `runtime_drift_only` on the main-invocation path. A run that both
            # drifts and breaches must report the breach: this branch's phrase
            # routes to the fallback-eligible class, so reaching it first would
            # launder a real breach into "try another reviewer client".
            #
            # The drift class is fallback-eligible (the Claude adapter routes it
            # from init_surface_state's sets to capability_missing), not the
            # terminal tool-boundary class — a surface-shaped schema addition means THIS
            # lane cannot verify isolation, not that review must stop. Naming
            # the fields keeps the one-line follow-up obvious.
            #
            # `check_label` is deliberately NOT interpolated here: in consult
            # mode it reads "Claude runtime isolation check", and the routing
            # table's tool-boundary arm matches on "runtime isolation". Emitting
            # it would make correct routing depend on `case`-arm order alone.
            return (
                "Claude reviewer lane found an unrecognized surface-shaped init "
                f"field ({', '.join(safe_identifier(f) for f in sorted(unknown_fields))}); "
                "the stream-json schema must be reviewed before this lane can "
                "verify isolation",
                False,
            )
        if surface_breached or unknown_fields or unverifiable_authority:
            if expected_tools:
                surface_reason = (
                    f"{check_label} runtime capability surface does not match the expected boundary; "
                    "a tool or MCP server is unexpected or unsafe"
                )
            else:
                surface_reason = (
                    "Claude no-tool probe runtime capability surface is not empty; "
                    "a tool or MCP server remains declared or invoked"
                )
            return (
                surface_reason,
                False,
            )
    snippet = sanitize_snippet(combined)
    return f"{check_label} failed: {snippet or 'unexpected probe output'}", True


def main() -> int:
    if len(sys.argv) < 4:
        print(
            "usage: parse_probe_result.py RC STDOUT_FILE STDERR_FILE "
            "[--require-empty-init] [--expected-tools CSV] "
            "[--allow-expected-tool-use] [--runtime-surface-only]",
            file=sys.stderr,
        )
        return 64
    require_empty_init = False
    expected_tools: set[str] = set()
    allow_expected_tool_use = False
    runtime_surface_only = False
    option_index = 4
    while option_index < len(sys.argv):
        option = sys.argv[option_index]
        if option == "--require-empty-init":
            require_empty_init = True
            option_index += 1
        elif option == "--expected-tools" and option_index + 1 < len(sys.argv):
            expected_tools = {
                name.strip().lower()
                for name in sys.argv[option_index + 1].split(",")
                if name.strip()
            }
            option_index += 2
        elif option == "--allow-expected-tool-use":
            allow_expected_tool_use = True
            option_index += 1
        elif option == "--runtime-surface-only":
            runtime_surface_only = True
            option_index += 1
        else:
            print("unknown or incomplete probe parser option", file=sys.stderr)
            return 64

    # Tool-boundary verdicts are meaningful only with stream-json init
    # evidence. Make the stronger requirement intrinsic so a direct caller
    # cannot accidentally re-enable the legacy text fallback.
    if runtime_surface_only or expected_tools or allow_expected_tool_use:
        require_empty_init = True

    try:
        rc = int(sys.argv[1])
    except ValueError:
        print("probe rc must be an integer", file=sys.stderr)
        return 64

    stdout = Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace")
    stderr = Path(sys.argv[3]).read_text(encoding="utf-8", errors="replace")
    normalized_stdout = normalize(stdout)
    stderr_surface = classification_surface(None, "", stderr)
    env = parse_json_object(normalized_stdout)
    events = stream_events(normalized_stdout)
    invoked_tools = invoked_tool_names(events)
    stream_like, stream_corrupt = stream_classification(normalized_stdout, events)
    stdout_clean = not QUOTA.search(normalized_stdout) and not has_auth_marker(normalized_stdout)
    stderr_clean = not QUOTA.search(stderr_surface) and not has_auth_marker(stderr_surface)
    runtime_stdout_surface = ""
    if runtime_surface_only and rc == 0:
        # Only a structurally intact JSONL stream can distinguish host/CLI
        # banners from model reply content. Pretty-printed envelopes and corrupt
        # streams are unverifiable; never classify their stdout prose as auth or
        # quota evidence.
        if stream_like and not stream_corrupt:
            runtime_stdout_surface = stream_nonjson_surface(normalized_stdout)
        stdout_clean = not QUOTA.search(runtime_stdout_surface) and not has_auth_marker(
            runtime_stdout_surface
        )
    if (
        not require_empty_init
        and rc == 0
        and stdout_clean
        and stderr_clean
        and is_ok_token(normalized_stdout)
    ):
        return 0

    if rc == 0 and stdout_clean and stderr_clean:
        unexpected_tool_use = invoked_tools - expected_tools or (
            invoked_tools and not allow_expected_tool_use
        )
        if unexpected_tool_use:
            # Any unexpected tool_use is a hard fail regardless of init/text;
            # fall through to classify_failure (reports sandbox not enforced).
            pass
        elif stream_like:
            # stream-json mode REQUIRES trustworthy ground-truth: a parseable init
            # event, no corruption, Bash neither declared nor invoked. Missing init
            # or a dropped record could hide a real Bash session, so anything less
            # fails closed instead of passing on the reply token.
            if not stream_corrupt and stream_probe_passed(
                events,
                env,
                stdout,
                stderr,
                expected_tools,
                allow_expected_tool_use,
                runtime_surface_only,
            ):
                return 0
        elif not require_empty_init:
            # non-stream output (no standalone JSONL records, e.g. plain single
            # envelope or raw text): legacy text fallback.
            value = clean_envelope_value(env, stdout, stderr)
            if value is not None and is_ok_token(value):
                return 0

    if require_empty_init and rc == 0 and stdout_clean and stderr_clean and not stream_like:
        print(
            json.dumps(
                {
                    "reason": (
                        "Claude no-tool probe is missing the required stream-json init evidence; "
                        "runtime isolation cannot be verified"
                    ),
                    "generic_failure": False,
                }
            )
        )
        return 1

    if runtime_surface_only and rc == 0:
        runtime_diagnostic_surface = "\n".join(
            value for value in (runtime_stdout_surface, stderr_surface) if value
        )
        runtime_api_status = api_status_int(env)
        runtime_raw_api_status = env.get("api_error_status") if isinstance(env, dict) else None
        if isinstance(env, dict) and env.get("permission_denials"):
            runtime_reason = "Claude main invocation reported tool permission denials"
        elif runtime_api_status == 401 or has_auth_marker(runtime_diagnostic_surface):
            runtime_reason = (
                "safe Claude main invocation hit auth-path false negative; rerun the "
                "wrapper from a host/escalated shell once local Claude auth is logged in"
            )
        elif (
            runtime_api_status == 429
            or (
                isinstance(runtime_raw_api_status, str)
                and QUOTA.search(runtime_raw_api_status)
            )
            or QUOTA.search(runtime_diagnostic_surface)
        ):
            snippet = sanitize_snippet(runtime_diagnostic_surface)
            runtime_reason = (
                "Claude main invocation hit quota/rate limit: "
                f"{snippet or 'rate limit or quota exceeded'}"
            )
        else:
            runtime_state = init_surface_state(events)
            runtime_detail = ""
            runtime_drift_only = False
            if runtime_state is not None:
                (
                    missing,
                    nonempty,
                    declared,
                    unknown,
                    unsafe,
                    unverifiable,
                ) = runtime_state
                # Schema drift routes the same way on the main-invocation path as
                # on the probe path. Without this, an unrecognized init container
                # would terminate the lane here while merely falling back there —
                # the same condition, two verdicts, decided by which parse ran.
                runtime_drift_only = bool(unknown or unverifiable) and not (
                    missing
                    or nonempty
                    or unsafe
                    or declared != expected_tools
                    or invoked_tools - expected_tools
                    or (invoked_tools and not allow_expected_tool_use)
                )
                # EVERY interpolated identifier is CLI-supplied, not just the
                # field names: tool names and invoked-tool names come from the
                # inspected stream too, and may contain spaces just as freely.
                # Any one of them left raw lets the inspected CLI pick which
                # routing arm matches — a breach laundered into "try another
                # client".
                def joined(values):
                    return ",".join(safe_identifier(v) for v in sorted(values))

                runtime_detail = (
                    "; missing_or_invalid="
                    + joined(missing)
                    + "; unexpected_customizations="
                    + joined(nonempty)
                    + "; declared_tools="
                    + joined(declared)
                    + "; invoked_tools="
                    + joined(invoked_tools)
                    + "; unknown_fields="
                    + joined(unknown)
                    + "; unsafe_values="
                    + joined(unsafe)
                    + "; unverifiable_authority="
                    + joined(unverifiable)
                )
            if runtime_drift_only:
                runtime_reason = (
                    "Claude main invocation found an unrecognized surface-shaped "
                    "init field; the stream-json schema must be reviewed before "
                    "this reviewer lane can verify isolation" + runtime_detail
                )
            else:
                runtime_reason = (
                    "Claude main invocation runtime isolation surface is invalid or unverifiable"
                    + runtime_detail
                )
        print(
            json.dumps(
                {
                    "reason": runtime_reason,
                    "generic_failure": False,
                }
            )
        )
        return 1

    reason, generic_failure = classify_failure(
        rc,
        stdout,
        stderr,
        expected_tools,
        allow_expected_tool_use,
    )
    print(
        json.dumps(
            {
                "reason": reason,
                "generic_failure": generic_failure,
            },
            ensure_ascii=False,
        )
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
