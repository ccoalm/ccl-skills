"""
TC ID helper for pytest.

Link a test to one or more TC IDs using the `@pytest.mark.tc(...)` marker.
Recorded at collection time, so `@skip`, `@skipif`, `xfail`, and fixture
failures all count for their cases:

    @pytest.mark.tc("TC-SY-001")
    @pytest.mark.skipif(sys.platform != "linux", reason="requires linux")
    def test_login_success():
        assert ...

    @pytest.mark.tc("TC-SY-001", "TC-SY-002")
    def test_bulk_import_partial_failure():
        ...

For TC IDs computed at runtime (property-based tests, ID derived from input),
the in-body `tc("TC-...")` form is available — it records only when the body
actually runs, so skipped tests are not covered:

    def test_dynamic():
        tc(decide_tc_id())
        ...

Each registration appends one JSONL line to `test/results/tc-map.jsonl` in the
folder of the unit (configurable via `TC_SIDECAR` env). gen_report.py finds the
test in the JUnit XML by its node ID (e.g.
`tests/test_auth.py::TestLogin::test_success`).

## Install

1. Drop this file at `<project>/test/tc.py` (or anywhere on pythonpath).
2. Make it importable in the pytest config, here `pyproject.toml`. If the
   project already has pytest settings elsewhere, add it there, because
   pytest reads them from only one place:

       [tool.pytest.ini_options]
       pythonpath = ["test"]

   Load it as a plugin in the `conftest.py` next to the config. If
   `pytest_plugins` is already there, add "tc" to it:

       pytest_plugins = ["tc"]

3. In test files: `import pytest` and use `@pytest.mark.tc(...)`. For the
   rare dynamic-ID case, `from tc import tc` and call `tc(...)` in the body.
   Markers and in-body calls compose.

4. The Makefile `test` target truncates the sidecar before each run (so
   deleted tests do not leave stale entries).

5. Set `TC_SIDECAR_STRICT=1` in CI, so that a link that cannot be written
   fails the test (otherwise a permission/disk error leaves the case
   untested while CI passes).
"""

from __future__ import annotations

import json
import os
import re
import threading
import warnings
from pathlib import Path


_lock = threading.Lock()


_START = Path.cwd()  # read here, because a test can change the working directory
_root = _START  # the folder in which the paths of the test files start, see pytest_configure
_linked: set[tuple[str, str]] = set()  # the node IDs of tests, each with a TC ID that it is linked to


def _sidecar_path() -> Path:
    """The file that gen_report.py reads. A relative path starts in the folder of the unit.
    That is the nearest folder that has test/.report-config.json, going up from the folder in
    which pytest was started. If there is none, the path starts where pytest was started."""
    path = os.environ.get("TC_SIDECAR") or "test/results/tc-map.jsonl"
    for folder in (_START, *_START.parents):
        # Not Path.is_file(): it raises an error if a folder on the way cannot be read.
        if os.path.isfile(folder / "test/.report-config.json"):
            return folder / path  # an absolute path stays as it is
    return _START / path


def _strict() -> bool:
    return os.environ.get("TC_SIDECAR_STRICT", "").lower() in ("1", "true", "yes")


def _new_ids(test: str, ids: list[str]) -> list[str]:
    """The IDs that the test with this node ID has not named yet.

    A test that names a case again, or runs again, gets no second link: gen_report.py would take
    it for the link of another test with the same name. For gen_report.py, TC_SY_001 is TC-SY-001.
    """
    new = [tc_id for tc_id in (tc_id.replace("_", "-") for tc_id in ids) if (test, tc_id) not in _linked]
    _linked.update((test, tc_id) for tc_id in new)
    return new


def _append_entry(test: str, ids: list[str]) -> None:
    """Append one JSONL line for the test with this node ID. Safe under thread parallelism.

    Best-effort by default (CI sidecar write failures don't fail the test).
    Set TC_SIDECAR_STRICT=1 (recommended in CI) to raise on write failure —
    otherwise a permissions/disk error silently turns linked tests into
    untracked tests, and their cases look untested while CI passes.
    """
    with _lock:
        ids = _new_ids(test, ids)
        if not ids:
            return
        path = _sidecar_path()
        line = json.dumps({"test": test, "root": str(_root), "tc_ids": ids}, ensure_ascii=False)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            if _strict():
                raise


def tc(*ids: str) -> None:
    """Record TC IDs at runtime from inside a test body. Use only when the IDs
    are computed (property-based tests, parameterised inputs that produce
    different TCs per run). For static TC mapping use @pytest.mark.tc(...).

    Skipped tests / fixture failures don't reach the body, so this form
    cannot register them — the marker form is the answer for those cases.
    """
    if not ids:
        return
    # "<node ID> (<phase>)". The node ID can have blanks and brackets too.
    test = os.environ.get("PYTEST_CURRENT_TEST", "").rpartition(" (")[0]
    if test:
        _append_entry(test, list(ids))
        return
    message = f"tc() was called while no test is running, so {', '.join(ids)} is not linked"
    if _strict():
        raise RuntimeError(message)
    warnings.warn(message, stacklevel=2)


# ── pytest plugin: marker registration + collection-time sidecar write ──────

def pytest_configure(config):
    global _root
    _root = config.rootpath
    _linked.clear()  # a program can start pytest several times
    config.addinivalue_line(
        "markers",
        "tc(*ids): link this test to one or more TC IDs (e.g. @pytest.mark.tc(\"TC-SY-001\")). "
        "Recorded at collection time so @skip / fixture failures still register correctly.",
    )


def _is_first_worker(config) -> bool:
    """With pytest-xdist, every worker collects all tests. Only the first one writes their links.
    Its name is gw0, or the one that the command gives it, as in `--tx popen//id=linux`."""
    if not hasattr(config, "workerinput"):
        return True  # pytest runs without workers
    first = (config.getoption("tx", None) or [""])[0]
    name = re.search(r"(?:^|[/*])id=([^/]+)", first)
    return config.workerinput["workerid"] == (name[1] if name else "gw0")


def pytest_collection_finish(session):
    """Record TC IDs from @pytest.mark.tc markers at the end of the collection.
    This catches @skip / @skipif / setup-failure cases (the test body never
    runs in those, so the in-body tc() call wouldn't be reached). Tests that
    -k or -m leaves out are gone by now, so they get no link."""
    if session.config.option.collectonly:
        return  # Editors list the tests in this way. No test runs, so there will be no results.
    first_worker = _is_first_worker(session.config)
    for item in session.items:
        ids = [arg for marker in item.iter_markers(name="tc") for arg in marker.args
               if isinstance(arg, str) and arg]
        if first_worker:
            _append_entry(item.nodeid, ids)
        else:  # a call in the body must not link the test again
            _new_ids(item.nodeid, ids)
