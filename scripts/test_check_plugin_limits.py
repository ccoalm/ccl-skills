#!/usr/bin/env python3
"""Regression tests for check-plugin-limits.py."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("check-plugin-limits.py")


def load():
    spec = importlib.util.spec_from_file_location("check_plugin_limits", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PluginLimitsTest(unittest.TestCase):
    def make_repo(self, files: dict[str, bytes]) -> Path:
        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "repo"
        root.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.track(root)
        return root

    def track(self, root: Path) -> None:
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)

    def run_script(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPT), str(root)], capture_output=True, text=True)

    def test_limits_match_what_orca_accepts(self) -> None:
        module = load()
        self.assertEqual((module.MAX_FILES, module.MAX_BYTES), (2000, 50 * 1024 * 1024))

    def test_warns_before_it_fails_on_the_number_of_files(self) -> None:
        module = load()
        root = self.make_repo({f"f{i}": b"x" for i in range(5)})
        for warn, limit, findings, warnings in ((6, 7, 0, 0), (5, 7, 0, 1), (4, 5, 0, 1), (3, 4, 1, 0)):
            with self.subTest(warn=warn, limit=limit):
                found = module.check(root, warn_files=warn, max_files=limit)
                self.assertEqual((len(found[0]), len(found[1])), (findings, warnings), found)

    def test_warns_before_it_fails_on_the_size(self) -> None:
        module = load()
        root = self.make_repo({"a": b"x" * 60, "b": b"x" * 40})
        for warn, limit, findings, warnings in ((101, 200, 0, 0), (100, 200, 0, 1), (90, 100, 0, 1), (90, 99, 1, 0)):
            with self.subTest(warn=warn, limit=limit):
                found = module.check(root, warn_bytes=warn, max_bytes=limit)
                self.assertEqual((len(found[0]), len(found[1])), (findings, warnings), found)

    def test_untracked_files_do_not_count(self) -> None:
        root = self.make_repo({"a": b"x"})
        (root / "specs").mkdir()
        (root / "specs/plan.md").write_text("draft\n", encoding="utf-8")
        result = self.run_script(root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("plugin_limits_ok: 1 files", result.stdout)

    def test_reads_what_git_commits_not_the_working_tree(self) -> None:
        root = self.make_repo({"specs/plan.md": b"plan\n", "tool": b"\x00\x01"})
        (root / "specs/plan.md").unlink()
        (root / "tool").write_bytes(b"text\n")
        result = self.run_script(root)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("plugin-record: specs/plan.md", result.stdout)
        self.assertIn("plugin-binary: tool", result.stdout)

    def test_checks_the_whole_repository_from_a_subfolder(self) -> None:
        root = self.make_repo({"specs/plan.md": b"plan\n", "docs/a.md": b"a\n"})
        for folder in ("docs", "specs"):
            with self.subTest(folder=folder):
                result = self.run_script(root / folder)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("plugin-record: specs/plan.md", result.stdout)

    def test_finds_binary_data_and_records_that_are_harder_to_see(self) -> None:
        root = self.make_repo({"tool": b"x" * 9000 + b"\x00", "Specs/plan.md": b"plan\n"})
        result = self.run_script(root)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("plugin-binary: tool", result.stdout)
        self.assertIn("plugin-record: Specs/plan.md", result.stdout)

    def test_rejects_a_submodule(self) -> None:
        root = self.make_repo({"a": b"x"})
        entry = "160000," + "1" * 40 + ",vendored"
        subprocess.run(["git", "-C", str(root), "update-index", "--add", "--cacheinfo", entry], check=True)
        result = self.run_script(root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("plugin-submodule: vendored", result.stdout)

    def test_runs_without_its_folder_on_the_python_path(self) -> None:
        root = self.make_repo({"a": b"x"})
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), str(root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_a_record_in_specs_and_says_where_it_goes(self) -> None:
        root = self.make_repo({"specs/round/plan.md": b"plan\n", "docs/specs/other.md": b"fine\n"})
        result = self.run_script(root)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("specs/round/plan.md", result.stdout)
        self.assertNotIn("docs/specs/other.md", result.stdout)
        self.assertIn("docs/release-notes/", result.stdout)

    def test_rejects_symlinks_and_binaries_but_not_images_and_web_fonts(self) -> None:
        binary = b"\x00\x01"
        root = self.make_repo(
            {"a.png": binary, "a.woff2": binary, "A.JPG": binary, "tool": binary, "a.ttf": binary, "a.zip": binary}
        )
        os.symlink("a.png", root / "link.png")
        self.track(root)
        result = self.run_script(root)
        self.assertEqual(result.returncode, 1, result.stdout)
        refused = {line.split(": ")[1] for line in result.stdout.splitlines() if line.startswith("plugin-")}
        self.assertEqual(refused, {"tool", "a.ttf", "a.zip", "link.png"})

    def test_a_filename_cannot_forge_a_line(self) -> None:
        root = self.make_repo({"specs/a\nplugin_limits_ok: 1 files": b"x"})
        result = self.run_script(root)
        self.assertEqual(result.returncode, 1)
        self.assertFalse([line for line in result.stdout.splitlines() if line.startswith("plugin_limits_ok")])

    def test_fails_outside_a_repository(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_script(Path(tmp))
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("plugin_limits_ok", result.stdout)

    def test_this_repository_is_within_the_limits(self) -> None:
        result = self.run_script(SCRIPT.parent.parent)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
