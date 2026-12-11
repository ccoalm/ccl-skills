#!/usr/bin/env python3
"""Export a committed CCL snapshot as two local Codex plugins."""

import argparse
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile


MARKETPLACE = "ccl-skills-split"
SKILLS = "ccl-skills"
HOOKS = "ccl-hooks"
SKILLS_MANIFEST = ".codex-plugin/plugin.json"
HOOK_MANIFEST = "hooks/hooks.json"
RUNTIME_FILES = frozenset({
    HOOK_MANIFEST,
    "agent-context/session-start.md",
    "agent-context/session-policy.md",
    "agent-context/stop-recheck.md",
    "agent-context/subagent-start.md",
    "scripts/owner-dispatch/owner-dispatch.sh",
})


def hook_runtime(path):
    """Select runtime dependencies without importing repo tests or other hosts."""
    if path.as_posix() in RUNTIME_FILES:
        return True
    if len(path.parts) == 3 and path.parts[0] == "skills" and path.name == "SKILL.md":
        # Host input verifies a skill read against these canonical bytes.
        return True
    return (path.parent == PurePosixPath("hooks") and path.suffix in (".sh", ".py")
            and not path.name.startswith("test_") and path.name != "agy-bridge.py")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def copy_entry(archive, member, root, path):
    if not member.isfile():
        raise ValueError(f"snapshot entry is not a regular file: {path}")
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with archive.extractfile(member) as source, target.open("xb") as output:
        shutil.copyfileobj(source, output)
    target.chmod(0o755 if member.mode & 0o111 else 0o644)


def export(destination):
    snapshot = subprocess.check_output(
        ["git", "archive", "--format=tar", "HEAD", "--",
         SKILLS_MANIFEST, "skills", "hooks", "agent-context",
         "scripts/owner-dispatch/owner-dispatch.sh"],
        timeout=60,
    )
    destination.mkdir()  # Reserve the output without replacing an existing path.
    try:
        skills = destination / "plugins" / SKILLS
        hooks = destination / "plugins" / HOOKS
        found = set()
        with tarfile.open(fileobj=io.BytesIO(snapshot)) as archive:
            for member in archive:
                if member.isdir():
                    continue
                path = PurePosixPath(member.name)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError(f"unexpected snapshot path: {path}")
                if path.as_posix() == SKILLS_MANIFEST or path.parts[0] == "skills":
                    copy_entry(archive, member, skills, path)
                if hook_runtime(path):
                    copy_entry(archive, member, hooks, path)
                    found.add(path.as_posix())
        if missing := RUNTIME_FILES - found:
            raise ValueError(f"missing hook runtime files: {', '.join(sorted(missing))}")
        write_json(hooks / SKILLS_MANIFEST, {
            "name": HOOKS,
            "description": "CCL hook runtime and canonical skill-read evidence",
            "hooks": f"./{HOOK_MANIFEST}",
            # An explicit scan root keeps canonical copies out of discovery.
            "skills": "./.codex-plugin",
        })
        write_json(destination / ".agents/plugins/marketplace.json", {
            "name": MARKETPLACE,
            "plugins": [
                {"name": name, "source": {"source": "local", "path": f"./plugins/{name}"},
                 "policy": {"installation": "AVAILABLE"}}
                for name in (SKILLS, HOOKS)
            ],
        })
    except BaseException:
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path,
                        help="new output directory with an existing parent")
    args = parser.parse_args()
    try:
        export(args.destination)
    except FileExistsError as exc:
        parser.exit(1, f"Cannot export: {exc.filename} already exists. Use a new directory.\n")
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Cannot export: {exc}\n")
    print(args.destination.resolve())


if __name__ == "__main__":
    main()
