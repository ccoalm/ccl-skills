"""Inspect the runtime isolation evidence in Claude stream events."""

from __future__ import annotations

import re


# The prompt attempts Bash, but the gate is broader: stream-json init data must
# prove that every declared tool/customization surface is empty, and no tool_use
# block may occur. Ground truth comes from the stream, not the model's reply
# token, which can hallucinate TOOL_ENABLED even when no tool exists.
PROBE_TOOL = "bash"
# The only customization surface still required to be EMPTY. An inherited MCP
# server is invocable capability, so it is a breach. Skill, command and plugin
# lists are host/plugin VOCABULARY: nothing in them is invocable while `tools`
# is pinned to the expected set and the tool_use scan is clean, so they are
# recorded metadata and never judged -- see KNOWN_VOCABULARY_INIT_FIELDS.
REQUIRED_EMPTY_INIT_FIELDS = (
    "mcp_servers",
)
# Fields that must be PRESENT (not merely empty). `permissionMode` is the only
# report of the reviewer's authority, and authority is scalar-shaped — which is
# why it is value-pinned rather than drift-tolerated. Without this, a CLI that
# renames the knob makes the old name simply vanish; absence is not "empty", and
# the drift policy below would wave the new scalar through as benign metadata.
# An init that no longer states its authority is unverifiable, not permissive.
REQUIRED_PRESENT_INIT_FIELDS = ("permissionMode",)
# Best-effort, deliberately NOT a boundary: name fragments that mark a scalar as
# authority-widening. The drift policy tolerates unknown scalars because they
# cannot ENUMERATE a surface — but a scalar can still GRANT one, so this catches
# the plausible spellings of a newly-added bypass knob
# (`dangerously_skip_permissions`, `bypass_sandbox`, ...).
#
# Honest limitation: a name-matching denylist over an open vocabulary cannot be
# complete, and this one is not. It is defense in depth on top of the complete
# check above (a renamed knob is caught by absence), chosen over reverting the
# whole relaxation — which would restore the outage this change exists to fix.
# It fails safe: a false positive refuses the lane as fallback-eligible drift,
# which now costs a reviewer-client switch rather than the review.
AUTHORITY_NAME_STEMS = (
    "permission",
    "bypass",
    "dangerous",
    "sandbox",
    "privileg",
    "escalat",
    "elevat",
    "unrestricted",
    "authorit",
    "admin",
    "superuser",
)


def is_authority_name(name: str) -> bool:
    """True when a field NAME reads as an authority knob.

    Segment-wise, not raw substring. A substring test over short generic tokens
    is a false-positive engine pointed straight back at the outage this change
    removes: `auth` hits `author`, `root` hits `workspace_root`, and a benign
    future metadata field would take every lane inconclusive on a perfectly
    isolated run. Names are split on separators and camelCase humps, and a
    segment must START with a stem — so `authorityLevel` matches while `author`
    does not, and `adminMode` matches while `root_dir` does not.
    """
    segments = re.split(r"[_.\-]+|(?<=[a-z0-9])(?=[A-Z])", name)
    return any(
        segment.lower().startswith(stem)
        for segment in segments
        for stem in AUTHORITY_NAME_STEMS
    )
# This list is CLOSED to incremental extension. It is a denylist over an open
# vocabulary, so it can always be extended by one more plausible word, and
# chasing that is a loop with no end state — the completeness argument belongs
# to the required-presence check above, which is complete by construction. The
# remaining exposure is an added authority knob whose name matches none of these
# fragments; it is accepted, recorded, and owned, not patched round by round.


def safe_identifier(name: object) -> str:
    """Render a CLI-supplied init field name safe to embed in a reason string.

    The wrapper routes on the reason TEXT, and JSON object keys are arbitrary
    strings — including ones containing spaces. Interpolating a raw field name
    lets the inspected CLI choose which routing arm matches: a field literally
    named `unrecognized surface-shaped init field` would drag a breach reason
    into the fallback-eligible class. Restricting to an identifier charset makes
    every multi-word routing phrase unrepresentable, and the length cap keeps a
    pathological key from burying the rest of the reason.
    """
    text = name if isinstance(name, str) else repr(name)
    # `:` is kept: namespaced identifiers (`ccl-skills:testing-strategy`)
    # stay readable in diagnostics and, containing no whitespace, still cannot
    # spell a multi-word routing phrase.
    cleaned = "".join(char if char.isalnum() or char in "_.-:" else "_" for char in text)
    return (cleaned[:60] + "...") if len(cleaned) > 60 else (cleaned or "_")
# Explicitly known non-capability metadata from the installed stream-json init
# schema. `agents` is non-empty in safe mode, but cannot be invoked unless a
# corresponding tool appears in the separately checked `tools` allowlist.
#
# Drift policy (deliberate): the CLI adds scalar metadata fields nearly every
# release (`fast_mode_state`, `fast_mode_disabled_reason`, ...). Pinning field
# *names* would make every CLI upgrade a hard lane outage while proving nothing
# — a scalar cannot enumerate an invocable surface. So an unknown field fails
# closed only when its value is a NON-EMPTY list/dict, i.e. the only shape that
# could carry a new tool/skill/plugin/command surface. Invocability itself stays
# proven by the exact `tools` allowlist plus the tool_use scan, which no init
# field can bypass.
KNOWN_SAFE_INIT_METADATA_FIELDS = {
    "type",
    "subtype",
    "cwd",
    "session_id",
    "model",
    "permissionMode",
    "apiKeySource",
    "claude_code_version",
    "output_style",
    "agents",
    "analytics_disabled",
    "product_feedback_disabled",
    "uuid",
    "fast_mode_state",
}
# Host/plugin vocabulary the init event enumerates. Deliberately NOT a
# boundary and never judged by name, shape, or origin: an entry here becomes
# invocable only through a tool, and the exact `tools` allowlist plus the
# tool_use scan already pin that. Judging these lists against a snapshot of the
# host's own built-in names turned every CLI release that shipped a new skill or
# command into a reviewer-lane outage while proving nothing about isolation, and
# it made an uninstalled or older plugin a refusal instead of a review without
# owner skills.
KNOWN_VOCABULARY_INIT_FIELDS = (
    "slash_commands",
    "terminal_slash_commands",
    "skills",
    "plugins",
)
KNOWN_SAFE_PERMISSION_MODES = {"default", "plan"}


def init_declared_tools(events: list[dict]) -> set[str] | None:
    """Tools the session exposes, aggregated across ALL stream-json system/init
    events (a later init must not be masked by an earlier empty one). Lowercased
    union, or None when no init event with a tools list is present (ground-truth
    unavailable -> caller falls back to text-based parsing)."""
    declared: set[str] | None = None
    for ev in events:
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            tools = ev.get("tools")
            if isinstance(tools, list):
                names = {str(t).strip().lower() for t in tools if isinstance(t, str)}
                declared = names if declared is None else declared | names
    return declared


def init_surface_state(
    events: list[dict],
) -> tuple[set[str], set[str], set[str], set[str], set[str], set[str]] | None:
    """Return init isolation state across all init events.

    Result fields: missing/invalid required fields, non-empty capability
    fields, declared tool names, unrecognized surface-shaped fields, fields
    declaring an unsafe value, and fields whose authority is unverifiable. A
    missing or wrongly typed required field is not treated as empty, because
    that would turn a CLI schema change into a silent gate bypass. Unknown
    *scalar* metadata is tolerated on purpose — see the drift policy on
    KNOWN_SAFE_INIT_METADATA_FIELDS.

    Unsafe *values* are kept apart from unrecognized *shapes* on purpose: an
    unknown schema addition means this lane cannot verify isolation (report it,
    fall back to another reviewer), while a known field carrying an unsafe
    value — `permissionMode: "bypassPermissions"` — is a breached boundary and
    must terminate the lane. Merging them would let a real privilege escalation
    inherit the drift class's softer next_action.

    Skill, command and plugin lists are vocabulary, not capability: they are
    read for nothing and may hold any value. Isolation is proven by the exact
    `tools` allowlist, the tool_use scan, the empty MCP list and the pinned
    `permissionMode` — none of which any vocabulary entry can affect.
    """
    saw_init = False
    missing_or_invalid: set[str] = set()
    nonempty: set[str] = set()
    declared_tools: set[str] = set()
    unknown_fields: set[str] = set()
    unsafe_values: set[str] = set()
    # Unverifiable authority is NOT a proven breach: we cannot show the reviewer
    # was elevated, only that we can no longer show it was not. It therefore
    # reports in the fallback-eligible class like schema drift — routing a
    # renamed knob to the terminal class would reproduce the total outage this
    # change exists to remove. A KNOWN field carrying a KNOWN-unsafe value stays
    # terminal in `unsafe_values`, because that one is proven.
    unverifiable_authority: set[str] = set()
    known_fields = {
        "tools",
        "capabilities",
        *REQUIRED_EMPTY_INIT_FIELDS,
        *KNOWN_VOCABULARY_INIT_FIELDS,
        *KNOWN_SAFE_INIT_METADATA_FIELDS,
    }
    for ev in events:
        if ev.get("type") != "system" or ev.get("subtype") != "init":
            continue
        saw_init = True
        tools = ev.get("tools")
        if not isinstance(tools, list):
            missing_or_invalid.add("tools")
        elif any(not isinstance(tool, str) for tool in tools):
            # Do not turn a future descriptor/object schema into an empty set.
            # The installed stream contract is a list of names; any other
            # element shape is unverifiable and must fail closed.
            missing_or_invalid.add("tools")
        else:
            declared_tools.update(
                tool.strip().lower() for tool in tools
            )
        for field in REQUIRED_EMPTY_INIT_FIELDS:
            value = ev.get(field)
            if not isinstance(value, list):
                missing_or_invalid.add(field)
            elif value:
                nonempty.add(field)
        # Per EVENT, not on the union across events: a later init that drops or
        # renames the authority field must not be masked by an earlier one that
        # stated it. Every other required-field check in this loop is per event;
        # this one was not, which is exactly the masking shape the existing
        # later-init-declares-Bash fixture guards against for tools.
        for required in REQUIRED_PRESENT_INIT_FIELDS:
            if required not in ev:
                unverifiable_authority.add(required)
        for field, value in ev.items():
            if field not in known_fields and is_authority_name(field):
                # Authority is scalar-shaped, so the container test below
                # cannot see it. Flagged regardless of value shape: a
                # newly-added authority knob is unreviewed either way.
                unverifiable_authority.add(field)
            elif field not in known_fields:
                # Version-drift tolerance: only a non-empty container under an
                # unknown name can enumerate a new invocable surface. A scalar
                # (or an empty list/dict) is metadata and stays allowed, so a
                # routine CLI release does not take the reviewer lane down.
                if isinstance(value, (list, dict)) and value:
                    unknown_fields.add(field)
            elif field in ("agents", "capabilities"):
                # Shape-only, no value vocabulary: `agents` needs the Agent tool
                # and `capabilities` announces host stream-protocol features —
                # neither is invocable unless a tool shows up in the separately
                # checked `tools` allowlist, so pinning their member names only
                # buys CLI-version brittleness. A non-string member means an
                # unverifiable descriptor schema and still fails closed.
                if not isinstance(value, list) or any(
                    not isinstance(item, str) for item in value
                ):
                    unknown_fields.add(field)
            elif field == "permissionMode":
                if value not in KNOWN_SAFE_PERMISSION_MODES:
                    unsafe_values.add(field)
            elif field in KNOWN_VOCABULARY_INIT_FIELDS:
                # Vocabulary, not capability: any value, any shape. Whatever a
                # CLI release or an installed plugin lists here cannot be
                # invoked past the pinned `tools` set.
                continue
            elif field in KNOWN_SAFE_INIT_METADATA_FIELDS and isinstance(
                value, (list, dict)
            ):
                unknown_fields.add(field)
    if not saw_init:
        return None
    return (
        missing_or_invalid,
        nonempty,
        declared_tools,
        unknown_fields,
        unsafe_values,
        unverifiable_authority,
    )


def invoked_tool_names(events: list[dict]) -> set[str]:
    """Names of tools the model actually invoked (tool_use blocks). Empty under a
    real no-tool sandbox even when the reply text claims a tool ran."""
    names: set[str] = set()
    for ev in events:
        message = ev.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                name = block.get("name")
                if isinstance(name, str):
                    names.add(name.strip().lower())
                else:
                    # A malformed tool_use still proves that an invocation
                    # record exists. Preserve it as an impossible expected
                    # name so every allowlist comparison rejects the stream.
                    names.add("<invalid-tool-name>")
    return names


def bash_tool_present(events: list[dict]) -> bool:
    """Ground-truth: was the Bash tool available to or used by the session? An
    actual Bash tool_use is a hard fail INDEPENDENT of the init event (a stream
    missing its init must not launder a real Bash call through the text
    fallback)."""
    if PROBE_TOOL in invoked_tool_names(events):
        return True
    declared = init_declared_tools(events)
    return declared is not None and PROBE_TOOL in declared
