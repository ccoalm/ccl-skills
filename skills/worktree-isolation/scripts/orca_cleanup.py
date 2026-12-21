"""Orca branch of worktree-self-cleanup.sh. Never use a title or the active tab."""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time

QUIET_SECONDS = 5


def log_event(message):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), message, flush=True)


class Retain(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Retain(reason)


def unexpected(error):
    """Name an error the checks did not anticipate, such as the key a KeyError lacked."""
    text = f"{type(error).__name__} {error}"
    return "".join(c if c.isprintable() else "?" for c in text[:200])


def run(*args, timeout=30, cwd=None):
    return subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True, timeout=timeout).stdout.rstrip(b"\n")


def origin():
    # A tool shell may have its own PTY. Only the session immediately below
    # the terminal host identifies the pane whose jobs a close can affect.
    pid = os.getpid()
    parents = set()
    while pid > 1 and pid not in parents:
        parents.add(pid)
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        pid = int(fields[1])
        if Path(os.readlink(f"/proc/{pid}/exe")).name == "orca-terminal-host":
            return int(fields[3]), parents | {pid}
    raise Retain("cannot identify the Orca terminal process")


def occupants(tree, session):
    """Include worktree users and jobs the pane could take down in any directory."""
    root = Path("/proc")
    require((root / "self/cwd").is_dir(), "cannot verify local processes")
    processes = {}
    pane = set()
    local = set()
    for entry in root.iterdir():
        if not entry.name.isdecimal():
            continue
        pid = int(entry.name)
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if fields[0] == "Z":
                continue
            processes[pid] = (int(fields[1]), fields[19])
            if int(fields[3]) == session:
                pane.add(pid)
            try:
                cwd = Path(os.readlink(entry / "cwd"))
            except PermissionError:
                require(fields[4] == "0", "cannot verify an interactive process")
                continue
            if tree == cwd or tree in cwd.parents:
                local.add(pid)
        except (FileNotFoundError, ProcessLookupError):
            continue
    while True:
        children = {pid for pid, (parent, _) in processes.items() if parent in pane} - pane
        if not children:
            break
        pane.update(children)
    return {pid: processes[pid] for pid in (pane | local) - {os.getpid()}}


def context_mode_plugin(proc, args, exe, tree):
    # Claude runs the context-mode plugin as `node <plugin>/start.mjs` from the plugin
    # directory; that process starts the same script under bun. A copy inside the tree
    # being removed is a user of the tree, not the plugin.
    path = Path(os.fsdecode(args[1]) if len(args) == 3 and not args[2] else "")
    cwd = (proc / "cwd").resolve()
    return (exe in ("node", "bun") and path.is_absolute() and path.name == "start.mjs"
            and path.parts[-6:-2] == ("plugins", "cache", "context-mode", "context-mode")
            and ".." not in path.parts and cwd == path.parent.resolve()
            and tree != cwd and tree not in cwd.parents)


def describe(pid):
    """Name a process without its environment, any argument after argv[1] or URI credentials."""
    proc = Path("/proc") / str(pid)
    try:
        exe = Path(os.readlink(proc / "exe")).name
        args = (proc / "cmdline").read_bytes().split(b"\0")[:2]
    except OSError:
        return f"{pid} (gone)"
    def clean(text):
        text = re.sub(r"://[^/\s]*@", "://***@", text)  # up to the last @ before the host
        return "".join(c if c.isprintable() else "?" for c in text[:80])
    return f"{pid} {clean(exe)} [{' '.join(clean(os.fsdecode(arg)) for arg in args)}]"


def occupied(reason, pids):
    pids = sorted(pids)
    listed = [describe(pid) for pid in pids[:5]] + [f"+{len(pids) - 5} more"] * (len(pids) > 5)
    return reason + ": " + ", ".join(listed)


def tool_transport(pid, parent, tree):
    # Persistent stdio servers may live in the pane or another directory.
    proc = Path("/proc") / str(pid)
    try:
        args = (proc / "cmdline").read_bytes().split(b"\0")
        stdin = os.readlink(proc / "fd/0")
        exe = Path(os.readlink(proc / "exe")).name
    except OSError:
        # A closed stdin or an exited process is no helper; the refusal names it.
        return False
    if stdin.startswith("pipe:"):
        return (b"--mcp" in args or exe == "codex-code-mode-host" or
                (exe == "node" and args[1:3] == [b"./server.mjs", b"--agent"]
                 and "context-mode" in (proc / "cwd").resolve().parts))
    if not stdin.startswith("socket:"):
        return False
    if context_mode_plugin(proc, args, exe, tree):
        return True
    # CodeGraph starts a watchdog with the server PID and timeout arguments.
    return (exe == "node" and len(args) >= 6
            and args[1] == b"-e" and b"const parentPid = Number(process.argv[1])" in args[2]
            and args[3] == str(parent).encode()
            and b"--mcp" in Path(f"/proc/{parent}/cmdline").read_bytes().split(b"\0"))


def own_processes(tree, session, parents):
    users = occupants(tree, session)
    allowed = parents & users.keys()
    while True:
        helpers = {pid for pid, (parent, _) in users.items()
                   if pid not in allowed and parent in allowed and tool_transport(pid, parent, tree)}
        if not helpers:
            break
        allowed.update(helpers)
    require(users.keys() == allowed,
            occupied("another process uses the tree or terminal", users.keys() - allowed))
    return users


class Cleanup:
    def __init__(self):
        env = os.environ
        self.tree = Path(env["WT"])
        self.state = Path(env["STATE"])
        self.branch = env["BR"]
        self.tip = env["TIP"]
        self.handle = env["ORCA_TERMINAL_HANDLE"]
        self.pane = env["ORCA_PANE_KEY"]
        self.workspace = env["ORCA_WORKTREE_ID"]
        self.cli = env["ORCA_CLI"]
        self.timeout = int(env.get("WORKTREE_SELF_CLEANUP_TIMEOUT_MS", "3600000"))
        require(self.timeout > 0 and self.pane and self.workspace and
                self.workspace.endswith("::" + str(self.tree)), "invalid Orca context")
        self.deadline = time.monotonic() + self.timeout / 1000
        self.receipt = "cleanup-" + secrets.token_hex(6)
        self.identity = None
        self.waiting = None
        self.gitdir = Path(env["GITDIR"])
        self.inode = self.tree.stat().st_ino
        self.session, parents = origin()
        self.users = own_processes(self.tree, self.session, parents)
        self.removal_requested = False

    def orca(self, group, verb, *args):
        left = self.deadline - time.monotonic()
        expired = "timeout" + (f" while {self.waiting}" if self.waiting else "")
        require(left > 0, expired)
        try:
            data = json.loads(run(self.cli, group, verb, *args, "--json", timeout=min(left, 30)))
        except (subprocess.SubprocessError, OSError, ValueError):
            require(time.monotonic() < self.deadline, expired)
            raise Retain(f"Orca {group} {verb} failed or timed out") from None
        require(data["ok"] is True, f"Orca {group} {verb} rejected")
        return data["result"]

    def inventory(self, group, verb, key, *args):
        data = self.orca(group, verb, *args)
        rows = data[key]
        require(data["truncated"] is False and isinstance(rows, list)
                and len(rows) == data["totalCount"], "incomplete " + key)
        return rows

    def workspaces(self):
        return [row for row in self.inventory("worktree", "ps", "worktrees", "--limit", "10000")
                if row["path"] == str(self.tree)]

    def snapshot(self, empty=False):
        rows = self.workspaces()
        require(len(rows) == 1, "missing or ambiguous workspace")
        row = rows[0]
        # Orca leaves out a field it cannot establish; absence never passes a check.
        address = row.get("address") or {}
        selector = address.get("worktree")
        require(row["workspaceKind"] == "git" and row["hostId"] == address.get("environment") == "local"
                and row["isMainWorktree"] is False and row["defaultBranch"] is False
                and row["branch"] == "refs/heads/" + self.branch and row["worktreeId"] == self.workspace
                and isinstance(selector, str) and selector.startswith("identity:")
                and row["childWorktreeIds"] == [], "workspace changed or has children")
        terms = self.inventory("terminal", "list", "terminals", "--worktree", selector)
        agents = row["agents"]
        count = 0 if empty else 1
        require(row["liveTerminalCount"] == count and row["unverifiableTerminalCount"] == 0
                and isinstance(agents, list) and len(agents) == count and len(terms) == count,
                "another session, terminal or missing occupant")
        if empty:
            require(selector == self.identity[0], "workspace replaced")
            return
        terminal, agent = terms[0], agents[0]
        require(terminal["handle"] == self.handle and terminal["worktreeId"] == self.workspace
                and terminal["worktreePath"] == str(self.tree) and terminal["executionHostId"] == "local"
                and terminal["verdict"] == "live" and terminal["connected"] is True
                and terminal["orphaned"] is False and terminal["writable"] is True
                and terminal["tabId"] + ":" + terminal["leafId"] == self.pane == agent["paneKey"]
                and terminal["agentIdentity"] == agent["agentType"]
                and agent.get("hasLivePty") is True and agent.get("interrupted") is False
                and type(agent.get("stateStartedAt")) in (int, float)
                and type(terminal.get("lastOutputAt")) in (int, float),
                "cannot verify originating terminal")
        identity = (selector, terminal.get("incarnationId"), agent.get("orcaSessionId"), agent["agentType"])
        require(all(isinstance(v, str) and v for v in identity), "incomplete session identity")
        if self.identity is None:
            require(agent["state"] == "working", "schedule from the active task")
            self.identity = identity
            self.started = agent["stateStartedAt"]
            return None
        require(self.identity == identity, "terminal or session replaced")
        if agent["state"] == "working":
            require(agent["stateStartedAt"] == self.started, "another turn started")
            self.waiting = None
            return None
        require(agent["state"] == "done" and agent["stateStartedAt"] > self.started,
                "task interrupted or waiting")
        reply = agent.get("lastAssistantMessage")
        if not isinstance(reply, str):
            self.waiting = "the final reply is unknown"
            self.seen = (agent["stateStartedAt"], terminal["lastOutputAt"], None)
            return None
        reply = reply.strip()
        require(reply.count("proposed-next:") == 1 and
                re.fullmatch(r"proposed-next: done — .+ " + self.receipt, reply.splitlines()[-1]),
                "no matching final completion line")
        history = self.orca("agent", "read", "orca_session_id:" + identity[2], "--limit", "1")
        require(history["orcaSessionId"] == identity[2] and history["kind"] == "terminal",
                "turn still active or unknown")
        if history.get("state") is None:
            # A missing state means unknown, never done; a Stop hook may have sent the turn back.
            self.waiting = "the transcript state is unknown"
            self.seen = (agent["stateStartedAt"], terminal["lastOutputAt"], reply)
            return None
        require(history["state"] == "done", "turn still active or unknown")
        entries = history["entries"]
        entry = entries[0] if len(entries) == 1 else {}
        require(entry.get("role") == "assistant" and isinstance(entry.get("text"), str)
                and entry["text"].strip().endswith(reply.splitlines()[-1]),
                "latest transcript does not confirm this completion")
        self.waiting = None
        return agent["stateStartedAt"], terminal["lastOutputAt"], reply

    def check_tree(self, empty=False):
        def git(*args):
            return run("git", "-C", self.tree, *args)
        require(self.tree.resolve(strict=True) == self.tree and self.tree.stat().st_ino == self.inode
                and git("rev-parse", "--absolute-git-dir") == os.fsencode(self.gitdir)
                and not (self.gitdir / "locked").exists()
                and git("symbolic-ref", "HEAD") == os.fsencode("refs/heads/" + self.branch)
                and git("rev-parse", "HEAD") == self.tip.encode(), "checkout, lock or tip changed")
        require(not re.search(rb"^[a-zS] ", git("ls-files", "-v"), re.M), "hidden files")
        require(git("status", "--ignored", "-s", "-uall") == (self.state / "ignored").read_bytes()[:-1],
                "files changed since scheduling")
        require(not run("find", ".", "-path", "./.git", "-prune", "-o", "-newer",
                        self.state / "stamp", "-print", "-quit", cwd=self.tree),
                "file changed since scheduling")
        self.check_processes(empty)

    def check_processes(self, empty=False):
        known = {} if empty else self.users
        late = {pid for pid, row in occupants(self.tree, self.session).items() if known.get(pid) != row}
        require(not late, occupied("another process uses this tree or terminal", late))

    def finish(self):
        poll = min(2, QUIET_SECONDS, self.timeout / 3000)
        final = self.snapshot()
        while final is None:
            time.sleep(poll)
            final = self.snapshot()
        time.sleep(QUIET_SECONDS)
        self.check_tree()
        again = self.snapshot()
        while again is None and self.waiting:
            # Evidence became unknown again: what is still known must match, and only the
            # confirmed snapshot itself may follow.
            require(all(seen is None or seen == known for seen, known in zip(self.seen, final)),
                    "new output or follow-up")
            time.sleep(poll)
            self.check_tree()
            again = self.snapshot()
        require(again == final, "new output or follow-up")
        self.check_processes()
        closed = self.orca("terminal", "close", "--terminal", self.handle)["close"]
        require(closed["handle"] == self.handle and closed["ptyKilled"] is True, "close not confirmed")
        wait = self.orca("terminal", "wait", "--terminal", self.handle, "--for", "exit",
                         "--timeout-ms", "10000")["wait"]
        require(wait["handle"] == self.handle and wait["satisfied"] is True
                and wait["condition"] == "exit" and wait["status"] == "exited", "exit not confirmed")
        log_event(f"terminal exited for {self.tree}")
        self.check_tree(empty=True)
        self.snapshot(empty=True)
        self.check_processes(empty=True)
        self.removal_requested = True
        result = self.orca("worktree", "rm", "--worktree", self.identity[0], "--delete-branch")
        # A caller in the workspace receives an acknowledgement before removal.
        # Observe its outcome without submitting a second destructive request.
        self.deadline = min(self.deadline, time.monotonic() + 30)
        while True:
            if (not os.path.lexists(self.tree) and not self.gitdir.exists()
                    and not run("git", "for-each-ref", "--format=%(refname)", "refs/heads/" + self.branch)
                    and not self.workspaces()):
                return
            require(result.get("removing") is True and time.monotonic() < self.deadline,
                    "check workspace and branch")
            time.sleep(0.5)


def main():
    job = Cleanup()
    job.snapshot()
    log = job.state.parent / "worktree-self-cleanup.log"
    with log.open("a") as stream:
        # The caller's PTY can hang up before the worker reaches setsid.
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        if os.fork():
            print(f"scheduled: {job.tree}, timeout {job.timeout}ms, log: {log}")
            print("Only when all work is done, end the final reply with:")
            print(f"proposed-next: done — <evidence> {job.receipt}")
            print("Orca will close this pane and remove the workspace. Unverified or busy trees stay.")
            return
        os.setsid()
        with open(os.devnull, "rb") as null:
            os.dup2(null.fileno(), 0)
        os.dup2(stream.fileno(), 1)
        os.dup2(stream.fileno(), 2)
        os.chdir(os.environ["MAIN"])
        log_event(f"scheduled {job.tree} ({job.branch} @ {job.tip})")
        try:
            job.finish()
            message = f"removed {job.tree} and branch {job.branch}"
        except Exception as error:
            outcome = "incomplete" if job.removal_requested else "kept"
            reason = str(error) if isinstance(error, Retain) else unexpected(error)
            message = f"{outcome} {job.tree}: {reason}"
        shutil.rmtree(job.state)
        log_event(message)


if __name__ == "__main__":
    try:
        main()
    except Retain as exc:
        sys.exit("refused: " + str(exc))
    except Exception as exc:
        sys.exit(f"refused: Orca preflight failed ({unexpected(exc)})")
