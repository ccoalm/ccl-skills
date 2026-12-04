#!/usr/bin/env python3
"""Regression tests for the diff-first runner's scratch-directory cleanup.

A scratch directory in the runner's review cache names the process that made
it, and the next run removes it only once that process is gone, never
by age. Real processes stand in for runs; the cache is a temp dir. The mutant
probe at the end rebuilds review_diff_clients.py with one protected check
broken at a time and requires exactly that check's cases to fail.

Run directly: python3 test_review_scratch_cleanup.py
"""
import hashlib
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import ModuleType
from unittest import mock

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "review_diff_clients.py"


def load(text: str) -> ModuleType:
    """Load the clients module from `text`, by path as the runner does."""
    module = ModuleType("ccl_review_diff_clients_under_test")
    module.__file__ = str(SOURCE)
    exec(compile(text, str(SOURCE), "exec", dont_inherit=True), module.__dict__)
    return module


def expected_tag() -> str:
    """This process's owner tag, computed here rather than asked of the module."""
    parts = [socket.gethostname()]
    for read in (lambda: Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                 lambda: str(os.stat("/proc/self/ns/pid").st_ino)):
        try:
            parts.append(read())
        except OSError:
            parts.append("")
    return hashlib.sha256("\0".join(parts).encode("utf-8", "surrogateescape")).hexdigest()[:12]


def sweeps_here() -> bool:
    """The sweep runs only on Python 3.11 or later with a visible boot id and PID namespace."""
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        os.stat("/proc/self/ns/pid")
    except OSError:
        return False
    return bool(boot) and sys.version_info >= (3, 11)


NEEDS_SWEEP = unittest.skipUnless(sweeps_here(), "the sweep is off here (Python < 3.11 or no /proc)")


def dead_pid() -> int:
    """The id of a process that has exited and been reaped."""
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


# A run: make two scratch directories through the module under test, print
# them, then hold until stdin closes.
RUN = r'''
import sys
from types import ModuleType
module = ModuleType("clients")
module.__file__ = sys.argv[1]
exec(compile(open(sys.argv[2]).read(), sys.argv[1], "exec"), module.__dict__)
print(module.scratch_dir("diff-"), module.scratch_dir("codex-home-"), sep="\n", flush=True)
sys.stdin.read()
'''


class ScratchCleanup(unittest.TestCase):
    TEXT = SOURCE.read_text(encoding="utf-8")

    def setUp(self):
        self.mod = load(self.TEXT)
        self.root = Path(tempfile.mkdtemp(prefix="scratch-cleanup-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.parent = self.root / "cache" / "ccl-code-review"
        self.parent.mkdir(parents=True)
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root / "cache")})
        env.start()
        self.addCleanup(env.stop)
        self.tag = expected_tag()
        self.children = []
        self.addCleanup(self.stop_children)

    def stop_children(self):
        for proc in self.children:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            for stream in (proc.stdin, proc.stdout):
                if stream:
                    stream.close()

    def entry(self, prefix: str, pid: int, tag=None, suffix="abcd1234") -> Path:
        path = self.parent / f"{prefix}{pid}.{tag or self.tag}.{suffix}"
        path.mkdir()
        (path / "change.diff").write_text("diff\n")
        return path

    def sleeper(self) -> subprocess.Popen:
        proc = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"],
                                stdin=subprocess.PIPE)
        self.children.append(proc)
        return proc

    def run_process(self) -> tuple:
        """Start a run of the module under test; return once its directories exist."""
        text = self.root / "module.py"
        text.write_text(self.TEXT, encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "-c", RUN, str(SOURCE), str(text)], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, text=True,
                                env={**os.environ, "XDG_CACHE_HOME": str(self.root / "cache")})
        self.children.append(proc)
        made = [proc.stdout.readline().rstrip("\n") for _ in range(2)]
        self.assertTrue(all(made), "the run printed no directories")
        return proc, [Path(p) for p in made]

    # 1
    def test_new_directory_names_its_owner(self):
        made = Path(self.mod.scratch_dir("diff-"))
        self.assertEqual(made.parent, self.parent)
        self.assertTrue(made.name.startswith(f"diff-{os.getpid()}.{self.tag}."), made.name)

    # 2
    @NEEDS_SWEEP
    def test_dead_owner_removed(self):
        gone = self.entry("diff-", dead_pid())
        self.mod.scratch_dir("diff-")
        self.assertFalse(gone.exists())

    # 3
    def test_live_owner_kept_however_old(self):
        live = self.entry("codex-home-", self.sleeper().pid)
        day_ago = time.time() - 86400
        os.utime(live / "change.diff", (day_ago, day_ago))
        os.utime(live, (day_ago, day_ago))
        self.mod.scratch_dir("diff-")
        self.assertTrue((live / "change.diff").exists())

    # 4
    @NEEDS_SWEEP
    def test_concurrent_runs_and_a_killed_one(self):
        first, first_dirs = self.run_process()
        second, second_dirs = self.run_process()  # its sweep ran with the first alive
        for path in first_dirs + second_dirs:
            self.assertTrue(path.is_dir(), path)
        first.send_signal(signal.SIGKILL)  # the signal no cleanup can catch
        first.wait()  # reaped: a zombie would still answer kill(pid, 0)
        third, third_dirs = self.run_process()
        for path in first_dirs:
            self.assertFalse(path.exists(), path)
        for path in second_dirs + third_dirs:
            self.assertTrue(path.is_dir(), path)

    # 5
    def test_other_tag_kept(self):
        other = "0" * 12 if self.tag != "0" * 12 else "1" * 12
        kept = self.entry("diff-", dead_pid(), tag=other)
        self.mod.scratch_dir("diff-")
        self.assertTrue(kept.is_dir())

    # 6
    def test_unowned_and_foreign_entries_kept(self):
        pid = dead_pid()
        legacy = self.parent / "diff-abcd1234"
        legacy.mkdir()
        foreign = self.entry("exports-", pid)
        plain = self.parent / f"diff-{pid}.{self.tag}.file0000"
        plain.write_text("x")
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "keep").write_text("x")
        link = self.parent / f"codex-home-{pid}.{self.tag}.link0000"
        link.symlink_to(outside, target_is_directory=True)
        newline = self.entry("diff-", pid, suffix="nl000000\n")  # `$` would match before it
        self.mod.scratch_dir("diff-")
        self.assertTrue(newline.is_dir())
        self.assertTrue(legacy.is_dir())
        self.assertTrue(foreign.is_dir())
        self.assertTrue(plain.is_file())
        self.assertTrue(link.is_symlink())
        self.assertTrue((outside / "keep").is_file())

    # 7
    def test_listing_failure_does_not_stop_the_run(self):
        with mock.patch.object(self.mod.os, "scandir", side_effect=OSError("no listing")):
            made = self.mod.scratch_dir("diff-")
        self.assertTrue(Path(made).is_dir())

    # 9
    @NEEDS_SWEEP
    def test_links_inside_a_removed_directory_are_not_followed(self):
        outside = self.root / "auth.json"
        outside.write_text("token")
        gone = self.entry("codex-home-", dead_pid())
        (gone / "auth.json").symlink_to(outside)
        self.mod.scratch_dir("diff-")
        self.assertFalse(gone.exists())
        self.assertEqual(outside.read_text(), "token")

    # 10
    def test_no_removal_after_the_time_cap(self):
        pid = dead_pid()
        first, second = self.entry("diff-", pid, suffix="aaaa0000"), self.entry("diff-", pid, suffix="bbbb0000")
        self.mod.SWEEP_SECONDS = -1.0  # already past when the sweep starts
        self.mod.scratch_dir("diff-")
        self.assertTrue(first.is_dir() and second.is_dir())

    # 10b
    @NEEDS_SWEEP
    def test_lookup_past_the_cap_starts_no_removal(self):
        kept = self.entry("diff-", dead_pid())
        clock = [0.0]
        real_lstat = os.lstat

        def slow_lstat(name, *args, **kwargs):
            if name == kept.name:
                clock[0] += self.mod.SWEEP_SECONDS + 1  # the lookup returns after the cap
            return real_lstat(name, *args, **kwargs)

        with mock.patch.object(self.mod.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(self.mod.os, "lstat", side_effect=slow_lstat):
            self.mod.scratch_dir("diff-")
        self.assertTrue(kept.is_dir())

    # 10c
    @NEEDS_SWEEP
    def test_no_entry_checked_after_the_cap(self):
        for suffix in ("aaaa0000", "bbbb0000"):
            self.entry("diff-", dead_pid(), suffix=suffix)
        clock, checked = [0.0], []

        def slow_check(pid):  # stands in for the liveness check, whatever it does
            checked.append(pid)
            clock[0] += self.mod.SWEEP_SECONDS + 1
            return False

        with mock.patch.object(self.mod.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.dict(self.mod.__dict__, {"owner_gone": slow_check}):
            self.mod.scratch_dir("diff-")
        self.assertEqual(len(checked), 1)

    # 11
    @NEEDS_SWEEP
    def test_entry_vanishing_or_too_deep_does_not_stop_the_run(self):
        entries = {path.name: path for path in (self.entry("diff-", dead_pid(), suffix="aaaa0000"),
                                                self.entry("diff-", dead_pid(), suffix="bbbb0000"))}
        vanished = []
        real_lstat = os.lstat

        def vanish(name, *args, **kwargs):
            if name in entries and not vanished:  # the first one the sweep checks: another sweeper got there first
                vanished.append(name)
                shutil.rmtree(entries[name])
            return real_lstat(name, *args, **kwargs)

        with mock.patch.object(self.mod.os, "lstat", side_effect=vanish):
            self.assertTrue(Path(self.mod.scratch_dir("diff-")).is_dir())
        self.assertEqual(len(vanished), 1)
        later = [path for name, path in entries.items() if name != vanished[0]]
        self.assertFalse(later[0].exists(), "the sweep stopped at the vanished entry")
        self.mod = load(self.TEXT)
        deep = [self.entry("diff-", dead_pid(), suffix="cccc0000"), self.entry("diff-", dead_pid(), suffix="dddd0000")]
        real_rmtree, calls = shutil.rmtree, []

        def too_deep(name, *args, **kwargs):
            if os.path.basename(name) in {path.name for path in deep} and not calls:
                calls.append(name)
                raise RecursionError
            return real_rmtree(name, *args, **kwargs)

        with mock.patch.object(self.mod.shutil, "rmtree", side_effect=too_deep):
            self.assertTrue(Path(self.mod.scratch_dir("diff-")).is_dir())
        self.assertEqual(sum(path.exists() for path in deep), 1, "the sweep stopped at the too-deep entry")

    # 12
    def test_unknown_liveness_keeps_the_entry(self):
        for error in (PermissionError, OverflowError):
            self.mod = load(self.TEXT)
            kept = self.entry("diff-", dead_pid(), suffix=error.__name__.lower()[:8])
            with mock.patch.object(self.mod.os, "kill", side_effect=error):
                self.mod.scratch_dir("diff-")
            self.assertTrue(kept.is_dir(), error)

    # 13
    @NEEDS_SWEEP
    def test_interrupt_during_the_sweep_is_raised(self):
        self.entry("diff-", dead_pid())
        # Raised inside the real rmtree, as the signal handler would.
        with mock.patch.object(self.mod.os, "unlink", side_effect=self.mod.Interrupted):
            with self.assertRaises(self.mod.Interrupted):
                self.mod.scratch_dir("diff-")
        # ... and from rmtree's first open of the entry, which some releases
        # (3.12.3) wrap in `except Exception` and drop under ignore_errors.
        self.mod = load(self.TEXT)
        entry = self.entry("diff-", dead_pid(), suffix="open0000")
        real_open = os.open

        def interrupted_open(path, *args, **kwargs):
            if os.path.basename(str(path)) == entry.name:
                raise self.mod.Interrupted()
            return real_open(path, *args, **kwargs)

        with mock.patch.object(self.mod.os, "open", side_effect=interrupted_open):
            with self.assertRaises(self.mod.Interrupted):
                self.mod.scratch_dir("diff-")

    # 14
    @NEEDS_SWEEP
    def test_hidden_namespace_keeps_entries(self):
        real_stat = os.stat

        def no_namespace(path, *args, **kwargs):
            if path == "/proc/self/ns/pid":
                raise PermissionError(path)
            return real_stat(path, *args, **kwargs)

        with mock.patch.object(self.mod.os, "stat", side_effect=no_namespace):
            kept = self.entry("diff-", dead_pid(), tag=self.mod.owner_tag())
            self.mod.scratch_dir("diff-")
        self.assertTrue(kept.is_dir())

        real_read = Path.read_text

        def empty_boot_id(path, *args, **kwargs):
            if str(path) == "/proc/sys/kernel/random/boot_id":
                return ""  # bound to /dev/null
            return real_read(path, *args, **kwargs)

        self.mod = load(self.TEXT)
        with mock.patch.object(Path, "read_text", empty_boot_id):
            kept = self.entry("codex-home-", dead_pid(), tag=self.mod.owner_tag())
            self.mod.scratch_dir("diff-")
        self.assertTrue(kept.is_dir())

    # 14b
    @NEEDS_SWEEP
    def test_one_identity_sample_per_sweep(self):
        real_stat, reads = os.stat, []

        def namespace_hidden_after_first_read(path, *args, **kwargs):
            if path == "/proc/self/ns/pid":
                reads.append(path)
                if len(reads) > 1:
                    raise PermissionError(path)
            return real_stat(path, *args, **kwargs)

        with mock.patch.object(self.mod.os, "stat", side_effect=PermissionError):
            hidden_tag = self.mod.owner_tag()  # a container that cannot see its namespace
        kept = self.entry("diff-", dead_pid(), tag=hidden_tag)
        with mock.patch.object(self.mod.os, "stat", side_effect=namespace_hidden_after_first_read):
            self.mod.scratch_dir("diff-")
        self.assertTrue(kept.is_dir())

    # 15
    @NEEDS_SWEEP
    def test_repointed_cache_path_does_not_redirect_removal(self):
        first, second = self.root / "first", self.root / "second"
        link = self.root / "cache-link"
        link.symlink_to(first, target_is_directory=True)
        os.environ["XDG_CACHE_HOME"] = str(link)
        name = f"diff-{dead_pid()}.{self.tag}.abcd1234"
        for top in (first, second):
            (top / "ccl-code-review" / name).mkdir(parents=True)

        def repoint(pid, sig):
            link.unlink()
            link.symlink_to(second, target_is_directory=True)
            raise ProcessLookupError

        with mock.patch.object(self.mod.os, "kill", side_effect=repoint):
            self.mod.scratch_dir("diff-")
        self.assertFalse((first / "ccl-code-review" / name).exists())
        self.assertTrue((second / "ccl-code-review" / name).is_dir())


# 8: each mutant breaks one protected check; exactly its owning cases must fail.
MUTANTS = {
    "liveness forced dead": (
        "def owner_gone(pid: int) -> bool:\n",
        "def owner_gone(pid: int) -> bool:\n    return True\n",
        {"test_live_owner_kept_however_old", "test_concurrent_runs_and_a_killed_one",
         "test_unknown_liveness_keeps_the_entry"}),
    "liveness never gone": (
        "def owner_gone(pid: int) -> bool:\n",
        "def owner_gone(pid: int) -> bool:\n    return False\n",
        {"test_dead_owner_removed", "test_concurrent_runs_and_a_killed_one",
         "test_links_inside_a_removed_directory_are_not_followed",
         "test_interrupt_during_the_sweep_is_raised", "test_entry_vanishing_or_too_deep_does_not_stop_the_run",
         "test_repointed_cache_path_does_not_redirect_removal"}),
    "tag check dropped": (
        "match.group(2) == tag and ", "",
        {"test_other_tag_kept", "test_one_identity_sample_per_sweep"}),
    "sweep call dropped": (
        "        sweep_scratch(parent)\n", "        pass\n",
        {"test_no_entry_checked_after_the_cap", "test_dead_owner_removed", "test_concurrent_runs_and_a_killed_one",
         "test_links_inside_a_removed_directory_are_not_followed",
         "test_interrupt_during_the_sweep_is_raised", "test_entry_vanishing_or_too_deep_does_not_stop_the_run",
         "test_repointed_cache_path_does_not_redirect_removal"}),
    "time cap dropped": (
        "time.monotonic() - start > SWEEP_SECONDS", "False",
        {"test_no_removal_after_the_time_cap", "test_lookup_past_the_cap_starts_no_removal",
         "test_no_entry_checked_after_the_cap"}),
    "cap not checked per entry": (
        "            if past_cap():  # no new lookup after the cap\n                break\n", "",
        {"test_no_entry_checked_after_the_cap"}),
    "cap not checked before removal": (
        "                    if past_cap():  # nor a removal after a lookup that ran past it\n"
        "                        break\n", "",
        {"test_lookup_past_the_cap_starts_no_removal"}),
    "identity read twice": (
        "tag, start = _tag(parts), time.monotonic()", "tag, start = owner_tag(), time.monotonic()",
        {"test_one_identity_sample_per_sweep"}),

    "prefix set widened": (
        '"^(?:" + "|".join(re.escape(p) for p in SCRATCH_PREFIXES) + r")', 'r"^(?:[a-z]+(?:-[a-z]+)*-)',
        {"test_unowned_and_foreign_entries_kept"}),
    "whole-name match dropped": (
        "SCRATCH_NAME.fullmatch(name)", "SCRATCH_NAME.match(name)",
        {"test_unowned_and_foreign_entries_kept"}),
    "hidden namespace ignored": (
        " or None in parts:", ":",
        {"test_hidden_namespace_keeps_entries"}),
    "removal by path": (
        "shutil.rmtree(name, dir_fd=fd, **handler)",
        "shutil.rmtree(os.path.join(parent, name), **handler)",
        {"test_repointed_cache_path_does_not_redirect_removal"}),
    "an entry's error ends the sweep": (
        "            except Exception:  # gone already", "            except ZeroDivisionError:  # gone already",
        {"test_entry_vanishing_or_too_deep_does_not_stop_the_run"}),
}


@NEEDS_SWEEP
class MutantProbe(unittest.TestCase):
    def run_cases(self, text: str) -> set:
        case = type("Mutated", (ScratchCleanup,), {"TEXT": text})
        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(case).run(result)
        broken = [trace for _, trace in result.errors if "SyntaxError" in trace]
        self.assertFalse(broken, "the mutant does not compile")
        return {test.id().rsplit(".", 1)[1] for test, _ in result.failures + result.errors}

    def test_each_mutant_fails_exactly_its_cases(self):
        original = SOURCE.read_text(encoding="utf-8")
        self.assertEqual(self.run_cases(original), set(), "the unmutated cases must pass")
        for name, (anchor, replacement, owners) in MUTANTS.items():
            with self.subTest(mutant=name):
                self.assertEqual(original.count(anchor), 1, f"anchor for {name!r} not found once")
                mutated = original.replace(anchor, replacement)
                self.assertNotEqual(mutated, original)
                self.assertEqual(self.run_cases(mutated), owners)


if __name__ == "__main__":
    unittest.main()
