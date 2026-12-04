#!/usr/bin/env python3
"""Tests for hooks/codex-hook-trust-sync.py with disposable Codex homes and plugin trees."""
import contextlib
import fcntl
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import time
import tomllib
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parent / "codex-hook-trust-sync.py"
spec = importlib.util.spec_from_file_location("codex_hook_trust_sync", SCRIPT)
sync_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_mod)

KEY_A = "ccl-skills@ccl-skills:hooks/hooks.json:pre_tool_use:0:0"
KEY_B = "ccl-skills@ccl-skills:hooks/hooks.json:stop:0:0"
NPM_KEY = "ccl-skills@ccl-skills-npm:hooks/hooks.json:stop:0:0"
DECL_A = "sha256:" + "a" * 64
DECL_B = "sha256:" + "b" * 64
OLD = "sha256:" + "0" * 64
# Port of Codex 0.174.0 plugin_fingerprint.rs over the tree built in
# test_fingerprint_vector_and_exclusions; the host smoke cross-checks the port
# against a value native Codex stored for a real bundle.
VECTOR = "sha256:cdfabedbbe307a81e74777a61a77218b9415358570d13a236b84f4a1c0482a78"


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
        self.env = {
            "HOME": str(self.user_home),
            "XDG_CONFIG_HOME": str(self.root / "xdg-config"),
            "XDG_STATE_HOME": str(self.root / "xdg-state"),
        }
        self.plugins = self.root / "shared-plugins"
        self.bundle = self.make_bundle(self.plugins, "ccl-skills", "bundle v1\n")
        self.current = sync_mod.fingerprint(str(self.bundle))

    def make_bundle(self, plugins, market, readme):
        bundle = plugins / "cache" / market / "ccl-skills" / "local"
        (bundle / "hooks").mkdir(parents=True)
        (bundle / "hooks" / "hooks.json").write_text('{"hooks": {}}\n')
        (bundle / "README.md").write_text(readme)
        return bundle

    def make_home(self, name, config, plugins=None):
        home = self.root / name
        home.mkdir()
        (home / "plugins").symlink_to(plugins or self.plugins)
        (home / "config.toml").write_text(config)
        return home

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync_mod.main(list(argv), env=dict(self.env))
        return code, out.getvalue(), err.getvalue()

    def enable(self, *homes):
        args = []
        for home in homes:
            args += ["--home", str(home)]
        code, out, err = self.run_cli("enable", "--yes", *args)
        self.assertEqual(code, 0, out + err)

    def state(self, home):
        return tomllib.loads((home / "config.toml").read_text())["hooks"]["state"]

    # A9
    def test_fingerprint_vector_and_exclusions(self):
        tree = self.root / "vector"
        (tree / "sub").mkdir(parents=True)
        (tree / "empty").mkdir()
        (tree / "a.txt").write_bytes(b"alpha\n")
        (tree / "sub" / "b.bin").write_bytes(bytes(range(16)))
        self.assertEqual(sync_mod.fingerprint(str(tree)), VECTOR)
        for junk in ("__pycache__/x.pyc", "sub/y.pyc", ".venv/lib", "pkg.egg-info/PKG-INFO"):
            path = tree / junk
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("ignored")
        self.assertEqual(sync_mod.fingerprint(str(tree)), VECTOR)
        (tree / "a.txt").write_bytes(b"alpha!\n")
        self.assertNotEqual(sync_mod.fingerprint(str(tree)), VECTOR)

    # A1
    def test_without_consent_sync_reads_no_home_and_writes_nothing(self):
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        before = (stale / "config.toml").read_bytes()
        with mock.patch.object(sync_mod, "load_home", side_effect=AssertionError("read a home")):
            code, out, _ = self.run_cli("sync", "--json")
            hook = self.run_cli("sync", "--from-hook")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "disabled")
        self.assertEqual(hook, (0, "", ""))
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertFalse(sync_mod.paths(self.env)["lock"].parent.exists())

    # A2
    def test_enable_requires_yes_and_freezes_real_paths(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        link = self.root / "alias"
        link.symlink_to(trusted)
        code, out, _ = self.run_cli("enable", "--home", str(link))
        self.assertEqual(code, 2)
        self.assertIn(str(trusted), out)
        consent_path = sync_mod.paths(self.env)["consent"]
        self.assertFalse(consent_path.exists())
        self.enable(link)
        self.assertEqual(json.loads(consent_path.read_text())["homes"], [str(trusted)])
        self.assertEqual(consent_path.stat().st_mode & 0o777, 0o600)

    def test_disable_removes_consent_and_keeps_approvals(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        self.enable(trusted)
        before = (trusted / "config.toml").read_bytes()
        code, _, _ = self.run_cli("disable")
        self.assertEqual(code, 0)
        self.assertFalse(sync_mod.paths(self.env)["consent"].exists())
        self.assertEqual((trusted / "config.toml").read_bytes(), before)

    def test_symlinked_foreign_or_moved_homes_are_skipped(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        linked = self.make_home("linked", "")
        (linked / "config.toml").unlink()
        real = self.root / "real-config.toml"
        real.write_text(table(KEY_A, DECL_A, OLD))
        (linked / "config.toml").symlink_to(real)
        moved = self.make_home("moved", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, linked, moved)
        moved.rename(self.root / "moved-real")
        (self.root / "moved").symlink_to(self.root / "moved-real")
        _, out, _ = self.run_cli("sync", "--json")
        results = results_by_name(out)
        self.assertEqual(results["linked"], "skipped:config-not-regular")
        self.assertEqual(results["moved"], "skipped:home-moved")
        self.assertIn(OLD, real.read_text())
        self.assertIn(OLD, (self.root / "moved-real" / "config.toml").read_text())
        with mock.patch.object(sync_mod.os, "getuid", return_value=os.getuid() + 1):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(results_by_name(out)["trusted"], "skipped:config-foreign-owner")

    # A3
    def test_consent_withdrawn_before_write_is_honored(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        before = (stale / "config.toml").read_bytes()
        self.enable(trusted, stale)
        consent = sync_mod.paths(self.env)["consent"]
        with mock.patch.object(sync_mod, "before_write", side_effect=lambda home: consent.unlink(missing_ok=True)):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertEqual(results_by_name(out)["stale"], "skipped:consent-withdrawn")

    def test_consent_narrowed_before_write_is_honored(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        before = (stale / "config.toml").read_bytes()
        self.enable(trusted, stale)
        consent = sync_mod.paths(self.env)["consent"]

        def narrow(home):
            data = json.loads(consent.read_text())
            data["homes"] = [str(trusted)]
            consent.write_text(json.dumps(data))

        with mock.patch.object(sync_mod, "before_write", side_effect=narrow):
            self.run_cli("sync")
        self.assertEqual((stale / "config.toml").read_bytes(), before)

    def test_hook_run_exits_quietly_when_lock_is_held(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        before = (stale / "config.toml").read_bytes()
        self.enable(trusted, stale)
        with open(sync_mod.paths(self.env)["lock"], "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            started = time.monotonic()
            result = self.run_cli("sync", "--from-hook")
            elapsed = time.monotonic() - started
        self.assertEqual(result, (0, "", ""))
        self.assertLess(elapsed, 2)
        self.assertEqual((stale / "config.toml").read_bytes(), before)

    # A4 + A5
    def test_copies_approval_and_keeps_every_other_byte(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current) + table(KEY_B, DECL_B, self.current))
        other_key = '[hooks.state."/home/x/hooks.json:stop:0:0"]\ntrusted_hash = "' + OLD + '"\n'
        stale_text = (
            '# user comment\nmodel = "m"\n\n'
            + table(KEY_A, DECL_A, OLD, extra="enabled = false\n")
            + "# between tables\n"
            + other_key
        )
        stale = self.make_home("stale", stale_text)
        self.enable(trusted, stale)
        code, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["status"], "synced")
        expected = stale_text.replace(
            f'trusted_content_hash = "{OLD}"', f'trusted_content_hash = "{self.current}"'
        ) + "\n" + table(KEY_B, DECL_B, self.current)
        self.assertEqual((stale / "config.toml").read_text(), expected)
        self.assertEqual(self.state(stale)[KEY_A]["enabled"], False)
        self.assertEqual(results_by_name(out), {"trusted": "unchanged", "stale": "updated"})

    def test_missing_entry_is_appended_and_missing_final_newline_kept(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        bare = self.make_home("bare", 'model = "m"')
        self.enable(trusted, bare)
        self.run_cli("sync")
        text = (bare / "config.toml").read_text()
        self.assertEqual(text, 'model = "m"\n\n' + table(KEY_A, DECL_A, self.current).rstrip("\n"))

    def test_file_mode_is_preserved(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        os.chmod(stale / "config.toml", 0o640)
        self.enable(trusted, stale)
        self.run_cli("sync")
        self.assertEqual((stale / "config.toml").stat().st_mode & 0o777, 0o640)

    def test_no_matching_source_writes_nothing(self):
        a = self.make_home("a", table(KEY_A, DECL_A, OLD))
        b = self.make_home("b", table(KEY_A, DECL_B, "sha256:" + "1" * 64))
        before = [(h / "config.toml").read_bytes() for h in (a, b)]
        self.enable(a, b)
        _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual([(h / "config.toml").read_bytes() for h in (a, b)], before)
        self.assertEqual(json.loads(out)["status"], "nothing-to-copy")

    def test_conflicting_candidates_are_skipped(self):
        one = self.make_home("one", table(KEY_A, DECL_A, self.current))
        two = self.make_home("two", table(KEY_A, DECL_B, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        before = {h: (h / "config.toml").read_bytes() for h in (one, two, stale)}
        self.enable(one, two, stale)
        _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual({h: (h / "config.toml").read_bytes() for h in (one, two, stale)}, before)
        self.assertEqual(json.loads(out)["conflicts"], 1)

    def test_matching_target_is_never_downgraded(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale_source = self.make_home("old", table(KEY_A, DECL_B, OLD) + table(KEY_B, DECL_B, self.current))
        before = (trusted / "config.toml").read_bytes()
        self.enable(trusted, stale_source)
        self.run_cli("sync")
        self.assertEqual(self.state(trusted)[KEY_A], {"trusted_hash": DECL_A, "trusted_content_hash": self.current})
        self.assertTrue((trusted / "config.toml").read_bytes().startswith(before))
        self.assertEqual(self.state(stale_source)[KEY_A]["trusted_hash"], DECL_A)

    def test_identical_homes_skip_the_fingerprint(self):
        a = self.make_home("a", table(KEY_A, DECL_A, OLD))
        b = self.make_home("b", table(KEY_A, DECL_A, OLD))
        self.enable(a, b)
        with mock.patch.object(sync_mod, "fingerprint", side_effect=AssertionError("hashed")):
            code, _, _ = self.run_cli("sync")
        self.assertEqual(code, 0)

    def test_different_plugin_directories_are_never_mixed(self):
        other_plugins = self.root / "other-plugins"
        self.make_bundle(other_plugins, "ccl-skills", "bundle v2\n")
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        elsewhere = self.make_home("elsewhere", table(KEY_A, DECL_A, OLD), plugins=other_plugins)
        before = (elsewhere / "config.toml").read_bytes()
        self.enable(trusted, elsewhere)
        self.run_cli("sync")
        self.assertEqual((elsewhere / "config.toml").read_bytes(), before)

    def test_npm_marketplace_is_synced_separately(self):
        npm_bundle = self.make_bundle(self.plugins, "ccl-skills-npm", "npm bundle\n")
        npm_current = sync_mod.fingerprint(str(npm_bundle))
        trusted = self.make_home("trusted", table(NPM_KEY, DECL_A, npm_current))
        stale = self.make_home("stale", table(NPM_KEY, DECL_A, OLD) + table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        self.run_cli("sync")
        state = self.state(stale)
        self.assertEqual(state[NPM_KEY]["trusted_content_hash"], npm_current)
        self.assertEqual(state[KEY_A]["trusted_content_hash"], OLD)

    def test_uncovered_home_is_untouched(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        covered = self.make_home("covered", table(KEY_A, DECL_A, OLD))
        uncovered = self.make_home("uncovered", table(KEY_A, DECL_A, OLD))
        before = (uncovered / "config.toml").read_bytes()
        self.enable(trusted, covered)
        self.run_cli("sync")
        self.assertEqual(self.state(covered)[KEY_A]["trusted_content_hash"], self.current)
        self.assertEqual((uncovered / "config.toml").read_bytes(), before)

    def test_unsupported_shapes_are_skipped(self):
        shapes = {
            "inline": f'[hooks.state]\n"{KEY_A}" = {{ trusted_hash = "{DECL_A}", trusted_content_hash = "{OLD}" }}\n',
            "dotted": f'[hooks]\nstate."{KEY_A}".trusted_hash = "{DECL_A}"\nstate."{KEY_A}".trusted_content_hash = "{OLD}"\n',
            "literal": f"[hooks.state.\"{KEY_A}\"]\ntrusted_hash = '{DECL_A}'\ntrusted_content_hash = '{OLD}'\n",
        }
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        homes = {name: self.make_home(name, text) for name, text in shapes.items()}
        self.enable(trusted, *homes.values())
        code, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(code, 0)
        results = results_by_name(out)
        for name, home in homes.items():
            self.assertEqual((home / "config.toml").read_text(), shapes[name])
            self.assertEqual(results[name], "skipped:unsupported-shape")

    def test_header_text_inside_a_string_is_never_edited(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        text = 'notes = """\n' + table(KEY_A, DECL_A, OLD) + '"""\n'
        tricky = self.make_home("tricky", text)
        self.enable(trusted, tricky)
        _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual((tricky / "config.toml").read_text(), text)
        self.assertEqual(results_by_name(out)["tricky"], "skipped:unsupported-shape")

    def test_unparsable_home_is_skipped_and_others_proceed(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        broken = self.make_home("broken", "this is = = not toml\n")
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, broken, stale)
        _, out, _ = self.run_cli("sync", "--json")
        results = results_by_name(out)
        self.assertEqual(results["broken"], "skipped:unparsable")
        self.assertEqual(results["stale"], "updated")

    def test_unexpected_error_in_one_home_skips_only_that_home(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        odd = self.make_home("odd", 'hooks = "not a table"\n')
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, odd, stale)
        code, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(code, 0)
        results = results_by_name(out)
        self.assertTrue(results["odd"].startswith("skipped:"), results["odd"])
        self.assertEqual(results["stale"], "updated")
        self.assertEqual((odd / "config.toml").read_text(), 'hooks = "not a table"\n')

    def test_unreadable_plugin_directory_skips_only_that_home(self):
        locked_plugins = self.root / "locked-plugins"
        parent = self.make_bundle(locked_plugins, "ccl-skills", "locked\n").parent
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        locked = self.make_home("locked", table(KEY_A, DECL_A, OLD), plugins=locked_plugins)
        self.enable(trusted, stale, locked)
        parent.chmod(0)
        self.addCleanup(parent.chmod, 0o755)
        code, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(code, 0)
        results = results_by_name(out)
        self.assertEqual(results["locked"], "skipped:error")
        self.assertEqual(results["stale"], "updated")

    def test_fingerprint_error_skips_that_group_only(self):
        other_plugins = self.root / "other-plugins"
        bad_bundle = self.make_bundle(other_plugins, "ccl-skills", "bundle v2\n")
        os.mkfifo(bad_bundle / "pipe")
        good = self.make_home("good", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        bad_one = self.make_home("bad1", table(KEY_A, DECL_A, OLD), plugins=other_plugins)
        bad_two = self.make_home("bad2", table(KEY_A, DECL_B, OLD), plugins=other_plugins)
        self.enable(good, stale, bad_one, bad_two)
        code, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(code, 0)
        results = results_by_name(out)
        self.assertEqual(results["bad1"], "skipped:fingerprint-error")
        self.assertEqual(results["bad2"], "skipped:fingerprint-error")
        self.assertEqual(results["stale"], "updated")

    def test_writer_between_check_and_swap_back_is_kept(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        config = stale / "config.toml"
        first = 'model = "first-writer"\n'
        second = 'model = "second-writer"\n'
        real_exchange = sync_mod.exchange
        calls = []

        def racing_exchange(dirfd, source, target):
            calls.append(target)
            if len(calls) == 2:
                (stale / target).write_text(second)
            return real_exchange(dirfd, source, target)

        def external_write(path):
            if Path(path).parent == stale:
                Path(path).write_text(first)

        with mock.patch.object(sync_mod, "before_swap", side_effect=external_write), \
                mock.patch.object(sync_mod, "exchange", side_effect=racing_exchange):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(results_by_name(out)["stale"], "busy")
        kept = [p.read_text() for p in stale.iterdir() if p.name.startswith("config.toml.ccl-hook-trust-sync")]
        self.assertIn(second, [config.read_text()] + kept)
        self.assertIn(first, [config.read_text()] + kept)

    def kept_files(self, home):
        return sorted(p for p in home.iterdir() if p.name.startswith(sync_mod.DISPLACED_PREFIX))

    def test_read_back_error_after_exchange_keeps_the_displaced_file(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        original = table(KEY_A, DECL_A, OLD)
        stale = self.make_home("stale", original)
        self.enable(trusted, stale)
        real_read = sync_mod.read_bytes

        def failing_read(dirfd, name):
            if name.startswith(sync_mod.TEMP_PREFIX):
                raise OSError(5, "injected read error")
            return real_read(dirfd, name)

        for _ in range(2):  # two failures must leave two files, never overwrite one
            (stale / "config.toml").write_text(original)
            with mock.patch.object(sync_mod, "read_bytes", side_effect=failing_read):
                _, out, _ = self.run_cli("sync", "--json")
            row = [r for r in json.loads(out)["homes"] if Path(r["home"]).name == "stale"][0]
            self.assertEqual(row["result"], "skipped:write-error")
            self.assertEqual(Path(row["kept"]).read_text(), original)
        self.assertEqual([p.read_text() for p in self.kept_files(stale)], [original, original])
        self.assertEqual([p for p in stale.iterdir() if p.name.startswith(sync_mod.TEMP_PREFIX)], [])

    def test_swap_back_error_keeps_the_other_writers_file(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        theirs = 'model = "written-by-codex"\n'
        real_exchange = sync_mod.exchange
        calls = []

        def failing_swap_back(dirfd, source, target):
            calls.append(target)
            if len(calls) == 2:
                raise OSError(5, "injected exchange error")
            return real_exchange(dirfd, source, target)

        def external_write(path):
            if Path(path).parent == stale:
                Path(path).write_text(theirs)

        with mock.patch.object(sync_mod, "before_swap", side_effect=external_write), \
                mock.patch.object(sync_mod, "exchange", side_effect=failing_swap_back):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(results_by_name(out)["stale"], "skipped:write-error")
        self.assertEqual([p.read_text() for p in self.kept_files(stale)], [theirs])

    def test_short_write_never_replaces_the_config(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        before = (stale / "config.toml").read_bytes()
        real_write = os.write
        calls = []

        def short_then_full_disk(fd, data):
            calls.append(fd)
            if len(calls) == 1:
                return real_write(fd, bytes(data[:5]))
            raise OSError(28, "No space left on device")

        with mock.patch.object(sync_mod.os, "write", side_effect=short_then_full_disk):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(results_by_name(out)["stale"], "skipped:write-error")
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertEqual([p for p in stale.iterdir() if p.name.startswith(".ccl-hook-trust-sync")], [])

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

    def test_home_replaced_after_read_is_never_written(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        original = (stale / "config.toml").read_bytes()
        unlisted = self.make_home("unlisted", table(KEY_A, DECL_A, OLD))
        for replacement in ("link", "directory"):
            moved = self.root / f"moved-{replacement}"

            def swap_home(home, replacement=replacement, moved=moved):
                if Path(home) == stale:
                    stale.rename(moved)
                    if replacement == "link":
                        stale.symlink_to(unlisted)
                    else:
                        stale.mkdir()
                        (stale / "config.toml").write_bytes(original)

            with mock.patch.object(sync_mod, "before_write", side_effect=swap_home):
                _, out, _ = self.run_cli("sync", "--json")
            self.assertEqual(results_by_name(out)["stale"], "skipped:home-moved")
            self.assertEqual((unlisted / "config.toml").read_bytes(), original)
            self.assertEqual((moved / "config.toml").read_bytes(), original)
            if replacement == "directory":
                self.assertEqual((stale / "config.toml").read_bytes(), original)
            if stale.is_symlink():
                stale.unlink()
            else:
                (stale / "config.toml").unlink()
                stale.rmdir()
            moved.rename(stale)

    def test_status_reports_stale_when_one_entry_of_a_market_is_old(self):
        home = self.make_home("mixed", table(KEY_A, DECL_A, self.current) + table(KEY_B, DECL_B, OLD))
        _, out, _ = self.run_cli("status", "--json", "--home", str(home))
        self.assertEqual(json.loads(out)["homes"][0]["state"], "stale")

    def test_enable_skips_a_missing_default_home(self):
        orca = self.user_home / ".config" / "orca" / "codex-accounts" / "acct" / "home"
        orca.mkdir(parents=True)
        (orca / "config.toml").write_text("")
        code, out, _ = self.run_cli("enable", "--yes")
        self.assertEqual(code, 0, out)
        consent = json.loads(sync_mod.paths(self.env)["consent"].read_text())
        self.assertEqual(consent["homes"], [str(orca.resolve())])

    # A6
    def test_external_write_between_read_and_exchange_is_restored(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        theirs = table(KEY_A, DECL_A, OLD) + 'model = "written-by-codex"\n'

        def external_write(path):
            if Path(path).parent == stale:
                Path(path).write_text(theirs)

        with mock.patch.object(sync_mod, "before_swap", side_effect=external_write):
            code, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(code, 0)
        self.assertEqual((stale / "config.toml").read_text(), theirs)
        self.assertEqual(results_by_name(out)["stale"], "busy")
        leftovers = [p.name for p in stale.iterdir() if p.name.startswith(".ccl-hook-trust-sync")]
        self.assertEqual(leftovers, [])

    def test_plain_rename_fallback_detects_external_write(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        self.enable(trusted, stale)
        theirs = 'model = "written-by-codex"\n'

        def external_write(path):
            if Path(path).parent == stale:
                Path(path).write_text(theirs)

        with mock.patch.object(sync_mod, "exchange", return_value=False), \
                mock.patch.object(sync_mod, "before_swap", side_effect=external_write):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual((stale / "config.toml").read_text(), theirs)
        self.assertEqual(results_by_name(out)["stale"], "busy")
        with mock.patch.object(sync_mod, "exchange", return_value=False):
            _, out, _ = self.run_cli("sync", "--json")
        self.assertEqual(results_by_name(out)["stale"], "updated")
        self.assertEqual(self.state(stale)[KEY_A]["trusted_content_hash"], self.current)

    # A8
    def test_status_reports_stale_when_every_home_holds_the_same_old_value(self):
        a = self.make_home("a", table(KEY_A, DECL_A, OLD))
        b = self.make_home("b", table(KEY_A, DECL_A, OLD))
        self.enable(a)
        code, out, _ = self.run_cli("status", "--json", "--home", str(a), "--home", str(b))
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertTrue(data["consent"])
        rows = {Path(r["home"]).name: r for r in data["homes"]}
        self.assertEqual((rows["a"]["state"], rows["a"]["covered"]), ("stale", True))
        self.assertEqual((rows["b"]["state"], rows["b"]["covered"]), ("stale", False))
        code, text, _ = self.run_cli("status", "--home", str(a))
        self.assertIn("consent: enabled", text)
        self.assertIn("stale", text)

    def test_status_after_sync_reports_in_sync_and_last_result(self):
        trusted = self.make_home("trusted", table(KEY_A, DECL_A, self.current))
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        empty = self.make_home("empty", 'model = "m"\n')
        bare = self.root / "bare"
        bare.mkdir()
        (bare / "config.toml").write_text("")
        self.enable(trusted, stale)
        self.run_cli("sync")
        _, out, _ = self.run_cli(
            "status", "--json", "--home", str(trusted), "--home", str(stale), "--home", str(empty), "--home", str(bare)
        )
        data = json.loads(out)
        rows = {Path(r["home"]).name: r["state"] for r in data["homes"]}
        self.assertEqual(rows, {"trusted": "in-sync", "stale": "in-sync", "empty": "no-approval", "bare": "no-plugin"})
        self.assertEqual(data["last_sync"]["status"], "synced")
        self.assertNotIn("sha256:", json.dumps(data["last_sync"]))

    def test_status_writes_nothing(self):
        stale = self.make_home("stale", table(KEY_A, DECL_A, OLD))
        before = (stale / "config.toml").read_bytes()
        self.run_cli("status", "--home", str(stale))
        self.assertEqual((stale / "config.toml").read_bytes(), before)
        self.assertFalse(sync_mod.paths(self.env)["consent"].exists())


if __name__ == "__main__":
    unittest.main()
