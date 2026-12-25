# The gate's result and its local receipt: part of review_gate.py, not a module
# of its own.
#
# review_gate.py reads this file by path and runs it in its own namespace
# (CONTROLLER_PARTS there), so every name below resolves in the controller at
# call time, and a test that replaces git_output or load_review_receipt on
# review_gate reaches the code here. No module docstring here: it would replace
# the controller's __doc__, which is its --help description. Controller names
# used here:
#
# - helpers: GateError, emit, git_output, load_review_receipt;
# - other parts: apply_gate_timeout (review_gate_process.py),
#   _canonical_review_scope (review_gate_plan.py);
# - imports: argparse, errno, os, sys, time, Any, Path, PurePosixPath.

from __future__ import annotations


def self_review_gate(
    *,
    required_triggers: list[str] | None = None,
    satisfied_triggers: list[str] | None = None,
    blocks: list[str] | None = None,
    allowed_next_actions: list[str] | None = None,
) -> dict[str, Any]:
    required = list(dict.fromkeys(required_triggers or []))
    satisfied = list(dict.fromkeys(satisfied_triggers or []))
    return {
        "required": bool(required),
        "required_triggers": required,
        "satisfied_triggers": satisfied,
        "blocks": list(dict.fromkeys(blocks or [])),
        "allowed_next_actions": list(dict.fromkeys(allowed_next_actions or [])),
    }



def local_review_anchor(cwd: Path, deadline: float) -> dict[str, Any] | None:
    """Where the worktree stood when the candidate was frozen.

    A conclusive review later writes this down beside the worktree's own git
    metadata, so the pull-request hook can tell whether anything was committed
    after the review without asking the agent to remember. Outside a git
    repository, or on any git error, there is nothing to record.
    """
    try:
        git_dir = git_output(
            cwd, ["rev-parse", "--absolute-git-dir"], deadline=deadline
        ).decode().strip()
        head = git_output(
            cwd, ["rev-parse", "--verify", "HEAD^{commit}"], deadline=deadline
        ).decode().strip()
        status = git_output(
            cwd,
            ["status", "--porcelain", "--untracked-files=all"],
            deadline=deadline,
        )
    except (GateError, OSError, UnicodeDecodeError):
        return None
    if not git_dir or not head:
        return None
    try:
        # Resolved now, so the writer can walk it later without following any
        # link at all: a component that became a link since is refused.
        git_dir = os.path.realpath(git_dir)
        identity = os.stat(git_dir)
    except OSError:
        return None
    return {
        "git_dir": git_dir,
        "git_dir_identity": [identity.st_dev, identity.st_ino],
        "head": head,
        "worktree_clean": not status.strip(),
    }


def stable_review_anchor(
    before: dict[str, Any] | None, after: dict[str, Any] | None
) -> dict[str, Any] | None:
    """The anchor to record, or None when the freeze straddled a change."""
    if before is None or after is None or before != after:
        return None
    return after


def open_directory_without_links(path: str) -> int:
    """Open an absolute, already-resolved directory, refusing a link anywhere."""
    parts = PurePosixPath(path).parts
    if not parts or parts[0] != "/":
        raise OSError(errno.EINVAL, "not an absolute path", path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
    except OSError:
        os.close(fd)
        raise
    return fd


# development-completion.md "Review continuation checkpoint": the first review plus
# five renewed runs. The count lives in the worktree's receipt because a count kept
# in prose does not survive long sessions, compaction or a new session on the same
# worktree, and a loop in which every round fixes something never looks stuck.
REVIEW_CHECKPOINT_RUNS = 6
# Seconds a receipt write may wait for the lock even past the gate deadline.
RECEIPT_LOCK_GRACE = 2.0


def continuation_checkpoint(runs: Any, first_recorded_at: Any) -> dict[str, Any] | None:
    if not isinstance(runs, int) or isinstance(runs, bool) or runs < REVIEW_CHECKPOINT_RUNS:
        return None
    return {
        "conclusive_review_runs": runs,
        "first_review_recorded_at": first_recorded_at if isinstance(first_recorded_at, str) else None,
        "rule": "code-review references/development-completion.md#review-continuation-checkpoint",
        "before_next_run": [
            "record what changed and the disposition of the previous findings",
            "when the same class of finding keeps returning, even if each instance was fixed, decide whether the "
            "capability producing it should be narrowed or removed before patching it again",
            "check the remaining findings against the requester's own words; findings outside the request are "
            "dispositioned, not implemented",
        ],
    }


def record_local_review(
    anchor: dict[str, Any] | None, result: dict[str, Any], deadline: float | None = None
) -> dict[str, Any] | None:
    """Best-effort local receipt of the last review; never fails it.

    Records a verdict, a completion, or an inconclusive run that may hide a
    finding (the caller decides which runs call this). Waits for the receipt
    lock no longer than what is left before ``deadline``. Returns the receipt
    it wrote, or None when nothing was recorded."""
    if not anchor:
        return None
    receipts = load_review_receipt()
    receipt = {
        "schema_version": 1,
        "head": anchor["head"],
        "worktree_clean": anchor["worktree_clean"],
        "mode": result.get("mode"),
        "status": result.get("status"),
        "selected_client": result.get("selected_client"),
        "candidate_sha256": result.get("candidate_sha256"),
        "packet_sha256": result.get("packet_sha256"),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    # Every step after the git directory is opened is relative to a no-follow
    # descriptor, so swapping the receipt directory for a link between a check
    # and a write cannot redirect the write into the tree.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    git_fd = receipt_fd = None
    try:
        git_fd = open_directory_without_links(anchor["git_dir"])
        # The path was resolved before the review ran; a directory swapped in
        # under it since then is not the one the anchor described.
        opened = os.fstat(git_fd)
        if [opened.st_dev, opened.st_ino] != anchor.get("git_dir_identity"):
            return None
        try:
            os.mkdir(receipts.DIRECTORY, 0o700, dir_fd=git_fd)
        except FileExistsError:
            pass
        receipt_fd = os.open(receipts.DIRECTORY, directory_flags, dir_fd=git_fd)
        wait = receipts.LOCK_WAIT
        if deadline is not None:
            # Bounded by the gate's deadline, but never below a short grace: a
            # healthy writer holds the lock for milliseconds, and a run past
            # its deadline (late findings) must still get through it.
            wait = min(wait, max(RECEIPT_LOCK_GRACE, deadline - time.monotonic()))
        # review_receipt.update serializes read-count-replace under the
        # directory lock the diff-first runner takes too, so overlapping
        # completions cannot both read N and write N + 1.
        try:
            return receipts.update(receipt_fd, receipt, counts=True, wait=wait)
        except OSError as exc:  # ReceiptLocked included: a writer holding the lock this long is stuck
            # The verdict is emitted either way; stderr says the receipt may be
            # stale. A git directory refused above (swapped, linked) is not a
            # failed write and stays quiet.
            warn_receipt_not_updated(exc)
            return None
    except OSError:
        return None
    finally:
        for descriptor in (receipt_fd, git_fd):
            if descriptor is not None:
                os.close(descriptor)


def warn_receipt_not_updated(exc: OSError) -> None:
    """One stderr line; never stdout, even when stderr was closed at start."""
    if sys.stderr is None:
        return
    try:
        print(f"review_gate: the receipt was not updated: {exc}", file=sys.stderr, flush=True)
    except BrokenPipeError:
        # The reader left: point stderr at /dev/null, so the interpreter's
        # final flush cannot fail and change the gate's exit status.
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stderr.fileno())
        except (OSError, ValueError):
            pass
    except (OSError, ValueError):
        pass


def record_unsettled_review(
    anchor: dict[str, Any] | None, result: dict[str, Any], deadline: float
) -> None:
    """Record an inconclusive run whose reviewer may have found a defect.

    Only the stops that carry concern evidence, or validated findings that
    missed the deadline, call this: an earlier verdict on the same HEAD must
    not keep the pull-request reminder quiet. Other inconclusive ends say
    nothing about the change and leave the receipt alone."""
    record_local_review(anchor, {**result, "status": "inconclusive"}, deadline)


def emit_concern_stop(anchor: dict[str, Any] | None, result: dict[str, Any], deadline: float) -> int:
    """Emit a lane stop on concern evidence and record it in the receipt.

    One clock read decides the outcome before the receipt is written, so time
    spent waiting for the receipt lock never turns a timely concern stop into
    a gate timeout."""
    late = time.monotonic() >= deadline
    record_unsettled_review(anchor, result, deadline)
    if late:
        apply_gate_timeout(result)
    return emit(result, 2)



#: The single synthetic slot challenge mode builds.
CHALLENGE_SLOT_ID = "challenge_focus"


def builds_synthetic_slot(mode: str, high_risk: bool) -> bool:
    """Whether this run's profile is the lone synthetic challenge slot.

    The single rule, in one place, so the construction site and its test cannot
    disagree: challenge mode builds that slot, unless a high-risk run appends a
    second concern and the profile stops being a single slot at all."""

    return mode == "challenge" and not high_risk



def composite_base(
    args: argparse.Namespace,
    packet_hash: str,
    profile_hash: str,
    profile: dict[str, Any],
    order: list[str],
    egress_secret_categories: list[str],
) -> dict[str, Any]:
    challenge_index = args.challenge_index if args.mode == "challenge" else 0
    challenge_rounds_remaining = max(profile["challenge_budget"] - challenge_index, 0)
    autonomous_review_budget = profile["challenge_budget"] + 1
    autonomous_review_index = profile["autonomous_review_index"]
    autonomous_reviews_remaining = max(
        autonomous_review_budget - autonomous_review_index, 0
    )
    return {
        "schema_version": 3,
        "mode": args.mode,
        "stage": profile["stage"],
        "stage_source": profile["stage_source"],
        "review_depth": profile["review_depth"],
        "status": "inconclusive",
        "selected_client": None,
        "selected_reviewer": None,
        "selected_attempt_index": None,
        "findings": [],
        "client_order": order,
        "skipped_clients": [],
        "attempts": [],
        "fallback_attempt_count": 0,
        "packet_sha256": packet_hash,
        "candidate_sha256": profile["candidate_sha256"],
        "review_context_sha256": profile["review_context_sha256"],
        "review_controller_sha256": profile["review_controller_sha256"],
        "review_profile_sha256": profile_hash,
        "wording_only_proof_sha256": profile["wording_only_proof_sha256"],
        "wording_only_scope": profile["wording_only_scope"],
        "owner_selection_source": profile["owner_selection_source"],
        "owner_selection_evidence": profile["owner_selection_evidence"],
        "review_plan_source": profile["review_plan_source"],
        "repository_contract": profile["repository_contract"],
        "skill_delivery": profile["skill_delivery"],
        "skill_usage_evidence": {
            "mode": "not_run",
            "observed": False,
            "source": None,
        },
        "observed_skill_usage": [],
        "selected_skills": [item["name"] for item in profile["selected_skills"]],
        "selected_skills_sha256": profile["selected_skills_sha256"],
        "risk_tags": profile["risk_tags"],
        "risk_tags_source": profile["risk_tags_source"],
        "challenge_budget": profile["challenge_budget"],
        "challenge_index": challenge_index,
        "challenge_focus": profile["challenge_focus"],
        "prior_challenge_focuses": profile["prior_challenge_focuses"],
        "review_chain_tracked": profile["review_chain_tracked"],
        "review_chain_id": profile["review_chain_id"],
        "review_scope": _canonical_review_scope(profile),
        "review_scope_sha256": profile["review_scope_sha256"],
        "prior_review_result_sha256": profile["prior_review_result_sha256"],
        "predecessor_challenge_focuses": profile["predecessor_challenge_focuses"],
        "predecessor_chain_id": profile["predecessor_chain_id"],
        "predecessor_result_sha256": profile["predecessor_result_sha256"],
        "predecessor_candidate_sha256": profile["predecessor_candidate_sha256"],
        "challenge_rounds_remaining": challenge_rounds_remaining,
        "autonomous_review_budget": autonomous_review_budget,
        "autonomous_review_index": autonomous_review_index,
        "autonomous_reviews_remaining": autonomous_reviews_remaining,
        "autonomous_review_allowed": autonomous_reviews_remaining > 0,
        "findings_require_implementer_self_review": False,
        "human_decision_required": False,
        "review_state": "running",
        "completion_gated": True,
        "completion_review_result_sha256": None,
        "self_review_gate": self_review_gate(
            satisfied_triggers=profile["self_review_satisfied_triggers"]
        ),
        "concern_results": [],
        "reviewed_concerns": [],
        "reviewed_skills": [],
        "egress": {
            "allowed": (not egress_secret_categories) or args.allow_fallback_egress,
            "approval_flag": args.allow_fallback_egress,
            "secret_scan": egress_secret_categories,
            "selection_source": (
                "environment" if "CODE_REVIEW_CLIENT_ORDER" in os.environ else "default"
            ),
        },
        "primary": None,
        "fallbacks": [],
    }
