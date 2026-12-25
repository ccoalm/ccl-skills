# Wording-only proof. Executed in the review controller namespace.
# Uses the bounded reader and limits from review_gate.py, decode_git_c_path
# from the packet part, and _canonical_digest from the plan part.

from __future__ import annotations


MAX_WORDING_ONLY_PROOF_BYTES = 16_000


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
