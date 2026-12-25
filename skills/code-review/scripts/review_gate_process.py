# Reviewer process supervision and the gate deadline: part of review_gate.py,
# not a module of its own.
#
# review_gate.py reads this file by path and runs it in its own namespace
# (CONTROLLER_PARTS there), so every name below resolves in the controller at
# call time, and a test that replaces run on review_gate reaches git_output and
# main(). No module docstring here: it would replace the controller's __doc__,
# which is its --help description. Controller names used here:
#
# - helpers: GateError, emit, self_review_gate;
# - limits: CONTROLLER_HEADROOM_SECONDS;
# - imports: math, os, signal, subprocess, time, Any, Path.

from __future__ import annotations


def signal_reviewer_process_group(
    process: subprocess.Popen[bytes],
    signal_value: signal.Signals,
    recorded_pgid: int | None = None,
) -> None:
    try:
        os.killpg(process.pid, signal_value)
        return
    except OSError:
        pass
    try:
        os.killpg(os.getpgid(process.pid), signal_value)
        return
    except OSError:
        pass
    if recorded_pgid is not None:
        try:
            os.killpg(recorded_pgid, signal_value)
            return
        except OSError:
            pass
    direct_signal = (
        process.terminate if signal_value == signal.SIGTERM else process.kill
    )
    try:
        direct_signal()
    except OSError:
        pass
    if recorded_pgid is not None:
        try:
            os.killpg(recorded_pgid, signal_value)
        except OSError:
            pass


def run(
    command: list[str],
    cwd: Path | None = None,
    *,
    timeout_seconds: int,
    timeout_reason_code: str = "gate_timeout",
    environment: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as exc:
        raise GateError(
            f"cannot execute {command[0]}: {exc}", "local_tool_failure"
        ) from exc
    recorded_pgid = process.pid
    try:
        stdout, stderr = process.communicate(timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        signal_reviewer_process_group(process, signal.SIGTERM, recorded_pgid)
        try:
            process.communicate(timeout=1)
        except (subprocess.TimeoutExpired, OSError):
            pass
        signal_reviewer_process_group(process, signal.SIGKILL, recorded_pgid)
        try:
            process.communicate(timeout=1)
        except (subprocess.TimeoutExpired, OSError):
            try:
                process.kill()
            except OSError:
                pass
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
            try:
                process.wait(timeout=1)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    process.poll()
                except OSError:
                    pass
        raise GateError(
            (
                "reviewer lane exhausted its bounded wall-clock allowance"
                if timeout_reason_code == "timeout"
                else "review gate exhausted its total wall-clock budget"
            ),
            timeout_reason_code,
        ) from exc
    except OSError as exc:
        raise GateError(
            f"subprocess I/O failed after starting {command[0]}: {exc}",
            "local_process_io_failure",
        ) from exc
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def remaining_gate_seconds(deadline: float) -> int:
    return max(0, math.floor(deadline - time.monotonic()))


def invocation_timeout_seconds(
    requested_timeout: int, remaining_seconds: int, mode: str
) -> int:
    invocation_count = invocation_count_for_mode(mode)
    usable_seconds = max(0, remaining_seconds - CONTROLLER_HEADROOM_SECONDS)
    return min(requested_timeout, usable_seconds // invocation_count)


def invocation_count_for_mode(mode: str) -> int:
    return 1 if mode == "challenge" else 2


def reviewer_lane_timeout_seconds(
    wrapper_timeout: int, remaining_seconds: int, mode: str
) -> int:
    requested_lane_seconds = (
        wrapper_timeout * invocation_count_for_mode(mode) + CONTROLLER_HEADROOM_SECONDS
    )
    return min(remaining_seconds, requested_lane_seconds)


def remaining_preflight_seconds(deadline: float) -> int:
    remaining_seconds = remaining_gate_seconds(deadline)
    if remaining_seconds <= 0:
        raise GateError(
            "review gate exhausted its total wall-clock budget", "gate_timeout"
        )
    return remaining_seconds


def apply_gate_timeout(result: dict[str, Any]) -> None:
    findings = result.get("findings")
    if isinstance(findings, list) and findings:
        result["unbound_findings"] = findings
    result.update(
        status="inconclusive",
        reason="review gate exhausted its total wall-clock budget",
        reason_code="gate_timeout",
        fallback_eligible=False,
        selected_client=None,
        selected_reviewer=None,
        selected_attempt_index=None,
        findings=[],
        concern_results=[],
        reviewed_concerns=[],
        reviewed_skills=[],
        findings_require_implementer_self_review=False,
        human_decision_required=False,
        review_state="self_reviewing",
        completion_gated=True,
        self_review_gate=self_review_gate(
            required_triggers=["post_review_budget_checkpoint"],
            blocks=["external_review", "completion_claim"],
            allowed_next_actions=["deep_self_review", "continue_implementation"],
        ),
        next_action="stop_reviewer_lane",
    )


def emit_with_gate_deadline(
    result: dict[str, Any], exit_code: int, deadline: float
) -> int:
    if time.monotonic() >= deadline:
        apply_gate_timeout(result)
        return emit(result, 2)
    return emit(result, exit_code)
