#!/usr/bin/env python3
"""confined_claude.py — run a tested agent where it can see only its own run.

An agent under test may look for the answer: other samples of the same task, older batches, the
task files with their solutions, or the transcript of the session that wrote them. This hides them.
`confined()` wraps a command in bubblewrap (Linux only): system directories, the agent's tools and
the named login files are read-only, the run's own directory is writable, and nothing else of the
machine is there. The home directory and /tmp start empty and vanish with the run.

Used as a program it stands in for `claude`, for skill-paired-eval.py:
    python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --claude eval/confined_claude.py ...
CODE_QUALITY_CLAUDE_CONFIG names the configuration directory whose login is used (default ~/.claude).

WHAT IT IS NOT: a security boundary against hostile code. The network stays open, because the agent
has to reach its model, and the agent can read the login it runs with.
"""
import os
import re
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


def forget_earlier_attempts(run_dir, transcripts):
    """An interrupted attempt at this same sample must not be readable by the next one. The name of the
    transcript folder is not unique to a path, so only sessions that name this run are removed."""
    for path in Path(run_dir).glob("transcript-*.jsonl"):
        path.unlink()
    for path in transcripts.glob("*.jsonl"):
        if f'"cwd":"{run_dir}/' in path.read_text(encoding="utf-8", errors="replace"):
            path.unlink()


def main():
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
    # The runner collects this run's transcript from here afterwards. Only this run's folder is shown.
    transcripts = home / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
    transcripts.mkdir(parents=True, exist_ok=True)
    forget_earlier_attempts(run_dir, transcripts)
    command = confined([claude, *sys.argv[1:]], run_dir, os.getcwd(),
                       {config / ".credentials.json": home / ".claude/.credentials.json"}, writable=[transcripts])
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
