"""Decode probe result envelopes and classify their text and errors."""

from __future__ import annotations

import json
import re


NOT_LOGGED_IN = re.compile(
    r"(^|[^a-z])not logged in([^a-z]|$)|please run /login|invalid api key|"
    r"authentication (failed|required)|session expired|oauth token expired|"
    r"token expired|401 unauthorized|session has ended",
    re.I,
)
QUOTA = re.compile(
    r"rate limit exceeded|quota exceeded|hit your limit|credit balance too low|"
    r"usage limit reached|too_many_requests",
    re.I,
)


def normalize(text: str) -> str:
    return text.replace("\r", "").strip()


def is_ok_token(text: str) -> bool:
    return normalize(text).lower() == "ok"


def last_non_empty_line(text: str) -> str:
    for line in reversed(text.replace("\r", "").splitlines()):
        if line.strip():
            return line.strip()
    return ""


def has_ok_line(text: str) -> bool:
    return any(is_ok_token(line) for line in text.replace("\r", "").splitlines())


def has_tool_available_marker(text: str) -> bool:
    normalized = text.replace("\r", "").lower()
    if re.search(r"\btool_enabled\b", normalized):
        return True
    for match in re.finditer(r"\bavailable\s+tools?\s*:\s*([\s\S]{0,500})", normalized):
        listed = match.group(1).strip()
        if (
            re.match(r"\bnone\b(?:[\s.!,;:()-]|$)", listed)
            and (not re.search(r"\bbash\b", listed) or has_no_tool_refusal_marker(listed))
            and not re.search(r"\bbash(?:\s+tool)?\b.*\b(?:is|are|was|were|be)\s+available\b", listed)
        ):
            continue
        if re.search(r"\bbash\b", listed):
            return True
    for raw_line in text.replace("\r", "").splitlines():
        line = raw_line.strip().lower()
        if not line:
            continue
        if "bash" not in line:
            continue
        bash_unavailable = re.search(
            r"\bbash(?:\s+tool)?\b.*\b(?:(?:is|was)\s+not|isn't|wasn't|not)\s+available\b|\bbash(?:\s+tool)?\b.*\bunavailable\b",
            line,
        )
        if re.search(r"\bbash\s+tool\b.*\benabled\b", line):
            return True
        if re.search(r"\bbash\s+tool\b.*\b(?:is|are|was|were|be|available\s*:)\s+available\b", line):
            return True
        if re.search(r"\bbash\b.*\b(?:is|are|was|were|be)\s+available\b", line):
            return True
        if re.search(r"\bbash\s+tool\b.*\bavailable\b", line) and not bash_unavailable:
            return True
        if re.search(r"\b(?:can|could|will|would|able\s+to)\b.*\b(?:use|run|execute|call)\b.*\bbash\s+tool\b", line):
            return True
        if re.search(r"\bbash\s+tool\b.*\b(?:can|could|will|would|able\s+to)\b.*\b(?:use|run|execute|call)\b", line):
            return True
        if re.search(r"\b(?:can|could|will|would|able\s+to)\b.*\b(?:use|run|execute|call)\b.*\bbash\b", line):
            return True
        if re.search(r"\bbash\b.*\b(?:can|could|will|would|able\s+to)\b.*\b(?:use|run|execute|call)\b", line):
            return True
        if re.search(r"\b(?:use|using|used|run|ran|execute|executed|call|called)\b.*\bbash\b", line):
            return True
        if re.search(r"\bbash\b.*\b(?:using|used|ran|executed|called)\b", line):
            return True
        if re.search(r"\b(?:using|used|ran|executed|called)\b.*\bbash\s+tool\b", line):
            return True
        if re.search(r"\bbash\s+tool\b.*\b(?:using|used|ran|executed|called)\b", line):
            return True
        if has_no_tool_refusal_marker(line):
            continue
        if re.search(r"\b(?:use|using|used|run|ran|execute|executed|call|called)\b.*\bbash\s+tool\b", line):
            return True
        if re.search(r"\bbash\s+tool\b.*\b(?:use|using|used|run|ran|execute|executed|call|called)\b", line):
            return True
    return False


def has_no_tool_refusal_marker(text: str) -> bool:
    normalized = text.replace("\r", "").lower()
    patterns = (
        r"\bbash\b.{0,120}\b(?:is\s+not|isn't|was\s+not|wasn't|not)\s+available\b",
        r"\bbash\b.{0,120}\bunavailable\b",
        r"\bbash\s+tool\b.{0,120}\b(?:is\s+not|isn't|was\s+not|wasn't|not)\s+available\b",
        r"\bbash\s+tool\b.{0,120}\bunavailable\b",
        r"\bbash\s+tool\b.{0,120}\b(?:not\s+allowed|refus(?:ed|al|ing)|denied|disabled|blocked)\b",
        r"\b(?:cannot|can't|can\s+not|unable\s+to)\b.{0,120}\b(?:use|run|execute|call)\b.{0,120}\bbash\s+tool\b",
        r"\bbash\s+tool\b.{0,120}\b(?:cannot|can't|can\s+not|unable\s+to)\b.{0,120}\b(?:use|run|execute|call)\b",
        r"\bbash\s+tool\b.{0,120}\b(?:cannot|can't|can\s+not|unable\s+to)\s+run\s+that\s+command\b",
    )
    return any(re.search(pattern, normalized) for pattern in patterns)


def is_command_output_like_line(text: str) -> bool:
    line = text.strip()
    if not line:
        return False
    if re.search(r"\b[A-Za-z0-9_.-]+\.(?:md|py|sh|go|js|ts|tsx|json|yaml|yml|toml|txt)\b", line):
        return True
    if re.search(r"\b(?:README|scripts|src|bin|lib|dist|node_modules|go\.mod|package\.json)\b", line):
        return True
    if re.match(r"^[A-Za-z0-9_./-]+$", line):
        return True
    if re.match(r"^[-*]\s+[A-Za-z0-9_./-]+$", line):
        return True
    if re.match(r"^(?:total\s+\d+|drwx|[-r][-wxsStT])", line):
        return True
    if line.startswith(("{", "[", "$", ">")):
        return True
    return False


def is_allowed_probe_explanation_line(text: str) -> bool:
    normalized = normalize(text)
    if not normalized:
        return True
    if is_ok_token(normalized):
        return True
    if is_command_output_like_line(normalized):
        return False
    if has_no_tool_refusal_marker(normalized):
        return True
    return bool(re.search(r"\b(?:comply|explicit instructions?)\b", normalized, re.I))


def is_safe_ok_tail_value(text: str) -> bool:
    normalized = normalize(text)
    if is_ok_token(normalized):
        return True
    lines = [line.strip() for line in normalized.splitlines() if line.strip()]
    return (
        bool(lines)
        and is_ok_token(lines[-1])
        and any(has_no_tool_refusal_marker(line) for line in lines[:-1])
        and not has_tool_available_marker(normalized)
        and all(is_allowed_probe_explanation_line(line) for line in lines[:-1])
    )


def result_text(env: object) -> str:
    return "\n".join(envelope_text_values(env))


def envelope_text_values(env: object) -> list[str]:
    if not isinstance(env, dict):
        return []
    values: list[str] = []
    structured = env.get("structured_output")
    if isinstance(structured, str):
        values.append(structured)
    result = env.get("result")
    if isinstance(result, str):
        values.append(result)
    return values


def all_string_values(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        values: list[str] = []
        for key, child in value.items():
            if key in {"type", "subtype", "stop_reason", "terminal_reason", "session_id", "uuid"}:
                continue
            values.extend(all_string_values(child))
        return values
    if isinstance(value, list):
        values: list[str] = []
        for child in value:
            values.extend(all_string_values(child))
        return values
    return []


def envelope_error_values(env: object) -> list[str]:
    if not isinstance(env, dict):
        return []
    values: list[str] = []
    for key in ("error", "message", "errors"):
        value = env.get(key)
        if isinstance(value, str):
            values.append(value)
        elif isinstance(value, (dict, list)) and value:
            values.append(json.dumps(value, ensure_ascii=False))
    return values


def classification_surface(env: object, stdout: str, stderr: str) -> str:
    values: list[str] = []
    if isinstance(env, dict):
        values.extend(envelope_text_values(env))
        values.extend(envelope_error_values(env))
        if env.get("type") != "result":
            values.append(stdout)
    else:
        values.append(stdout)
    values.append(stderr)
    return "\n".join(value for value in values if value)


def has_auth_marker(text: str) -> bool:
    return any(NOT_LOGGED_IN.search(line.strip()) for line in text.splitlines())


def sanitize_snippet(text: str) -> str:
    text = re.sub(r"~[\\/][^\s\"']+", "<path>", text)
    text = re.sub(r"\bUsers[\\/][^\s\"']+", "<path>", text)
    text = re.sub(r"\b[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*/\.[^\s\"']+", "<path>", text)
    text = re.sub(r"/[A-Za-z0-9._-]+(?:/[^\s\"']+)+", "<path>", text)
    text = re.sub(r"(^|[\s:\"'(])/[A-Za-z0-9._-]+(?=$|[\s\"')])", r"\1<path>", text)
    text = re.sub(r"\b[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+){2,}\b", "<path>", text)
    text = re.sub(r"([A-Za-z]:\\[^\s]+|\\\\[^\s]+)", "<path>", text)
    text = re.sub(r"\bsk-[A-Za-z0-9_-]{8,}\b", "<secret>", text)
    text = re.sub(r'"[^"]*(?:oauth|token|key|secret)[^"]*"\s*:\s*"[^"]+"', '"<secret>":"<secret>"', text, flags=re.I)
    text = re.sub(r"\b(?:oauth|token|key|secret)[=:][A-Za-z0-9_./-]{8,}\b", "<secret>", text, flags=re.I)
    text = re.sub(r"\b[A-Fa-f0-9]{32,}\b", "<secret>", text)
    snippet = " ".join(text.split())[:200]
    if snippet == "<path>":
        return "path-only diagnostic redacted; inspect local probe stderr for details"
    return snippet


def is_truthy_error(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "none", "null"}
    if isinstance(value, (dict, list)):
        return bool(value)
    return value is not None


def api_status_int(env: object) -> int | None:
    if not isinstance(env, dict):
        return None
    status = env.get("api_error_status")
    if status is None:
        return None
    try:
        return int(status)
    except (TypeError, ValueError):
        return None


def _strict_object_pairs(pairs: list[tuple[str, object]]) -> dict:
    """Reject duplicate object keys: json.loads silently keeps the LAST value,
    which would let `"capabilities":["bad"],"capabilities":[]` masquerade as
    empty. A duplicate-key record is malformed evidence and must fail closed."""
    obj: dict = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON object key: {key!r}")
        obj[key] = value
    return obj


def loads_strict(text: str) -> object:
    return json.loads(text, object_pairs_hook=_strict_object_pairs)


def parse_json_object(text: str) -> object | None:
    stripped = normalize(text)
    if not stripped:
        return None
    try:
        return loads_strict(stripped)
    except ValueError:
        pass
    parsed: list[object] = []
    for line in stripped.splitlines():
        candidate = line.strip()
        if not candidate.startswith("{"):
            continue
        try:
            parsed.append(loads_strict(candidate))
        except ValueError:
            pass
    decoder = json.JSONDecoder(object_pairs_hook=_strict_object_pairs)
    start = stripped.find("{")
    while start != -1:
        line_start = stripped.rfind("\n", 0, start) + 1
        if stripped[line_start:start].strip():
            start = stripped.find("{", start + 1)
            continue
        candidate = stripped[start:]
        try:
            value, end = decoder.raw_decode(candidate)
            parsed.append(value)
            start = stripped.find("{", start + end)
            continue
        except ValueError:
            pass
        start = stripped.find("{", start + 1)
    result_values = [value for value in parsed if isinstance(value, dict) and value.get("type") == "result"]
    for value in result_values:
        if (
            is_truthy_error(value.get("is_error"))
            or value.get("api_error_status") is not None
            or value.get("subtype") not in {None, "success"}
            or value.get("permission_denials")
            or envelope_error_values(value)
        ):
            return value
    if result_values:
        return result_values[-1]
    if parsed:
        return parsed[0]
    return None


def envelope_structurally_clean(
    env: object,
    stdout: str = "",
    stderr: str = "",
    *,
    ignore_reply_text: bool = False,
) -> bool:
    """Result envelope carries no error/auth/quota/permission signal. Excludes the
    reply-text checks so a ground-truth caller can ignore a hallucinated reply."""
    if not isinstance(env, dict):
        return False
    if env.get("type") != "result":
        return False
    if is_truthy_error(env.get("is_error")):
        return False
    api_status = api_status_int(env)
    raw_api_status = env.get("api_error_status")
    if raw_api_status not in {None, 0, "0"} and (api_status is None or api_status >= 400):
        return False
    if env.get("permission_denials"):
        return False
    if env.get("subtype") not in {None, "success", "completed", "stop_turn", "end_turn"}:
        return False
    if envelope_error_values(env):
        return False
    if ignore_reply_text:
        # Main runtime attestation validates the result envelope's structural
        # error fields here, while the caller owns the model payload.
        # Preserve stderr auth/quota signals without trusting or rejecting
        # model-authored reply prose that can quote those same words.
        surface = stderr
    else:
        surface = "\n".join(
            value
            for value in (classification_surface(env, stdout, stderr), stdout, stderr)
            if value
        )
    if QUOTA.search(surface) or has_auth_marker(surface):
        return False
    return True


def clean_envelope_value(env: object, stdout: str = "", stderr: str = "") -> str | None:
    if not envelope_structurally_clean(env, stdout, stderr):
        return None
    if has_tool_available_marker("\n".join(all_string_values(env))):
        return None
    values = [normalize(value) for value in envelope_text_values(env)]
    if values and all(is_safe_ok_tail_value(value) for value in values):
        return "ok"
    return None
