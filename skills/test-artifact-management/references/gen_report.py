#!/usr/bin/env python3
"""
gen_report.py — run the tests, and write one HTML page that says whether the version can be released.

Usage, in the folder of the unit:
  python3 test/scripts/gen_report.py --run-tests   # run the tests of the config, then write the report
  python3 test/scripts/gen_report.py               # write the report from the results that are there
  python3 test/scripts/gen_report.py --next-id     # the next free case ID of each module
  python3 test/scripts/gen_report.py --validate-matrix test/cases/test-matrix.md   # compare it with the cases

The report is test/results/report.html. It is one file, and it opens without a network. The script
also prints a short summary, and its exit code says whether the tests passed (--fail-on).
Look at the report before you share it: it shows the output of failed tests.

Config, test/.report-config.json:
  {
    "cases_file": "test/cases/all.md",     (optional; this is the default)
    "test_suites": [
      {
        "name": "API tests",
        "command": "pytest tests/api/ --junit-xml=test/results/api.xml -q",
        "results_file": "test/results/api.xml"
      }
    ]
  }

The case file is a Markdown table with the test cases. People edit it, and this script only reads it.
See references/report-config-schema.md for both files.

TC ID linking: a small helper for each stack writes the TC IDs of a test to
test/results/tc-map.jsonl, one JSON line for each link:
  Python: @pytest.mark.tc("TC-SY-001")  above def test_login():
  Go:     tc.Mark(t, "TC-SY-001")       first line of func TestLogin(t *testing.T)
  JS/TS:  tcTest('TC-SY-001', 'login', () => { ... })
  Dart:   tcTest(['TC-SY-001'], 'login', () { ... });
This script finds the test of each link in the JUnit XML by its file and its name.
A link without a test is listed in the report, and with TC_SIDECAR_STRICT=1 the run fails.
See references/tc-marker-conventions.md.

A test does not need a case. The report lists every test, and a failed one counts with or without a case.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

RESULTS = Path("test/results")
REPORT_PAGE = RESULTS / "report.html"
LAST_RUN = RESULTS / "last-run.json"
DEFAULT_CASES_FILE = "test/cases/all.md"

# The worst one first. If a case has several results, the worst one counts.
STATUSES = ("failed", "blocked", "skipped", "passed")
PROBLEMS = {"failed", "blocked"}
NOT_TESTED = "not tested"
ORDER = ("failed", "blocked", "skipped", NOT_TESTED, "passed")  # in which the report shows them


class ReportError(Exception):
    """Something that people have to correct before the script can go on. The text says what."""


def worst(statuses) -> str:
    found = set(statuses)
    return next((status for status in STATUSES if status in found), NOT_TESTED)


def _git_clean_env() -> dict[str, str]:
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    clean["GIT_NO_LAZY_FETCH"] = "1"
    return clean


def _default_config() -> str:
    # Prefer test/.report-config.json (template convention); fall back to root
    if Path("test/.report-config.json").exists():
        return "test/.report-config.json"
    return ".report-config.json"


def _default_author() -> str:
    result = subprocess.run(
        ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
         "config", "user.name"],
        capture_output=True, text=True, env=_git_clean_env(), stdin=subprocess.DEVNULL,
    )
    name = result.stdout.strip()
    return name if name else os.environ.get("USER", "CI")


def _default_version() -> str:
    result = subprocess.run(
        ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
         "describe", "--tags", "--always", "--dirty"],
        capture_output=True, text=True, env=_git_clean_env(), stdin=subprocess.DEVNULL,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


# ── Test runner ────────────────────────────────────────────────────────────────

def _suite_name(suite: dict) -> str:
    return str(suite.get("name") or suite.get("results_file") or suite.get("command") or "<unnamed>")


def run_suite(suite: dict) -> bool:
    """Run one test suite command. Returns True if exit code == 0."""
    name = suite.get("name", suite["command"])
    print(f"  Running: {name}", file=sys.stderr)
    result = subprocess.run(suite["command"], shell=True)
    if result.returncode != 0:
        print(f"  ⚠ Suite '{name}' exited {result.returncode} (failures recorded in results file)",
              file=sys.stderr)
    return result.returncode == 0


# ── TC ID extraction (sidecar JSONL) ──────────────────────────────────────────

def load_sidecar(sidecar_path: Path) -> list[dict]:
    """
    Load the links that the TC helpers wrote to a JSONL sidecar. Each line:
      {"test": "<test file>::<name of the test>", "root": "<folder>", "tc_ids": ["TC-XX-NNN", ...]}
    `root` is the folder in which the path of the test file starts.

    Missing file → no links (not an error). A file or a line that cannot be read, or a line with a
    blank name or ID, gives a link without IDs. It has no test, so it is reported like every link
    that gets lost.
    """
    def unreadable(place: str) -> dict:
        return {"test": place, "root": "", "tc_ids": []}

    if not sidecar_path.exists():
        return []
    try:
        lines = sidecar_path.read_bytes().split(b"\n")
    except OSError:
        return [unreadable(sidecar_path.name)]
    links: list[dict] = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        link = unreadable(f"{sidecar_path.name}:{number}")
        try:
            entry = json.loads(line.decode("utf-8"))
            test, ids = entry["test"], entry["tc_ids"]
            if ids and isinstance(ids, list) and all(text.strip() for text in [test, *ids]):
                link = {"test": test, "root": str(entry.get("root", "")),
                        "tc_ids": [_normalize_tc_id(tc_id) for tc_id in ids]}
        except (ValueError, LookupError, TypeError, AttributeError):
            pass
        links.append(link)
    return links


def _normalize_tc_id(tc_id: str) -> str:
    return tc_id.strip().replace("_", "-")


def _file_and_name(link: dict) -> tuple[str, str]:
    """The test file, or in Go the package, and the name of the test. The name can contain `::` too."""
    file, _, name = link["test"].partition("::")
    return file, name


def _names_in_results(link: dict) -> list[tuple[str, str]]:
    """The class name and the test name under which the test of a link can stand in a result file,
    the most certain one first.

    Go, Vitest and Jest write what the helper recorded. pytest and junitreport (Dart) make a
    dotted name of the test file.
    """
    file, name = _file_and_name(link)
    if file.endswith(".py"):
        # The same steps as in `mangle_test_address` of pytest.
        address, bracket, parameters = link["test"].partition("[")
        names = address.split("::")
        names[0] = re.sub(r"\.py$", "", names[0].replace("/", "."))
        names[-1] += bracket + parameters
        return [(".".join(names[:-1]), names[-1])]
    if file.endswith(".dart"):
        # With Flutter, junitreport gets the full path of the file.
        return [(re.sub(r"[/\\]", ".", re.sub(r"(_test)?\.dart$", "", path)).replace("-", "_"), name)
                for path in (f"{link['root']}/{file}", file)]
    # Vitest and Jest write tabs and line breaks as they are, and an XML reader makes blanks of them.
    return [(file, re.sub(r"\r\n|[\t\r\n]", " ", name))]


def _link_tests(links: list[dict], tests: list[dict]) -> list[dict]:
    """
    Add the TC IDs of the links to the tests of a run. Returns the links that were not used:
      [{"test", "tc_ids", "found": number of results with this name}, ...]

    A link that counts for a wrong test writes a wrong status into its test case. So it is used
    only if it is clear which test it means.
    """
    def key(classname: str, name: str) -> tuple[str, str]:
        return classname, name.lstrip(" ")  # jest-junit writes a blank before a test outside of all groups

    results: dict[tuple, list[dict]] = defaultdict(list)
    for test in tests:
        results[key(test["classname"], test["name"])].append(test)
    links_to: dict[tuple | None, list[dict]] = defaultdict(list)
    for link in links:
        names = [key(*name) for name in _names_in_results(link)]
        name = next((name for name in names if name in results), None)
        links_to[name].append(link)

    lost: dict[tuple, dict] = {}
    for name, linking in links_to.items():
        found = results.get(name, [])
        if found and _is_clear(linking, found):
            for test in found:
                test["tc_ids"] += [tc_id for link in linking for tc_id in link["tc_ids"]]
        else:
            lost.update({(link["test"], *link["tc_ids"], len(found)):
                         {"test": link["test"], "tc_ids": link["tc_ids"], "found": len(found)} for link in linking})
    return list(lost.values())


def _is_clear(links: list[dict], results: list[dict]) -> bool:
    """Whether these results are the tests of these links, which all have the same name.

    No test writes more links to a case than it has results. So with fewer links than results, one of
    the tests has no link, and nothing tells which one. Nothing tells either which of several linked
    tests a result belongs to. So all of them need the same cases, and each folder needs a result.
    """
    # Each run writes suites of its own: one, or one for each test file or Go package.
    suites = len({result["run"] for result in results})
    # pytest writes several results for one test if its body and its clean-up both fail, or if a
    # plugin runs it again. But it writes one suite for the whole run, and runs each test in it once.
    file, _ = _file_and_name(links[0])
    tests = suites if file.endswith(".py") else len(results)
    cases: dict[object, set[str]] = defaultdict(set)
    written: dict[str, int] = defaultdict(int)
    for number, link in enumerate(links):
        file, _ = _file_and_name(link)
        # A test can have several links. Only the Dart helper always writes one for each test.
        test = number if file.endswith(".dart") else (link["root"], link["test"])
        cases[test].update(link["tc_ids"])
        for tc_id in set(link["tc_ids"]):
            written[tc_id] += 1
    return (min(written.values()) >= tests and suites >= len({link["root"] for link in links})
            and all(ids == set(written) for ids in cases.values()))


@contextmanager
def _only_new_links() -> Iterator[None]:
    """For the blocking matrix check: inside, the sidecar has only the links that the tests write now.
    Afterwards the old links come back too, because the suites outside the gate did not run."""
    path = _sidecar_path()
    try:
        old = path.read_bytes().splitlines() if path.exists() else []
        path.unlink(missing_ok=True)
        try:
            yield
        finally:
            new = path.read_bytes().splitlines() if path.exists() else []
            if old:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"\n".join([*(line for line in old if line not in new), *new, b""]))
    except OSError as exc:
        raise ReportError(f"Cannot use the links in {path}: {exc}") from None


def _sidecar_path() -> Path:
    """Default sidecar location; override via TC_SIDECAR env."""
    return Path(os.environ.get("TC_SIDECAR") or "test/results/tc-map.jsonl")


# ── Results of the tests (JUnit XML) ──────────────────────────────────────────

def _junit_status(tc_el: ET.Element) -> str:
    """The status of a JUnit testcase element, see STATUSES."""
    if tc_el.find("failure") is not None or tc_el.find("error") is not None:
        return "failed"  # also if the test was skipped, and then its clean-up failed
    skipped = tc_el.find("skipped")
    if skipped is not None:
        # A test that was skipped because of its environment is blocked: it can run somewhere else.
        # Any other reason, such as skip("deprecated"), means that somebody left it out on purpose.
        msg = (skipped.get("message", "") + " " + (skipped.text or "")).lower()
        env_markers = ("environment", "platform", "windows", "linux", "darwin",
                       "ci only", "requires ", "needs ", "no driver", "no device",
                       "service unavailable", "credential", "fixture not ready")
        if any(m in msg for m in env_markers):
            return "blocked"
        return "skipped"
    return "passed"


def _junit_message(tc_el: ET.Element) -> str:
    """Why a test failed or was skipped. The first line says what happened, if the tool wrote it down.

    pytest, Vitest and Dart write the reason into the attribute `message` and the details into the
    element. Jest and Go write only text, and go-junit-report calls every failure "Failed".
    """
    parts = []
    for element in tc_el:
        if element.tag not in ("skipped", "failure", "error"):
            continue
        reason, details = element.get("message", "").strip(), (element.text or "").strip()
        if details and reason == "Failed" or details.startswith(reason):
            reason = ""
        parts += [part for part in (reason, details) if part]
    return "\n\n".join(parts)


def _read_junit(results_file: str) -> tuple[list[dict], str | None]:
    """
    The tests in a JUnit XML file, and what is wrong with the file if it cannot be read:
      [{"run", "classname", "name", "status", "message", "file", "tc_ids"}, ...]
    `run` tells the suites of the file apart, see _is_clear. `tc_ids` has the TC IDs that the test
    tool itself wrote, as `<property name="tc" value="...">`.
    """
    p = Path(results_file)
    if not p.exists():
        return [], "the file does not exist"
    try:
        tree = ET.parse(p)
    except (ET.ParseError, OSError, LookupError, ValueError) as exc:
        return [], str(exc)
    root = tree.getroot()
    if any("{" in el.tag or any("{" in k for k in el.attrib) for el in root.iter()):
        return [], "XML with namespaces is not supported"
    if root.tag not in ("testsuite", "testsuites"):
        return [], f"this is not JUnit XML: the first element is <{root.tag}>"
    return [{
        "run": (results_file, number),
        "classname": tc_el.get("classname", ""),
        "name": tc_el.get("name", ""),
        "status": _junit_status(tc_el),
        "message": _junit_message(tc_el),
        "file": results_file,
        "tc_ids": [_normalize_tc_id(prop.get("value")) for prop in tc_el.iterfind("properties/property")
                   if prop.get("name") == "tc" and prop.get("value", "").strip()],
    } for number, suite in enumerate(root.iter()) for tc_el in suite.findall("testcase")], None


# ── Comparison with the last run ──────────────────────────────────────────────

LAST_RUN_SCHEMA_VERSION = 3


def _run_id(suites: list[dict]) -> str:
    """Tells the results of one run from those of another, so that a second report on the same
    results is compared with the run before, too. Empty if there are no results."""
    written = b""
    for suite in suites:
        file = Path(suite.get("results_file") or "")
        try:
            # Two runs can write the same content, so the time of writing counts too.
            written += f"{file.stat().st_mtime_ns} ".encode() + file.read_bytes()
        except OSError:
            continue  # collect_results reports a suite without results
    return hashlib.sha256(written).hexdigest() if written else ""


def _statuses_by_test(tests: list[dict]) -> dict[tuple, str]:
    """The status of each test: {(suite, class name, name): status}. If several tests share all
    three, the worst status counts."""
    found: dict[tuple, list[str]] = defaultdict(list)
    for test in tests:
        found[test["suite"], test["classname"], test["name"]].append(test["status"])
    return {test: worst(statuses) for test, statuses in found.items()}


def load_last_run(run_id: str = "") -> dict:
    """The run to compare with: {"timestamp", "tests": {(suite, class name, name): status}}.
    Empty if there is none, or if another version of this script wrote it.

    If the file is about the run `run_id` itself, this is the run before it.
    """
    try:
        saved = json.loads(LAST_RUN.read_text(encoding="utf-8"))
        if saved["schema_version"] != LAST_RUN_SCHEMA_VERSION:
            return {}
        if run_id and saved["run"] == run_id:
            saved = saved["previous"]
        return {"timestamp": str(saved["timestamp"]),
                "tests": {(suite, classname, name): status for suite, classname, name, status in saved["tests"]}}
    except (OSError, ValueError, LookupError, TypeError):
        return {}


def save_last_run(run_id: str, timestamp: str, tests: dict[tuple, str]) -> None:
    """Keep the results of this run for the next one, and those that it was compared with."""
    def for_json(when: str, results: dict[tuple, str]) -> dict:
        return {"timestamp": when, "tests": [[*test, status] for test, status in results.items()]}

    last = load_last_run(run_id)
    snapshot = {
        "schema_version": LAST_RUN_SCHEMA_VERSION,
        "run": run_id,
        **for_json(timestamp, tests),
        "previous": for_json(last["timestamp"], last["tests"]) if last else {},
    }
    try:
        LAST_RUN.parent.mkdir(parents=True, exist_ok=True)
        LAST_RUN.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"  ⚠ Could not save {LAST_RUN}: {exc} — the next run cannot be compared with this one",
              file=sys.stderr)


def compare(now: dict[tuple, str], before: dict[tuple, str]) -> dict[str, list[tuple]]:
    """What has changed since the last run. Each entry is (test, status before, status now).
    A test without a status before is new, and one without a status now has no result any more."""
    changes: dict[str, list[tuple]] = {"new_failures": [], "fixed": [], "other": [], "gone": []}
    for test, status in now.items():
        old = before.get(test)
        if status in PROBLEMS and old not in PROBLEMS:
            changes["new_failures"].append((test, old, status))
        elif old in PROBLEMS and status == "passed":
            changes["fixed"].append((test, old, status))
        elif old is not None and old != status:
            changes["other"].append((test, old, status))
    changes["gone"] = [(test, old, None) for test, old in before.items() if test not in now]
    return changes


# ── Code coverage (cobertura.xml) ─────────────────────────────────────────────

def parse_coverage(path: str) -> dict | None:
    """Parse a cobertura.xml. Returns {covered, valid, rate} or None.
    Supports: pytest-cov, go-cover-treemap, jest, vitest --coverage.cobertura."""
    p = Path(path)
    if not p.exists():
        return None
    try:
        root = ET.parse(p).getroot()
    except ET.ParseError:
        return None
    covered = root.get("lines-covered")
    valid = root.get("lines-valid")
    rate = root.get("line-rate")
    if covered and valid:
        c = int(covered)
        v = int(valid)
        return {"covered": c, "valid": v, "rate": c / v if v else 0.0}
    if rate:
        try:
            return {"rate": float(rate)}
        except ValueError:
            return None
    return None


def collect_coverage(suites: list[dict]) -> dict | None:
    """Aggregate coverage across suites. Sums lines when available; falls back
    to mean of rates. Returns None when no suite reports coverage."""
    total_covered = 0
    total_valid = 0
    rates: list[float] = []
    found = False
    for suite in suites:
        cov_path = suite.get("coverage_file", "")
        if not cov_path:
            continue
        parsed = parse_coverage(cov_path)
        if not parsed:
            continue
        found = True
        if "covered" in parsed:
            total_covered += parsed["covered"]
            total_valid += parsed["valid"]
        else:
            rates.append(parsed["rate"])
    if not found:
        return None
    if total_valid > 0:
        return {"covered": total_covered, "valid": total_valid,
                "rate": total_covered / total_valid}
    if rates:
        return {"rate": sum(rates) / len(rates)}
    return None


# ── Old results, and the backups of the blocking matrix check ─────────────────

def _matrix_gate_enabled(suite: dict) -> bool:
    value = suite.get("matrix_gate", True)
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "off"}
    return bool(value)


def _delete_old_results(suites: list[dict]) -> None:
    """Delete the files that the suites are about to write. If a suite crashes before it
    writes them, the results of the last run must not count as the results of this one.
    The old links must go too: _is_clear counts how often a test has written its link."""
    for suite in suites:
        for name in ("results_file", "coverage_file"):
            if suite.get(name):
                Path(suite[name]).unlink(missing_ok=True)
    _sidecar_path().unlink(missing_ok=True)


def _clear_suite_result_files(suites: list[dict]) -> dict[str, Path]:
    seen: set[str] = set()
    candidates: list[tuple[str, Path]] = []
    for suite in suites:
        rf = suite.get("results_file", "")
        if not rf:
            continue
        path = Path(rf)
        try:
            real_path = str(path.resolve())
        except OSError as exc:
            raise RuntimeError(f"failed to resolve results_file {rf}: {exc}") from exc
        if real_path in seen:
            continue
        seen.add(real_path)
        if not path.exists():
            continue
        if not path.is_file():
            raise RuntimeError(f"results_file is not a file: {rf}")
        candidates.append((rf, path))

    backups: dict[str, Path] = {}
    for rf, path in candidates:
        stamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
        backup = path.with_name(f"{path.name}.pre-gate-bak-{stamp}")
        try:
            path.replace(backup)
        except OSError as exc:
            try:
                _restore_missing_suite_results(backups)
            except RuntimeError as restore_exc:
                raise RuntimeError(
                    f"failed to back up results_file {rf}: {exc}; "
                    f"also failed to restore earlier backups: {restore_exc}"
                ) from exc
            raise RuntimeError(f"failed to back up results_file {rf}: {exc}") from exc
        backups[rf] = backup
    return backups


def _sweep_pre_gate_backups(suites: list[dict]) -> list[str]:
    restored: list[str] = []
    seen: set[str] = set()
    for suite in suites:
        rf = suite.get("results_file", "")
        if not rf:
            continue
        path = Path(rf)
        try:
            real_path = str(path.resolve())
        except OSError as exc:
            raise RuntimeError(f"failed to resolve results_file {rf}: {exc}") from exc
        if real_path in seen:
            continue
        seen.add(real_path)
        backups = sorted(path.parent.glob(f"{path.name}.pre-gate-bak-*"))
        if not backups:
            continue
        newest = backups[-1]
        if path.exists():
            for backup in backups:
                try:
                    backup.unlink()
                except OSError as exc:
                    raise RuntimeError(f"failed to remove stale results_file backup {backup}: {exc}") from exc
            continue
        try:
            newest.replace(path)
        except OSError as exc:
            raise RuntimeError(f"failed to restore orphaned results_file backup {newest}: {exc}") from exc
        restored.append(rf)
        for backup in backups[:-1]:
            try:
                backup.unlink()
            except OSError as exc:
                raise RuntimeError(f"failed to remove stale results_file backup {backup}: {exc}") from exc
    return restored


def _is_fresh_regenerated_result(path: Path, backup: Path) -> bool:
    return path.exists() and backup.exists()


def _restore_missing_suite_results(backups: dict[str, Path]) -> list[str]:
    restored: list[str] = []
    for rf, backup in backups.items():
        path = Path(rf)
        if path.exists():
            if not path.is_file():
                raise RuntimeError(f"results_file is not a file after test run: {rf}")
            if backup.exists():
                if not _is_fresh_regenerated_result(path, backup):
                    try:
                        path.unlink()
                    except OSError as exc:
                        raise RuntimeError(f"failed to remove stale results_file {rf}: {exc}") from exc
                    try:
                        backup.replace(path)
                    except OSError as exc:
                        raise RuntimeError(f"failed to restore results_file {rf}: {exc}") from exc
                    restored.append(rf)
                    continue
                try:
                    backup.unlink()
                except OSError as exc:
                    raise RuntimeError(f"failed to remove results_file backup {backup}: {exc}") from exc
            continue
        if not backup.exists():
            continue
        try:
            backup.replace(path)
        except OSError as exc:
            raise RuntimeError(f"failed to restore results_file {rf}: {exc}") from exc
        restored.append(rf)
    return restored


def _run_suites_and_restore_backups(suites: list[dict], backups: dict[str, Path]) -> tuple[list[dict], list[str]]:
    """Returns the suites whose command failed, and the results files that no suite has written."""
    failed: list[dict] = []
    restored: list[str] = []
    try:
        for suite in suites:
            if not run_suite(suite):
                failed.append(suite)
    finally:
        if backups:
            restored = _restore_missing_suite_results(backups)
    return failed, restored


# ── The results of all suites ─────────────────────────────────────────────────

def collect_results(suites: list[dict], *, parse_excluded: bool = True,
                    stale_result_files: set[str] | None = None,
                    failed_commands: list[dict] | None = None, tests_failed: bool = False) -> dict:
    """
    Read the results of all suites, and find the tests of the links.
    Returns:
      {
        "tests":     [{"suite", "classname", "name", "status", "message", "file", "tc_ids"}, ...],
        "suites":    [{"name", "layer", "type", "file", "in_gate", "problem", "tests", "command_failed"}, ...],
                     # `problem` says why a suite has no results
        "linked":    {tc_id: status, ...},       # the worst status of the tests of a case
        "untracked": [test, ...],                # the tests without a case
        "tc_layers": {layer: [tc_id, ...]},      # cases that passed in a suite of this layer
        "configured_layers": [layer, ...],       # layers of the suites in the gate
        "unlayered_tcs": [tc_id, ...],           # cases that passed in a suite without a layer
        "missing_files": [path, ...],            # suites in the gate without readable results
        "excluded_missing_files": [path, ...],   # the same outside of the gate (matrix_gate: false)
        "missing_layered_files": [path, ...],    # those of missing_files that have a layer
        "missing_layered_layers": [layer, ...],
        "excluded_layered_layers": [layer, ...], # layers of suites outside of the gate
        "invalid_layer_suites": [{"suite", "layer"}, ...],
        "parsed_suites": int,                    # suites with readable results
        "failed_without_reason": bool,           # `tests_failed`, but the results do not show why
        "lost_links": [{"test", "tc_ids", "found"}, ...],  # links that were not used, see _link_tests
      }
    `stale_result_files` belong to an older run. `failed_commands` has the suites whose command failed.
    `tests_failed`: something else ran the tests, and it failed.
    """
    links = load_sidecar(_sidecar_path())
    if links:
        print(f"  {len(links)} links from tests to cases in {_sidecar_path()}", file=sys.stderr)

    tc_layers: dict[str, set[str]] = defaultdict(set)
    configured_layers: set[str] = set()
    unlayered_tcs: set[str] = set()
    missing_files: list[str] = []
    excluded_missing_files: list[str] = []
    missing_layered_files: list[str] = []
    missing_layered_layers: set[str] = set()
    excluded_layered_layers: set[str] = set()
    invalid_layer_suites: list[dict] = []
    parsed_suites = 0
    stale = {os.path.realpath(file) for file in stale_result_files or ()}
    files: dict[str, tuple[list[dict], str | None]] = {}  # two suites can name the same file
    found: list[dict] = []
    for suite in suites:
        rf = suite.get("results_file") or ""
        name = _suite_name(suite)
        raw_layer = str(suite.get("layer") or "").strip()
        layer = _normalize_layer(raw_layer)
        enforced = layer in _MATRIX_ENFORCED_LAYERS
        in_gate = _matrix_gate_enabled(suite)
        entry = {"name": name, "layer": raw_layer, "type": str(suite.get("test_type") or "").strip(),
                 "file": rf, "in_gate": in_gate, "problem": "", "tests": [],
                 "command_failed": any(suite is failed for failed in failed_commands or [])}
        found.append(entry)
        if raw_layer and not enforced:
            invalid_layer_suites.append({"suite": name, "layer": raw_layer})
        if in_gate and enforced:
            configured_layers.add(layer)
        if not rf:
            entry["problem"] = "the config names no results_file"
            if in_gate:
                missing_label = f"{name}: results_file missing"
                missing_files.append(missing_label)
                if enforced:
                    missing_layered_files.append(missing_label)
                    missing_layered_layers.add(layer)
                print(f"  ⚠ {name}: the config names no results_file", file=sys.stderr)
            continue
        if not in_gate and not parse_excluded:
            if enforced:
                excluded_layered_layers.add(layer)
            if not Path(rf).exists():
                excluded_missing_files.append(rf)
                print(f"  ⚠ {name}: results file missing outside matrix gate: {rf}", file=sys.stderr)
            else:
                print(f"  {name}: skipped outside matrix gate", file=sys.stderr)
            continue
        real_path = os.path.realpath(rf)
        if real_path in stale:
            problem = "its command did not write the file again"
        else:
            if real_path not in files:
                files[real_path] = _read_junit(rf)
            problem = files[real_path][1]
        if problem is not None:
            entry["problem"] = problem
            if in_gate:
                missing_files.append(rf)
                if enforced:
                    missing_layered_files.append(rf)
                    missing_layered_layers.add(layer)
                print(f"  ⚠ {name}: no readable results in {rf} ({problem}) → suite presumed failed", file=sys.stderr)
            else:
                excluded_missing_files.append(rf)
                print(f"  ⚠ {name}: no readable results in {rf} ({problem}), outside matrix gate", file=sys.stderr)
            continue
        parsed_suites += 1
        entry["tests"] = files[real_path][0]
        for test in entry["tests"]:
            test.setdefault("suite", name)

    # Only the results of the whole run show whether a link has a test, and only one.
    tests = [test for in_file, _ in files.values() for test in in_file]
    lost_links = _link_tests(links, tests)
    if not parse_excluded:
        lost_links = []  # some suites were left out, so a link without a test is no surprise
    if lost_links:
        print(f"  ⚠ {len(lost_links)} links from tests to cases were not used, for example {lost_links[0]['test']}",
              file=sys.stderr)
    for entry in found:
        layer = _normalize_layer(entry["layer"])
        for tc_id, status in _by_case(entry["tests"]).items():
            if status != "passed":
                continue
            if not entry["in_gate"]:
                if layer in _MATRIX_ENFORCED_LAYERS:
                    excluded_layered_layers.add(layer)
            elif layer in _MATRIX_ENFORCED_LAYERS:
                tc_layers[layer].add(tc_id)
            elif not layer:
                unlayered_tcs.add(tc_id)
    return {"tests": tests, "suites": found,
            "linked": _by_case(tests),
            "untracked": [test for test in tests if not test["tc_ids"]],
            "tc_layers": {layer: sorted(tcs) for layer, tcs in sorted(tc_layers.items())},
            "configured_layers": sorted(configured_layers),
            "unlayered_tcs": sorted(unlayered_tcs),
            "missing_files": missing_files,
            "excluded_missing_files": excluded_missing_files,
            "missing_layered_files": missing_layered_files,
            "missing_layered_layers": sorted(missing_layered_layers),
            "excluded_layered_layers": sorted(excluded_layered_layers),
            "invalid_layer_suites": invalid_layer_suites,
            "parsed_suites": parsed_suites,
            "failed_without_reason": tests_failed and not any(suite["problem"] for suite in found)
            and not any(test["status"] == "failed" for test in tests),
            "lost_links": lost_links}


def _by_case(tests: list[dict]) -> dict[str, str]:
    """The worst status of the tests of each case: {tc_id: status}."""
    found: dict[str, list[str]] = defaultdict(list)
    for test in tests:
        for tc_id in test["tc_ids"]:
            found[tc_id].append(test["status"])
    return {tc_id: worst(statuses) for tc_id, statuses in found.items()}


# ── The case file ─────────────────────────────────────────────────────────────

_TC_ID_RE = re.compile(r"TC-[A-Z][A-Z0-9]*-\d+")
# A cell that is meant to be an ID, perhaps misspelled, in bold, as code or as a link.
_LIKE_AN_ID_RE = re.compile(r"[\[*_`~]*TC[-_ ]\w+[-_ ]\d+[*_`~]*(\]\(.*\)[*_`~]*)?", re.I)
_REQUIRED_COLUMNS = ("ID", "Module", "Feature", "Priority")
_COLUMNS = (*_REQUIRED_COLUMNS, "Layer", "Type", "Preconditions", "Steps", "Expected result", "Status")
# Older versions of this script wrote these names.
_OLD_COLUMNS = dict(zip(("用例ID", "模块", "功能点", "优先级", "测试层级", "测试类型", "前置条件", "操作步骤",
                         "预期结果", "状态"), _COLUMNS))
_OLD_STATUSES = {"通过": "passed", "失败": "failed", "阻塞": "blocked", "跳过": "skipped", "废弃": "retired", "未测试": ""}
_OLD_RETIRED_MARK = "[废弃]"


@dataclass
class Case:
    id: str
    module: str
    feature: str
    priority: str
    layer: str = ""
    type: str = ""
    preconditions: str = ""
    steps: str = ""
    expected: str = ""
    retired: bool = False
    by_hand: str = ""  # the result that a person wrote into the file, see STATUSES
    note: str = ""     # what stands in parentheses after the status
    tested_on: date | None = None


def load_cases(path: Path) -> list[Case]:
    """Read the test cases. Raises ReportError with every line that is wrong, because a case that is
    dropped without a word would make the report look better than it is."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        raise ReportError(f"The case file {path} does not exist.") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ReportError(f"Cannot read the case file {path}: {exc}") from None
    cases: list[Case] = []
    first_line: dict[str, int] = {}
    tables, errors = _markdown_tables(lines)
    for number, names, rows in tables:
        columns = [_OLD_COLUMNS.get(name, name.capitalize() if name.upper() != "ID" else "ID") for name in names]
        if "ID" not in columns:
            errors += [f"line {row_number}: {cell} is in a table without the column ID"
                       for row_number, cells in rows for cell in cells if _LIKE_AN_ID_RE.fullmatch(cell)][:1]
            continue
        missing = [name for name in _REQUIRED_COLUMNS if name not in columns]
        twice = [name for name, count in Counter(columns).items() if count > 1 and name in _COLUMNS]
        if missing or twice:
            errors += [f"line {number}: the column {name} is missing" for name in missing]
            errors += [f"line {number}: the column {name} appears twice" for name in twice]
            continue
        for row_number, cells in rows:
            if len(cells) != len(columns):
                errors.append(f"line {row_number}: the row has {len(cells)} cells, but the table has {len(columns)} "
                              "columns. Write \\| for a | in a cell")
                continue
            try:
                case = _case_of_row(dict(zip(columns, cells)))
            except ValueError as exc:
                errors.append(f"line {row_number}: {exc}")
                continue
            if case.id in first_line:
                errors.append(f"line {row_number}: {case.id} is already in line {first_line[case.id]}")
                continue
            first_line[case.id] = row_number
            cases.append(case)
    if not cases and not errors:
        errors = ["it has no test case"]
    if errors:
        errors.sort(key=lambda error: int(re.findall(r"\d+", error)[0]) if error.startswith("line") else 0)
        raise ReportError(f"The case file {path} has to be corrected:\n" + "\n".join(f"  {error}" for error in errors))
    return cases


def _case_of_row(row: dict[str, str]) -> Case:
    """Raises ValueError if a cell is wrong."""
    if not _TC_ID_RE.fullmatch(row["ID"]):
        raise ValueError(f"the ID {row['ID']!r} does not have the form TC-<module>-<number>, such as TC-WEB-001")
    if not re.fullmatch(r"P\d", row["Priority"]):
        raise ValueError(f"the priority {row['Priority']!r} is not P and one digit")
    feature = row["Feature"]
    status_cell = row.get("Status", "")
    word, _, note = re.sub(r"\s*[（(](.*)[)）]$", r"\n\1", status_cell).partition("\n")
    status = _OLD_STATUSES.get(word, word.lower())
    if status not in ("", "retired", *STATUSES) or status_cell and not word:
        raise ValueError(f"the status {status_cell!r} is not empty, passed, failed, blocked, skipped or retired")
    retired = status == "retired" or feature.startswith(_OLD_RETIRED_MARK)
    tested_on = None
    if status in STATUSES and not retired:
        found = re.search(r"\d{4}-\d\d-\d\d", note)
        try:
            tested_on = date.fromisoformat(found[0]) if found else None
        except ValueError:
            pass
        if tested_on is None:
            raise ValueError(f"the status {status_cell!r} needs the date of the test in parentheses, "
                             "such as passed (Alex, 2026-12-20)")
        if tested_on > date.today() + timedelta(days=1):  # somewhere it is tomorrow already
            raise ValueError(f"the date {found[0]} is in the future")
    return Case(
        id=row["ID"], module=row["Module"] or "(no module)", feature=feature.removeprefix(_OLD_RETIRED_MARK).strip(),
        priority=row["Priority"], layer=row.get("Layer", ""), type=row.get("Type", ""),
        preconditions=row.get("Preconditions", ""), steps=row.get("Steps", ""), expected=row.get("Expected result", ""),
        retired=retired, by_hand="" if retired else status, note=note, tested_on=tested_on)


def _markdown_tables(lines: list[str]) -> tuple[list[tuple], list[str]]:
    """Find the tables as GitHub does: a header, a line of dashes with the same number of cells, and
    then every line up to an empty one, a heading or a block. Code blocks and comments do not count.

    Returns the tables as (line of the header, names of the columns, [(line, cells), ...]), and what
    is wrong with lines that look like cases but are not in a table.
    """
    tables: list[tuple] = []
    errors: list[str] = []
    rows: list[tuple] | None = None  # of the table that this line may belong to
    block, block_line = None, 0      # the pattern for the end of the code block or comment around this line
    for number, line in enumerate(lines, 1):
        text = line.strip()
        if block:
            if block.search(line):
                block = None
            continue
        opening = re.match(r"(\s*)(`{3,}(?=[^`]*$)|~{3,}|<!--)", line)
        if opening:
            rows = None
            block_line = number
            indent, mark = opening.groups()
            if mark == "<!--":
                block = None if "-->" in line else re.compile("-->")
            else:  # the end stands alone, is at least as long, and is not further in than Markdown allows
                block = re.compile(rf"^\s{{0,{len(indent) + 3}}}{mark}{mark[0]}*\s*$")
            continue
        if rows is not None and number == tables[-1][0] + 1:
            continue  # the line of dashes
        if not text or re.match(r"#{1,6}\s|>", text):
            rows = None
        elif rows is not None:
            rows.append((number, _split_md_row(text)))
        elif "|" in text:
            cells = _split_md_row(text)
            dashes = _split_md_row(lines[number]) if number < len(lines) else []
            if len(dashes) == len(cells) and all(re.fullmatch(r":?-+:?", cell) for cell in dashes):
                rows = []
                tables.append((number, cells, rows))
            else:
                errors += [f"line {number}: {cell} is not in a table. A table starts with a header and a line of "
                           "dashes, and an empty line ends it" for cell in cells if _LIKE_AN_ID_RE.fullmatch(cell)][:1]
    if block:
        errors.append(f"line {block_line}: the code block or comment has no end")
    return tables, errors


def _split_md_row(line: str) -> list[str]:
    """Split a markdown table row by `|`, honoring `\\|` escapes."""
    # remove outer pipes
    body = line.strip()
    if body.startswith("|"): body = body[1:]
    if body.endswith("|"):   body = body[:-1]
    # split on un-escaped |
    cells: list[str] = []
    cur = ""
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i + 1] == "|":
            cur += "|"
            i += 2
            continue
        if ch == "|":
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    cells.append(cur.strip())
    return cells


def print_next_ids(cases: list[Case]) -> None:
    """Print the next free ID of each module, so that two people do not take the same one."""
    highest: dict[str, int] = defaultdict(int)
    for case in cases:
        module, number = case.id.removeprefix("TC-").split("-")
        highest[module] = max(highest[module], int(number))
    print("Next free ID of each module:")
    for module, number in sorted(highest.items()):
        print(f"  TC-{module}-{number + 1:03d}  (the last one is TC-{module}-{number:03d})")


# ── The matrix of cases and layers ────────────────────────────────────────────

_MATRIX_ENFORCED_LAYERS = {"unit", "contract", "integration", "e2e"}
_ALL_MATRIX_LAYERS = _MATRIX_ENFORCED_LAYERS | {"manual", "blocked"}


def _normalize_layer(layer: str) -> str:
    """Normalize suite/matrix layer names used for optional layer enforcement."""
    value = (layer or "").strip().lower()
    aliases = {
        "api": "contract",
        "api-contract": "contract",
        "integration-contract": "integration",
        "browser": "e2e",
        "host": "e2e",
        "host-smoke": "e2e",
        "device": "e2e",
        "smoke": "e2e",
    }
    return aliases.get(value, value)


def _is_md_separator_row(line: str) -> bool:
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        return False
    cells = _split_md_row(stripped)
    return bool(cells) and all(set(c) <= {"-", ":", " "} for c in cells if c)


def _is_matrix_header(cells: list[str]) -> bool:
    lower = [c.strip().lower() for c in cells]
    if any(_TC_ID_RE.findall(c) for c in cells):
        return False
    layer_count = sum(1 for c in lower if c in _ALL_MATRIX_LAYERS)
    return layer_count >= 1


def parse_matrix_tcs(path: str) -> dict[str, list[str]]:
    """Read test/cases/test-matrix.md; return {layer: [tc_ids]}.

    Format expected (loose): a markdown table whose header row contains
    column names matching one of {unit, contract, integration, e2e, manual,
    blocked}. Each cell is scanned for TC-XX-NNN patterns; non-TC content
    (notes, owners, dashes) is ignored.

    The parser is intentionally lenient — the matrix is human-edited and may
    contain notes / formatting variations.
    """
    p = Path(path)
    if not p.exists():
        return {}
    lines = p.read_text(encoding="utf-8").splitlines()
    headers: list[str] | None = None
    by_layer: dict[str, list[str]] = defaultdict(list)
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if not (line.startswith("|") and line.endswith("|")):
            headers = None
            continue
        cells = _split_md_row(line)
        lower = [c.strip().lower() for c in cells]
        next_line = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
        if headers is not None and _is_matrix_header(cells) and _is_md_separator_row(next_line):
            headers = lower
            continue
        if headers is None:
            if _is_matrix_header(cells):
                headers = lower
            continue
        if all(set(c) <= {"-", ":", " "} for c in cells if c):
            continue
        for col, cell in zip(headers, cells):
            if col not in _ALL_MATRIX_LAYERS:
                continue
            for tc_id in _TC_ID_RE.findall(cell):
                by_layer[col].append(tc_id)
    return dict(by_layer)


def parse_matrix_all_tcs(path: str) -> set[str]:
    p = Path(path)
    if not p.exists():
        return set()
    headers: list[str] | None = None
    all_tcs: set[str] = set()
    non_evidence_headers = {
        "模块", "module", "功能", "feature", "owner", "负责人",
        "notes", "note", "备注", "状态", "status",
    }
    lines = p.read_text(encoding="utf-8").splitlines()
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if not (line.startswith("|") and line.endswith("|")):
            headers = None
            continue
        cells = _split_md_row(line)
        lower = [c.strip().lower() for c in cells]
        next_line = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
        if headers is not None and _is_matrix_header(cells) and _is_md_separator_row(next_line):
            headers = lower
            continue
        if headers is None:
            if _is_matrix_header(cells):
                headers = lower
            continue
        if all(set(c) <= {"-", ":", " "} for c in cells if c):
            continue
        for header, cell in zip(headers, cells):
            if header in non_evidence_headers:
                continue
            all_tcs.update(_TC_ID_RE.findall(cell))
    return all_tcs


def _matrix_has_canonical_header(path: str) -> bool:
    p = Path(path)
    if not p.exists():
        return False
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not (line.startswith("|") and line.endswith("|")):
            continue
        cells = _split_md_row(line)
        if _is_matrix_header(cells):
            return True
    return False


def _matrix_row_shape_error(path: str) -> str:
    p = Path(path)
    if not p.exists():
        return ""
    headers: list[str] | None = None
    lines = p.read_text(encoding="utf-8").splitlines()
    for line_no, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not (line.startswith("|") and line.endswith("|")):
            headers = None
            continue
        cells = _split_md_row(line)
        lower = [c.strip().lower() for c in cells]
        next_line = lines[line_no].strip() if line_no < len(lines) else ""
        if headers is not None and _is_matrix_header(cells) and _is_md_separator_row(next_line):
            headers = lower
            continue
        if headers is None:
            if _is_matrix_header(cells):
                headers = lower
            continue
        if all(set(c) <= {"-", ":", " "} for c in cells if c):
            continue
        if len(cells) > len(headers):
            return f"matrix row {line_no} has {len(cells)} cells; header has {len(headers)}"
    return ""


def validate_matrix(matrix_path: str, cases: list[Case],
                    actual_layers: dict[str, list[str]] | None = None,
                    configured_layers: list[str] | None = None,
                    unlayered_tcs: list[str] | None = None) -> dict:
    """Compare the IDs in the matrix with the case file.
    Returns:
      {
        "not_in_case_file": [tc_id, ...],  # in the matrix, but not in the case file
        "not_in_matrix": [tc_id, ...],  # active cases that the matrix does not have
        "retired_in_matrix":  [tc_id, ...],  # in the matrix, but retired
        "layer_mismatches":      [{"tc_id", "declared", "actual"}],
        "matrix_tcs_by_layer":   {layer: [tc_id]},
        "actual_tcs_by_layer":   {layer: [tc_id]},
        "configured_layers":     [layer, ...],
        "parse_error":           str,
      }
    """
    matrix = parse_matrix_tcs(matrix_path)
    parse_error = ""
    if not Path(matrix_path).exists():
        parse_error = "matrix file not found"
    elif not matrix and not _matrix_has_canonical_header(matrix_path):
        parse_error = "no canonical matrix layer header found"
    else:
        parse_error = _matrix_row_shape_error(matrix_path)
    all_in_matrix = parse_matrix_all_tcs(matrix_path)

    active = {case.id for case in cases if not case.retired}
    retired = {case.id for case in cases if case.retired}

    not_in_case_file = sorted(all_in_matrix - active - retired)
    retired_in_matrix = sorted(all_in_matrix & retired)
    not_in_matrix = [] if parse_error else sorted(active - all_in_matrix)
    normalized_actual: dict[str, set[str]] = defaultdict(set)
    for layer, tcs in (actual_layers or {}).items():
        normalized = _normalize_layer(layer)
        if normalized not in _MATRIX_ENFORCED_LAYERS:
            continue
        normalized_actual[normalized].update(tcs)
    configured_source = normalized_actual.keys() if configured_layers is None else configured_layers
    configured_normalized = {
        _normalize_layer(layer)
        for layer in configured_source
        if _normalize_layer(layer) in _MATRIX_ENFORCED_LAYERS
    }
    unlayered = set(unlayered_tcs or [])
    unverified_layers = sorted(set(matrix) & _MATRIX_ENFORCED_LAYERS - configured_normalized)

    layer_mismatches: list[dict] = []
    if configured_normalized:
        actual_by_tc: dict[str, set[str]] = defaultdict(set)
        for layer, tcs in normalized_actual.items():
            for tc_id in tcs:
                actual_by_tc[tc_id].add(layer)
        for layer, tcs in sorted(matrix.items()):
            if layer not in configured_normalized:
                continue
            for tc_id in sorted(set(tcs)):
                if tc_id in retired or tc_id not in active:
                    continue
                actual = actual_by_tc.get(tc_id, set())
                if layer not in actual:
                    actual_list = sorted(actual)
                    if tc_id in unlayered:
                        actual_list.append("unlabeled-suite")
                    layer_mismatches.append({
                        "tc_id": tc_id,
                        "declared": layer,
                        "actual": actual_list,
                    })

    return {
        "not_in_case_file": not_in_case_file,
        "not_in_matrix": not_in_matrix,
        "retired_in_matrix": retired_in_matrix,
        "layer_mismatches": layer_mismatches,
        "matrix_tcs_by_layer": matrix,
        "actual_tcs_by_layer": {layer: sorted(tcs) for layer, tcs in sorted(normalized_actual.items())},
        "configured_layers": sorted(configured_normalized),
        "unverified_layers": unverified_layers,
        "parse_error": parse_error,
    }


def print_matrix_validation(report: dict, results: dict | None = None) -> None:
    a = report["not_in_case_file"]
    b = report["not_in_matrix"]
    c = report["retired_in_matrix"]
    d = report.get("layer_mismatches", [])
    parse_error = report.get("parse_error", "")
    missing_files = (results or {}).get("missing_files", [])
    missing_layered_files = (results or {}).get("missing_layered_files", [])
    invalid_layer_suites = (results or {}).get("invalid_layer_suites", [])
    by_layer = report["matrix_tcs_by_layer"]
    actual_by_layer = report.get("actual_tcs_by_layer", {})
    configured_layers = report.get("configured_layers", [])
    configured_layer_set = set(configured_layers)
    excluded_layered_layers = sorted(
        (
            set((results or {}).get("excluded_layered_layers", []))
            & (set(by_layer) & _MATRIX_ENFORCED_LAYERS)
        ) - configured_layer_set
    )
    unverified_layers = report.get("unverified_layers", [])
    blocking_unverified_layers = unverified_layers if configured_layers else []
    layer_counts = ", ".join(f"{layer}={len(tcs)}" for layer, tcs in sorted(by_layer.items()))
    print(f"Matrix layers: {layer_counts or '(none parsed)'}")
    if parse_error:
        print(f"Matrix parse error: {parse_error}")
    if configured_layers:
        print(f"Configured suite layers: {', '.join(configured_layers)}")
    if unverified_layers:
        print(f"Unverified matrix layers: {', '.join(unverified_layers)} (no matching suite layer configured)")
    if actual_by_layer:
        actual_counts = ", ".join(f"{layer}={len(tcs)}" for layer, tcs in sorted(actual_by_layer.items()))
        print(f"Actual suite layers: {actual_counts}")
    elif configured_layers:
        print("Actual suite layers: (configured, but no linked TC evidence found)")
    else:
        print("Actual suite layers: (not configured; layer enforcement skipped)")
    if missing_files:
        print(f"Missing JUnit XML: {len(missing_files)} file(s)")
    if missing_layered_files:
        print(f"Missing layered JUnit XML: {len(missing_layered_files)} file(s)")
    if invalid_layer_suites:
        print(f"Invalid suite layer config: {len(invalid_layer_suites)} suite(s)")
    if excluded_layered_layers:
        print(f"Excluded matrix-gate layers still claimed in matrix: {', '.join(excluded_layered_layers)}")
    if not (a or b or c or d or parse_error or blocking_unverified_layers or missing_files or missing_layered_files or invalid_layer_suites or excluded_layered_layers):
        if unverified_layers:
            print("\n⚠ The matrix and the case file have the same cases; layer coverage is unverified.")
            return
        print("\n✅ The matrix and the case file have the same cases.")
        return
    print(f"\nDrift: +{len(a)} matrix-only, -{len(b)} missing from matrix, ~{len(c)} retired-in-matrix, !{len(d)} layer-mismatch")
    if parse_error:
        print("\n⚠ Matrix could not be parsed:")
        print("  Use canonical headers: unit, contract, integration, e2e, manual, blocked.")
    if a:
        print(f"\n⚠ In the matrix but NOT in the case file ({len(a)}):")
        print("  Add these cases to the case file, or remove them from the matrix.")
        for tc_id in a:
            print(f"    {tc_id}")
    if b:
        print(f"\n⚠ Active in the case file but NOT in the matrix ({len(b)}):")
        print("  Pick a layer for each and add to the matrix.")
        for tc_id in b[:30]:
            print(f"    {tc_id}")
        if len(b) > 30:
            print(f"    ... and {len(b) - 30} more")
    if c:
        print(f"\n⚠ In the matrix but retired in the case file ({len(c)}):")
        print("  Remove them from the matrix.")
        for tc_id in c:
            print(f"    {tc_id}")
    if d:
        print(f"\n⚠ Matrix layer claim not covered by configured suite layer ({len(d)}):")
        print("  Either move the TC to the actual layer, add suite layer metadata, add matching test coverage, or mark it manual/blocked with owner.")
        for item in d[:30]:
            actual = ", ".join(item["actual"]) if item["actual"] else "none"
            print(f"    {item['tc_id']}: declared={item['declared']} actual={actual}")
        if len(d) > 30:
            print(f"    ... and {len(d) - 30} more")
    if missing_layered_files:
        print(f"\n⚠ Configured layer suites did not produce JUnit XML ({len(missing_layered_files)}):")
        print("  Run suites first in the same CI job, fix the results_file path, or disable matrix fail mode.")
        for path in missing_layered_files[:10]:
            print(f"    {path}")
        if len(missing_layered_files) > 10:
            print(f"    ... and {len(missing_layered_files) - 10} more")
    elif missing_files:
        print(f"\n⚠ Configured suites did not produce JUnit XML ({len(missing_files)}):")
        print("  Run suites first in the same CI job, or fix the results_file path.")
        for path in missing_files[:10]:
            print(f"    {path}")
        if len(missing_files) > 10:
            print(f"    ... and {len(missing_files) - 10} more")
    if invalid_layer_suites:
        print(f"\n⚠ Invalid suite layer config ({len(invalid_layer_suites)}):")
        print("  Use unit, contract, integration, or e2e (suite aliases such as api/browser normalize).")
        for item in invalid_layer_suites[:10]:
            print(f"    {item.get('suite')}: layer={item.get('layer')}")
        if len(invalid_layer_suites) > 10:
            print(f"    ... and {len(invalid_layer_suites) - 10} more")
    if excluded_layered_layers:
        print("\n⚠ Matrix claims automated layers that are excluded from the matrix gate:")
        print("  Move those TCs to manual/blocked owner rows, or include the suite in the fast gate.")
        for layer in excluded_layered_layers:
            print(f"    {layer}")


def _matrix_validation_has_drift(report: dict) -> bool:
    return bool(
        report.get("not_in_case_file")
        or report.get("not_in_matrix")
        or report.get("retired_in_matrix")
        or report.get("layer_mismatches")
        or report.get("parse_error")
    )


def _matrix_gate_should_fail(report: dict, results: dict) -> bool:
    missing_files = results.get("missing_files", [])
    missing_gate_layers = set(results.get("missing_layered_layers", []))
    invalid_layer_suites = results.get("invalid_layer_suites", [])
    configured_layers = set(report.get("configured_layers", []))
    excluded_claimed_layers = set(results.get("excluded_layered_layers", [])) & (
        set(report.get("matrix_tcs_by_layer", {})) & _MATRIX_ENFORCED_LAYERS
    ) - configured_layers
    return bool(
        _matrix_validation_has_drift(report)
        or missing_files
        or (report.get("configured_layers") and report.get("unverified_layers"))
        or missing_gate_layers
        or invalid_layer_suites
        or excluded_claimed_layers
    )


# ── What the results mean ─────────────────────────────────────────────────────

@dataclass
class Reason:
    """Why the verdict is not "ready"."""
    stops: bool        # not ready for release; otherwise somebody has to look at it before the release
    text: str
    names: list[str]   # the cases, tests or suites that it is about
    section: str = ""  # the title of the section with the details


@dataclass
class Summary:
    """Everything that the page and the terminal show."""
    has_case_file: bool
    cases_file: str
    active: list[Case]
    retired: list[Case]
    status: dict[str, str]                 # the result of each active case
    tests_of: dict[str, list[dict]]        # the tests of each case
    run: dict                              # see collect_results
    without_case: list[dict]               # failed and blocked tests that belong to no active case
    wrong_links: list[tuple[dict, str, str]]  # (test, case ID, what is wrong)
    coverage: dict | None
    changes: dict | None                   # see compare; None if there is nothing to compare with
    last_time: str
    title: str = ""
    reasons: list[Reason] = field(default_factory=list)

    @property
    def by_hand(self) -> list[Case]:
        return [case for case in self.active if case.by_hand]


def summarize(run: dict, cases: list[Case] | None, cases_file: str = DEFAULT_CASES_FILE,
              coverage: dict | None = None, last: dict | None = None) -> Summary:
    tests_of: dict[str, list[dict]] = defaultdict(list)
    for test in run["tests"]:
        for tc_id in dict.fromkeys(test["tc_ids"]):
            tests_of[tc_id].append(test)
    active = [case for case in cases or [] if not case.retired]
    retired = [case for case in cases or [] if case.retired]
    status = {case.id: worst([test["status"] for test in tests_of[case.id]] + [case.by_hand] * bool(case.by_hand))
              for case in active}
    retired_ids = {case.id for case in retired}
    summary = Summary(
        has_case_file=cases is not None, cases_file=cases_file, active=active, retired=retired, status=status,
        tests_of=tests_of, run=run,
        without_case=[test for test in run["tests"]
                      if test["status"] in PROBLEMS and not any(tc_id in status for tc_id in test["tc_ids"])],
        wrong_links=[(test, tc_id, "there is no case file" if cases is None else
                      "the case is retired" if tc_id in retired_ids else "the case file does not have this case")
                     for test in run["tests"] for tc_id in dict.fromkeys(test["tc_ids"]) if tc_id not in status],
        coverage=coverage,
        changes=compare(_statuses_by_test(run["tests"]), last["tests"]) if last else None,
        last_time=last["timestamp"] if last else "")
    summary.reasons = _reasons(summary)
    if any(reason.stops for reason in summary.reasons):
        summary.title = "Not ready for release"
    elif summary.reasons:
        summary.title = "Check before release"
    elif active:
        summary.title = "Ready for release"
    elif all(test["status"] == "passed" for test in run["tests"]):
        summary.title = "All tests passed"  # without a case, nobody has said what has to be tested
    else:
        summary.title = "No test failed"
    return summary


def _reasons(summary: Summary) -> list[Reason]:
    """Everything that speaks against a release, first what stops it. Only this function decides about it."""
    run, suites = summary.run, summary.run["suites"]
    unreadable = [suite for suite in suites if suite["problem"]]
    failed_alone = [suite for suite in suites if suite["command_failed"] and not suite["problem"]
                    and not any(test["status"] == "failed" for test in suite["tests"])]
    found: list[Reason] = []

    def add(stops: bool, things: list, one: str, many: str, name, section: str) -> None:
        if things:
            text = one if len(things) == 1 else many.format(len(things))
            found.append(Reason(stops, text, [name(thing) for thing in things], section))

    def suite_name(suite: dict) -> str:
        return suite["name"]

    def case_name(case: Case) -> str:
        return f"{case.id} {case.feature}".strip()

    if not run["tests"] and not summary.by_hand:
        found.append(Reason(True, "There is no result", [], SUITES))
    add(True, [suite for suite in unreadable if suite["in_gate"]],
        "1 suite has no readable results", "{} suites have no readable results", suite_name, SUITES)
    add(True, failed_alone, "1 test command failed, but none of its tests",
        "{} test commands failed, but none of their tests", suite_name, SUITES)
    if run["failed_without_reason"]:
        found.append(Reason(True, "The test command failed, but none of its tests", [], SUITES))
    if summary.has_case_file:
        add(True, summary.without_case, "1 failed or blocked test belongs to no active case",
            "{} failed or blocked tests belong to no active case", full_name, FAILED)
    else:
        add(True, summary.without_case, "1 test failed or is blocked", "{} tests failed or are blocked",
            full_name, FAILED)
    for stops, which in ((True, "P0 case"), (False, "case below P0")):
        cases = [case for case in summary.active if (case.priority == "P0") == stops]
        plural = which.replace("case", "cases")
        for status, one, many, section in (
                ("failed", "failed", "failed", FAILED), ("blocked", "is blocked", "are blocked", FAILED),
                ("skipped", "was skipped", "were skipped", NOT_TESTED_YET),
                (NOT_TESTED, "is not tested", "are not tested", NOT_TESTED_YET)):
            add(stops, [case for case in cases if summary.status[case.id] == status],
                f"1 {which} {one}", f"{{}} {plural} {many}", case_name, section)
    add(False, [suite for suite in unreadable if not suite["in_gate"]],
        "1 suite outside of the gate has no readable results", "{} suites outside of the gate have no readable results",
        suite_name, SUITES)
    add(False, [suite for suite in suites if not suite["problem"] and not suite["tests"]],
        "The results of 1 suite contain no test", "The results of {} suites contain no test", suite_name, SUITES)
    add(False, run["lost_links"], "1 link between a test and a case was not used",
        "{} links between tests and cases were not used", lambda link: link["test"], LINKS)
    if summary.has_case_file:
        add(False, summary.wrong_links, "1 test names an unknown or retired case",
            "Tests name unknown or retired cases {} times", lambda link: f"{link[1]} in {full_name(link[0])}", LINKS)
    elif summary.wrong_links:
        found.append(Reason(False, f"Tests name cases, but there is no case file {summary.cases_file}",
                            list(dict.fromkeys(tc_id for _, tc_id, _ in summary.wrong_links)), LINKS))
    return found


def full_name(test: dict) -> str:
    return f"{test['name']} ({test['classname']})" if test["classname"] else test["name"]


def first_three(names: list[str]) -> str:
    more = f", and {len(names) - 3} more" if len(names) > 3 else ""
    return ", ".join(names[:3]) + more


def counted(statuses) -> list[tuple[str, int]]:
    """How often each status appears, the worst one first."""
    counts = Counter(statuses)
    return [(status, counts[status]) for status in ORDER if counts[status]]


def in_words(statuses) -> str:
    return ", ".join(f"{count} {status}" for status, count in counted(statuses))


def _by_hand_in_words(summary: Summary) -> str:
    """How many results come from people, and how old they are: the script cannot know if they still hold."""
    cases = summary.by_hand
    if not cases:
        return ""
    oldest = min(case.tested_on for case in cases)
    days = max(0, (date.today() - oldest).days)
    age = "today" if days == 0 else "1 day ago" if days == 1 else f"{days} days ago"
    if len(cases) == 1:
        return f"1 result was entered by hand, on {oldest} ({age})."
    return f"{len(cases)} results were entered by hand. The oldest one is of {oldest} ({age})."


# ── The page ──────────────────────────────────────────────────────────────────

SUITES = "Suites without results"
FAILED = "Failed and blocked"
NOT_TESTED_YET = "Cases that are not tested yet"
LINKS = "Links between tests and cases that do not work"

SIGNS = {"failed": "✕", "blocked": "!", "skipped": "–", NOT_TESTED: "○", "passed": "✓"}
MESSAGE_LIMIT = 4000      # characters of a message on the page
WHOLE_MESSAGES = 200      # the other failed tests show only the first line, so that a browser can open the page

STYLE = """
:root{color-scheme:light dark;--page:#f3f3f1;--card:#fff;--text:#1a1a19;--quiet:#5a5955;--line:#d9d8d3;--link:#1b57b0;
--passed:#0aac23;--failed:#b71c1c;--blocked:#fbb315;--skipped:#8a8a8a}
@media (prefers-color-scheme:dark){:root{--page:#0b0b0b;--card:#191919;--text:#ececea;--quiet:#adaca6;--line:#3a3a38;
--link:#8db8f5;--failed:#c43333}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--text);font:1rem/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
main{max-width:64rem;margin:0 auto;padding:1rem}
h1{font-size:1.25rem;margin:0}
h2{font-size:1.15rem;margin:0 0 .6rem}
h3{font-size:1rem;margin:0}
p,ul,dl{margin:.4rem 0}
ul{padding-left:1.2rem}
a{color:var(--link)}
section{background:var(--card);border:1px solid var(--line);border-radius:.5rem;padding:1rem;margin:1rem 0}
:focus-visible{outline:3px solid var(--link);outline-offset:2px}
.quiet{color:var(--quiet);font-size:.9rem}
.name{font-family:ui-monospace,Consolas,monospace;font-size:.92em}
.verdict{border-left:.6rem solid var(--passed)}
.verdict.stop{border-left-color:var(--failed)}
.verdict.check{border-left-color:var(--blocked)}
.verdict h2{font-size:1.6rem;line-height:1.25}
.mark{display:inline-block;border:.36rem solid var(--skipped);margin-right:.4rem}
.mark.passed{border-color:var(--passed)}
.mark.failed{border-color:var(--failed)}
.mark.blocked{border-color:var(--blocked)}
.mark.open{border-width:1px;padding:.3rem}
.status{white-space:nowrap}
.new{border:1px solid;border-radius:.3rem;padding:0 .3rem;font-size:.85rem}
.tiles{display:flex;flex-wrap:wrap;gap:.4rem 1.6rem;margin:.6rem 0}
.tiles div{display:flex;flex-direction:column-reverse}
.tiles dt{font-size:.9rem}
.tiles dd{margin:0;font-size:1.7rem;line-height:1.2;font-weight:600}
.bar{display:block;margin:.6rem 0}
.bar rect{stroke:var(--card);stroke-width:2}
.bar .passed{fill:var(--passed)}
.bar .failed{fill:var(--failed)}
.bar .blocked{fill:var(--blocked)}
.bar .skipped{fill:var(--skipped)}
.bar .open{fill:var(--card);stroke:var(--skipped);stroke-width:1}
.entry{border-top:1px solid var(--line);padding:.7rem 0}
.entry p{margin:.15rem 0}
details{margin:.3rem 0}
summary{cursor:pointer;padding:.2rem 0}
pre{white-space:pre-wrap;margin:.4rem 0;padding:.6rem;background:var(--page);border-radius:.3rem;font-size:.85rem;
max-width:100%}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{text-align:left;vertical-align:top;padding:.4rem .6rem .4rem 0;border-top:1px solid var(--line)}
th{font-size:.9rem}
th:last-child{width:30%}
@media print{body{background:none}section{break-inside:auto;border-color:#999}}
"""

POLICY = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
          f"style-src 'sha256-{base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()}'")


class Html(str):
    """HTML that is safe to put into the page. Only `tag` makes it. Any other text is data."""


def tag(name: str, /, *children, **attributes) -> Html:
    """Build an element. Text and the values of attributes are escaped, so data cannot become HTML.
    `class_` stands for class, and `_` for `-`. An attribute that is True has no value."""
    written = [name]
    for key, value in attributes.items():
        if value is None or value is False:
            continue
        key = key.rstrip("_").replace("_", "-")
        written.append(key if value is True else f'{key}="{html.escape(str(value))}"')
    start = Html(f"<{' '.join(written)}>")
    return start if name in ("meta", "br") else Html(f"{start}{_inner(children)}</{name}>")


def _inner(children) -> str:
    parts = []
    for child in children:
        if isinstance(child, (list, tuple)):
            parts.append(_inner(child))
        elif child is not None:
            parts.append(child if isinstance(child, Html) else html.escape(str(child), quote=False))
    return "".join(parts)


def _with_breaks(text: str) -> list:
    """A cell of the case file: `<br>` is the only way to write a line break in a Markdown table."""
    lines: list = []
    for line in re.split(r"<br\s*/?>", text, flags=re.I):
        lines += [tag("br"), line]
    return lines[1:]


def _status(status: str, *more) -> Html:
    return tag("span", _mark(status), tag("span", SIGNS[status], aria_hidden="true"), " ", status, *more, class_="status")


def _mark(status: str) -> Html:
    return tag("span", class_=f"mark {'open' if status == NOT_TESTED else status}")


def _quiet(*children) -> Html:
    return tag("p", *children, class_="quiet")


def _data(text: str) -> Html:
    """A name from the project in the middle of our own text. Arabic, for example, runs from right to
    left. Without this element, it would also move the words and numbers next to it."""
    return tag("bdi", text)


def _name(text: str) -> Html:
    return tag("bdi", text, class_="name")


def _case_name(case: Case) -> list:
    return [case.id, " ", _data(case.feature), f" ({case.priority})"]


def _test(test: dict) -> list:
    return [_name(test["name"]), tag("span", " ", _data(test["classname"]), class_="quiet") if test["classname"] else None]


def _list(items: list, visible: int = 10) -> list:
    """A list that shows the first items, and the others when somebody opens them."""
    rest = items[visible:]
    return [tag("ul", [tag("li", item) for item in items[:visible]]),
            tag("details", tag("summary", f"{len(rest)} more"), tag("ul", [tag("li", item) for item in rest]))
            if rest else None]


def _table(head: list[str], rows: list[list]) -> Html:
    return tag("table", tag("thead", tag("tr", [tag("th", cell, scope="col") for cell in head])),
               tag("tbody", [tag("tr", [tag("td", cell) for cell in row]) for row in rows]))


def _tiles(statuses: list[str], total: str) -> Html:
    return tag("dl", tag("div", tag("dt", total), tag("dd", len(statuses))),
               [tag("div", tag("dt", _status(status)), tag("dd", count)) for status, count in counted(statuses)],
               class_="tiles")


def _bar(statuses: list[str]) -> Html:
    """The shares of the statuses. A share that is too small to see gets a little more width."""
    counts = counted(statuses)
    widths = [max(count / len(statuses), 0.015) for _, count in counts]
    parts, left = [], 0.0
    for (status, _), width in zip(counts, widths):
        width = 100 * width / sum(widths)
        parts.append(tag("rect", x=f"{left:.2f}%", y=1, width=f"{width:.2f}%", height=14,
                         class_="open" if status == NOT_TESTED else status))
        left += width
    parts.sort(key=lambda part: 'class="open"' in part)  # its line would disappear under the next share
    return tag("svg", parts, class_="bar", width="100%", height=16, role="img", aria_label=in_words(statuses))


def build_page(summary: Summary, facts: list[str], project: str) -> str:
    sections = [(title, content) for title, content in (
        (SUITES, _suites_section(summary)),
        ("Results", _counts_section(summary)),
        (FAILED, _failed_section(summary)),
        ("Since the last run", _changes_section(summary)),
        (NOT_TESTED_YET, _not_tested_section(summary)),
        (LINKS, _links_section(summary)),
        ("All cases by module", _cases_section(summary)),
        ("Cases by layer and type", _layers_section(summary)),
        ("All tests by suite", _tests_section(summary))) if content]
    ids = {title: f"s{number}" for number, (title, _) in enumerate(sections, 1)}
    level = "stop" if any(reason.stops for reason in summary.reasons) else "check" if summary.reasons else ""
    by_hand = _by_hand_in_words(summary)
    page = tag(
        "html",
        tag("head", tag("meta", charset="utf-8"),
            tag("meta", http_equiv="Content-Security-Policy", content=POLICY),
            tag("meta", name="viewport", content="width=device-width, initial-scale=1"),
            tag("title", f"{summary.title}: {project}"), tag("style", STYLE)),
        tag("body", tag(
            "main",
            tag("header", tag("h1", "Test report: ", project), _quiet(" · ".join(facts))),
            tag("section", tag("h2", summary.title),
                tag("ul", [tag("li", tag("a", reason.text, href=f"#{ids[reason.section]}")
                               if reason.section in ids else reason.text,
                               _first_three(reason.names))
                           for reason in summary.reasons]) if summary.reasons else None,
                tag("p", by_hand) if by_hand else None,
                class_=f"verdict {level}".strip()),
            [tag("section", tag("h2", title), content, id=ids[title]) for title, content in sections])),
        lang="en")
    return f"<!doctype html>\n{page}\n"


def _first_three(names: list[str]) -> list:
    """The same as first_three, for the page."""
    shown = [[", ", _data(name)] for name in names[:3]]
    return [": ", shown[0][1:], shown[1:], first_three(names)[len(first_three(names[:3])):]] if names else []


def _suites_section(summary: Summary) -> list:
    items = []
    for suite in summary.run["suites"]:
        failed_alone = suite["command_failed"] and not any(test["status"] == "failed" for test in suite["tests"])
        if suite["problem"]:
            what = ["no readable results in ", _data(suite["file"]), ": "] if suite["file"] else []
            what += [suite["problem"], ". Its command failed" if suite["command_failed"] else None]
        elif failed_alone:
            what = ["its command failed, but none of its tests"]
            what += [". ", _data(suite["file"]), " contains no test"] if not suite["tests"] else []
        elif not suite["tests"]:
            what = [_data(suite["file"]), " contains no test"]
        else:
            continue
        items.append([tag("strong", _data(suite["name"])), ": ", what, "" if suite["in_gate"] else ". It is outside of the gate"])
    if not items:
        return []
    return [tag("p", "The numbers below do not contain the tests that are missing here."), _list(items)]


def _counts_section(summary: Summary) -> list:
    tests = [test["status"] for test in summary.run["tests"]]
    content: list = []
    if summary.has_case_file:
        statuses = [summary.status[case.id] for case in summary.active]
        content += [_tiles(statuses, "cases"), _bar(statuses) if statuses else None]
        urgent = [case for case in summary.active if case.priority == "P0"]
        if urgent:
            passed = sum(summary.status[case.id] == "passed" for case in urgent)
            content.append(tag("p", f"{passed} of {len(urgent)} P0 cases passed."))
    else:
        content.append(tag("p", "There is no case file, so this report covers only the tests. "
                           f"To see your test cases here, write them into {summary.cases_file}."))
    if tests:
        content.append(_tiles(tests, "tests"))
    if summary.coverage:
        content.append(tag("p", f"Line coverage: {coverage_in_words(summary.coverage)}"))
    return content


def coverage_in_words(coverage: dict) -> str:
    lines = f" ({coverage['covered']} of {coverage['valid']} lines)" if "covered" in coverage else ""
    return f"{coverage['rate'] * 100:.1f} %{lines}"


def _by_priority(status: str, cases: list[Case]) -> tuple:
    """Sorts P0 first, then tests without a case, then the rest, and failed before blocked."""
    return min((case.priority for case in cases), default="P0+"), ORDER.index(status)


def failures(summary: Summary) -> list[tuple[dict, list[Case]]]:
    """The failed and blocked tests with their active cases, by priority."""
    active = {case.id: case for case in summary.active}
    found = [(test, [active[tc_id] for tc_id in dict.fromkeys(test["tc_ids"]) if tc_id in active])
             for test in summary.run["tests"] if test["status"] in PROBLEMS]
    return sorted(found, key=lambda entry: _by_priority(entry[0]["status"], entry[1]))


def _failed_section(summary: Summary) -> list:
    new = {test for test, _, _ in summary.changes["new_failures"]} if summary.changes else set()
    entries = []
    for number, (test, cases) in enumerate(failures(summary)):
        first, _, rest = test["message"].partition("\n")
        is_new = (test["suite"], test["classname"], test["name"]) in new
        entries.append((_by_priority(test["status"], cases), tag(
            "div", tag("h3", _name(test["name"])),
            tag("p", _status(test["status"]), " ", tag("span", "new", class_="new") if is_new else None),
            _quiet([_data(test["classname"]), " · "] if test["classname"] else None, "suite ", _data(test["suite"])),
            [tag("p", _case_name(case)) for case in cases]
            or (tag("p", "This test belongs to no active case.") if summary.has_case_file else None),
            tag("p", first[:300] + ("…" if len(first) > 300 else "")) if first else
            _quiet("The results contain no message."),
            _whole_message(test, number) if rest or len(first) > 300 else None,
            class_="entry")))
    for case in summary.active:
        if case.by_hand in PROBLEMS:
            entries.append((_by_priority(case.by_hand, [case]), tag(
                "div", tag("h3", _case_name(case)),
                tag("p", _status(case.by_hand), " by hand: ", case.note), class_="entry")))
    return [entry for _, entry in sorted(entries, key=lambda entry: entry[0])]


def _whole_message(test: dict, number: int) -> Html:
    message = test["message"]
    if number >= WHOLE_MESSAGES:
        return _quiet("The whole message is in ", _data(test["file"]), ".")
    missing = len(message) - MESSAGE_LIMIT
    return tag("details", tag("summary", "Whole message"), tag("pre", message[:MESSAGE_LIMIT]),
               _quiet(f"{missing} more characters are in ", _data(test["file"]), ".") if missing > 0 else None)


def _changes_section(summary: Summary) -> list:
    if summary.changes is None:
        return []
    content: list = [_quiet(f"Compared with the run of {summary.last_time}.")]
    for key, title in (("new_failures", "Newly failed or blocked"), ("fixed", "Fixed"), ("other", "Other changes"),
                       ("gone", "Tests that have no result any more")):
        changes = summary.changes[key]
        if changes:
            content += [tag("h3", f"{title} ({len(changes)})"),
                        _list([[_name(name), tag("span", " ", [_data(classname), " "] if classname else None, "· suite ",
                                                 _data(suite), f": {old or 'no result'} → {now or 'no result'}",
                                                 class_="quiet")]
                               for (suite, classname, name), old, now in changes])]
    if len(content) == 1:
        content.append(tag("p", "Nothing has changed."))
    return content


def _not_tested_section(summary: Summary) -> list:
    cases = [case for case in summary.active if summary.status[case.id] in (NOT_TESTED, "skipped")]
    items = []
    for case in sorted(cases, key=lambda case: case.priority):
        reasons = [test["message"].partition("\n")[0] for test in summary.tests_of[case.id] if test["message"]]
        why = "; ".join(dict.fromkeys([*reasons, *([f"by hand: {case.note}"] if case.by_hand else [])]))
        items.append([_case_name(case), " ", _status(summary.status[case.id]),
                      f": {why}" if why else None])
    return _list(items) if items else []


def why_not_used(link: dict) -> str:
    if not link["tc_ids"]:  # see load_sidecar
        return "this line cannot be read"
    if link["found"]:
        return "several tests have this name, and it is not clear which one is meant"
    return "the results contain no such test"


def _links_section(summary: Summary) -> list:
    content: list = []
    lost = summary.run["lost_links"]
    if lost:
        content += [
            tag("h3", f"Links that were not used ({len(lost)})"),
            _list([[_name(link["test"]), f" {', '.join(link['tc_ids'])}: {why_not_used(link)}"] for link in lost]),
            tag("p", "Common causes:"),
            tag("ul", [tag("li", cause) for cause in (
                "The tests stopped early, or the command selects only a part of them.",
                "The results file of the tests is not in test_suites in the config.",
                'Jest runs without JEST_JUNIT_CLASSNAME="{filepath}".',
                "tcTest stands in a plain describe or group. Use tcDescribe or tcGroup there.",
                "The project has an old copy of the helper. Update it together with gen_report.py.")])]
    if summary.wrong_links:
        content += [tag("h3", f"Links to cases that do not count ({len(summary.wrong_links)})"),
                    _list([[_test(test), f": {tc_id}, {why}"] for test, tc_id, why in summary.wrong_links])]
    return content


def _cases_section(summary: Summary) -> list:
    modules: dict[str, list[Case]] = defaultdict(list)
    for case in summary.active:
        modules[case.module].append(case)
    content: list = [
        tag("details", tag("summary", _data(module), f": {_cases_in_words(summary, cases)}"),
            _table(["Case", "Status"], [[_case(summary, case), [
                _status(summary.status[case.id]),
                tag("div", "by hand: ", case.by_hand, " (", case.note, ")", class_="quiet") if case.by_hand else None]]
                for case in cases]))
        for module, cases in modules.items()]
    if summary.retired:
        content.append(tag("details", tag("summary", f"Retired cases, not counted: {len(summary.retired)}"),
                           _list([[case.id, " ", _data(case.feature), f": {case.note}" if case.note else None]
                                  for case in summary.retired], visible=len(summary.retired))))
    return content


def _cases_in_words(summary: Summary, cases: list[Case]) -> str:
    return f"{len(cases)} {'case' if len(cases) == 1 else 'cases'} ({in_words(summary.status[case.id] for case in cases)})"


def _case(summary: Summary, case: Case) -> list:
    parts = [(title, value) for title, value in (
        ("Preconditions", case.preconditions), ("Steps", case.steps), ("Expected result", case.expected)) if value]
    tests = summary.tests_of[case.id]
    return [tag("strong", case.id), " ", _data(case.feature),
            _quiet(case.priority, [[" · ", _data(part)] for part in (case.layer, case.type) if part]),
            tag("details", tag("summary", "Details"),
                [tag("p", tag("strong", title), tag("br"), _with_breaks(value)) for title, value in parts],
                [tag("p", tag("strong", "Tests")), tag("ul", [tag("li", _test(test), " ", _status(test["status"]))
                                                              for test in tests])] if tests else None)
            if parts or tests else None]


def _layers_section(summary: Summary) -> list:
    content: list = []
    for title, value_of in (("Layer", lambda case: case.layer), ("Type", lambda case: case.type)):
        groups: dict[str, list[Case]] = defaultdict(list)
        for case in summary.active:
            groups[value_of(case)].append(case)
        if set(groups) - {""}:
            content += [tag("h3", title), tag("ul", [
                tag("li", _data(value or "not given"), f": {_cases_in_words(summary, cases)}")
                for value, cases in sorted(groups.items())])]
    return content


def _tests_section(summary: Summary) -> list:
    content = []
    for suite in summary.run["suites"]:
        tests = [test for test in suite["tests"] if test["suite"] == suite["name"]]
        if not tests:
            continue
        kind = [[f", {word} ", _data(suite[word])] for word in ("layer", "type") if suite[word]]
        content.append(tag(
            "details", tag("summary", _data(suite["name"]), kind, f": {len(tests)} {'test' if len(tests) == 1 else 'tests'} "
                           f"({in_words(test['status'] for test in tests)})"),
            _table(["Test", "Status"], [[
                [_test(test), _quiet(", ".join(dict.fromkeys(test["tc_ids"]))) if test["tc_ids"] else None],
                [_status(test["status"]), _quiet(test["message"].partition("\n")[0][:300])
                 if test["status"] in ("skipped", "blocked") and test["message"] else None]]
                for test in sorted(tests, key=lambda test: ORDER.index(test["status"]))])))
    return content


# ── The terminal ──────────────────────────────────────────────────────────────

def _on_one_line(text: str) -> str:
    """Text of a test or a case for the terminal. Control characters could change what the terminal shows."""
    return "".join(char if char.isprintable() else " " for char in text)


def print_summary(summary: Summary) -> None:
    lines = [summary.title]
    lines += [f"  - {reason.text}" + (f": {first_three(reason.names)}" if reason.names else "")
              for reason in summary.reasons]
    if summary.by_hand:
        lines.append(_by_hand_in_words(summary))
    if summary.has_case_file:
        cases = f"{len(summary.active)} ({in_words(summary.status.values())})" if summary.active else "0"
        lines.append(f"Cases: {cases}, and {len(summary.retired)} retired, from {summary.cases_file}")
    else:
        lines.append(f"Cases: there is no case file {summary.cases_file}")
    tests = summary.run["tests"]
    lines.append(f"Tests: {len(tests)}" + (f" ({in_words(test['status'] for test in tests)})" if tests else ""))
    if summary.coverage:
        lines.append(f"Line coverage: {coverage_in_words(summary.coverage)}")
    failed = failures(summary)
    if failed:
        lines.append(f"{FAILED}:")
    for test, cases in failed[:20]:
        names = "".join(f" [{case.id}]" for case in cases)
        message = test["message"].partition("\n")[0][:200]
        lines.append(f"  {test['status']}: {full_name(test)}{names}" + (f": {message}" if message else ""))
    if len(failed) > 20:
        lines.append(f"  and {len(failed) - 20} more")
    print("\n".join(map(_on_one_line, lines)))


# ── Config, exit code and command line ────────────────────────────────────────

_FEISHU_KEYS = ("base_token", "table_id", "folder_token", "report_doc_url")


def load_config(path: str) -> dict:
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ReportError(f"The config {path} does not exist. references/report-config-schema.md of the skill "
                          "test-artifact-management has an example.") from None
    except (OSError, ValueError) as exc:
        raise ReportError(f"Cannot read the config {path}: {exc}") from None
    suites = config.get("test_suites", []) if isinstance(config, dict) else None
    if not isinstance(suites, list) or not all(isinstance(suite, dict) for suite in suites):
        raise ReportError(f"The config {path} has to be a JSON object, and test_suites a list of objects.")
    texts = ("name", "command", "results_file", "coverage_file", "layer", "test_type")
    no_text = [key for part, keys in ((config, ("cases_file",)), *((suite, texts) for suite in suites))
               for key in keys if not isinstance(part.get(key, ""), str)]
    if no_text:
        raise ReportError(f"In the config {path}, {', '.join(dict.fromkeys(no_text))} has to be a text.")
    used = [key for key in _FEISHU_KEYS if config.get(key)]
    if used:
        raise ReportError(
            f"The config {path} still has {', '.join(used)}. This version does not work with Feishu any more: "
            f"it reads the test cases from {DEFAULT_CASES_FILE} and writes the report to {REPORT_PAGE}.\n"
            "Without your cases, the report would leave out every P0 case that is not tested. So first export "
            "them with the old version of this script: --inventory-md > cases-from-feishu.md\n"
            f"Check that the file is not empty, add what is missing to {DEFAULT_CASES_FILE}, and then delete "
            "these keys from the config.")
    return config


def _load_project_cases(config: dict, *, required: bool) -> tuple[list[Case] | None, str]:
    """The cases, and the path of the case file. None without a case file, if that is allowed."""
    path = config.get("cases_file") or DEFAULT_CASES_FILE
    if not required and not config.get("cases_file") and not Path(path).exists():
        return None, path
    cases = load_cases(Path(path))
    print(f"  {len(cases)} cases in {path}", file=sys.stderr)
    return cases, path


def _compute_exit_code(fail_on: str, suite_failed: bool, results: dict) -> int:
    """The exit code of the process, by --fail-on:
       any: a test command failed, a suite has no readable results, or a test failed or is blocked
       tc-failures: only failed and blocked tests
       suite-only: only a test command that failed, or a suite without readable results
       never: always 0
    With TC_SIDECAR_STRICT=1, a link that was not used fails the run too, except with `never`.

    A suite without readable results counts like a failed command, because the tests may have run
    outside of this script, for example in the Makefile.
    """
    if fail_on == "never":
        return 0
    lost = results["lost_links"]
    if results["excluded_missing_files"]:
        # A suite outside the gate that has no results must not fail the run. Its links have no test.
        lost = [link for link in lost if link["found"] or not link["tc_ids"]]
    if lost and os.environ.get("TC_SIDECAR_STRICT", "").lower() in ("1", "true", "yes"):
        return 1
    suite_or_infra = suite_failed or bool(results["missing_files"])
    tc_failed = any(status in PROBLEMS for status in results["linked"].values()) or \
        any(test["status"] in PROBLEMS for test in results["untracked"])
    if fail_on == "suite-only":
        return int(suite_or_infra)
    if fail_on == "tc-failures":
        return int(tc_failed)
    return int(suite_or_infra or tc_failed)


def _exit_with_gate(fail_on: str, suite_failed: bool, results: dict) -> None:
    rc = _compute_exit_code(fail_on, suite_failed, results)
    if rc:
        print(f"⚠ Exiting non-zero (--fail-on={fail_on}): a test failed or is blocked, a test command failed, "
              "results are missing, or links were not used.", file=sys.stderr)
    sys.exit(rc)


def _keep_for_the_next_run(results: dict, run_id: str, timestamp: str) -> None:
    """Save the results for the next comparison, except if this would replace good data with less:
    a suite in the gate has no results, a suite has no test any more, or there is not a single test."""
    tests = _statuses_by_test(results["tests"])
    had_tests = {suite for suite, _, _ in load_last_run(run_id).get("tests", {})}
    if results["missing_files"]:
        print(f"  ⚠ Some suites have no readable results. {LAST_RUN} still has the run before", file=sys.stderr)
    elif any(suite["name"] in had_tests and not suite["tests"] for suite in results["suites"] if suite["in_gate"]):
        print(f"  ⚠ A suite that had tests has none now. {LAST_RUN} still has the run before", file=sys.stderr)
    elif not tests:
        print(f"  This run has no results to compare. {LAST_RUN} still has the run before", file=sys.stderr)
    else:
        save_last_run(run_id, timestamp, tests)


def _run_tests(suites: list[dict], *, gate: bool) -> tuple[list[dict], set[str]]:
    """Run the commands of the suites. Returns the suites whose command failed, and the results files
    that were not written again. For the blocking matrix check, the old files come back in that case."""
    no_command = [_suite_name(suite) for suite in suites if not suite.get("command")]
    if no_command:
        raise ReportError(f"The config has no test command for {', '.join(no_command)}.")
    backups: dict[str, Path] = {}
    try:
        if gate:
            for path in _sweep_pre_gate_backups(suites):
                print(f"⚠ Restored the results that an earlier check had moved away: {path}", file=sys.stderr)
            backups = _clear_suite_result_files(suites)
        else:
            _delete_old_results(suites)
    except OSError as exc:
        raise ReportError(f"Could not delete the results of the last run: {exc}") from None
    except RuntimeError as exc:
        raise ReportError(str(exc)) from None
    if not suites:
        print("⚠ The config has no test_suites, so there is no test to run", file=sys.stderr)
    try:
        failed, restored = _run_suites_and_restore_backups(suites, backups)
    except RuntimeError as exc:
        raise ReportError(str(exc)) from None
    for path in restored:
        print(f"⚠ No suite wrote {path}. The old file is back, but it does not count", file=sys.stderr)
    return failed, set(restored)


def _check_matrix(args: argparse.Namespace, config: dict) -> None:
    """Compare the matrix with the case file, and with --matrix-drift-gate=fail also with new results."""
    suites = config.get("test_suites") or []
    gate = args.matrix_drift_gate == "fail"
    if not args.validate_matrix.strip():
        if gate:
            raise ReportError("--validate-matrix needs the path of the matrix.")
        print("⚠ --validate-matrix has no path, so nothing is checked.", file=sys.stderr)
        return
    if gate and not args.run_tests:
        raise ReportError("--matrix-drift-gate=fail needs --run-tests, because old results prove nothing.")
    cases, _ = _load_project_cases(config, required=True)
    to_run = [suite for suite in suites if _matrix_gate_enabled(suite)] if gate else suites
    if gate and not to_run:
        raise ReportError("--matrix-drift-gate=fail needs at least one suite without matrix_gate: false.")
    with _only_new_links() if gate else nullcontext():
        failed, stale = _run_tests(to_run, gate=gate) if args.run_tests else ([], set())
        results = collect_results(suites, parse_excluded=not gate, stale_result_files=stale, failed_commands=failed)
    if not gate:
        print("⚠ report-only: matrix drift is printed but does not affect exit code.", file=sys.stderr)
    report = validate_matrix(args.validate_matrix, cases, results["tc_layers"], results["configured_layers"],
                             results["unlayered_tcs"])
    print_matrix_validation(report, results)
    if gate:
        if _matrix_gate_should_fail(report, results):
            raise ReportError("The matrix does not fit the cases or the results.")
        _exit_with_gate(args.fail_on, bool(failed or stale), results)
    sys.exit(int(bool(failed) and args.fail_on != "never"))


def _write_report(args: argparse.Namespace) -> None:
    # First of all: if anything goes wrong from here on, no old page may look like the new one.
    try:
        REPORT_PAGE.unlink(missing_ok=True)
    except OSError as exc:
        raise ReportError(f"Could not delete the old report {REPORT_PAGE}: {exc}") from None
    config = load_config(args.config)
    suites = config.get("test_suites") or []
    cases, cases_file = _load_project_cases(config, required=False)
    failed, _ = _run_tests(suites, gate=False) if args.run_tests else ([], set())
    results = collect_results(suites, failed_commands=failed, tests_failed=args.tests_failed)
    run_id = _run_id(suites)
    now = datetime.now().astimezone().isoformat(sep=" ", timespec="minutes")
    summary = summarize(results, cases, cases_file, collect_coverage(suites), load_last_run(run_id))
    facts = [now, args.version or _default_version(), args.author or _default_author()]
    page = build_page(summary, [fact for fact in facts if fact], Path.cwd().name)
    try:
        REPORT_PAGE.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PAGE.write_text(page, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ReportError(f"Could not write the report {REPORT_PAGE}: {exc}") from None
    _keep_for_the_next_run(results, run_id, now)
    print_summary(summary)
    print(f"Report: {REPORT_PAGE}")
    _exit_with_gate(args.fail_on, bool(failed) or results["failed_without_reason"], results)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=f"Run the tests, and write the report {REPORT_PAGE}. The exit code says whether they passed.")
    parser.add_argument("--config", default=_default_config(),
                        help="the config (default: test/.report-config.json, or .report-config.json if there is none)")
    parser.add_argument("--run-tests", action="store_true",
                        help="delete the old results and run the commands of test_suites first")
    parser.add_argument("--tests-failed", action="store_true",
                        help="say that the command which ran the tests before this script failed")
    parser.add_argument("--author", help="who ran the tests (default: user.name of Git)")
    parser.add_argument("--version", help="the version that was tested (default: git describe)")
    parser.add_argument("--next-id", action="store_true",
                        help="only print the next free case ID of each module")
    parser.add_argument("--validate-matrix", metavar="MATRIX",
                        help="only compare this matrix, such as test/cases/test-matrix.md, with the case file: "
                             "every active case has to be in it, and no other")
    parser.add_argument("--matrix-drift-gate", choices=["warn", "fail"], default="warn",
                        help="with --validate-matrix: only report differences (default), or fail. "
                             "fail needs --run-tests")
    parser.add_argument("--fail-on", default="any", choices=["any", "tc-failures", "suite-only", "never"],
                        help="exit non-zero for any problem (default), only for failed or blocked tests, "
                             "only for failed commands and missing results, or never")
    args = parser.parse_args()
    if args.next_id and (args.run_tests or args.validate_matrix is not None):
        parser.error("--next-id works alone")
    if args.tests_failed and (args.run_tests or args.next_id or args.validate_matrix is not None):
        parser.error("--tests-failed is only for a report about tests that ran before")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # a terminal may not know every character of a test name
    try:
        if args.next_id:
            without_config = args.config == _default_config() and not Path(args.config).exists()
            config = {} if without_config else load_config(args.config)
            print_next_ids(_load_project_cases(config, required=True)[0])
        elif args.validate_matrix is not None:
            _check_matrix(args, load_config(args.config))
        else:
            _write_report(args)
    except ReportError as exc:
        print(f"⚠ {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
