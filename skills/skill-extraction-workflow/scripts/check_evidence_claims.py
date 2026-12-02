#!/usr/bin/env python3
"""Refuse evidence records that cite what the repository does not contain.

A validation or handoff record under specs/<round>/evidence/ is read by the
next agent as a statement of what was run. Two defects in such records have
reached review: a verification step closed as "unrunnable" or "unavailable"
with no command ever attempted, and RED/mutation rows written from the plan
that name identifiers, scripts or flags that exist nowhere in the code. The
owning prose rules (SKILL.md: a blocked verification item is not closed by
naming the blockage; a landed conclusion is a hypothesis until a falsifying
operation ran) did not fire, because nothing read the record.

This gate reads the lines a change adds to Markdown under any evidence/
directory of specs/ (working tree against the merge base, untracked files,
and whole files that move into evidence scope). Fenced blocks are skipped;
inline code spans are matched across the lines of a paragraph. It reports:

- evidence_unavailable_without_attempt: prose (outside code, outside a
  conditional or relative clause) says a step could not run, or a table cell
  starts with a status such as `unavailable` or `not run`, and its block (the
  table row, the list item, or the paragraph) has no `attempted:` followed by
  a code span and a numeric `rc=<n>` outside code.
- evidence_identifier_unresolved: a SCREAMING_SNAKE or dotted token (`a.b`,
  `a::b`, `a.b()`) in a code span that is not a legend label of the same file
  (`` `X`= ``) and occurs in no repository file other than specs/ Markdown and
  review receipts, at the merge base or in the working tree.
- evidence_script_unresolved: a code span invoking a repository script that
  exists at neither revision. An interpreter invocation of a path with a
  directory, or a `./` path, is always checked; a path with no interpreter
  only under an existing top-level directory; a bare name (`bash probe.sh`)
  never, since a repository script always carries its directory. Globs,
  elisions and placeholders name patterns, not scripts.
- evidence_script_flag_unresolved: a --flag after a resolved script that
  occurs in neither revision of the script or of a file beside it.
- evidence_file_unreadable: a changed evidence file that is not a regular
  UTF-8 text file within the size bound, or sits under a symlinked directory.

A code span followed by `(external)`, `(absent)`, `(not committed)` or
`(uncommitted)` is exempt from the identifier and script checks: a
third-party name, or a name a retrospective quotes as missing.

It never executes text from the records. It proves existence, not truth: it
catches a record written from a plan or from memory by a cooperating agent,
not a deliberate forgery. A forged row that names real identifiers passes; a
qualified name resolves when each of its parts exists somewhere; digests,
counts, commit ids and claimed test cases are left to the receiving review.

stdout carries one terminal line: `evidence_claims_ok (<n> lines checked)`,
`evidence_claims_skipped: <reason>`, or `evidence_claims_failed (<n>
findings)`. Findings go to stderr. Exit 0 ok/skipped, 1 findings, 2 error.
"""

from __future__ import annotations

import argparse
import bisect
import os
import posixpath
import re
import shlex
import stat
import subprocess
import sys
from pathlib import Path

MAX_FILE_BYTES = 4_000_000

GIT_REPOSITORY_ROUTING_ENV = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_NAMESPACE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CEILING_DIRECTORIES",
    "GIT_DISCOVERY_ACROSS_FILESYSTEM",
    "GIT_GRAFT_FILE",
    "GIT_SHALLOW_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_QUARANTINE_PATH",
    "GIT_GLOB_PATHSPECS",
    "GIT_NOGLOB_PATHSPECS",
    "GIT_LITERAL_PATHSPECS",
    "GIT_ICASE_PATHSPECS",
    "GIT_EXTERNAL_DIFF",
    "GIT_DIFF_OPTS",
)
GIT_CONFIG_ROUTING_ENV = (
    "GIT_TEMPLATE_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_CONFIG_PARAMETERS",
)
GIT_CONFIG_ROUTING_ENV_PREFIXES = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")

SNAKE = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+$")
DOTTED = re.compile(r"^[A-Za-z_]\w*(?:(?:\.|::)[A-Za-z_]\w*)+(?:\(\))?$")
FILE_EXTENSIONS = frozenset(
    "md py sh rb ts js mjs cjs json jsonl yaml yml toml txt go dart tsv csv lock html cfg ini xml pb".split()
)
SCRIPT_EXTENSIONS = (".py", ".sh", ".rb", ".mjs", ".js")
INTERPRETER = re.compile(r"^(?:python(?:\d+(?:\.\d+)*)?|bash|sh|ruby|node)$")
COMMAND_SEPARATOR = re.compile(r"&&|\|\||;|\|")
MARKER = re.compile(r"\s*\((?:external|absent|not committed|uncommitted)\b", re.IGNORECASE)
LEGEND = re.compile(r"\s*=")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
BACKTICK_RUN = re.compile(r"`+")
REVIEW_RECEIPT = re.compile(r"(?:^|/)reviews/|-(?:review|challenge)\.json$")
UNAVAILABLE = re.compile(
    r"\bunrunnable\b|\bnot runnable\b|\b(?:can ?not|can't|could not|couldn't|unable to)"
    r"(?: be)? (?:run|ran|execute|executed)\b|\b(?:is|are|was|were|remains?|stays?) unavailable\b"
    r"|\bnetwork-disabled\b|\bno network access\b|\bwithout network access\b"
    r"|跑不了|无法运行|无法执行|无法跑|不能运行|不能跑|无网络|没有网络|无法联网",
    re.IGNORECASE,
)
CONDITIONAL = re.compile(
    r"\b(?:if|when|whenever|unless|once|until|that|which|whether)\b|如果|若|当|一旦", re.IGNORECASE
)
STATUS_CELL = re.compile(
    r"^\s*(?:unavailable|not run|not runnable|unrunnable|不可用|未运行|无法运行|跑不了)\s*(?:$|[(:;,.—–（：；，。-])",
    re.IGNORECASE
)
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
CLAUSE_BREAK = re.compile(r"[.;:|,!?。；：，]")
CODE_PLACEHOLDER = "\x00"
ATTEMPT = re.compile(r"(?:attempted|已尝试)\s*[:：][^\x00]*?\x00[\s\S]*?\brc=\d+(?![\w.])", re.IGNORECASE)


def git_environment() -> dict[str, str]:
    environment = os.environ.copy()
    for key in tuple(environment):
        if (
            key in GIT_REPOSITORY_ROUTING_ENV
            or key in GIT_CONFIG_ROUTING_ENV
            or key.startswith(GIT_CONFIG_ROUTING_ENV_PREFIXES)
        ):
            environment.pop(key, None)
    return environment


def git(root: Path, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "git",
            "--no-pager",
            "--no-replace-objects",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.hooksPath=/dev/null",
            "-C",
            str(root),
            *args,
        ],
        input=stdin,
        capture_output=True,
        env=git_environment(),
        timeout=120,
    )


def is_evidence_markdown(path: str) -> bool:
    parts = path.split("/")
    return len(parts) >= 4 and parts[0] == "specs" and "evidence" in parts[2:-1] and parts[-1].endswith(".md")


def is_index_source(path: str) -> bool:
    """Prose and review receipts under specs/ cannot vouch for an identifier.

    A receipt quotes the reviewed record, so a bogus name it repeats would
    resolve itself. Captured run output, fixtures and code under specs/ do
    count: a record may quote what a run printed.
    """
    if not path.startswith("specs/"):
        return True
    return not (path.endswith(".md") or REVIEW_RECEIPT.search(path))


def decode_text(data: bytes) -> str | None:
    if len(data) > MAX_FILE_BYTES or b"\0" in data:
        return None
    return data.decode("utf-8", errors="replace")


def safe_read(root: Path, rel: str) -> str | None:
    """Read a regular file below root without following a symlink in any component."""
    parts = [p for p in rel.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        return None
    current = root
    for part in parts[:-1]:
        current = current / part
        try:
            info = os.lstat(current)
        except OSError:
            return None
        if not stat.S_ISDIR(info.st_mode):
            return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(current / parts[-1], flags)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE_BYTES:
            return None
        chunks = []
        remaining = MAX_FILE_BYTES + 1
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1 << 20))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
    except OSError:
        return None
    finally:
        os.close(fd)
    return decode_text(b"".join(chunks))


def unquote_git_path(raw: str) -> str:
    """Decode a path git printed in C-quoted form ("a \\"b\\".md", octal bytes)."""
    if len(raw) < 2 or not (raw.startswith('"') and raw.endswith('"')):
        return raw
    out = bytearray()
    inner = raw[1:-1]
    escapes = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and i + 1 < len(inner):
            nxt = inner[i + 1]
            if nxt in "01234567" and i + 3 < len(inner) + 1 and all(c in "01234567" for c in inner[i + 1 : i + 4]):
                out.append(int(inner[i + 1 : i + 4], 8))
                i += 4
                continue
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
                continue
        out.extend(ch.encode("utf-8"))
        i += 1
    return out.decode("utf-8", errors="replace")


def split_lines(text: str) -> list[str]:
    """Lines as git numbers them: LF only, no phantom line after a final LF."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def resolve_merge_base(root: Path, base: str) -> str:
    if not base:
        upstream = git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
        base = upstream.stdout.decode(errors="replace").strip() if upstream.returncode == 0 else ""
        base = base or "origin/main"
    result = git(root, "merge-base", "--end-of-options", base, "HEAD")
    return result.stdout.decode(errors="replace").strip() if result.returncode == 0 else ""


WHOLE_FILE = -1


def added_lines(root: Path, merge_base: str) -> dict[str, set[int]]:
    """Added line numbers per evidence file; {WHOLE_FILE} means every line."""
    diff = git(
        root,
        "diff",
        "--no-ext-diff",
        "--no-color",
        "--text",
        "--no-textconv",
        "--find-renames",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        "--unified=0",
        "--end-of-options",
        merge_base,
        "--",
        "specs",
    )
    if diff.returncode != 0:
        raise RuntimeError("git diff failed: " + diff.stderr.decode(errors="replace").strip())
    added: dict[str, set[int]] = {}
    current = None
    renamed_from = None
    line_no = old_left = new_left = 0

    def note(path: str | None, source: str | None) -> None:
        if path and is_evidence_markdown(path) and source is not None and not is_evidence_markdown(source):
            added[path] = {WHOLE_FILE}

    for raw in diff.stdout.decode("utf-8", errors="replace").splitlines():
        if old_left or new_left:
            # Inside a hunk the counts, not the prefixes, decide what a line is:
            # an added line that itself starts with "++" is content.
            if raw.startswith("+"):
                if current and added.get(current) != {WHOLE_FILE}:
                    added.setdefault(current, set()).add(line_no)
                line_no += 1
                new_left -= 1
            elif raw.startswith("-"):
                old_left -= 1
            continue
        if raw.startswith("diff --git "):
            current = renamed_from = None
        elif raw.startswith("rename from "):
            renamed_from = unquote_git_path(raw[len("rename from ") :])
        elif raw.startswith("rename to "):
            target = unquote_git_path(raw[len("rename to ") :])
            current = target if is_evidence_markdown(target) else None
            note(current, renamed_from)
        elif raw.startswith("+++ "):
            # git ends the header with a TAB when the path holds a space.
            target = unquote_git_path(raw[4:].rstrip("\t"))
            current = target[2:] if target.startswith("b/") and is_evidence_markdown(target[2:]) else None
        elif raw.startswith("@@"):
            match = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", raw)
            if not match:
                raise RuntimeError(f"unparsed hunk header: {raw}")
            old_left = int(match.group(1) or 1)
            line_no = int(match.group(2))
            new_left = int(match.group(3) or 1)
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", "specs")
    if untracked.returncode != 0:
        raise RuntimeError("git ls-files failed: " + untracked.stderr.decode(errors="replace").strip())
    for path in untracked.stdout.decode("utf-8", errors="replace").split("\0"):
        if path and is_evidence_markdown(path):
            added[path] = {WHOLE_FILE}
    return added


class RepositoryIndex:
    """Tokens and paths present at the merge base or in the working tree."""

    def __init__(self, root: Path, merge_base: str) -> None:
        self.root = root
        self.merge_base = merge_base
        self.tokens: set[str] | None = None
        self.paths: set[str] = set()
        self.work_paths: set[str] = set()
        self.base_blobs: dict[str, str] = {}
        self.top_dirs: set[str] = set()
        self._blob_cache: dict[str, str | None] = {}

    def _add_text(self, text: str) -> None:
        assert self.tokens is not None
        for raw in re.split(r"[^A-Za-z0-9_.:=-]+", text):
            token = raw.strip(".:=-")
            if not token:
                continue
            self.tokens.add(token)
            for segment in re.split(r"\.|::", token):
                if segment:
                    self.tokens.add(segment)

    def build(self) -> None:
        if self.tokens is not None:
            return
        self.tokens = set()
        listed = git(self.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        if listed.returncode != 0:
            raise RuntimeError("git ls-files failed")
        for path in listed.stdout.decode("utf-8", errors="replace").split("\0"):
            if not path:
                continue
            self.work_paths.add(path)
            if is_index_source(path):
                text = safe_read(self.root, path)
                if text is not None:
                    self._add_text(text)
        tree = git(self.root, "ls-tree", "-r", "-z", "--full-tree", "--end-of-options", self.merge_base)
        if tree.returncode != 0:
            raise RuntimeError("git ls-tree failed")
        objects = []
        for entry in tree.stdout.decode("utf-8", errors="replace").split("\0"):
            if not entry or "\t" not in entry:
                continue
            meta, path = entry.split("\t", 1)
            mode, kind, oid = meta.split()
            if kind != "blob" or mode == "120000":
                continue
            self.base_blobs[path] = oid
            if is_index_source(path):
                objects.append(oid)
        self.paths = self.work_paths | set(self.base_blobs)
        self.top_dirs = {p.split("/", 1)[0] for p in self.paths if "/" in p}
        if objects:
            batch = git(self.root, "cat-file", "--batch", stdin=("\n".join(objects) + "\n").encode())
            if batch.returncode != 0:
                raise RuntimeError("git cat-file failed")
            data = batch.stdout
            pos = 0
            while pos < len(data):
                end = data.index(b"\n", pos)
                header = data[pos:end].split()
                pos = end + 1
                if len(header) < 3 or header[1] == b"missing":
                    continue
                size = int(header[2])
                text = decode_text(data[pos : pos + size])
                pos += size + 1
                if text is not None:
                    self._add_text(text)

    def has_token(self, token: str) -> bool:
        self.build()
        assert self.tokens is not None
        bare = token[:-2] if token.endswith("()") else token
        if bare in self.tokens:
            return True
        segments = [s for s in re.split(r"\.|::", bare) if s and s != "__main__"]
        return len(segments) > 1 and all(s in self.tokens for s in segments)

    def in_repository_tree(self, path: str) -> bool:
        self.build()
        return path.split("/", 1)[0] in self.top_dirs

    def _is_regular(self, path: str) -> bool:
        return path in self.base_blobs or (path in self.work_paths and safe_read(self.root, path) is not None)

    def script_candidates(self, path: str) -> list[str]:
        """Regular files at either revision, root-relative or as a path suffix."""
        self.build()
        if path in self.paths and self._is_regular(path):
            return [path]
        return sorted(p for p in self.paths if p.endswith("/" + path) and self._is_regular(p))

    def texts_beside(self, script: str) -> list[str]:
        """The script and its sibling files, at the merge base and in the working tree."""
        self.build()
        directory = posixpath.dirname(script)
        texts = []
        for path in sorted(p for p in self.paths if posixpath.dirname(p) == directory and is_index_source(p)):
            if path in self.work_paths:
                text = safe_read(self.root, path)
                if text is not None:
                    texts.append(text)
            oid = self.base_blobs.get(path)
            if oid is not None:
                if oid not in self._blob_cache:
                    blob = git(self.root, "cat-file", "blob", oid)
                    self._blob_cache[oid] = decode_text(blob.stdout) if blob.returncode == 0 else None
                if self._blob_cache[oid] is not None:
                    texts.append(self._blob_cache[oid])
        return texts


class Span:
    __slots__ = ("start_line", "end_line", "content", "marked", "legend")

    def __init__(self, start_line: int, end_line: int, content: str, marked: bool, legend: bool) -> None:
        self.start_line = start_line
        self.end_line = end_line
        self.content = content
        self.marked = marked
        self.legend = legend


def parse_markdown(lines: list[str]) -> tuple[list[str], list[str], list[Span], list[tuple[int, int]]]:
    """Mask code in a Markdown file.

    Returns per-line prose (code spans and fenced blocks blanked), per-line
    text with each span replaced by CODE_PLACEHOLDER, the inline code spans,
    and the blocks (inclusive 0-based line ranges: each table row alone, each
    list item with its continuation lines, or a paragraph) used to look for an
    attempt record.
    """
    prose = list(lines)
    placeheld = list(lines)
    spans: list[Span] = []
    blocks: list[tuple[int, int]] = []
    in_fence = None
    paragraph: list[int] = []

    def flush() -> None:
        if not paragraph:
            return
        blocks.append((paragraph[0], paragraph[-1]))
        scan_spans(paragraph)
        paragraph.clear()

    def scan_spans(indices: list[int]) -> None:
        text = "\n".join(lines[i] for i in indices)
        offsets = []
        pos = 0
        for i in indices:
            offsets.append(pos)
            pos += len(lines[i]) + 1
        masked = list(text)
        held = list(text)
        runs = list(BACKTICK_RUN.finditer(text))
        line_cursor = 0
        k = 0
        while k < len(runs):
            opener = runs[k]
            closer_index = next(
                (j for j in range(k + 1, len(runs)) if len(runs[j].group()) == len(opener.group())), None
            )
            if closer_index is None:
                k += 1
                continue
            closer = runs[closer_index]
            start, end = opener.start(), closer.end()
            content = text[opener.end() : closer.start()].replace("\n", " ").strip()
            while line_cursor + 1 < len(offsets) and offsets[line_cursor + 1] <= start:
                line_cursor += 1
            first = line_cursor
            last = bisect.bisect_right(offsets, end - 1) - 1
            spans.append(
                Span(
                    indices[first],
                    indices[last],
                    content,
                    bool(MARKER.match(text, end)),
                    bool(LEGEND.match(text, end)),
                )
            )
            for n in range(start, end):
                if masked[n] != "\n":
                    masked[n] = " "
                    held[n] = ""
            held[start] = CODE_PLACEHOLDER
            k = closer_index + 1
        masked_lines = "".join(masked).split("\n")
        held_lines = "".join(held).split("\n")
        for n, i in enumerate(indices):
            prose[i] = masked_lines[n]
            placeheld[i] = held_lines[n]

    for i, line in enumerate(lines):
        fence = FENCE.match(line)
        if in_fence is not None:
            prose[i] = placeheld[i] = ""
            if fence and fence.group(1)[0] == in_fence[0] and len(fence.group(1)) >= len(in_fence):
                in_fence = None
            continue
        if fence:
            flush()
            in_fence = fence.group(1)
            prose[i] = placeheld[i] = ""
            continue
        if not line.strip():
            flush()
        elif line.lstrip().startswith("|"):
            flush()
            paragraph.append(i)
            flush()
        elif LIST_ITEM.match(line):
            # Each list item is its own record; continuation lines join it.
            flush()
            paragraph.append(i)
        else:
            paragraph.append(i)
    flush()
    return prose, placeheld, spans, blocks


def claims_unavailable(prose: str, table_row: bool = False) -> bool:
    """True when prose asserts that a step could not run.

    A phrase inside a conditional or relative clause ("when the guard cannot
    run, ...", "a guard that cannot run") describes behavior, not an outcome,
    and is skipped. In a table row, a cell that starts with a status such as
    `unavailable` or `not run` is a claim on its own.
    """
    if table_row and any(STATUS_CELL.match(cell) for cell in prose.split("|")):
        return True
    for match in UNAVAILABLE.finditer(prose):
        clause_start = 0
        for brk in CLAUSE_BREAK.finditer(prose, 0, match.start()):
            clause_start = brk.end()
        if not CONDITIONAL.search(prose[clause_start : match.start()]):
            return True
    return False


def script_invocations(content: str) -> list[tuple[str, bool, list[str]]]:
    """(path, explicit, flags) for each command segment of a code span that runs a script."""
    found = []
    for segment in COMMAND_SEPARATOR.split(content):
        try:
            words = shlex.split(segment)
        except ValueError:
            words = segment.split()
        i = 0
        while i < len(words) and re.match(r"^[A-Z_][A-Z0-9_]*=", words[i]):
            i += 1
        if i < len(words) and words[i] == "timeout":
            i += 1
            while i < len(words) and (words[i].startswith("-") or re.match(r"^\d+[smh]?$", words[i])):
                i += 1
        if i < len(words) and words[i] == "env":
            i += 1
            while i < len(words) and (words[i].startswith("-") or "=" in words[i]):
                i += 2 if words[i] in ("-u", "--unset", "-C", "--chdir") else 1
        explicit = False
        if i < len(words) and INTERPRETER.match(words[i]):
            explicit = True
            i += 1
            while i < len(words) and words[i].startswith("-"):
                if words[i] in ("-m", "-c", "-e"):
                    i = len(words)
                    break
                i += 1
        if i >= len(words):
            continue
        path = words[i]
        if not path.endswith(SCRIPT_EXTENSIONS) or re.search(r"[*?\[{}]|\.\.\.|<|>", path):
            # A glob, brace list, elision or placeholder names a pattern, not a script.
            continue
        dot_slash = path.startswith("./")
        if dot_slash:
            explicit = True
            path = path[2:]
        if "/" not in path and not dot_slash:
            # A bare name (`bash probe.sh`) is a scratch script, usually shown
            # inline; a repository script always carries its directory.
            continue
        flags = [w.split("=", 1)[0] for w in words[i + 1 :] if re.match(r"^--[a-z][a-z0-9-]*", w)]
        found.append((path, explicit, flags))
    return found


def check_file(root: Path, path: str, numbers: set[int], index: RepositoryIndex) -> list[str]:
    text = safe_read(root, path)
    if text is None:
        return [
            f"evidence_file_unreadable: {path}: changed evidence is not a regular UTF-8 text file within the "
            "size bound, or sits under a symlinked directory"
        ]
    lines = split_lines(text)
    if numbers == {WHOLE_FILE}:
        numbers = set(range(1, len(lines) + 1))
    added = {n - 1 for n in numbers if 1 <= n <= len(lines)}
    prose, placeheld, spans, blocks = parse_markdown(lines)
    block_of = {}
    for first, last in blocks:
        for i in range(first, last + 1):
            block_of[i] = (first, last)
    labels = {span.content for span in spans if span.legend}
    findings = []
    for i in sorted(added):
        if claims_unavailable(prose[i], lines[i].lstrip().startswith("|")):
            first, last = block_of.get(i, (i, i))
            if not ATTEMPT.search("\n".join(placeheld[first : last + 1])):
                findings.append(
                    f"evidence_unavailable_without_attempt: {path}:{i + 1}: a step is recorded as unable to run "
                    "with no `attempted:` record (a code span holding the command, then rc=<n>) in the same row "
                    "or paragraph"
                )
    for span in spans:
        if span.marked or not any(i in added for i in range(span.start_line, span.end_line + 1)):
            continue
        where = f"{path}:{span.start_line + 1}"
        for script, explicit, flags in script_invocations(span.content):
            if not explicit and not index.in_repository_tree(script):
                continue
            candidates = index.script_candidates(script)
            if not candidates:
                findings.append(f"evidence_script_unresolved: {where}: `{script}` exists at neither revision")
                continue
            texts = [t for c in candidates for t in index.texts_beside(c)]
            for flag in flags:
                pattern = re.compile(re.escape(flag) + r"(?![a-z0-9-])")
                if not any(pattern.search(t) for t in texts):
                    findings.append(
                        f"evidence_script_flag_unresolved: {where}: `{flag}` appears in neither revision of "
                        f"`{candidates[0]}` or a file beside it"
                    )
        for word in span.content.split():
            word = word.strip(",;:()[]\"'")
            if word in labels:
                continue
            if SNAKE.match(word) or (
                DOTTED.match(word) and word.rsplit(".", 1)[-1].rstrip("()").lower() not in FILE_EXTENSIONS
            ):
                if not index.has_token(word):
                    findings.append(
                        f"evidence_identifier_unresolved: {where}: `{word}` occurs in no repository file "
                        "at the merge base or in the working tree"
                    )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".", help="repository root")
    parser.add_argument("--base", default="", help="base ref (default: CCL_SKILL_BASE_REF, upstream, origin/main)")
    args = parser.parse_args(argv)
    root = Path(args.repo).resolve()
    base = args.base or os.environ.get("CCL_SKILL_BASE_REF", "").strip()
    checked = 0
    try:
        merge_base = resolve_merge_base(root, base)
        if not merge_base:
            print("evidence_claims_skipped: merge base unresolved (the impact-chain gate owns that failure)")
            return 0
        added = added_lines(root, merge_base)
        index = RepositoryIndex(root, merge_base)
        findings: list[str] = []
        for path in sorted(added):
            findings.extend(check_file(root, path, added[path], index))
            text = safe_read(root, path)
            if text is not None:
                total = len(split_lines(text))
                checked += total if added[path] == {WHOLE_FILE} else len(added[path])
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"evidence_claims_error: {exc}", file=sys.stderr)
        return 2
    if findings:
        for finding in findings:
            print(finding, file=sys.stderr)
        print(f"evidence_claims_failed ({len(findings)} findings)")
        return 1
    print(f"evidence_claims_ok ({checked} lines checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
