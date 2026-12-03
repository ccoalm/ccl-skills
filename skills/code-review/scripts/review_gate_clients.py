# Client order and reviewer transport: part of review_gate.py, not a module of
# its own.
#
# review_gate.py reads this file by path and runs it in its own namespace
# (CONTROLLER_PARTS there), so every name below resolves in the controller at
# call time, and a test that replaces one of these names on review_gate reaches
# main(). No module docstring here: it would replace the controller's __doc__,
# which is its --help description. Controller names used here:
#
# - helpers: GateError, load_reviewer_identity;
# - limits: PLACEHOLDER_TEXT;
# - imports: argparse, json, os, subprocess, unicodedata, Any, Path.

from __future__ import annotations


SUPPORTED_CLIENTS = ("claude", "codex", "kimi", "opencode")
# Wrappers whose reply names no model: Claude runs ANTHROPIC_MODEL or its default.
WRAPPERS_WITHOUT_MODEL = ("claude",)



CANDIDATE_LOCAL_CODES = {
    "client_unavailable",
    "quota",
    "rate_limit",
    "timeout",
    "capability_missing",
    "invalid_model_output",
    "auth_unavailable_after_host_retry",
    "host_path_unavailable_after_host_retry",
    "provider_unavailable",
}


CONTROLLER_OWNED_FIELDS = {
    "autonomous_review_allowed",
    "autonomous_review_budget",
    "autonomous_review_index",
    "autonomous_reviews_remaining",
    "candidate_sha256",
    "challenge_budget",
    "challenge_focus",
    "challenge_index",
    "challenge_rounds_remaining",
    "completion_gated",
    "completion_basis",
    "completion_review_result_sha256",
    "decision",
    "delivery",
    "findings_require_implementer_self_review",
    "finding_dispositions_sha256",
    "human_decision_required",
    "native_skill_binding",
    "owner_selection_evidence",
    "owner_selection_source",
    "owner_gaps",
    "observed_skill_usage",
    "predecessor_candidate_sha256",
    "predecessor_chain_id",
    "predecessor_challenge_focuses",
    "predecessor_result_sha256",
    "prior_challenge_focuses",
    "prior_review_result_sha256",
    "residual_risks",
    "resolved_finding_occurrences",
    "review_chain_id",
    "review_chain_tracked",
    "review_depth",
    "review_scope",
    "review_scope_sha256",
    "review_state",
    "self_review_gate",
    "review_context_sha256",
    "review_controller_sha256",
    "review_profile_sha256",
    "wording_only_proof_sha256",
    "wording_only_scope",
    "reviewed_concerns",
    "reviewed_skills",
    "risk_tags",
    "risk_tags_source",
    "selected_attempt_index",
    "selected_skills",
    "selected_skills_sha256",
    "skill_gap_candidates",
    "skill_delivery",
    "skill_usage_evidence",
    "stage",
    "stage_source",
}
# Concern ids reach the result verbatim through the attempt record, and under the
# synthetic slot they are no longer required to equal a known short literal, so
# the id became an unbounded reviewer-controlled string. Bound its shape here, in
# the per-item loop, so both paths carry the same limit rather than only the
# relaxed one. What the bound governs is what may be ACCEPTED: an oversized or
# non-text id cannot become a recorded conclusion. It does not keep the raw
# string out of the attempt record — record_attempt copies the payload verbatim
# and runs before this function, which an earlier version of this comment had
# backwards until a review round checked the order. That is the design: attempt
# records are evidence of what a reviewer actually returned, every field in them
# is unbounded the same way, and truncating one would forge the evidence while
# fixing nothing. This is a structural bound, not a spelling rule — it says
# nothing about which words an id may use, which is the check that repeatedly
# failed as a denylist over an open set.
#
# The character rule is expressed as Unicode general categories rather than
# codepoint comparisons. A first attempt rejected everything below U+0020 plus
# U+007F, which reads like "no control characters" but is only C0: a challenge
# round walked through it with U+0085, and U+2028, the zero-width joiners and
# U+FEFF would have followed. Enumerating codepoints is the same open-set
# denylist in another spelling; the categories are the closed statement of the
# same intent — an id is text, so anything Unicode classifies as a control,
# format, surrogate, private-use, unassigned, or line/paragraph separator
# character is out, whatever its codepoint. Letters and digits in any script
# stay in, because this bounds shape and not vocabulary.
#
# The rejected-category list alone was still a denylist, and a later round
# reached past it with an id of nothing but combining marks — visually empty,
# structurally valid. The load-bearing rule is therefore the positive one: an id
# must contain at least one letter or digit, in any script. That closes the
# class rather than naming its members, and the rejected-category list stays
# only to keep non-text characters out of ids that do carry a letter.
#
# The ceiling is for unbounded strings, not for long ones. It was first set at
# 128, and the first real challenge run after that shipped rejected its own
# reviewer: asked about "ways a registered cleanup could be skipped, run twice,
# or leak a resource when the request is cancelled, times out, or the handler
# raises", the reviewer slugified the focus into a 133-character id and lost a
# complete verdict to invalid_model_output — the exact failure the relaxation
# above exists to prevent, reintroduced by the guard meant to bound it. A focus
# is a sentence and its slug is that sentence, so the ceiling has to clear a
# sentence with room to spare while still refusing a megabyte.
MAX_CONCERN_ID_LENGTH = 512
ALPHANUMERIC_UNICODE_CATEGORIES = frozenset({"L", "N"})
NON_TEXT_UNICODE_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"})


def normalize_family(value: Any) -> str | None:
    """The packet lane's word for the family a name or model id names, from
    reviewer_identity.py (for provider/model, the model part); None if unknown."""
    identity = load_reviewer_identity()
    return identity.packet_word(identity.family(value))


def default_client_family(client: str) -> str | None:
    """The family of a client whose wrapper names no model.

    Claude's wrapper inherits this environment, so the model it runs is
    ANTHROPIC_MODEL when set and otherwise its default, either one resolved
    through the alias override variables (reviewer_identity.claude_env_family;
    unknown is None). The other wrappers name the family of the model they
    launch and refuse a same-family run themselves, so they get none here and
    a reply that names no family is unattributed."""
    if client not in WRAPPERS_WITHOUT_MODEL:
        return None
    identity = load_reviewer_identity()
    family, _ = identity.claude_env_family(os.environ)
    return identity.packet_word(family)


def client_order() -> list[str]:
    raw = os.environ.get("CODE_REVIEW_CLIENT_ORDER")
    if raw is None:
        return list(SUPPORTED_CLIENTS)
    selected = [item.strip().lower() for item in raw.split(",")]
    if not selected or any(not item for item in selected):
        raise GateError("CODE_REVIEW_CLIENT_ORDER contains an empty client")
    if len(selected) != len(set(selected)):
        raise GateError("CODE_REVIEW_CLIENT_ORDER contains duplicate clients")
    unknown = [item for item in selected if item not in SUPPORTED_CLIENTS]
    if unknown:
        raise GateError(f"unknown review client: {unknown[0]}")
    return selected


def decode_wrapper(
    name: str, completed: subprocess.CompletedProcess[bytes]
) -> dict[str, Any]:
    text = completed.stdout.decode("utf-8", "replace").strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = {
            "status": "inconclusive",
            "reason": f"{name} wrapper returned invalid JSON",
            "reason_code": "local_tool_failure",
        }
    if not isinstance(payload, dict):
        payload = {
            "status": "inconclusive",
            "reason": f"{name} wrapper returned a non-object result",
            "reason_code": "local_tool_failure",
        }
    native_skill_binding = payload.get("native_skill_binding")
    for field in CONTROLLER_OWNED_FIELDS:
        payload.pop(field, None)
    # `unavailable` is a wrapper that reviewed the packet without the selected
    # owner skills because the installed registry or plugin could not be used:
    # a valid review with weaker skill evidence, never a refusal.
    if native_skill_binding in {"established", "not_requested", "unavailable"}:
        payload["native_skill_binding"] = native_skill_binding
    payload.setdefault("wrapper_exit_code", completed.returncode)
    return payload


def claude_status(payload: dict[str, Any], mode: str, returncode: int) -> str:
    if payload.get("mode") != mode:
        return "inconclusive"
    if payload.get("status") == "inconclusive":
        return "inconclusive"
    findings = payload.get("findings")
    if returncode == 0 and isinstance(findings, list):
        return "findings" if findings else "passed"
    return "inconclusive"


def normalize_concern_results(
    payload: dict[str, Any],
    required_concerns: list[dict[str, str]],
    *,
    synthetic_slot: bool = False,
) -> list[dict[str, str]] | None:
    raw_results = payload.get("concern_results")
    if not isinstance(raw_results, list):
        return None
    # The id shape bound exists because the relaxation let the reviewer choose
    # the id. An id that exactly matches one the controller put in the profile is
    # not a reviewer choice, so it is exempt: bounding it would reject a reply
    # that correctly echoes an unusual controller-owned id, turning a profile the
    # gate itself built into invalid_model_output.
    controller_owned_ids = {item["id"] for item in required_concerns}
    by_concern: dict[str, str] = {}
    for item in raw_results:
        if not isinstance(item, dict) or set(item) != {"concern", "conclusion"}:
            return None
        concern = item.get("concern")
        conclusion = item.get("conclusion")
        normalized_conclusion = (
            " ".join(conclusion.casefold().split()).strip(" .!?")
            if isinstance(conclusion, str)
            else ""
        )
        if (
            not isinstance(concern, str)
            or not concern.strip()
            or not isinstance(conclusion, str)
            or not conclusion.strip()
            or len(conclusion.strip()) > 2000
            or len(normalized_conclusion) < 20
            or normalized_conclusion in PLACEHOLDER_TEXT
            or concern in by_concern
            or (
                concern not in controller_owned_ids
                and (
                    len(concern) > MAX_CONCERN_ID_LENGTH
                    or not any(
                        unicodedata.category(char)[0]
                        in ALPHANUMERIC_UNICODE_CATEGORIES
                        for char in concern
                    )
                    or any(
                        unicodedata.category(char) in NON_TEXT_UNICODE_CATEGORIES
                        for char in concern
                    )
                )
            )
        ):
            return None
        by_concern[concern] = conclusion.strip()
    required_ids = [item["id"] for item in required_concerns]
    if synthetic_slot and len(required_ids) == 1 and len(by_concern) == 1:
        # Inside the lone synthetic challenge slot, canonicalize the id instead
        # of requiring the reviewer to echo it. The id carries no coverage
        # information when there is exactly one slot, so demanding the literal
        # only tested recall: a reviewer that slugified the supplied focus
        # produced a complete conclusion that was thrown away as
        # invalid_model_output — 3 of one 13-round series, with the same focus
        # string passing in other rounds.
        #
        # Told, not inferred: the flag comes from builds_synthetic_slot at the
        # construction site and defaults to False, so a caller that says nothing
        # gets strict matching. Earlier revisions tried to recover the fact here
        # instead — from the id, the mode, then both — and each time a profile
        # could be posited that satisfied the condition while meaning something
        # else, because the fact does not exist at this layer.
        #
        # Every check in the loop above still applies to the renamed result:
        # single result, unique non-blank id, id length and character class,
        # conclusion length floor and ceiling, non-placeholder. Only the id is
        # rewritten, and only in the result — record_attempt has already copied
        # the reviewer's own id verbatim, so the assigned id and the reported one
        # sit side by side and an auditor can see which is which. Both halves are
        # asserted end to end in test_review_gate.sh.
        #
        # Accepted residual risk: nothing here checks that the conclusion answers
        # the focus. Strict matching never did either — the required ids ship in
        # the packet, so echoing one is free; test_review_gate.sh pins that from
        # the strict side so the limitation cannot be misread as introduced here.
        # No id rule closes it. The candidates are keyword or echo-the-focus
        # checks, denylists over an open set of spellings that three consecutive
        # rounds walked past with padding, capitalization, a hyphen, and a
        # trailing period. The gate keeps the pairing legible instead — the focus
        # string is recorded beside the conclusion — and leaves that judgment to
        # the reader, where it has always been.
        return [
            {"concern": required_ids[0], "conclusion": next(iter(by_concern.values()))}
        ]
    if set(by_concern) != set(required_ids):
        return None
    return [
        {"concern": concern, "conclusion": by_concern[concern]}
        for concern in required_ids
    ]


def record_attempt(
    result: dict[str, Any], client: str, payload: dict[str, Any]
) -> dict[str, Any]:
    attempt = {"client": client, **payload}
    result["attempts"].append(attempt)
    if result["primary"] is None:
        result["primary"] = attempt
    else:
        result["fallbacks"].append(attempt)
        result["fallback_attempt_count"] += 1
    return attempt


def record_skip(
    result: dict[str, Any],
    client: str,
    reason_code: str,
    reason: str,
    stage: str,
) -> None:
    result["skipped_clients"].append(
        {
            "client": client,
            "stage": stage,
            "reason": reason,
            "reason_code": reason_code,
        }
    )


def wrapper_command(
    script_dir: Path,
    client: str,
    args: argparse.Namespace,
    packet_path: Path,
    profile_path: Path,
    timeout_seconds: int,
    skill_registry_root: Path,
    review_skills: list[str],
) -> list[str]:
    command = [str(script_dir / f"{client}_review.sh")]
    if client == "claude":
        command.extend(
            [
                args.mode,
                "--cwd",
                args.cwd,
                "--diff-file",
                str(packet_path),
                "--review-profile-file",
                str(profile_path),
                "--timeout",
                str(timeout_seconds),
            ]
        )
        if args.review_harness:
            command.append("--review-harness")
        if args.host_remediation_attempted:
            command.append("--host-remediation-attempted")
        if args.focus:
            command.extend(["--focus", args.focus])
        if review_skills:
            command.extend(["--skill-registry-root", str(skill_registry_root)])
            for skill_name in review_skills:
                command.extend(["--review-skill", skill_name])
        return command

    command.extend(
        [
            "--implementer-family",
            args.implementer_family,
            "--diff-file",
            str(packet_path),
            "--review-profile-file",
            str(profile_path),
            "--mode",
            args.mode,
            "--timeout",
            str(timeout_seconds),
        ]
    )
    if client in {"kimi", "codex"} and args.host_remediation_attempted:
        command.append("--host-remediation-attempted")
    if args.challenge_classes:
        command.extend(["--challenge-classes", args.challenge_classes])
    if review_skills:
        command.extend(["--skill-registry-root", str(skill_registry_root)])
        for skill_name in review_skills:
            command.extend(["--review-skill", skill_name])
    return command
