#!/usr/bin/env python3
"""Opt-in copy of ccl-skills Codex hook approvals between Codex homes.

Codex stores the user's hook approval per Codex home (``$CODEX_HOME/config.toml``,
``[hooks.state."<plugin>@<market>:<file>:<event>:<group>:<handler>"]``) and
invalidates it whenever the installed plugin bundle changes. Homes that share one
plugin directory therefore ask again in every home after every update. With the
user's explicit consent this script copies an approval that Codex itself reports
as valid in one listed home into the other listed homes.

Codex does all judging and writing (``codex app-server``): ``hooks/list`` says
which hooks a home trusts, ``config/batchWrite`` with the ``expectedVersion`` from
``config/read`` writes the copied fields the way Codex writes an approval the user
gives, and ``hooks/list`` confirms the result. The script never edits
``config.toml`` itself and holds no copy of Codex's trust algorithm.

Subcommands: ``status``, ``enable --yes``, ``disable``, ``sync``.
``sync --from-hook`` is the session-start path: non-blocking, silent, exit 0.
"""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import select
import shutil
import signal
import stat
import subprocess
import sys
import time

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

VERSION = 1
PLUGIN_IDS = ("ccl-skills@ccl-skills", "ccl-skills@ccl-skills-npm")
FIELDS = ("trusted_hash", "trusted_content_hash")
CONFIG = "config.toml"
LOCK_WAIT_SECONDS = 10
REQUEST_TIMEOUT = 30
MAX_MESSAGE = 16 << 20
# os.waitid is missing on macOS builds of CPython; close() then reaps the leader before the final SIGKILL.
HAVE_WAITID = hasattr(os, "waitid")
# Codex's hooks/list trustStatus values (app-server schema HookTrustStatus); managed hooks need no approval.
TRUST_STATUSES = ("trusted", "managed", "modified", "untrusted")
APPROVED = ("trusted", "managed")
# Termination signals the CLI turns into SystemExit (see terminate()).
TERMINATION = (signal.SIGTERM, signal.SIGHUP)


@contextlib.contextmanager
def termination_deferred():
    """Hold SIGTERM/SIGHUP while a step that must not be cut short runs; a pending one is
    delivered (and raises SystemExit) right after it."""
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, TERMINATION)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


def unblock_termination():
    """Popen preexec_fn: the app-server must not inherit the held termination signals."""
    signal.pthread_sigmask(signal.SIG_UNBLOCK, TERMINATION)


class Skip(Exception):
    """A home is skipped with a short reason."""


class CodexError(Exception):
    """Codex refused a request or could not answer; the argument is a short reason."""


class CodexNoAnswer(CodexError):
    """No usable answer arrived (timeout, exit, oversized or malformed reply): unlike a refusal,
    the request may or may not have taken effect."""


# Test seams: before_write runs before the write session starts, before_commit inside it,
# after the target snapshot and right before the final rechecks.
def before_write(home):
    pass


def before_commit(home):
    pass


def paths(env):
    home = env.get("HOME") or os.path.expanduser("~")
    config = Path(env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")) / "ccl-skills"
    state = Path(env.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state")) / "ccl-skills"
    return {
        "consent": config / "codex-hook-trust-sync.json",
        # Next to the consent file: every process acting on one consent list
        # takes the same lock, whatever its state directory.
        "lock": config / "codex-hook-trust-sync.lock",
        "last": state / "codex-hook-trust-sync.last.json",
    }


def discover(env):
    home = env.get("HOME") or os.path.expanduser("~")
    default = env.get("CODEX_HOME") or os.path.join(home, ".codex")
    found = [default] if os.path.isdir(default) else []
    accounts = Path(home) / ".config" / "orca" / "codex-accounts"
    if accounts.is_dir():
        for account in sorted(accounts.iterdir()):
            if (account / "home" / CONFIG).is_file():
                found.append(str(account / "home"))
    return found


def unique_real(homes):
    result = []
    for home in homes:
        real = os.path.realpath(home)
        if real not in result:
            result.append(real)
    return result


def read_consent(env):
    try:
        data = json.loads(paths(env)["consent"].read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {"invalid": True}
    homes = data.get("homes") if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get("version") != VERSION or not isinstance(homes, list)
            or not all(isinstance(h, str) and os.path.isabs(h) for h in homes)):
        return {"invalid": True}
    return {"homes": homes}


def write_all(fd, data):
    """Write every byte or raise: os.write may return a short count (disk full, quota)."""
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError("short write")
        view = view[written:]


def write_private(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        write_all(fd, text.encode())
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temp, path)


class Lock:
    def __init__(self, env, blocking):
        self.path = paths(env)["lock"]
        self.blocking = blocking
        self.handle = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = open(self.path, "a")
        deadline = time.monotonic() + LOCK_WAIT_SECONDS
        while True:
            try:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if not self.blocking or time.monotonic() >= deadline:
                    self.handle.close()
                    raise
                time.sleep(0.1)

    def __exit__(self, *exc):
        self.handle.close()


def is_ccl_key(key):
    return isinstance(key, str) and any(key.startswith(plugin + ":") for plugin in PLUGIN_IDS)


def ccl_values(state):
    """{key: (trusted_hash, trusted_content_hash)} for the ccl-skills keys of a hooks.state table."""
    if not isinstance(state, dict):
        return {}
    return {key: tuple(value.get(f) if isinstance(value.get(f), str) else None for f in FIELDS)
            for key, value in state.items() if is_ccl_key(key) and isinstance(value, dict)}


def file_values(home, check_owner=True):
    """Read one listed home's config file. Raises Skip with the reason when it cannot be used."""
    if not os.path.isdir(home):
        raise Skip("home-missing")
    if os.path.realpath(home) != home:
        raise Skip("home-moved")
    config = os.path.join(home, CONFIG)
    try:
        info = os.lstat(config)
    except FileNotFoundError:
        raise Skip("no-config")
    if not stat.S_ISREG(info.st_mode):
        raise Skip("config-not-regular")
    if check_owner and info.st_uid != os.getuid():
        raise Skip("config-foreign-owner")
    try:
        with open(config, "rb") as handle:
            parsed = tomllib.loads(handle.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError):
        raise Skip("unreadable")
    except tomllib.TOMLDecodeError:
        raise Skip("unparsable")
    hooks = parsed.get("hooks")
    return ccl_values(hooks.get("state") if isinstance(hooks, dict) else None)


class CodexSession:
    """One ``codex app-server`` for one Codex home; every request is bounded by REQUEST_TIMEOUT."""

    def __init__(self, binary, home, env):
        self.home = home
        self.closed = False
        self.next_id = 0
        self.buffer = b""
        child = dict(env)
        child["CODEX_HOME"] = home
        # Termination is held from before the launch until the cleanup below is in place, so a
        # signal in between still stops the server: a held one is delivered inside the try.
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, TERMINATION)
        try:
            # Own process group, so close() also stops anything the server started.
            self.proc = subprocess.Popen([binary, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, env=child, cwd=home, start_new_session=True,
                                         preexec_fn=unblock_termination)
        except BaseException:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
            raise
        try:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
            # A server that stops reading must not block us: writes go through the same deadline as reads.
            os.set_blocking(self.proc.stdin.fileno(), False)
            self.call("initialize", {"clientInfo": {"name": "ccl-hook-trust-sync", "version": str(VERSION)}})
            self.send({"method": "initialized"}, time.monotonic() + REQUEST_TIMEOUT)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def signal_group(self, sig):
        try:
            os.killpg(self.proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass

    def leader_exited(self):
        try:
            # WNOWAIT leaves the leader unreaped, so its pid keeps naming this group until we kill it.
            return os.waitid(os.P_PID, self.proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
        except ChildProcessError:
            return True

    def close(self):
        # Cleanup runs to the end even when termination arrives meanwhile; it is delivered after.
        with termination_deferred():
            self._close()

    def _close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.signal_group(signal.SIGTERM)
            if HAVE_WAITID:
                deadline = time.monotonic() + 5
                while not self.leader_exited() and time.monotonic() < deadline:
                    time.sleep(0.05)
            else:
                try:
                    self.proc.wait(5)
                except subprocess.TimeoutExpired:
                    pass
            # The leader exiting does not mean its group did: stop whatever is left, then reap.
            self.signal_group(signal.SIGKILL)
        finally:
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                pass
        for stream in (self.proc.stdin, self.proc.stdout):
            try:
                stream.close()
            except OSError:
                pass

    def send(self, message, deadline):
        data = memoryview(json.dumps(message).encode() + b"\n")
        fd = self.proc.stdin.fileno()
        while data:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CodexNoAnswer("timeout")
            if not select.select([], [fd], [], remaining)[1]:
                continue
            try:
                written = os.write(fd, data)
            except BlockingIOError:
                continue
            except OSError:
                raise CodexNoAnswer("exited")
            data = data[written:]

    def call(self, method, params):
        self.next_id += 1
        ident = self.next_id
        deadline = time.monotonic() + REQUEST_TIMEOUT
        self.send({"id": ident, "method": method, "params": params}, deadline)
        fd = self.proc.stdout.fileno()
        while True:
            while b"\n" in self.buffer:
                line, self.buffer = self.buffer.split(b"\n", 1)
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict) and message.get("id") == ident and "method" not in message:
                    error = message.get("error")
                    if error is not None:
                        data = error.get("data") if isinstance(error, dict) else None
                        reason = data.get("config_write_error_code") if isinstance(data, dict) else None
                        raise CodexError(str(reason or (error.get("code") if isinstance(error, dict) else "error")))
                    result = message.get("result")
                    if not isinstance(result, dict):
                        raise CodexNoAnswer("bad-response")
                    return result
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CodexNoAnswer("timeout")
            ready, _, _ = select.select([fd], [], [], remaining)
            if not ready:
                continue
            try:
                chunk = os.read(fd, 1 << 16)
            except OSError:
                raise CodexNoAnswer("exited")
            if not chunk:
                raise CodexNoAnswer("exited")
            self.buffer += chunk
            if len(self.buffer) > MAX_MESSAGE:
                raise CodexNoAnswer("oversized")

    def hooks(self):
        """{key: (trustStatus, currentHash)} for the ccl-skills plugin hooks Codex loads in this home."""
        result = self.call("hooks/list", {"cwds": [self.home]})
        found = {}
        entries = result.get("data")
        # An answer that cannot be read completely must not pass for "no ccl-skills hooks here":
        # exactly the requested cwd, no load errors, and every ccl-skills row whole and consistent.
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            raise CodexNoAnswer("bad-response")
        mine = [entry for entry in entries if entry.get("cwd") == self.home]
        if len(mine) != 1 or not isinstance(mine[0].get("hooks"), list):
            raise CodexNoAnswer("bad-response")
        if mine[0].get("errors"):
            raise CodexNoAnswer("hook-errors")
        for hook in mine[0]["hooks"]:
            if not isinstance(hook, dict):
                raise CodexNoAnswer("bad-response")
            key, plugin = hook.get("key"), hook.get("pluginId")
            claimed = plugin in PLUGIN_IDS
            if not claimed and not is_ccl_key(key):
                continue
            status, current = hook.get("trustStatus"), hook.get("currentHash")
            if not (claimed and isinstance(key, str) and key.startswith(plugin + ":") and key not in found
                    and status in TRUST_STATUSES and isinstance(current, str) and current):
                raise CodexNoAnswer("bad-response")
            found[key] = (status, current)
        return found

    def read(self):
        """(version, ccl values) of the base user layer, which must be this home's config.toml."""
        result = self.call("config/read", {"includeLayers": True, "cwd": self.home})
        layers = [layer for layer in result.get("layers") or []
                  if isinstance(layer, dict) and isinstance(layer.get("name"), dict)
                  and layer["name"].get("type") == "user" and not layer["name"].get("profile")]
        if len(layers) != 1 or not isinstance(layers[0].get("version"), str):
            raise CodexError("no-user-layer")
        if os.path.realpath(str(layers[0]["name"].get("file"))) != os.path.join(self.home, CONFIG):
            raise Skip("home-moved")
        config = layers[0].get("config")
        hooks = config.get("hooks") if isinstance(config, dict) else None
        return layers[0]["version"], ccl_values(hooks.get("state") if isinstance(hooks, dict) else None)

    def snapshot(self):
        """(version, hooks, values): config/read on both sides of hooks/list must see one unchanged file,
        so the trust judgment and the values describe the same content (both re-read the file per call)."""
        version, values = self.read()
        hooks = self.hooks()
        again, _ = self.read()
        if again != version:
            raise CodexError("changed")
        return version, hooks, values

    def write(self, version, values):
        """Upsert only the two trust fields of the given ccl-skills keys, if the file is still at ``version``."""
        value = {key: dict(zip(FIELDS, pair)) for key, pair in values.items()}
        self.call("config/batchWrite", {
            "edits": [{"keyPath": "hooks.state", "mergeStrategy": "upsert", "value": value}],
            "expectedVersion": version, "filePath": os.path.join(self.home, CONFIG)})


def open_codex(binary, home, env):
    return CodexSession(binary, home, env)


def find_codex(env):
    """The ``codex`` on PATH as an absolute path: the session runs with the home as its working
    directory, where a relative PATH hit would name a different file or none."""
    binary = shutil.which("codex", path=env.get("PATH"))
    return os.path.abspath(binary) if binary else None


def plan_copies(views):
    """From each home's Codex view, choose what to copy where.

    A value is a source only where Codex reports the hook ``trusted``; a target is
    a home where the same key is ``modified`` or ``untrusted`` with the same
    ``currentHash`` (same declaration and bundle). Disagreeing sources for one
    key and hash are a conflict and copy nothing. Returns (changes, sources,
    conflicts, any_source): changes {home: {key: (values, currentHash)}}, sources {home: {key:
    [source homes]}}.
    """
    offers = {}
    for home, view in views.items():
        for key, (status, current) in view["hooks"].items():
            values = view["values"].get(key)
            if status == "trusted" and current and values and all(values):
                offers.setdefault((key, current), {}).setdefault(values, []).append(home)
    changes, sources, conflicts = {}, {}, set()
    for home, view in views.items():
        for key, (status, current) in view["hooks"].items():
            if status not in ("modified", "untrusted"):
                continue
            candidates = offers.get((key, current))
            if not candidates:
                continue
            if len(candidates) > 1:
                conflicts.add(key)
                continue
            (values, homes), = candidates.items()
            changes.setdefault(home, {})[key] = (values, current)
            sources.setdefault(home, {})[key] = homes
    return changes, sources, sorted(conflicts), bool(offers)


def source_holds(source, key, values):
    """True if the source home's file still holds ``values`` for ``key``; an unreadable source does not."""
    try:
        return file_values(source).get(key) == values
    except Skip:
        return False


def recheck(env, home, values_by_key, sources):
    """Consent still lists the target and every source, each source still holds the copied values,
    and the target path and config file are still the listed, regular, own file."""
    consent = read_consent(env)
    if not consent or consent.get("invalid") or home not in consent["homes"]:
        raise Skip("consent-withdrawn")
    for key, values in values_by_key.items():
        for source in sources[key]:
            if source not in consent["homes"] or not source_holds(source, key, values):
                raise Skip("source-changed")
    file_values(home)


def write_home(binary, env, home, planned, sources):
    """Write ``planned`` {key: (values, currentHash)} into ``home`` through Codex.

    Checked before Codex starts for the target (so no Codex runs in a home that is no longer
    consented or no longer the listed directory) and again inside the write session, right before
    the write: only keys Codex still reports modified or untrusted with the planned currentHash
    are written, bound to that snapshot's version.
    """
    def still_wanted(hooks, keys):
        return {key: planned[key][0] for key in keys
                if hooks.get(key, (None, None))[0] in ("modified", "untrusted") and hooks[key][1] == planned[key][1]}

    before_write(home)
    recheck(env, home, {key: values for key, (values, _) in planned.items()}, sources)
    with open_codex(binary, home, env) as codex:
        version, hooks, _ = codex.snapshot()
        wanted = still_wanted(hooks, planned)
        if set(wanted) != set(planned):  # all planned keys or none: a partial copy would read as done
            return "busy"
        before_commit(home)
        recheck(env, home, wanted, sources)
        # Codex judges the target once more right before the write: a bundle that changed back to
        # one the target already trusts leaves config.toml (and expectedVersion) unchanged.
        if still_wanted(codex.hooks(), wanted) != wanted:
            return "busy"
        try:
            codex.write(version, wanted)
        except CodexNoAnswer:
            # Sent, but no answer: Codex may have committed it. Not retried; the next sync re-judges.
            return "write-unknown"
        try:
            after = codex.hooks()
        except Exception:  # the write already happened; only its confirmation is missing
            return "written-unconfirmed"
    if not all(after.get(key) == ("trusted", planned[key][1]) for key in wanted):
        return "written-untrusted"
    # The post-write view is the newest: a hook it shows unapproved still needs the user.
    leftover = any(status not in APPROVED for key, (status, _) in after.items() if key not in wanted)
    return "updated-needs-approval" if leftover else "updated"


def run_sync(env, from_hook):
    report = {"status": "disabled", "writes": 0, "conflicts": 0, "homes": []}
    if read_consent(env) is None:
        return report
    try:
        lock = Lock(env, blocking=not from_hook).__enter__()
    except BlockingIOError:
        if not from_hook:
            raise  # main() reports it and exits 1
        report["status"] = "busy"
        return report
    try:
        consent = read_consent(env)
        if consent is None:
            return report
        if consent.get("invalid"):
            report["status"] = "consent-invalid"
            return record_last(env, report)
        results = {}
        try:
            sync_homes(env, consent["homes"], report, results)
        except (SystemExit, KeyboardInterrupt):
            # Terminated mid-run: a write may already be committed, so the record must not keep
            # claiming the previous run's result.
            report["status"] = "interrupted"
            report["homes"] = [{"home": h, "result": results.get(h, "interrupted")} for h in consent["homes"]]
            record_last(env, report)
            raise
        report["homes"] = [{"home": h, "result": results[h]} for h in consent["homes"]]
        return record_last(env, report)
    finally:
        lock.__exit__(None, None, None)


def sync_homes(env, homes, report, results):
    """Plan and write for the consented ``homes``; fills ``results`` per home and the report counts."""
    files = {}
    for home in homes:
        try:
            files[home] = file_values(home)
        except Skip as reason:
            results[home] = f"skipped:{reason}"
        except Exception:
            results[home] = "skipped:error"
    if len({json.dumps(sorted(v.items())) for v in files.values()}) <= 1:
        # Every usable home holds the same entries: nothing can be copied, so no Codex starts.
        # This makes no claim about trust; `status` asks Codex for that.
        results.update({home: "unchanged" for home in files})
        skipped = any(r.startswith("skipped:") for r in results.values())
        report["status"] = "incomplete" if skipped else "no-difference"
        return
    binary = find_codex(env)
    views = {}
    for home in files:
        if not binary:
            results[home] = "skipped:codex-unavailable"
            continue
        try:
            with open_codex(binary, home, env) as codex:
                _, hooks, values = codex.snapshot()
            views[home] = {"hooks": hooks, "values": values}
        except Skip as reason:
            results[home] = f"skipped:{reason}"
        except CodexError as reason:
            results[home] = f"skipped:codex-{reason}"
        except Exception:
            results[home] = "skipped:error"
    changes, sources, conflicts, _ = plan_copies(views)
    report["conflicts"] = len(conflicts)
    # Hooks Codex does not approve and no copy covers: only the user's own approval can fix them.
    unapproved = {home for home, view in views.items()
                  if any(status not in APPROVED and key not in changes.get(home, {})
                         for key, (status, _) in view["hooks"].items())}
    for home, view in views.items():
        wanted = changes.get(home)
        if not wanted:
            if home in unapproved:
                results[home] = "needs-approval"
            else:
                results[home] = "unchanged" if view["hooks"] else "no-plugin"
            continue
        results[home] = "interrupted"  # replaced below unless the run is terminated inside the write
        try:
            outcome = write_home(binary, env, home, wanted, sources[home])
        except Skip as reason:
            outcome = f"skipped:{reason}"
        except CodexError as reason:
            outcome = "busy" if str(reason) in ("configVersionConflict", "changed") else f"skipped:codex-{reason}"
        except Exception:
            outcome = "skipped:error"
        results[home] = outcome
        if outcome in ("updated", "updated-needs-approval", "written-untrusted", "written-unconfirmed"):
            report["writes"] += 1
    # Anything short of a confirmed copy in every planned home outranks the writes made.
    unresolved = any(r not in ("updated", "updated-needs-approval") for h, r in results.items() if h in changes)
    if conflicts or unresolved or any(r == "busy" or r.startswith("skipped:") for r in results.values()):
        report["status"] = "incomplete"
    elif any(r in ("needs-approval", "updated-needs-approval") for r in results.values()):
        report["status"] = "needs-approval"
    elif report["writes"]:
        report["status"] = "synced"
    else:
        report["status"] = "in-sync"


def record_last(env, report):
    """Keep the result (counts and reasons, no hashes) for ``status``; returns the report."""
    try:
        write_private(paths(env)["last"], json.dumps(dict(report, time=int(time.time())), indent=2) + "\n")
    except OSError:
        pass
    return report


def summarize(hooks):
    if not hooks:
        return "no-plugin"
    statuses = {status for status, _ in hooks.values()}
    if statuses <= set(APPROVED):
        return "in-sync"
    if "trusted" not in statuses and "modified" not in statuses:
        return "no-approval"
    return "stale"


def run_status(env, homes):
    consent = read_consent(env)
    covered = set(consent.get("homes", [])) if consent else set()
    targets = unique_real(homes) if homes else unique_real(discover(env))
    for home in covered:
        if home not in targets:
            targets.append(home)
    binary = find_codex(env)
    explicit = set(unique_real(homes or []))
    rows = []
    for home in targets:
        try:
            file_values(home, check_owner=False)
            if home not in covered and home not in explicit:
                # Discovered but never listed: no Codex starts there unless named with --home (A2).
                state = "not-inspected"
            elif not binary:
                state = "unknown:codex-unavailable"
            else:
                with open_codex(binary, home, env) as codex:
                    state = summarize(codex.hooks())
        except Skip as reason:
            state = f"error:{reason}"
        except CodexError as reason:
            state = f"error:codex-{reason}"
        except Exception:
            state = "error:unreadable"
        rows.append({"home": home, "covered": home in covered, "state": state})
    try:
        last = json.loads(paths(env)["last"].read_text())
    except (OSError, ValueError):
        last = None
    return {"consent": bool(consent) and not consent.get("invalid"), "consent_invalid": bool(consent and consent.get("invalid")),
            "homes": rows, "last_sync": last}


def print_status(data):
    if data["consent_invalid"]:
        print("consent: invalid (run enable again or disable)")
    else:
        print("consent: " + ("enabled" if data["consent"] else "disabled"))
    for row in data["homes"]:
        print(f"  {row['state']:<14} {'covered' if row['covered'] else 'not covered':<12} {row['home']}")
    last = data["last_sync"]
    if last:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(last.get("time", 0)))
        print(f"last sync: {last.get('status')} at {stamp}, {last.get('writes', 0)} written, "
              f"{last.get('conflicts', 0)} conflicting keys")
    else:
        print("last sync: none")


def main(argv=None, env=None):
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(prog="codex-hook-trust-sync", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    status = sub.add_parser("status", help="show consent and per-home trust state as Codex reports it")
    status.add_argument("--home", action="append", help="Codex home to inspect (repeatable)")
    status.add_argument("--json", action="store_true")
    enable = sub.add_parser("enable", help="consent to copying approvals between the listed homes")
    enable.add_argument("--home", action="append", help="Codex home to cover (repeatable; default: discovered)")
    enable.add_argument("--yes", action="store_true", help="confirm the listed homes")
    sub.add_parser("disable", help="withdraw consent; existing approvals stay")
    sync = sub.add_parser("sync", help="copy current approvals between consented homes")
    sync.add_argument("--json", action="store_true")
    sync.add_argument("--from-hook", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.command == "sync" and args.from_hook:
        try:
            if tomllib is not None:
                run_sync(env, from_hook=True)
        except Exception:
            pass
        return 0
    if tomllib is None:
        print("codex-hook-trust-sync needs Python 3.11 or newer", file=sys.stderr)
        return 1
    if args.command == "status":
        data = run_status(env, args.home)
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print_status(data)
        return 0
    if args.command == "enable":
        homes = unique_real(args.home or discover(env))
        missing = [h for h in homes if not os.path.isdir(h)]
        if missing:
            print("not a directory: " + ", ".join(missing), file=sys.stderr)
            return 2
        print("Codex homes covered:")
        for home in homes:
            print(f"  {home}")
        if not args.yes:
            print("An approval Codex reports as valid in one of these homes will be copied to the others "
                  "through Codex itself. Rerun with --yes to confirm.")
            return 2
        try:
            with Lock(env, blocking=True):
                write_private(paths(env)["consent"], json.dumps(
                    {"version": VERSION, "homes": homes, "enabled_at": int(time.time())}, indent=2) + "\n")
        except BlockingIOError:
            print("another sync is running; try again", file=sys.stderr)
            return 1
        print("enabled")
        return 0
    if args.command == "disable":
        try:
            with Lock(env, blocking=True):
                paths(env)["consent"].unlink(missing_ok=True)
        except BlockingIOError:
            print("another sync is running; try again", file=sys.stderr)
            return 1
        print("disabled; existing approvals are unchanged")
        return 0
    try:
        report = run_sync(env, from_hook=False)
    except BlockingIOError:
        print("another sync is running; try again", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['status']}: {report['writes']} written, {report['conflicts']} conflicting keys")
        for row in report["homes"]:
            print(f"  {row['result']:<28} {row['home']}")
    # A caller can rely on exit 0 meaning nothing was left skipped, busy, conflicting or unconfirmed.
    return 1 if report["status"] in ("incomplete", "consent-invalid") else 0


def terminate(signum, frame):
    """Turn SIGTERM/SIGHUP into SystemExit so open sessions unwind and stop their app-server group
    (it runs in its own session, so nothing else would). Repeats are ignored while cleanup runs."""
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, signal.SIG_IGN)
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    for _sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(_sig, terminate)
    if "--from-hook" in sys.argv[1:]:
        try:
            os.setsid()
        except OSError:
            pass
    sys.exit(main())
