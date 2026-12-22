#!/usr/bin/env python3
"""confined_claude.py — run a tested agent where it can see only its own run.

An agent under test may look for the answer: other samples of the same task, older batches, the
task files with their solutions, or the transcript of the session that wrote them. This hides them.
`confined()` wraps a command in bubblewrap (Linux only): system directories, the agent's tools and
the named login files are read-only, the run's own directory is writable, and nothing else of the
machine is there. The home directory and /tmp start empty and vanish with the run.

Used as a program it stands in for `claude`, and confines the hidden tests, for skill-paired-eval.py:
    python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py \\
        --claude eval/confined_claude.py --test-wrapper eval/confined_claude.py ...
Claude Code's transcripts go to claude-projects/ in the run's own directory, never to the operator's ~/.claude.
CODE_QUALITY_CLAUDE_CONFIG names the configuration directory whose login is used (default ~/.claude).

WHAT IT IS NOT: a security boundary against hostile code. The network stays open, because the agent
has to reach its model, and the agent can read the login it runs with.
"""
import os
import shutil
import sys
from pathlib import Path

SYSTEM = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc", "/opt", "/run/systemd/resolve")
ANSWERS = "code-quality-tasks"
TOOLS = ("claude", "codex", "opencode", "go", "node", "npm", "python3", "uv")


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
    """`logins` and `writable` map a real file or directory to the path the agent sees; `readable` are
    directories shown at their own paths."""
    args = ["bwrap", "--unshare-pid", "--die-with-parent", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--dir", str(Path.home())]
    for path in SYSTEM:
        args += ["--ro-bind-try", path, path]
    for path in [*tool_dirs(), *map(str, readable)]:
        args += ["--ro-bind", path, path]
    for source, inside in logins.items():
        args += ["--ro-bind", os.path.realpath(source), str(inside)]
    for source, inside in [*dict(writable).items(), (run_dir, run_dir)]:
        args += ["--bind", str(source), str(inside)]
    for root in [*readable, run_dir]:  # an export of a newer commit carries the answers
        for path in Path(root).rglob(ANSWERS):
            args += ["--tmpfs", str(path)]
    return [*args, "--chdir", str(cwd), "--", *command]


def forget_earlier_attempts(run_dir):
    """An interrupted attempt at this same sample must not be readable by the next one."""
    session = "-".join("[0-9a-f]" * n for n in (8, 4, 4, 4, 12))
    for path in [run_dir / "claude-projects", *run_dir.glob(f"transcript-{session}*")]:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)


def main():
    if sys.argv[1:2] == ["--hidden-test"]:  # RUN_DIR CACHE_DIR -- COMMAND
        run_dir, cache, command = sys.argv[2], sys.argv[3], sys.argv[5:]
        command = confined(command, run_dir, os.getcwd(), {}, writable={cache: cache})
        os.execvp(command[0], command)
    claude = shutil.which("claude")
    if not claude:
        sys.exit("confined_claude: claude is not on PATH")
    for name in [n for n in os.environ if n.startswith("ORCA_")]:
        del os.environ[name]
    run_dir = os.environ.get("GIT_CEILING_DIRECTORIES")  # skill-paired-eval.py sets it to the run's directory
    if not run_dir:
        if sys.argv[1:] != ["--version"]:
            sys.exit("confined_claude: start it through skill-paired-eval.py --claude")
        os.execv(claude, [claude, "--version"])
    home = Path.home()
    config = Path(os.environ.get("CODE_QUALITY_CLAUDE_CONFIG") or home / ".claude")
    forget_earlier_attempts(Path(run_dir))
    transcripts = Path(run_dir) / "claude-projects"  # skill-paired-eval.py collects them from here
    transcripts.mkdir(mode=0o700)
    command = confined([claude, *sys.argv[1:]], run_dir, os.getcwd(),
                       {config / ".credentials.json": home / ".claude/.credentials.json"},
                       writable={transcripts: home / ".claude/projects"})
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
