#!/usr/bin/env python3
"""Regression tests for the split Codex marketplace."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("build-codex-marketplace.py")


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


class ExportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.write(".codex-plugin/plugin.json", '{"name":"ccl-skills","skills":"./skills/"}')
        self.write("hooks/hooks.json", '{"hooks":{}}')
        self.write("hooks/start.sh", "#!/bin/sh\n")
        (self.repo / "hooks/start.sh").chmod(0o755)
        self.write("hooks/test_start.py", "test fixture")
        self.write("hooks/agy-bridge.py", "other host")
        for name in ("session-start", "session-policy", "stop-recheck", "subagent-start"):
            self.write(f"agent-context/{name}.md", name)
        self.write("scripts/owner-dispatch/owner-dispatch.sh", "runtime script")
        self.write("skills/example/SKILL.md", "canonical skill")
        self.write("skills/example/references/guide.md", "ordinary reference")
        self.commit()

    def write(self, path, value):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args],
                       cwd=self.repo, check=True, capture_output=True)

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "Fixture snapshot")

    def export(self, name, *, success=True):
        destination = self.root / name
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(destination)], cwd=self.repo,
            text=True, capture_output=True,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return destination, result.stderr

    def test_runtime_closure_and_independent_plugin_manifests(self):
        export, _ = self.export("out")
        market = json.loads((export / ".agents/plugins/marketplace.json").read_text())
        plugins = {p["name"]: export / p["source"]["path"] for p in market["plugins"]}
        self.assertEqual(set(plugins), {"ccl-skills", "ccl-hooks"})
        self.assertFalse((plugins["ccl-skills"] / "hooks").exists())
        runtime = plugins["ccl-hooks"]
        manifest = json.loads((runtime / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["hooks"], "./hooks/hooks.json")
        self.assertFalse(list((runtime / manifest["skills"]).rglob("SKILL.md")))
        self.assertEqual((runtime / "skills/example/SKILL.md").read_text(), "canonical skill")
        self.assertTrue((runtime / "agent-context/session-policy.md").is_file())
        # The Stop reminders name this file beside the installed hook.
        self.assertEqual((runtime / "agent-context/stop-recheck.md").read_text(), "stop-recheck")
        self.assertTrue((runtime / "scripts/owner-dispatch/owner-dispatch.sh").is_file())
        self.assertTrue((runtime / "hooks/start.sh").stat().st_mode & 0o100)
        for path in (".git", "hooks/test_start.py", "hooks/agy-bridge.py",
                     "skills/example/references/guide.md"):
            self.assertFalse((runtime / path).exists(), path)

    def test_reference_only_update_leaves_hook_bundle_identical(self):
        original = self.export("original")[0] / "plugins"
        self.write("skills/example/references/guide.md", "updated reference")
        self.commit()
        self.write("hooks/start.sh", "uncommitted runtime edit")
        updated = self.export("updated")[0] / "plugins"
        self.assertEqual(files(original / "ccl-hooks"), files(updated / "ccl-hooks"))
        self.assertNotEqual(files(original / "ccl-skills"), files(updated / "ccl-skills"))

    def test_canonical_skill_and_hook_edits_change_hook_bundle(self):
        original = self.export("original")[0] / "plugins/ccl-hooks"
        self.write("skills/example/SKILL.md", "updated canonical skill")
        self.commit()
        updated = self.export("updated")[0] / "plugins/ccl-hooks"
        self.assertNotEqual(files(original), files(updated))
        self.write("hooks/start.sh", "#!/bin/sh\nexit 0\n")
        self.commit()
        runtime = self.export("runtime")[0] / "plugins/ccl-hooks"
        self.assertNotEqual(files(updated), files(runtime))

    def test_existing_output_is_preserved(self):
        existing = self.root / "existing"
        existing.mkdir()
        (existing / "user-file").write_text("keep me")
        _, error = self.export(existing.name, success=False)
        self.assertIn("already exists", error)
        self.assertEqual(files(existing), {"user-file": b"keep me"})

    def test_non_regular_runtime_file_leaves_no_output(self):
        (self.repo / "hooks/link.sh").symlink_to("start.sh")
        self.commit()
        destination, error = self.export("invalid", success=False)
        self.assertIn("not a regular file", error)
        self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
