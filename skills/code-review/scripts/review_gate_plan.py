# Review-plan, chain and completion validation: part of review_gate.py, not a
# module of its own.
#
# review_gate.py reads this file by path and runs it in its own namespace
# (CONTROLLER_PARTS there), so every name below resolves in the controller at
# call time. No module docstring here: it would replace the controller's
# __doc__, which is its --help description. Controller names used here:
#
# - helpers: CompletionFindingsError, GateError, read_bounded_regular_file;
# - limits: MAX_PLAN_BYTES, MAX_RESULT_BYTES;
# - imports: argparse, hashlib, json, unicodedata, Any, Path.

from __future__ import annotations


def _bounded_text(
    value: Any, field: str, *, minimum: int = 1, maximum: int = 4000
) -> str:
    if not isinstance(value, str):
        raise GateError(f"{field} must be a string")
    normalized = value.strip()
    if len(normalized) < minimum or len(normalized) > maximum:
        raise GateError(
            f"{field} must contain between {minimum} and {maximum} characters"
        )
    try:
        normalized.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise GateError(
            f"{field} contains a lone surrogate at character {exc.start}"
        ) from exc
    return normalized


def _load_review_plan(path_value: str) -> dict[str, Any]:
    encoded = read_bounded_regular_file(
        path_value,
        label="--review-plan-file",
        maximum=MAX_PLAN_BYTES,
        regular_error="--review-plan-file must be a regular non-linked file",
        oversized_error="--review-plan-file exceeds 32000 bytes",
    )
    try:
        payload = json.loads(encoded.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f"--review-plan-file is not valid UTF-8 JSON: {exc}") from exc
    required = {"intent", "acceptance", "self_review", "evidence"}
    if not isinstance(payload, dict) or set(payload) != required:
        raise GateError(
            "--review-plan-file must contain exactly intent, acceptance, self_review, evidence"
        )
    return payload


def _default_review_plan(concern_pairs: list[tuple[str, str]]) -> dict[str, Any]:
    """Synthesize a schema-valid plan when no ``--review-plan-file`` was supplied.

    The candidate diff is the review scope; there is no implementer-authored
    intent or per-owner self-review. The result is stamped
    ``review_plan_source: derived-default`` so a ceremony-free review is never
    mistaken for a hand-attested one. Owner *selection* from changed paths is
    unaffected; only the hand-authored attestation ceremony is skipped.
    """

    evidence_id = "derived-default-review-packet"
    return {
        "intent": (
            "Derived default review of the frozen candidate diff; no "
            "implementer-authored review plan was supplied."
        ),
        "acceptance": [
            "No blocking correctness, security, contract, or data-safety "
            "regression is present in the frozen candidate diff."
        ],
        "evidence": [
            {
                "id": evidence_id,
                "result": (
                    "Derived default plan: the frozen candidate diff is the review "
                    "scope; no implementer intent or self-review was supplied."
                ),
            }
        ],
        "self_review": [
            {
                "concern": concern_id,
                "conclusion": (
                    "Derived default: no implementer self-review was supplied for "
                    "this concern; the reviewer inspects the frozen diff directly."
                ),
                "evidence_refs": [evidence_id],
            }
            for concern_id, _ in concern_pairs
        ],
    }


def _canonical_digest(value: Any) -> str:
    """Stable digest of a JSON-representable value."""
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def _review_scope_digest(scope: Any) -> str | None:
    """Canonical digest of a review scope, or None when it is not representable.

    Emission and verification share this helper so a serialization drift cannot
    turn every tracked prior result into a false rejection.
    """
    if not isinstance(scope, dict):
        return None
    try:
        encoded = json.dumps(
            scope,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(encoded).hexdigest()


def _canonical_review_scope(profile: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the canonical review scope from an already-built profile.

    Intent and acceptance are bound by digest, never by value: the result
    envelope is logged, archived, and shared independently of the review plan,
    so embedding raw plan text would disclose task material the envelope never
    carried before. Digests bind the same scope without that disclosure, and
    they keep the envelope bounded regardless of plan size.

    The scope is NOT stored on the profile, whose prompt budget is bounded by
    MAX_PROFILE_BYTES. Rebuilding here keeps the result envelope self-verifying,
    and the digest self-check fails closed if this reconstruction ever drifts
    from the emission-side literal.
    """
    scope = {
        "schema_version": 3,
        "intent_sha256": _canonical_digest(profile["intent"]),
        "acceptance_sha256": _canonical_digest(profile["acceptance"]),
        "stage": profile["stage"],
        "review_depth": profile["review_depth"],
        "risk_tags": profile["risk_tags"],
        "challenge_budget": profile["challenge_budget"],
        "wording_only_proof_sha256": profile["wording_only_proof_sha256"],
        "wording_only_scope_sha256": (
            _canonical_digest(profile["wording_only_scope"])
            if profile["wording_only_scope"] is not None
            else None
        ),
    }
    if _review_scope_digest(scope) != profile["review_scope_sha256"]:
        raise GateError(
            "review scope reconstruction does not reproduce its recorded digest",
            "local_tool_failure",
        )
    return scope


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _load_prior_review_result(
    path_value: str, expected_index: int, *, strict_json: bool = False
) -> tuple[dict[str, Any], str]:
    source = Path(path_value)
    if not source.is_absolute():
        raise GateError(
            "--prior-review-result-file must be absolute", "review_chain_invalid"
        )
    try:
        encoded = read_bounded_regular_file(
            source,
            label=f"prior review result {expected_index}",
            maximum=MAX_RESULT_BYTES,
            regular_error=(
                f"prior review result {expected_index} is not a bounded regular JSON file"
            ),
            oversized_error=(
                f"prior review result {expected_index} is not bounded JSON"
            ),
            reason_code="review_chain_invalid",
        )
        payload = json.loads(
            encoded.decode("utf-8"),
            object_pairs_hook=_unique_json_object if strict_json else None,
        )
    except GateError:
        raise
    except (UnicodeError, ValueError) as exc:
        raise GateError(
            f"cannot read prior review result {expected_index}: {exc}",
            "review_chain_invalid",
        ) from exc
    if len(encoded) > MAX_RESULT_BYTES or not isinstance(payload, dict):
        raise GateError(
            f"prior review result {expected_index} is not bounded JSON",
            "review_chain_invalid",
        )
    return payload, hashlib.sha256(encoded).hexdigest()


def _stable_binding_matches(
    prior: dict[str, Any],
    review_controller_sha256: str,
    owner_selection_source: str,
    selected_skill_names: list[str],
    selected_skills_sha256: str,
) -> bool:
    return (
        prior.get("review_controller_sha256") == review_controller_sha256
        and prior.get("owner_selection_source") == owner_selection_source
        and prior.get("selected_skills") == selected_skill_names
        and prior.get("selected_skills_sha256") == selected_skills_sha256
    )


def _validate_chain_succession(
    path_value: str,
    *,
    review_chain_id: str,
    challenge_budget: int,
    review_scope_sha256: str,
    stage: str,
    review_depth: str,
    risk_tags: list[str],
    candidate_hash: str,
    review_controller_sha256: str,
    owner_selection_source: str,
    selected_skill_names: list[str],
) -> dict[str, Any]:
    """Validate the terminal receipt of the chain this one succeeds.

    A fix that edits the reviewed owner package moves ``selected_skills_sha256``
    and ends its chain by construction, so the post-fix candidate can never be
    challenged inside that chain. Succession carries the ended chain forward:
    every binding must still hold EXCEPT the owner-package digest whose move is
    the reason the chain ended, and the candidate MUST have moved — a succession
    whose candidate is unchanged is a repeat round wearing a new chain id.
    """

    def reject(reason: str) -> None:
        raise GateError(f"chain succession {reason}", "review_chain_invalid")

    prior, result_hash = _load_prior_review_result(path_value, 1)
    if prior.get("predecessor_chain_id") is not None:
        reject("predecessor is itself a succession round; succession does not compose")
    prior_budget = prior.get("challenge_budget")
    prior_mode = prior.get("mode")
    if (
        prior.get("schema_version") != 3
        or prior_mode not in ("review", "challenge")
        or prior.get("status") not in ("passed", "findings")
        or prior.get("review_chain_tracked") is not True
        or not isinstance(prior_budget, int)
        or isinstance(prior_budget, bool)
        or prior_budget < 1
    ):
        reject("predecessor is not a tracked review or challenge receipt")
    # Terminality is the receipt's own arithmetic, not just its index: a forged
    # receipt can carry a terminal index while every other field still says the
    # chain has rounds left.
    #
    # A chain ends where the candidate moves, and a fix applied straight after the
    # REVIEW moves the owner digest exactly as one applied after the challenge
    # does, so a review can be the last round its chain ever had. Requiring a
    # challenge receipt here did not protect the landing candidate -- the
    # succession challenge binds that either way -- it only forced the challenge to
    # be spent on a candidate the author had already decided to replace. The one
    # class this stops owing is a challenge on a candidate that will never land,
    # which carries no evidence about what does. Everything else is unchanged: the
    # candidate must still have moved, succession still does not compose, and the
    # per-chain budget is untouched (this path spends fewer rounds, never more).
    if prior_mode == "challenge":
        chain_ended = (
            prior.get("autonomous_review_index") == prior_budget + 1
            and prior.get("challenge_index") == prior_budget
            and prior.get("autonomous_reviews_remaining") == 0
            and prior.get("autonomous_review_allowed") is False
        )
    else:
        # The review is round 1 with its chain's challenge still unspent -- as the
        # receipt itself reports it. This is a FORGERY guard, not a history check:
        # a genuine round-1 review reads the same whether its chain later ran a
        # challenge or not, because a stateless controller sees only the receipt it
        # is handed. A caller who spent the challenge and presents only the review
        # is therefore accepted here, and the successor inherits no challenge
        # focuses, so a focus that chain really did spend can be spent again. That
        # is the same omitted-history boundary the rest of this contract states,
        # and the closeout validator's ordered receipt set is where a retained
        # challenge receipt would show it; nothing at this call site can close it.
        chain_ended = (
            prior.get("autonomous_review_index") == 1
            and prior.get("challenge_index") == 0
            and prior.get("autonomous_reviews_remaining") == prior_budget
            and prior.get("autonomous_review_allowed") is True
        )
    if not chain_ended:
        reject("predecessor is not its chain's terminal round")
    predecessor_chain_id = prior.get("review_chain_id")
    if not isinstance(predecessor_chain_id, str) or not predecessor_chain_id.strip():
        reject("predecessor carries no chain id")
    # A succession opens a second chain, so the chain it opens cannot be the chain
    # it succeeds: reusing the id would let one chain keep succeeding itself, and
    # every succession is a round the per-chain budget did not authorize. The
    # closeout validator refuses this too, but only for a lane it reads whole --
    # the controller mints one receipt at a time, and a caller that never closes a
    # ledger never reaches that check. Refuse where the receipt is made.
    if predecessor_chain_id == review_chain_id:
        reject("may not succeed its own chain")
    if _review_scope_digest(prior.get("review_scope")) != prior.get(
        "review_scope_sha256"
    ):
        reject("predecessor carries a scope digest its own recorded scope does not produce")
    if prior.get("review_scope_sha256") != review_scope_sha256:
        reject("predecessor was reviewed under a different scope")
    if (
        prior.get("stage") != stage
        or prior.get("review_depth") != review_depth
        or prior.get("risk_tags") != risk_tags
        or prior_budget != challenge_budget
    ):
        reject("predecessor carries the current scope digest with contradicting scope fields")
    if (
        prior.get("review_controller_sha256") != review_controller_sha256
        or prior.get("owner_selection_source") != owner_selection_source
        or prior.get("selected_skills") != selected_skill_names
    ):
        reject("predecessor does not preserve the controller and owner selection")
    prior_candidate_hash = prior.get("candidate_sha256")
    # The predecessor's packet is NOT required to equal its candidate: a round
    # that answered an evidence-gap finding read a wider packet, and its receipt
    # records both. What must be one frozen thing is the candidate.
    if not isinstance(prior_candidate_hash, str) or len(prior_candidate_hash) != 64:
        reject("predecessor does not bind one frozen candidate")
    if prior_candidate_hash == candidate_hash:
        reject("candidate has not moved, so this is a repeat round rather than a succession")
    focuses: list[str] = []
    for value in [
        *(prior.get("prior_challenge_focuses") or []),
        prior.get("challenge_focus"),
    ]:
        if isinstance(value, str) and value.strip():
            focuses.append(value)
    return {
        "chain_id": predecessor_chain_id,
        "result_sha256": result_hash,
        "candidate_sha256": prior_candidate_hash,
        "focuses": focuses,
        # The budget is one review plus one challenge, so a fix ends the chain and the
        # second findings round lands HERE rather than in-chain. Carrying the ended
        # chain's verdict is what lets the recurrence be counted at all.
        "returned_findings": prior.get("status") == "findings",
    }



def validate_completion_checkpoint(
    args: argparse.Namespace,
    packet_hash: str,
    profile: dict[str, Any],
    *,
    original_round: bool = False,
) -> tuple[str, dict[str, Any]]:
    try:
        prior, result_hash = _load_prior_review_result(
            args.completion_review_result_file, 1, strict_json=original_round
        )
    except GateError as exc:
        raise GateError(exc.reason, "completion_checkpoint_invalid") from exc
    prior_gate = prior.get("self_review_gate")
    expected_autonomous_budget = profile["challenge_budget"] + 1
    prior_chain_tracked = prior.get("review_chain_tracked") is True
    prior_chain_id = prior.get("review_chain_id")
    prior_scope_hash = prior.get("review_scope_sha256")
    prior_result_hashes = prior.get("prior_review_result_sha256")
    prior_challenge_focuses = prior.get("prior_challenge_focuses")
    prior_autonomous_index = prior.get("autonomous_review_index")
    valid_autonomous_index = (
        isinstance(prior_autonomous_index, int)
        and not isinstance(prior_autonomous_index, bool)
        and 1 <= prior_autonomous_index <= expected_autonomous_budget
    )
    expected_autonomous_remaining = (
        expected_autonomous_budget - prior_autonomous_index
        if valid_autonomous_index
        else None
    )
    expected_autonomous_allowed = (
        expected_autonomous_remaining > 0
        if expected_autonomous_remaining is not None
        else None
    )
    final_round_checkpoint = (
        prior.get("next_action") == "deep_self_review_before_completion"
        and expected_autonomous_remaining == 0
        and expected_autonomous_allowed is False
        and isinstance(prior_gate, dict)
        and prior_gate.get("required") is True
        and prior_gate.get("required_triggers") == ["before_completion_claim"]
    )
    early_challenge_checkpoint = (
        prior.get("mode") == "challenge"
        and prior.get("next_action") == "orchestrator_verify_history"
        and isinstance(prior_gate, dict)
        and prior_gate.get("required") is False
    )
    findings_checkpoint = (
        prior.get("status") == "findings"
        and prior.get("next_action") in (
            "implementer_self_review", "triage_findings_and_continue_independent_work"
        )
        and isinstance(prior_gate, dict)
        and prior_gate.get("required") is True
        and isinstance(prior_gate.get("required_triggers"), list)
        and "findings_returned" in prior_gate["required_triggers"]
    )
    if (
        prior.get("schema_version") != 3
        or prior.get("mode") not in ("review", "challenge")
        or (
            prior.get("mode") == "challenge"
            and prior.get("review_chain_tracked") is not True
        )
        or not (
            (prior.get("status") == "passed" and prior.get("findings") == [])
            or (prior.get("status") == "findings"
                and isinstance(prior.get("findings"), list) and prior["findings"])
        )
        or prior.get("candidate_sha256") != profile["candidate_sha256"]
        or prior.get("stage") != profile["stage"]
        or prior.get("review_depth") != profile["review_depth"]
        or prior.get("risk_tags") != profile["risk_tags"]
        or prior.get("risk_tags_source") != "caller-declared"
        or not isinstance(prior.get("challenge_budget"), int)
        or isinstance(prior.get("challenge_budget"), bool)
        or prior.get("challenge_budget") != profile["challenge_budget"]
        or not isinstance(prior_scope_hash, str)
        or len(prior_scope_hash) != 64
        or prior_scope_hash != profile["review_scope_sha256"]
        or _review_scope_digest(prior.get("review_scope")) != prior_scope_hash
        or prior.get("autonomous_review_budget") != expected_autonomous_budget
        or not valid_autonomous_index
        or prior.get("autonomous_reviews_remaining") != expected_autonomous_remaining
        or prior.get("autonomous_review_allowed") is not expected_autonomous_allowed
        or not isinstance(prior_challenge_focuses, list)
        or len(prior_challenge_focuses) != max(prior_autonomous_index - 2, 0)
        or any(
            not isinstance(focus, str) or not focus.strip()
            for focus in prior_challenge_focuses
        )
        or (
            prior_chain_tracked
            and (
                not isinstance(prior_chain_id, str)
                or not prior_chain_id
                or not isinstance(prior_result_hashes, list)
                or len(prior_result_hashes) != prior_autonomous_index - 1
            )
        )
        or (
            not prior_chain_tracked
            and (
                prior.get("mode") != "review"
                or profile["challenge_budget"] != 0
                or prior_chain_id is not None
                or prior_result_hashes != []
            )
        )
        or not _stable_binding_matches(
            prior,
            profile["review_controller_sha256"],
            profile["owner_selection_source"],
            [item["name"] for item in profile["selected_skills"]],
            profile["selected_skills_sha256"],
        )
        or prior.get("completion_gated") is not True
        or "wording_only_proof_sha256" not in prior
        or prior["wording_only_proof_sha256"] is not None
        or "wording_only_scope" not in prior
        or prior["wording_only_scope"] is not None
        or not (original_round or final_round_checkpoint or early_challenge_checkpoint or findings_checkpoint)
    ):
        raise GateError(
            "completion review result does not bind a passed exact candidate awaiting deep self-review",
            "completion_checkpoint_invalid",
        )
    if prior["status"] == "findings" and not original_round:
        raise CompletionFindingsError(
            "exact-candidate findings require complete source-refutation dispositions"
        )
    return result_hash, prior


def validate_finding_dispositions(
    args: argparse.Namespace,
    packet_hash: str,
    profile: dict[str, Any],
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    # These checks bind accountable local source reasoning to immutable receipt
    # occurrences. They validate structure and provenance, not that reasoning's truth.
    paths = [*args.prior_review_result_file, args.completion_review_result_file]
    if not 2 <= len(paths) <= profile["challenge_budget"] + 1:
        raise CompletionFindingsError("source refutation requires the full review-then-challenge chain")
    receipt_hashes: list[str] = []
    focuses: list[str] = []
    occurrences: list[dict[str, str]] = []
    seen_occurrences: set[tuple[str, str]] = set()
    chain_id = None
    for index, path in enumerate(paths, 1):
        round_args = argparse.Namespace(**vars(args))
        round_args.completion_review_result_file = path
        receipt_hash, receipt = validate_completion_checkpoint(
            round_args, packet_hash, profile, original_round=True
        )
        if index == 1:
            chain_id = receipt.get("review_chain_id")
        challenge_index = receipt.get("challenge_index")
        expected_review_state = (
            "post_review_budget"
            if receipt["status"] == "findings" and receipt["autonomous_reviews_remaining"] == 0
            else "findings_pending"
            if receipt["status"] == "findings"
            else "reviewed"
        )
        receipt_gate = receipt.get("self_review_gate")
        if (
            receipt.get("mode") != ("review" if index == 1 else "challenge")
            or receipt.get("review_chain_tracked") is not True
            or receipt.get("review_chain_id") != chain_id
            or receipt.get("autonomous_review_index") != index
            or type(challenge_index) is not int
            or challenge_index != index - 1
            or receipt.get("challenge_rounds_remaining") != profile["challenge_budget"] - challenge_index
            or receipt.get("prior_review_result_sha256") != receipt_hashes
            or receipt.get("prior_challenge_focuses") != focuses
            or receipt.get("review_state") != expected_review_state
            or receipt.get("human_decision_required") is not (expected_review_state == "post_review_budget")
            or (
                receipt["status"] == "findings"
                and (
                    not isinstance(receipt_gate, dict)
                    or receipt_gate.get("required") is not True
                    or not isinstance(receipt_gate.get("required_triggers"), list)
                    or "findings_returned" not in receipt_gate["required_triggers"]
                )
            )
            or any(receipt.get(key) is not None for key in (
                "predecessor_chain_id", "predecessor_result_sha256", "predecessor_candidate_sha256"
            ))
            or receipt.get("predecessor_challenge_focuses") not in (None, [])
        ):
            raise CompletionFindingsError("source refutation requires original contiguous normal-chain receipts")
        focus = receipt.get("challenge_focus")
        if index > 1:
            if not isinstance(focus, str) or not focus.strip() or focus in focuses:
                raise CompletionFindingsError("source refutation requires distinct recorded challenge focuses")
            focuses.append(focus)
        elif focus is not None:
            raise CompletionFindingsError("initial review cannot carry a challenge focus")
        for finding in receipt["findings"]:
            if (
                not isinstance(finding, dict)
                or finding.get("severity") not in ("P0", "P1", "P2")
                or type(finding.get("line")) is not int
                or finding["line"] < 1
                or any(not isinstance(finding.get(key), str) or not finding[key].strip()
                       for key in ("file", "failure_path", "smallest_fix"))
            ):
                raise CompletionFindingsError("original receipt contains an invalid finding")
            try:
                finding_hash = _canonical_digest(finding)
            except (UnicodeError, ValueError) as exc:
                raise CompletionFindingsError("original finding must be canonical UTF-8 JSON") from exc
            pair = (receipt_hash, finding_hash)
            if pair in seen_occurrences:
                # Identical canonical content shares one occurrence identity;
                # preserve every entry in the original receipt unchanged.
                continue
            seen_occurrences.add(pair)
            occurrences.append({"receipt_sha256": receipt_hash, "finding_sha256": finding_hash})
        receipt_hashes.append(receipt_hash)
    if not occurrences:
        raise CompletionFindingsError("source refutation requires at least one original finding")
    source = Path(args.finding_dispositions_file)
    if not source.is_absolute():
        raise CompletionFindingsError("finding dispositions path must be absolute")
    try:
        encoded = read_bounded_regular_file(
            source,
            label="finding dispositions",
            maximum=MAX_RESULT_BYTES,
            regular_error="finding dispositions must be a bounded regular JSON file",
            oversized_error="finding dispositions exceed the size limit",
            reason_code="completion_checkpoint_invalid",
        )
        manifest = json.loads(encoded.decode("utf-8"), object_pairs_hook=_unique_json_object)
    except GateError:
        raise
    except (UnicodeError, ValueError) as exc:
        raise CompletionFindingsError(f"cannot read finding dispositions: {exc}") from exc
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"schema_version", "candidate_sha256", "review_result_sha256", "dispositions"}
        or type(manifest.get("schema_version")) is not int
        or manifest["schema_version"] != 1
        or manifest.get("candidate_sha256") != profile["candidate_sha256"]
        or manifest.get("review_result_sha256") != receipt_hashes
        or not isinstance(manifest.get("dispositions"), list)
        or len(manifest["dispositions"]) != len(occurrences)
    ):
        raise CompletionFindingsError("finding dispositions do not bind the exact candidate and full original chain")
    for disposition, occurrence in zip(manifest["dispositions"], occurrences):
        if (
            not isinstance(disposition, dict)
            or set(disposition) != {"receipt_sha256", "finding_sha256", "disposition", "evidence"}
            or disposition.get("receipt_sha256") != occurrence["receipt_sha256"]
            or disposition.get("finding_sha256") != occurrence["finding_sha256"]
            or disposition.get("disposition") != "source_refuted"
        ):
            raise CompletionFindingsError("finding dispositions must cover every original occurrence once in order")
        evidence = disposition.get("evidence")
        if (
            not isinstance(evidence, list)
            or not evidence
            or any(
                not isinstance(item, str) or item != item.strip() or not 1 <= len(item) <= 1000
                for item in evidence
            )
            or len(set(evidence)) != len(evidence)
        ):
            raise CompletionFindingsError("each source refutation requires nonempty bounded distinct evidence")
        if any(
            ord(char) < 0x20
            or 0x7F <= ord(char) <= 0x9F
            or char in "\u2028\u2029"
            or unicodedata.category(char) == "Cf"
            for item in evidence
            for char in item
        ):
            raise CompletionFindingsError("source-refutation evidence must not contain control or format characters")
        try:
            for item in evidence:
                item.encode("utf-8")
        except UnicodeError as exc:
            raise CompletionFindingsError("source-refutation evidence must be valid UTF-8 text") from exc
    return receipt_hashes[-1], receipt, {
        "completion_basis": "source_refuted_findings",
        "finding_dispositions_sha256": hashlib.sha256(encoded).hexdigest(),
        "resolved_finding_occurrences": occurrences,
    }


def resolve_challenge_index(args: argparse.Namespace) -> int:
    """Return the challenge index an omitted ``--challenge-index`` must carry.

    This derives, it does not guess: in each shape exactly one value is legal,
    and the caller had no freedom the default takes away.

    * Outside challenge mode the index must be 0.
    * An untracked challenge rejects any index but 1 (``review_chain_required``),
      because later challenges require a tracked chain.
    * A tracked challenge must satisfy
      ``autonomous_review_index == challenge_index + 1``, and
      ``--autonomous-review-index`` is mandatory for a tracked chain.

    Trackedness keys off ``--review-chain-id``, matching the one definition the
    rest of the gate uses (``review_chain_tracked = args.review_chain_id is not
    None``). Keying off ``--autonomous-review-index`` instead would derive a
    tracked value for an untracked invocation carrying an orphan index; that
    combination is separately rejected today, so the wrong predicate is currently
    unobservable, but it would start deriving silently wrong values the moment
    that guard moved.

    A derived value that lands out of range is still rejected by the existing
    range check, so a tracked challenge declared as Agent round 1 keeps failing.
    An explicitly supplied value is never touched here.
    """

    if args.challenge_index is not None:
        return args.challenge_index
    if args.mode != "challenge":
        return 0
    if args.review_chain_id is not None and args.autonomous_review_index is not None:
        return args.autonomous_review_index - 1
    return 1
