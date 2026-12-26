#!/usr/bin/env python3
"""Resolve one verified Git release and dispatch independent host installers."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/ccoalm/ccl-skills.git"
SOURCES = {URL, "git@github.com:ccoalm/ccl-skills.git", "ssh://git@github.com/ccoalm/ccl-skills.git"}
MARKETS = {"claude": ".claude-plugin/marketplace.json", "codex": ".agents/plugins/marketplace.json"}
PLUGIN = "ccl-skills@ccl-skills"
SHA = re.compile("[0-9a-f]{40}")
VERSION = re.compile(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", re.ASCII)


class Refusal(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Refusal(message)


def safe_path(path):
    require(path.is_absolute() and path.resolve() == path and not path.is_symlink(),
            "unsafe path or symlink; inspect the installation")
    if path.exists():
        require(path.is_dir() or (path.is_file() and path.stat().st_nlink == 1), "unsafe file or hard link")
    return path


def document(path):
    safe_path(path)
    require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "missing or oversized metadata")
    return json.loads(path.read_text(encoding="utf-8"))


def run(args, cwd, *, capture=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, timeout=180, stdin=subprocess.DEVNULL, text=True,
                            stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.PIPE if capture else None)
    if result.returncode:
        raise Refusal(f"{args[0]} {args[1]} failed (exit {result.returncode}); check source and retry")
    return result.stdout


def git(path, *args):
    # Release resolution must not inherit Git URL rewrites. Host CLIs still
    # need their own transport and proxy configuration for existing remotes.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="https",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.followRedirects",
               GIT_CONFIG_VALUE_0="false")
    return run(["git", "-c", "core.fsmonitor=false", "--no-optional-locks", *args], path, env=env).strip()


def catalog(root, host):
    data = document(root / MARKETS[host])
    require(data["name"] == "ccl-skills" and len(data["plugins"]) == 1
            and data["plugins"][0]["name"] == "ccl-skills", "unexpected marketplace identity")
    source = data["plugins"][0]["source"]
    require(source.get("source") == "url" and source.get("url") == URL, "unexpected plugin source")
    return data


def activated(root):
    states = []
    for host in MARKETS:
        source = catalog(root, host)["plugins"][0]["source"]
        require(set(source) == {"source", "url"} or
                (set(source) == {"source", "url", "ref"} and source["ref"] == "stable"),
                "unknown or pinned plugin source; inspect both marketplaces")
        states.append(source.get("ref") == "stable")
    require(states[0] == states[1], "incomplete activation; inspect both marketplace refs")
    return states[0]


def prepare():
    if activated(ROOT):
        return
    changes = {}
    for host, name in MARKETS.items():
        data = catalog(ROOT, host)
        data["plugins"][0]["source"]["ref"] = "stable"
        changes[ROOT / name] = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    for path, contents in changes.items():
        path.write_text(contents, encoding="utf-8")
    print("Prepared both plugin sources locally. Review the changes before publishing.")


def checkout(root, branch="stable"):
    # Fetch into a private repository, never through the user's origin or URL rewrites.
    root.mkdir()
    git(root, "init", "-q")
    require(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_./-]{0,254}", branch), "invalid branch name")
    ref = f"refs/heads/{branch}"
    git(root, "check-ref-format", ref)
    print(f"Fetching official Git branch {branch}", flush=True)
    git(root, "fetch", "-q", "--no-tags", "--depth=1", URL, ref)
    sha = git(root, "rev-parse", "--verify", "FETCH_HEAD^{commit}")
    require(SHA.fullmatch(sha), "invalid branch commit")
    if branch == "stable":
        verify_release(root, sha)
    git(root, "checkout", "-q", "--detach", sha)
    require(not git(root, "status", "--porcelain"), "release checkout is not clean")
    print(f"Git {branch} {sha}", flush=True)
    return sha


def verify_release(root, sha):
    metadata = json.loads(git(root, "show", f"{sha}:packages/ccl-skills-npm/package.json"))
    version = metadata["version"]
    require(metadata["name"] == "@ccoalm/ccl-skills" and VERSION.fullmatch(version),
            "invalid stable package identity")
    # Releases up to 0.28.0 have only the second name.
    tags = [f"refs/tags/v{version}", f"refs/tags/ccl-skills-v{version}"]
    refs = git(root, "ls-remote", "--exit-code", URL, *tags, *(tag + "^{}" for tag in tags))
    commits = {name: oid for oid, name in (line.split("\t") for line in refs.splitlines())}
    require(sha in (commits.get(tag + "^{}", commits.get(tag)) for tag in tags),
            "stable does not match the release tag; retry after publication")
    print(f"Verified stable v{version}", flush=True)


@contextmanager
def locked(path):
    safe_path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with path.open("x") as handle:
            handle.write(str(os.getpid()))
    except FileExistsError:
        raise Refusal("another update or interrupted operation holds the lock; inspect it before retrying")
    try:
        yield
    finally:
        path.unlink()


def fingerprint(path):
    """Hash a file or the full content and names of a directory, including personal additions."""
    safe_path(path)
    if not path.exists():
        return None
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps([(item.name, fingerprint(item)) for item in sorted(path.iterdir())]).encode()).hexdigest()


def legacy_files(commit):
    # Earlier Git receipts contain the checkout commit but no file hashes. Read
    # committed object IDs only; never execute an installer named by a receipt.
    require(isinstance(commit, str) and SHA.fullmatch(commit), "unknown legacy commit")
    listing = git(ROOT, "ls-tree", "-rz", "--full-tree", commit, "--", "skills", "packages/opencode-plugin",
                  "agent-context", "hooks", "scripts/owner-dispatch")
    return {name: metadata.split()[2] for record in listing.split("\0") if record
            for metadata, name in [record.split("\t", 1)] if metadata.startswith(("100644 ", "100755 "))}


def matches_legacy(home, entry, files):
    path = home / entry
    seen = False
    for item in ([path] if path.is_file() else path.rglob("*")):
        if item.is_dir():
            continue
        name = item.relative_to(home).as_posix()
        if name.startswith(".agents/skills/"):
            source = name.removeprefix(".agents/")
        else:
            name = name.removeprefix(".config/opencode/")
            if name.startswith("skills/"):
                source = name
            elif name.startswith("commands/"):
                source = "packages/opencode-plugin/" + name
            elif name.startswith("ccl-skills/runtime/"):
                source = name.removeprefix("ccl-skills/runtime/")
            else:
                source = {"plugins/ccl-skills.ts": "packages/opencode-plugin/ccl-skills.ts",
                          "ccl-skills/bootstrap.md": "agent-context/session-start.md",
                          "ccl-skills/session-policy.md": "agent-context/session-policy.md"}.get(name)
        data = item.read_bytes()
        oid = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if files.get(source) != oid:
            return False
        seen = True
    return seen


def open_code(root, home, stage, sync_agents, only_agents=False):
    # Stage with the release's own installer. Never give its directory replacement
    # or backup rotation code access to personal skills.
    base = home / ".config/opencode"
    require(not safe_path(base / "ccl-skills-npm").exists(), "npm installation found; use make update-npm")
    mode = ["--only-agent"] if only_agents else ([] if sync_agents else ["--no-agent"])
    run(["bash", "scripts/install-opencode.sh", *mode], root, env={**os.environ, "HOME": str(stage)})
    receipt = Path(".config/opencode/ccl-skills/install-manifest.json")
    if only_agents:
        receipt = Path(".agents/ccl-skills-install.json")
        (stage / receipt).write_text(json.dumps({"installer": "scripts/install-opencode.sh"}))
    candidate = document(stage / receipt)
    destination = safe_path(home / receipt)
    old = document(destination) if destination.exists() else {}
    if destination.exists():
        require(old.get("installer") == "scripts/install-opencode.sh", "unknown OpenCode receipt")
    previous = old.get("git_inventory", {})
    require(isinstance(previous, dict), "invalid OpenCode inventory")
    entries = []
    for folder in (".config/opencode/skills", ".agents/skills", ".config/opencode/plugins",
                   ".config/opencode/commands", ".config/opencode/ccl-skills"):
        entries.extend(p.relative_to(stage) for p in (stage / folder).glob("*") if p != stage / receipt)
    require(entries, "empty OpenCode installation")
    if not only_agents:
        require(candidate["installer"] == "scripts/install-opencode.sh" and candidate["install_mode"] == "global"
                and candidate["source_commit"] == git(root, "rev-parse", "HEAD"),
                "unexpected staged OpenCode receipt")
    inventory = {}
    changed = []
    legacy = None
    old_commit = old.get("source_commit")
    legacy_agent = old.get("legacy_agent_commit", old_commit if "git_inventory" not in old else None)
    for entry in entries:
        expected = fingerprint(stage / entry)
        existing = fingerprint(home / entry)
        inventory[str(entry)] = expected
        if existing is not None:
            known = previous.get(str(entry))
            fallback = legacy_agent if str(entry).startswith(".agents/skills/") else (
                old_commit if "git_inventory" not in old else None)
            if known is None and fallback and old.get("install_mode") == "global":
                if legacy is None:
                    legacy = legacy_files(fallback)
                if matches_legacy(home, entry, legacy):
                    known = existing
            require(known == existing, "modified or unowned OpenCode files; back up conflicts and migrate explicitly")
        if expected != existing:
            changed.append(entry)
    # Enumerate real direct children, never write through a path supplied by a receipt.
    retired = []
    folders = [] if only_agents else [base / "skills", base / "commands"]
    if sync_agents:
        folders.append(home / ".agents/skills")
    for folder in folders:
        command = folder.name == "commands"
        kind = "command" if command else "skill"
        conflict = f"modified retired {kind}; back up before migrating"
        for child in safe_path(folder).glob("ccl-*.md" if command else "*"):
            entry = child.relative_to(home)
            if str(entry) in inventory or (not command and not re.fullmatch("[a-z0-9][a-z0-9-]*", child.name)):
                continue
            known = previous.get(str(entry))
            if not known and old_commit and "git_inventory" not in old and old.get("install_mode") == "global":
                if legacy is None:
                    legacy = legacy_files(old_commit)
                source = ("packages/opencode-plugin/commands/" + child.name if command
                          else "skills/" + child.name + "/SKILL.md")
                if source in legacy:
                    known = fingerprint(child)
                    require(matches_legacy(home, entry, legacy), conflict)
            if known:
                require((child.is_file() if command else child.is_dir()) and fingerprint(child) == known, conflict)
                retired.append(entry)
    if not sync_agents:
        if legacy_agent:
            candidate["legacy_agent_commit"] = legacy_agent
        inventory.update({k: v for k, v in previous.items() if k.startswith(".agents/skills/")})
    if not retired and not changed and previous == inventory and old.get("source_commit") == candidate.get("source_commit"):
        return "current"
    candidate["git_inventory"] = inventory
    (stage / receipt).write_text(json.dumps(candidate, indent=2) + "\n")
    # Recovery copies live outside all host scan roots.
    backup = safe_path(home / ".ccl-skills-opencode-pending")
    require(not backup.exists(), "interrupted update; inspect .ccl-skills-opencode-pending before retrying")
    backup.mkdir(mode=0o700)
    applied = []
    try:
        for entry in [*retired, *changed, receipt]:
            target, saved = home / entry, backup / entry
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                saved.parent.mkdir(parents=True, exist_ok=True)
                target.rename(saved)
            applied.append(entry)
            if entry in retired:
                continue
            shutil.move(stage / entry, target)
            if entry != receipt:
                require(fingerprint(target) == inventory[str(entry)], "copy verification failed")
        require(document(destination) == candidate, "OpenCode receipt verification failed")
    except BaseException:
        for entry in reversed(applied):
            target, saved = home / entry, backup / entry
            if target.exists():
                quarantine = stage / ".incomplete" / entry
                quarantine.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(target, quarantine)
            if saved.exists():
                saved.rename(target)
        shutil.rmtree(backup)
        raise
    if retired:
        retained = Path(tempfile.mkdtemp(prefix=".ccl-skills-retired-", dir=home))
        backup.rename(retained)
        print("Retired entries and previous files retained at", retained.name)
    else:
        shutil.rmtree(backup)
    return "updated"


def claude_auto_update(profile, source):
    settings = safe_path(profile / "settings.json")
    if not settings.exists():
        print("[claude] settings.json missing; enable native marketplace updates in Claude if desired")
        return
    original = document(settings)
    before = json.dumps(original, sort_keys=True)
    markets = original.setdefault("extraKnownMarketplaces", {})
    entry = markets.setdefault("ccl-skills", {})
    if "autoUpdate" in entry or entry.get("source", source) != source:
        return  # preserve existing preferences and explicit pins
    entry.update(source=source, autoUpdate=True)
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=profile, delete=False)
    try:
        with temp:
            json.dump(original, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
        require(json.dumps(document(settings), sort_keys=True) == before, "Claude settings changed; retry installation")
        Path(temp.name).replace(settings)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def branch_transport(root):
    # Only the native plugin command sees the disposable snapshot. Keep its
    # configured URL and marketplace intact for the next regular upgrade.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT=str(len(SOURCES)))
    for i, url in enumerate(sorted(SOURCES)):
        env[f"GIT_CONFIG_KEY_{i}"] = f"url.{root.as_uri()}.insteadOf"
        env[f"GIT_CONFIG_VALUE_{i}"] = url
    return env


def names_no_branch(profile):
    """True only if the Codex registration has nothing that registering it again would lose.

    Codex does not list the branch, so this reads the settings file of Codex.
    """
    try:
        entry = tomllib.loads((profile / "config.toml").read_text(encoding="utf-8"))["marketplaces"]["ccl-skills"]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):  # AttributeError: no tomllib
        return False
    return set(entry) <= {"source_type", "source", "last_updated", "last_revision"}


def needs_upgrade(marketplace_root, target):
    """True if the next start of Codex would upgrade the marketplace, and so install the plugin again.

    Codex notes the revision only when it upgrades a marketplace, not when it registers one.
    """
    try:
        record = json.loads((marketplace_root / ".codex-marketplace-install.json").read_text(encoding="utf-8"))
        return record.get("ref_name") == "stable" and record.get("revision") != target
    except (AttributeError, OSError, ValueError):
        return True


def switch_to_stable(prefix, home, source):
    try:  # Removing deletes the local copy, and putting it back needs the network too.
        run(["git", "ls-remote", "--exit-code", source, "refs/heads/stable"], home,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (Refusal, OSError, subprocess.TimeoutExpired):
        raise Refusal(f"cannot reach the branch stable of {source}; nothing was changed, "
                      "check the connection and retry") from None
    # Codex refuses to register a marketplace again with a branch, so remove it first. The plugin stays installed.
    try:
        run([*prefix, "marketplace", "remove", "ccl-skills"], home)
        run([*prefix, "marketplace", "add", source, "--ref", "stable"], home)
    except (Refusal, OSError, subprocess.TimeoutExpired):
        try:
            run([*prefix, "marketplace", "add", source], home)
        except (Refusal, OSError, subprocess.TimeoutExpired):
            raise Refusal("the marketplace could not be registered again; run: "
                          f"codex plugin marketplace add {source} --ref stable") from None
        raise Refusal("could not switch to the branch stable; the marketplace is registered as before, retry. "
                      "Until then, Codex may ask you to approve the hooks again") from None


def plugin(host, home, target, subscribe, installing, branch_root=None):
    codex = host == "codex"
    profile = safe_path(Path(os.environ.get("CODEX_HOME" if codex else "CLAUDE_CONFIG_DIR",
                                           home / (".codex" if codex else ".claude"))))
    prefix = ["codex", "--no-daemon", "plugin"] if codex else ["claude", "plugin"]

    def query(*args):
        return json.loads(run([*prefix, *args, "--json"], home))

    registered = {}

    def marketplace():
        result = query("marketplace", "list")
        rows = result["marketplaces"] if codex else result
        require(not any(row["name"] in ("ccl-skills-npm", "ccl-skills-split") for row in rows),
                "another CCL installation exists; use its own updater")
        matches = [row for row in rows if row["name"] == "ccl-skills"]
        if not matches:
            return None
        require(len(matches) == 1, "ambiguous marketplace registration")
        item = matches[0]
        source = item["marketplaceSource"] if codex else item
        require((source.get("sourceType") == "git" and source.get("source") in SOURCES) if codex else
                (source.get("source") == "git" and source.get("url") in SOURCES), "foreign marketplace")
        location = safe_path(Path(item["root" if codex else "installLocation"]))
        require(location.is_relative_to(profile), "marketplace outside host profile")
        data = catalog(location, host)
        origin = data["plugins"][0]["source"]
        if (source.get("ref") not in (None, "main", "stable") or "sha" in source
                or set(origin) - {"source", "ref", "url"} or origin.get("ref") not in (None, "stable")):
            return "pinned"
        registered.clear()
        if codex:
            registered.update(source=source["source"], root=location)
        else:
            registered.update(source="git", url=source["url"])
            if source.get("ref"):
                registered["ref"] = source["ref"]
        return origin.get("ref", "HEAD")

    def snapshot(ref):
        result = query("list", "--marketplace", "ccl-skills") if codex else query("list")
        rows = result["installed"] if codex else result
        matches = [item for item in rows if item.get("pluginId" if codex else "id") == PLUGIN]
        if not matches:
            return None
        require(len(matches) == 1 and matches[0].get("enabled") is True, "disabled or ambiguous plugin")
        item = matches[0]
        require(not item.get("errors"), "host reports plugin errors; inspect the plugin installation")
        version = item["version"]
        require(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", version), "invalid installed version")
        path = safe_path(profile / "plugins/cache/ccl-skills/ccl-skills" / version)
        require(path.is_dir(), "installed snapshot is missing")
        if codex:
            source = item["source"]
            require(source.get("source") == "git" and source.get("url") in SOURCES
                    and source.get("ref", "HEAD") == ref and not set(source) - {"source", "ref", "url"},
                    "plugin ref differs from marketplace or is pinned")
            require(safe_path(path / ".git").is_dir()
                    and not git(path, "status", "--porcelain", "--untracked-files=normal"),
                    "modified or unreadable snapshot; back up changes before retrying")
            return git(path, "rev-parse", "--verify", "HEAD^{commit}")
        require(item.get("scope") == "user" and item.get("installPath") == str(path),
                "unexpected Claude plugin location")
        return version

    ref = marketplace()
    if ref == "pinned":
        return "explicit pin retained"
    # Some Codex versions refresh the installed plugin as part of upgrading
    # the marketplace itself, so inspect before either mutating command.
    switch = incomplete = False
    if codex and ref is not None:
        before = snapshot(ref)
        # A registration without a branch follows main. Codex then installs the same release again after
        # every merge, and each time drops the approval of the hooks (openai/codex issue 56793).
        switch = subscribe and (installing or before is not None) and names_no_branch(profile)
        # Upgrade now, before the user approves the hooks. At its next start, Codex would do it after that.
        incomplete = subscribe and before is not None and needs_upgrade(registered["root"], target)
        if target and ref == "stable" and before == target and not switch and not incomplete:
            return f"current {target}"
    if branch_root:
        require(ref is not None, "Git marketplace missing; run make install")
    elif ref is None:
        require(installing, "Git marketplace missing; run make install")
        source = [URL] if not subscribe else ([URL, "--ref", "stable"] if codex else [URL + "#stable"])
        run([*prefix, "marketplace", "add", *source], home)
        if codex:
            try:  # The plugin may still be there from an earlier registration, with changed files.
                incomplete = snapshot(marketplace()) is not None
            except Exception as error:
                # The next start of Codex would overwrite these files if the marketplace stayed registered.
                try:
                    run([*prefix, "marketplace", "remove", "ccl-skills"], home)
                except (Refusal, OSError, subprocess.TimeoutExpired):
                    raise Refusal(f"{error}. Before you start Codex, run: codex plugin marketplace remove ccl-skills; "
                                  "otherwise it replaces the plugin files") from None
                raise
    elif switch:
        switch_to_stable(prefix, home, registered["source"])
    if not branch_root and (codex or ref is not None):
        run([*prefix, "marketplace", "upgrade" if codex else "update", "ccl-skills"], home)
    current_ref = marketplace()
    require(current_ref in ("stable", "HEAD"), "unknown refreshed plugin source")
    if target:
        require(branch_root or current_ref == "stable", "marketplace does not target stable; refresh registration and retry")
    elif current_ref == "stable":
        with tempfile.TemporaryDirectory(prefix="ccl-source-") as temp:
            target = checkout(Path(temp) / "release")
    else:
        target = git(home, "ls-remote", "--exit-code", URL, "HEAD").split("\t")[0]
    require(SHA.fullmatch(target), "invalid target commit")
    current = snapshot(current_ref)
    expected = target if codex else target[:12]
    if installing and not codex:
        claude_auto_update(profile, registered)
    note = "; Codex now follows the branch stable" if switch else ""
    if switch or incomplete:
        note += "; approve the hooks again under /hooks"
    if current == expected:
        return f"updated {target}{note}" if note else f"current {target}"
    require(installing or current is not None, "missing plugin installation; run make install")
    action = "add" if codex else ("install" if current is None else "update")
    run([*prefix, action, PLUGIN], home, env=branch_transport(branch_root) if branch_root else None)
    require(marketplace() == current_ref and snapshot(current_ref) == expected,
            "partial update: installed source or commit changed; inspect and retry")
    return f"updated {target}{note}"


def schedule(home):
    import shlex
    profile = Path(os.environ.get("CODEX_HOME", home / ".codex"))
    launchd = safe_path(profile / "ccl-skills-auto-update/state.json")
    require(not launchd.exists() or document(launchd)["enabled"] is False,
            "launchd updater already enabled; disable it before scheduling cron")
    command = shlex.join(["python3", "-I", str(Path(__file__).resolve()), "codex-cron"])
    if "CODEX_HOME" in os.environ:
        command = f"CODEX_HOME={shlex.quote(str(profile))} {command}"
    require(not re.search(r"[%\r\n]", command), "unsupported checkout path for cron")
    line = f"0 9 * * * {command} # ccl-skills-codex"
    result = subprocess.run(["crontab", "-l"], timeout=10, text=True, capture_output=True,
                            env={**os.environ, "LC_ALL": "C"})
    require(result.returncode == 0 or (result.returncode == 1 and not result.stdout and
            "no crontab for" in result.stderr.lower()), "cannot read existing crontab; leave it untouched")
    entries = result.stdout.splitlines()
    legacy = "0 9 * * * codex plugin marketplace upgrade >/dev/null 2>&1; codex plugin add " + PLUGIN + " >/dev/null 2>&1"
    found = False
    for i, entry in enumerate(entries):
        if entry == legacy or entry == line:
            require(not found, "duplicate Codex cron entries; inspect crontab")
            entries[i] = line
            found = True
        elif "codex plugin marketplace upgrade" in entry or "# ccl-skills-codex" in entry:
            raise Refusal("existing Codex cron command: remove it manually and rerun make install-codex-cron")
    if not found:
        entries.append(line)
    updated = "\n".join(entries) + "\n"
    if updated != result.stdout:
        status = subprocess.run(["crontab", "-"], input=updated, text=True, timeout=10).returncode
        if status:
            return status
    print("Installed the daily 9:00 cron job. Keep this checkout at its current path.")
    return 0


def dispatch(args, home, temp):
    action = args.action
    if action == "channel":
        print("stable" if activated(ROOT) else "checkout")
        return 0
    if action == "schedule":
        return schedule(home)
    installing = action == "install"
    local = action == "update-local"
    root, target, subscribe = ROOT, None, False
    branch = os.environ.pop("CCL_UPDATE_BRANCH", None)
    branch_root = None
    if branch is not None and action in ("update", "update-antigravity", "update-opencode", "update-opencode-no-agent"):
        root = branch_root = temp / "branch"
        target = checkout(root, branch)
        # The hosts ask for HEAD or stable. Both resolve only inside this temporary repository.
        git(root, "branch", "stable", target)
    elif action == "prepare" or (not local and activated(ROOT)):
        root = temp / "release"
        target = checkout(root)
        subscribe = activated(root)
        if action == "prepare":
            prepare()
            return 0
    else:
        print("Using current checkout for local assets (stable channel inactive or update-local selected).")
    selection = {"update-opencode": ["opencode"], "update-opencode-no-agent": ["opencode"],
                 "update-antigravity": ["agy"], "codex-cron": ["codex"]}
    hosts = selection.get(action, ["claude", "codex", "opencode", "agy"])
    if action in ("update", "update-local"):
        hosts.append("dsh")
    status = 0
    for host in hosts:
        has_cli = shutil.which(host) is not None
        if not has_cli and host != "dsh" and not (host == "opencode" and (args.with_agent_skills or action in selection)):
            print(f"[{host}] CLI unavailable; skipped")
            if host == "codex" and (args.codex_cron or action == "codex-cron"):
                status = 1
            continue
        try:
            if host in MARKETS:
                with locked(home / f".ccl-skills-{host}.lock"):
                    message = plugin(host, home, target, subscribe, installing, branch_root)
                    if host == "codex" and args.codex_cron:
                        status = schedule(home) or status
            elif host == "opencode":
                with locked(home / ".ccl-skills-opencode.lock"):
                    stage = temp / "staging"
                    stage.mkdir()
                    message = open_code(root, home, stage, args.with_agent_skills or action == "update-opencode",
                                        args.with_agent_skills and not has_cli)
            elif host == "agy":
                marker = safe_path(home / ".gemini/config/plugins/ccl-skills/.ccl-skills-install.json")
                same = target and marker.exists() and document(marker).get("source_commit") == target
                run(["bash", "scripts/install-antigravity.sh", *(["--dry-run"] if same else [])], root, capture=False)
                message = "current" if same else "updated"
            else:
                if (root / "scripts/install-dsh.sh").exists():
                    flags = ["--test-branch"] if branch_root and branch != "stable" else []
                    run(["bash", "scripts/install-dsh.sh", "update", *flags], root, capture=False)
                    message = "checked optional installation"
                else:
                    dsh_home = Path(os.environ.get("DSH_HOME", home / ".dsh"))
                    require(not (dsh_home / "ccl-skills-git/install-receipt.json").exists(),
                            "installed dsh adapter is absent from this release; retry after publication")
                    message = "not included in this release"
            print(f"[{host}] {message}")
        except (Refusal, RuntimeError, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
            reason = str(error) if isinstance(error, Refusal) else "invalid state or host failure; inspect before retrying"
            print(f"[{host}] {reason}", file=sys.stderr)
            status = 1
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("channel", "prepare", "install", "update", "update-local", "update-antigravity",
                                           "update-opencode", "update-opencode-no-agent", "schedule", "codex-cron"))
    parser.add_argument("--with-agent-skills", action="store_true")
    parser.add_argument("--codex-cron", action="store_true")
    args = parser.parse_args()
    if args.action != "install" and (args.codex_cron or args.with_agent_skills):
        parser.error("installation options require install")
    try:
        home = Path(os.environ["HOME"])
        require(home.is_absolute() and home.resolve() == home,
                "Set HOME to your absolute physical HOME directory (without symlinks) and retry")
        safe_path(home)
        require(home.is_dir(), "HOME must be an existing directory")
        for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
            os.environ.pop(name, None)
        with tempfile.TemporaryDirectory(prefix="ccl-update-") as temp:
            return dispatch(args, home, Path(temp).resolve())
    except (Refusal, RuntimeError, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
        print(str(error) if isinstance(error, Refusal) else "Cannot verify Git release metadata; inspect and retry",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
