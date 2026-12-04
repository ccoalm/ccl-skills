#!/usr/bin/env python3
"""Opt-in copy of ccl-skills Codex hook approvals between Codex homes.

Codex stores the user's hook approval per Codex home (``$CODEX_HOME/config.toml``,
``[hooks.state."<plugin>@<market>:<file>:<event>:<group>:<handler>"]``) and
invalidates it whenever the installed plugin bundle changes. Homes that share one
plugin directory therefore ask again in every home after every update. With the
user's explicit consent this script copies an approval that already matches the
current bundle into the other listed homes. It never approves a bundle nobody
approved, never touches homes outside the consent list, and only edits the two
trust fields of ccl-skills entries.

Subcommands: ``status`` (read-only), ``enable --yes``, ``disable``, ``sync``.
``sync --from-hook`` is the session-start path: non-blocking, silent, exit 0.
"""
import argparse
import copy
import ctypes
import ctypes.util
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

VERSION = 1
PLUGIN = "ccl-skills"
MARKETS = ("ccl-skills", "ccl-skills-npm")
FIELDS = ("trusted_hash", "trusted_content_hash")
CONFIG = "config.toml"
TEMP_PREFIX = ".ccl-hook-trust-sync."
DISPLACED_PREFIX = CONFIG + ".ccl-hook-trust-sync-displaced."
LOCK_WAIT_SECONDS = 10
EXCLUDED_NAMES = ("__pycache__", ".venv")
EXCLUDED_SUFFIXES = (".pyc", ".egg-info")
HEADER = re.compile(r'^\[\s*hooks\s*\.\s*state\s*\.\s*"([^"\\]*)"\s*\]\s*(?:#.*)?$')
TABLE_START = re.compile(r"^\s*\[")
FIELD_LINE = re.compile(r'^(\s*)(trusted_hash|trusted_content_hash)(\s*=\s*)"([^"\\]*)"(\s*(?:#.*)?)$')


class Skip(Exception):
    """A home is skipped with a short reason."""


# Test seams: called right before a home is written and right before the swap.
def before_write(home):
    pass


def before_swap(path):
    pass


def paths(env):
    home = env.get("HOME") or os.path.expanduser("~")
    config = Path(env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"))
    state = Path(env.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state"))
    return {
        "consent": config / "ccl-skills" / "codex-hook-trust-sync.json",
        "lock": state / "ccl-skills" / "codex-hook-trust-sync.lock",
        "last": state / "ccl-skills" / "codex-hook-trust-sync.json",
    }


def fingerprint(root):
    """Port of Codex plugin_fingerprint.rs (verified against Codex 0.174.0)."""
    digest = hashlib.sha256(b"codex-plugin-bundle-v1")
    pending = [root]
    while pending:
        path = pending.pop()
        rel = os.path.relpath(path, root) if path != root else ""
        base = os.path.basename(rel)
        if base in EXCLUDED_NAMES or base.endswith(EXCLUDED_SUFFIXES):
            continue
        name = os.fsencode(rel)
        digest.update(struct.pack("<Q", len(name)))
        digest.update(name)
        info = os.lstat(path)
        if stat.S_ISDIR(info.st_mode):
            digest.update(b"directory")
            entries = sorted(os.listdir(path), key=os.fsencode)
            pending.extend(os.path.join(path, entry) for entry in reversed(entries))
        elif stat.S_ISREG(info.st_mode):
            digest.update(b"file")
            digest.update(struct.pack("<Q", info.st_size))
            with open(path, "rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
        else:
            raise ValueError("unsupported entry in plugin bundle")
    return "sha256:" + digest.hexdigest()


def discover(env):
    home = env.get("HOME") or os.path.expanduser("~")
    default = env.get("CODEX_HOME") or os.path.join(home, ".codex")
    found = [default] if os.path.isdir(default) else []
    accounts = Path(home) / ".config" / "orca" / "codex-accounts"
    if accounts.is_dir():
        for account in sorted(accounts.iterdir()):
            if (account / "home" / "config.toml").is_file():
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
            raise OSError(errno.EIO, "short write")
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


def plugin_dir(home, market):
    """Real path of the single installed bundle, None when not installed."""
    parent = os.path.join(home, "plugins", "cache", market, PLUGIN)
    if not os.path.isdir(parent):
        return None
    entries = [e for e in os.listdir(parent) if not e.startswith(".") and os.path.isdir(os.path.join(parent, e))]
    if len(entries) != 1:
        raise Skip("plugin-ambiguous")
    return os.path.realpath(os.path.join(parent, entries[0]))


def entries_for(parsed, market):
    prefix = f"{PLUGIN}@{market}:"
    state = parsed.get("hooks", {}).get("state", {}) if isinstance(parsed.get("hooks"), dict) else {}
    result = {}
    if not isinstance(state, dict):
        return result
    for key, value in state.items():
        if key.startswith(prefix) and isinstance(value, dict):
            result[key] = tuple(value.get(f) if isinstance(value.get(f), str) else None for f in FIELDS)
    return result


def load_home(home, check_owner=True):
    """Read one home. Raises Skip with the reason when it cannot be used."""
    if not os.path.isdir(home):
        raise Skip("home-missing")
    if os.path.realpath(home) != home:
        raise Skip("home-moved")
    home_info = os.stat(home)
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
            raw = handle.read()
        text = raw.decode("utf-8")
        parsed = tomllib.loads(text)
    except (OSError, UnicodeDecodeError):
        raise Skip("unreadable")
    except tomllib.TOMLDecodeError:
        raise Skip("unparsable")
    plugins, entries = {}, {}
    for market in MARKETS:
        directory = plugin_dir(home, market)
        if directory is not None:
            plugins[market] = directory
            entries[market] = entries_for(parsed, market)
    return {"home": home, "ident": (home_info.st_dev, home_info.st_ino), "config": config, "raw": raw,
            "text": text, "parsed": parsed, "mode": stat.S_IMODE(info.st_mode), "plugins": plugins,
            "entries": entries}


def edit_config(text, parsed, changes):
    """Return ``text`` with only the trust fields of ``changes`` replaced or added.

    ``changes`` maps key -> (trusted_hash, trusted_content_hash). The line scan
    only understands the Codex-native shape; any other shape (inline table,
    dotted keys, literal or multiline strings, header text inside a string)
    yields a result that fails the re-parse check below, which raises Skip
    ("unsupported-shape") so nothing is written.
    """
    lines = text.splitlines(keepends=True)
    headers = {}
    for index, line in enumerate(lines):
        match = HEADER.match(line.rstrip("\r\n"))
        if match and match.group(1) in changes:
            headers[match.group(1)] = index
    inserts, appended = {}, []
    for key, values in changes.items():
        if key not in headers:
            appended.append(key)
            continue
        start = headers[key] + 1
        end = start
        while end < len(lines) and not TABLE_START.match(lines[end]):
            end += 1
        seen = set()
        for index in range(start, end):
            body = lines[index].rstrip("\r\n")
            match = FIELD_LINE.match(body)
            if match:
                field = match.group(2)
                if field in seen:
                    raise Skip("unsupported-shape")
                seen.add(field)
                ending = lines[index][len(body):]
                value = values[FIELDS.index(field)]
                lines[index] = f'{match.group(1)}{field}{match.group(3)}"{value}"{match.group(5)}{ending}'
        missing = [f for f in FIELDS if f not in seen]
        if missing:
            ending = "\r\n" if lines[headers[key]].endswith("\r\n") else "\n"
            inserts[headers[key]] = "".join(f'{f} = "{values[FIELDS.index(f)]}"{ending}' for f in missing)
    for index in sorted(inserts, reverse=True):
        lines.insert(index + 1, inserts[index])
    result = "".join(lines)
    if appended:
        blocks = "\n".join(
            f'[hooks.state."{key}"]\n' + "".join(f'{f} = "{changes[key][i]}"\n' for i, f in enumerate(FIELDS))
            for key in appended)
        if not result:
            result = blocks
        elif result.endswith("\n"):
            result += "\n" + blocks
        else:
            result += "\n\n" + blocks.rstrip("\n")
    expected = copy.deepcopy(parsed)
    target = expected.setdefault("hooks", {}).setdefault("state", {})
    for key, values in changes.items():
        target.setdefault(key, {}).update(zip(FIELDS, values))
    try:
        if tomllib.loads(result) != expected:
            raise Skip("unsupported-shape")
    except tomllib.TOMLDecodeError:
        raise Skip("unsupported-shape")
    return result


_libc = None


def exchange(dirfd, source, target):
    """Atomically swap two names inside ``dirfd``. Returns False when the platform cannot."""
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(ctypes.util.find_library("c") or None, use_errno=True)
    if sys.platform.startswith("linux"):
        call = getattr(_libc, "renameat2", None)  # flag 2 = RENAME_EXCHANGE
    elif sys.platform == "darwin":
        call = getattr(_libc, "renameatx_np", None)  # flag 2 = RENAME_SWAP
    else:
        return False
    if call is None:
        return False
    if call(dirfd, os.fsencode(source), dirfd, os.fsencode(target), 2) == 0:
        return True
    code = ctypes.get_errno()
    if code in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP):
        return False
    raise OSError(code, os.strerror(code), target)


def read_bytes(dirfd, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dirfd)
    with open(fd, "rb") as handle:
        return handle.read()


def open_home(home, ident):
    """Directory fd of ``home``, only if it is still the directory read earlier."""
    try:
        fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        raise Skip("home-moved")
    info = os.fstat(fd)
    if (info.st_dev, info.st_ino) != ident:
        os.close(fd)
        raise Skip("home-moved")
    return fd


def keep_displaced(dirfd, temp):
    """Keep a file that may be another writer's only copy. Returns the name kept."""
    name = f"{DISPLACED_PREFIX}{os.getpid()}.{time.monotonic_ns()}"
    try:
        os.rename(temp, name, src_dir_fd=dirfd, dst_dir_fd=dirfd)
        return name
    except OSError:
        return temp


def replace_config(home, ident, old, new, mode):
    """Replace ``home``/config.toml (read as ``old``) with ``new``.

    Returns (result, kept): result is updated, busy or skipped:write-error;
    kept names a file left next to the config that may hold another writer's
    data, or None. Every step goes through one directory fd checked against the
    identity recorded when the home was read, so a home moved or replaced by a
    link in between is never written.
    """
    dirfd = open_home(home, ident)
    try:
        return _replace_in(dirfd, os.path.join(home, CONFIG), old, new, mode)
    finally:
        os.close(dirfd)


def _unlink(dirfd, name):
    try:
        os.unlink(name, dir_fd=dirfd)
    except FileNotFoundError:
        pass


def _replace_in(dirfd, config_path, old, new, mode):
    temp = f"{TEMP_PREFIX}{os.getpid()}.{time.monotonic_ns()}.tmp"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dirfd)
    try:
        try:
            write_all(fd, new)
            os.fchmod(fd, mode)
            os.fsync(fd)
        finally:
            os.close(fd)
        before_swap(config_path)
        if not stat.S_ISREG(os.stat(CONFIG, dir_fd=dirfd, follow_symlinks=False).st_mode):
            raise Skip("config-not-regular")
        swapped = exchange(dirfd, temp, CONFIG)
    except BaseException:
        _unlink(dirfd, temp)  # nothing was swapped: temp still holds only our candidate
        raise
    if not swapped:
        try:
            if read_bytes(dirfd, CONFIG) != old:
                return "busy", None
            os.replace(temp, CONFIG, src_dir_fd=dirfd, dst_dir_fd=dirfd)
            return "updated", None
        finally:
            _unlink(dirfd, temp)
    # From here temp holds whatever the config held at the swap. It is deleted
    # only once proven to be the snapshot we read or our own candidate; on any
    # other outcome, including an error, it is kept.
    disposable = False
    try:
        if read_bytes(dirfd, temp) == old:
            disposable = True
            result = "updated"
        else:
            # Another writer landed between our read and the exchange: give its
            # file back if the target still holds ours. A writer landing between
            # this check and the swap-back leaves its file in temp, which is kept.
            result = "busy"
            if read_bytes(dirfd, CONFIG) == new and exchange(dirfd, temp, CONFIG):
                disposable = read_bytes(dirfd, temp) == new
    except Exception:
        result = "skipped:write-error"
    if disposable:
        _unlink(dirfd, temp)
        return result, None
    return result, keep_displaced(dirfd, temp)


def plan_changes(loaded, conflicts_out, errors_out):
    """Compute per-home changes. Returns {home: {key: values}} and source flag.

    Homes whose bundle cannot be fingerprinted land in ``errors_out``.
    """
    changes, any_source = {}, False
    groups = {}
    for state in loaded:
        for market, directory in state["plugins"].items():
            groups.setdefault((market, directory), []).append(state)
    for (market, directory), members in groups.items():
        entries = [m["entries"][market] for m in members]
        if all(e == entries[0] for e in entries):
            continue
        try:
            current = fingerprint(directory)
        except (OSError, ValueError):
            for member in members:
                errors_out[member["home"]] = "skipped:fingerprint-error"
            continue
        candidates = {}
        for entry in entries:
            for key, (declared, content) in entry.items():
                if content == current and declared:
                    candidates.setdefault(key, set()).add(declared)
        for key, values in candidates.items():
            if len(values) > 1:
                conflicts_out.append(key)
                continue
            any_source = True
            declared = next(iter(values))
            for member, entry in zip(members, entries):
                if entry.get(key, (None, None))[1] != current:
                    changes.setdefault(member["home"], {})[key] = (declared, current)
    return changes, any_source


def run_sync(env, from_hook):
    report = {"status": "disabled", "writes": 0, "conflicts": 0, "homes": []}
    if read_consent(env) is None:
        return report
    try:
        lock = Lock(env, blocking=not from_hook).__enter__()
    except BlockingIOError:
        report["status"] = "busy"
        return report
    try:
        consent = read_consent(env)
        if consent is None:
            return report
        if consent.get("invalid"):
            report["status"] = "consent-invalid"
            return report
        results, kept, loaded = {}, {}, []
        for home in consent["homes"]:
            try:
                loaded.append(load_home(home))
            except Skip as reason:
                results[home] = f"skipped:{reason}"
            except Exception:
                results[home] = "skipped:error"
        conflicts, errors = [], {}
        changes, any_source = plan_changes(loaded, conflicts, errors)
        report["conflicts"] = len(conflicts)
        for state in loaded:
            home = state["home"]
            if home in errors:
                results[home] = errors[home]
                changes.pop(home, None)
                continue
            wanted = changes.get(home)
            if not wanted:
                results[home] = "unchanged" if state["plugins"] else "no-plugin"
                continue
            try:
                new = edit_config(state["text"], state["parsed"], wanted).encode("utf-8")
                before_write(home)
                current = read_consent(env)
                if not current or current.get("invalid") or home not in current["homes"]:
                    raise Skip("consent-withdrawn")
                outcome, kept_name = replace_config(home, state["ident"], state["raw"], new, state["mode"])
                if kept_name:
                    kept[home] = os.path.join(home, kept_name)
            except Skip as reason:
                outcome = f"skipped:{reason}"
            except OSError:
                outcome = "skipped:write-error"
            except Exception:
                outcome = "skipped:error"
            results[home] = outcome
            if outcome == "updated":
                report["writes"] += 1
        report["homes"] = [dict({"home": h, "result": results[h]}, **({"kept": kept[h]} if h in kept else {}))
                           for h in consent["homes"]]
        if report["writes"]:
            report["status"] = "synced"
        elif changes:
            report["status"] = "incomplete"
        elif not any_source:
            report["status"] = "nothing-to-copy"
        else:
            report["status"] = "in-sync"
        record = dict(report, time=int(time.time()))
        try:
            write_private(paths(env)["last"], json.dumps(record, indent=2) + "\n")
        except OSError:
            pass
        return report
    finally:
        lock.__exit__(None, None, None)


def home_status(state, fingerprints):
    if not state["plugins"]:
        return "no-plugin"
    entries = [e for e in state["entries"].values() if e]
    if not entries:
        return "no-approval"
    for market, entry in state["entries"].items():
        current = fingerprints[state["plugins"][market]]
        if entry and not all(content == current for _, content in entry.values()):
            return "stale"
    return "in-sync"


def run_status(env, homes):
    consent = read_consent(env)
    covered = set(consent.get("homes", [])) if consent else set()
    targets = unique_real(homes) if homes else unique_real(discover(env))
    for home in covered:
        if home not in targets:
            targets.append(home)
    fingerprints, rows = {}, []
    loaded = {}
    for home in targets:
        try:
            loaded[home] = load_home(home, check_owner=False)
        except Skip as reason:
            rows.append({"home": home, "covered": home in covered, "state": f"error:{reason}"})
        except Exception:
            rows.append({"home": home, "covered": home in covered, "state": "error:unreadable"})
    for home, state in loaded.items():
        try:
            for directory in state["plugins"].values():
                if directory not in fingerprints:
                    fingerprints[directory] = fingerprint(directory)
            value = home_status(state, fingerprints)
        except (OSError, ValueError):
            value = "error:fingerprint"
        rows.append({"home": home, "covered": home in covered, "state": value})
    order = {home: index for index, home in enumerate(targets)}
    rows.sort(key=lambda row: order[row["home"]])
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
    status = sub.add_parser("status", help="show consent and per-home trust state (read-only)")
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
            print("Approvals already given in one of these homes will be copied to the others "
                  "when the installed ccl-skills bundle matches. Rerun with --yes to confirm.")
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
    return 0


if __name__ == "__main__":
    if "--from-hook" in sys.argv[1:]:
        try:
            os.setsid()
        except OSError:
            pass
    sys.exit(main())
