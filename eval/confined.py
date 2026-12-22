#!/usr/bin/env python3
"""confined.py — run a tested agent, or the hidden tests over its work, where it can see only its own run.

An agent under test may look for the answer: other samples of the same task, older batches, the
task files with their solutions, or the transcript of the session that wrote them. This hides them.
`confined()` wraps a command in bubblewrap (Linux only): system directories, the agent's tools and
the named login files are read-only, the run's own directory is writable, and nothing else of the
machine is there. The home directory and /tmp start empty and vanish with the run.

Used as a program it is the --test-wrapper of skill-paired-eval.py:
    confined.py --hidden-test RUN_DIR CACHE_DIR -- COMMAND

NOT FOR CLAUDE CODE. It must use its own login directory and be able to write a renewed token back.
A login that is copied, linked or mounted into the sandbox, read-only too, breaks that: once the token
is renewed elsewhere, or the renewal cannot be written, the whole account is signed out.

WHAT IT IS NOT: a security boundary against hostile code. The network stays open, because the agent
has to reach its model, and the agent can read the login it runs with.
"""
import os
import shutil
import sys
from pathlib import Path

SYSTEM = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc", "/opt", "/run/systemd/resolve")
ANSWERS = "code-quality-tasks"
TOOLS = ("codex", "opencode", "go", "node", "npm", "python3", "uv")


def tool_dirs():
    """Where the tools live when that is under the home directory: their links and their targets."""
    home, found = str(Path.home()), set()
    for name in TOOLS:
        path = shutil.which(name)
        if not path:
            continue
        real = Path(os.path.realpath(path))
        if "node_modules" in real.parts:  # a package's command: npm links it from the prefix
            target = Path(*real.parts[:real.parts.index("node_modules") + 1])
        elif (real.parent.name == "bin" and name in ("go", "node", "python3")
              and real.parent.parent not in (Path.home(), Path.home() / ".local")):
            target = real.parent.parent  # these need the rest of their installation
        else:
            target = real.parent
        found.update(str(d) for d in (Path(path).parent, target) if str(d).startswith(home + os.sep))
    return sorted(found)


def confined(command, run_dir, cwd, logins, readable=(), writable=()):
    """`logins` maps a real file to the path the agent sees; `readable` and `writable` are directories
    shown at their own paths."""
    args = ["bwrap", "--unshare-pid", "--die-with-parent", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--dir", str(Path.home())]
    for path in SYSTEM:
        args += ["--ro-bind-try", path, path]
    for path in [*tool_dirs(), *map(str, readable)]:
        args += ["--ro-bind", path, path]
    for source, inside in logins.items():
        args += ["--ro-bind", os.path.realpath(source), str(inside)]
    for path in [*map(str, writable), str(run_dir)]:
        args += ["--bind", path, path]
    for root in [*readable, run_dir]:  # an export of a newer commit carries the answers
        for path in Path(root).rglob(ANSWERS):
            args += ["--tmpfs", str(path)]
    return [*args, "--chdir", str(cwd), "--", *command]


def main():
    if len(sys.argv) < 6 or sys.argv[1] != "--hidden-test" or sys.argv[4] != "--":
        print("usage: confined.py --hidden-test RUN_DIR CACHE_DIR -- COMMAND", file=sys.stderr)
        sys.exit(2)
    run_dir, cache, command = sys.argv[2], sys.argv[3], sys.argv[5:]
    command = confined(command, run_dir, os.getcwd(), {}, writable=[cache])
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
