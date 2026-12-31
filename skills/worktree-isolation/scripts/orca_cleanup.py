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

WAIT_SECONDS = 180  # after the final reply; a new turn in this time starts it over
POLL_SECONDS = 5


def log_event(message):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), message, flush=True)


class Retain(Exception):
    pass


# Orca may be restarting, Git may be slow, or a turn that just resumed runs a command here.
RETRIED = (Retain, KeyError, OSError, subprocess.SubprocessError)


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


def strangers(tree, session, own):
    """Processes in the tree or pane other than this session and its stdio helpers."""
    users = occupants(tree, session)
    allowed = {pid for pid, row in own.items() if users.get(pid) == row}
    while True:
        helpers = {pid for pid, (parent, _) in users.items()
                   if pid not in allowed and parent in allowed and tool_transport(pid, parent, tree)}
        if not helpers:
            return users.keys() - allowed
        allowed.update(helpers)


class Cleanup:
    def __init__(self):
        env = os.environ
        self.tree = Path(env["WT"])
        self.state = Path(env["STATE"])
        self.branch = env["BR"]
        self.tip = env["TIP"]
        self.handle = env["ORCA_TERMINAL_HANDLE"]
        self.pane = env["ORCA_PANE_KEY"]
        self.workspace_id = env["ORCA_WORKTREE_ID"]
        self.cli = env["ORCA_CLI"]
        require(self.pane and self.workspace_id.endswith("::" + str(self.tree)), "invalid Orca context")
        self.receipt = "cleanup-" + secrets.token_hex(6)
        self.identity = None
        self.agent = None
        self.worked = 0
        self.gitdir = Path(env["GITDIR"])
        self.latest = self.gitdir / "self-cleanup-receipt"
        self.inode = self.tree.stat().st_ino
        self.session, parents = origin()
        self.own = {pid: row for pid, row in occupants(self.tree, self.session).items() if pid in parents}
        self.removal_requested = False

    def orca(self, group, verb, *args):
        try:
            data = json.loads(run(self.cli, group, verb, *args, "--json"))
        except (subprocess.SubprocessError, OSError, ValueError):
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

    def workspace(self):
        rows = self.workspaces()
        require(len(rows) == 1, "missing or ambiguous workspace")
        # Orca leaves out a field it cannot establish; absence never passes a check.
        address = rows[0].get("address") or {}
        selector = address.get("worktree")
        require(address.get("environment") == "local" and isinstance(selector, str)
                and selector.startswith("identity:") and self.identity in (None, selector),
                "workspace replaced")
        self.identity = selector
        return rows[0]

    def terminals(self):
        return self.inventory("terminal", "list", "terminals", "--worktree", self.identity)

    def completed(self):
        """Return the finished turn, or None while the session still has work."""
        row = self.workspace()
        agents = [agent for agent in row["agents"] if agent["paneKey"] == self.pane]
        require(len(agents) == 1, "the session is gone")
        agent = agents[0]
        if agent["state"] == "working":
            self.worked = max(self.worked, agent["stateStartedAt"])
        self.seen = row, self.terminals()
        terms = [term for term in self.seen[1] if term["handle"] == self.handle]
        require(len(terms) == 1, "the session is gone")
        terminal = terms[0]
        session = (terminal.get("incarnationId"), agent.get("orcaSessionId"), agent["agentType"])
        require(terminal["tabId"] + ":" + terminal["leafId"] == self.pane
                and terminal["agentIdentity"] == agent["agentType"] and terminal["verdict"] == "live"
                and terminal["connected"] is True and terminal["orphaned"] is False
                and all(isinstance(v, str) and v for v in session), "cannot verify the session")
        if self.agent is None:
            require(self.worked > 0, "schedule from the active task")
            self.agent = session
        require(self.agent == session, "the session was replaced")
        if agent["state"] != "done" or agent["interrupted"] is True:
            return None
        require(agent["stateStartedAt"] > self.worked, "the reply is older than the last turn")
        reply = agent["lastAssistantMessage"].strip()
        if not (reply.count("proposed-next:") == 1 and
                re.fullmatch(r"proposed-next: done — .+ " + self.receipt, reply.splitlines()[-1])):
            return None
        return agent["stateStartedAt"], reply

    def check_owner(self):
        require(self.latest.read_text() == self.receipt, "a later run of the script took over")

    def check_occupants(self, count, row, terms):
        """Only this session may be in the workspace, or nobody after its pane closed."""
        self.check_owner()
        require(row["workspaceKind"] == "git" and row["hostId"] == "local"
                and row["isMainWorktree"] is False and row["defaultBranch"] is False
                and row["branch"] == "refs/heads/" + self.branch and row["worktreeId"] == self.workspace_id
                and row["childWorktreeIds"] == [], "workspace changed or has children")
        require(row["liveTerminalCount"] == count and row["unverifiableTerminalCount"] == 0
                and len(row["agents"]) == count and len(terms) == count,
                "another session or terminal uses the workspace")

    def check_tree(self, own):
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
        self.check_processes(own)

    def check_processes(self, own):
        late = strangers(self.tree, self.session, own)
        require(not late, occupied("another process uses the tree or terminal", late))

    def wait_until_done(self):
        """Return once the same finished turn has stood for WAIT_SECONDS."""
        final, since, failing = None, 0, None
        while True:
            try:
                self.check_owner()
                now = self.completed()
                if now is None or now != final:
                    final, since = now, time.monotonic()
                elif time.monotonic() - since >= WAIT_SECONDS:
                    self.check_tree(self.own)
                    if self.completed() == final:
                        self.check_occupants(1, *self.seen)
                        self.check_processes(self.own)
                        return
                    final = None
                failing = None
            except RETRIED:
                failing = time.monotonic() if failing is None else failing
                if time.monotonic() - failing >= WAIT_SECONDS:
                    raise
            time.sleep(POLL_SECONDS)

    def finish(self):
        self.wait_until_done()
        closed = self.orca("terminal", "close", "--terminal", self.handle)["close"]
        require(closed["handle"] == self.handle and closed["ptyKilled"] is True, "close not confirmed")
        wait = self.orca("terminal", "wait", "--terminal", self.handle, "--for", "exit",
                         "--timeout-ms", "10000")["wait"]
        require(wait["handle"] == self.handle and wait["satisfied"] is True
                and wait["condition"] == "exit" and wait["status"] == "exited", "exit not confirmed")
        log_event(f"terminal exited for {self.tree}")
        deadline = time.monotonic() + WAIT_SECONDS
        while True:
            try:
                self.check_occupants(0, self.workspace(), self.terminals())
                self.check_tree({})
                break
            except RETRIED:
                if time.monotonic() >= deadline:
                    raise
            time.sleep(POLL_SECONDS)
        self.removal_requested = True
        result = self.orca("worktree", "rm", "--worktree", self.identity, "--delete-branch")
        # A caller in the workspace receives an acknowledgement before removal.
        # Observe its outcome without submitting a second destructive request.
        deadline = time.monotonic() + 30
        while True:
            if (not os.path.lexists(self.tree) and not self.gitdir.exists()
                    and not run("git", "for-each-ref", "--format=%(refname)", "refs/heads/" + self.branch)
                    and not self.workspaces()):
                return
            require(result.get("removing") is True and time.monotonic() < deadline,
                    "check workspace and branch")
            time.sleep(0.5)


def main():
    job = Cleanup()
    job.completed()
    job.latest.write_text(job.receipt)
    log = job.state.parent / "worktree-self-cleanup.log"
    with log.open("a") as stream:
        # The caller's PTY can hang up before the worker reaches setsid.
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        if os.fork():
            print(f"scheduled: {job.tree}, log: {log}")
            print("Finish the remaining work or hand it to another session. Then end the final reply with:")
            print(f"proposed-next: done — <evidence> {job.receipt}")
            print(f"{WAIT_SECONDS // 60} minutes later Orca closes this pane and removes the workspace. A new "
                  "message in that time stops it until the next reply that ends this way.")
            print("Reply to that message, and when nothing is left to do, end that reply with the same line, "
                  "not with proposed-next: none.")
            print("If files or commits are added to the tree after this, run this again; they keep the tree.")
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
            outcome = ("incomplete" if job.removal_requested else
                       "kept" if os.path.lexists(job.tree) else "already gone")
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
