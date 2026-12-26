#!/usr/bin/env python3
"""Run actual Make targets with disposable Git repositories, host profiles and CLI shims."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MARKETS = (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json")
URL = "https://github.com/ccoalm/ccl-skills.git"
SSH = "git@github.com:ccoalm/ccl-skills.git"


class StableUpdates(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="stable fixture ")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.origin, self.repo, self.home, self.bin = [root / n for n in ("origin", "checkout", "home", "bin")]
        self.calls = root / "calls"
        self.env = dict(PATH=f"{self.bin}:/usr/bin:/bin", HOME=str(self.home),
                        GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")
        for directory in (self.origin, self.repo, self.home, self.bin):
            directory.mkdir()
        for name in ("Makefile", "scripts/install.sh", "scripts/install-opencode.sh", *MARKETS):
            dst = self.repo / name
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy(ROOT / name, dst)
        for script in ROOT.glob("scripts/stable-*.py"):
            shutil.copy(script, self.repo / "scripts")
        self.shim("git", f"""#!/bin/bash
for arg in "$@"; do
 if [ "$arg" = {URL} ]; then printf '%s\\n' "$*" >> '{root}/network'; fi
done
export GIT_ALLOW_PROTOCOL=file
exec '{shutil.which("git")}' -c 'url.{self.origin}.insteadOf={URL}' -c 'url.{self.origin}.insteadOf={SSH}' "$@"
""")
        self.shim("opencode", "#!/bin/bash\necho 'opencode v2.4.4'\n")
        for directory in (self.origin, self.repo):
            self.git(directory, "init", "-q", "-b", "main")
            for name in MARKETS:
                dest = directory / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                data = json.loads((ROOT / name).read_text())
                data["plugins"][0]["source"].pop("ref", None)
                dest.write_text(json.dumps(data))
            (directory / "scripts").mkdir(exist_ok=True)
            (directory / "scripts/install-dsh.sh").write_text(
                f'echo "dsh $1 $(git rev-parse HEAD)" >> "{self.calls}"\n')
            for name in ("packages/opencode-plugin/ccl-skills.ts", "packages/opencode-plugin/commands/ccl-example.md",
                         "skills/example/SKILL.md", "agent-context/session-start.md", "agent-context/session-policy.md",
                         "agent-context/stop-recheck.md", "agent-context/subagent-start.md", "hooks/host-input.py",
                         "hooks/host_input_paths.py", "hooks/host_input_prose.py", "hooks/host_input_records.py",
                         "hooks/hooks.json", "hooks/skill-loading.py", "hooks/hazard_cards.py", "hooks/sample.sh",
                         "hooks/merge-guard-grant.py",
                         "scripts/owner-dispatch/owner-dispatch.sh"):
                path = directory / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text("local" if directory == self.repo else "release")
            shutil.copy(ROOT / "scripts/install-opencode.sh", directory / "scripts")
            path = directory / "packages/ccl-skills-npm/package.json"
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(json.dumps({"name": "@ccoalm/ccl-skills", "version": "1.2.3"}))
            self.commit(directory)
        self.sha = self.git(self.origin, "rev-parse", "HEAD")
        self.git(self.origin, "branch", "stable")
        self.git(self.origin, "tag", "ccl-skills-v1.2.3")
        (self.origin / "skills/example/SKILL.md").write_text("main ahead")
        self.commit(self.origin)
        self.skill = self.home / ".config/opencode/skills/example/SKILL.md"

    def shim(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o755)

    def git(self, directory, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               *args], cwd=directory, env=self.env, capture_output=True,
                              check=True, text=True, timeout=10).stdout.strip()

    def commit(self, directory):
        self.git(directory, "add", ".")
        self.git(directory, "commit", "-qm", "fixture")

    def make(self, target, success=True, branch=None):
        result = subprocess.run(["make", target, *([] if branch is None else ["BRANCH=" + branch])], env=self.env, cwd=self.repo,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def activate(self):
        for name in MARKETS:
            path = self.repo / name
            data = json.loads(path.read_text())
            data["plugins"][0]["source"]["ref"] = "stable"
            path.write_text(json.dumps(data))

    def test_branch_is_one_update_in_the_existing_installation(self):
        self.activate()
        self.make("update")
        before = self.git(self.repo, "status", "-sb")
        tip = self.git(self.origin, "rev-parse", "main")
        self.git(self.origin, "branch", "topic/test")
        self.assertIn(tip, self.make("update", branch="main"))
        self.assertEqual(self.skill.read_text(), "main ahead")
        self.assertIn(f"dsh update {tip}", self.calls.read_text())
        self.assertIn("topic/test", self.make("update-opencode-no-agent", branch="topic/test"))
        self.env.update(BRANCH="main", CCL_UPDATE_BRANCH="main")
        self.make("update")
        self.assertEqual(self.skill.read_text(), "release")
        self.assertEqual(before, self.git(self.repo, "status", "-sb"))
        self.skill.write_text("personal")
        self.make("update", False, "main")
        self.assertEqual(self.skill.read_text(), "personal")

    def test_dsh_restores_lower_release_after_testing_main(self):
        self.activate()
        (self.bin / "node").symlink_to(shutil.which("node"))
        self.shim("dsh", """#!/bin/sh
echo "- id: test
  name: '@deepseek-ai/dsh-skill'"
echo "- id: test
  name: '@deepseek-ai/dsh-skill-filesystem'"
""")
        skill = "skills/example/SKILL.md"
        package = "packages/ccl-skills-npm/package.json"
        for repo in (self.repo, self.origin):
            for name in ("scripts/install-dsh.sh", "packages/ccl-skills-npm/src/dsh-skills.mjs"):
                (repo / name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copy(ROOT / name, repo / name)
            (repo / skill).write_text("---\nname: example\n---\nrelease")
            self.commit(repo)
        self.git(self.origin, "branch", "-f", "stable")
        self.git(self.origin, "tag", "-f", "ccl-skills-v1.2.3")
        metadata = json.loads((self.origin / package).read_text())
        metadata["version"] = "1.3.0"
        (self.origin / package).write_text(json.dumps(metadata))
        (self.origin / skill).write_text("---\nname: example\n---\npreview")
        self.commit(self.origin)
        self.make("install-dsh")
        installed = self.home / ".dsh" / skill
        self.make("update", branch="main")
        self.assertTrue(installed.read_text().endswith("preview"))
        self.make("update")
        self.assertTrue(installed.read_text().endswith("release"))
        receipt = self.home / ".dsh/ccl-skills-git/install-receipt.json"
        self.assertEqual(json.loads(receipt.read_text())["version"], "1.2.3")
        # A normal higher-version install must still reject an accidental downgrade.
        (self.repo / package).write_text(json.dumps(metadata))
        self.commit(self.repo)
        self.make("update-local")
        self.assertIn("refusing downgrade", self.make("update", False))

    def test_linked_home_explains_how_to_retry(self):
        alias = self.home.with_name("linked-home")
        alias.symlink_to(self.home)
        self.env["HOME"] = str(alias)
        self.assertIn("physical HOME", self.make("update", False))
        self.assertFalse(self.calls.exists())

    def test_branch_fails_closed_before_installation(self):
        for branch in ("", "missing", "-x", "../main", "ccl-skills-v1.2.3",
                       "main;touch bad", "$(shell touch bad)", "a..b", "main@{1}"):
            with self.subTest(branch=branch):
                self.make("update", False, branch)
                self.assertFalse((self.repo / "bad").exists())
                self.assertFalse(self.skill.exists())
                self.assertFalse(self.calls.exists())
        self.git(self.origin, "tag", "-f", "ccl-skills-v1.2.3")
        self.make("update", False, "stable")
        self.assertFalse(self.skill.exists())

    def test_either_tag_name_on_the_stable_commit_is_a_release(self):
        self.activate()
        main = self.git(self.origin, "rev-parse", "main")
        # The commit of each name, or None for no tag. v0.28.0 is on another commit than its release.
        for new, old, success in ((self.sha, None, True), (None, self.sha, True), (self.sha, self.sha, True),
                                  (main, self.sha, True), (None, None, False), (main, None, False),
                                  (None, main, False), (main, main, False)):
            for annotate in ([], ["-a", "-m", "release"]):
                with self.subTest(new=new, old=old, annotate=annotate):
                    for name, commit in (("v1.2.3", new), ("ccl-skills-v1.2.3", old)):
                        if self.git(self.origin, "tag", "--list", name):
                            self.git(self.origin, "tag", "-d", name)
                        if commit:
                            self.git(self.origin, "tag", *annotate, name, commit)
                    shutil.rmtree(self.home / ".config", ignore_errors=True)
                    self.make("update-opencode-no-agent", success)
                    self.assertEqual(self.skill.exists(), success)

    def test_activation_requires_verified_tag_and_both_catalogs(self):
        self.git(self.origin, "tag", "-f", "ccl-skills-v1.2.3")
        original = [(self.repo / name).read_bytes() for name in MARKETS]
        self.make("prepare-stable-marketplaces", False)
        self.assertEqual(original, [(self.repo / name).read_bytes() for name in MARKETS])
        self.git(self.origin, "tag", "-fa", "ccl-skills-v1.2.3", self.sha, "-m", "release")
        self.make("prepare-stable-marketplaces")
        self.make("prepare-stable-marketplaces")
        for name in MARKETS:
            source = json.loads((self.repo / name).read_text())["plugins"][0]["source"]
            self.assertEqual(source, {"url": URL, "ref": "stable", "source": "url"})

    def test_release_source_isolated_and_retries_do_not_touch_unchanged_files(self):
        self.activate()
        (self.repo / "skills/example/SKILL.md").write_text("uncommitted")
        before = self.git(self.repo, "status", "-sb")
        self.assertIn(self.sha, self.make("update"))
        self.assertEqual(before, self.git(self.repo, "status", "-sb"))
        self.assertEqual(self.skill.read_text(), "release")
        self.assertEqual(self.calls.read_text(), f"dsh update {self.sha}\n")
        self.assertFalse((self.home / ".agents").exists())
        self.assertEqual((self.home.parent / "network").read_text().count("refs/heads/stable"), 1)
        inode = self.skill.stat().st_ino
        self.make("update-opencode-no-agent")
        self.assertEqual(self.skill.stat().st_ino, inode)
        self.make("update-opencode")
        self.assertEqual((self.home / ".agents/skills/example/SKILL.md").read_text(), "release")

    def test_branch_commands_retire_safely_and_can_be_reinstalled(self):
        self.activate()
        (self.origin / "packages/opencode-plugin/commands/ccl-new.md").write_text("preview")
        self.commit(self.origin)
        self.make("update-opencode", branch="main")
        command = self.home / ".config/opencode/commands/ccl-new.md"
        personal = command.with_name("ccl-personal.md")
        personal.write_text("personal")
        command.write_text("edited")
        self.make("update-opencode-no-agent", False)
        self.assertEqual(command.read_text(), "edited")
        self.assertEqual(self.skill.read_text(), "main ahead")
        command.write_text("preview")
        self.make("update-opencode-no-agent")
        self.assertFalse(command.exists())
        self.assertEqual(personal.read_text(), "personal")
        self.assertEqual((self.home / ".agents/skills/example/SKILL.md").read_text(), "main ahead")
        saved, = self.home.glob(".ccl-skills-retired-*/.config/opencode/commands/ccl-new.md")
        self.assertEqual(saved.read_text(), "preview")
        self.make("update-opencode", branch="main")
        self.assertEqual(command.read_text(), "preview")

    def test_dropped_skills_are_backed_up_only_when_unchanged_and_in_scope(self):
        self.make("update-opencode")
        old = self.repo / "skills/example"
        old.rename(old.with_name("renamed"))
        self.commit(self.repo)
        self.skill.write_text("personal")
        self.make("update-opencode-no-agent", False)
        self.assertEqual(self.skill.read_text(), "personal")
        self.skill.write_text("local")
        self.make("update-opencode-no-agent")
        self.assertFalse(self.skill.exists())
        self.assertTrue((self.home / ".agents/skills/example").exists())
        self.assertEqual(len(list(self.home.glob(".ccl-skills-retired-*/.config/opencode/skills/example/SKILL.md"))), 1)
        self.make("update-opencode")
        self.assertFalse((self.home / ".agents/skills/example").exists())

    def test_branch_updates_the_native_plugin_and_keeps_catalogue_pins(self):
        profile = self.home / ".claude"
        market = profile / "plugins/marketplaces/ccl-skills"
        (market / ".claude-plugin").mkdir(parents=True)
        self.activate()
        shutil.copy(self.repo / MARKETS[0], market / MARKETS[0])
        registration = profile / "registration"
        entry = dict(source="git", url=URL, name="ccl-skills", installLocation=str(market))
        registration.write_text(json.dumps([entry]))
        plugin = profile / "installed"
        cache = profile / "plugins/cache/ccl-skills/ccl-skills"
        def record(commit):
            version = commit[:12]
            path = cache / version
            path.mkdir(parents=True)
            return json.dumps([dict(id="ccl-skills@ccl-skills", version=version,
                                    enabled=True, scope="user", installPath=str(path))])
        plugin.write_text(record(self.sha))
        tip = self.git(self.origin, "rev-parse", "main")
        updated = record(tip)
        self.shim("claude", f"""#!/bin/bash
set -eu
case "$*" in
  'plugin marketplace list --json') cat '{registration}' ;;
  'plugin list --json') cat '{plugin}' ;;
  'plugin update ccl-skills@ccl-skills')
    [[ $GIT_ALLOW_PROTOCOL == file ]]
    sha=$('{shutil.which("git")}' ls-remote {URL} refs/heads/stable | cut -f1)
    [[ $sha == {tip} ]]
    echo '{updated}' > '{plugin}' ;;
  *) exit 42 ;;
esac
""")
        self.assertIn(f"[claude] updated {tip}", self.make("update", branch="main"))
        self.assertEqual(json.loads(registration.read_text()), [entry])
        entry["ref"] = "my-version"
        registration.write_text(json.dumps([entry]))
        self.assertIn("explicit pin retained", self.make("update", branch="stable"))
        self.assertEqual(json.loads(plugin.read_text()), json.loads(updated))

    def fake_codex(self, registration="", source=URL):
        """A stand-in with the behavior measured in Codex 0.179.0.

        A second registration of the same name from another source or branch is
        refused. Registering stores no revision. An upgrade, also the one at every start of Codex, installs the
        plugin again unless the stored revision is the current one.
        """
        self.activate()
        for name in MARKETS:
            shutil.copy(self.repo / name, self.origin / name)
        self.git(self.origin, "commit", "-qam", "fixture", "--allow-empty")
        self.sha = self.git(self.origin, "rev-parse", "HEAD")
        self.git(self.origin, "branch", "-f", "stable")
        self.git(self.origin, "tag", "-f", "ccl-skills-v1.2.3")
        self.profile = self.home / ".codex"
        shutil.rmtree(self.profile, ignore_errors=True)
        self.profile.mkdir()
        self.config = self.profile / "config.toml"
        self.snapshot = self.profile / "plugins/cache/ccl-skills/ccl-skills/local"
        self.codex_calls = self.profile / "calls"
        market = self.profile / ".tmp/marketplaces/ccl-skills"
        self.shim("codex", f"""#!/usr/bin/env python3
import json, re, shutil, subprocess, sys
from pathlib import Path
home, origin = Path({str(self.profile)!r}), {str(self.origin)!r}
config, root = home / "config.toml", Path({str(market)!r})
cache, record = Path({str(self.snapshot)!r}), root / ".codex-marketplace-install.json"
args = [a for a in sys.argv[1:] if a not in ("--no-daemon", "plugin", "--json")]
call = " ".join(args)
text = config.read_text() if config.exists() else ""
found = re.search(r'(?ms)^\\[marketplaces.ccl-skills\\]\\n.*?(?=^\\[|\\Z)', text)
entry = dict(re.findall(r'(\\w+) = "(.*)"', found[0])) if found else {{}}

def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout.strip()

def install():
    shutil.rmtree(cache, ignore_errors=True)
    git("clone", "-q", "-b", "stable", origin, str(cache))

if not call.startswith(("marketplace list", "list")):
    with open(home / "calls", "a") as log:
        print(call, file=log)
fail = home / "fail"
if fail.exists() and call in fail.read_text().splitlines():
    sys.exit(1)
if args[:2] == ["marketplace", "list"]:
    row = dict(name="ccl-skills", root=str(root),
               marketplaceSource=dict(sourceType="git", source=entry.get("source")))
    print(json.dumps(dict(marketplaces=[row] if entry else [])))
elif args[0] == "list":
    catalog = json.loads((root / {MARKETS[1]!r}).read_text())
    row = dict(pluginId="ccl-skills@ccl-skills", enabled=True, version="local",
               source=dict(catalog["plugins"][0]["source"], source="git"))
    print("broken" if (home / "broken-list").exists() else
          json.dumps(dict(installed=[row] if cache.exists() else [])))
elif args[:2] == ["marketplace", "remove"]:
    config.write_text(text.replace(found[0], ""))
    shutil.rmtree(root)
    if fail.exists() and "halfway" in fail.read_text():
        sys.exit(1)
elif args[:2] == ["marketplace", "add"]:
    ref = args[args.index("--ref") + 1] if "--ref" in args else None
    if entry:
        sys.exit("already added from a different source" if (entry["source"], entry.get("ref")) != (args[2], ref) else 0)
    git("clone", "-q", *(["-b", ref] if ref else []), origin, str(root))
    with open(config, "a") as out:
        print('[marketplaces.ccl-skills]', 'source_type = "git"', f'source = "{{args[2]}}"',
              *([f'ref = "{{ref}}"'] if ref else []), sep=chr(10), file=out)
elif args[0] == "add":
    install()
elif entry:  # "marketplace upgrade" and the start of Codex
    now = git("-C", origin, "rev-parse", entry.get("ref", "main"))
    if not record.exists() or json.loads(record.read_text())["revision"] != now:
        git("-C", str(root), "fetch", "-q", origin, now)
        git("-C", str(root), "checkout", "-q", now)
        if cache.exists():
            install()
        record.write_text(json.dumps(dict(ref_name=entry.get("ref"), revision=now)))
""")
        if registration is not None:
            self.config.write_text('[marketplaces.ccl-skills]\nsource_type = "git"\n'
                                   f'source = "{source}"\n{registration}\n[other]\nkeep = 1\n')
            self.git(self.origin, "clone", "-q", str(self.origin), str(market))
            self.git(self.origin, "clone", "-q", "-b", "stable", str(self.origin), str(self.snapshot))
            (market / ".codex-marketplace-install.json").write_text(
                json.dumps(dict(ref_name=None, revision=self.sha)))

    def codex_start_reinstalls(self):
        # Codex drops the approval of the hooks whenever it installs the plugin again.
        marker = self.snapshot / ".git/approved"
        marker.touch()
        subprocess.run([str(self.bin / "codex"), "start"], env=self.env, check=True, capture_output=True, timeout=20)
        return not marker.exists()

    def merge_to_main(self):
        self.git(self.origin, "commit", "-qm", "merged later", "--allow-empty")

    def test_update_moves_a_codex_registration_without_a_branch_to_stable(self):
        for source in (URL, SSH):
            with self.subTest(source=source):
                self.fake_codex(source=source)
                self.merge_to_main()
                output = self.make("update")
                self.assertIn(f"[codex] updated {self.sha}", output)
                self.assertIn("approve the hooks", output)
                config = self.config.read_text()
                self.assertIn(f'source = "{source}"\nref = "stable"', config)
                self.assertIn("[other]\nkeep = 1", config)
                self.assertFalse(self.codex_start_reinstalls(), "the first start after the switch")
                self.merge_to_main()
                self.assertFalse(self.codex_start_reinstalls(), "a merge to main without a release")
                self.codex_calls.unlink()
                self.assertIn(f"[codex] current {self.sha}\n", self.make("update"))
                self.assertFalse(self.codex_calls.exists(), "nothing left to change")

    def test_first_start_after_a_new_codex_installation_does_not_reinstall(self):
        self.fake_codex(registration=None)
        self.assertIn(f"[codex] updated {self.sha}", self.make("install"))
        self.assertIn('ref = "stable"', self.config.read_text())
        self.assertFalse(self.codex_start_reinstalls())

    def test_codex_registrations_with_own_settings_are_left_alone(self):
        for setting in ('ref = "main"', 'ref = "mine"', 'sparse_paths = ["skills"]', 'auto_update = false'):
            with self.subTest(setting=setting):
                self.fake_codex(registration=setting + "\n")
                config = self.config.read_text()
                self.assertIn(f"[codex] current {self.sha}", self.make("update"))
                self.assertEqual(self.config.read_text(), config)
                self.assertFalse(self.codex_calls.exists())

    def test_branch_runs_and_changed_plugin_files_leave_the_codex_registration_alone(self):
        self.fake_codex()
        config = self.config.read_text()
        self.make("update", branch="stable")
        self.assertEqual(self.config.read_text(), config)
        (self.snapshot / "mine.txt").write_text("mine")
        self.assertIn("modified or unreadable snapshot", self.make("update", False))
        self.assertEqual(self.config.read_text(), config)
        self.assertEqual((self.snapshot / "mine.txt").read_text(), "mine")
        shutil.rmtree(self.snapshot)
        self.assertIn("missing plugin installation", self.make("update", False))
        self.assertEqual(self.config.read_text(), config)

    def test_failed_switch_restores_the_codex_registration(self):
        self.fake_codex()
        add = f"marketplace add {URL}"
        (self.profile / "fail").write_text(f"{add} --ref stable\n")
        self.assertIn("registered as before", self.make("update", False))
        self.assertIn(f'source = "{URL}"', self.config.read_text())
        self.assertNotIn("ref =", self.config.read_text())
        (self.profile / "fail").write_text(f"{add} --ref stable\n{add}\n")
        self.assertIn(f"codex plugin marketplace add {URL} --ref stable", self.make("update", False))
        self.assertTrue(self.snapshot.exists())

    def test_removal_that_fails_halfway_restores_the_codex_registration(self):
        self.fake_codex()
        add = f"marketplace add {URL}"
        (self.profile / "fail").write_text(f"halfway\n{add} --ref stable\n")
        self.assertIn("registered as before", self.make("update", False))
        self.assertIn(f'source = "{URL}"', self.config.read_text())

    def test_next_update_completes_a_codex_switch_whose_upgrade_failed(self):
        self.fake_codex()
        (self.profile / "fail").write_text("marketplace upgrade ccl-skills\n")
        self.make("update", False)
        (self.profile / "fail").unlink()
        self.assertIn("approve the hooks", self.make("update"))
        self.assertIn('ref = "stable"', self.config.read_text())
        self.assertFalse(self.codex_start_reinstalls())
        self.assertIn(f"[codex] current {self.sha}\n", self.make("update"))

    def test_changed_codex_plugin_without_a_marketplace_is_kept(self):
        self.fake_codex()
        subprocess.run([str(self.bin / "codex"), "plugin", "marketplace", "remove", "ccl-skills"],
                       env=self.env, check=True, timeout=20)
        (self.snapshot / "mine.txt").write_text("mine")
        self.assertIn("modified or unreadable snapshot", self.make("install", False))
        self.assertFalse(self.codex_start_reinstalls())
        self.assertEqual((self.snapshot / "mine.txt").read_text(), "mine")
        (self.snapshot / "mine.txt").unlink()
        self.assertIn("approve the hooks", self.make("install"))

    def test_registration_over_an_unchecked_codex_plugin_is_taken_back(self):
        self.fake_codex()
        remove = [str(self.bin / "codex"), "plugin", "marketplace", "remove", "ccl-skills"]
        subprocess.run(remove, env=self.env, check=True, timeout=20)
        (self.profile / "broken-list").touch()
        self.make("install", False)
        self.assertNotIn("marketplaces.ccl-skills", self.config.read_text())
        (self.profile / "broken-list").unlink()
        (self.snapshot / "mine.txt").write_text("mine")
        (self.profile / "fail").write_text("marketplace remove ccl-skills\n")
        output = self.make("install", False)
        self.assertIn("modified or unreadable snapshot", output)
        self.assertIn("codex plugin marketplace remove ccl-skills", output)

    def test_unreachable_source_leaves_the_codex_registration_alone(self):
        self.fake_codex(source=SSH)
        config = self.config.read_text()
        (self.bin / "git").rename(self.bin / "real-git")
        self.shim("git", f"""#!/bin/bash
[[ "$*" != *ls-remote*{SSH}* ]] || exit 128
exec '{self.bin}/real-git' "$@"
""")
        self.assertIn("cannot reach", self.make("update", False))
        self.assertEqual(self.config.read_text(), config)
        self.assertFalse(self.codex_calls.exists())

    def test_codex_removal_that_changes_nothing_keeps_the_registration(self):
        self.fake_codex()
        config = self.config.read_text()
        (self.profile / "fail").write_text(f"marketplace remove ccl-skills\nmarketplace add {URL} --ref stable\n")
        self.assertIn("registered as before", self.make("update", False))
        self.assertEqual(self.config.read_text(), config)

    def test_update_refreshes_a_codex_marketplace_that_is_behind_the_plugin(self):
        self.fake_codex()
        self.make("update")
        record = self.profile / ".tmp/marketplaces/ccl-skills/.codex-marketplace-install.json"
        record.write_text(json.dumps(dict(ref_name="stable", revision="0" * 40)))
        self.assertIn("approve the hooks", self.make("update"))
        self.assertFalse(self.codex_start_reinstalls())

    def test_update_moves_a_codex_registration_with_an_old_catalog(self):
        self.fake_codex()
        path = self.profile / ".tmp/marketplaces/ccl-skills" / MARKETS[1]
        data = json.loads(path.read_text())
        del data["plugins"][0]["source"]["ref"]
        path.write_text(json.dumps(data))
        self.assertIn(f"[codex] updated {self.sha}", self.make("update"))
        self.assertIn('ref = "stable"', self.config.read_text())

    def test_codex_registration_stays_when_its_settings_cannot_be_read(self):
        spec = importlib.util.spec_from_file_location("stable_update", ROOT / "scripts/stable-update.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.fake_codex()
        self.assertTrue(module.names_no_branch(self.profile))
        module.tomllib, reader = None, module.tomllib
        self.assertFalse(module.names_no_branch(self.profile), "Python older than 3.11")
        module.tomllib = reader
        self.config.write_text("broken = [")
        self.assertFalse(module.names_no_branch(self.profile))
        self.config.unlink()
        self.assertFalse(module.names_no_branch(self.profile))

    def test_existing_ssh_marketplace_preserves_transport_and_settings(self):
        profile = self.home / ".claude"
        catalog = profile / "plugins/marketplaces/ccl-skills"
        (catalog / ".claude-plugin").mkdir(parents=True)
        self.activate()
        shutil.copy(self.repo / MARKETS[0], catalog / MARKETS[0])
        installed = profile / "plugins/cache/ccl-skills/ccl-skills" / self.sha[:12]
        installed.mkdir(parents=True)
        (profile / "skills").mkdir()
        (profile / "skills/example").symlink_to("/example/ccoalm/ccl-skills/skills/example")
        settings = profile / "settings.json"
        settings.write_text('{"existing":1}')
        self.env["GIT_ALLOW_PROTOCOL"] = "ssh:https"
        source = "git@github.com:ccoalm/ccl-skills.git"
        market = [{"source":"git", "url":source, "name":"ccl-skills", "installLocation":str(catalog)}]
        plugin = [{"id":"ccl-skills@ccl-skills", "version":self.sha[:12], "enabled":True,
                   "scope":"user", "installPath":str(installed)}]
        self.shim("claude", f"""#!/bin/bash
[[ $GIT_ALLOW_PROTOCOL == ssh:https ]] || exit 41
case "$*" in
  'plugin marketplace list --json') echo '{json.dumps(market)}' ;;
  'plugin marketplace update ccl-skills') exit 0 ;;
  'plugin list --json') echo '{json.dumps(plugin)}' ;;
  *) exit 42 ;;
esac
""")
        self.assertIn("symlink", self.make("install"))
        data = json.loads(settings.read_text())
        self.assertEqual(data["existing"], 1)
        entry = data["extraKnownMarketplaces"]["ccl-skills"]
        self.assertEqual(entry["source"]["url"], source)
        self.assertIs(entry["autoUpdate"], True)

    def test_dirty_files_and_foreign_installations_are_preserved(self):
        self.activate()
        self.make("update-opencode-no-agent")
        self.skill.write_text("personal")
        self.make("update", False)
        self.assertEqual(self.skill.read_text(), "personal")
        self.assertIn(f"dsh update {self.sha}", self.calls.read_text())

    def test_no_receipt_no_overwrite(self):
        self.activate()
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text("foreign")
        self.make("update-opencode-no-agent", False)
        self.assertEqual(self.skill.read_text(), "foreign")

    def test_migration_validates_old_git_bytes_and_retains_compat_inventory(self):
        (self.repo / "packages/opencode-plugin/commands/ccl-old.md").write_text("old")
        self.commit(self.repo)
        subprocess.run(["bash", "scripts/install-opencode.sh"], cwd=self.repo, env=self.env,
                       check=True, capture_output=True, timeout=20)
        self.activate()
        retired = self.home / ".config/opencode/commands/ccl-old.md"
        retired.write_text("personal")
        self.assertIn("modified retired command", self.make("update-opencode", False))
        self.assertEqual(retired.read_text(), "personal")
        retired.write_text("old")
        self.make("update-opencode")
        self.assertFalse(retired.exists())
        receipt = self.home / ".config/opencode/ccl-skills/install-manifest.json"
        inventory = json.loads(receipt.read_text())["git_inventory"]
        self.assertIn(".agents/skills/example", inventory)
        self.assertEqual(self.skill.read_text(), "release")
        self.make("update-opencode-no-agent")
        self.assertEqual(json.loads(receipt.read_text())["git_inventory"], inventory)

    def test_migration_preserves_edited_legacy_assets(self):
        subprocess.run(["bash", "scripts/install-opencode.sh"], cwd=self.repo, env=self.env,
                       check=True, capture_output=True, timeout=20)
        self.skill.write_text("edited")
        self.activate()
        self.make("update-opencode", False)
        self.assertEqual(self.skill.read_text(), "edited")
        self.assertEqual((self.home / ".agents/skills/example/SKILL.md").read_text(), "local")

    def test_symlink_and_npm_are_never_replaced(self):
        self.activate()
        base = self.home / ".config/opencode"
        base.mkdir(parents=True)
        (base / "skills").symlink_to(self.home)
        self.make("update-opencode", False)
        self.assertFalse((self.home / "example").exists())
        (base / "skills").unlink()
        (base / "ccl-skills-npm").mkdir()
        self.make("update-opencode", False)
        self.assertFalse(self.skill.exists())

    def test_activation_cannot_replace_a_pin(self):
        path = self.repo / MARKETS[0]
        data = json.loads(path.read_text())
        data["plugins"][0]["source"]["ref"] = "release"
        path.write_text(json.dumps(data))
        self.make("prepare-stable-marketplaces", False)
        self.assertEqual(json.loads(path.read_text()), data)

    def test_missing_stable_does_not_fall_back(self):
        self.git(self.origin, "branch", "-D", "stable")
        self.activate()
        self.make("update", False)
        self.assertFalse(self.skill.exists())
        self.assertFalse(self.calls.exists())

    def test_transition_and_explicit_checkout(self):
        self.git(self.origin, "branch", "-D", "stable")
        self.make("update")
        self.assertEqual(self.skill.read_text(), "local")
        self.activate()
        self.make("update-local")
        self.make("install-dsh")
        self.assertIn("dsh install", self.calls.read_text())
        self.assertFalse((self.home.parent / "network").exists())


if __name__ == "__main__":
    unittest.main()
