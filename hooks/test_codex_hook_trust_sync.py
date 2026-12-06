#!/usr/bin/env python3
"""Tests for hooks/codex-hook-trust-sync.py against a fake ``codex app-server``.

The fake speaks the same JSON-RPC as Codex 0.174.0 for ``hooks/list``,
``config/read`` and ``config/batchWrite`` and judges trust the way Codex does in
shape: a hook is trusted when its entry holds the current declaration hash and the
current bundle id, modified when an entry exists but differs, untrusted when there
is no entry. The host smoke checks the same round trip against real Codex.
"""
import contextlib
import fcntl
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from unittest import mock

sys.dont_write_bytecode = True  # keep test runs from writing hooks/__pycache__ into the checkout
SCRIPT = Path(__file__).resolve().parent / "codex-hook-trust-sync.py"
spec = importlib.util.spec_from_file_location("codex_hook_trust_sync", SCRIPT)
sync_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_mod)

KEY_A = "ccl-skills@ccl-skills:hooks/hooks.json:pre_tool_use:0:0"
KEY_B = "ccl-skills@ccl-skills:hooks/hooks.json:stop:0:0"
NPM_KEY = "ccl-skills@ccl-skills-npm:hooks/hooks.json:stop:0:0"
OTHER_KEY = "other@market:hooks/hooks.json:stop:0:0"
DECL = {KEY_A: "sha256:" + "a" * 64, KEY_B: "sha256:" + "b" * 64, NPM_KEY: "sha256:" + "c" * 64,
        OTHER_KEY: "sha256:" + "d" * 64}
OLD = "sha256:" + "0" * 64

FAKE_CODEX = r'''
import hashlib, json, os, re, signal, subprocess, sys, time, tomllib
home = os.environ["CODEX_HOME"]
log = os.environ.get("FAKE_CODEX_LOG")
def note(entry):
    if log:
        with open(log, "a") as handle:
            handle.write(json.dumps(entry) + "\n")
note({"start": home, "pid": os.getpid()})
mode = os.environ.get("FAKE_CODEX_MODE", "")
if mode == "exit":
    sys.exit(3)
if mode in ("child", "stubborn-child"):
    # stubborn-child ignores SIGTERM from before exec (SIG_IGN survives exec), so only SIGKILL stops it.
    ignore = (lambda: signal.signal(signal.SIGTERM, signal.SIG_IGN)) if mode == "stubborn-child" else None
    child = subprocess.Popen(["sleep", "30"], preexec_fn=ignore)
    with open(os.environ["FAKE_CODEX_CHILD_PID"], "a") as handle:
        handle.write(f"{child.pid}\n")
config = os.path.join(home, "config.toml")
def raw():
    try:
        with open(config, "rb") as handle:
            return handle.read()
    except FileNotFoundError:
        return b""
def parsed():
    return tomllib.loads(raw().decode())
def bundle():
    found = {}
    for market in ("ccl-skills", "ccl-skills-npm", "other"):
        path = os.path.join(home, "plugins", market + ".json")
        if os.path.exists(path):
            data = json.load(open(path))
            for key, declared in data["hooks"].items():
                found[key] = (data["bundle"], declared)
    return found
def hooks_list():
    state = (parsed().get("hooks") or {}).get("state") or {}
    rows = []
    for key, (bundle_id, declared) in bundle().items():
        entry = state.get(key)
        if os.path.exists(os.path.join(home, ".fake-distrust")):
            status = "modified"
        elif not entry:
            status = "untrusted"
        elif entry.get("trusted_hash") == declared and entry.get("trusted_content_hash") == bundle_id:
            status = "trusted"
        else:
            status = "modified"
        rows.append({"key": key, "pluginId": key.split(":")[0], "trustStatus": status,
                     "currentHash": "sha256:" + hashlib.sha256((declared + bundle_id).encode()).hexdigest()})
    return {"data": [{"cwd": home, "hooks": rows, "errors": [], "warnings": []}]}
def version():
    return "sha256:" + hashlib.sha256(raw()).hexdigest()
def quote(key):
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key)
def emit(table, path, out):
    scalars = {k: v for k, v in table.items() if not isinstance(v, dict)}
    if path and (scalars or not table):
        out.append("[" + ".".join(quote(p) for p in path) + "]")
    out.extend(f"{quote(k)} = {json.dumps(v)}" for k, v in scalars.items())
    for k, v in table.items():
        if isinstance(v, dict):
            emit(v, path + [k], out)
def merge(target, value):
    for k, v in value.items():
        if isinstance(v, dict) and isinstance(target.get(k), dict):
            merge(target[k], v)
        else:
            target[k] = v
def batch_write(params):
    if params.get("expectedVersion") is not None and params["expectedVersion"] != version():
        return None, {"code": -32600, "message": "Configuration was modified since last read.",
                      "data": {"config_write_error_code": "configVersionConflict"}}
    data = parsed()
    for edit in params["edits"]:
        node = data
        for part in edit["keyPath"].split(".")[:-1]:
            node = node.setdefault(part, {})
        last = edit["keyPath"].split(".")[-1]
        if edit["mergeStrategy"] == "upsert" and isinstance(node.get(last), dict):
            merge(node[last], edit["value"])
        else:
            node[last] = edit["value"]
    out = []
    emit(data, [], out)
    temp = config + ".fake-tmp"
    with open(temp, "w") as handle:
        handle.write("\n".join(out) + "\n")
    os.chmod(temp, 0o600)
    os.replace(temp, config)
    note({"write": home, "edits": params["edits"]})
    if mode == "drop-write-ack":
        os._exit(0)  # the write is committed, the reply never arrives
    return {"status": "ok", "version": version()}, None
def answer(request):
    method, params = request.get("method"), request.get("params") or {}
    if mode == "hang" and method != "initialize":
        time.sleep(60)
    if method == "initialize":
        return {"userAgent": "fake"}, None
    if method == "hooks/list":
        return hooks_list(), None
    if method == "config/read":
        data = parsed()
        layer = {"name": {"type": "user", "file": os.environ.get("FAKE_USER_FILE") or config, "profile": None},
                 "version": version(), "config": data}
        return {"config": data, "origins": {}, "layers": [layer]}, None
    if method == "config/batchWrite":
        return batch_write(params)
    return None, {"code": -32601, "message": "unknown method"}
for line in sys.stdin:
    request = json.loads(line)
    if mode == "noread" and request.get("method") == "initialized":
        time.sleep(60)  # stop reading stdin
    if "id" not in request:
        continue
    result, error = answer(request)
    reply = {"id": request["id"]}
    reply.update({"error": error} if error else {"result": result})
    print(json.dumps(reply), flush=True)
'''


def write_fake_codex(directory):
    """Install the fake as ``<directory>/codex``; returns the directory."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "codex"
    path.write_text(f"#!{sys.executable} -I\n" + FAKE_CODEX)
    path.chmod(0o755)
    return directory


def table(key, decl, content, extra=""):
    return f'[hooks.state."{key}"]\n{extra}trusted_hash = "{decl}"\ntrusted_content_hash = "{content}"\n'


def results_by_name(output):
    return {Path(row["home"]).name: row["result"] for row in json.loads(output)["homes"]}


class TrustSyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ccl-hook-trust-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.user_home = self.root / "user"
        self.user_home.mkdir()
        self.bin = write_fake_codex(self.root / "bin")
        self.log = self.root / "codex.log"
        self.env = {
            "HOME": str(self.user_home),
            "XDG_CONFIG_HOME": str(self.root / "xdg-config"),
            "XDG_STATE_HOME": str(self.root / "xdg-state"),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "FAKE_CODEX_LOG": str(self.log),
        }

    def make_home(self, name, config, bundle="v1", markets=("ccl-skills",)):
        home = self.root / name
        (home / "plugins").mkdir(parents=True)
        for market in markets:
            keys = {"ccl-skills": (KEY_A, KEY_B), "ccl-skills-npm": (NPM_KEY,), "other": (OTHER_KEY,)}[market]
            (home / "plugins" / f"{market}.json").write_text(
                json.dumps({"bundle": f"bundle-{bundle}", "hooks": {k: DECL[k] for k in keys}}))
        (home / "config.toml").write_text(config)
        return home

    def approved(self, keys=(KEY_A, KEY_B), bundle="v1"):
        return "".join(table(k, DECL[k], f"bundle-{bundle}") for k in keys)

    def stale(self, keys=(KEY_A, KEY_B)):
        return "".join(table(k, DECL[k], OLD) for k in keys)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync_mod.main(list(argv), env=dict(self.env))
        return code, out.getvalue(), err.getvalue()

    def sync(self):
        code, out, err = self.run_cli("sync", "--json")
        report = json.loads(out)
        # A manual sync exits 1 exactly when propagation could not be completed or confirmed.
        self.assertEqual(code, 1 if report["status"] in ("incomplete", "consent-invalid") else 0, out + err)
        return report

    def enable(self, *homes):
        args = []
        for home in homes:
            args += ["--home", str(home)]
        code, out, err = self.run_cli("enable", "--yes", *args)
        self.assertEqual(code, 0, out + err)

    def state(self, home):
        return tomllib.loads((home / "config.toml").read_text())["hooks"]["state"]

    def log_entries(self, kind):
        if not self.log.exists():
            return []
        return [e for e in map(json.loads, self.log.read_text().splitlines()) if kind in e]

    # A1
    def test_without_consent_sync_starts_no_codex_and_writes_nothing(self):
        stale = self.make_home("stale", self.stale())
        self.make_home("trusted", self.approved())
        before = (stale / "config.toml").read_bytes()
        self.assertEqual(self.sync()["status"], "disabled")
        code, out, _ = self.run_cli("sync", "--from-hook")
        self.assertEqual((code, out), (0, ""))
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertEqual(self.log_entries("start"), [])
        self.assertFalse(sync_mod.paths(self.env)["last"].parent.exists())

    # A2
    def test_enable_requires_yes_and_freezes_real_paths(self):
        home = self.make_home("real", "")
        link = self.root / "link"
        link.symlink_to(home)
        code, out, _ = self.run_cli("enable", "--home", str(link))
        self.assertEqual(code, 2)
        self.assertIn(str(home), out)
        self.assertFalse(sync_mod.paths(self.env)["consent"].exists())
        self.enable(link)
        consent = json.loads(sync_mod.paths(self.env)["consent"].read_text())
        self.assertEqual(consent["homes"], [str(home)])
        self.assertEqual(os.stat(sync_mod.paths(self.env)["consent"]).st_mode & 0o777, 0o600)

    def test_disable_removes_consent_and_keeps_approvals(self):
        trusted = self.make_home("trusted", self.approved())
        self.enable(trusted)
        before = (trusted / "config.toml").read_bytes()
        code, _, _ = self.run_cli("disable")
        self.assertEqual(code, 0)
        self.assertFalse(sync_mod.paths(self.env)["consent"].exists())
        self.assertEqual((trusted / "config.toml").read_bytes(), before)

    def test_symlinked_foreign_or_moved_homes_are_skipped(self):
        trusted = self.make_home("trusted", self.approved())
        linked = self.make_home("linked", "")
        target = self.root / "elsewhere.toml"
        target.write_text(self.stale())
        (linked / "config.toml").unlink()
        (linked / "config.toml").symlink_to(target)
        moved = self.make_home("moved", self.stale())
        self.enable(trusted, linked, moved)
        moved.rename(self.root / "moved-away")
        (self.root / "moved").symlink_to(self.root / "moved-away")
        results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["linked"], "skipped:config-not-regular")
        self.assertEqual(results["moved"], "skipped:home-moved")
        self.assertEqual(target.read_text(), self.stale())
        with mock.patch.object(sync_mod.os, "getuid", return_value=os.getuid() + 1):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["trusted"], "skipped:config-foreign-owner")

    def test_home_replaced_by_link_before_write_is_never_written(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        unlisted = self.make_home("unlisted", self.stale())
        self.enable(trusted, stale)

        def swap_home(home):
            if Path(home) == stale:
                stale.rename(self.root / "stale-moved")
                stale.symlink_to(unlisted)

        with mock.patch.object(sync_mod, "before_write", side_effect=swap_home):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:home-moved")
        # only the planning session ran in that path; none was started after the swap
        self.assertEqual([e["start"] for e in self.log_entries("start")].count(str(stale)), 1)
        self.assertEqual((unlisted / "config.toml").read_text(), self.stale())
        self.assertEqual((self.root / "stale-moved" / "config.toml").read_text(), self.stale())
        self.assertEqual(self.log_entries("write"), [])

    def test_codex_reporting_another_config_file_is_never_written(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        self.env["FAKE_USER_FILE"] = str(self.root / "unlisted" / "config.toml")
        results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:home-moved")
        self.assertEqual(self.log_entries("write"), [])

    # A3
    def test_consent_withdrawn_or_narrowed_before_write_is_honored(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        for change in ("withdraw", "narrow"):
            self.enable(trusted, stale)

            def change_consent(home, change=change):
                if change == "withdraw":
                    sync_mod.paths(self.env)["consent"].unlink()
                else:
                    sync_mod.write_private(sync_mod.paths(self.env)["consent"],
                                           json.dumps({"version": 1, "homes": [str(trusted)]}))

            with mock.patch.object(sync_mod, "before_write", side_effect=change_consent):
                results = results_by_name(json.dumps(self.sync()))
            self.assertEqual(results["stale"], "skipped:consent-withdrawn")
            self.assertEqual((stale / "config.toml").read_text(), self.stale())

    def test_hook_run_exits_quietly_when_lock_is_held_even_with_another_state_dir(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        lock_path = sync_mod.paths(self.env)["lock"]
        self.assertEqual(lock_path.parent, sync_mod.paths(self.env)["consent"].parent)
        other = dict(self.env, XDG_STATE_HOME=str(self.root / "other-state"))
        with open(lock_path, "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = sync_mod.main(["sync", "--from-hook"], env=other)
        self.assertEqual((code, out.getvalue()), (0, ""))
        self.assertEqual((stale / "config.toml").read_text(), self.stale())
        self.assertEqual(self.log_entries("start"), [])

    def test_manual_sync_with_a_held_lock_fails(self):
        trusted = self.make_home("trusted", self.approved())
        self.enable(trusted)
        with open(sync_mod.paths(self.env)["lock"], "a") as held, \
                mock.patch.object(sync_mod, "LOCK_WAIT_SECONDS", 0.3):
            fcntl.flock(held, fcntl.LOCK_EX)
            code, out, err = self.run_cli("sync")
        self.assertEqual(code, 1)
        self.assertIn("another sync is running", err)

    # A4
    def test_copies_a_trusted_approval_through_codex(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", 'model = "m"\n' + self.stale())
        self.enable(trusted, stale)
        report = self.sync()
        self.assertEqual(report["status"], "synced")
        self.assertEqual(results_by_name(json.dumps(report)), {"trusted": "unchanged", "stale": "updated"})
        self.assertEqual(self.state(stale), self.state(trusted))
        self.assertEqual(tomllib.loads((stale / "config.toml").read_text())["model"], "m")
        writes = self.log_entries("write")
        self.assertEqual(len(writes), 1)
        edit, = writes[0]["edits"]
        self.assertEqual((edit["keyPath"], edit["mergeStrategy"]), ("hooks.state", "upsert"))
        self.assertEqual(set(edit["value"]), {KEY_A, KEY_B})
        self.assertTrue(all(set(v) == {"trusted_hash", "trusted_content_hash"} for v in edit["value"].values()))
        self.assertEqual(self.sync()["status"], "no-difference")

    def test_missing_entry_is_added_and_other_plugins_are_untouched(self):
        trusted = self.make_home("trusted", self.approved() + table(OTHER_KEY, DECL[OTHER_KEY], "bundle-v1"),
                                 markets=("ccl-skills", "other"))
        fresh = self.make_home("fresh", table(OTHER_KEY, OLD, OLD), markets=("ccl-skills", "other"))
        self.enable(trusted, fresh)
        self.assertEqual(results_by_name(json.dumps(self.sync()))["fresh"], "updated")
        self.assertEqual(self.state(fresh)[OTHER_KEY], {"trusted_hash": OLD, "trusted_content_hash": OLD})
        self.assertEqual(self.state(fresh)[KEY_A], self.state(trusted)[KEY_A])

    def test_no_trusted_source_writes_nothing(self):
        a = self.make_home("a", self.stale())
        b = self.make_home("b", table(KEY_A, DECL[KEY_A], "sha256:" + "9" * 64))
        self.enable(a, b)
        report = self.sync()
        self.assertEqual(report["status"], "needs-approval")
        self.assertEqual(set(results_by_name(json.dumps(report)).values()), {"needs-approval"})
        self.assertEqual(self.log_entries("write"), [])

    def test_overall_status_reports_conflicts_and_skips_as_incomplete(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        real_plan = sync_mod.plan_copies

        def with_conflict(views):
            changes, sources, conflicts, any_source = real_plan(views)
            return {}, {}, [KEY_A, KEY_B], any_source

        with mock.patch.object(sync_mod, "plan_copies", side_effect=with_conflict):
            self.assertEqual(self.sync()["status"], "incomplete")
        a = self.make_home("a", self.stale())
        b = self.make_home("b", self.stale())
        broken = self.make_home("broken", "[hooks.state\n")
        self.enable(a, b, broken)
        self.assertEqual(self.sync()["status"], "incomplete")

    def test_conflicting_sources_are_skipped(self):
        def view(status, values):
            return {"hooks": {KEY_A: (status, "h1"), KEY_B: (status, "h2")},
                    "values": {KEY_A: values, KEY_B: ("d2", "c2")}}

        views = {"one": view("trusted", ("d1", "c1")), "two": view("trusted", ("d1-alt", "c1")),
                 "stale": view("modified", ("d1", "old"))}
        changes, sources, conflicts, any_source = sync_mod.plan_copies(views)
        self.assertEqual(conflicts, [KEY_A])
        self.assertEqual(changes, {"stale": {KEY_B: (("d2", "c2"), "h2")}})
        self.assertEqual(sources["stale"][KEY_B], ["one", "two"])
        self.assertTrue(any_source)

    def test_trusted_target_is_never_touched(self):
        trusted = self.make_home("trusted", self.approved())
        partly = self.make_home("partly", self.approved(keys=(KEY_A,)) + self.stale(keys=(KEY_B,)))
        self.enable(trusted, partly)
        self.sync()
        edit, = self.log_entries("write")[0]["edits"]
        self.assertEqual(set(edit["value"]), {KEY_B})

    def test_different_bundles_are_never_mixed(self):
        trusted = self.make_home("trusted", self.approved())
        elsewhere = self.make_home("elsewhere", self.stale(), bundle="v2")
        self.enable(trusted, elsewhere)
        report = self.sync()
        # Stale with no trusted source for its own bundle: reported, never filled from another bundle.
        self.assertEqual(results_by_name(json.dumps(report))["elsewhere"], "needs-approval")
        self.assertEqual(report["status"], "needs-approval")
        self.assertEqual(self.log_entries("write"), [])

    def test_a_stale_home_without_a_source_is_not_reported_in_sync(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        elsewhere = self.make_home("elsewhere", self.stale(), bundle="v2")
        self.enable(trusted, stale, elsewhere)
        report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report)),
                         {"trusted": "unchanged", "stale": "updated", "elsewhere": "needs-approval"})
        self.assertEqual((report["status"], report["writes"]), ("needs-approval", 1))
        self.assertEqual(self.sync()["status"], "needs-approval")

    def test_invalid_consent_fails_a_manual_sync_and_is_recorded(self):
        consent = sync_mod.paths(self.env)["consent"]
        consent.parent.mkdir(parents=True)
        consent.write_text("{not json")
        report = self.sync()
        self.assertEqual(report["status"], "consent-invalid")
        last = json.loads(sync_mod.paths(self.env)["last"].read_text())
        self.assertEqual(last["status"], "consent-invalid")

    def test_a_planned_key_that_drops_out_blocks_the_home(self):
        # Only KEY_B's declaration changes: it stays modified but no longer matches the plan.
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def redeclare_b(home):
            if Path(home) == stale:
                plugin = stale / "plugins" / "ccl-skills.json"
                data = json.loads(plugin.read_text())
                data["hooks"][KEY_B] = "sha256:" + "e" * 64
                plugin.write_text(json.dumps(data))

        with mock.patch.object(sync_mod, "before_write", side_effect=redeclare_b):
            report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "busy")
        self.assertEqual(self.log_entries("write"), [])

    def test_confirmation_requires_the_planned_hash(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        real_write, real_hooks = sync_mod.CodexSession.write, sync_mod.CodexSession.hooks
        wrote = []

        def write(session, version, values):
            wrote.append(session.home)
            return real_write(session, version, values)

        def hooks(session):
            found = real_hooks(session)
            if session.home in wrote:  # trusted, but for a bundle other than the planned one
                return {key: (status, "sha256:other") for key, (status, _) in found.items()}
            return found

        with mock.patch.object(sync_mod.CodexSession, "write", write), \
                mock.patch.object(sync_mod.CodexSession, "hooks", hooks):
            report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "written-untrusted")

    def test_incomplete_hooks_list_answers_are_refused(self):
        session = sync_mod.CodexSession.__new__(sync_mod.CodexSession)
        session.home = "/h"

        def row(key=KEY_A, plugin="ccl-skills@ccl-skills", status="trusted"):
            return {"key": key, "pluginId": plugin, "trustStatus": status, "currentHash": "sha256:h"}

        for answer in ({"data": []},
                       {"data": [{"cwd": "/h", "hooks": [{"key": KEY_A, "pluginId": "ccl-skills@ccl-skills"}]}]},
                       {"data": [{"cwd": "/h", "hooks": ["junk"]}]},
                       {"data": [{"cwd": "/elsewhere", "hooks": [row()], "errors": []}]},
                       {"data": [{"cwd": "/h", "hooks": [row()], "errors": ["hooks.json: bad"]}]},
                       {"data": [{"cwd": "/h", "hooks": [row(plugin="other@market")], "errors": []}]},
                       {"data": [{"cwd": "/h", "hooks": [row(), row(status="modified")], "errors": []}]},
                       {"data": [{"cwd": "/h", "hooks": [row(status="approved-ish")], "errors": []}]}):
            session.call = lambda method, params, answer=answer: answer
            with self.assertRaises(sync_mod.CodexError, msg=answer):
                session.hooks()
        session.call = lambda method, params: {"data": [{"cwd": "/h", "hooks": [row(status="managed")], "errors": []}]}
        self.assertEqual(session.hooks(), {KEY_A: ("managed", "sha256:h")})

    def test_a_home_left_with_an_uncovered_hook_after_its_copy_needs_approval(self):
        # KEY_B has no trusted source anywhere; KEY_A is copied into the target.
        source = self.make_home("source", self.approved(keys=(KEY_A,)) + self.stale(keys=(KEY_B,)))
        target = self.make_home("target", self.stale())
        self.enable(source, target)
        report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report)),
                         {"source": "needs-approval", "target": "updated-needs-approval"})
        self.assertEqual((report["status"], report["writes"]), ("needs-approval", 1))

    def test_a_hook_that_appears_during_the_write_session_is_reported(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def add_hook(home):
            if Path(home) == stale:
                plugin = stale / "plugins" / "ccl-skills.json"
                data = json.loads(plugin.read_text())
                data["hooks"][KEY_A.replace("pre_tool_use", "post_tool_use")] = "sha256:" + "f" * 64
                plugin.write_text(json.dumps(data))

        with mock.patch.object(sync_mod, "before_commit", side_effect=add_hook):
            report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "updated-needs-approval")
        self.assertEqual(report["status"], "needs-approval")

    def with_terminate_handler(self):
        previous = {sig: signal.signal(sig, sync_mod.terminate) for sig in (signal.SIGTERM, signal.SIGHUP)}
        self.addCleanup(lambda: [signal.signal(sig, handler) for sig, handler in previous.items()])

    def assert_gone(self, pid, what):
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        os.kill(pid, 9)
        self.fail(what)

    def test_termination_during_close_still_kills_the_group(self):
        home = self.make_home("home", self.stale())
        pid_file = self.root / "close.pid"
        env = dict(self.env, FAKE_CODEX_MODE="stubborn-child", FAKE_CODEX_CHILD_PID=str(pid_file))
        session = sync_mod.CodexSession(str(self.bin / "codex"), str(home), env)
        self.with_terminate_handler()
        real_signal_group = session.signal_group

        def signal_then_terminated(sig):
            real_signal_group(sig)
            if sig == signal.SIGTERM:
                os.kill(os.getpid(), signal.SIGTERM)  # arrives in the middle of cleanup

        session.signal_group = signal_then_terminated
        with self.assertRaises(SystemExit):
            session.close()
        self.assert_gone(int(pid_file.read_text().split()[0]), "a SIGTERM-ignoring child survived an interrupted close")

    def test_termination_right_after_launch_still_stops_the_server(self):
        home = self.make_home("home", self.stale())
        self.with_terminate_handler()
        real_popen = sync_mod.subprocess.Popen
        started = []

        def popen_then_terminated(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            started.append(proc)
            os.kill(os.getpid(), signal.SIGTERM)  # before the session registered its cleanup
            return proc

        with mock.patch.object(sync_mod.subprocess, "Popen", popen_then_terminated):
            with self.assertRaises(SystemExit):
                sync_mod.CodexSession(str(self.bin / "codex"), str(home), dict(self.env))
        try:
            self.assertIsNotNone(started[0].wait(10), "the app-server outlived a termination at launch")
        finally:
            if started[0].poll() is None:
                os.killpg(started[0].pid, 9)

    def test_an_interrupted_write_is_recorded(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        real_write = sync_mod.CodexSession.write

        def write_then_terminated(session, version, values):
            real_write(session, version, values)
            raise SystemExit(143)

        with mock.patch.object(sync_mod.CodexSession, "write", write_then_terminated):
            with self.assertRaises(SystemExit):
                self.run_cli("sync")
        last = json.loads(sync_mod.paths(self.env)["last"].read_text())
        self.assertEqual(last["status"], "interrupted")
        self.assertEqual({Path(r["home"]).name: r["result"] for r in last["homes"]}["stale"], "interrupted")

    def test_terminated_helper_stops_its_app_server(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        env = dict(self.env, FAKE_CODEX_MODE="hang")
        helper = subprocess.Popen([sys.executable, "-I", "-B", str(SCRIPT), "sync"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        server = None
        try:
            for _ in range(100):
                if self.log_entries("start"):
                    break
                time.sleep(0.1)
            server = self.log_entries("start")[0]["pid"]
            time.sleep(0.5)  # the helper is now waiting on a request the server never answers
            helper.terminate()
            helper.wait(15)
            self.assert_gone(server, "the app-server outlived a terminated helper")
        finally:
            if helper.poll() is None:
                helper.kill()
                helper.wait(5)
            if server is not None:
                try:
                    os.killpg(server, 9)  # the whole group, in case a descendant survived
                except (ProcessLookupError, PermissionError):
                    pass

    def test_npm_marketplace_is_synced(self):
        trusted = self.make_home("trusted", self.approved(keys=(NPM_KEY,)), markets=("ccl-skills-npm",))
        stale = self.make_home("stale", self.stale(keys=(NPM_KEY,)), markets=("ccl-skills-npm",))
        self.enable(trusted, stale)
        self.assertEqual(results_by_name(json.dumps(self.sync()))["stale"], "updated")
        self.assertEqual(self.state(stale)[NPM_KEY], self.state(trusted)[NPM_KEY])

    def test_uncovered_home_is_untouched(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        uncovered = self.make_home("uncovered", self.stale())
        self.enable(trusted, stale)
        self.sync()
        self.assertEqual((uncovered / "config.toml").read_text(), self.stale())
        self.assertNotIn(str(uncovered), [e["start"] for e in self.log_entries("start")])

    def test_source_revoked_after_planning_is_not_copied(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def revoke(home):
            (trusted / "config.toml").write_text(self.stale())

        with mock.patch.object(sync_mod, "before_write", side_effect=revoke):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:source-changed")
        self.assertEqual(self.log_entries("write"), [])

    def test_unreadable_source_counts_as_changed(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def break_source(home):
            (trusted / "config.toml").write_text("[hooks.state\n")

        with mock.patch.object(sync_mod, "before_write", side_effect=break_source):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:source-changed")
        self.assertEqual(self.log_entries("write"), [])

    def test_no_usable_home_is_incomplete_not_no_difference(self):
        a = self.make_home("a", "[hooks.state\n")
        b = self.make_home("b", "[hooks.state\n")
        self.enable(a, b)
        report = self.sync()
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(set(results_by_name(json.dumps(report)).values()), {"skipped:unparsable"})

    def test_copy_codex_does_not_trust_is_reported(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        real_hooks = sync_mod.CodexSession.hooks
        calls = []

        def hooks_then_distrust(session):
            calls.append(session.home)
            if calls.count(str(stale)) == 2:
                (stale / ".fake-distrust").write_text("")
            return real_hooks(session)

        with mock.patch.object(sync_mod.CodexSession, "hooks", hooks_then_distrust):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "written-untrusted")

    # A5
    def test_write_against_a_changed_file_is_refused(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        theirs = self.stale() + 'model = "written-by-codex"\n'
        real_write = sync_mod.CodexSession.write

        def external_write_first(session, version, values):
            (stale / "config.toml").write_text(theirs)
            return real_write(session, version, values)

        with mock.patch.object(sync_mod.CodexSession, "write", external_write_first):
            report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "busy")
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual((stale / "config.toml").read_text(), theirs)

    def test_target_trusted_again_before_write_is_not_overwritten(self):
        # The bundle goes back to the one the target still holds a valid approval for:
        # config.toml is byte-identical, only Codex's judgment changes.
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        before = (stale / "config.toml").read_bytes()

        def revert_bundle(home):
            if Path(home) == stale:
                plugin = stale / "plugins" / "ccl-skills.json"
                data = json.loads(plugin.read_text())
                plugin.write_text(json.dumps(dict(data, bundle=OLD)))

        with mock.patch.object(sync_mod, "before_write", side_effect=revert_bundle):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "busy")
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertEqual(self.log_entries("write"), [])

    def test_target_trusted_again_inside_the_write_session_is_not_overwritten(self):
        # The bundle reverts after the in-session snapshot: config.toml and its version are
        # unchanged, so only a fresh Codex judgment right before the write can catch it.
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        before = (stale / "config.toml").read_bytes()

        def revert_bundle(home):
            if Path(home) == stale:
                plugin = stale / "plugins" / "ccl-skills.json"
                plugin.write_text(json.dumps(dict(json.loads(plugin.read_text()), bundle=OLD)))

        with mock.patch.object(sync_mod, "before_commit", side_effect=revert_bundle):
            report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "busy")
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertEqual(self.log_entries("write"), [])

    def test_relative_path_entry_runs_the_codex_the_parent_found(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        self.env["PATH"] = f"{self.bin.name}:/usr/bin:/bin"
        cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, cwd)
        report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "updated")

    def test_write_committed_without_an_answer_is_reported_unresolved(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        self.env["FAKE_CODEX_MODE"] = "drop-write-ack"
        report = self.sync()
        self.assertEqual(results_by_name(json.dumps(report))["stale"], "write-unknown")
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(len(self.log_entries("write")), 1)

    def test_a_write_next_to_a_skipped_home_is_incomplete_not_synced(self):
        trusted = self.make_home("trusted", self.approved())
        broken = self.make_home("broken", "[hooks.state\n")
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, broken, stale)
        report = self.sync()
        self.assertEqual((report["status"], report["writes"]), ("incomplete", 1))

    def test_target_on_another_bundle_at_write_time_is_not_written(self):
        # Still modified, but currentHash changed: the planned value is for the old bundle.
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def upgrade_bundle(home):
            if Path(home) == stale:
                plugin = stale / "plugins" / "ccl-skills.json"
                plugin.write_text(json.dumps(dict(json.loads(plugin.read_text()), bundle="bundle-v2")))

        with mock.patch.object(sync_mod, "before_write", side_effect=upgrade_bundle):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "busy")
        self.assertEqual(self.log_entries("write"), [])

    def test_target_trusted_on_the_same_bundle_at_write_time_is_not_written(self):
        # Same currentHash, but the target now holds its own valid approval.
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def approve_here(home):
            if Path(home) == stale:
                (stale / "config.toml").write_text('model = "own"\n' + self.approved())

        with mock.patch.object(sync_mod, "before_write", side_effect=approve_here):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "busy")
        self.assertEqual(self.log_entries("write"), [])

    def test_consent_withdrawn_inside_the_write_session_is_honored(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def withdraw(home):
            sync_mod.paths(self.env)["consent"].unlink()

        with mock.patch.object(sync_mod, "before_commit", side_effect=withdraw):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:consent-withdrawn")
        self.assertEqual(self.log_entries("write"), [])

    def test_target_value_changed_but_still_untrusted_is_written_against_its_new_version(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        changed = 'model = "kept"\n' + table(KEY_A, DECL[KEY_A], "sha256:" + "7" * 64) + table(KEY_B, DECL[KEY_B], OLD)

        def user_edit(home):
            if Path(home) == stale:
                (stale / "config.toml").write_text(changed)

        with mock.patch.object(sync_mod, "before_write", side_effect=user_edit):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "updated")
        self.assertEqual(tomllib.loads((stale / "config.toml").read_text())["model"], "kept")

    def test_source_revoked_during_the_target_session_is_not_copied(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)

        def revoke(home):
            (trusted / "config.toml").write_text(self.stale())

        with mock.patch.object(sync_mod, "before_commit", side_effect=revoke):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:source-changed")
        self.assertEqual(self.log_entries("write"), [])

    def test_home_relinked_during_the_target_session_is_not_written(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        unlisted = self.make_home("unlisted", self.stale())
        self.enable(trusted, stale)

        def relink(home):
            if Path(home) == stale:
                stale.rename(self.root / "stale-moved")
                stale.symlink_to(unlisted)

        with mock.patch.object(sync_mod, "before_commit", side_effect=relink):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["stale"], "skipped:home-moved")
        self.assertEqual((unlisted / "config.toml").read_text(), self.stale())
        self.assertEqual(self.log_entries("write"), [])

    def test_source_changed_between_judgment_and_values_is_not_used(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        real_hooks = sync_mod.CodexSession.hooks
        done = []

        def change_during_judgment(session):
            result = real_hooks(session)
            if session.home == str(trusted) and not done:
                done.append(1)
                (trusted / "config.toml").write_text('model = "edited"\n' + self.approved())
            return result

        with mock.patch.object(sync_mod.CodexSession, "hooks", change_during_judgment):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["trusted"], "skipped:codex-changed")
        self.assertEqual(self.log_entries("write"), [])

    def test_failed_confirmation_after_a_write_is_reported_as_written(self):
        for n, error in enumerate((sync_mod.CodexError("timeout"), TypeError("malformed hooks/list"))):
            trusted = self.make_home(f"trusted{n}", self.approved())
            stale = self.make_home(f"stale{n}", self.stale())
            self.enable(trusted, stale)
            real_write, real_hooks = sync_mod.CodexSession.write, sync_mod.CodexSession.hooks
            wrote = []

            def write(session, version, values):
                wrote.append(session.home)
                return real_write(session, version, values)

            def hooks(session, error=error):
                if session.home in wrote:
                    raise error
                return real_hooks(session)

            with mock.patch.object(sync_mod.CodexSession, "write", write), \
                    mock.patch.object(sync_mod.CodexSession, "hooks", hooks):
                report = self.sync()
            self.assertEqual(results_by_name(json.dumps(report))[f"stale{n}"], "written-unconfirmed", error)
            self.assertEqual(report["writes"], 1)

    def test_server_request_with_a_matching_id_is_not_taken_as_the_answer(self):
        home = self.make_home("home", self.stale())
        session = sync_mod.CodexSession(str(self.bin / "codex"), str(home), dict(self.env))
        try:
            session.buffer = json.dumps({"id": session.next_id + 1, "method": "item/approval", "params": {}}).encode() + b"\n"
            hooks = session.hooks()
        finally:
            session.close()
        self.assertEqual(set(hooks), {KEY_A, KEY_B})

    # A6
    def test_identical_homes_start_no_codex(self):
        a = self.make_home("a", self.stale())
        b = self.make_home("b", self.stale())
        self.enable(a, b)
        self.assertEqual(self.sync()["status"], "no-difference")
        self.assertEqual(self.log_entries("start"), [])

    def test_missing_codex_skips_without_writing(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        self.env["PATH"] = "/usr/bin:/bin"
        report = self.sync()
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(set(results_by_name(json.dumps(report)).values()), {"skipped:codex-unavailable"})
        self.assertEqual((stale / "config.toml").read_text(), self.stale())

    def test_codex_that_hangs_or_exits_is_bounded(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        # exit gets a generous deadline so a slow start under load cannot turn "exited" into "timeout".
        for mode, timeout, reason in (("hang", 0.5, "skipped:codex-timeout"), ("exit", 8, "skipped:codex-exited")):
            self.env["FAKE_CODEX_MODE"] = mode
            started = time.monotonic()
            with mock.patch.object(sync_mod, "REQUEST_TIMEOUT", timeout):
                report = self.sync()
            self.assertLess(time.monotonic() - started, 20)
            self.assertEqual(set(results_by_name(json.dumps(report)).values()), {reason})
            self.assertEqual((stale / "config.toml").read_text(), self.stale())

    def test_codex_process_group_is_stopped(self):
        for mode in ("child", "stubborn-child"):
            trusted = self.make_home(f"trusted-{mode}", self.approved())
            stale = self.make_home(f"stale-{mode}", self.stale())
            self.enable(trusted, stale)
            pid_file = self.root / f"{mode}.pid"
            self.env.update(FAKE_CODEX_MODE=mode, FAKE_CODEX_CHILD_PID=str(pid_file))
            self.sync()
            pids = [int(line) for line in pid_file.read_text().split()]
            self.assertGreaterEqual(len(pids), 2)  # every session of the run, not only the last
            alive = []
            for pid in pids:
                for _ in range(50):
                    try:
                        os.kill(pid, 0)
                    except ProcessLookupError:
                        break
                    time.sleep(0.1)
                else:
                    alive.append(pid)
            for pid in alive:
                os.kill(pid, 9)
            self.assertEqual(alive, [], f"{mode}: processes started by the app-server outlived the session")

    def test_process_group_is_stopped_without_waitid_and_close_is_idempotent(self):
        home = self.make_home("home", self.stale())
        pid_file = self.root / "nowaitid.pid"
        env = dict(self.env, FAKE_CODEX_MODE="stubborn-child", FAKE_CODEX_CHILD_PID=str(pid_file))
        with mock.patch.object(sync_mod, "HAVE_WAITID", False):
            session = sync_mod.CodexSession(str(self.bin / "codex"), str(home), env)
            session.close()
        pid = int(pid_file.read_text().split()[0])
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            os.kill(pid, 9)
            self.fail("a SIGTERM-ignoring child outlived the session without waitid")
        with mock.patch.object(sync_mod.os, "killpg") as killpg:
            session.close()
        killpg.assert_not_called()

    def test_send_to_a_server_that_stops_reading_is_bounded(self):
        home = self.make_home("home", self.stale())
        env = dict(self.env, FAKE_CODEX_MODE="noread")
        session = sync_mod.CodexSession(str(self.bin / "codex"), str(home), env)
        try:
            started = time.monotonic()
            with self.assertRaises(sync_mod.CodexError) as caught:
                session.send({"method": "x", "params": {"pad": "a" * (4 << 20)}}, time.monotonic() + 0.5)
            self.assertEqual(str(caught.exception), "timeout")
            self.assertLess(time.monotonic() - started, 5)
        finally:
            session.close()

    # A7
    def test_unparsable_home_is_skipped_and_others_proceed(self):
        trusted = self.make_home("trusted", self.approved())
        broken = self.make_home("broken", "[hooks.state\n")
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, broken, stale)
        results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["broken"], "skipped:unparsable")
        self.assertEqual(results["stale"], "updated")

    def test_unexpected_error_in_one_home_skips_only_that_home(self):
        trusted = self.make_home("trusted", self.approved())
        bad = self.make_home("bad", self.stale())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, bad, stale)
        real = sync_mod.file_values

        def explode(home, check_owner=True):
            if Path(home) == bad:
                raise RuntimeError("boom")
            return real(home, check_owner)

        with mock.patch.object(sync_mod, "file_values", side_effect=explode):
            results = results_by_name(json.dumps(self.sync()))
        self.assertEqual(results["bad"], "skipped:error")
        self.assertEqual(results["stale"], "updated")

    def test_hook_run_swallows_errors_silently(self):
        trusted = self.make_home("trusted", self.approved())
        self.enable(trusted)
        with mock.patch.object(sync_mod, "run_sync", side_effect=RuntimeError("boom")):
            code, out, err = self.run_cli("sync", "--from-hook")
        self.assertEqual((code, out, err), (0, "", ""))

    def test_enable_skips_a_missing_default_home(self):
        orca = self.user_home / ".config" / "orca" / "codex-accounts" / "acct" / "home"
        orca.mkdir(parents=True)
        (orca / "config.toml").write_text("")
        code, out, _ = self.run_cli("enable", "--yes")
        self.assertEqual(code, 0, out)
        consent = json.loads(sync_mod.paths(self.env)["consent"].read_text())
        self.assertEqual(consent["homes"], [str(orca.resolve())])

    def test_write_all_finishes_after_short_writes(self):
        target = self.root / "out.bin"
        fd = os.open(target, os.O_WRONLY | os.O_CREAT, 0o600)
        real_write = os.write
        try:
            with mock.patch.object(sync_mod.os, "write", side_effect=lambda f, d: real_write(f, bytes(d[:3]))):
                sync_mod.write_all(fd, b"0123456789")
        finally:
            os.close(fd)
        self.assertEqual(target.read_bytes(), b"0123456789")

    # A8
    def test_status_reports_codex_states(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        partly = self.make_home("partly", self.approved(keys=(KEY_A,)) + self.stale(keys=(KEY_B,)))
        empty = self.make_home("empty", 'model = "m"\n')
        bare = self.root / "bare"
        bare.mkdir()
        (bare / "config.toml").write_text("")
        self.enable(trusted, stale)
        homes = []
        for home in (trusted, stale, partly, empty, bare):
            homes += ["--home", str(home)]
        _, out, _ = self.run_cli("status", "--json", *homes)
        data = json.loads(out)
        rows = {Path(r["home"]).name: (r["state"], r["covered"]) for r in data["homes"]}
        self.assertEqual(rows, {"trusted": ("in-sync", True), "stale": ("stale", True), "partly": ("stale", False),
                                "empty": ("no-approval", False), "bare": ("no-plugin", False)})
        _, text, _ = self.run_cli("status", *homes)
        self.assertIn("consent: enabled", text)
        self.env["PATH"] = "/usr/bin:/bin"
        _, out, _ = self.run_cli("status", "--json", "--home", str(trusted))
        self.assertEqual(json.loads(out)["homes"][0]["state"], "unknown:codex-unavailable")

    def test_status_starts_no_codex_in_a_discovered_uncovered_home(self):
        covered = self.make_home("covered", self.approved())
        discovered = self.make_home("discovered", self.stale())
        self.enable(covered)
        self.env["CODEX_HOME"] = str(discovered)
        _, out, _ = self.run_cli("status", "--json")
        rows = {Path(r["home"]).name: r["state"] for r in json.loads(out)["homes"]}
        self.assertEqual(rows, {"discovered": "not-inspected", "covered": "in-sync"})
        self.assertNotIn(str(discovered), [e["start"] for e in self.log_entries("start")])

    def test_status_after_sync_shows_last_result_without_hashes(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.enable(trusted, stale)
        self.sync()
        _, out, _ = self.run_cli("status", "--json", "--home", str(stale))
        data = json.loads(out)
        self.assertEqual(data["homes"][0]["state"], "in-sync")
        self.assertEqual(data["last_sync"]["status"], "synced")
        self.assertNotIn("sha256:", json.dumps(data["last_sync"]))

    def test_same_xdg_root_keeps_consent_after_sync(self):
        trusted = self.make_home("trusted", self.approved())
        stale = self.make_home("stale", self.stale())
        self.env["XDG_STATE_HOME"] = self.env["XDG_CONFIG_HOME"]
        self.enable(trusted, stale)
        self.assertEqual(self.sync()["status"], "synced")
        self.assertEqual(self.sync()["status"], "no-difference")

    def test_status_writes_no_config(self):
        stale = self.make_home("stale", self.stale())
        before = (stale / "config.toml").read_bytes()
        self.run_cli("status", "--home", str(stale))
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertFalse(sync_mod.paths(self.env)["consent"].exists())
        self.assertEqual(self.log_entries("write"), [])


if __name__ == "__main__":
    unittest.main()
