#!/usr/bin/env python3
"""Applied differential mutation walk for check_evidence_claims.py.

Each mutant removes one guard from a copy of the gate (the checked-in gate is
never modified). The regression suite runs once against the unmutated copy
(control: must pass) and once per mutant, with EVIDENCE_CLAIMS_GATE pointing
at the copy. A mutant counts as killed only when the suite fails and its first
FAIL line names the case that owns that guard.

Usage: python3 specs/handoff-evidence-reproducibility/evidence/mutation_walk.py [--repo <root>]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GATE = "skills/skill-extraction-workflow/scripts/check_evidence_claims.py"
SUITE = "skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh"

# (id, guard, old text, new text, owning case label)
MUTANTS = [
    ("M01", "git routing scrub", "            environment.pop(key, None)", "            pass",
     "decoy GIT_DIR must not hide the finding"),
    ("M02", "untracked evidence files",
     '    for path in untracked.stdout.decode("utf-8", errors="replace").split("\\0"):',
     "    for path in []:", "untracked evidence file is checked"),
    ("M03", "unavailability needs an attempt", "        if claims_unavailable(prose[i], lines[i].lstrip().startswith(\"|\")):", "        if False:",
     "unrunnable without an attempt is refused"),
    ("M04", "rc= required in the attempt", r'[^\x00]*?\x00[\s\S]*?\brc=\d+(?![\w.])"', r'[^\x00]*?\x00"',
     "attempt record without rc does not count"),
    ("M05", "rc must be a number", r'\brc=\d+(?![\w.])"', r'\brc=\d+"', "an rc that is not a number does not count"),
    ("M06", "rc inside code does not count", '                    held[n] = ""\n', "                    pass\n",
     "an rc inside a code span does not count"),
    ("M07", "conditional clause skip",
     "        if not CONDITIONAL.search(prose[clause_start : match.start()]):", "        if True:",
     "conditional clause describing behavior does not fire"),
    ("M08", "code spans are not prose", '                    masked[n] = " "\n', "                    pass\n",
     "phrases inside code spans do not fire"),
    ("M09", "code spans cross the lines of a paragraph", "        scan_spans(paragraph)\n",
     "        for single in list(paragraph):\n            scan_spans([single])\n",
     "an interior line of a multi-line code span does not fire"),
    ("M10", "table row is its own block",
     '        elif line.lstrip().startswith("|"):\n            flush()\n            paragraph.append(i)\n            flush()\n',
     "", "attempt in another table row does not count"),
    ("M11", "fenced blocks skipped", "        if fence:\n            flush()", "        if False:\n            flush()",
     "fenced blocks are not prose or citations"),
    ("M12", "whole-token match", "        if bare in self.tokens:\n            return True\n",
     "        if any(t.startswith(bare) for t in self.tokens):\n            return True\n",
     "dotted identifier must match a whole token, not a prefix"),
    ("M13", "every dotted segment must exist", "all(s in self.tokens for s in segments)",
     "any(s in self.tokens for s in segments)", "unknown method on a real receiver is refused"),
    ("M14", "legend labels", "            if word in labels:\n                continue\n", "",
     "legend label in the same file resolves"),
    ("M15", "no first-cell label exemption", "    labels = {span.content for span in spans if span.legend}",
     '    labels = {span.content for span in spans if span.legend or lines[span.start_line].lstrip().startswith("| `")}',
     "a table keyed by a missing identifier is refused"),
    ("M16", "span markers exempt", "        if span.marked or not any(", "        if not any(",
     "external marker exempts a third-party identifier"),
    ("M17", "not-committed marker", "absent|not committed|uncommitted", "absent|uncommitted",
     "a not-committed marker on the span passes"),
    ("M18", "flag resolution", "            for flag in flags:", "            for flag in []:",
     "unknown flag on a real script is refused"),
    ("M19", "flags at the merge base", "            oid = self.base_blobs.get(path)", "            oid = None",
     "a flag only the merge-base script accepted resolves"),
    ("M20", "chained commands", "    for segment in COMMAND_SEPARATOR.split(content):", "    for segment in [content]:",
     "missing script in a chained command is refused"),
    ("M21", "quoted script paths", "            words = shlex.split(segment)", "            words = segment.split()",
     "a quoted script path is checked"),
    ("M22", "./ is explicit", '        if "/" not in path and not dot_slash:', '        if "/" not in path:',
     "a ./ script is an explicit invocation"),
    ("M35", "bare scratch names skipped", '        if "/" not in path and not dot_slash:', "        if False:",
     "a bare scratch script name is not a repository script"),
    ("M36", "patterns are not scripts", '        if not path.endswith(SCRIPT_EXTENSIONS) or re.search(r"[*?\\[{}]|\\.\\.\\.|<|>", path):',
     "        if not path.endswith(SCRIPT_EXTENSIONS):", "glob, elided and placeholder paths are patterns, not scripts"),
    ("M23", "an interpreter is explicit", "            explicit = True\n            i += 1\n", "            i += 1\n",
     "an interpreter makes a misspelled top-level directory count"),
    ("M24", "bare paths need a top-level directory",
     "            if not explicit and not index.in_repository_tree(script):", "            if False:",
     "paths outside repository top-level directories are not scripts"),
    ("M25", "skill-relative suffix resolution",
     '        return sorted(p for p in self.paths if p.endswith("/" + path) and self._is_regular(p))', "        return []",
     "script path relative to a skill resolves by suffix"),
    ("M26", "diff against the merge base", '        merge_base,\n        "--",\n        "specs",',
     '        "HEAD",\n        "--",\n        "specs",', "committed added lines are checked against the merge base"),
    ("M27", "hunk counts decide content lines",
     '            if raw.startswith("+"):\n                if current and',
     '            if raw.startswith("+") and not raw.startswith("+++ "):\n                if current and',
     "an added line that starts with ++ is content, not a diff header"),
    ("M28", "-diff attribute ignored", '        "--text",\n', "", "a -diff attribute does not hide added lines"),
    ("M30", "rename detection", '        "--find-renames",\n', '        "--no-renames",\n',
     "a rename inside evidence scope re-checks no old lines"),
    ("M31", "moved-in files checked whole", "            added[path] = {WHOLE_FILE}\n\n    for raw",
     "            pass\n\n    for raw", "a file moved into evidence scope is checked whole"),
    ("M32", "review receipts cannot vouch", '    return not (path.endswith(".md") or REVIEW_RECEIPT.search(path))',
     '    return not path.endswith(".md")', "a review receipt under specs cannot vouch for an identifier"),
    ("M33", "unreadable evidence is a finding", "    if text is None:\n        return [\n",
     "    if text is None:\n        return [] and [\n", "a symlinked evidence file is refused"),
    ("M34", "no symlinked ancestor directories", "        if not stat.S_ISDIR(info.st_mode):\n            return None\n", "",
     "files behind a symlinked tracked directory cannot vouch"),
    ("M37", "pinned diff prefixes", '        "--src-prefix=a/",\n        "--dst-prefix=b/",\n', "",
     "a diff.noprefix configuration does not hide added lines"),
    ("M38", "LF-only line split", '    lines = text.split("\\n")\n    if lines and', "    lines = text.splitlines()\n    if lines and",
     "an unchanged U+2028 line does not shift added line numbers"),
    ("M39", "status cells are claims",
     '    if table_row and any(STATUS_CELL.match(cell) for cell in prose.split("|")):\n        return True\n', "",
     "a bare unavailable status cell is a claim"),
    ("M40", "list items are blocks",
     "        elif LIST_ITEM.match(line):\n            # Each list item is its own record; continuation lines join it.\n"
     "            flush()\n            paragraph.append(i)\n", "", "each list item needs its own attempt"),
    ("M41", "records cannot vouch for flags", " and is_index_source(p)):", "):",
     "a record cannot vouch for a flag of the script beside it"),
    ("M42", "env wrapper", '        if i < len(words) and words[i] == "env":', "        if False:",
     "an env wrapper does not hide a missing script"),
    ("M43", "versioned interpreters", r'python(?:\d+(?:\.\d+)*)?', "python3?",
     "a versioned interpreter does not hide a missing script"),
    ("M44", "candidates must be regular files",
     "        return path in self.base_blobs or (path in self.work_paths and safe_read(self.root, path) is not None)",
     "        return True", "a dangling tracked symlink is not a script"),
    ("M45", "linear span-to-line mapping",
     "            while line_cursor + 1 < len(offsets) and offsets[line_cursor + 1] <= start:\n"
     "                line_cursor += 1\n            first = line_cursor\n",
     "            first = max(n for n, off in enumerate(offsets) if off <= start)\n",
     "a 40,000-line paragraph must finish within the bound"),
    ("M46", "env options with operands", '                i += 2 if words[i] in ("-u", "--unset", "-C", "--chdir") else 1',
     "                i += 1", "env options with operands do not hide a missing script"),
    ("M47", "status needs a delimiter", r'\s*(?:$|[(:;,.—–（：；，。-])",', r'(?![\w-])",',
     "a leading status word used descriptively is not a status"),
    ("M48", "C-quoted paths decoded", '            target = unquote_git_path(raw[4:].rstrip("\\t"))',
     '            target = raw[4:].rstrip("\\t")', "a non-ASCII evidence file name is checked"),
    ("M49", "header TAB stripped", '            target = unquote_git_path(raw[4:].rstrip("\\t"))',
     "            target = unquote_git_path(raw[4:])", "a tracked evidence path with a space is checked"),
    ("M50", "no phantom final line", '    if lines and lines[-1] == "":\n        lines.pop()\n', "",
     "a one-line file counts one line"),
]


def run_suite(repo: Path, gate: Path) -> tuple[int, str]:
    env = dict(os.environ, EVIDENCE_CLAIMS_GATE=str(gate))
    proc = subprocess.run(["bash", str(repo / SUITE)], capture_output=True, text=True, env=env, timeout=300)
    return proc.returncode, proc.stdout + proc.stderr


def first_fail(output: str) -> str:
    for line in output.splitlines():
        if line.startswith("FAIL: "):
            return line[len("FAIL: ") :]
    return ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".")
    args = parser.parse_args()
    repo = Path(args.repo).resolve()
    source = (repo / GATE).read_text()
    work = Path(tempfile.mkdtemp(prefix="evidence-claims-mutants."))
    try:
        control = work / "control.py"
        control.write_text(source)
        rc, out = run_suite(repo, control)
        if rc != 0:
            print(f"control_failed rc={rc}: {first_fail(out)}")
            return 1
        print("control rc=0")
        killed = 0
        for mid, guard, old, new, owner in MUTANTS:
            if source.count(old) != 1:
                print(f"{mid} {guard}: anchor_not_unique count={source.count(old)}")
                return 2
            mutant = work / f"{mid}.py"
            mutant.write_text(source.replace(old, new))
            rc, out = run_suite(repo, mutant)
            failed = first_fail(out)
            attributed = rc != 0 and failed.startswith(owner)
            killed += attributed
            print(f"{mid} {guard}: rc={rc} first_fail={failed.split(':', 1)[0] or '-'} "
                  f"{'killed' if attributed else 'NOT-ATTRIBUTED'}")
        print(f"mutation_walk: {killed}/{len(MUTANTS)} killed by their owning case")
        return 0 if killed == len(MUTANTS) else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
