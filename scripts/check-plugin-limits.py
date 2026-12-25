#!/usr/bin/env python3
"""Keep the repository small enough to be installed as an Orca plugin.

Orca installs a plugin from the files of a tagged commit and refuses more than
2,000 files or 50 MiB. Its plugin directory also refuses symlinks, submodules
and binary files other than images and web fonts. This check reads the files
from Git's index, which is what the next commit contains, warns before a limit
is reached, and refuses files in specs/: plans, review results and test records
are not committed (AGENTS.md).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from _repo_text import display

MAX_FILES = 2000
MAX_BYTES = 50 * 1024 * 1024
WARN_FILES = 1800
WARN_BYTES = 45 * 1024 * 1024
BINARY_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico", ".woff", ".woff2")
SYMLINK = "120000"
SUBMODULE = "160000"


def git(root: Path, *args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], input=stdin, check=True, capture_output=True).stdout


def tracked_files(root: Path) -> dict[str, tuple[str, str]]:
    """Map each path in the index to its mode and object name."""
    entries = {}
    for entry in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            mode, oid, _stage = meta.decode("ascii").split()
            entries[os.fsdecode(name)] = (mode, oid)
    return dict(sorted(entries.items()))


def read_blobs(root: Path, oids: list[str]) -> dict[str, tuple[int, bool]]:
    """Map each object name to its size and whether it has a NUL byte."""
    output = git(root, "cat-file", "--batch", stdin="".join(f"{oid}\n" for oid in oids).encode("ascii"))
    blobs = {}
    position = 0
    for oid in oids:
        end = output.index(b"\n", position)
        size = int(output[position:end].split()[2])
        start, position = end + 1, end + 1 + size
        blobs[oid] = (size, output.find(b"\0", start, position) >= 0)
        position += 1
    return blobs


def check(
    root: Path,
    *,
    warn_files: int = WARN_FILES,
    max_files: int = MAX_FILES,
    warn_bytes: int = WARN_BYTES,
    max_bytes: int = MAX_BYTES,
) -> tuple[list[str], list[str], int, int]:
    """Return findings, warnings, the number of files and their size in bytes."""
    findings: list[str] = []
    warnings: list[str] = []
    tracked = tracked_files(root)
    blobs = read_blobs(root, sorted({oid for mode, oid in tracked.values() if mode != SUBMODULE}))
    files = len(tracked)
    size = 0
    for path, (mode, oid) in tracked.items():
        if path.lower().startswith("specs/"):
            findings.append(f"plugin-record: {display(path)}: records are not committed")
        if mode == SUBMODULE:
            findings.append(f"plugin-submodule: {display(path)}: Orca does not install submodules")
            continue
        blob_size, binary = blobs[oid]
        size += blob_size
        if mode == SYMLINK:
            findings.append(f"plugin-symlink: {display(path)}: Orca's directory refuses symlinks")
        elif binary and not path.lower().endswith(BINARY_SUFFIXES):
            findings.append(f"plugin-binary: {display(path)}: only images and web fonts may be binary")
    for label, value, warn, limit in (
        ("files", files, warn_files, max_files),
        ("bytes", size, warn_bytes, max_bytes),
    ):
        if value > limit:
            findings.append(f"plugin-limit: {value} {label}: Orca accepts at most {limit}")
        elif value >= warn:
            warnings.append(f"plugin_limit_near: {value} {label}, and Orca accepts at most {limit}")
    return findings, warnings, files, size


def main() -> int:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    root = Path(os.fsdecode(git(folder, "rev-parse", "--show-toplevel").removesuffix(b"\n")))
    findings, warnings, files, size = check(root)
    for line in findings + warnings:
        print(line)
    if any(line.startswith("plugin-record: ") for line in findings):
        print(
            "  fix: keep plans, review results and test records out of Git. "
            "Release notes go to docs/release-notes/<version>.md."
        )
    if findings:
        print("plugin_limits_failed: Orca could not install this commit, or could not list it")
        return 1
    print(f"plugin_limits_ok: {files} files, {size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
