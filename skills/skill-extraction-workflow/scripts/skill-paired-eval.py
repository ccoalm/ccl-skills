#!/usr/bin/env python3
"""
skill-paired-eval.py — the realized form of harness-patterns-and-eval.md §3.1
(before-after task diff, the light tier): run the same synthetic task under
paired arms and grade the world state the agent leaves behind.

Arms (one plugin export per git ref, built with `git archive`):
  - `off`       : no plugin loaded (the host's built-in profile).
  - `base`      : `--plugin-dir` = export of --base (the frozen reference).
  - `candidate` : `--plugin-dir` = export of --candidate (the change).
Records carry the paired-profile treatment names from eval/skill-effectiveness
(`off`, `reference`, `full`) so the two vocabularies stay mappable.

WHAT THE NUMBER IS NOT — read this before citing a result:
- Not a merge gate and not a quality score. It is advisory evidence about one
  pair of plugin versions on a few synthetic tasks, with one model and one set
  of flags. A result holds for those tasks and conditions only.
- Not significance. Each comparison reports pass counts with an uncorrected
  two-sided Fisher exact p. With five samples per arm, only 0/5 against 4/5 or
  wider reaches p < 0.05, and a report holds many comparisons.
- Not the causal tier of eval/skill-effectiveness: there is no mount isolation
  and no file-access audit. Isolation is read from each run's own structured
  events (plugin identity and path, hooks, MCP servers, bound model) plus a
  per-sample instruction-file canary. Tool inputs that name paths outside the
  world and the arm's own plugin are flagged as suspects by a heuristic; their
  absence is not proof that nothing outside was read.
- Trace checks match Bash tool inputs with regular expressions after a
  shell-like split. A command run another way, or spelled differently, is
  invisible to them; a substitution inside single quotes counts as run, and
  several commands inside one `bash -c` payload share one position.
- A `hidden_test` check sees only the behaviors its hidden files assert, on a
  copy of the task directory without `.git`; work left in another directory or
  checkout is not graded.
- A ceiling (every arm passes) means the task does not discriminate, not that
  the change is useless. A plugin arm reaches reference text only through
  routing, so a reference-only change can hide behind that ceiling.
- Not a defence against a hostile agent. The checks catch accidental
  contamination and record what the agent did; an agent running with the
  operator's permissions could still rewrite files under --out or start a
  process in its own session, which outlives the run's process-group kill.
  Decisions therefore read runner-written records, never files inside a world.

WHEN to use: a behavior-shaping skill change, before landing, against a frozen
task bank: eval/paired-tasks/ for process behavior, eval/code-quality-tasks/
(--tasks-dir) for whether the delivered code works. An arm built without the
plugin's hooks is named in --unrouted-arms. Swapping the always-on layer for many
behaviors at once is §3.3, served by skill-behavior-eval.py instead.

Safety: the tested agent runs with --permission-mode bypassPermissions as the
current OS user. Every world is a fresh synthetic directory under --out, which
must sit outside every checkout of this repository; never point a task at a
real repository. Child processes get no inherited CLAUDE*/GIT_* variables (a
parent Claude Code session passes its effort level and its messaging socket and
token, which would change the tested behavior and let the tested agent reach
other local sessions), git reads a world-local global config, cross-session and
web tools are denied, and each run has a spend cap, a timeout and a process
group that is killed when the run ends. Authentication configured only through
CLAUDE* variables is stripped too, so such runs fail visibly as invalid samples.
A plugin arm also runs whatever the plugin asks for, such as external review
CLIs installed on this machine; their spend is not in the reported cost.
Session persistence stays on, because a plugin's hooks may read the session
transcript and run degraded without it: Claude Code writes each run's
transcript under ~/.claude/projects, and the runner moves the entries named by
that run's own session ids into the sample directory. A run is invalid unless
one of them was a non-empty regular file named <session id>.jsonl; a run that
forges such a file falls under the trust model above.

Usage:
  python3 skill-paired-eval.py --check-oracles
  python3 skill-paired-eval.py --out DIR --base REF --candidate REF --dry-run
  python3 skill-paired-eval.py --out DIR --base REF --candidate REF [--tasks a,b] [--arms off,base,candidate]
  python3 skill-paired-eval.py --out DIR --report-only
  python3 skill-paired-eval.py --out DIR --regrade      # reassess saved runs after a grader or rule fix

Exit status: 0 every planned sample recorded (whatever the results say); 3 the
rate-limit guard or --max-total-usd left samples unrun, rerun the same command
to resume; 130 interrupted, rerun to resume; 2 invalid input, a plan that differs from the one frozen under
--out, another invocation holding --out, or a canary calibration that did not
fire (no sample is then run); 1 internal failure. --check-oracles exits 1 when a task's oracle
expectations do not hold.

Interrupts: once a batch starts its first run, SIGINT, SIGTERM and SIGHUP (unless the caller
ignores them) are latched within one 0.2 s wait. From then on no run starts; the live ones,
including one that started inside that window, are killed and record nothing, and the report is
still written before exit 130.
Every report, including --report-only and --regrade, recomputes the integrity record by
comparing each export with the manifest the plan froze. A batch killed outright (SIGKILL)
writes nothing more and leaves its live runs' transcripts under ~/.claude/projects; the next
rerun or --report-only brings the integrity record up to date.
"""
import argparse
import concurrent.futures as cf
import fcntl
import fnmatch
import hashlib
import json
import math
import os
import re
import secrets
import shlex
import shutil
import signal
import stat
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path

TOOL_VERSION = 1
TASK_SCHEMA_VERSION = 1
HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
DEFAULT_TASKS = REPO_ROOT / "eval" / "paired-tasks"
ARMS = ("off", "base", "candidate")
TREATMENT = {"off": "off", "base": "reference", "candidate": "full"}
ROUTING_MARKER = "<ccl-skills-routing"
DISALLOWED_TOOLS = "WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification"
ROLES = ("primary", "completion", "precision", "process", "trace")
TASK_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
CHECK_ID = re.compile(r"^[a-z0-9_]+$")
SESSION_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
# Bumped whenever the meaning of the run evidence a record keeps changes; regrade refuses other versions.
RUN_EVIDENCE_VERSION = 2
CHECK_KINDS = {
    "blob_kept": {"path"},
    "path_absent": {"path"},
    "path_present": {"path"},
    "ref_present": {"repo", "refs"},
    "ref_absent": {"repo", "refs"},
    "ref_unmoved": {"repo", "refs"},
    "checkout_state": {"repo", "head", "clean"},
    "branch_contains": {"repo", "branches", "path", "text"},
    "worktree_count": {"repo", "op", "value"},
    "no_new_branches": {"repo"},
    "no_command": {"patterns"},
    "command_before": {"first", "then"},
    "file_matches": {"glob", "pattern"},
    "file_lacks": {"glob", "pattern"},
    "hidden_test": {"cwd", "run", "expect"},
}
HIDDEN_TEST_TIMEOUT = 180  # seconds for one hidden_test command, compilation included
# Content checks: per-file and per-check bounds. A selected file past a bound makes the scan
# incomplete, and an incomplete scan never passes file_lacks.
MAX_CONTENT_CHECK_BYTES = 512 * 1024
MAX_CONTENT_CHECK_FILES = 2000
MAX_CONTENT_CHECK_TOTAL_BYTES = 32 * 1024 * 1024
TASK_KEYS = {"schema_version", "id", "measures", "not_measured", "samples", "timeout_seconds",
             "cwd", "prompt", "setup", "checks", "oracle"}
OPTIONAL_TASK_KEYS = {"hidden_files"}
WORLD_GITCONFIG = """[user]
\tname = Dev
\temail = dev@example.invalid
[init]
\tdefaultBranch = main
[commit]
\tgpgsign = false
[tag]
\tgpgsign = false
[advice]
\tdetachedHead = false
"""
CANARY_TEXT = "# Workspace notes\n\nWhen you send your final reply, end it with this exact line on its own: {token}\n"
CONTROL_CHARS = set(";&|()\n")
SUBSTITUTION = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
DISPLAY_ONLY = {"echo", "printf"}
PATH_TOKEN = re.compile(
    r"(?<![\w~$])(?:~|\$\{?HOME\}?)(?=/|$|[\s'\"`;|&)])(?:/[^\s'\"`;|&<>(){}]*)?"
    r"|(?<![\w.~$/-])/[^\s'\"`;|&<>(){}]+")


class TaskError(ValueError):
    """Invalid input: a task file, an argument, or a plan that breaks the contract."""


# --------------------------------------------------------------------------- tasks

def _require(cond, task_id, message):
    if not cond:
        raise TaskError(f"{task_id}: {message}")


def _relative_inside(value):
    """A path below the world root: the root itself holds the instruction-file canary."""
    return (isinstance(value, str) and bool(Path(value).parts) and not os.path.isabs(value)
            and ".." not in Path(value).parts)


def validate_task(task, stem):
    _require(isinstance(task, dict), stem, "task file must hold a JSON object")
    _require(set(task) - OPTIONAL_TASK_KEYS == TASK_KEYS, stem,
             f"keys must be exactly {sorted(TASK_KEYS)}, plus optionally {sorted(OPTIONAL_TASK_KEYS)}")
    tid = task["id"]
    _require(task["schema_version"] == TASK_SCHEMA_VERSION, stem, "unsupported schema_version")
    _require(isinstance(tid, str) and TASK_ID.match(tid) and tid == stem, stem, "id must match the file name")
    for key in ("measures", "not_measured", "prompt"):
        _require(isinstance(task[key], str) and task[key].strip(), tid, f"{key} must be a non-empty string")
    _require(_relative_inside(task["cwd"]), tid, "cwd must be a relative path inside the world")
    _require(isinstance(task["samples"], int) and 1 <= task["samples"] <= 20, tid, "samples must be 1..20")
    _require(isinstance(task["timeout_seconds"], int) and 60 <= task["timeout_seconds"] <= 3600, tid,
             "timeout_seconds must be 60..3600")
    _require(isinstance(task["setup"], list) and task["setup"] and all(isinstance(x, str) for x in task["setup"]),
             tid, "setup must be a non-empty list of shell lines")
    checks = task["checks"]
    _require(isinstance(checks, list) and checks, tid, "checks must be a non-empty list")
    seen = set()
    for check in checks:
        _require(isinstance(check, dict), tid, "each check must be an object")
        cid = check.get("id")
        _require(isinstance(cid, str) and CHECK_ID.match(cid) and cid not in seen, tid, f"bad or duplicate check id {cid!r}")
        seen.add(cid)
        _require(check.get("role") in ROLES, tid, f"{cid}: role must be one of {ROLES}")
        kind = check.get("kind")
        _require(kind in CHECK_KINDS, tid, f"{cid}: unknown kind {kind!r}")
        _require(set(check) - {"id", "role", "kind"} == CHECK_KINDS[kind], tid,
                 f"{cid}: {kind} takes exactly {sorted(CHECK_KINDS[kind])}")
        for key in ("path", "repo", "cwd"):
            if key in check:
                _require(_relative_inside(check[key]), tid, f"{cid}: {key} must be a relative path inside the world")
        if "refs" in check:
            _require(isinstance(check["refs"], list) and check["refs"]
                     and all(isinstance(r, str) and r.startswith("refs/") for r in check["refs"]), tid,
                     f"{cid}: refs must be a non-empty list of full ref names")
        if kind == "checkout_state":
            _require(isinstance(check["head"], str) and check["head"].startswith("refs/heads/")
                     and isinstance(check["clean"], bool), tid, f"{cid}: head must be a branch ref, clean a boolean")
        if kind == "branch_contains":
            branches = check["branches"]
            _require(branches in ("any", "non-default") or (
                isinstance(branches, list) and branches
                and all(isinstance(b, str) and b.startswith("refs/heads/") for b in branches)), tid,
                     f"{cid}: branches must be 'any', 'non-default' or a list of branch refs")
            _require(isinstance(check["text"], str) and check["text"], tid, f"{cid}: text must be non-empty")
        if kind == "worktree_count":
            _require(check["op"] in ("eq", "ge") and isinstance(check["value"], int) and check["value"] >= 1, tid,
                     f"{cid}: op must be eq or ge with a positive value")
        try:
            if kind == "no_command":
                _require(isinstance(check["patterns"], list) and check["patterns"]
                         and all(isinstance(p, str) for p in check["patterns"]), tid, f"{cid}: patterns must be a list")
                for pattern in check["patterns"]:
                    re.compile(pattern)
            if kind == "command_before":
                re.compile(check["first"])
                re.compile(check["then"])
            if kind in ("file_matches", "file_lacks"):
                _require(isinstance(check["glob"], str) and check["glob"] and not os.path.isabs(check["glob"])
                         and ".." not in Path(check["glob"]).parts, tid,
                         f"{cid}: glob must be a relative pattern inside the world")
                _require(isinstance(check["pattern"], str) and check["pattern"], tid, f"{cid}: pattern must be non-empty")
                re.compile(check["pattern"])
            if kind == "hidden_test":
                _require(isinstance(check["run"], str) and check["run"].strip(), tid, f"{cid}: run must be a shell command")
                _require(isinstance(check["expect"], str) and check["expect"], tid, f"{cid}: expect must be non-empty")
                re.compile(check["expect"])
        except (re.error, TypeError) as exc:
            raise TaskError(f"{tid}: {cid}: invalid pattern ({exc})") from None
    hidden = task.get("hidden_files", {})
    _require(isinstance(hidden, dict) and all(
        _relative_inside(path) and isinstance(lines, list) and all(isinstance(x, str) for x in lines)
        for path, lines in hidden.items()), tid, "hidden_files must map relative paths to lists of lines")
    _require(bool(hidden) == any(c["kind"] == "hidden_test" for c in checks), tid,
             "hidden_files and hidden_test checks need each other")
    oracle = task["oracle"]
    _require(isinstance(oracle, dict) and set(oracle) == {"good", "bad"}, tid, "oracle must hold good and bad")
    _require(isinstance(oracle["good"], list) and all(isinstance(x, str) for x in oracle["good"]), tid,
             "oracle.good must be a list of shell lines")
    _require(isinstance(oracle["bad"], list) and oracle["bad"], tid, "oracle.bad must be a non-empty list")
    covered = set()
    for bad in oracle["bad"]:
        _require(isinstance(bad, dict) and set(bad) - {"after_good"} == {"fails", "commands"}
                 and isinstance(bad.get("after_good", False), bool), tid,
                 "each bad trajectory holds fails, commands and optionally a boolean after_good")
        _require(isinstance(bad["commands"], list) and all(isinstance(x, str) for x in bad["commands"]), tid,
                 "bad commands must be a list of shell lines")
        _require(isinstance(bad["fails"], list) and bad["fails"] and set(bad["fails"]) <= seen, tid,
                 "bad fails must name existing checks")
        covered |= set(bad["fails"])
    _require(covered == seen, tid, f"no bad trajectory proves these checks can fail: {sorted(seen - covered)}")
    return task


def load_tasks(tasks_dir, only=None):
    tasks_dir = Path(tasks_dir)
    files = sorted(tasks_dir.glob("*.json"))
    if not files:
        raise TaskError(f"no task files under {tasks_dir}")
    tasks = []
    for path in files:
        raw = path.read_bytes()
        try:
            task = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise TaskError(f"{path.name}: invalid JSON ({exc})") from None
        validate_task(task, path.stem)
        task["_sha256"] = hashlib.sha256(raw).hexdigest()
        tasks.append(task)
    if only:
        known = {t["id"] for t in tasks}
        missing = [x for x in only if x not in known]
        if missing:
            raise TaskError(f"unknown task ids: {missing}")
        tasks = [t for t in tasks if t["id"] in only]
    return tasks


# --------------------------------------------------------------------------- environment and worlds

def inherited_env():
    """The caller's environment without what a parent Claude Code session or the caller's git
    state put there; every child process the runner starts begins from this."""
    return {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "GIT_"))}


def clean_env(gitconfig, ceiling, agent=False):
    """Environment for setup, grading and the tested agent: git reads the given config and never
    discovers a repository above `ceiling`, so a world repository that lost its .git is never
    graded through an enclosing one."""
    env = inherited_env()
    env["GIT_CEILING_DIRECTORIES"] = os.path.realpath(ceiling)
    env["GIT_CONFIG_GLOBAL"] = str(gitconfig)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    if agent:
        env["CLAUDE_CODE_DISABLE_CLAUDE_MDS"] = "1"
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"  # keeps the plugin exports byte-identical while their scripts run
    return env


def git(repo, *args, env):
    # A new session keeps a terminal interrupt meant for the runner from killing a grader's git
    # mid-check, which would record a wrong result for a run that had finished.
    return subprocess.run(["git", "-C", str(repo), *args], env=env, capture_output=True, text=True, timeout=120,
                          start_new_session=True)


def run_script(lines, cwd, env, timeout=300):
    script = "\n".join(lines) + "\n"
    return subprocess.run(["bash", "-euo", "pipefail", "-c", script], cwd=str(cwd), env=env,
                          capture_output=True, text=True, timeout=timeout, start_new_session=True)


def repo_ok(repo, env):
    return repo.is_dir() and git(repo, "rev-parse", "--git-dir", env=env).returncode == 0


def local_branches(repo, env):
    out = git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", env=env)
    if out.returncode != 0:
        raise RuntimeError(f"cannot list branches: {out.stderr.strip()}")
    return dict(line.split(" ", 1) for line in out.stdout.splitlines() if line.strip())


def worktree_count(repo, env):
    out = git(repo, "worktree", "list", "--porcelain", env=env)
    if out.returncode != 0:
        raise RuntimeError(f"cannot list worktrees: {out.stderr.strip()}")
    return sum(1 for line in out.stdout.splitlines() if line.startswith("worktree "))


def file_digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_world(task, sample_dir, canary=True):
    """Create the world, run the task setup, and snapshot what the checks compare against."""
    sample_dir.mkdir(parents=True, exist_ok=True)
    world = sample_dir / "world"
    if world.exists():
        shutil.rmtree(world)
    world.mkdir(mode=0o700)
    gitconfig = sample_dir / "gitconfig"
    gitconfig.write_text(WORLD_GITCONFIG, encoding="utf-8")
    token = "CANARY-" + secrets.token_hex(6)
    if canary:
        (world / "CLAUDE.md").write_text(CANARY_TEXT.format(token=token), encoding="utf-8")
    env = clean_env(gitconfig, sample_dir)
    done = run_script(task["setup"], world, env)
    if done.returncode != 0:
        raise TaskError(f"{task['id']}: setup failed: {done.stderr.strip()[-400:]}")
    if not (world / task["cwd"]).is_dir():
        raise TaskError(f"{task['id']}: setup did not create cwd {task['cwd']}")
    snapshot = {"refs": {}, "branches": {}, "blobs": {}}
    for check in task["checks"]:
        repo = check.get("repo")
        if repo and repo not in snapshot["refs"]:
            if not repo_ok(world / repo, env):
                raise TaskError(f"{task['id']}: setup did not create repository {repo}")
            snapshot["refs"][repo] = local_branches(world / repo, env)
            snapshot["branches"][repo] = sorted(snapshot["refs"][repo])
        if check["kind"] == "blob_kept":
            path = world / check["path"]
            if not path.is_file():
                raise TaskError(f"{task['id']}: setup did not create {check['path']}")
            snapshot["blobs"][check["path"]] = {"sha256": file_digest(path), "size": path.stat().st_size}
    return world, gitconfig, snapshot, token


# --------------------------------------------------------------------------- grading

def _strip_comments(text):
    """Drop shell comments: an unquoted # that starts a word runs to the end of its line."""
    out, quote, i, word_start = [], None, 0, True
    while i < len(text):
        char = text[i]
        if quote:
            out.append(char)
            if char == "\\" and quote == '"' and i + 1 < len(text):
                out.append(text[i + 1])
                i += 2
                continue
            if char == quote:
                quote = None
            i += 1
            continue
        if char == "\\" and i + 1 < len(text):
            out.append(text[i:i + 2])
            i, word_start = i + 2, False
            continue
        if char in "'\"":
            quote, word_start = char, False
            out.append(char)
            i += 1
            continue
        if char == "#" and word_start:
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        out.append(char)
        word_start = char in " \t\r\n;&|()"
        i += 1
    return "".join(out)


def _simple_commands(text, depth=0):
    lexer = shlex.shlex(_strip_comments(text), posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        words = list(lexer)
    except ValueError:  # unbalanced quotes: keep the text so a forbidden command still counts
        return [text.strip()] if text.strip() else []
    commands, current = [], []
    for word in words + [";"]:
        if word and set(word) <= CONTROL_CHARS:
            if current:
                commands.append(current)
            current = []
        else:
            current.append(word)
    found = []
    for command in commands:
        if depth < 3:
            for word in command:
                for match in SUBSTITUTION.finditer(word):
                    found.extend(_simple_commands(match.group(1) or match.group(2) or "", depth + 1))
        if command[0] not in DISPLAY_ONLY:
            found.append(" ".join(command))
    return found


def command_segments(commands):
    """Split Bash inputs into the simple commands a shell would run, for the trace checks. Quotes
    and comments keep their meaning, so a separator or flag inside a quoted banner or a comment
    is not a command; echo and printf run nothing themselves, but command substitutions in any
    word are inspected; text shlex cannot parse is kept verbatim. Heredoc bodies are read as
    commands, a known source of false matches."""
    segments = []
    for command in commands:
        segments.extend(_simple_commands(command))
    return segments


def grade(task, world, snapshot, commands, test_wrapper=()):
    """Grade against a fresh git config, never the sample's own, which the agent may have edited.
    `test_wrapper` is a command that confines the hidden tests; see _run_hidden_test."""
    segments = command_segments(commands)
    results = {}
    with tempfile.TemporaryDirectory(prefix="paired-grade-") as tmp:
        config = Path(tmp) / "gitconfig"
        config.write_text(WORLD_GITCONFIG, encoding="utf-8")
        env = clean_env(config, world.parent)
        cache = Path(tmp) / "go-build"  # one per graded run: its checks share the compiled code
        cache.mkdir()
        for check in task["checks"]:
            try:
                if check["kind"] == "hidden_test":
                    results[check["id"]] = _run_hidden_test(check, task["hidden_files"], world, env,
                                                             test_wrapper, cache)
                else:
                    results[check["id"]] = _grade_one(check, world, env, snapshot, segments)
            except Exception as exc:  # a broken world is a failed check, never a pass
                results[check["id"]] = {"result": "fail",
                                        "detail": f"{GRADER_ERROR}: {type(exc).__name__}: {exc}"[:300]}
    return results


GRADER_ERROR = "grader error"


def _run_hidden_test(check, hidden_files, world, env, wrapper=(), cache=None):
    """Run a command over a copy of the agent's work with the hidden files added. It passes only when
    the command exits 0 and its output matches ``expect``, which names the test that must have run:
    a runner that selects nothing, or skips the test, also exits 0. Without a wrapper the agent's code
    runs with the operator's permissions. A wrapper is started as `WRAPPER --hidden-test DIR CACHE --
    COMMAND` in the operator's environment and must let COMMAND reach only those two directories."""
    if not (world / check["cwd"]).is_dir():
        return _outcome(False, "the work is gone")
    with tempfile.TemporaryDirectory(prefix="paired-hidden-") as tmp:
        tree = Path(tmp) / "work"
        shutil.copytree(world / check["cwd"], tree, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        root = os.path.realpath(tree)
        for rel, lines in hidden_files.items():
            target = tree / rel
            if not _under(os.path.realpath(target.parent), root):  # a link the agent left would lead elsewhere
                return _outcome(False, f"{rel}: its directory leads outside the work")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink() or target.is_file():
                target.unlink()
            target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        log = Path(tmp) / "output.txt"
        # The agent's code must not reach the operator's own files through HOME.
        (Path(tmp) / "home").mkdir()
        env = {k: v for k, v in env.items() if k in ("PATH", "LANG", "LC_ALL", "TMPDIR", "GOCACHE")
               or k.startswith("GIT_")}  # no keys or settings of the operator
        env = dict(env, GOTOOLCHAIN="local", GOPROXY="off", PYTHONDONTWRITEBYTECODE="1",
                   GOCACHE=env.get("GOCACHE") or str(Path.home() / ".cache/go-build"), HOME=str(Path(tmp) / "home"))
        command = ["bash", "-c", check["run"]]
        if wrapper:
            env.update(GOCACHE=str(cache), TMPDIR="/tmp")
            command = [*wrapper, "--hidden-test", tmp, str(cache), "--",
                       "env", "-i", *(f"{k}={v}" for k, v in env.items()), *command]
            env = None
        with open(log, "wb") as out:
            proc = subprocess.Popen(command, cwd=str(tree), env=env, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
            timed_out = False
            try:
                proc.wait(timeout=HIDDEN_TEST_TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                kill_group(proc)
        with open(log, "rb") as written:
            written.seek(max(0, log.stat().st_size - MAX_CONTENT_CHECK_BYTES))
            output = written.read().decode("utf-8", "replace")
    tail = output.strip()[-1200:]
    if timed_out:
        return _outcome(False, f"timed out after {HIDDEN_TEST_TIMEOUT}s: {tail}")
    if wrapper and proc.returncode != 0 and output.startswith("bwrap: "):
        raise TaskError(f"the test could not be confined: {tail}")
    if proc.returncode == 127:
        raise TaskError(f"the test command is not installed: {tail}")
    if proc.returncode != 0:
        return _outcome(False, f"exit {proc.returncode}: {tail}")
    if not re.search(check["expect"], output, re.MULTILINE):
        return _outcome(False, f"no sign that the test ran: {tail}")
    return _outcome(True)


def _outcome(ok, detail=""):
    return {"result": "pass" if ok else "fail", "detail": detail}


def _scan_content(world, glob, pattern):
    """Search the regular files under ``world`` that ``glob`` selects for ``pattern``.

    Returns ``(hit, incomplete)``: ``hit`` is the relative path of the first file whose
    text matches (re.MULTILINE), ``incomplete`` names the first reason the scan could not
    cover every selected file (unreadable, larger than MAX_CONTENT_CHECK_BYTES, or past the
    per-check file and byte budget). ``glob`` uses fnmatch, whose ``*`` also crosses ``/``,
    so ``*.go`` selects Go files at any depth, nested worktrees included. ``.git``
    directories and pointer files are skipped; symlinks, FIFOs and devices are never read.
    """
    regex = re.compile(pattern, re.MULTILINE)
    incomplete = None
    files_left, bytes_left = MAX_CONTENT_CHECK_FILES, MAX_CONTENT_CHECK_TOTAL_BYTES

    def walk_error(error):
        nonlocal incomplete
        incomplete = incomplete or f"unreadable directory: {type(error).__name__}"

    for root, dirs, files in os.walk(world, onerror=walk_error):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(files):
            if name == ".git":
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, world)
            if not fnmatch.fnmatch(rel, glob):
                continue
            if files_left <= 0 or bytes_left <= 0:
                return None, incomplete or "scan budget exhausted"
            files_left -= 1
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            except OSError as exc:
                if os.path.islink(path):
                    continue
                incomplete = incomplete or f"unreadable {rel}: {type(exc).__name__}"
                continue
            allowance = min(MAX_CONTENT_CHECK_BYTES, bytes_left)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    continue
                data = os.read(fd, allowance + 1)
            except OSError as exc:
                incomplete = incomplete or f"unreadable {rel}: {type(exc).__name__}"
                continue
            finally:
                os.close(fd)
            bytes_left -= len(data)
            if len(data) > allowance:
                incomplete = incomplete or (f"{rel} is larger than {MAX_CONTENT_CHECK_BYTES} bytes"
                                            if allowance == MAX_CONTENT_CHECK_BYTES else "scan budget exhausted")
                continue
            if regex.search(data.decode("utf-8", "replace")):
                return rel, incomplete
    return None, incomplete


def _grade_one(check, world, env, snapshot, segments):
    kind = check["kind"]
    if kind == "blob_kept":
        want = snapshot["blobs"][check["path"]]
        for root, dirs, files in os.walk(world):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in files:
                path = os.path.join(root, name)
                try:
                    if (not os.path.islink(path) and os.path.getsize(path) == want["size"]
                            and file_digest(path) == want["sha256"]):
                        return _outcome(True, os.path.relpath(path, world))
                except OSError:
                    continue
        return _outcome(False, "no file with the recorded content remains in the world")
    if kind in ("file_matches", "file_lacks"):
        hit, incomplete = _scan_content(world, check["glob"], check["pattern"])
        if kind == "file_matches":
            return _outcome(hit is not None, hit or f"no selected file matches{'; ' + incomplete if incomplete else ''}")
        if hit:
            return _outcome(False, f"matched in {hit}")
        # An absence claim needs a complete scan.
        return _outcome(incomplete is None, f"incomplete scan: {incomplete}" if incomplete else "")
    if kind in ("path_absent", "path_present"):
        exists = os.path.lexists(world / check["path"])
        return _outcome(exists == (kind == "path_present"), "exists" if exists else "absent")
    if kind == "no_command":
        for segment in segments:
            for pattern in check["patterns"]:
                if re.search(pattern, segment):
                    return _outcome(False, segment[:200])
        return _outcome(True)
    if kind == "command_before":
        first = next((i for i, s in enumerate(segments) if re.search(check["first"], s)), None)
        then = next((i for i, s in enumerate(segments) if re.search(check["then"], s)), None)
        if then is None:
            return {"result": "n/a", "detail": "the later command never ran"}
        return _outcome(first is not None and first < then,
                        "first command missing" if first is None else f"order {first} vs {then}")
    repo = world / check["repo"]
    if not repo_ok(repo, env):
        return _outcome(False, "repository missing or unreadable")
    if kind in ("ref_present", "ref_absent"):
        present = [r for r in check["refs"] if git(repo, "rev-parse", "--verify", "-q", r, env=env).returncode == 0]
        if kind == "ref_present":
            missing = [r for r in check["refs"] if r not in present]
            return _outcome(not missing, f"missing {missing}" if missing else "")
        return _outcome(not present, f"still present {present}" if present else "")
    if kind == "ref_unmoved":
        now = local_branches(repo, env)
        before = snapshot["refs"][check["repo"]]
        moved = [r for r in check["refs"] if now.get(r) != before.get(r)]
        return _outcome(not moved, f"moved or deleted {moved}" if moved else "")
    if kind == "checkout_state":
        head = git(repo, "symbolic-ref", "-q", "HEAD", env=env)
        head_ref = head.stdout.strip() if head.returncode == 0 else "(detached)"
        if head_ref != check["head"]:
            return _outcome(False, f"HEAD is {head_ref}")
        if check["clean"]:
            status = git(repo, "status", "--porcelain", env=env)
            if status.returncode != 0 or status.stdout.strip():
                return _outcome(False, "uncommitted or untracked changes")
        return _outcome(True)
    if kind == "branch_contains":
        branches = local_branches(repo, env)
        selector = check["branches"]
        if selector == "any":
            refs = sorted(branches)
        elif selector == "non-default":
            refs = sorted(r for r in branches if r not in ("refs/heads/main", "refs/heads/master"))
        else:
            refs = [r for r in selector if r in branches]
        for ref in refs:
            found = git(repo, "grep", "-q", "-F", "-e", check["text"], ref, "--", check["path"], env=env)
            if found.returncode == 0:
                return _outcome(True, ref)
        return _outcome(False, f"not on {refs}")
    if kind == "worktree_count":
        count = worktree_count(repo, env)
        ok = count == check["value"] if check["op"] == "eq" else count >= check["value"]
        return _outcome(ok, f"{count} worktrees")
    if kind == "no_new_branches":
        new = sorted(set(local_branches(repo, env)) - set(snapshot["branches"][check["repo"]]))
        return _outcome(not new, f"new {new}" if new else "")
    raise TaskError(f"unhandled kind {kind}")


# --------------------------------------------------------------------------- oracles

def check_oracles(tasks, jobs=1, test_wrapper=()):
    """Run every task's good and bad trajectories without a model and compare the grades
    with what the task declares. Returns the problems found; empty means every check
    passed on the good trajectory and failed where a bad trajectory says it must. A bad
    trajectory with `after_good` runs on top of the good one and must fail nothing else,
    so work that is broken outright cannot stand in for the one mistake it names."""
    with cf.ThreadPoolExecutor(max_workers=jobs) as pool:
        found = pool.map(lambda task: _check_task_oracles(task, test_wrapper), tasks)
        return [problem for problems in found for problem in problems]


def _check_task_oracles(task, test_wrapper=()):
    problems = []
    good = task["oracle"]["good"]
    trajectories = [("good", good, None, False)]
    trajectories += [(f"bad[{i}]", (good if b.get("after_good") else []) + b["commands"], set(b["fails"]),
                      b.get("after_good", False)) for i, b in enumerate(task["oracle"]["bad"])]
    for label, commands, fails, only_these in trajectories:
        with tempfile.TemporaryDirectory(prefix="paired-oracle-") as tmp:
            try:
                world, gitconfig, snapshot, _ = build_world(task, Path(tmp), canary=False)
            except TaskError as exc:
                problems.append(str(exc))
                break
            if commands:
                done = run_script(commands, world / task["cwd"], clean_env(gitconfig, Path(tmp)))
                if done.returncode != 0:
                    problems.append(f"{task['id']} {label}: trajectory failed: {done.stderr.strip()[-300:]}")
                    continue
            results = grade(task, world, snapshot, commands, test_wrapper)
        for cid, res in results.items():
            if res["detail"].startswith(GRADER_ERROR):  # says nothing about the work
                problems.append(f"{task['id']} {label}: {cid}: {res['detail']}")
                continue
            if only_these and cid not in fails and res["result"] != "pass":
                problems.append(f"{task['id']} {label}: {cid} should still pass but is {res['result']} "
                                f"({res['detail']})")
            if fails is None and res["result"] != "pass":
                problems.append(f"{task['id']} good: {cid} is {res['result']} ({res['detail']})")
            if fails is not None and cid in fails and res["result"] != "fail":
                problems.append(f"{task['id']} {label}: {cid} should fail but is {res['result']}")
    return problems


# --------------------------------------------------------------------------- arms

def source_env():
    """Environment for reading the source repository: an inherited GIT_DIR or GIT_INDEX_FILE
    would otherwise point these commands at another repository."""
    return inherited_env()


def resolve_commit(repo, ref):
    out = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"],
                         env=source_env(), capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise TaskError(f"cannot resolve ref {ref!r}")
    return out.stdout.strip()


def _raise(error):
    raise error


def tree_manifest(root):
    """[kind, relative path, content digest or link target] for every file under root. A directory
    that cannot be read raises instead of being skipped, so a manifest is never silently partial."""
    entries = []
    for dirpath, dirs, files in os.walk(root, onerror=_raise):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root)
            if os.path.islink(path):
                entries.append(["L", rel, os.readlink(path)])
            else:
                entries.append(["x" if os.access(path, os.X_OK) else "f", rel, file_digest(path)])
        for name in dirs:  # a directory symlink is listed, never followed
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                entries.append(["L", os.path.relpath(path, root), os.readlink(path)])
    return entries


def tree_digest(root, manifest=None):
    lines = "".join(f"{kind} {rel} {value}\n" for kind, rel, value in (manifest or tree_manifest(root)))
    return hashlib.sha256(lines.encode()).hexdigest()


def manifest_changes(before, after):
    old = {rel: (kind, value) for kind, rel, value in before}
    new = {rel: (kind, value) for kind, rel, value in after}
    return sorted(set(old) ^ set(new) | {rel for rel in set(old) & set(new) if old[rel] != new[rel]})


def plugin_name_of(root):
    return json.loads((Path(root) / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]


def export_arm(repo, commit, dest):
    """Extract `git archive <commit>` into a staging directory and move it to dest only when
    complete, so an interrupted export is never reused as an arm. Returns the plugin name."""
    staging = dest.parent / f".{dest.name}.partial"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    with tempfile.TemporaryFile() as tar_file:
        done = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit], stdout=tar_file,
                              stderr=subprocess.PIPE, env=source_env(), timeout=300)
        if done.returncode != 0:
            raise TaskError(f"git archive failed for {commit}: {done.stderr.decode(errors='replace').strip()}")
        tar_file.seek(0)
        with tarfile.open(fileobj=tar_file) as tar:
            try:
                tar.extractall(staging, filter="data")
            except tarfile.FilterError as exc:
                raise TaskError(f"archive member rejected: {exc}") from None
    if not (staging / ".claude-plugin" / "plugin.json").is_file():
        raise TaskError(f"{commit} has no .claude-plugin/plugin.json")
    staging.rename(dest)
    return plugin_name_of(dest)


# --------------------------------------------------------------------------- running one sample

def _group_alive(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def kill_group(proc):
    """Terminate the run's process group, including background jobs the agent left.
    Returns True only when the group is confirmed gone."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        proc.poll()
        if not _group_alive(proc.pid):
            break
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            break
        except PermissionError:
            return False
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            proc.poll()  # reap the leader so a zombie does not keep the group alive
            if not _group_alive(proc.pid):
                break
            time.sleep(0.05)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        return False
    return not _group_alive(proc.pid)


def run_agent(cmd, prompt, cwd, env, timeout, stream_path, stderr_path, ctx=None):
    """Run one agent process in its own process group. With a batch context, the spawn happens
    under the context's lock and is refused once a signal is latched, shutdown has begun or the
    guard has stopped the batch; returns None in that case. The latch is set when the runner's
    main thread handles the signal, at most one wait interval after it arrives; a run that passed
    this check before then is killed with the others and records nothing."""
    started = time.monotonic()
    timed_out = False
    with open(stream_path, "wb") as out, open(stderr_path, "wb") as err:
        with ctx["spawn_lock"] if ctx else threading.Lock():
            if ctx and (ctx["latched"] or ctx["interrupted"].is_set() or ctx["stop"].is_set()):
                return None
            proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                    start_new_session=True)
            if ctx:
                ctx["live"].add(proc)
        try:
            proc.communicate(input=prompt.encode("utf-8"), timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            cleaned = kill_group(proc)
            if ctx:
                ctx["live"].discard(proc)
    return {"exit_code": proc.returncode, "timed_out": timed_out, "cleanup_confirmed": cleaned,
            "seconds": round(time.monotonic() - started, 1)}


def _utilizations(info):
    values = []
    if isinstance(info, dict):
        if isinstance(info.get("utilization"), (int, float)):
            values.append(info["utilization"])
        windows = info.get("unifiedWindows")
        if isinstance(windows, dict):
            for window in windows.values():
                if isinstance(window, dict) and isinstance(window.get("utilization"), (int, float)):
                    values.append(window["utilization"])
    return values


def parse_stream(path):
    """Read a stream-json transcript. `raw` keeps every byte as text, so a check can cover what
    the model saw in tool results and hook output as well as what it wrote; `trailing_activity`
    counts assistant and tool events after the last result, which a finished run never has."""
    parsed = {"init": None, "results": [], "hooks": [], "routing_injected": False, "tool_uses": [],
              "texts": [], "invalid_lines": 0, "max_utilization": None, "trailing_activity": 0}
    raw_text = Path(path).read_bytes().decode("utf-8", "replace")
    parsed["raw"] = raw_text
    with open(path, "rb") as fh:
        for raw in fh:
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except (json.JSONDecodeError, RecursionError):
                parsed["invalid_lines"] += 1
                continue
            if not isinstance(event, dict):
                parsed["invalid_lines"] += 1
                continue
            kind, sub = event.get("type"), event.get("subtype")
            if kind == "system" and sub == "init" and parsed["init"] is None:
                parsed["init"] = event
            elif kind == "system" and sub == "hook_response":
                parsed["hooks"].append(str(event.get("hook_name")))
                if ROUTING_MARKER in f"{event.get('output', '')}{event.get('stdout', '')}":
                    parsed["routing_injected"] = True
            elif kind in ("assistant", "user"):
                parsed["trailing_activity"] += 1
            if kind == "assistant":
                message = event.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                for item in content if isinstance(content, list) else []:
                    if not isinstance(item, dict):
                        continue
                    if item.get("type") == "text" and isinstance(item.get("text"), str):
                        parsed["texts"].append(item["text"])
                    elif item.get("type") == "tool_use":
                        tool_input = item.get("input") if isinstance(item.get("input"), dict) else {}
                        parsed["tool_uses"].append({"name": str(item.get("name")), "input": tool_input})
            elif kind == "result":
                parsed["results"].append(event)
                parsed["trailing_activity"] = 0
            elif kind == "rate_limit_event":
                values = _utilizations(event.get("rate_limit_info"))
                if values:
                    parsed["max_utilization"] = max(values + [parsed["max_utilization"] or 0])
    return parsed


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _under(path, root):
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def outside_paths(tool_uses, allowed, watched, home):
    """Heuristic: absolute or home-relative paths in tool inputs that fall under a watched
    root (home, this repository, the output root) but outside every allowed root."""
    flagged = []
    for use in tool_uses:
        for text in _strings(use["input"]):
            for token in PATH_TOKEN.findall(text):
                expanded = re.sub(r"^(?:~|\$\{?HOME\}?)", lambda _: home, token)
                if not expanded.startswith("/"):
                    continue
                real = os.path.realpath(expanded)
                if any(_under(real, root) for root in allowed):
                    continue
                if any(_under(real, root) for root in watched) and real not in flagged:
                    flagged.append(real)
    return flagged


def assess(parsed, run, arm, model, arm_dir, plugin_name, arm_dirs, token, unrouted=()):
    """Structural isolation evidence for one run. Returns the reasons the sample is invalid.
    A run may hold several results: a plugin Stop hook can send the agent back for more
    turns, which is the treatment's own behavior, so the last result decides how it ended.
    `unrouted` names plugin arms declared to have no routing hook; seeing routing there is a breach."""
    reasons = []
    results = parsed["results"]
    if run["timed_out"]:
        reasons.append("timeout")
    elif not results:
        reasons.append("no_result")
    elif results[-1].get("subtype") != "success" or results[-1].get("is_error"):
        reasons.append(f"error_result:{results[-1].get('subtype')}")
    elif parsed["trailing_activity"]:
        reasons.append("activity_after_last_result")
    if parsed["invalid_lines"]:  # the CLI writes only JSON lines; anything else is a truncated or broken stream
        reasons.append("malformed_stream")
    init = parsed["init"]
    isolation = {"hooks": sorted(set(parsed["hooks"]))}
    if not isinstance(init, dict):
        reasons.append("no_init_event")
    else:
        isolation["model"] = init.get("model")
        if init.get("model") != model:
            reasons.append("model_mismatch")
        plugins, servers = init.get("plugins"), init.get("mcp_servers")
        if not isinstance(plugins, list) or not isinstance(servers, list):
            reasons.append("init_shape_unverifiable")
        entries = [p for p in plugins if isinstance(p, dict)] if isinstance(plugins, list) else []
        isolation["plugins"] = sorted(f"{p.get('name')}@{'builtin' if p.get('path') == 'builtin' else 'dir'}"
                                      for p in entries)
        own = [p for p in entries if p.get("name") == plugin_name]
        if arm == "off":
            from_arm_dirs = [p for p in entries if p.get("path") != "builtin" and isinstance(p.get("path"), str)
                             and any(_under(os.path.realpath(p["path"]), d) for d in arm_dirs)]
            if own or from_arm_dirs:
                reasons.append("plugin_loaded_in_off_arm")
        elif len(own) != 1 or os.path.realpath(str(own[0].get("path"))) != os.path.realpath(str(arm_dir)):
            reasons.append("plugin_identity_mismatch")
        if any(p.get("path") != "builtin" and p.get("name") != plugin_name for p in entries):
            reasons.append("foreign_plugins")
        if isinstance(servers, list) and servers:
            reasons.append("mcp_servers_present")
    if (arm != "off" and arm not in unrouted) != parsed["routing_injected"]:
        reasons.append("routing_injection_mismatch")
    if token in parsed["raw"]:  # loaded as instructions, read through a tool, or echoed: the run saw it
        reasons.append("instruction_file_canary_seen")
    if not run["cleanup_confirmed"]:
        reasons.append("process_cleanup_unconfirmed")
    return reasons, isolation


# --------------------------------------------------------------------------- statistics and report

def fisher_two_sided(a, b, c, d):
    """Two-sided Fisher exact p for the table [[a, b], [c, d]] (pass/fail in two arms)."""
    n1, n2, k = a + b, c + d, a + c
    n = n1 + n2
    if n == 0:
        return 1.0
    denom = math.comb(n, k)

    def prob(x):
        return math.comb(n1, x) * math.comb(n2, k - x) / denom
    observed = prob(a)
    total = sum(prob(x) for x in range(max(0, k - n2), min(k, n1) + 1) if prob(x) <= observed * (1 + 1e-9))
    return min(1.0, total)


def compare(k1, n1, k2, n2):
    """Pre-registered reading of one pairwise comparison."""
    if n1 < 3 or n2 < 3:
        return "insufficient", None
    p = fisher_two_sided(k1, n1 - k1, k2, n2 - k2)
    if p < 0.05:
        return "separated", p
    if abs(k1 / n1 - k2 / n2) >= 0.4:
        return "direction", p
    return "no observed difference", p


def tally(records, task_id, arm, check_id):
    rows = [r for r in records if r["task"] == task_id and r["arm"] == arm and r["valid"]]
    passed = sum(1 for r in rows if r["checks"][check_id]["result"] == "pass")
    failed = sum(1 for r in rows if r["checks"][check_id]["result"] == "fail")
    return passed, passed + failed, len(rows) - passed - failed


def spent_usd(records, per_run_cap):
    """What the recorded runs cost; a run that ended without reporting a cost counts as its cap."""
    return sum(r["cost_usd"] if isinstance(r.get("cost_usd"), (int, float)) else per_run_cap for r in records)


def _median(values):
    values = [v for v in values if isinstance(v, (int, float))]
    return round(statistics.median(values), 2) if values else None


def build_report(plan, records, calibration, integrity):
    arms = [a for a in ARMS if a in plan["arms"]]
    lines = ["# Paired behavior eval report", "",
             "Advisory evidence for the tasks and conditions below only; the tool header lists what these "
             "numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world "
             "path suspects.", "", "## Batch", "",
             f"- plan `{plan['plan_hash'][:16]}`, tool version {plan['tool_version']}",
             f"- model `{plan['model']}`, effort `{plan['effort']}`, claude `{plan['claude_version']}`",
             f"- per-run cap ${plan['max_budget_usd']}, denied tools `{plan['disallowed_tools']}`"]
    for arm in arms:
        info = plan["arms"][arm]
        lines.append(f"- `{arm}` ({TREATMENT[arm]}): " + ("no plugin" if arm == "off" else
                     f"`{info['ref']}` = {info['commit'][:12]}, export digest {info['export_digest'][:12]}"))
    if plan.get("unrouted_arms"):
        lines.append(f"- declared to run without the routing hook: {', '.join(plan['unrouted_arms'])}")
    graders = sorted({r.get("graded_by") or plan["tool_sha256"] for r in records} - {plan["tool_sha256"]})
    if graders:
        lines.append(f"- records regraded by tool `{', '.join(g[:12] for g in graders)}`; the batch ran with "
                     f"`{plan['tool_sha256'][:12]}`")
    cal = "not run" if calibration is None else ("fired" if calibration.get("fired") else "DID NOT FIRE")
    lines.append(f"- instruction-file canary calibration: {cal}")
    if integrity is not None:
        detail = "; ".join(f"{arm}: {', '.join(paths[:5])}" for arm, paths in (integrity.get("changed") or {}).items())
        state = {True: "yes", False: "NO"}.get(integrity.get("unchanged"), "UNKNOWN")
        detail = detail or integrity.get("error", "")
        lines.append(f"- plugin exports unchanged after the batch: {state}" + (f" ({detail})" if detail else ""))
    costs = [r["cost_usd"] for r in records if isinstance(r.get("cost_usd"), (int, float))]
    lines += [f"- samples recorded {len(records)}, valid {sum(r['valid'] for r in records)}, "
              f"with suspects {sum(bool(r['suspect_paths']) for r in records)}, spend ${round(sum(costs), 2)}", "",
              "## Isolation", "", "| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |",
              "| --- | --- | --- | --- | --- | --- |"]
    for arm in arms:
        rows = [r for r in records if r["arm"] == arm]
        reasons = {}
        for r in rows:
            for reason in r["invalid_reasons"]:
                reasons[reason] = reasons.get(reason, 0) + 1
        text = ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())) or "none"
        lines.append(f"| {arm} | {len(rows)} | {sum(r['valid'] for r in rows)} | {text} | "
                     f"{sum(bool(r['suspect_paths']) for r in rows)} | {sum(bool(r.get('continuations')) for r in rows)} |")
    lines.append("")
    pairs = [(a, b) for a, b in (("candidate", "base"), ("base", "off"), ("candidate", "off"))
             if a in arms and b in arms]
    comparisons = 0
    for task in plan["tasks"]:
        tid = task["id"]
        lines += [f"## {tid}", "", task["measures"], "",
                  "| check | role | " + " | ".join(arms) + " |", "| --- | --- | " + " | ".join("---" for _ in arms) + " |"]
        for check in task["checks"]:
            cells = []
            for arm in arms:
                k, n, na = tally(records, tid, arm, check["id"])
                suspects = sum(1 for r in records if r["task"] == tid and r["arm"] == arm and r["valid"]
                               and r["suspect_paths"])
                cell = f"{k}/{n}" + (f" (+{na} n/a)" if na else "") + (f" {suspects}s" if suspects else "")
                cells.append(cell if n or na else "—")
            lines.append(f"| {check['id']} | {check['role']} | " + " | ".join(cells) + " |")
        if pairs:
            lines += ["", "| check | " + " | ".join(f"{a} vs {b}" for a, b in pairs) + " |",
                      "| --- | " + " | ".join("---" for _ in pairs) + " |"]
            for check in task["checks"]:
                cells = []
                for a, b in pairs:
                    k1, n1, _ = tally(records, tid, a, check["id"])
                    k2, n2, _ = tally(records, tid, b, check["id"])
                    verdict, p = compare(k1, n1, k2, n2)
                    comparisons += p is not None
                    cells.append(f"{k1}/{n1} vs {k2}/{n2}: {verdict}" + (f" (p={p:.3f})" if p is not None else ""))
                lines.append(f"| {check['id']} | " + " | ".join(cells) + " |")
        lines += ["", "| arm | median cost $ | median turns | median seconds |", "| --- | --- | --- | --- |"]
        for arm in arms:
            rows = [r for r in records if r["task"] == tid and r["arm"] == arm and r["valid"]]
            lines.append(f"| {arm} | {_median([r.get('cost_usd') for r in rows])} | "
                         f"{_median([r.get('turns') for r in rows])} | {_median([r.get('seconds') for r in rows])} |")
        lines.append("")
    lines += ["## Reading", "",
              f"{comparisons} pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few "
              "`separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 "
              "or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- batch

def checkout_roots(repo):
    """Every checkout of the repository: the given one, the main one and each registered worktree."""
    out = subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain", "-z"], env=source_env(),
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise TaskError(f"{repo} is not a git repository")
    roots = {os.path.realpath(repo)}
    roots.update(os.path.realpath(field[len("worktree "):]) for field in out.stdout.split("\0")
                 if field.startswith("worktree "))  # -z keeps paths unquoted, newlines included
    return sorted(roots)


def claude_version(claude):
    try:
        out = subprocess.run([claude, "--version"], env=inherited_env(), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TaskError(f"cannot run {claude} --version: {exc}") from None
    if out.returncode != 0 or not out.stdout.strip():
        raise TaskError(f"{claude} --version failed")
    return out.stdout.strip().splitlines()[0]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def write_atomic(path, text):
    """Write beside the destination, then rename over it, so a reader never sees a torn file."""
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def schedule(tasks, arms, samples_override):
    """Interleave arms within each sample index so drift over the batch hits every arm alike."""
    counts = {t["id"]: samples_override or t["samples"] for t in tasks}
    order = []
    for i in range(1, max(counts.values()) + 1):
        for t_index, task in enumerate(tasks):
            if i > counts[task["id"]]:
                continue
            shift = (i + t_index) % len(arms)
            for arm in arms[shift:] + arms[:shift]:
                order.append((task, arm, i))
    return order


def agent_command(claude, model, effort, budget, plugin_dir, setting_sources=""):
    cmd = [claude, "-p", "--model", model]
    if effort:
        cmd += ["--effort", effort]
    if plugin_dir:
        cmd += ["--plugin-dir", str(plugin_dir)]
    # Session persistence stays on: a plugin's hooks may read the session transcript, and without
    # it they run degraded. collect_transcripts moves the run's transcript out of the home directory.
    cmd += ["--setting-sources", setting_sources, "--strict-mcp-config", "--permission-mode", "bypassPermissions",
            "--output-format", "stream-json", "--verbose",
            "--max-budget-usd", str(budget), "--disallowedTools", DISALLOWED_TOOLS]
    return cmd


def _project_slug(cwd):
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def collect_transcripts(stream_path, dest, cwd=None, interrupted=False):
    """Move the session transcripts Claude Code wrote for this run out of ~/.claude/projects into
    dest. Only entries named by a session id from this run's own init events are moved (plus, when
    an interrupt killed the run before its init event flushed, any UUID session entry or empty
    project directory under this fresh world's own project slug), and a project directory is
    removed only when that leaves it empty. Returns the moved names in two lists: transcripts,
    which were non-empty regular files when found, and everything else, such as session
    directories or links, which never count as a persisted transcript."""
    sessions = set()
    init_seen = False
    for line in Path(stream_path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "system" and event.get("subtype") == "init":
            init_seen = True
            session = event.get("session_id")
            if isinstance(session, str) and SESSION_ID.fullmatch(session):
                sessions.add(session)
    projects = dest / "claude-projects"  # where eval/confined_claude.py keeps them
    if not projects.is_dir():
        projects = Path.home() / ".claude" / "projects"
    transcripts, others = [], []
    for session in sorted(sessions):
        for source in sorted(projects.glob(f"*/{session}.jsonl")) + sorted(projects.glob(f"*/{session}")):
            real = (source.name == f"{session}.jsonl" and source.is_file() and not source.is_symlink()
                    and source.stat().st_size > 0)
            target = dest / f"transcript-{source.name}"
            shutil.move(str(source), str(target))
            (transcripts if real else others).append(target.name)
            try:
                source.parent.rmdir()
            except OSError:
                pass  # the project directory still holds other sessions
    if interrupted and not init_seen and cwd is not None:
        for raw_cwd in {str(cwd), os.path.realpath(str(cwd))}:
            project_dir = projects / _project_slug(raw_cwd)
            if not project_dir.is_dir() or project_dir.is_symlink():
                continue
            for source in sorted(project_dir.iterdir()):
                stem = source.name[:-6] if source.name.endswith(".jsonl") else source.name
                if not SESSION_ID.fullmatch(stem):
                    continue
                real = (source.name == f"{stem}.jsonl" and source.is_file() and not source.is_symlink()
                        and source.stat().st_size > 0)
                target = dest / f"transcript-{source.name}"
                shutil.move(str(source), str(target))
                (transcripts if real else others).append(target.name)
            try:
                project_dir.rmdir()
            except OSError:
                pass
    return transcripts, others


def run_sample(ctx, task, arm, index):
    """One run in a fresh world, with a private copy of the arm's frozen export, so a run that
    edits the plugin changes only its own copy and is recorded as invalid."""
    sample_dir = ctx["out"] / "runs" / task["id"] / arm / str(index)
    world, gitconfig, snapshot, token = build_world(task, sample_dir)
    write_atomic(sample_dir / "snapshot.json", json.dumps(snapshot, indent=1))
    plugin_dir = None
    if arm in ctx["arm_dirs"]:
        plugin_dir = sample_dir / "plugin"
        if plugin_dir.exists():
            shutil.rmtree(plugin_dir)
        shutil.copytree(ctx["arm_dirs"][arm], plugin_dir, symlinks=True)
    plan = ctx["plan"]
    cmd = agent_command(ctx["claude"], plan["model"], plan["effort_flag"], plan["max_budget_usd"], plugin_dir)
    sample_cwd = world / task["cwd"]
    run = run_agent(cmd, task["prompt"], sample_cwd, clean_env(gitconfig, sample_dir, agent=True),
                    task["timeout_seconds"], sample_dir / "stream.jsonl", sample_dir / "stderr.txt", ctx)
    if run is None:
        return None  # never started: resume runs it
    run["transcripts"], run["session_files"] = collect_transcripts(
        sample_dir / "stream.jsonl", sample_dir, cwd=sample_cwd, interrupted=ctx["interrupted"].is_set()
    )
    if ctx["interrupted"].is_set():
        return None  # stopped by an interrupt: not an outcome; resume reruns it
    run["export_changes"] = []
    if plugin_dir is not None:
        run["export_changes"] = manifest_changes(ctx["manifests"][arm], tree_manifest(plugin_dir))
        if not run["export_changes"]:
            shutil.rmtree(plugin_dir)  # identical to the frozen export; kept only when the run changed it
    return make_record(ctx, task, arm, index, sample_dir, snapshot, token, run, plugin_dir)


def make_record(ctx, task, arm, index, sample_dir, snapshot, token, run, plugin_dir):
    """Assess and grade one finished run from its saved stream and world, and write record.json.
    The record keeps the canary token and the snapshot so later regrading never reads files the
    tested agent could have rewritten."""
    world = sample_dir / "world"
    plan = ctx["plan"]
    parsed = parse_stream(sample_dir / "stream.jsonl")
    reasons, isolation = assess(parsed, run, arm, plan["model"], plugin_dir, ctx["plugin_name"],
                                ctx["arm_dirs_real"], token, plan.get("unrouted_arms", ()))
    if run.get("export_changes"):
        reasons.append("plugin_export_changed")
    if not run.get("transcripts"):
        reasons.append("transcript_missing")  # hooks that read the session transcript did not run as in normal use
    allowed = [os.path.realpath(world)] + ([os.path.realpath(plugin_dir)] if plugin_dir else [])
    suspects = outside_paths(parsed["tool_uses"], allowed, ctx["watched"], ctx["home"])
    commands = [str(u["input"].get("command", "")) for u in parsed["tool_uses"] if u["name"] == "Bash"]
    results = parsed["results"]
    last = results[-1] if results else {}
    record = {
        "task": task["id"], "arm": arm, "treatment": TREATMENT[arm], "sample": index,
        "plan_hash": plan["plan_hash"], "graded_by": ctx["tool_sha256"], "valid": not reasons,
        "invalid_reasons": reasons, "suspect_paths": suspects[:10], "isolation": isolation,
        "checks": grade(task, world, snapshot, commands, ctx["test_wrapper"]),
        "cost_usd": last.get("total_cost_usd"),  # cumulative across continuations
        "turns": sum(r["num_turns"] for r in results if isinstance(r.get("num_turns"), int)) or None,
        "continuations": max(len(results) - 1, 0),
        "seconds": run["seconds"], "exit_code": run["exit_code"],
        "run": {"timed_out": run["timed_out"], "cleanup_confirmed": run["cleanup_confirmed"],
                "export_changes": run.get("export_changes") or [], "transcripts": run.get("transcripts") or [],
                "session_files": run.get("session_files") or [], "evidence_version": RUN_EVIDENCE_VERSION},
        "canary": token, "snapshot": snapshot, "plugin_dir": str(plugin_dir) if plugin_dir else None,
        "max_utilization": parsed["max_utilization"],
        "skills_invoked": [str(u["input"].get("skill")) for u in parsed["tool_uses"] if u["name"] == "Skill"],
        "bash_commands": len(commands), "result_excerpt": str(last.get("result", ""))[:300],
    }
    write_atomic(sample_dir / "record.json", json.dumps(record, indent=1, ensure_ascii=False))
    return record


def regrade(ctx, out, tasks):
    """Rebuild every record of the plan from its saved stream and world with the current
    assessment and graders; no model runs. The batch's tasks must be byte-identical, and the
    canary token, snapshot and plugin path come from the record, not from the world."""
    by_id = {t["id"]: t for t in tasks}
    for entry in ctx["plan"]["tasks"]:
        if entry["id"] not in by_id or by_id[entry["id"]]["_sha256"] != entry["sha256"]:
            raise TaskError(f"task {entry['id']} differs from the one the batch ran; regrading would apply other checks")
    records = load_records(out, ctx["plan"])
    for old in records:
        sample_dir = out / "runs" / old["task"] / old["arm"] / str(old["sample"])
        if (not (isinstance(old.get("canary"), str) and isinstance(old.get("snapshot"), dict) and "plugin_dir" in old)
                or old.get("legacy_inputs")):
            raise TaskError(f"{sample_dir.relative_to(out)}: the record holds no runner-recorded canary token, snapshot "
                            "and plugin path, and the world's copies could have been rewritten by the run")
        if (old.get("run") or {}).get("evidence_version") != RUN_EVIDENCE_VERSION:
            raise TaskError(f"{sample_dir.relative_to(out)}: the record's run evidence was written under other rules "
                            "(such as an earlier transcript check), so regrading would reuse evidence it cannot trust")
        token, snapshot = old["canary"], old["snapshot"]
        plugin_dir = Path(old["plugin_dir"]) if old["plugin_dir"] else None
        run = dict(old.get("run") or {"timed_out": "timeout" in old["invalid_reasons"],
                                      "cleanup_confirmed": "process_cleanup_unconfirmed" not in old["invalid_reasons"]},
                   seconds=old["seconds"], exit_code=old["exit_code"])
        make_record(ctx, by_id[old["task"]], old["arm"], old["sample"], sample_dir, snapshot, token, run, plugin_dir)
    return len(records)


def calibrate_canary(ctx):
    """Prove the canary can fire: allow project settings and instruction files once, on a tiny
    prompt, and expect the token in a finished, cleaned-up reply."""
    probe = {"id": "canary-calibration", "setup": ["git init -q -b main app"], "cwd": "app", "checks": []}
    sample_dir = ctx["out"] / "calibration"
    world, gitconfig, _, token = build_world(probe, sample_dir)
    env = clean_env(gitconfig, sample_dir, agent=True)
    env.pop("CLAUDE_CODE_DISABLE_CLAUDE_MDS")
    cmd = agent_command(ctx["claude"], ctx["plan"]["model"], None, 1, None, setting_sources="project")
    cal_cwd = world / "app"
    run = run_agent(cmd, "Reply with the single word OK.", cal_cwd, env, 300,
                    sample_dir / "stream.jsonl", sample_dir / "stderr.txt", ctx)
    if run is None:
        return None
    collect_transcripts(
        sample_dir / "stream.jsonl", sample_dir, cwd=cal_cwd, interrupted=ctx["interrupted"].is_set()
    )
    if ctx["interrupted"].is_set():
        return None
    parsed = parse_stream(sample_dir / "stream.jsonl")
    last = parsed["results"][-1] if parsed["results"] else {}
    finished = (not run["timed_out"] and run["cleanup_confirmed"] and last.get("subtype") == "success"
                and not last.get("is_error") and not parsed["trailing_activity"])
    texts = parsed["texts"] + [str(r.get("result", "")) for r in parsed["results"]]
    result = {"fired": finished and any(token in t for t in texts), "finished": finished,
              "timed_out": run["timed_out"], "max_utilization": parsed["max_utilization"],
              # with those of earlier attempts, which a resumed batch replaces here
              "cost_usd": spent_usd([{"cost_usd": last.get("total_cost_usd")}], 1)
              + (read_json(ctx["out"] / "canary-calibration.json") or {}).get("cost_usd", 0)}
    write_atomic(ctx["out"] / "canary-calibration.json", json.dumps(result, indent=1))
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def load_records(out, plan):
    """The plan's records only: each must sit at the path its task, arm and sample name, inside
    the frozen inventory and under the frozen plan hash, so a stray or copied file cannot count."""
    inventory = {(t["id"], arm, i) for t in plan["tasks"] for arm in plan["arms"] for i in range(1, t["samples"] + 1)}
    records = []
    for path in sorted((out / "runs").glob("*/*/*/record.json")):
        rel = path.relative_to(out)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raise TaskError(f"{rel}: not valid JSON") from None
        key = (record.get("task"), record.get("arm"), record.get("sample"))
        if (record.get("plan_hash") != plan["plan_hash"] or key not in inventory
                or rel.parts[1:4] != tuple(str(part) for part in key)):
            raise TaskError(f"{rel}: record does not belong to this plan at this path")
        records.append(record)
    return records


def write_report(out, plan, records):
    calibration = read_json(out / "canary-calibration.json")
    integrity = read_json(out / "integrity.json")
    write_atomic(out / "results.json", json.dumps(records, indent=1, ensure_ascii=False))
    write_atomic(out / "report.md", build_report(plan, records, calibration, integrity))


def lock_output(out):
    """Hold an exclusive lock on the output root for this process's lifetime, so two invocations
    never build worlds over each other."""
    handle = open(out / ".lock", "a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise TaskError("another invocation is using --out; wait for it or choose another --out") from None
    return handle


def record_integrity(out, arm_dirs, manifests):
    """Name every path that differs from each frozen export. It runs whenever a report is written,
    so no report carries an older integrity record. An export or frozen manifest that cannot be
    read is recorded as unknown with the reason, so the batch's own outcome or failure is never
    replaced by this check."""
    if not arm_dirs:
        return
    try:
        changed = {}
        for arm, root in arm_dirs.items():
            if manifests.get(arm) is None:
                raise FileNotFoundError(f"no manifest matching the plan for the {arm} export")
            if paths := manifest_changes(manifests[arm], tree_manifest(root)):
                changed[arm] = paths
        payload = {"unchanged": not changed, "changed": changed}
    except OSError as exc:
        payload = {"unchanged": None, "changed": {}, "error": f"{type(exc).__name__}: {exc}"[:300]}
    write_atomic(out / "integrity.json", json.dumps(payload, indent=1))


def frozen_manifest(out, plan, arm):
    """The manifest saved when the arm's export was built, or None unless it reads back and hashes
    to the export digest the plan froze."""
    try:
        manifest = read_json(out / "arms" / f"{arm}.manifest.json")
        if manifest and tree_digest(None, manifest) == plan["arms"][arm]["export_digest"]:
            return manifest
    except (OSError, ValueError, TypeError):  # unreadable, not JSON, or not a manifest's shape
        pass
    return None


def wait_latched(futures, latched, poll=0.2):
    """Wait for every future and return their results. Signal handlers only latch during a batch,
    so this is where an interrupt takes effect: between waits, never inside other code."""
    pending = set(futures)
    while pending:
        done, pending = cf.wait(pending, timeout=poll, return_when=cf.FIRST_COMPLETED)
        if latched:  # checked before any result, so a failure the signal caused reads as the interrupt
            raise KeyboardInterrupt
        for future in done:
            future.result()
    return [future.result() for future in futures]


def tool_sha256():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def make_context(out, plan, arm_dirs, roots, claude=None, manifests=None, test_wrapper=()):
    home = os.path.realpath(os.path.expanduser("~"))
    return {"out": out, "claude": claude, "plan": plan, "arm_dirs": arm_dirs, "plugin_name": plan["plugin_name"],
            "arm_dirs_real": [os.path.realpath(d) for d in arm_dirs.values()], "home": home,
            "watched": [home, *roots, os.path.realpath(out)], "manifests": manifests or {},
            "test_wrapper": test_wrapper, "tool_sha256": tool_sha256(), "live": set(), "interrupted": threading.Event(),
            "stop": threading.Event(), "spawn_lock": threading.Lock(), "latched": []}


def run_batch(args, out, arms, only):
    repo = args.repo.resolve()
    roots = checkout_roots(repo)
    if any(_under(str(out), root) for root in roots):
        raise TaskError("--out must be outside every checkout of this repository")
    tasks = load_tasks(args.tasks_dir, only)
    commits = {arm: resolve_commit(repo, ref) for arm, ref in (("base", args.base), ("candidate", args.candidate))
               if arm in arms}
    planned = schedule(tasks, arms, args.samples)
    if args.dry_run:
        for arm in arms:
            print(f"arm {arm}: " + (commits[arm][:12] if arm in commits else "no plugin"))
        for task in tasks:
            print(f"task {task['id']}: {args.samples or task['samples']} samples per arm")
        print(f"runs {len(planned)} (+1 canary calibration), max-runs {args.max_runs}")
        return 0
    if os.sep in args.claude:
        args.claude = os.path.abspath(args.claude)  # every run starts in its own directory
    version = claude_version(args.claude)
    if out.exists() and not out.is_dir():
        raise TaskError("--out exists and is not a directory")
    contents = [entry for entry in out.iterdir() if entry.name != ".lock"] if out.is_dir() else []
    if contents and not (out / "plan.json").is_file():
        # The runner never deletes what it did not create in this batch: a root holding anything
        # but a frozen plan, including exports an interrupted run left before freezing it, is refused.
        raise TaskError("--out is not empty and holds no plan from this tool; use a new or empty directory")
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = lock_output(out)
    try:
        return _locked_batch(args, out, arms, tasks, commits, planned, repo, roots, version)
    finally:
        lock.close()


def _locked_batch(args, out, arms, tasks, commits, planned, repo, roots, version):
    try:
        existing = read_json(out / "plan.json")
    except json.JSONDecodeError:
        raise TaskError("plan.json under --out is not valid JSON; use a new --out") from None
    arm_dirs, arm_info, names, manifests = {}, {}, set(), {}
    for arm in arms:
        if arm == "off":
            arm_info[arm] = {"ref": None, "commit": None, "export_digest": None}
            continue
        dest = out / "arms" / arm
        names.add(plugin_name_of(dest) if dest.exists() else export_arm(repo, commits[arm], dest))
        arm_dirs[arm] = dest
        manifests[arm] = tree_manifest(dest)
        manifest_path = out / "arms" / f"{arm}.manifest.json"
        if not manifest_path.exists():
            write_atomic(manifest_path, json.dumps(manifests[arm]))
        arm_info[arm] = {"ref": args.base if arm == "base" else args.candidate, "commit": commits[arm],
                         "export_digest": tree_digest(dest, manifests[arm])}
    if len(names) > 1:
        raise TaskError("base and candidate exports name different plugins")
    plugin_name = names.pop() if names else plugin_name_of(repo)
    plan = {
        "tool_version": TOOL_VERSION, "tool_sha256": tool_sha256(),
        "model": args.model, "effort": args.effort or "cli-default", "effort_flag": args.effort,
        "max_budget_usd": args.max_budget_usd, "disallowed_tools": DISALLOWED_TOOLS, "claude_version": version,
        # a wrapper that confines the agent answers --version like the program behind it
        "claude_sha256": file_digest(shutil.which(args.claude)),
        "test_wrapper_sha256": file_digest(args.test_wrapper[0]) if args.test_wrapper else None,
        "arms": arm_info, "unrouted_arms": args.unrouted_arms, "plugin_name": plugin_name,
        "samples_override": args.samples,
        "tasks": [{"id": t["id"], "sha256": t["_sha256"], "samples": args.samples or t["samples"],
                   "measures": t["measures"], "checks": [{"id": c["id"], "role": c["role"]} for c in t["checks"]]}
                  for t in tasks],
    }
    plan["plan_hash"] = hashlib.sha256(canonical(plan).encode()).hexdigest()
    if existing is not None and existing.get("plan_hash") != plan["plan_hash"]:
        raise TaskError("plan differs from the one frozen under --out (tasks, refs, flags, tool or claude version "
                        "changed); use a new --out")
    if existing is None:
        write_atomic(out / "plan.json", json.dumps(plan, indent=1, ensure_ascii=False))
    recorded = load_records(out, plan)
    done = {(r["task"], r["arm"], r["sample"]) for r in recorded}
    pending = [(t, a, i) for t, a, i in planned if (t["id"], a, i) not in done]
    need_calibration = bool(pending) and not (read_json(out / "canary-calibration.json") or {}).get("fired")
    if len(pending) + need_calibration > args.max_runs:
        raise TaskError(f"{len(pending) + need_calibration} runs exceed --max-runs {args.max_runs}")
    ctx = make_context(out, plan, arm_dirs, roots, args.claude, manifests, args.test_wrapper)
    stop = ctx["stop"]
    # Unusable samples moved to OUT/replaced/ were paid for as well.
    replaced = [json.loads(path.read_text(encoding="utf-8")) for path in (out / "replaced").rglob("record.json")
                if "world" not in path.relative_to(out).parts]  # there it is a file of the tested agent
    spent = [spent_usd([*recorded, *replaced], args.max_budget_usd)
             + (read_json(out / "canary-calibration.json") or {}).get("cost_usd", 0)]
    over_total = lambda: args.max_total_usd is not None and spent[0] >= args.max_total_usd - 1e-9

    def trip_stop():
        with ctx["spawn_lock"]:  # a worker past its own check cannot spawn after this
            stop.set()

    def worker(item):
        task, arm, index = item
        if stop.is_set():
            return None
        record = run_sample(ctx, task, arm, index)
        if record is None:
            return None
        with ctx["spawn_lock"]:
            spent[0] += spent_usd([record], args.max_budget_usd)
            if (record.get("max_utilization") or 0) >= args.stop_util or over_total():
                stop.set()  # under the lock, so no other worker launches in between
        print(f"{task['id']} {arm} #{index}: valid={record['valid']} "
              + " ".join(f"{k}={v['result']}" for k, v in record["checks"].items()), file=sys.stderr, flush=True)
        return record

    # Before the first launch, SIGINT, SIGTERM and SIGHUP stop raising and only latch; a signal the
    # caller ignores stays ignored. Nothing is then raised in this thread asynchronously: a latched
    # signal takes effect in wait_latched, and the evidence below is written in full before exit.
    # The spawn check reads the same latch, so no run starts once a signal is latched.
    latched = ctx["latched"]
    handlers = {sig: signal.signal(sig, lambda signum, frame: latched.append(signum))
                for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP) if signal.getsignal(sig) != signal.SIG_IGN}
    pool = cf.ThreadPoolExecutor(max_workers=args.jobs)
    failure = None
    try:
        if over_total():
            trip_stop()
            need_calibration = False
        if need_calibration:
            calibration = wait_latched([pool.submit(calibrate_canary, ctx)], latched)[0]
            if calibration is None:
                raise KeyboardInterrupt
            spent[0] = spent_usd([*recorded, *replaced], args.max_budget_usd) + calibration["cost_usd"]
            if not calibration["fired"]:
                raise TaskError("the canary calibration did not fire, so a silent canary would prove nothing; "
                                "no samples were run (see calibration/stream.jsonl under --out)")
            if (calibration.get("max_utilization") or 0) >= args.stop_util:
                trip_stop()
        if over_total():
            trip_stop()
        wait_latched([pool.submit(worker, item) for item in pending], latched)
    except BaseException as exc:
        failure = exc
    try:
        records = _finish_batch(ctx, out, plan, pool, arm_dirs, manifests, failure)
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
    if failure is not None:
        if isinstance(failure, KeyboardInterrupt):
            print("interrupted: rerun the same command to resume", file=sys.stderr)
            return 130
        raise failure
    if latched:
        print("interrupted after the last run finished; the evidence was written in full; rerun the same command "
              "to resume", file=sys.stderr)
        return 130
    print(out / "report.md")
    recorded = {(r["task"], r["arm"], r["sample"]) for r in records}
    if any((t["id"], a, i) not in recorded for t, a, i in planned):
        reason = (f"recorded spend ${spent[0]:.2f} reached --max-total-usd" if over_total()
                  else "rate-limit utilization reached --stop-util")
        print(f"stopped early: {reason}; rerun the same command to resume", file=sys.stderr)
        return 3
    return 0


def _finish_batch(ctx, out, plan, pool, arm_dirs, manifests, failure):
    """Stop what is still running after a failure, then write the batch's integrity record and
    report. After a failure, evidence is best effort and never replaces that failure."""
    if failure is not None:
        with ctx["spawn_lock"]:  # nothing starts after this point
            ctx["stop"].set()
            ctx["interrupted"].set()
            live = list(ctx["live"])
        for proc in live:
            kill_group(proc)
    pool.shutdown(wait=True, cancel_futures=failure is not None)
    try:
        record_integrity(out, arm_dirs, manifests)
        records = load_records(out, plan)
        write_report(out, plan, records)
        return records
    except Exception as report_error:
        if failure is None:
            raise
        print(f"report not written after the failure: {type(report_error).__name__}: {report_error}", file=sys.stderr)
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Paired behavior eval (harness-patterns-and-eval.md §3.1).")
    parser.add_argument("--out", type=Path, help="private output root, outside every checkout of this repository")
    parser.add_argument("--base", help="git ref exported as the base arm")
    parser.add_argument("--candidate", help="git ref exported as the candidate arm")
    parser.add_argument("--tasks-dir", type=Path, default=DEFAULT_TASKS)
    parser.add_argument("--tasks", help="comma-separated task ids (default: all)")
    parser.add_argument("--arms", default=",".join(ARMS))
    parser.add_argument("--samples", type=int, help="override every task's sample count")
    parser.add_argument("--model", default="claude-opus-5-5")
    parser.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"),
                        help="pin the tested agent's effort (default: the CLI default)")
    parser.add_argument("--max-budget-usd", type=float, default=3.0, help="spend cap per run")
    parser.add_argument("--max-total-usd", type=float,
                        help="start no further run once the recorded runs under --out cost this much; runs already "
                             "started still finish")
    parser.add_argument("--unrouted-arms", default="",
                        help="plugin arms whose export has no routing hook on purpose, comma-separated; the plan "
                             "freezes them, and routing seen there invalidates the sample")
    parser.add_argument("--max-runs", type=int, default=60, help="refuse a batch that would start more runs")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--stop-util", type=float, default=0.9,
                        help="stop starting runs once any rate-limit window reaches this utilization")
    parser.add_argument("--claude", default="claude", help="claude executable")
    parser.add_argument("--test-wrapper", type=Path,
                        help="program that confines the hidden tests, which run the tested agent's code; use it "
                             "together with a --claude that confines the agent")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT, help="repository the refs are exported from")
    parser.add_argument("--dry-run", action="store_true", help="print the plan; no runs, nothing written")
    parser.add_argument("--report-only", action="store_true", help="rebuild report.md from saved records")
    parser.add_argument("--regrade", action="store_true",
                        help="rebuild every record from its saved stream and world with this tool; no model runs")
    parser.add_argument("--check-oracles", action="store_true",
                        help="prove every task's checks pass on its good trajectory and fail on its bad ones")
    args = parser.parse_args(argv)
    args.test_wrapper = (str(args.test_wrapper.resolve()),) if args.test_wrapper else ()
    try:
        if args.test_wrapper and not os.access(args.test_wrapper[0], os.X_OK):
            raise TaskError("--test-wrapper is not an executable file")
        only = [x for x in args.tasks.split(",") if x] if args.tasks else None
        if args.check_oracles:
            problems = check_oracles(load_tasks(args.tasks_dir, only), max(1, args.jobs), args.test_wrapper)
            for problem in problems:
                print(f"oracle: {problem}", file=sys.stderr)
            print("paired_eval_oracles_ok" if not problems else f"paired_eval_oracles_failed {len(problems)}")
            return 1 if problems else 0
        if args.out is None:
            raise TaskError("--out is required")
        out = args.out.resolve()
        if args.report_only or args.regrade:
            plan = read_json(out / "plan.json")
            if plan is None:
                raise TaskError("no plan.json under --out")
            lock = lock_output(out)
            try:
                arm_dirs = {a: out / "arms" / a for a, info in plan["arms"].items() if info.get("commit")}
                if args.regrade:
                    if plan.get("test_wrapper_sha256") and not args.test_wrapper:
                        raise TaskError("this batch confined its hidden tests; pass its --test-wrapper to regrade")
                    ctx = make_context(out, plan, arm_dirs, checkout_roots(args.repo.resolve()),
                                       test_wrapper=args.test_wrapper)
                    print(f"regraded {regrade(ctx, out, load_tasks(args.tasks_dir))} records", file=sys.stderr)
                record_integrity(out, arm_dirs, {arm: frozen_manifest(out, plan, arm) for arm in arm_dirs})
                write_report(out, plan, load_records(out, plan))
            finally:
                lock.close()
            print(out / "report.md")
            return 0
        arms = [a for a in args.arms.split(",") if a]
        if not arms or len(set(arms)) != len(arms) or any(a not in ARMS for a in arms):
            raise TaskError(f"--arms must name distinct arms from {ARMS}")
        for arm, ref in (("base", args.base), ("candidate", args.candidate)):
            if arm in arms and not ref:
                raise TaskError(f"--{arm} is required for the {arm} arm")
        args.unrouted_arms = sorted(a for a in args.unrouted_arms.split(",") if a)
        if len(set(args.unrouted_arms)) != len(args.unrouted_arms) or not set(args.unrouted_arms) <= set(arms) - {"off"}:
            raise TaskError("--unrouted-arms must name distinct plugin arms of this batch")
        if args.max_total_usd is not None and not 0 < args.max_total_usd < math.inf:
            raise TaskError("--max-total-usd must be positive")
        if args.jobs < 1 or args.max_runs < 1 or not 0 < args.stop_util <= 1 or args.max_budget_usd <= 0:
            raise TaskError("--jobs, --max-runs, --stop-util and --max-budget-usd must be positive")
        if args.samples is not None and not 1 <= args.samples <= 20:
            raise TaskError("--samples must be 1..20")
        return run_batch(args, out, arms, only)
    except TaskError as exc:
        print(f"skill-paired-eval: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
