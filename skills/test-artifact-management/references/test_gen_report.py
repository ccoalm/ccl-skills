"""Tests of gen_report.py: its functions, the page that it writes, and whole runs in made-up projects.

Run from the repo root:
    pytest skills/test-artifact-management/references/test_gen_report.py -q

Without pytest, from this directory:
    python3 run_pytestless.py test_gen_report.py
"""

from __future__ import annotations

import base64
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import gen_report as g  # noqa: E402

_REFERENCES = Path(__file__).resolve().parent
A, B, C = "TC-WEB-001", "TC-WEB-002", "TC-WEB-003"
_HEAD = "| ID | Module | Feature | Priority | Status |\n|---|---|---|---|---|\n"


# ── Reading the page ──────────────────────────────────────────────────────────

class _Element:
    def __init__(self, tag, attributes=()):
        self.tag, self.attributes, self.children = tag, dict(attributes), []

    def __iter__(self):
        """This element and all elements in it, in the order of the page."""
        yield self
        for child in self.children:
            if isinstance(child, _Element):
                yield from child

    def all(self, tag, class_=None):
        return [element for element in self
                if element.tag == tag and (class_ is None or class_ in element.attributes.get("class", "").split())]

    @property
    def text(self):
        return " ".join("".join(self._texts()).split())

    def _texts(self):
        for child in self.children:
            if isinstance(child, str):
                yield child
            else:
                block = child.tag not in ("span", "a", "strong", "bdi")
                yield from [" "] * block
                yield from child._texts()
                yield from [" "] * block


class _Page(_Element):
    """A report, as a browser reads it."""

    def __init__(self, source):
        super().__init__("page")
        self.source = source
        opened = [self]
        parser = HTMLParser(convert_charrefs=True)

        def start(tag, attributes):
            element = _Element(tag, attributes)
            opened[-1].children.append(element)
            if tag not in ("meta", "br"):
                opened.append(element)

        def end(tag):
            assert opened.pop().tag == tag, f"</{tag}> closes another element"

        parser.handle_starttag, parser.handle_endtag = start, end
        parser.handle_data = lambda text: opened[-1].children.append(text)
        parser.feed(source)
        parser.close()
        assert opened == [self], "every element has its end"

    @property
    def verdict(self):
        return self.all("section", "verdict")[0].all("h2")[0].text

    @property
    def level(self):
        return self.all("section", "verdict")[0].attributes["class"].removeprefix("verdict").strip()

    @property
    def reasons(self):
        return [item.text for item in self.all("section", "verdict")[0].all("li")]

    def section(self, title):
        """The section with this title. An empty element if the page does not have it."""
        found = [section for section in self.all("section") if section.all("h2")[0].text == title]
        assert len(found) < 2
        return found[0] if found else _Element("section")

    def counts(self, of):
        """The numbers in the tiles for `cases` or `tests`, without the total."""
        for tiles in self.section("Results").all("dl"):
            numbers = {tile.all("dt")[0].text: int(tile.all("dd")[0].text) for tile in tiles.all("div")}
            total = numbers.pop(of, None)
            if total is not None:
                assert total == sum(numbers.values())
                return {name.partition(" ")[2]: number for name, number in numbers.items()}
        return None


def _test_of(status="passed", *tc_ids, name="login", classname="web", suite="unit", message=""):
    return {"suite": suite, "classname": classname, "name": name, "status": status, "message": message,
            "file": f"test/results/{suite}.xml", "tc_ids": list(tc_ids)}


def _suite_of(name="unit", tests=(), **settings):
    return {"name": name, "layer": "", "type": "", "file": f"test/results/{name}.xml", "in_gate": True, "problem": "",
            "tests": [test for test in tests if test["suite"] == name], "command_failed": False, **settings}


def _run_of(*tests, suites=None, lost_links=()):
    """What collect_results makes of these tests."""
    if suites is None:
        suites = [_suite_of(name, tests) for name in dict.fromkeys(test["suite"] for test in tests)]
    unreadable = [suite for suite in suites if suite["problem"]]
    return {"tests": list(tests), "suites": suites, "linked": g._by_case(tests), "lost_links": list(lost_links),
            "untracked": [test for test in tests if not test["tc_ids"]],
            "missing_files": [suite["file"] for suite in unreadable if suite["in_gate"]],
            "excluded_missing_files": [suite["file"] for suite in unreadable if not suite["in_gate"]],
            "parsed_suites": len(suites) - len(unreadable), "failed_without_reason": False}


def _case(tc_id, status="", priority="P0", feature="Sign in", retired=False, **values):
    by_hand = {"by_hand": status, "note": "Alex, 2026-01-02", "tested_on": date(2026, 1, 2)} if status else {}
    return g.Case(id=tc_id, module="web", feature=feature, priority=priority, retired=retired, **by_hand, **values)


def _page_of(run, cases=None, **more):
    return _Page(g.build_page(g.summarize(run, cases, **more), ["2026-01-02 10:00+00:00", "v1", "Alex"], "shop"))


# ── Sidecar ────────────────────────────────────────────────────────────────────

def test_load_sidecar_empty(tmp_path):
    assert g.load_sidecar(tmp_path / "missing.jsonl") == []


def test_load_sidecar_parses_and_normalizes(tmp_path):
    p = tmp_path / "tc-map.jsonl"
    p.write_text(
        '{"test": "tests/auth.py::test_login", "root": "/work/shop", "tc_ids": ["TC-SY-001"]}\n'
        '\n'  # blank line tolerated
        '{"test": "pkg::TestBulk", "tc_ids": ["TC_SY_002", "TC-SY-003"]}\n'
    )
    assert g.load_sidecar(p) == [
        {"test": "tests/auth.py::test_login", "root": "/work/shop", "tc_ids": ["TC-SY-001"]},
        {"test": "pkg::TestBulk", "root": "", "tc_ids": ["TC-SY-002", "TC-SY-003"]},  # underscores normalized
    ]


# ── JUnit status mapping ──────────────────────────────────────────────────────


def _testcase(name="t", classname="m", inner_xml=""):
    return ET.fromstring(f'<testcase classname="{classname}" name="{name}">{inner_xml}</testcase>')


@pytest.mark.parametrize("reason,expected", [
    ("requires linux", "blocked"),
    ("needs docker", "blocked"),
    ("no device available", "blocked"),
    ("service unavailable", "blocked"),
    ("credential not set", "blocked"),
    ("excluded for this iteration", "skipped"),
    ("deprecated feature", "skipped"),
    ("manually disabled", "skipped"),
])
def test_junit_status_skip_heuristic(reason, expected):
    el = _testcase(inner_xml=f'<skipped message="{reason}"/>')
    assert g._junit_status(el) == expected


def test_failure_counts_more_than_a_skip_in_the_same_test():
    assert g._junit_status(_testcase(inner_xml='<skipped message="later"/><error message="clean-up"/>')) == "failed"


# ── parse_junit + sidecar join ────────────────────────────────────────────────

def _link(test, *ids, root="/work/shop"):
    return {"test": test, "root": root, "tc_ids": list(ids)}


def _collect(tmp_path, monkeypatch, links, **files):
    """What gen_report.py makes of these links and result files.
    A result is a class name, a name, and what the test tool put into it, such as `failure`.
    A file has the results of one suite, or a list for each of its suites."""
    lines = [json.dumps(link, ensure_ascii=False) for link in links]
    (tmp_path / "links.jsonl").write_text("\n".join(lines), encoding="utf-8")
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "links.jsonl"))
    for file, results in files.items():
        root = ET.Element("testsuites")
        for suite_results in results if isinstance(results[0], list) else [results]:
            suite = ET.SubElement(root, "testsuite")
            for classname, name, *content in suite_results:
                testcase = ET.SubElement(suite, "testcase", classname=classname, name=name)
                for tag in content:
                    ET.SubElement(testcase, tag)
        ET.ElementTree(root).write(tmp_path / f"{file}.xml", encoding="utf-8")
    return g.collect_results([{"name": file, "results_file": str(tmp_path / f"{file}.xml")} for file in files])


@pytest.mark.parametrize("links, results, linked", [
    ([_link("a.test.ts::login", "TC-1"), _link("a.test.ts::login", "TC-2", "TC-1"), _link("a.test.ts::login", "TC_2")],
     [("a.test.ts", "login")], {"TC-1": "passed", "TC-2": "passed"}),
    ([_link("a.test.ts::row", "TC-1")] * 2,
     [("a.test.ts", "row"), ("a.test.ts", "row", "failure")], {"TC-1": "failed"}),
    ([_link("a.test.ts::login", "TC-1", root="/work/web"), _link("a.test.ts::login", "TC-1", root="/work/admin")],
     [[("a.test.ts", "login")], [("a.test.ts", "login", "failure")]], {"TC-1": "failed"}),
    ([_link("tests/test_a.py::test_login", "TC-1")],
     [("tests.test_a", "test_login", "failure"), ("tests.test_a", "test_login", "error")], {"TC-1": "failed"}),
    ([_link("tests/test_a.py::test_login", "TC-1")],
     [("tests.test_a", "test_login"), ("tests.test_a", "test_login", "failure")], {"TC-1": "failed"}),
    ([_link("tests/test_a.py::test_login", "TC-1", root="/work/web"),
      _link("tests/test_a.py::test_login", "TC-1", root="/work/admin")],
     [[("tests.test_a", "test_login")], [("tests.test_a", "test_login", "failure")]], {"TC-1": "failed"}),
    ([_link("a.test.ts::login", "TC-1")], [("a.test.ts", " login")], {"TC-1": "passed"}),
    ([_link("a.test.ts::two\nlines\r\nand a\ttab", "TC-1")], [("a.test.ts", "two lines and a tab")], {"TC-1": "passed"}),
    ([_link("a.test.ts::Auth\u2028login", "TC-1")], [("a.test.ts", "Auth\u2028login")], {"TC-1": "passed"}),
    ([_link("a.test.ts::login", "TC-1", root=["/work/shop"])], [("a.test.ts", "login")], {"TC-1": "passed"}),
    ([_link("a.test.ts::reads b_test.dart::login", "TC-1"), _link("a.test.ts::reads b_test.dart::login", "TC-2")],
     [("a.test.ts", "reads b_test.dart::login")], {"TC-1": "passed", "TC-2": "passed"}),
], ids=["several links of one test", "rows with the same title", "the same case in two folders",
        "pytest: the body and the clean-up fail", "pytest: a plugin runs a failed test again",
        "pytest: one file has the results of two folders", "Jest writes a blank before the name",
        "an XML reader makes blanks of line breaks and tabs",
        "a line separator in the name", "a folder that is not text", "the name contains a Dart test"])
def test_link_counts_for_its_test(links, results, linked, tmp_path, monkeypatch):
    found = _collect(tmp_path, monkeypatch, links, unit=results)
    assert found["linked"] == linked
    assert found["untracked"] == found["lost_links"] == []


@pytest.mark.parametrize("file, classname, name, other_name", [
    ("tests/test_a.py", "tests.test_a", "test_row[a b]", "test_row[a  b]"), ("a.test.ts", "a.test.ts", "a b", "a  b"),
    ("test/a_test.dart", "test.a", "a b", "a\tb"), ("test/a_test.dart", "test.a", "a b", "\ta b")])
def test_names_that_differ_only_in_blanks_belong_to_different_tests(
        file, classname, name, other_name, tmp_path, monkeypatch):
    links = [_link(f"{file}::{name}", "TC-1"), _link(f"{file}::{other_name}", "TC-2")]
    found = _collect(tmp_path, monkeypatch, links, unit=[(classname, name), (classname, other_name, "failure")])
    assert (found["linked"], found["lost_links"]) == ({"TC-1": "passed", "TC-2": "failed"}, [])


@pytest.mark.parametrize("line", [
    '{"test": "a.test.ts::login", "root": "/work/shop", "tc_i', '{"test": "a.test.ts::login"}',
    '{"test": "a.test.ts::login", "tc_ids": []}', '{"test": "a.test.ts::login", "tc_ids": "TC-2"}',
    '{"test": "a.test.ts::login", "tc_ids": ["TC-2", " "]}', '{"tc_ids": ["TC-2"]}', '{"test": "", "tc_ids": ["TC-2"]}',
    '{"test": 7, "tc_ids": ["TC-2"]}', "7", "\udcff", '{"test": "a.test.ts::log\udcffin", "tc_ids": ["TC-2"]}',
], ids=["cut off", "no IDs", "empty IDs", "IDs that are not a list", "one ID is blank", "no test", "an empty name",
        "a name that is not text", "not a link", "not UTF-8", "a name that is not UTF-8"])
def test_line_that_cannot_be_read_is_a_lost_link(line, tmp_path, monkeypatch):
    _collect(tmp_path, monkeypatch, [_link("a.test.ts::login", "TC-1")], unit=[("a.test.ts", "login")])
    with (tmp_path / "links.jsonl").open("a", encoding="utf-8", errors="surrogateescape") as links:
        links.write("\n\n" + line)
    found = g.collect_results([{"name": "unit", "results_file": str(tmp_path / "unit.xml")}])
    assert found["linked"] == {"TC-1": "passed"}
    assert found["lost_links"] == [{"test": "links.jsonl:3", "tc_ids": [], "found": 0}]


def test_links_file_that_cannot_be_read_is_reported(tmp_path, monkeypatch):
    (tmp_path / "tc-map.jsonl").mkdir()
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "tc-map.jsonl"))
    assert g.collect_results([])["lost_links"] == [{"test": "tc-map.jsonl", "tc_ids": [], "found": 0}]


def test_blanks_around_an_id_do_not_count(tmp_path, monkeypatch):
    found = _collect(tmp_path, monkeypatch, [_link("a.test.ts::login", " TC-SY_001 ")], unit=[("a.test.ts", "login")])
    assert found["linked"] == {"TC-SY-001": "passed"}


def test_file_of_two_suites_is_read_once_however_its_path_is_written(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("unit.xml").write_text('<testsuite><testcase classname="a" name="b"/></testsuite>')
    suites = [{"name": name, "results_file": file} for name, file in (("one", "unit.xml"), ("two", "./unit.xml"))]
    assert len(g.collect_results(suites)["tests"]) == 1
    stale = g.collect_results(suites, stale_result_files={"unit.xml"})
    assert (stale["tests"], len(stale["missing_files"])) == ([], 2)


_TWO_LOGINS = [("a.test.ts", "login"), ("a.test.ts", "login", "failure")]
_PYTEST_LOGINS = [("tests.test_a", "test_login"), ("tests.test_a", "test_login", "failure")]


@pytest.mark.parametrize("links, results, same_name", [
    ([_link("a.test.ts::login", "TC-1")], _TWO_LOGINS, 2),
    ([_link("a.test.ts::login", "TC-1"), _link("a.test.ts::login", "TC-2")], _TWO_LOGINS, 2),
    ([_link("a.test.ts::login", "TC-1", root="/work/web"), _link("a.test.ts::login", "TC-2", root="/work/admin")],
     [("a.test.ts", "login")], 1),
    ([_link("a.test.ts::login", "TC-1", root="/work/web"), _link("a.test.ts::login", "TC-1", root="/work/admin")],
     [("a.test.ts", "login")], 1),
    ([_link("a.test.ts::login", "TC-1", root=root) for root in ("/work/web", "/work/web", "/work/admin")], _TWO_LOGINS, 2),
    ([_link("a.test.ts::login", "TC-1", root="/work/web"), _link("a.test.ts::login", "TC-2", root="/work/admin")] * 2,
     [_TWO_LOGINS[:1], _TWO_LOGINS[1:]], 2),
    ([_link("tests/test_a.py::test_login", "TC-1", root=root) for root in ("/work/web", "/work/admin")], _PYTEST_LOGINS, 2),
    ([_link("tests/test_a.py::test_login", "TC-1", root="/work/web"),
      _link("tests/test_a.py::test_login", "TC-2", root="/work/admin")], [_PYTEST_LOGINS[:1], _PYTEST_LOGINS[1:]], 2),
    ([_link("tests/test_a.py::test_login", "TC-1")], [_PYTEST_LOGINS[:1], _PYTEST_LOGINS[1:]], 2),
    ([_link("tests/a/test_a.py::test_login", "TC-1"), _link("tests/a.test_a.py::test_login", "TC-2")],
     [("tests.a.test_a", "test_login"), ("tests.a.test_a", "test_login", "failure")], 2),
    ([_link("test/a_test.dart::login", "TC-1"), _link("test/a_test.dart::login", "TC-2")], [("test.a", "login")], 1),
    ([_link("a.test.ts::Auth login", "TC-1"), _link("a.test.ts::Auth login", "TC-2")],
     [("a.test.ts", "Auth login"), ("a.test.ts", " Auth login", "failure")], 2),
    ([_link("a.test.ts::reads test_b.py::login", "TC-1")],
     [("a.test.ts", "reads test_b.py::login"), ("a.test.ts", "reads test_b.py::login", "failure")], 2),
    ([_link("tests/test_a.py::test_login", "TC-1")], [("orders.tests.test_a", "test_login")], 0),
    ([_link("a.test.ts::login", "TC-1")], [("b.test.ts", "login")], 0),
    ([_link("login", "TC-1")], [("a.test.ts", "login")], 0),
], ids=["another test with this name has no case", "two tests with this name have different cases",
        "one of two folders has no result", "one of two folders has no result, and both have the same case",
        "one of two folders has no result, and the other one has two rows with the same title",
        "one of two folders has no result, and two suites ran the tests of the other one",
        "pytest: one of two folders has no result, and the other one ran the test again",
        "pytest: one file has the results of two folders with different cases",
        "pytest: one file has the results of two folders, and only one has a case",
        "pytest: two test files get the same class name",
        "Dart: two tests with this name have different cases, and only one ran",
        "Jest: a test in a group and one outside of it",
        "another test with this name has no case, and the name contains a pytest test",
        "another folder has a file with this name",
        "another file has a test with this name", "a link without a file"])
def test_link_counts_for_no_test_if_its_own_is_missing_or_not_clear(links, results, same_name, tmp_path, monkeypatch):
    found = _collect(tmp_path, monkeypatch, links, unit=results)
    assert found["linked"] == {}
    assert len(found["untracked"]) == sum(len(suite) if isinstance(suite, list) else 1 for suite in results)
    assert found["lost_links"] == [  # each link only once
        {"test": test, "tc_ids": [tc_id], "found": same_name}
        for test, tc_id in dict.fromkeys((link["test"], *link["tc_ids"]) for link in links)]


@pytest.mark.parametrize("links, linked", [
    ([_link("test/a_test.dart::login", "TC-1", root="/work/api"), _link("test/a_test.dart::login", "TC-2", root="/work/app")],
     {"TC-1": "passed", "TC-2": "failed"}),
    ([_link("test/a_test.dart::login", "TC-1", root="/work/api"), _link("test/a_test.dart::login", "TC-1", root="/work/app")],
     {"TC-1": "failed"}),
])
def test_tests_of_dart_and_flutter_with_the_same_name_are_told_apart(links, linked, tmp_path, monkeypatch):
    found = _collect(tmp_path, monkeypatch, links, dart=[("test.a", "login")], flutter=[(".work.app.test.a", "login", "failure")])
    assert (found["linked"], found["lost_links"]) == (linked, [])


def test_links_of_two_folders_can_get_lost_for_different_reasons(tmp_path, monkeypatch):
    links = [_link("test/a_test.dart::login", "TC-1", root=folder) for folder in ("/work/web", "/work/app")]
    found = _collect(tmp_path, monkeypatch, links, flutter=[(".work.web.test.a", "login")] * 2)
    assert [link["found"] for link in found["lost_links"]] == [2, 0]


@pytest.mark.parametrize("links, linked", [(1, {}), (2, {"TC-1": "passed"})])
def test_python_link_does_not_count_for_the_same_test_in_another_folder(links, linked, tmp_path, monkeypatch):
    # Two folders with the same tests/test_a.py write one result file each.
    result = [("tests.test_a", "test_login")]
    found = _collect(tmp_path, monkeypatch, [_link("tests/test_a.py::test_login", "TC-1", root=f"/work/{folder}")
                                             for folder in range(links)], web=result, admin=result)
    assert found["linked"] == linked


def test_result_file_that_belongs_to_two_suites_has_each_test_only_once(tmp_path, monkeypatch):
    _collect(tmp_path, monkeypatch, [_link("a.test.ts::login", "TC-1")], unit=[("a.test.ts", "login")])
    found = g.collect_results([{"name": name, "results_file": str(tmp_path / "unit.xml")} for name in ("a", "b")])
    assert (found["linked"], found["untracked"], found["lost_links"]) == ({"TC-1": "passed"}, [], [])
    assert [test["suite"] for test in found["tests"]] == ["a"]
    assert _page_of(found).reasons == ["Tests name cases, but there is no case file test/cases/all.md: TC-1"]


def test_result_can_name_its_own_cases(tmp_path, monkeypatch):
    j = tmp_path / "j.xml"
    j.write_text("""<testsuite><testcase classname="a.spec.ts" name="login"><properties>
  <property name="tc" value="TC_SY_001"/><property name="tc" value="TC-SY-002"/>
  <property name="owner" value="TC-SY-003"/>
</properties><failure/></testcase><testcase classname="a.spec.ts" name="other"><properties>
  <property name="tc"/><property name="tc" value=""/><property name="tc" value=" "/>
</properties></testcase></testsuite>""")
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "links.jsonl"))
    out = g.collect_results([{"name": "e2e", "results_file": str(j)}])
    assert out["linked"] == {"TC-SY-001": "failed", "TC-SY-002": "failed"}
    assert [test["name"] for test in out["untracked"]] == ["other"]


def test_collect_results_corrupt_junit_xml_records_infra_missing_and_preserves_baseline(tmp_path, monkeypatch, capsys):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-UNIT-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    lr_path = tmp_path / g.LAST_RUN
    lr_path.parent.mkdir(parents=True)
    baseline_bytes = json.dumps({
        "schema_version": g.LAST_RUN_SCHEMA_VERSION,
        "run": "1", "timestamp": "x", "tests": [["unit", "m", "old", "passed"]], "previous": {},
    }).encode("utf-8")
    lr_path.write_bytes(baseline_bytes)
    valid = tmp_path / "unit.xml"
    valid.write_text('<?xml version="1.0"?><testsuite name="unit"><testcase classname="m" name="t_unit"/></testsuite>')
    corrupt = tmp_path / "corrupt.xml"
    corrupt.write_text('<?xml version="1.0"?><testsuite name="api"><testcase')
    cfg_path = tmp_path / ".report-config.json"
    cfg_path.write_text(json.dumps({
        "test_suites": [
            {"name": "unit", "layer": "unit", "results_file": str(valid)},
            {"name": "api", "layer": "integration", "results_file": str(corrupt)},
        ],
    }))
    r = g.collect_results(json.loads(cfg_path.read_text())["test_suites"])
    assert r["parsed_suites"] == 1
    assert r["missing_files"] == [str(corrupt)]
    assert r["missing_layered_files"] == [str(corrupt)]
    assert r["missing_layered_layers"] == ["integration"]

    env = dict(os.environ)
    env["TC_SIDECAR"] = str(sidecar)
    env["GIT_TRACE"] = str(lr_path)
    env["GIT_TRACE2"] = str(lr_path)
    proc = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(cfg_path)],
        capture_output=True, text=True, env=env, cwd=tmp_path,
    )
    assert proc.returncode == 1
    assert "corrupt.xml" in proc.stderr
    assert "has no readable results" in proc.stdout
    assert lr_path.read_bytes() == baseline_bytes

    for bad_payload in (
        '<?xml version="1.0"?><testsuite xmlns="urn:junit" name="ns">'
        '<testcase classname="m" name="t_unit"><failure>boom</failure></testcase></testsuite>',
        '<?xml version="1.0"?><testsuite name="ns">'
        '<testcase xmlns:ns="urn:x" ns:name="t_unit" classname="m"><failure>boom</failure></testcase></testsuite>',
    ):
        corrupt.write_text(bad_payload)
        proc_mixed_ns = g.subprocess.run(
            [sys.executable, str(Path(g.__file__).resolve()), "--config", str(cfg_path)],
            capture_output=True, text=True, env=env, cwd=tmp_path,
        )
        assert proc_mixed_ns.returncode == 1
        assert "corrupt.xml" in proc_mixed_ns.stderr
        assert "has no readable results" in proc_mixed_ns.stdout
        assert lr_path.read_bytes() == baseline_bytes

    ns_only = tmp_path / "ns_only.xml"
    ns_only.write_text(
        '<?xml version="1.0"?><testsuite xmlns="urn:junit" name="ns">'
        '<testcase classname="m" name="t_unit"><failure>boom</failure></testcase>'
        '</testsuite>'
    )
    ns_cfg = tmp_path / "ns-config.json"
    ns_cfg.write_text(json.dumps({
        "test_suites": [{"name": "ns", "results_file": str(ns_only)}],
    }))
    proc_ns = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(ns_cfg)],
        capture_output=True, text=True, env=env, cwd=tmp_path,
    )
    assert proc_ns.returncode == 1
    assert "has no readable results" in proc_ns.stdout
    assert lr_path.read_bytes() == baseline_bytes

    corrupt.write_text('<?xml version="1.0"?><testsuite name="nightly"><testcase')
    excluded_suites = [
        {"name": "unit", "layer": "unit", "results_file": str(valid)},
        {"name": "nightly", "layer": "e2e", "matrix_gate": False, "results_file": str(corrupt)},
    ]
    capsys.readouterr()
    r_excl = g.collect_results(excluded_suites)
    assert r_excl["parsed_suites"] == 1
    assert r_excl["missing_files"] == []
    assert r_excl["excluded_missing_files"] == [str(corrupt)]
    assert "outside matrix gate" in capsys.readouterr().err
    excl_cfg = tmp_path / "excl-config.json"
    excl_cfg.write_text(json.dumps({
        "test_suites": excluded_suites,
    }))
    proc_excl = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(excl_cfg)],
        capture_output=True, text=True, env=env, cwd=tmp_path,
    )
    assert proc_excl.returncode == 0
    assert "outside matrix gate" in proc_excl.stderr
    assert json.loads(lr_path.read_text(encoding="utf-8"))["tests"] == [["unit", "m", "t_unit", "passed"]]


def test_default_author_and_version_scrub_poisoned_git_env(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    clean_env["HOME"] = str(tmp_path)
    clean_env["GIT_CONFIG_NOSYSTEM"] = "1"
    g.subprocess.run(["git", "-c", "init.defaultBranch=main", "-C", str(repo), "init", "-q"], check=True, env=clean_env)
    g.subprocess.run(["git", "-C", str(repo), "config", "user.email", "repo@example.invalid"], check=True, env=clean_env)
    g.subprocess.run(["git", "-C", str(repo), "config", "user.name", "Repo Author"], check=True, env=clean_env)
    g.subprocess.run(["git", "-C", str(repo), "config", "commit.gpgsign", "false"], check=True, env=clean_env)
    (repo / "f.txt").write_text("hi\n")
    g.subprocess.run(["git", "-C", str(repo), "add", "f.txt"], check=True, env=clean_env)
    g.subprocess.run(["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "init"], check=True, env=clean_env)
    g.subprocess.run(["git", "-C", str(repo), "tag", "v9.9.9"], check=True, env=clean_env)

    monkeypatch.chdir(repo)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_NO_LAZY_FETCH", "0")
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "nonexistent.git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(tmp_path / "nonexistent-wt"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "nonexistent.idx"))
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'user.name=Poisoned Author'")
    assert g._git_clean_env().get("GIT_NO_LAZY_FETCH") == "1"
    assert g._default_author() == "Repo Author"
    assert g._default_version() == "v9.9.9"


# ── Coverage parsing ──────────────────────────────────────────────────────────

def test_parse_coverage_lines(tmp_path):
    p = tmp_path / "c.xml"
    p.write_text('<coverage line-rate="0.85" lines-covered="170" lines-valid="200"/>')
    assert g.parse_coverage(str(p)) == {"covered": 170, "valid": 200, "rate": 0.85}


def test_parse_coverage_rate_only(tmp_path):
    p = tmp_path / "c.xml"
    p.write_text('<coverage line-rate="0.92"/>')
    assert g.parse_coverage(str(p)) == {"rate": 0.92}


def test_parse_coverage_missing_file():
    assert g.parse_coverage("/nonexistent/c.xml") is None


def test_parse_coverage_malformed_xml(tmp_path):
    p = tmp_path / "c.xml"
    p.write_text("<not-xml")
    assert g.parse_coverage(str(p)) is None


def test_collect_coverage_sums_lines(tmp_path):
    c1 = tmp_path / "c1.xml"
    c1.write_text('<coverage lines-covered="100" lines-valid="200"/>')
    c2 = tmp_path / "c2.xml"
    c2.write_text('<coverage lines-covered="80" lines-valid="100"/>')
    suites = [{"coverage_file": str(c1)}, {"coverage_file": str(c2)}]
    agg = g.collect_coverage(suites)
    assert agg["covered"] == 180
    assert agg["valid"] == 300
    assert abs(agg["rate"] - 0.6) < 1e-9


def test_collect_coverage_line_based_wins_over_rate_only(tmp_path):
    c1 = tmp_path / "c1.xml"
    c1.write_text('<coverage lines-covered="50" lines-valid="100"/>')
    c2 = tmp_path / "c2.xml"
    c2.write_text('<coverage line-rate="0.99"/>')  # rate-only ignored when lines present
    agg = g.collect_coverage([{"coverage_file": str(c1)}, {"coverage_file": str(c2)}])
    assert agg == {"covered": 50, "valid": 100, "rate": 0.5}


def test_collect_coverage_none_when_no_files():
    assert g.collect_coverage([{}, {"coverage_file": "/nonexistent.xml"}]) is None


# ── md parser ─────────────────────────────────────────────────────────────────


def test_split_md_row_handles_escape():
    cells = g._split_md_row("| a | b \\| c | d |")
    assert cells == ["a", "b | c", "d"]


# ── vs-last-run diff ──────────────────────────────────────────────────────────


def test_collect_results_flags_missing_files(tmp_path, monkeypatch):
    """Suites configured but JUnit XML missing → tracked in missing_files for the gate."""
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "tc-map.jsonl"))
    suites = [
        {"name": "s1", "results_file": str(tmp_path / "exists.xml")},
        {"name": "s2", "results_file": str(tmp_path / "absent.xml")},
    ]
    (tmp_path / "exists.xml").write_text(
        '<?xml version="1.0"?><testsuite name="s1"><testcase classname="m" name="t1"/></testsuite>'
    )
    r = g.collect_results(suites)
    assert r["parsed_suites"] == 1
    assert r["missing_files"] == [str(tmp_path / "absent.xml")]


def test_parse_matrix_tcs(tmp_path):
    p = tmp_path / "test-matrix.md"
    p.write_text("""# Test Matrix

| module | unit | contract | integration | e2e | manual | blocked |
|---|---|---|---|---|---|---|
| sign-in | TC-SY-001 | — | TC-SY-002 | TC-SY-003 | — | — |
| payment | TC-PY-001, TC-PY-002 | TC-PY-006 | — | — | TC-PY-008 | TC-PY-009 (wait sandbox · @alice) |
""")
    out = g.parse_matrix_tcs(str(p))
    assert "TC-SY-001" in out["unit"]
    assert "TC-PY-001" in out["unit"] and "TC-PY-002" in out["unit"]
    assert out["e2e"] == ["TC-SY-003"]
    assert out["blocked"] == ["TC-PY-009"]
    assert out.get("contract") == ["TC-PY-006"]


def test_validate_matrix_drift(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | integration |
|---|---|---|
| sys | TC-SY-001, TC-SY-999 | TC-SY-003 |
""")
    records = [
        _case("TC-SY-001"),                  # in both → ok
        _case("TC-SY-002"),                  # not in the matrix
        _case("TC-SY-003", retired=True),   # in the matrix, but retired
        # TC-SY-999 absent everywhere except matrix
    ]
    r = g.validate_matrix(str(p), records)
    assert r["not_in_case_file"] == ["TC-SY-999"]
    assert r["not_in_matrix"] == ["TC-SY-002"]
    assert r["retired_in_matrix"] == ["TC-SY-003"]
    assert r["layer_mismatches"] == []


def test_validate_matrix_layer_enforcement_is_optional(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | e2e |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    records = [_case("TC-SY-001"), _case("TC-SY-002")]
    r = g.validate_matrix(str(p), records)
    assert r["layer_mismatches"] == []
    assert r["actual_tcs_by_layer"] == {}
    assert r["unverified_layers"] == ["e2e", "unit"]


def test_validate_matrix_configured_layers_require_evidence(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit |
|---|---|
| sys | TC-SY-001 |
""")
    records = [_case("TC-SY-001")]
    r = g.validate_matrix(str(p), records, actual_layers={}, configured_layers=["unit"])
    assert r["configured_layers"] == ["unit"]
    assert r["layer_mismatches"] == [
        {"tc_id": "TC-SY-001", "declared": "unit", "actual": []},
    ]


def test_validate_matrix_only_enforces_configured_layers(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | e2e |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    records = [_case("TC-SY-001"), _case("TC-SY-002")]
    r = g.validate_matrix(str(p), records, actual_layers={"unit": ["TC-SY-001"]}, configured_layers=["unit"])
    assert r["configured_layers"] == ["unit"]
    assert r["layer_mismatches"] == []
    assert r["unverified_layers"] == ["e2e"]


def test_validate_matrix_layer_mismatch_when_actual_layers_configured(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | e2e | manual | blocked |
|---|---|---|---|---|
| sys | TC-SY-001 | TC-SY-002 | TC-SY-003 | TC-SY-004 |
""")
    records = [_case("TC-SY-001"), _case("TC-SY-002"), _case("TC-SY-003"), _case("TC-SY-004")]
    r = g.validate_matrix(
        str(p),
        records,
        {"unit": ["TC-SY-001"], "contract": ["TC-SY-002"]},
        configured_layers=["unit", "e2e"],
    )
    assert r["layer_mismatches"] == [
        {"tc_id": "TC-SY-002", "declared": "e2e", "actual": ["contract"]},
    ]


def test_validate_matrix_layer_aliases(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | contract | e2e |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    records = [_case("TC-SY-001"), _case("TC-SY-002")]
    r = g.validate_matrix(str(p), records, {"api": ["TC-SY-001"], "host-smoke": ["TC-SY-002"]})
    assert r["matrix_tcs_by_layer"] == {"contract": ["TC-SY-001"], "e2e": ["TC-SY-002"]}
    assert r["layer_mismatches"] == []


def test_parse_matrix_tcs_does_not_treat_suite_alias_headers_as_layer_claims(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | smoke | host | api |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 | TC-SY-003 |
""")
    assert g.parse_matrix_tcs(str(p)) == {}


def test_extra_matrix_columns_count_for_presence_not_layer_enforcement(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | fuzz |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-SY-002")])
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["not_in_matrix"] == []


def test_non_evidence_matrix_columns_do_not_count_for_presence(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | notes |
|---|---|---|
| sys | TC-SY-001 | renamed from TC-SY-OLD |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001")])
    assert r["not_in_case_file"] == []


def test_validate_matrix_unparseable_header_is_parse_error_not_total_missing(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | smoke | host |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-SY-002")])
    assert r["parse_error"] == "no canonical matrix layer header found"
    assert r["not_in_matrix"] == []
    assert g._matrix_validation_has_drift(r)


def test_validate_matrix_row_cell_count_mismatch_is_parse_error(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit |
|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-SY-002")])
    assert r["parse_error"] == "matrix row 4 has 3 cells; header has 2"
    assert r["not_in_matrix"] == []
    assert g._matrix_validation_has_drift(r)


def test_validate_matrix_ragged_row_with_missing_trailing_cells_is_valid(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | contract | integration | e2e | manual | blocked |
|---|---|---|---|---|---|---|
| sign-in | TC-SY-001 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["not_in_matrix"] == []


def test_validate_matrix_escaped_pipe_in_cell_does_not_split_column(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text(r"""
| module | unit | manual |
|---|---|---|
| pay | TC-PY-001 (cert a\|b) | TC-PY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-PY-001"), _case("TC-PY-002")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-PY-001"], "manual": ["TC-PY-002"]}
    assert r["not_in_matrix"] == []


def test_validate_matrix_multiple_tables_do_not_share_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit |
|---|---|
| sys | TC-SY-001 |

| module | unit | e2e |
|---|---|---|
| pay | TC-PY-001 | TC-PY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-PY-001"), _case("TC-PY-002")])
    assert r["parse_error"] == ""
    assert r["not_in_matrix"] == []


def test_validate_matrix_adjacent_tables_without_blank_line_do_not_share_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit |
|---|---|
| sys | TC-SY-001 |
| module | e2e |
|---|---|
| pay | TC-PY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-PY-002")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"], "e2e": ["TC-PY-002"]}
    assert r["not_in_matrix"] == []


def test_validate_matrix_data_cell_named_like_layer_is_not_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | notes |
|---|---|---|
| sys | TC-SY-001 | e2e |
| pay | TC-PY-001 | manual |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-PY-001")])
    assert r["parse_error"] == ""
    assert r["not_in_matrix"] == []
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001", "TC-PY-001"]}


def test_validate_matrix_bare_layer_words_in_data_row_do_not_reset_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | e2e |
|---|---|---|
| pay | manual | blocked |
| auth | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-SY-002")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"], "e2e": ["TC-SY-002"]}
    assert r["not_in_matrix"] == []


def test_validate_matrix_single_layer_header_with_noncanonical_subject(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| service | unit |
|---|---|
| auth | TC-SY-001 |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["not_in_matrix"] == []


def test_validate_matrix_empty_declared_layer_is_not_unverified(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | e2e |
|---|---|---|
| sys | TC-SY-001 | — |
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001")], configured_layers=["unit"])
    assert r["unverified_layers"] == []


def test_validate_matrix_missing_file_is_parse_error(tmp_path):
    r = g.validate_matrix(str(tmp_path / "missing.md"), [_case("TC-SY-001")])
    assert r["parse_error"] == "matrix file not found"
    assert r["not_in_matrix"] == []
    assert g._matrix_validation_has_drift(r)


def test_validate_matrix_empty_canonical_matrix_reports_missing_tcs(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit | e2e |
|---|---|---|
""")
    r = g.validate_matrix(str(p), [_case("TC-SY-001"), _case("TC-SY-002")])
    assert r["parse_error"] == ""
    assert r["not_in_matrix"] == ["TC-SY-001", "TC-SY-002"]


def test_validate_matrix_unlabeled_suite_evidence_is_reported(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | unit |
|---|---|
| sys | TC-SY-001 |
""")
    records = [_case("TC-SY-001")]
    r = g.validate_matrix(
        str(p),
        records,
        actual_layers={},
        configured_layers=["unit"],
        unlayered_tcs=["TC-SY-001"],
    )
    assert r["layer_mismatches"] == [
        {"tc_id": "TC-SY-001", "declared": "unit", "actual": ["unlabeled-suite"]},
    ]


def test_matrix_validation_has_drift():
    assert not g._matrix_validation_has_drift({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
    })
    assert g._matrix_validation_has_drift({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [{"tc_id": "TC-SY-001"}],
    })
    assert not g._matrix_validation_has_drift({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "unverified_layers": ["e2e"],
    })


def test_matrix_gate_should_fail_on_missing_results():
    report = {
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "unverified_layers": ["e2e"],
    }
    report["matrix_tcs_by_layer"] = {"e2e": ["TC-SY-001"]}
    assert g._matrix_gate_should_fail(report, {"missing_layered_layers": ["e2e"], "missing_layered_files": ["missing.xml"]})
    assert not g._matrix_gate_should_fail(report, {"missing_layered_files": [], "missing_files": []})
    configured_report = dict(report)
    configured_report["configured_layers"] = ["unit"]
    assert g._matrix_gate_should_fail(configured_report, {"missing_layered_files": [], "missing_files": []})
    clean_report = dict(report)
    clean_report["unverified_layers"] = []
    assert g._matrix_gate_should_fail(clean_report, {"missing_layered_files": [], "missing_files": ["other.xml"]})


def test_matrix_gate_does_not_fail_excluded_layer_when_fast_layer_exists():
    report = {
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "configured_layers": ["e2e"],
    }
    results = {"excluded_layered_layers": ["e2e"], "missing_layered_layers": []}
    assert not g._matrix_gate_should_fail(report, results)


def test_validate_matrix_empty_configured_layers_disables_layer_enforcement(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| module | e2e |
|---|---|
| sys | TC-SY-001 |
""")
    records = [_case("TC-SY-001")]
    r = g.validate_matrix(
        str(p),
        records,
        actual_layers={"unit": ["TC-SY-001"]},
        configured_layers=[],
    )
    assert r["configured_layers"] == []
    assert r["actual_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["layer_mismatches"] == []
    assert r["unverified_layers"] == ["e2e"]


def test_print_matrix_validation_does_not_print_green_when_layers_unverified(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": ["unit"],
        "unverified_layers": ["e2e"],
    })
    out = capsys.readouterr().out
    assert "Unverified matrix layers: e2e" in out
    assert "✅ The matrix and the case file have the same cases." not in out


def test_print_matrix_validation_warning_when_unverified_layers_are_nonblocking(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": [],
        "unverified_layers": ["e2e"],
    })
    out = capsys.readouterr().out
    assert "Unverified matrix layers: e2e" in out
    assert "⚠ The matrix and the case file have the same cases; layer coverage is unverified." in out
    assert "✅ The matrix and the case file" not in out


def test_print_matrix_validation_parse_error_has_actionable_message(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {},
        "actual_tcs_by_layer": {},
        "configured_layers": [],
        "unverified_layers": [],
        "parse_error": "no canonical matrix layer header found",
    })
    out = capsys.readouterr().out
    assert "Matrix parse error: no canonical matrix layer header found" in out
    assert "Use canonical headers: unit, contract, integration, e2e, manual, blocked." in out
    assert "✅ The matrix and the case file have the same cases." not in out


def test_print_matrix_validation_reports_excluded_claimed_layers(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": [],
        "unverified_layers": ["e2e"],
        "parse_error": "",
    }, {"excluded_layered_layers": ["e2e"]})
    out = capsys.readouterr().out
    assert "Excluded matrix-gate layers still claimed in matrix: e2e" in out
    assert "Matrix claims automated layers that are excluded from the matrix gate" in out
    assert "✅ The matrix and the case file" not in out


def test_print_matrix_validation_ignores_excluded_layer_when_fast_layer_configured(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "configured_layers": ["e2e"],
        "unverified_layers": [],
        "parse_error": "",
    }, {"excluded_layered_layers": ["e2e"]})
    out = capsys.readouterr().out
    assert "Excluded matrix-gate layers still claimed" not in out
    assert "✅ The matrix and the case file have the same cases." in out


def test_print_matrix_validation_does_not_print_green_when_layered_xml_missing(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": ["e2e"],
        "unverified_layers": [],
    }, {"missing_layered_files": ["missing.xml"]})
    out = capsys.readouterr().out
    assert "Missing layered JUnit XML: 1 file(s)" in out
    assert "Configured layer suites did not produce JUnit XML" in out
    assert "✅ The matrix and the case file have the same cases." not in out


def test_print_matrix_validation_does_not_print_green_when_xml_missing(capsys):
    g.print_matrix_validation({
        "not_in_case_file": [],
        "not_in_matrix": [],
        "retired_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"unit": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": [],
        "unverified_layers": ["unit"],
    }, {"missing_files": ["missing.xml"]})
    out = capsys.readouterr().out
    assert "Missing JUnit XML: 1 file(s)" in out
    assert "Configured suites did not produce JUnit XML" in out
    assert "✅ The matrix and the case file" not in out


def test_collect_results_records_optional_suite_layers(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text(
        '{"test": "m::t_unit", "tc_ids": ["TC-SY-001"]}\n'
        '{"test": "m::t_e2e", "tc_ids": ["TC-SY-002"]}\n'
    )
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    unit = tmp_path / "unit.xml"
    unit.write_text('<testsuite name="s"><testcase classname="m" name="t_unit"/></testsuite>')
    e2e = tmp_path / "e2e.xml"
    e2e.write_text('<testsuite name="s"><testcase classname="m" name="t_e2e"/></testsuite>')
    r = g.collect_results([
        {"name": "unit", "layer": "unit", "results_file": str(unit)},
        {"name": "browser", "layer": "browser", "results_file": str(e2e)},
    ])
    assert r["tc_layers"] == {"e2e": ["TC-SY-002"], "unit": ["TC-SY-001"]}
    assert r["configured_layers"] == ["e2e", "unit"]
    assert r["unlayered_tcs"] == []


def test_collect_results_failed_tc_is_not_layer_evidence(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_e2e", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    e2e = tmp_path / "e2e.xml"
    e2e.write_text(
        '<testsuite name="s"><testcase classname="m" name="t_e2e">'
        '<failure message="boom"/></testcase></testsuite>'
    )
    r = g.collect_results([
        {"name": "browser", "layer": "e2e", "results_file": str(e2e)},
    ])
    assert r["linked"] == {"TC-SY-001": "failed"}
    assert r["tc_layers"] == {}
    assert r["configured_layers"] == ["e2e"]
    assert r["unlayered_tcs"] == []
    matrix = tmp_path / "matrix.md"
    matrix.write_text("""
| module | e2e |
|---|---|
| sys | TC-SY-001 |
""")
    validation = g.validate_matrix(
        str(matrix),
        [_case("TC-SY-001")],
        r["tc_layers"],
        r["configured_layers"],
        r["unlayered_tcs"],
    )
    assert validation["layer_mismatches"] == [
        {"tc_id": "TC-SY-001", "declared": "e2e", "actual": []},
    ]


def test_collect_results_missing_layered_suite_is_configured_missing_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "missing-sidecar.jsonl"))
    r = g.collect_results([
        {"name": "browser", "layer": "e2e", "results_file": str(tmp_path / "missing.xml")},
    ])
    assert r["tc_layers"] == {}
    assert r["configured_layers"] == ["e2e"]
    assert r["missing_files"] == [str(tmp_path / "missing.xml")]
    assert r["missing_layered_files"] == [str(tmp_path / "missing.xml")]
    assert r["missing_layered_layers"] == ["e2e"]
    matrix = tmp_path / "matrix.md"
    matrix.write_text("""
| module | e2e |
|---|---|
| sys | TC-SY-001 |
""")
    validation = g.validate_matrix(
        str(matrix),
        [_case("TC-SY-001")],
        r["tc_layers"],
        r["configured_layers"],
        r["unlayered_tcs"],
    )
    assert validation["layer_mismatches"] == [
        {"tc_id": "TC-SY-001", "declared": "e2e", "actual": []},
    ]
    assert validation["unverified_layers"] == []


def test_collect_results_matrix_gate_false_excludes_slow_layer_from_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "missing-sidecar.jsonl"))
    r = g.collect_results([
        {"name": "device", "layer": "e2e", "matrix_gate": False, "results_file": str(tmp_path / "missing.xml")},
    ])
    assert r["missing_files"] == []
    assert r["excluded_missing_files"] == [str(tmp_path / "missing.xml")]
    assert r["missing_layered_files"] == []
    assert r["missing_layered_layers"] == []


def test_collect_results_matrix_gate_string_false_excludes_slow_layer(tmp_path, monkeypatch):
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "missing-sidecar.jsonl"))
    r = g.collect_results([
        {"name": "device", "layer": "e2e", "matrix_gate": "false", "results_file": str(tmp_path / "missing.xml")},
        {"name": "host", "layer": "e2e", "matrix_gate": 0, "results_file": str(tmp_path / "missing2.xml")},
    ])
    assert r["missing_files"] == []
    assert sorted(r["excluded_missing_files"]) == [str(tmp_path / "missing.xml"), str(tmp_path / "missing2.xml")]
    assert r["missing_layered_files"] == []
    assert r["missing_layered_layers"] == []


def test_collect_results_matrix_gate_null_defaults_to_enabled(tmp_path, monkeypatch):
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "missing-sidecar.jsonl"))
    missing = tmp_path / "missing.xml"
    r = g.collect_results([
        {"name": "unit", "layer": "unit", "matrix_gate": None, "results_file": str(missing)},
    ])
    assert r["missing_files"] == [str(missing)]
    assert r["missing_layered_layers"] == ["unit"]


def test_clear_suite_result_files_removes_configured_xml(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text('<testsuite name="s"></testsuite>')

    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
        {"name": "duplicate", "results_file": str(xml)},
    ])

    assert not xml.exists()
    assert list(tmp_path.glob("unit.xml.pre-gate-bak-*"))
    assert backups[str(xml)].exists()


def test_clear_suite_result_files_only_uses_neutral_backup_suffix(tmp_path):
    xml = tmp_path / "unit.xml"
    user_backup = tmp_path / "unit.xml.pre-gate-user"
    user_backup.write_text("keep")
    xml.write_text("<testsuite name='s'></testsuite>")
    g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
    ])

    assert user_backup.exists()
    assert list(tmp_path.glob("unit.xml.pre-gate-bak-*"))


def test_clear_suite_result_files_dedupes_same_real_path(tmp_path):
    xml = tmp_path / "unit.xml"
    alias = tmp_path / "alias.xml"
    xml.write_text("<testsuite name='s'></testsuite>")
    alias.symlink_to(xml)

    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
        {"name": "alias", "results_file": str(alias)},
    ])

    assert list(backups) == [str(xml)]
    assert len(list(tmp_path.glob("unit.xml.pre-gate-bak-*"))) == 1


def test_restore_missing_suite_results_restores_backup(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='s'></testsuite>")
    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
    ])

    restored = g._restore_missing_suite_results(backups)

    assert restored == [str(xml)]
    assert xml.exists()


def test_restore_missing_suite_results_removes_backup_when_xml_regenerated(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='old'></testsuite>")
    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
    ])
    backup = backups[str(xml)]
    xml.write_text("<testsuite name='new'></testsuite>")

    restored = g._restore_missing_suite_results(backups)

    assert restored == []
    assert xml.read_text() == "<testsuite name='new'></testsuite>"
    assert not backup.exists()


def test_collect_results_treats_restored_stale_xml_as_missing(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    xml = tmp_path / "unit.xml"
    xml.write_text('<testsuite name="s"><testcase classname="m" name="t_unit"/></testsuite>')

    r = g.collect_results([
        {"name": "unit", "layer": "unit", "results_file": str(xml)},
    ], stale_result_files={str(xml)})

    assert r["linked"] == {}
    assert r["missing_files"] == [str(xml)]
    assert r["missing_layered_layers"] == ["unit"]


def test_clear_suite_result_files_rejects_directory(tmp_path):
    with pytest.raises(RuntimeError, match="results_file is not a file"):
        g._clear_suite_result_files([
            {"name": "bad", "results_file": str(tmp_path)},
        ])


def test_clear_suite_result_files_validates_all_paths_before_moving(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='s'></testsuite>")
    bad_dir = tmp_path / "bad"
    bad_dir.mkdir()

    with pytest.raises(RuntimeError, match="results_file is not a file"):
        g._clear_suite_result_files([
            {"name": "unit", "results_file": str(xml)},
            {"name": "bad", "results_file": str(bad_dir)},
        ])

    assert xml.exists()
    assert not list(tmp_path.glob("unit.xml.pre-gate-bak-*"))


def test_restore_missing_suite_results_accepts_byte_identical_regeneration(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='old'></testsuite>")
    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
    ])
    backup = backups[str(xml)]
    xml.write_text("<testsuite name='old'></testsuite>")

    restored = g._restore_missing_suite_results(backups)

    assert restored == []
    assert xml.read_text() == "<testsuite name='old'></testsuite>"
    assert not backup.exists()


def test_restore_missing_suite_results_accepts_regeneration_with_old_mtime(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='old'></testsuite>")
    old_time = 1_700_000_000
    os.utime(xml, (old_time, old_time))
    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
    ])
    backup = backups[str(xml)]
    xml.write_text("<testsuite name='new'></testsuite>")
    os.utime(xml, (old_time - 1, old_time - 1))

    restored = g._restore_missing_suite_results(backups)

    assert restored == []
    assert xml.read_text() == "<testsuite name='new'></testsuite>"
    assert not backup.exists()


def test_run_suites_and_restore_backups_restores_on_exception(tmp_path, monkeypatch):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='old'></testsuite>")
    backups = g._clear_suite_result_files([
        {"name": "unit", "results_file": str(xml)},
    ])

    def boom(_suite):
        raise OSError("runner crashed")

    monkeypatch.setattr(g, "run_suite", boom)
    with pytest.raises(OSError, match="runner crashed"):
        g._run_suites_and_restore_backups([{"name": "unit"}], backups)

    assert xml.exists()
    assert xml.read_text() == "<testsuite name='old'></testsuite>"
    assert not list(tmp_path.glob("unit.xml.pre-gate-bak-*"))


def test_sweep_pre_gate_backups_restores_missing_original(tmp_path):
    xml = tmp_path / "unit.xml"
    old = tmp_path / "unit.xml.pre-gate-bak-20200101000000000000"
    new = tmp_path / "unit.xml.pre-gate-bak-20200102000000000000"
    old.write_text("<testsuite name='old'></testsuite>")
    new.write_text("<testsuite name='new'></testsuite>")

    restored = g._sweep_pre_gate_backups([
        {"name": "unit", "results_file": str(xml)},
    ])

    assert restored == [str(xml)]
    assert xml.read_text() == "<testsuite name='new'></testsuite>"
    assert not old.exists()
    assert not new.exists()


def test_sweep_pre_gate_backups_removes_orphans_when_original_exists(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.write_text("<testsuite name='current'></testsuite>")
    backup = tmp_path / "unit.xml.pre-gate-bak-20200101000000000000"
    backup.write_text("<testsuite name='backup'></testsuite>")

    restored = g._sweep_pre_gate_backups([
        {"name": "unit", "results_file": str(xml)},
    ])

    assert restored == []
    assert xml.read_text() == "<testsuite name='current'></testsuite>"
    assert not backup.exists()


def test_sweep_pre_gate_backups_keeps_the_backup_when_a_folder_is_in_its_place(tmp_path):
    xml = tmp_path / "unit.xml"
    xml.mkdir()
    backup = tmp_path / "unit.xml.pre-gate-bak-20200101000000000000"
    backup.write_text("<testsuite name='backup'></testsuite>")

    with pytest.raises(RuntimeError, match="not a file"):
        g._sweep_pre_gate_backups([{"name": "unit", "results_file": str(xml)}])

    assert backup.exists()


def test_restore_missing_suite_results_restores_the_others_when_one_fails(tmp_path):
    unit, api = tmp_path / "unit.xml", tmp_path / "api.xml"
    for xml in (unit, api):
        xml.write_text("<testsuite name='old'></testsuite>")
    backups = g._clear_suite_result_files([{"name": x.stem, "results_file": str(x)} for x in (unit, api)])
    unit.mkdir()

    with pytest.raises(RuntimeError, match="unit.xml"):
        g._restore_missing_suite_results(backups)

    assert api.is_file() and backups[str(unit)].exists()


def test_collect_results_matrix_gate_false_excludes_positive_layer_evidence(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_device", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    device = tmp_path / "device.xml"
    device.write_text('<testsuite name="s"><testcase classname="m" name="t_device"/></testsuite>')
    r = g.collect_results([
        {"name": "device", "layer": "e2e", "matrix_gate": False, "results_file": str(device)},
    ])
    assert r["linked"] == {"TC-SY-001": "passed"}
    assert r["tc_layers"] == {}
    assert r["configured_layers"] == []
    assert r["unlayered_tcs"] == []
    assert r["excluded_layered_layers"] == ["e2e"]
    assert g._matrix_gate_should_fail(
        {"matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]}},
        r,
    )


def test_collect_results_can_skip_excluded_stale_xml(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_device", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    device = tmp_path / "device.xml"
    device.write_text('<testsuite name="s"><testcase classname="m" name="t_device"/></testsuite>')

    r = g.collect_results([
        {"name": "device", "layer": "e2e", "matrix_gate": False, "results_file": str(device)},
    ], parse_excluded=False)

    assert r["linked"] == {}
    assert r["tc_layers"] == {}
    assert r["excluded_layered_layers"] == ["e2e"]


def test_collect_results_invalid_layer_config_fails_gate(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    xml = tmp_path / "unit.xml"
    xml.write_text('<testsuite name="s"><testcase classname="m" name="t_unit"/></testsuite>')

    r = g.collect_results([
        {"name": "typo", "layer": "uint", "results_file": str(xml)},
    ])

    assert r["invalid_layer_suites"] == [{"suite": "typo", "layer": "uint"}]
    assert g._matrix_gate_should_fail({"matrix_tcs_by_layer": {}}, r)


def test_collect_results_layered_suite_without_results_file_is_missing_evidence(monkeypatch, tmp_path):
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "missing-sidecar.jsonl"))
    r = g.collect_results([
        {"name": "unit", "layer": "unit"},
    ])
    assert r["configured_layers"] == ["unit"]
    assert r["missing_files"] == ["unit: results_file missing"]
    assert r["missing_layered_files"] == ["unit: results_file missing"]
    assert r["missing_layered_layers"] == ["unit"]
    assert r["invalid_layer_suites"] == []
    assert g._matrix_gate_should_fail({"matrix_tcs_by_layer": {"unit": ["TC-SY-001"]}}, r)


def test_collect_results_blank_layer_is_unlabeled(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    xml = tmp_path / "unit.xml"
    xml.write_text('<testsuite name="s"><testcase classname="m" name="t_unit"/></testsuite>')

    r = g.collect_results([
        {"name": "blank", "layer": " ", "results_file": str(xml)},
    ])

    assert r["invalid_layer_suites"] == []
    assert r["unlayered_tcs"] == ["TC-SY-001"]


def test_collect_results_records_unlayered_tcs(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    unit = tmp_path / "unit.xml"
    unit.write_text('<testsuite name="s"><testcase classname="m" name="t_unit"/></testsuite>')
    r = g.collect_results([
        {"name": "unlabeled", "results_file": str(unit)},
    ])
    assert r["tc_layers"] == {}
    assert r["configured_layers"] == []
    assert r["unlayered_tcs"] == ["TC-SY-001"]


def test_collect_results_failed_unlayered_tc_is_not_evidence(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    unit = tmp_path / "unit.xml"
    unit.write_text(
        '<testsuite name="s"><testcase classname="m" name="t_unit">'
        '<failure message="boom"/></testcase></testsuite>'
    )
    r = g.collect_results([
        {"name": "unlabeled", "results_file": str(unit)},
    ])
    assert r["linked"] == {"TC-SY-001": "failed"}
    assert r["unlayered_tcs"] == []


def test_collect_results_manual_layer_is_not_unlabeled_evidence(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_manual", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    manual = tmp_path / "manual.xml"
    manual.write_text('<testsuite name="s"><testcase classname="m" name="t_manual"/></testsuite>')
    r = g.collect_results([
        {"name": "manual", "layer": "manual", "results_file": str(manual)},
    ])
    assert r["linked"] == {"TC-SY-001": "passed"}
    assert r["unlayered_tcs"] == []


def test_compute_exit_code_fails_on_missing_files():
    r = {**_run_of(), "missing_files": ["/x.xml"]}
    assert g._compute_exit_code("any", False, r) == 1
    assert g._compute_exit_code("suite-only", False, r) == 1
    assert g._compute_exit_code("tc-failures", False, r) == 0  # tc-failures policy ignores infra
    assert g._compute_exit_code("never", False, r) == 0


# ── The exit code ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("fail_on,suite_failed,results,expected", [
    ("any", False, {"linked": {"TC-A": "passed"}, "untracked": []}, 0),
    ("any", True,  {"linked": {"TC-A": "passed"}, "untracked": []}, 1),  # suite failed
    ("any", False, {"linked": {"TC-A": "failed"}, "untracked": []}, 1),  # TC failed
    ("any", False, {"linked": {"TC-A": "blocked"}, "untracked": []}, 1),  # TC blocked
    ("any", False, {"linked": {}, "untracked": [{"status": "failed"}]}, 1),  # untracked failed
    ("tc-failures", True, {"linked": {"TC-A": "passed"}, "untracked": []}, 0),  # suite failed but ignored
    ("tc-failures", False, {"linked": {"TC-A": "failed"}, "untracked": []}, 1),
    ("suite-only", False, {"linked": {"TC-A": "failed"}, "untracked": []}, 0),  # TC failure ignored
    ("suite-only", True, {"linked": {"TC-A": "passed"}, "untracked": []}, 1),
    ("never", True, {"linked": {"TC-A": "failed"}, "untracked": []}, 0),
])
def test_compute_exit_code(fail_on, suite_failed, results, expected):
    assert g._compute_exit_code(fail_on, suite_failed, {**_run_of(), **results}) == expected


# ── Whole runs in a project ───────────────────────────────────────────────────

def _from_the_conventions_page(pattern):
    return re.search(pattern, (_REFERENCES / "tc-marker-conventions.md").read_text(encoding="utf-8"))[1]


class _Project:
    """A project set up from the templates of this skill: its Makefile, config, script and case file."""

    def __init__(self, root):
        self.root = root
        self.unit = root / "web"
        self.results = self.unit / "test/results"
        self.page = self.results / "report.html"
        self.case_file = self.unit / "test/cases/all.md"
        self.bin = root / "bin"
        self.tmp = root / "tmp"
        self.test_runs = 0
        for folder in (self.unit / "test/scripts", self.case_file.parent, self.bin, self.tmp):
            folder.mkdir(parents=True)
        # Starts the script of this folder. Python compiles an imported file only once, a copy every time.
        (self.unit / "test/scripts/gen_report.py").write_text(
            f"import sys\nsys.path.insert(0, {str(_REFERENCES)!r})\nimport gen_report\ngen_report.main()\n",
            encoding="utf-8")
        page = (_REFERENCES / "makefile-template.md").read_text(encoding="utf-8")
        self.makefile = re.search(r"```makefile\n(SHELL .*?)```", page, re.S).group(1)
        self.configure(["unit"])
        for name in ("python", "python3"):
            self._tool(name, f'exec "{sys.executable}" "$@"')
        self.write_cases(_HEAD + "".join(f"| {tc} | web | login {tc} | P0 | |\n" for tc in (A, B, C)))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("TC_")}
        self.env["PATH"] = f"{self.bin}{os.pathsep}{self.env['PATH']}"

    def _tool(self, name, body):
        tool = self.bin / name
        tool.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        tool.chmod(0o755)

    def write_cases(self, text):
        self.case_file.write_text(text, encoding="utf-8")

    def configure(self, suites, **settings):
        """Configure these suites. A setting with the name of a suite is for this suite."""
        config = {
            **{key: value for key, value in settings.items() if key not in suites},
            "test_suites": [{"name": s, "layer": "unit", "command": "sh run_tests.sh",
                             "results_file": f"test/results/{s}.xml", **settings.get(s, {})} for s in suites],
        }
        (self.unit / "test/.report-config.json").write_text(json.dumps(config), encoding="utf-8")
        makefile = self.makefile
        for placeholder, value in {
            "<stack-specific-test-command>": "sh run_tests.sh",
            "<result-files>": " ".join(suite[name] for suite in config["test_suites"]
                                       for name in ("results_file", "coverage_file") if name in suite),
        }.items():
            assert placeholder in makefile
            makefile = makefile.replace(placeholder, value)
        (self.unit / "Makefile").write_text(makefile, encoding="utf-8")

    def set_outcomes(self, outcomes, unlinked=()):
        """Let the project's test command write these results: {suite: {test: passed}}.
        What a failed test says can take the place of False, as XML.
        None instead of the tests: the suite crashes before it writes anything.
        A test whose name is a TC ID is linked to that TC, except the `unlinked` ones."""
        self.test_runs += 1
        written = self.tmp / "written"
        shutil.rmtree(written, ignore_errors=True)
        written.mkdir()
        tests = {}
        for suite, results in outcomes.items():
            if results is None:
                continue
            tests.update(results)
            def _result(ok):
                return {True: "", False: "<failure/>"}.get(ok, ok)

            cases = "".join(f'<testcase classname="web" name="{name}">{_result(ok)}</testcase>'
                            for name, ok in results.items())
            (written / f"{suite}.xml").write_text(f'<testsuite name="{suite}">{cases}</testsuite>')
            # Two fast runs can end within the same second, so they are only 1 ms apart here.
            os.utime(written / f"{suite}.xml", ns=(1_000_000 * self.test_runs,) * 2)
        # Like the TC helpers, this adds its lines to those that are already there.
        (self.tmp / "tc-map.jsonl").write_text("".join(
            json.dumps({"test": f"web::{name}", "tc_ids": [name]}) + "\n"
            for name in tests if name.startswith("TC-") and name not in unlinked))
        failed = None in outcomes.values() or any(ok is not True for ok in tests.values())
        (self.unit / "run_tests.sh").write_text(
            f'ls . test/results > "{self.tmp}/found-by-the-tests"\ncp -p "{written}"/*.xml test/results/\n[ ! -s "{self.tmp}/tc-map.jsonl" ] || '
            f'cat "{self.tmp}/tc-map.jsonl" >> "${{TC_SIDECAR:-test/results/tc-map.jsonl}}"\nexit {int(failed)}\n')

    def sh(self, script, cwd=None, **env):
        return subprocess.run(["bash", "-e", "-c", script], cwd=cwd or self.unit, env={**self.env, **env},
                              capture_output=True, text=True, encoding="utf-8")

    def report(self):
        """The page that the last run wrote."""
        return _Page(self.page.read_text(encoding="utf-8"))

    def changes(self, kind):
        """The tests that the page lists under this heading, for example "Fixed"."""
        text = self.report().section("Since the last run").text
        for heading, tests in re.findall(r"([A-Z][a-z ]+) \(\d+\) (.*?)(?= [A-Z][a-z ]+ \(\d+\) |$)", text):
            if heading == kind:
                return re.findall(r"TC-WEB-\d+", tests)
        return []

    def links(self):
        """The TC IDs in every mapping file of the repository."""
        return {str(file.relative_to(self.root)): [tc for line in file.read_text(encoding="utf-8").splitlines()
                                                   for tc in json.loads(line)["tc_ids"]]
                for file in self.root.rglob("tc-map*.jsonl") if file.parent.name == "results"}

    def use_an_absolute_path(self):
        """Put the line for units that the helper cannot find into the Makefile."""
        makefile = self.unit / "Makefile"
        line = _from_the_conventions_page(r"`(TC_SIDECAR := .*?)`")
        text, changed = re.subn(r"(?m)^TC_SIDECAR .*", line, makefile.read_text(encoding="utf-8"))
        assert changed == 1
        makefile.write_text(text, encoding="utf-8")


_NEW, _FIXED = "Newly failed or blocked", "Fixed"


def test_every_command_of_a_local_run_compares_with_the_run_before_it(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True}})
    project.sh("make report-run")
    project.set_outcomes({"unit": {A: True, B: False}})
    project.sh("make test || python test/scripts/gen_report.py --next-id")
    for _ in range(2):
        project.sh("make report")
        assert project.changes(_NEW) == [B]


def test_local_runs_with_the_same_results_are_different_runs(tmp_path):
    project = _Project(tmp_path)
    for b_passes in (True, False, False):
        project.set_outcomes({"unit": {A: True, B: b_passes}})
        project.sh("make report-run")
    # B failed in the last run too.
    assert "Nothing has changed." in project.report().section("Since the last run").text


def test_local_run_that_crashes_does_not_lose_the_last_run(tmp_path):
    project = _Project(tmp_path)
    for outcomes in ({A: True, B: True}, None, {A: True, B: False}):
        project.set_outcomes({"unit": outcomes})
        project.sh("make report-run")
    assert project.changes(_NEW) == [B]


def test_run_without_links_is_compared_too(tmp_path):
    project = _Project(tmp_path)
    # In the second run, for example, the helper is not loaded.
    for b_passes, unlinked in ((True, ()), (True, (A, B)), (False, ())):
        project.set_outcomes({"unit": {A: True, B: b_passes}}, unlinked)
        project.sh("make report-run")
    assert project.changes(_NEW) == [B]


_RUN_TESTS = "python test/scripts/gen_report.py --config test/.report-config.json --run-tests"


@pytest.mark.parametrize("command", ["make report-run", "make test || true; make report", _RUN_TESTS])
def test_run_that_crashes_reports_nothing_of_the_last_run(command, tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit"], unit={"coverage_file": "test/results/coverage.xml"})
    project.results.mkdir(parents=True)
    project.set_outcomes({"unit": {A: True, B: True}})
    (project.tmp / "written/coverage.xml").write_text('<coverage lines-covered="8" lines-valid="10"/>')
    assert project.sh(command).returncode == 0
    page = project.report()
    assert page.counts("tests") == {"passed": 2} and "Line coverage: 80.0 %" in page.text

    project.set_outcomes({"unit": None})
    assert project.sh(command).returncode != 0
    page = project.report()
    assert page.counts("tests") is None and page.counts("cases") == {"not tested": 3}
    assert "coverage" not in page.text and page.level == "stop"


@pytest.mark.parametrize("command", ["make report-run", "make test || true; make report"])
def test_run_that_stops_before_the_tests_reports_nothing_of_the_last_run(command, tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True}})
    project.sh("make report-run")
    makefile = project.unit / "Makefile"
    with_build, changed = re.subn(r"(?m)^(test:[^#\n]*)", r"\1build ", makefile.read_text(encoding="utf-8"))
    assert changed == 1
    makefile.write_text(with_build + "\nbuild: ; exit 1\n", encoding="utf-8")
    assert project.sh(command).returncode != 0
    page = project.report()
    assert page.counts("tests") is None and page.level == "stop"


@pytest.mark.parametrize("path", [None, "", "{unit}/test/results/tc-map.jsonl"],
                         ids=["no path", "empty path", "absolute path"])
@pytest.mark.parametrize("command", ["make report-run", _RUN_TESTS])
def test_tc_id_removed_from_a_test_is_not_linked_any_more(command, path, tmp_path):
    project = _Project(tmp_path / "a folder")
    project.results.mkdir(parents=True)
    if path is not None:
        project.env["TC_SIDECAR"] = path.format(unit=project.unit)
    project.set_outcomes({"unit": {A: True, B: True}})
    project.sh(command)
    assert project.report().counts("cases") == {"passed": 2, "not tested": 1}
    project.set_outcomes({"unit": {A: True, B: False}}, unlinked=(B,))
    project.sh(command)
    assert project.report().counts("cases") == {"passed": 1, "not tested": 2}


def test_run_keeps_results_that_the_command_of_another_suite_has_just_written(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "api"], api={"command": "true"})
    project.results.mkdir(parents=True)
    project.set_outcomes({"unit": {A: True}, "api": {B: True}})  # the command of `unit` writes both files
    assert project.sh(_RUN_TESTS).returncode == 0
    assert project.report().counts("tests") == {"passed": 2}


def test_run_that_cannot_start_deletes_nothing(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"])
    project.set_outcomes({"unit": {A: True}, "device": {C: True}})
    project.sh("make test")
    config = project.unit / "test/.report-config.json"
    settings = json.loads(config.read_text())
    del settings["test_suites"][1]["command"]
    config.write_text(json.dumps(settings))
    done = project.sh(_RUN_TESTS)
    assert done.returncode != 0
    assert "device" in done.stderr and "Traceback" not in done.stderr
    assert (project.results / "unit.xml").exists() and (project.results / "device.xml").exists()


@pytest.mark.parametrize("file", ["unit.xml", "tc-map.jsonl"])
@pytest.mark.parametrize("command", ["make report-run", _RUN_TESTS])
def test_run_that_cannot_delete_the_old_results_reports_nothing(command, file, tmp_path):
    project = _Project(tmp_path)
    (project.results / file).mkdir(parents=True)  # a folder: neither rm -f nor unlink deletes it
    project.page.write_text("old")
    project.set_outcomes({"unit": {A: True}})
    done = project.sh(command)
    assert done.returncode != 0
    assert f"test/results/{file}" in done.stderr and "Traceback" not in done.stderr
    assert not project.page.exists()


@pytest.mark.parametrize("passed_last_time", [True, False])
def test_suite_outside_the_gate_that_crashes_does_not_decide_whether_the_run_passes(passed_last_time, tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"matrix_gate": False})
    project.set_outcomes({"unit": {A: True}, "device": {C: passed_last_time}})
    project.sh("make report-run")
    project.set_outcomes({"unit": {A: True}, "device": None})
    command = project.unit / "run_tests.sh"  # like a Makefile with `-` before the command of device
    command.write_text(command.read_text().replace("exit 1", "exit 0"))
    assert project.sh("make report-run").returncode == 0
    page = project.report()
    assert page.counts("tests") == {"passed": 1}
    assert "1 suite outside of the gate has no readable results: device" in page.reasons


def test_matrix_check_does_not_replace_the_last_run(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"layer": "e2e", "matrix_gate": False})
    (project.unit / "matrix.md").write_text(
        f"| module | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
        f"| web | {A}, {B} | — | — | — | {C} | — |\n", encoding="utf-8")
    outcomes = {"unit": {A: True, B: True}, "device": {C: False}}
    project.set_outcomes(outcomes)
    project.sh("make report-run")
    project.set_outcomes({"unit": outcomes["unit"]})
    checked = project.sh("make report-validate-matrix-gate MATRIX=matrix.md")
    assert "device: skipped outside matrix gate" in checked.stderr
    assert (project.results / "device.xml").exists()
    project.set_outcomes(outcomes)
    project.sh("make report-run")
    # C failed in the last run too. The check in between looked only at the unit suite.
    assert "Nothing has changed." in project.report().section("Since the last run").text


def test_blocking_matrix_check_uses_only_the_links_of_its_own_run(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"layer": "e2e", "matrix_gate": False})
    (project.unit / "matrix.md").write_text(
        f"| module | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
        f"| web | {A}, {B} | — | — | — | {C} | — |\n", encoding="utf-8")
    project.set_outcomes({"unit": {A: True, B: True}, "device": {C: True}})
    project.sh("make report-run")
    check = "make report-validate-matrix-gate MATRIX=matrix.md"
    project.set_outcomes({"unit": {A: True, B: True}})
    assert project.sh(check).returncode == 0
    assert sorted(project.links()[_LINKS]) == [A, B, C]  # C belongs to the suite that did not run
    project.set_outcomes({"unit": {A: True, B: True}}, unlinked=[B])
    assert project.sh(check).returncode != 0


def test_suite_that_wrote_no_test_does_not_replace_its_last_results(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "api"])
    for api in ({B: False}, {}, {B: True}):  # for example a Go package that does not build
        project.set_outcomes({"unit": {A: True}, "api": api})
        project.sh("make report-run")
    assert project.changes(_FIXED) == [B]


def test_failed_test_command_is_reported_even_if_every_test_passed(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True, C: True}})
    command = project.unit / "run_tests.sh"  # for example with a coverage that is too low
    command.write_text(command.read_text().replace("exit 0", "exit 1"))
    assert project.sh("make report-run").returncode != 0
    page = project.report()
    assert page.verdict == "Not ready for release" and "The test command failed, but none of its tests" in page.text
    project.set_outcomes({"unit": {A: True, B: True, C: False}})
    assert project.sh("make report-run").returncode != 0
    assert "The test command failed" not in project.report().text  # C says it already


def test_suite_outside_of_the_gate_does_not_hide_a_failed_test_command(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"matrix_gate": False})
    project.set_outcomes({"unit": {A: True, B: True, C: True}})  # device writes no file
    assert project.sh("make report-run").returncode == 0
    command = project.unit / "run_tests.sh"
    command.write_text(command.read_text().replace("exit 0", "exit 1"))
    assert project.sh("make report-run").returncode != 0
    page = project.report()
    assert page.verdict == "Not ready for release" and "The test command failed, but none of its tests" in page.text


def test_next_id_needs_no_config(tmp_path):
    project = _Project(tmp_path)
    (project.unit / "test/.report-config.json").unlink()
    assert "TC-WEB-004" in project.sh("python test/scripts/gen_report.py --next-id").stdout
    done = project.sh("python test/scripts/gen_report.py --next-id --config other.json")
    assert done.returncode == 1 and "other.json does not exist" in done.stderr


# ── Links that were not used ──────────────────────────────────────────────────

def _lose_a_link(project, tc):
    """The next run also records a link of a test that gets no result."""
    with (project.tmp / "tc-map.jsonl").open("a", encoding="utf-8") as links:
        links.write(json.dumps({"test": "web::gone", "tc_ids": [tc]}) + "\n")


def test_lost_link_is_reported_and_fails_only_a_strict_run(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True}})
    for lost in (False, True):
        if lost:
            _lose_a_link(project, B)
        done = project.sh("make report-run")
        assert done.returncode == 0
        assert ("web::gone" in done.stderr) == lost
        links = project.report().section("Links between tests and cases that do not work").text
        assert (f"web::gone {B}: the results contain no such test" in links) == lost
        assert ("1 link between a test and a case was not used: web::gone" in done.stdout) == lost
        assert (project.sh("make report-run", TC_SIDECAR_STRICT="1").returncode != 0) == lost


@pytest.mark.parametrize("strict, fail_on, outside_the_gate, ids, found, expected", [
    ("1", "any", [], [B], 0, 1), ("true", "tc-failures", [], [B], 0, 1), ("yes", "suite-only", [], [B], 0, 1),
    ("", "any", [], [B], 0, 0), ("0", "any", [], [B], 0, 0), ("1", "never", [], [B], 0, 0),
    # A suite outside the gate has no results, and it must not decide whether the run passes. Its links have no test.
    ("1", "any", ["device.xml"], [B], 0, 0),
    # That is no excuse for a link with several tests, or for a line that cannot be read.
    ("1", "any", ["device.xml"], [B], 2, 1), ("1", "any", ["device.xml"], [], 0, 1),
])
def test_compute_exit_code_of_a_run_that_lost_a_link(strict, fail_on, outside_the_gate, ids, found, expected, monkeypatch):
    monkeypatch.setenv("TC_SIDECAR_STRICT", strict)
    results = {"linked": {A: "passed"}, "untracked": [], "missing_files": [], "excluded_missing_files": outside_the_gate,
               "lost_links": [{"test": "web::gone", "tc_ids": ids, "found": found}]}
    assert g._compute_exit_code(fail_on, False, results) == expected


def test_matrix_check_does_not_call_the_links_of_suites_that_it_leaves_out_lost(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"layer": "e2e", "matrix_gate": False})
    (project.unit / "matrix.md").write_text(
        f"| module | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
        f"| web | {A} | — | — | — | {B}, {C} | — |\n", encoding="utf-8")
    project.set_outcomes({"unit": {A: True}})
    _lose_a_link(project, C)
    done = project.sh("make report-validate-matrix-gate MATRIX=matrix.md", TC_SIDECAR_STRICT="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "web::gone" not in done.stderr


# ── Links of tests that do not run in the folder of the unit ──────────────────

_LINKS = "web/test/results/tc-map.jsonl"
_GO_TEST = """package auth

import (
	"os"
	"testing"

	"example.test/shop/%stestkit/tc"
)

func TestMain(m *testing.M) {
	_ = os.Chdir(os.TempDir()) // tests can change the folder
	os.Exit(m.Run())
}

func TestLogin(t *testing.T) {
	tc.Mark(t, "%s")
}
"""
_PYTHON_TEST = f"""from tc import tc

def test_login(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tc("{A}")
"""
_GO_LAYOUTS = {  # the folder of go.mod, and how the unit `web` starts its Go tests
    "the unit is one module": ("web", lambda go_test: go_test),
    "one module for several units": (".", lambda go_test: go_test),
    "a module in a subfolder": ("web/api", lambda go_test: f"(cd api && {go_test})"),
    "a workspace": ("web/api", lambda go_test: go_test.replace("./...", "./api/...")),
}


# Tests of all kinds. The ID of a case says if it must get "failed" or "skipped".
_GO_NAMES = """package auth_test

import (
	"testing"

	"example.test/shop/testkit/tc"
)

func TestLogin(t *testing.T) {
	tc.Mark(t, "TC-PASS-01")
}

func TestTable(t *testing.T) {
	tc.Mark(t, "TC-FAIL-02")
	for _, name := range []string{"a b", "c/d"} {
		t.Run(name, func(t *testing.T) {
			tc.Mark(t, "TC-FAIL-02")
			t.Fail()
		})
	}
}

type suite struct{ t *testing.T }

func (s suite) TestLogin() {
	tc.Mark(s.t, "TC-PASS-03")
}

func TestSuite(t *testing.T) {
	tc.Mark(t, "TC-PASS-03")
	t.Run("TestLogin", func(t *testing.T) { suite{t}.TestLogin() })
}

func smoke(t *testing.T) {
	tc.Mark(t, "TC_PASS_04")
}

func TestSmoke(t *testing.T) {
	tc.Mark(t, "TC-PASS-04")
	smoke(t)
}

func TestSkipped(t *testing.T) {
	tc.Mark(t, "TC-SKIP-05")
	t.Skip()
}
"""
_PYTHON_NAMES = """import pytest
from tc import tc


@pytest.mark.tc("TC-PASS-01")
def test_login():
    pass


class TestLogin:
    @pytest.mark.tc("TC-FAIL-02")
    def test_login(self):
        assert False

    class TestAdmin:
        @pytest.mark.tc("TC-PASS-03")
        def test_login(self):
            pass

    @pytest.mark.parametrize("name", ["a b", "c::d (e)", "f/g.py", "h[i]"])
    def test_in_the_body(self, name):
        tc("TC-PASS-04")


@pytest.mark.tc("TC-SKIP-05")
@pytest.mark.skip
def test_skipped():
    pass


class TestSetUpFails:
    def setup_method(self):
        assert False

    @pytest.mark.tc("TC-FAIL-06")
    def test_login(self):
        pass


class TestBodyAndCleanUpFail:
    def teardown_method(self):
        assert False

    @pytest.mark.tc("TC-FAIL-07")
    def test_login(self):
        assert False


@pytest.mark.slow
@pytest.mark.tc("TC-PASS-08")
def test_that_the_command_leaves_out():
    pass


@pytest.mark.tc("TC-PASS-09")
def test_that_names_its_case_again():
    tc("TC-PASS-09")
    tc("TC_PASS_09")


@pytest.mark.parametrize("name", ["a b", "a  b"])
def test_blanks(name):
    tc({"a b": "TC-PASS-10", "a  b": "TC-FAIL-11"}[name])
    assert len(name) == 3
"""


def _without_links(code):
    """The same tests, but they do not say which case they belong to."""
    code = re.sub(r" *@pytest\.mark\.tc\(.*\)\n|tc\.Mark\(.*\)", "", code)
    return re.sub(r"\btc\(.*\)", "pass", code).replace('"example.test', '_ "example.test')


def _assert_every_link_finds_its_own_test(results, links):
    tests, error = g._read_junit(str(results))
    links = g.load_sidecar(links)
    assert error is None
    assert g._link_tests(links, tests) == []
    # A second link for the same test would look like the link of another test with this name.
    for (_, tc), times in Counter((link["test"], tc) for link in links for tc in link["tc_ids"]).items():
        assert times <= sum(tc in test["tc_ids"] for test in tests), tc
    unlinked = [test for test in tests if "unlinked" in test["classname"]]
    assert 0 < len(unlinked) < len(tests)
    for test in tests:
        if test in unlinked:
            assert test["tc_ids"] == [], test
        else:
            [tc] = set(test["tc_ids"])
            assert test["status"] == {"FAIL": "failed", "SKIP": "skipped"}.get(tc.split("-")[1], "passed"), test


def _skip_without(tool, found):
    if not found:
        assert not os.environ.get("CI"), f"{tool} is missing, and CI must not skip these tests"
        pytest.skip(f"needs {tool}")


class _GoProject(_Project):
    """A project with a real Go test, the real helper and the Go command of the Makefile page.
    Only the tool that turns the output of Go into JUnit XML is a stand-in."""

    def __init__(self, root, layout="the unit is one module", tc=A, go_mod="module example.test/shop"):
        _skip_without("Go", shutil.which("go"))
        super().__init__(root)
        self.configure(["go"])
        module, start = _GO_LAYOUTS[layout]
        code, prefix = (self.unit, "web/") if module == "." else (root / module, "")
        for file, text in {
            root / module / "go.mod": f"{go_mod}\n\ngo 1.18\n",
            code / "testkit/tc/tc.go": (_REFERENCES / "tc_helpers/tc.go").read_text(encoding="utf-8"),
            code / "auth/login_test.go": _GO_TEST % (prefix, tc),
        }.items():
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text, encoding="utf-8")
        if layout == "a workspace":
            (self.unit / "go.work").write_text("go 1.18\n\nuse ./api\n")
        page = (_REFERENCES / "makefile-template.md").read_text(encoding="utf-8")
        command = re.search(r"^\| `go\.mod` \| `(.*?)` \|", page, re.M)[1].replace("\\|", "|")
        go_test = re.search(r"go test .* -v", command)[0]
        (self.unit / "run_tests.sh").write_text(command.replace(go_test, start(go_test)))
        self._tool("go-junit-report", """awk 'BEGIN { print "<testsuite>" } END { print "</testsuite>" }
/^ *--- / { test[++count] = $3; result[count] = $2 }
/^(ok|FAIL)[ \t]+[^ \t]/ {
  for (i = 1; i <= count; i++) {
    tag = result[i] == "FAIL:" ? "<failure/>" : result[i] == "SKIP:" ? "<skipped/>" : ""
    printf "<testcase classname=\\"%s\\" name=\\"%s\\">%s</testcase>\\n", $2, test[i], tag
  }
  count = 0
}'""")
        self.env.update(GOFLAGS="", GOPROXY="off", GOTOOLCHAIN="local", GOWORK="",
                        TMPDIR=str(self.tmp), TC_SIDECAR_STRICT="1")


class _PythonProject(_Project):
    """A project with a real Python test in a subfolder, pytest itself, and the helper set up as
    the conventions page says."""

    def __init__(self, root, config="pyproject.toml"):
        _skip_without("pytest", subprocess.run([sys.executable, "-c", "import pytest"], capture_output=True).returncode == 0)
        super().__init__(root)
        self.configure(["python"])
        (self.unit / "api").mkdir()
        (self.unit / "api/test_login.py").write_text(_PYTHON_TEST, encoding="utf-8")
        set_up = _from_the_conventions_page(r"(?s)### Python \(pytest\)\n(.*?)\n3\. ")
        helper = self.unit / re.search("`<project>/(.*?)`", set_up)[1]
        helper.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(_REFERENCES / "tc_helpers/tc.py", helper)
        files = re.findall(r"(?s)`([\w.]+)`[^`\n]*:\n\n   ```\w+\n(.*?)   ```", set_up)
        assert [file for file, _ in files] == ["pyproject.toml", "pytest.ini", "conftest.py"]
        for file, text in files:
            if file in (config, "conftest.py"):  # the page shows the config in two forms
                (self.unit / file).write_text(textwrap.dedent(text), encoding="utf-8")
        (self.unit / "run_tests.sh").write_text(
            "mkdir -p test/results && cd api && python -m pytest --junit-xml=../test/results/python.xml\n")
        self.env.update(TC_SIDECAR_STRICT="1", PYTHONPATH="", PYTEST_ADDOPTS="",
                        PYTEST_CURRENT_TEST="")  # pytest sets it for the test that runs this one


@pytest.mark.parametrize("layout", _GO_LAYOUTS)
def test_go_test_is_linked_to_its_case(layout, tmp_path):
    project = _GoProject(tmp_path / "a folder", layout)
    for run in (1, 2):  # the second time, Go could reuse the result of the first
        done = project.sh("make report-run")
        assert done.returncode == 0, done.stdout + done.stderr
        assert project.links() == {_LINKS: [A]}
        assert project.report().counts("cases") == {"passed": 1, "not tested": 2}, run


@pytest.mark.parametrize("go_mod", [
    'module "example.test/shop"', "module example.test/shop//web",
    "// module old\nmodule ( // the shop\n\t// of web\n\texample.test/shop\n)",
], ids=["quotes", "a comment after the path", "a block with comments"])
def test_go_link_has_the_path_of_the_module(go_mod, tmp_path):
    project = _GoProject(tmp_path, go_mod=go_mod)
    done = project.sh("make test")
    assert done.returncode == 0, done.stdout + done.stderr
    [link] = g.load_sidecar(project.results / "tc-map.jsonl")
    assert link["test"] == "example.test/shop/auth::TestLogin"


@pytest.mark.parametrize("language, files, code", [
    (_GoProject, ("auth.v2/login_test.go", "unlinked/login_test.go"), _GO_NAMES),
    (_PythonProject, ("api/v1.2/test_names.py", "api/unlinked/test_unlinked.py"), _PYTHON_NAMES)])
def test_every_link_finds_its_own_test(language, files, code, tmp_path):
    project = language(tmp_path)
    for file, text in zip(files, (code, _without_links(code))):
        (project.unit / file).parent.mkdir()
        (project.unit / file).write_text(text, encoding="utf-8")
    command = project.unit / "run_tests.sh"
    command.write_text(command.read_text().replace("-count=1", "-count=2"))  # Go runs each test twice
    project.sh("make test", PYTEST_ADDOPTS="-m 'not slow'")
    [results] = project.results.glob("*.xml")
    _assert_every_link_finds_its_own_test(results, project.results / "tc-map.jsonl")


@pytest.mark.parametrize("tool", ["pytest", "go", "vitest", "jest", "dart", "flutter", "playwright"])
def test_every_link_finds_its_own_test_in_the_recorded_results(tool):
    """CI does not have all of these tools, so real runs of them are kept in recorded_results."""
    [results] = (_REFERENCES / "recorded_results").glob(f"{tool}-*.xml")
    links = results.with_suffix(".jsonl")
    assert links.exists() == (tool != "playwright")  # Playwright writes the IDs into its result file
    _assert_every_link_finds_its_own_test(results, links)


def test_rows_have_the_titles_that_vitest_gives_them():
    """The second file has the same tests, but there Vitest itself fills in the titles."""
    [results] = (_REFERENCES / "recorded_results").glob("vitest-*.xml")
    titles = defaultdict(set)
    for test in g._read_junit(str(results))[0]:
        if "%" not in test["name"]:  # Vitest 5 writes "undefined" behind a title with %%
            titles[test["classname"]].add(test["name"])
    with_links, without_links = titles.values()
    assert with_links == without_links


@pytest.mark.parametrize("path, file", [
    (None, _LINKS), ("", _LINKS), ("other/results/tc-map.jsonl", "web/other/results/tc-map.jsonl"),
], ids=["no path", "empty path", "relative path"])
@pytest.mark.parametrize("command", ["make report-run", _RUN_TESTS])
@pytest.mark.parametrize("language", [_GoProject, _PythonProject])
def test_test_in_a_subfolder_is_linked_whatever_path_the_environment_has(language, command, path, file, tmp_path):
    project = language(tmp_path)
    (tmp_path / "test").mkdir()
    (tmp_path / "test/.report-config.json").write_text("{}")  # the folder above is a unit too
    if path is not None:
        project.env["TC_SIDECAR"] = path
    done = project.sh(command)
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.links() == {file: [A]}
    assert project.report().counts("cases") == {"passed": 1, "not tested": 2}
    # The report can also be a command of its own.
    assert project.sh(_RUN_TESTS.replace(" --run-tests", "")).returncode == 0
    assert project.report().counts("cases") == {"passed": 1, "not tested": 2}


@pytest.mark.parametrize("start", ["$(MAKE) -C services/web test", f"cd services/web && {_RUN_TESTS}", None],
                         ids=["with make", "without make", "from a unit with an absolute path"])
def test_units_that_run_together_keep_their_links_apart(start, tmp_path):
    outer, inner = _GoProject(tmp_path), _GoProject(tmp_path / "web/services", tc=B)
    if start is None:
        outer.use_an_absolute_path()
        start = _from_the_conventions_page(r"`([^`]*\$\(MAKE\) -C) \.\./app test`") + " services/web test"
    with (outer.unit / "Makefile").open("a", encoding="utf-8") as makefile:
        makefile.write(f"\nall: test\n\t{start}\n")
    done = outer.sh("make all")
    assert done.returncode == 0, done.stdout + done.stderr
    assert outer.links() == {_LINKS: [A], "web/services/web/test/results/tc-map.jsonl": [B]}


def test_go_test_is_linked_in_the_unit_that_it_is_part_of(tmp_path):
    """Two units can use the same TC ID, so a link in the wrong file could update a wrong case."""
    project = _GoProject(tmp_path)
    for file, text in {"test/.report-config.json": "{}", "shelf_test.go": _GO_TEST % ("", A)}.items():
        (project.unit / "stock" / file).parent.mkdir(parents=True, exist_ok=True)
        (project.unit / "stock" / file).write_text(text, encoding="utf-8")
    assert project.sh("make test").returncode == 0
    assert project.links() == {_LINKS: [A], "web/stock/test/results/tc-map.jsonl": [A]}


def test_go_test_outside_of_a_unit_says_that_it_is_not_linked(tmp_path):
    project = _GoProject(tmp_path)
    (project.unit / "test/.report-config.json").unlink()
    strict = project.sh("go test ./...")
    assert strict.returncode != 0 and "test/.report-config.json" in strict.stdout
    lenient = project.sh("go test -v ./...", TC_SIDECAR_STRICT="")
    assert lenient.returncode == 0 and "test/.report-config.json" in lenient.stdout
    assert project.links() == {}
    project.use_an_absolute_path()
    assert project.sh("make test").returncode == 0
    assert project.links() == {_LINKS: [A]}
    # A path in the environment still counts. The other commands use it too.
    assert project.sh("make test", TC_SIDECAR=str(project.unit / "own/results/tc-map.jsonl")).returncode == 0
    assert project.links() == {_LINKS: [A], "web/own/results/tc-map.jsonl": [A]}


def test_go_test_says_that_it_is_not_linked_if_its_package_is_not_known(tmp_path):
    project = _GoProject(tmp_path)
    project.use_an_absolute_path()
    assert project.sh("go test -c -o ../tmp/auth.test ./auth").returncode == 0
    run = "cd ../tmp && ./auth.test -test.v"  # like a test program that was copied to another machine
    strict = project.sh(run)
    assert strict.returncode != 0 and "go.mod" in strict.stdout
    lenient = project.sh(run, TC_SIDECAR_STRICT="")
    assert lenient.returncode == 0 and "go.mod" in lenient.stdout
    assert project.links() == {}


@pytest.mark.parametrize("config", ["pyproject.toml", "pytest.ini"])
def test_python_project_set_up_as_on_the_page_links_its_test(config, tmp_path):
    project = _PythonProject(tmp_path, config)
    # The marker needs the plugin, and the call only needs the module.
    (project.unit / "api/test_login.py").write_text(
        f"import pytest\nfrom tc import tc\n@pytest.mark.tc('{A}')\ndef test_login(): pass\n"
        f"def test_logout(): tc('{B}')\n")
    done = project.sh("make report-run")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.links() == {_LINKS: [A, B]}
    # Before version 8.4, pytest cannot load the helper from `addopts`. CI has only the newest version.
    assert "addopts" not in (project.unit / config).read_text(encoding="utf-8")


@pytest.mark.parametrize("workers, worker, links", [
    ([], "gw0", [A, B]), ([], "gw1", [B]),
    (["popen//id=linux", "popen"], "linux", [A, B]), (["popen//id=linux", "popen"], "gw0", [B]),
    (["popen", "id=linux//popen"], "gw0", [A, B]), (["popen", "id=linux//popen"], "linux", [B]),
])
def test_only_the_first_worker_of_pytest_xdist_links_the_markers(workers, worker, links, tmp_path):
    """Every worker collects all tests, but runs only some of them."""
    project = _PythonProject(tmp_path)
    (project.unit / "api/conftest.py").write_text(
        "def pytest_configure(config):\n"
        f"    config.option.tx = {workers}\n    config.workerinput = {{'workerid': '{worker}'}}\n")
    (project.unit / "api/test_login.py").write_text(
        f"import pytest\nfrom tc import tc\n@pytest.mark.tc('{A}')\ndef test_login(): tc('{A}', '{B}')\n")
    done = project.sh("make test")
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.links() == {_LINKS: links}


def test_python_test_that_one_program_runs_twice_has_a_link_for_each_run(tmp_path):
    project = _PythonProject(tmp_path)
    run = "assert main(['api']) == 0"
    done = project.sh(f'python -c "from pytest import main; {run}; {run}"')
    assert done.returncode == 0, done.stdout + done.stderr
    assert project.links() == {_LINKS: [A, A]}


def test_python_run_that_only_lists_the_tests_writes_no_links(tmp_path):
    project = _PythonProject(tmp_path)
    (project.unit / "api/test_login.py").write_text(
        f"import pytest\n@pytest.mark.tc('{A}')\ndef test_login(): pass\n")
    done = project.sh("python -m pytest --collect-only api")
    assert done.returncode == 0 and "test_login" in done.stdout, done.stdout + done.stderr
    assert project.links() == {}


def test_python_call_says_that_it_is_not_linked_if_no_test_is_running(tmp_path):
    project = _PythonProject(tmp_path)
    (project.unit / "api/test_login.py").write_text(f"from tc import tc\ntc('{A}')\ndef test_login(): pass\n")
    for strict in ("1", ""):
        done = project.sh("make test", TC_SIDECAR_STRICT=strict)
        assert (done.returncode != 0) == bool(strict)
        assert "no test is running" in done.stdout
    assert project.links() == {}


def test_pytest_outside_of_a_unit_writes_the_links_where_it_starts(tmp_path):
    project = _PythonProject(tmp_path / "shop")
    (project.unit / "test/.report-config.json").unlink()
    private = tmp_path / "test"  # like the home folder of a user named "test"
    private.mkdir(mode=0)
    done = project.sh("python -m pytest api")
    private.chmod(0o700)
    assert done.returncode == 0, done.stdout
    assert project.links() == {_LINKS: [A]}


class _SeveralStacks(_Project):
    """A project set up from the example for several stacks. Each test tool is a stand-in that adds
    its link to the mapping file and writes its result."""

    def __init__(self, root):
        super().__init__(root)
        page = (_REFERENCES / "makefile-template.md").read_text(encoding="utf-8")
        example = page.split("### Several stacks in one unit")[1]
        suites = json.loads(re.search(r"```json\n(.*?)```", example, re.S)[1])
        targets = re.search(r"```makefile\n(.*?)```", example, re.S)[1]
        for suite in suites["test_suites"]:
            placeholder = f"<command of {suite['name']}>"
            assert placeholder in targets
            targets = targets.replace(placeholder, suite["command"])
        config = self.unit / "test/.report-config.json"
        config.write_text(json.dumps({**json.loads(config.read_text()), **suites}))
        # The example has its own `clean-results` and `test`.
        template = re.sub(r"(?m)^(clean-results|test):.*\n(\t.*\n)*", "", self.makefile)
        (self.unit / "Makefile").write_text(template + targets, encoding="utf-8")
        for tool, tc, result in ("pytest", A, '"$last"'), ("go", B, "/dev/stdout"), ("npx", C, '"$last"'):
            link = json.dumps({"test": f"web::{tc}", "tc_ids": [tc]})
            self._tool(tool, f"""for option; do last="${{option#*=}}"; done
echo '{link}' >> "${{TC_SIDECAR:-test/results/tc-map.jsonl}}"
echo '<testsuite><testcase classname="web" name="{tc}"/></testsuite>' > {result}
[ "$FAILS" != {tool} ]""")
        self._tool("go-junit-report", "cat")


def test_blocking_matrix_check_finds_the_links_of_several_stacks_in_a_fresh_checkout(tmp_path):
    project = _SeveralStacks(tmp_path)
    (project.unit / "matrix.md").write_text(
        "| module | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
        f"| web | {A}, {B}, {C} | — | — | — | — | — |\n", encoding="utf-8")
    done = project.sh("make report-validate-matrix-gate MATRIX=matrix.md")
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("failing", ["none", "pytest"])
def test_report_has_the_results_of_all_stacks(failing, tmp_path):
    project = _SeveralStacks(tmp_path)
    for _ in range(2):
        project.sh("make report-run", FAILS=failing)
        assert sorted(project.links()[_LINKS]) == [A, B, C]
        assert project.report().counts("cases") == {"passed": 3}


# ── The case file ─────────────────────────────────────────────────────────────

_ROW = "| TC-SY-001 | a | b | P0 | |\n"


def _cases_in(tmp_path, text):
    (tmp_path / "all.md").write_text(text, encoding="utf-8")
    return g.load_cases(tmp_path / "all.md")


def test_case_file_with_several_tables_and_other_text(tmp_path):
    first, second, third, fourth = _cases_in(tmp_path, """# Test cases

| ID | Module | Feature | Priority | Layer | Type | Preconditions | Steps | Expected result | Status | Owner |
|:---|---|:-:|---|---|---|---|---|---|---|--:|
| TC-SY-001 | Sign-in | a \\| b | P0 | e2e | ui-automation | A user | 1. Open<br>2. Sign in | Home | | Kim |
| TC-H5-002 | Sign-in | Fingerprint | P1 |  |  |  |  |  | passed (Alex, 2026-01-02, 1.4.2) | |
## Payment
| id | feature | MODULE | priority |
| --- | --- | --- | --- |
TC-PAY-1 | Pay | Payment | P2
| TC-PAY-0002 | Refund | Payment | P9 |

| Priority | Meaning |
|---|---|
| P0 | see TC-SY-001 |

```
| TC-SY-001 | an example |
```
<!-- | TC-SY-009 | not yet | -->
""")
    assert first == g.Case("TC-SY-001", "Sign-in", "a | b", "P0", "e2e", "ui-automation", "A user",
                           "1. Open<br>2. Sign in", "Home")
    assert (second.id, second.by_hand, second.note, second.tested_on) == (
        "TC-H5-002", "passed", "Alex, 2026-01-02, 1.4.2", date(2026, 1, 2))
    assert (third.id, third.module, third.feature, third.priority) == ("TC-PAY-1", "Payment", "Pay", "P2")
    assert fourth.id == "TC-PAY-0002"


def test_case_file_from_an_editor_that_marks_utf_8(tmp_path):
    [case] = _cases_in(tmp_path, f"\ufeff{_HEAD}{_ROW}")
    assert case.id == "TC-SY-001"


def test_case_file_that_the_old_script_exported(tmp_path):
    cases = _cases_in(tmp_path, """| 用例ID | 模块 | 功能点 | 优先级 | 测试层级 | 测试类型 | 前置条件 | 操作步骤 | 预期结果 |
|---|---|---|---|---|---|---|---|---|
| TC-SY-001 | 系统 | 登录 | P0 | e2e | ui-automation | 已注册 | 1. 输入<br>2. 提交 | 跳转 |
| TC-SY-002 | 系统 | [废弃] 指纹 | P1 | manual | manual-verification |  |  |  |

| 用例ID | 模块 | 功能点 | 优先级 | 状态 |
|---|---|---|---|---|
| TC-SY-003 | 系统 | 登出 | P0 | 未测试 |
| TC-SY-004 | 系统 | 短信 | P0 | 阻塞（张三，2026-01-02） |
| TC-SY-005 | 系统 | 扫码 | P0 | 废弃（功能下线） |
""")
    assert cases[0] == g.Case("TC-SY-001", "系统", "登录", "P0", "e2e", "ui-automation", "已注册",
                              "1. 输入<br>2. 提交", "跳转")
    assert [(case.feature, case.retired, case.by_hand, case.note) for case in cases[1:]] == [
        ("指纹", True, "", ""), ("登出", False, "", ""), ("短信", False, "blocked", "张三，2026-01-02"),
        ("扫码", True, "", "功能下线")]


@pytest.mark.parametrize("block", [
    "```sh\nUse ```bash for commands\n```", "~~~\n~~~ is no end if text follows\n~~~~", "````\n```\n````",
    "```\n    ```\n```", "- step\n\n    ```\n    make\n    ```", "```make``` runs the tests",
])
def test_code_block_ends_where_markdown_ends_it(block, tmp_path):
    cases = _cases_in(tmp_path, f"{block}\n\n{_HEAD}{_ROW}\n```\n{_ROW}```\n")
    assert [case.id for case in cases] == ["TC-SY-001"]


@pytest.mark.parametrize("status, result", [
    ("通过(x 2026-01-02)", "passed"), ("失败 (2026-01-02)", "failed"), ("跳过（2026-01-02）", "skipped"),
    ("Failed (2026-01-02)", "failed"), ("skipped (no phone (yet), 2026-01-02)", "skipped"),
])
def test_status_can_be_written_in_several_ways(status, result, tmp_path):
    [case] = _cases_in(tmp_path, f"{_HEAD}| TC-SY-001 | a | b | P0 | {status} |\n")
    assert case.by_hand == result


@pytest.mark.parametrize("text, errors", [
    (_HEAD + _ROW + "| TC-SY-002 | a | b | P0 | | |\n", ["line 4: the row has 6 cells, but the table has 5"]),
    (_HEAD + _ROW + "| TC-SY-002 | a | b |\n", ["line 4: the row has 3 cells"]),
    (_HEAD + _ROW + _ROW, ["line 4: TC-SY-001 is already in line 3"]),
    (_HEAD + "| TC-sy-001 | a | b | P0 | |\n", ["line 3: the ID 'TC-sy-001' does not have the form"]),
    (_HEAD + "| TC-1A-001 | a | b | P0 | |\n", ["line 3: the ID"]),
    (_HEAD + "| | a | b | P0 | |\n", ["line 3: the ID ''"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | (failed, Alex, 2026-01-02) |\n", ["line 3: the status '(failed, Alex, 2026-01-02)'"]),
    ("| Module | Case |\n|---|---|\n| Sign-in | TC-SY-001 |\n", ["line 3: TC-SY-001 is in a table without the column ID"]),
    (_HEAD + _ROW + "\n| Case ID | Module |\n|---|---|\n| `TC-SY-002` | a |\n", ["line 7: `TC-SY-002` is in a table without the column ID"]),
    (_HEAD + _ROW + "\n| [**tc_sy_002**](a.md) | a | b | P0 | |\n", ["line 5: [**tc_sy_002**](a.md) is not in a table"]),
    ("| ID | Module | Feature |\n|---|---|---|\n| TC-SY-001 | a | b |\n", ["line 1: the column Priority is missing"]),
    ("| ID | Feature |\n|---|---|\n", ["line 1: the column Module is missing", "line 1: the column Priority is missing"]),
    ("| ID | Module | Feature | Priority | Feature |\n|---|---|---|---|---|\n", ["line 1: the column Feature appears twice"]),
    (_HEAD + "| TC-SY-001 | a | b | high | |\n", ["line 3: the priority 'high'"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | done |\n", ["line 3: the status 'done'"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | passed (Alex, 2026-01-02 |\n", ["line 3: the status"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | passed |\n", ["line 3: the status 'passed' needs the date"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | passed (Alex, 2.1.2026) |\n", ["needs the date"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | passed (Alex, 2026-02-30) |\n", ["needs the date"]),
    (_HEAD + "| TC-SY-001 | a | b | P0 | passed (Alex, 9026-01-02) |\n", ["line 3: the date 9026-01-02 is in the future"]),
    (_HEAD + _ROW + "\n| TC-SY-002 | a | b | P0 | |\n", ["line 5: TC-SY-002 is not in a table"]),
    ("| ID | Module | Feature | Priority | Status |\n|---|---|---|---|\n" + _ROW, ["line 3: TC-SY-001 is not in a table"]),
    ("| Case | Module |\n|---|---|\n| TC-SY-001 | a |\n", ["line 3: TC-SY-001 is in a table without the column ID"]),
    (_HEAD + _ROW + "\n```\nan example\n", ["line 5: the code block or comment has no end"]),
    (_HEAD, ["it has no test case"]), ("", ["it has no test case"]),
    (_HEAD + "| TC-SY-001 | a | b | high | |\n\n| TC-SY-002 | a |\n\n" + _HEAD + "| TC-SY-003 | a | b | P0 | done |\n",
     ["line 3: the priority", "line 5: TC-SY-002", "line 9: the status"]),
])
def test_mistake_in_the_case_file_is_named_with_its_line(text, errors, tmp_path):
    with pytest.raises(g.ReportError) as raised:
        _cases_in(tmp_path, text)
    first, *found = str(raised.value).splitlines()
    assert "all.md" in first
    assert len(found) == len(errors), found
    for error, line in zip(errors, found):
        assert error in line


def test_case_file_that_is_not_text_is_named(tmp_path):
    (tmp_path / "all.md").write_bytes(b"\xff\xfe| ID |")
    with pytest.raises(g.ReportError, match="all.md"):
        g.load_cases(tmp_path / "all.md")


def test_next_ids_count_retired_cases_and_names_with_digits(capsys):
    g.print_next_ids([_case("TC-WEB-009"), _case("TC-WEB-010", retired=True), _case("TC-H5-1"), _case("TC-A-1234")])
    found = re.findall(r"^  (\S+)", capsys.readouterr().out, re.M)
    assert found == ["TC-A-1235", "TC-H5-002", "TC-WEB-011"]


# ── What a failed test says ───────────────────────────────────────────────────

@pytest.mark.parametrize("content, message", [
    ('<failure message="only here"/>', "only here"),
    ("<failure>only\n  here</failure>", "only\n  here"),
    ('<failure message="short">the details</failure>', "short\n\nthe details"),
    ('<failure message="short">short: the details</failure>', "short: the details"),
    ('<failure message="Failed">login_test.go:7: no</failure>', "login_test.go:7: no"),
    ('<failure message="Failed"/>', "Failed"),
    ('<failure message="one"/><error message="two">more</error>', "one\n\ntwo\n\nmore"),
    ('<skipped message="no phone">test_a.py:3: no phone</skipped>', "no phone\n\ntest_a.py:3: no phone"),
    ("<system-out>noise</system-out>", ""), ("<failure/>", ""),
])
def test_message_of_a_test(content, message):
    assert g._junit_message(_testcase(inner_xml=content)) == message


# ── The result of a case, and the verdict ─────────────────────────────────────

def test_worst_result_of_a_case_counts():
    statuses = ("failed", "blocked", "skipped", "passed")
    for by_hand in ("", *statuses):
        for tests in [(), *((one,) for one in statuses), *((one, two) for one in statuses for two in statuses)]:
            run = _run_of(*(_test_of(status, A, name=str(number)) for number, status in enumerate(tests)))
            summary = g.summarize(run, [_case(A, by_hand)])
            found = [status for status in statuses if status in (*tests, by_hand)]
            assert summary.status == {A: found[0] if found else "not tested"}, (by_hand, tests)


_PASSED = _test_of("passed", A)
_NO_RESULTS = {"problem": "the file does not exist"}


@pytest.mark.parametrize("run, cases, verdict, reasons", [
    # Nothing speaks against a release.
    (_run_of(_PASSED), [_case(A)], "Ready for release", []),
    (_run_of(), [_case(A, "passed")], "Ready for release", []),
    (_run_of(_PASSED, _test_of(name="other")), None, "Check before release",
     [f"Tests name cases, but there is no case file test/cases/all.md: {A}"]),
    (_run_of(_test_of()), None, "All tests passed", []),
    (_run_of(_test_of()), [_case(A, retired=True)], "All tests passed", []),
    (_run_of(_test_of(), _test_of("skipped", name="other")), None, "No test failed", []),
    # Not ready for release.
    (_run_of(), None, "Not ready for release", ["There is no result"]),
    (_run_of(suites=[_suite_of()]), None, "Not ready for release",
     ["There is no result", "The results of 1 suite contain no test: unit"]),
    (_run_of(_PASSED, suites=[_suite_of(tests=[_PASSED]), _suite_of("api", **_NO_RESULTS)]), [_case(A)],
     "Not ready for release", ["1 suite has no readable results: api"]),
    (_run_of(_PASSED, suites=[_suite_of(tests=[_PASSED], command_failed=True)]), [_case(A)],
     "Not ready for release", ["1 test command failed, but none of its tests: unit"]),
    (_run_of(_PASSED, _test_of("failed", name="other")), [_case(A)],
     "Not ready for release", ["1 failed or blocked test belongs to no active case: other (web)"]),
    (_run_of(_PASSED, _test_of("blocked", name="other")), [_case(A)],
     "Not ready for release", ["1 failed or blocked test belongs to no active case: other (web)"]),
    (_run_of(_test_of("failed", A)), [_case(A)], "Not ready for release", [f"1 P0 case failed: {A} Sign in"]),
    (_run_of(_test_of("blocked", A)), [_case(A)], "Not ready for release", [f"1 P0 case is blocked: {A} Sign in"]),
    (_run_of(_test_of("skipped", A)), [_case(A)], "Not ready for release", [f"1 P0 case was skipped: {A} Sign in"]),
    (_run_of(_PASSED), [_case(A), _case(B)], "Not ready for release", [f"1 P0 case is not tested: {B} Sign in"]),
    (_run_of(_PASSED), [_case(A, "failed")], "Not ready for release", [f"1 P0 case failed: {A} Sign in"]),
    # Somebody has to look.
    (_run_of(_PASSED, suites=[_suite_of(tests=[_PASSED]), _suite_of("device", in_gate=False, **_NO_RESULTS)]), [_case(A)],
     "Check before release", ["1 suite outside of the gate has no readable results: device"]),
    (_run_of(_PASSED, suites=[_suite_of(tests=[_PASSED]), _suite_of("api")]), [_case(A)],
     "Check before release", ["The results of 1 suite contain no test: api"]),
    *((_run_of(_test_of(status, A)), [_case(A, priority="P1")], "Check before release", [f"1 case below P0 {text}: {A} Sign in"])
      for status, text in (("failed", "failed"), ("blocked", "is blocked"), ("skipped", "was skipped"))),
    (_run_of(_PASSED), [_case(A), _case(B, priority="P1")], "Check before release",
     [f"1 case below P0 is not tested: {B} Sign in"]),
    (_run_of(_PASSED, lost_links=[{"test": "web::gone", "tc_ids": [B], "found": 0}]), [_case(A)],
     "Check before release", ["1 link between a test and a case was not used: web::gone"]),
    (_run_of(_test_of("passed", A, B)), [_case(A)], "Check before release",
     [f"1 test names an unknown or retired case: {B} in login (web)"]),
    (_run_of(_test_of("passed", A, B)), [_case(A), _case(B, retired=True)], "Check before release",
     [f"1 test names an unknown or retired case: {B} in login (web)"]),
    # Several at once: the strictest one decides and comes first. A reason names three things.
    (_run_of(_test_of("failed", A), _test_of("failed", B)),
     [_case(A, priority="P1"), _case(B), *(_case(f"TC-X-{n}", feature=f"f{n}") for n in range(5))],
     "Not ready for release",
     [f"1 P0 case failed: {B} Sign in", "5 P0 cases are not tested: TC-X-0 f0, TC-X-1 f1, TC-X-2 f2, and 2 more",
      f"1 case below P0 failed: {A} Sign in"]),
])
def test_verdict_and_its_reasons(run, cases, verdict, reasons):
    page = _page_of(run, cases)
    assert (page.verdict, page.reasons) == (verdict, reasons)
    assert page.level == {"Not ready for release": "stop", "Check before release": "check"}.get(verdict, "")
    assert page.all("title")[0].text == f"{verdict}: shop"


def test_page_is_never_green_if_the_script_ends_with_an_error():
    ways = itertools.product(("passed", "failed", "blocked", "skipped", None), ((), (A,), (B,), (C,)), (True, False),
                             (True, False), ("", "damaged"), (True, False))
    errors = 0
    for status, tc_ids, command_failed, in_gate, problem, lost in ways:
        tests = [_test_of(status, *tc_ids)] if status and not problem else []
        suite = _suite_of(tests=tests, command_failed=command_failed, in_gate=in_gate, problem=problem)
        run = _run_of(*tests, suites=[suite], lost_links=[{"test": "web::x", "tc_ids": [A], "found": 0}] * lost)
        exit_code = g._compute_exit_code("any", command_failed, run)
        errors += exit_code
        for cases in (None, [_case(A), _case(B, retired=True)], [_case(A, "passed", priority="P1")]):
            summary = g.summarize(run, cases)
            assert not exit_code or summary.reasons, (status, tc_ids, command_failed, in_gate, problem, cases)
    assert errors > 100


# ── The page ──────────────────────────────────────────────────────────────────

def _long_ago(days):
    day = date.today() - timedelta(days=days)
    return {"by_hand": "passed", "note": f"Alex, {day}", "tested_on": day}


def test_page_says_how_old_the_results_by_hand_are():
    case = dict(module="web", feature="x", priority="P0")
    for cases, text in (
            ([g.Case(A, **case, **_long_ago(0))], "1 result was entered by hand"),
            ([g.Case(A, **case, **_long_ago(1))], "(1 day ago)"),
            ([g.Case(A, **case, **_long_ago(3)), g.Case(B, **case, **_long_ago(40)), g.Case(C, **case, **_long_ago(2))],
             "3 results were entered by hand. The oldest one is of")):
        page = _page_of(_run_of(), cases)
        assert page.verdict == "Ready for release"
        assert text in page.all("section", "verdict")[0].text
    assert "(40 days ago)" in page.all("section", "verdict")[0].text
    assert f"by hand: passed (Alex, {date.today() - timedelta(days=3)})" in page.section("All cases by module").text
    assert "by hand" not in _page_of(_run_of(_PASSED), [_case(A)]).text


def _busy_run():
    """A project with something for every section."""
    tests = [_test_of("passed", A), _test_of("failed", B, name="pay", message="no money\nat all"),
             _test_of("failed", name="helper", classname="", suite="api", message="boom"),
             _test_of("blocked", B, name="pay by phone", suite="api", message="needs a phone"),
             _test_of("skipped", C, name="print", message="no printer"), _test_of("passed", "TC-WEB-009", name="old")]
    suites = [_suite_of("unit", tests, layer="unit", type="api-automation"), _suite_of("api", tests),
              _suite_of("device", **_NO_RESULTS)]
    cases = [_case(A, layer="unit", type="api-automation", steps="1. a<br>2. b", expected="Home", preconditions="A user"),
             _case(B, priority="P1", feature="Pay", layer="e2e"), _case(C, priority="P2", feature="Print"),
             _case("TC-WEB-004", "passed"), _case("TC-WEB-005", "failed", priority="P3"),
             _case("TC-WEB-006", feature="Nobody tests this"), _case("TC-WEB-009", retired=True)]
    before = {("unit", "web", "login"): "failed", ("unit", "web", "pay"): "failed", ("unit", "web", "print"): "passed",
              ("api", "web", "pay by phone"): "passed", ("api", "web", "gone"): "passed"}
    return _run_of(*tests, suites=suites, lost_links=[
        {"test": "web::lost", "tc_ids": [A], "found": 0}, {"test": "web::twice", "tc_ids": [A, B], "found": 2},
        {"test": "tc-map.jsonl:3", "tc_ids": [], "found": 0}]), cases, {
        "coverage": {"covered": 8, "valid": 10, "rate": 0.8}, "last": {"timestamp": "2026-01-01 09:00", "tests": before}}


def test_page_has_a_place_for_everything():
    run, cases, more = _busy_run()
    page = _page_of(run, cases, **more)
    assert [title.text for title in page.all("h2")] == [
        "Not ready for release", "Suites without results", "Results", "Failed and blocked", "Since the last run",
        "Cases that are not tested yet", "Links between tests and cases that do not work", "All cases by module",
        "Cases by layer and type", "All tests by suite"]
    assert "device: no readable results in test/results/device.xml: the file does not exist" in \
        page.section("Suites without results").text
    assert "Line coverage: 80.0 % (8 of 10 lines)" in page.section("Results").text
    assert "2 of 3 P0 cases passed." in page.section("Results").text

    failed = [entry.text for entry in page.section("Failed and blocked").all("div", "entry")]
    assert failed == [
        "helper ✕ failed new suite api This test belongs to no active case. boom",
        f"pay ✕ failed web · suite unit {B} Pay (P1) no money Whole message no money at all",
        f"pay by phone ! blocked new web · suite api {B} Pay (P1) needs a phone",
        "TC-WEB-005 Sign in (P3) ✕ failed by hand: Alex, 2026-01-02"]

    changes = page.section("Since the last run").text
    assert "Compared with the run of 2026-01-01 09:00." in changes
    for text in ("Newly failed or blocked (2)", "helper · suite api: no result → failed",
                 "pay by phone web · suite api: passed → blocked", "Fixed (1) login web · suite unit: failed → passed",
                 "Other changes (1) print web · suite unit: passed → skipped",
                 "Tests that have no result any more (1) gone web · suite api: passed → no result"):
        assert text in changes

    assert [item.text for item in page.section("Cases that are not tested yet").all("li")] == [
        "TC-WEB-006 Nobody tests this (P0) ○ not tested", f"{C} Print (P2) – skipped: no printer"]

    links = [item.text for item in page.section("Links between tests and cases that do not work").all("li")]
    assert links[:3] == [f"web::lost {A}: the results contain no such test",
                         f"web::twice {A}, {B}: several tests have this name, and it is not clear which one is meant",
                         "tc-map.jsonl:3 : this line cannot be read"]
    assert links[-1] == "old web: TC-WEB-009, the case is retired"
    assert any("JEST_JUNIT_CLASSNAME" in link for link in links) and any("tcDescribe" in link for link in links)

    first = page.section("All cases by module").all("tr")[1].text
    assert first == (f"{A} Sign in P0 · unit · api-automation Details Preconditions A user Steps 1. a 2. b "
                     "Expected result Home Tests login web ✓ passed ✓ passed")
    assert "Retired cases, not counted: 1" in page.section("All cases by module").text
    layers = page.section("Cases by layer and type").text
    assert "unit: 1 case (1 passed)" in layers and "e2e: 1 case (1 failed)" in layers
    assert "not given: 4 cases (1 failed, 1 skipped, 1 not tested, 1 passed)" in layers
    suites = [summary.text for summary in page.section("All tests by suite").all("summary")]
    assert suites == ["unit, layer unit, type api-automation: 4 tests (1 failed, 1 skipped, 2 passed)",
                      "api: 2 tests (1 failed, 1 blocked)"]
    assert page.section("All tests by suite").all("tr")[1].text == f"pay web {B} ✕ failed"


def test_counts_are_equal_to_the_lists():
    run, cases, more = _busy_run()
    page = _page_of(run, cases, **more)

    def statuses(elements):
        return Counter(element.text.partition(" ")[2] for element in elements)

    # The status is in the second cell. A case also shows the status of its tests, in the first one.
    in_cases = statuses(row.all("td")[1].all("span", "status")[0]
                        for row in page.section("All cases by module").all("tr") if row.all("td"))
    in_tests = statuses(row.all("td")[1].all("span", "status")[0]
                        for row in page.section("All tests by suite").all("tr") if row.all("td"))
    assert page.counts("cases") == in_cases == {"passed": 2, "failed": 2, "skipped": 1, "not tested": 1}
    assert page.counts("tests") == in_tests == {"passed": 2, "failed": 2, "blocked": 1, "skipped": 1}
    assert len(page.section("Failed and blocked").all("div", "entry")) == 3 + 1  # three tests, and one by hand
    assert len(page.section("Cases that are not tested yet").all("li")) == 2
    [bar] = page.all("svg")
    assert bar.attributes["aria-label"] == "2 failed, 1 skipped, 1 not tested, 2 passed"
    widths = [float(part.attributes["width"].rstrip("%")) for part in bar.all("rect")]
    assert [round(width) for width in widths] == [33, 17, 33, 17]  # "not tested" is drawn last


def test_small_share_stays_visible_in_the_bar():
    run = _run_of(*(_test_of("passed", f"TC-X-{n}", name=str(n)) for n in range(999)))
    page = _page_of(run, [_case(f"TC-X-{n}") for n in range(1000)])
    widths = [float(part.attributes["width"].rstrip("%")) for part in page.all("svg")[0].all("rect")]
    assert min(widths) > 1 and 99.9 < sum(widths) < 100.1


def test_page_without_problems_has_no_section_about_problems():
    page = _page_of(_run_of(_PASSED), [_case(A)])
    assert [title.text for title in page.all("h2")] == [
        "Ready for release", "Results", "All cases by module", "All tests by suite"]
    page = _page_of(_run_of(_test_of()))
    assert [title.text for title in page.all("h2")] == ["All tests passed", "Results", "All tests by suite"]
    assert page.counts("cases") is None and page.all("svg") == []
    failed = _page_of(_run_of(_test_of("failed")))
    assert failed.reasons == ["1 test failed or is blocked: login (web)"] and "active case" not in failed.text
    assert "There is no case file" in page.text and "test/cases/all.md" in page.text
    page = _page_of(_run_of(), [_case(A, "passed")])
    assert [title.text for title in page.all("h2")] == ["Ready for release", "Results", "All cases by module"]
    assert page.counts("tests") is None


def test_unchanged_run_says_so():
    page = _page_of(_run_of(_PASSED), [_case(A)], last={"timestamp": "x", "tests": {("unit", "web", "login"): "passed"}})
    assert "Nothing has changed." in page.section("Since the last run").text


def test_most_important_failure_comes_first():
    tests = [_test_of("failed", C, name="p2"), _test_of("blocked", A, name="p0 blocked"), _test_of("failed", name="no case"),
             _test_of("failed", A, name="p0"), _test_of("failed", B, C, name="p1")]
    page = _page_of(_run_of(*tests), [_case(A), _case(B, priority="P1"), _case(C, priority="P2")])
    names = [entry.all("h3")[0].text for entry in page.section("Failed and blocked").all("div", "entry")]
    assert names == ["p0", "p0 blocked", "no case", "p1", "p2"]


def test_long_message_is_cut_and_says_where_the_rest_is():
    page = _page_of(_run_of(_test_of("failed", message="first\n" + "x" * 5000)))
    [message] = page.all("pre")
    assert len("".join(message._texts())) == 4000
    assert "1006 more characters are in test/results/unit.xml." in page.text
    [line] = [p.text for p in _page_of(_run_of(_test_of("failed", message="y" * 400))).all("p") if p.text.startswith("yyy")]
    assert line == "y" * 300 + "…"


def test_page_of_very_many_failures_stays_small():
    tests = [_test_of("failed", name=str(n), message="first\n" + "x" * 5000) for n in range(1000)]
    page = _page_of(_run_of(*tests))
    assert len(page.section("Failed and blocked").all("div", "entry")) == 1000
    assert len(page.all("pre")) == 200
    assert "The whole message is in test/results/unit.xml." in page.text
    assert len(page.source) < 3_000_000


def test_text_and_attributes_are_escaped():
    assert g.tag("a", "<b>&", g.tag("i", "x"), href='"><b>', id=None) == '<a href="&quot;&gt;&lt;b&gt;">&lt;b&gt;&amp;<i>x</i></a>'


_HOSTILE = """"'><script>alert(1)</script><img src=x onerror=alert(1)><br onclick=x></style></title><!-- &amp; \u202e"""


def test_text_from_a_project_cannot_become_html():
    x = _HOSTILE
    tests = [_test_of(status, *ids, name=f"{x}{status}", classname=x, suite=x, message=f"{x}\n{x}")
             for status in ("failed", "blocked", "skipped", "passed") for ids in ((), (A,), (B,), (x,))]
    suites = [_suite_of(x, tests, layer=x, type=x, file=x),
              *(_suite_of(x, problem=problem, file=x, command_failed=True, in_gate=False) for problem in (x, ""))]
    run = _run_of(*tests, suites=suites, lost_links=[{"test": x, "tc_ids": [x], "found": n} for n in (0, 2)])
    by_hand = {"note": x, "tested_on": date(2026, 1, 2)}
    cases = [g.Case(tc_id, x, x, "P0", x, x, x, f"a<br>b<BR />{x}", x, retired, **({} if retired else by_hand), by_hand=status)
             for tc_id, status, retired in ((A, "failed", False), (C, "", False), (B, "", True))]
    last = {"timestamp": x, "tests": {(x, x, f"{x}passed"): "failed", (x, x, x): "passed"}}
    page = _Page(g.build_page(g.summarize(run, cases, x, None, last), [x, x], x))
    plain = _page_of(*_busy_run()[:2], **_busy_run()[2])

    def used(page):
        return {(element.tag, name) for element in page for name in ["", *element.attributes]}

    assert used(page) <= used(plain) | {("p", "class")}
    assert {element.tag for element in page} & {"script", "img", "a"} == {"a"}
    for element in page:
        assert not any(name.startswith("on") for name in element.attributes)
        if "href" in element.attributes:
            assert re.fullmatch(r"#s\d+", element.attributes["href"])
        assert x not in element.attributes.values() or element.tag == "svg"
    seen = " ".join(x.split())
    assert page.text.count(seen) > 50
    [steps] = [p for p in page.all("p") if p.text.startswith("Steps") and p.text.endswith(seen)][:1]
    assert len(steps.all("br")) == 1 + 2


def test_everything_that_a_project_can_choose_is_on_the_page_as_text(tmp_path):
    """The same with real files: whatever they contain, the page has only its own elements."""
    project = _Project(tmp_path / 'a"><b>folder')
    unit = project.unit.rename(project.root / 'web"><i>x')
    project.unit, project.results, project.page = unit, unit / "test/results", unit / "test/results/report.html"
    project.results.mkdir(parents=True)
    root = ET.Element("testsuite")
    for tag_, attributes, text in (("failure", {"message": _HOSTILE, "type": _HOSTILE}, _HOSTILE), ("skipped", {"message": _HOSTILE}, "")):
        ET.SubElement(ET.SubElement(root, "testcase", classname=_HOSTILE, name=_HOSTILE), tag_, attributes).text = text
    ET.ElementTree(root).write(project.results / "unit.xml", encoding="utf-8")
    cell = _HOSTILE.replace("|", "\\|")
    (unit / "test/cases/all.md").write_text(
        "| ID | Module | Feature | Priority | Steps | Status |\n|---|---|---|---|---|---|\n"
        f"| {A} | {cell} | {cell} | P0 | {cell} | passed ({cell} 2026-01-02) |\n", encoding="utf-8")
    config = {"test_suites": [{"name": _HOSTILE, "layer": _HOSTILE, "test_type": _HOSTILE, "results_file": "test/results/unit.xml"},
                              {"name": _HOSTILE, "results_file": _HOSTILE}]}
    (unit / "test/.report-config.json").write_text(json.dumps(config), encoding="utf-8")
    done = project.sh('python test/scripts/gen_report.py --version "$X" --author "$X"', X=_HOSTILE)
    assert done.returncode == 1 and "Traceback" not in done.stderr, done.stderr
    page = project.report()
    assert {element.tag for element in page} <= {element.tag for element in _page_of(*_busy_run()[:2], **_busy_run()[2])} | {"page"}
    assert page.all("title")[0].text.endswith('web"><i>x') and page.text.count("<script>alert(1)</script>") > 12
    assert "\u202e" not in done.stdout


def test_name_that_runs_from_right_to_left_does_not_move_our_words():
    name = "\u0645\u0631\u062d\u0628\u0627"
    tests = [_test_of(status, *ids, name=f"{name} {status}", classname=name, suite=name, message="x")
             for status in ("failed", "skipped", "passed") for ids in ((), (A,), (C,))]
    run = _run_of(*tests, suites=[_suite_of(name, tests, layer=name, type=name), _suite_of(name, problem="x")])
    cases = [g.Case(tc_id, name, name, "P0", name, name, by_hand=status, retired=tc_id == C,
                    note="x", tested_on=date(2026, 1, 2)) for tc_id, status in ((A, ""), (B, "failed"), (C, ""))]
    page = _page_of(run, cases, last={"timestamp": "x", "tests": {(name, name, name): "passed"}})
    alone = [element for element in page if any(isinstance(child, str) and name in child for child in element.children)]
    assert len(alone) > 40 and {element.tag for element in alone} == {"bdi"}


def test_page_is_one_file_that_loads_and_runs_nothing():
    run, cases, more = _busy_run()
    page = _page_of(run, cases, **more)
    [policy] = [meta.attributes["content"] for meta in page.all("meta") if "http-equiv" in meta.attributes]
    [style] = page.all("style")
    digest = base64.b64encode(hashlib.sha256("".join(style.children).encode()).digest()).decode()
    assert policy == f"default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{digest}'"
    assert not re.search(r"url\(|@import|expression", "".join(style.children))
    assert {"script", "link", "img", "iframe", "form", "base"}.isdisjoint(element.tag for element in page)
    assert not any({"style", "src"} & set(element.attributes) for element in page)
    assert page.source.startswith("<!doctype html>\n<html lang=\"en\">")


def test_page_can_be_used_without_seeing_it():
    run, cases, more = _busy_run()
    page = _page_of(run, cases, **more)
    levels = [int(element.tag[1]) for element in page if re.fullmatch(r"h\d", element.tag)]
    assert levels[0] == 1 and levels.count(1) == 1
    assert all(after <= before + 1 for before, after in zip(levels, levels[1:]))
    targets = [element.attributes["id"] for element in page if "id" in element.attributes]
    assert len(targets) == len(set(targets))
    links = [link.attributes["href"].removeprefix("#") for link in page.all("a")]
    assert len(links) == len(page.reasons) and set(links) <= set(targets)
    for link in page.all("a"):  # a reason leads to the section that names what it is about
        [target] = [element for element in page if element.attributes.get("id") == link.attributes["href"][1:]]
        [reason] = [reason for reason in page.reasons if reason.startswith(link.text)]
        assert reason.removeprefix(link.text + ": ").split(", ")[0].split(" (")[0].split(" in ")[0] in target.text
    for table in page.all("table"):
        heads = table.all("th")
        assert heads and all(head.attributes == {"scope": "col"} for head in heads)
        assert all(len(row.all("td")) == len(heads) for row in table.all("tr") if row.all("td"))
    for status in page.all("span", "status"):  # a sign and a word, not only a color
        assert re.fullmatch(r"[✕!–○✓] (failed|blocked|skipped|not tested|passed)", status.text)
        assert [sign.text for sign in status if "aria-hidden" in sign.attributes] == [status.text[0]]


# ── The whole script ──────────────────────────────────────────────────────────

_REPORT = "python test/scripts/gen_report.py"


def test_page_and_terminal_say_the_same(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit"], unit={"coverage_file": "test/results/coverage.xml"})
    project.set_outcomes({"unit": {A: True, B: '<failure message="no money"/>', "helper": True}})
    (project.tmp / "written/coverage.xml").write_text('<coverage lines-covered="8" lines-valid="10"/>')
    done = project.sh("make report-run", )
    assert done.returncode != 0
    page = project.report()
    assert page.verdict in done.stdout and "Report: test/results/report.html" in done.stdout
    for reason in (f"1 P0 case failed: {B} login {B}", f"1 P0 case is not tested: {C} login {C}"):
        assert reason in page.reasons and reason in done.stdout
    assert "Cases: 3 (1 failed, 1 not tested, 1 passed), and 0 retired, from test/cases/all.md" in done.stdout
    assert "Tests: 3 (1 failed, 2 passed)" in done.stdout and "Line coverage: 80.0 % (8 of 10 lines)" in done.stdout
    assert f"failed: {B} (web) [{B}]: no money" in done.stdout
    assert page.all("h1")[0].text == "Test report: web"
    assert re.search(r"\d{4}-\d\d-\d\d \d\d:\d\d[+-]\d\d:\d\d", page.all("header")[0].text)


def test_command_that_fails_although_its_tests_passed_is_named(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit"], unit={"command": "sh run_tests.sh && exit 3"})
    project.set_outcomes({"unit": {A: True, B: True, C: True}})
    assert project.sh(_RUN_TESTS.replace("python", "mkdir -p test/results; python", 1)).returncode == 1
    page = project.report()
    assert (page.verdict, page.reasons) == ("Not ready for release", ["1 test command failed, but none of its tests: unit"])
    assert "unit: its command failed, but none of its tests" in page.section("Suites without results").text


def test_report_says_which_version_was_tested_and_by_whom(tmp_path):
    project = _Project(tmp_path)
    project.sh(f"{_REPORT} --version v7 --author 'Kim Lee'")
    assert project.report().all("header")[0].text.endswith("· v7 · Kim Lee")


def test_terminal_and_version_with_characters_that_cannot_be_written(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {"schließt ✓": False}})
    project.sh("make test")
    done = project.sh(f"{_REPORT} --version $'v\\xff'", PYTHONIOENCODING="ascii")
    assert "schlie?t ?" in done.stdout and "Traceback" not in done.stderr
    assert "schließt ✓" in project.report().text


def test_terminal_shortens_a_long_list_of_failures(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {f"test {n}": False for n in range(25)}})
    done = project.sh("make report-run")
    assert len(re.findall(r"^  failed: test \d+ \(web\)$", done.stdout, re.M)) == 20
    assert "  and 5 more\n" in done.stdout


def test_wrong_case_file_stops_the_script_before_the_tests(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True}})
    project.sh("make test")
    project.write_cases(f"{_HEAD}| {A} | web | login | high | |\n| {B} | web | login | P0 | done |\n")
    (project.tmp / "found-by-the-tests").unlink()
    done = project.sh(_RUN_TESTS)
    assert done.returncode == 1 and "Traceback" not in done.stderr
    assert "test/cases/all.md" in done.stderr and "line 3: " in done.stderr and "line 4: " in done.stderr
    assert not (project.tmp / "found-by-the-tests").exists() and (project.results / "unit.xml").exists()
    assert not project.page.exists()


@pytest.mark.parametrize("command, needs_it", [
    ("", False), ("--next-id", True), ("--validate-matrix matrix.md", True),
    ("--run-tests --validate-matrix matrix.md --matrix-drift-gate fail", True)])
def test_project_without_a_case_file(command, needs_it, tmp_path):
    project = _Project(tmp_path)
    project.case_file.unlink()
    project.set_outcomes({"unit": {"helper": True}})
    project.sh("make test")
    done = project.sh(f"{_REPORT} {command}")
    assert (done.returncode, "The case file test/cases/all.md does not exist" in done.stderr) == (int(needs_it), needs_it)
    if not needs_it:
        assert project.report().verdict == "All tests passed"
        assert "there is no case file test/cases/all.md" in done.stdout
    # A file that the config names has to exist, always.
    project.configure(["unit"], cases_file="docs/cases.md")
    done = project.sh(f"{_REPORT} {command}")
    assert done.returncode == 1 and "The case file docs/cases.md does not exist" in done.stderr
    assert not project.page.exists()


def test_config_can_name_another_case_file(tmp_path):
    project = _Project(tmp_path)
    project.case_file.rename(project.unit / "cases.md")
    project.configure(["unit"], cases_file="cases.md")
    project.set_outcomes({"unit": {A: True, B: True, C: True}})
    assert "from cases.md" in project.sh("make report-run").stdout
    assert project.report().verdict == "Ready for release"


@pytest.mark.parametrize("key", ["base_token", "table_id", "folder_token", "report_doc_url"])
def test_config_for_feishu_stops_the_script(key, tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True, C: True}})
    project.configure(["unit"], **{key: ""})
    assert project.sh(_RUN_TESTS.replace("python", "mkdir -p test/results; python", 1)).returncode == 0
    project.configure(["unit"], **{key: "x"})
    (project.tmp / "found-by-the-tests").unlink()
    for command in ("--run-tests", "--next-id", "--validate-matrix matrix.md"):
        done = project.sh(f"{_REPORT} {command}")
        assert done.returncode == 1 and key in done.stderr and "--inventory-md" in done.stderr
    assert not (project.tmp / "found-by-the-tests").exists() and not project.page.exists()


@pytest.mark.parametrize("text", [
    None, "{", "[]", '{"test_suites": ["unit"]}', '{"test_suites": {}}', '{"test_suites": 1}', '{"cases_file": 1}',
    '{"test_suites": [{"name": "unit", "results_file": 1}]}', '{"test_suites": [{"name": "unit", "command": ["make"]}]}'])
def test_config_that_cannot_be_used_is_named(text, tmp_path):
    project = _Project(tmp_path)
    config = project.unit / "test/.report-config.json"
    config.unlink() if text is None else config.write_text(text)
    done = project.sh(f"{_REPORT} --config test/.report-config.json")
    assert done.returncode == 1 and "test/.report-config.json" in done.stderr and "Traceback" not in done.stderr


@pytest.mark.parametrize("option", [
    "--init", "--bitable-url x", "--as bot", "--source CI", "--dry-run", "--detect-orphans", "--unfreeze TC-A-1",
    "--unfreeze-reason x", "--diff-md x", "--inventory", "--inventory-md", "--pr-summary", "--next-id --run-tests"])
def test_option_that_is_gone_is_refused(option, tmp_path):
    project = _Project(tmp_path)
    project.results.mkdir(parents=True)
    project.page.write_text("old")
    done = project.sh(f"{_REPORT} {option}")
    assert done.returncode == 2 and "usage:" in done.stderr
    assert project.page.read_text() == "old"


def test_other_commands_do_not_touch_the_page(tmp_path):
    project = _Project(tmp_path)
    (project.unit / "matrix.md").write_text(f"| module | unit |\n|---|---|\n| web | {A}, {B}, {C} |\n")
    project.set_outcomes({"unit": {A: True, B: True, C: True}})
    project.sh("make report-run")
    page = project.page.read_bytes()
    for command in ("--next-id", "--validate-matrix matrix.md", "--validate-matrix ''",
                    "--run-tests --validate-matrix matrix.md --matrix-drift-gate fail"):
        done = project.sh(f"{_REPORT} {command}")
        assert done.returncode == 0, done.stderr
        assert project.page.read_bytes() == page
    assert "TC-WEB-004" in project.sh(f"{_REPORT} --next-id").stdout


def test_old_page_that_cannot_be_deleted_stops_the_script(tmp_path):
    project = _Project(tmp_path)
    (project.page / "x").mkdir(parents=True)  # a folder: unlink does not delete it
    project.set_outcomes({"unit": {A: True}})
    done = project.sh(_RUN_TESTS)
    assert done.returncode == 1 and "Could not delete the old report test/results/report.html" in done.stderr
    assert not (project.tmp / "found-by-the-tests").exists()


@pytest.mark.parametrize("moment, message", [
    ("before", "Could not delete the old report"), ("during", "Could not write the report")])
def test_page_that_cannot_be_written_is_an_error(moment, message, tmp_path):
    project = _Project(tmp_path)
    block = "mkdir -p test/results/report.html"
    project.configure(["unit"], unit={"results_file": "unit.xml", "command": "echo '<testsuite/>' > unit.xml" + (
        f"; {block}" if moment == "during" else "")})
    if moment == "before":
        project.sh(block)
    done = project.sh(_RUN_TESTS)
    assert done.returncode == 1 and f"{message} test/results/report.html" in done.stderr
    assert "Traceback" not in done.stderr


@pytest.mark.parametrize("layer", ["", "unit", "smoke"])
def test_suite_without_a_results_file_fails_the_run_like_the_page(layer, tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True, C: True}})
    assert project.sh("make report-run").returncode == 0
    before = (project.results / "last-run.json").read_text(encoding="utf-8")
    project.configure(["unit", "smoke"], smoke={"layer": layer, "results_file": "", "command": "true"})
    done = project.sh("make report-run")
    assert done.returncode != 0 and project.report().verdict == "Not ready for release"
    assert (project.results / "last-run.json").read_text(encoding="utf-8") == before


def test_first_run_without_a_test_leaves_nothing_to_compare(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {}})
    project.sh("make report-run")
    project.set_outcomes({"unit": {A: True}})
    project.sh("make report-run")
    assert "Since the last run" not in project.report().text


def test_failed_cases_and_tests_are_listed_by_priority(tmp_path):
    project = _Project(tmp_path)
    project.write_cases(f"""{_HEAD}| {A} | web | a | P1 | |
| {B} | web | b | P1 | blocked (no phone, 2026-01-02) |
| {C} | web | c | P0 | failed (Alex, 2026-01-02) |
""")
    project.set_outcomes({"unit": {A: False, "no case": False}})
    project.sh("make report-run")
    text = project.report().section("Failed and blocked").text
    places = [text.index(name) for name in (C, "no case", A, B)]
    assert places == sorted(places), text


def test_id_that_a_test_has_twice_is_shown_once(tmp_path):
    project = _Project(tmp_path)
    twice = f'<properties><property name="tc" value="{A}"/></properties>'
    project.set_outcomes({"unit": {A: twice}})
    project.sh("make report-run")
    assert project.report().section("All tests by suite").text.count(A) == 2  # the test has the name of its case


def test_exit_code_does_not_wait_for_cases_that_nobody_has_tested(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True}})
    assert project.sh("make report-run").returncode == 0
    assert project.report().verdict == "Not ready for release"


# ── Comparison with the last run ──────────────────────────────────────────────

def test_snapshot_keeps_tests_apart_that_have_the_same_name():
    tests = [_test_of("failed", name="a"), _test_of("passed", name="a"), _test_of("passed", name="a", suite="api")]
    assert g._statuses_by_test(tests) == {("unit", "web", "a"): "failed", ("api", "web", "a"): "passed"}


def test_snapshot_of_another_version_or_a_damaged_one_is_ignored(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert g.load_last_run() == {}
    g.save_last_run("1", "monday", {("unit", "web", "a"): "passed"})
    assert g.load_last_run("2") == {"timestamp": "monday", "tests": {("unit", "web", "a"): "passed"}}
    good = json.loads(g.LAST_RUN.read_text(encoding="utf-8"))
    for text in ("{", "[]", "null", json.dumps({**good, "schema_version": 2}), json.dumps({**good, "tests": [["a"]]}),
                 json.dumps({"schema_version": 2, "timestamp": "x", "linked": {A: "通过"}})):
        g.LAST_RUN.write_text(text, encoding="utf-8")
        assert g.load_last_run() == {}, text


def test_same_run_is_known_by_its_files_and_their_times(tmp_path):
    results = tmp_path / "unit.xml"
    suites = [{"results_file": str(results)}, {"results_file": None}, {}]
    assert g._run_id(suites) == ""
    names = set()
    for seconds, content in ((1, "a"), (2, "a"), (2, "b")):
        results.write_text(content)
        os.utime(results, (seconds, seconds))
        assert g._run_id(suites) == g._run_id(suites)
        names.add(g._run_id(suites))
    assert len(names) == 3


def test_run_without_a_single_test_does_not_replace_the_last_run(tmp_path):
    project = _Project(tmp_path)
    for tests in ({A: False, B: True}, {}, {A: True, B: True}):
        project.set_outcomes({"unit": tests})
        project.sh("make report-run")
    assert project.changes(_FIXED) == [A]


def test_snapshot_that_cannot_be_saved_is_reported(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    g.LAST_RUN.mkdir(parents=True)
    g.save_last_run("1", "monday", {})
    assert "Could not save" in capsys.readouterr().err


# ── run_pytestless.py: the runner for machines without pytest ─────────────────

def _run_without_pytest(sample, code):
    sample.write_text(code, encoding="utf-8")
    return subprocess.run([sys.executable, str(_REFERENCES / "run_pytestless.py"), str(sample)],
                          capture_output=True, text=True, encoding="utf-8")


def test_runner_without_pytest_returns_to_the_folder_it_came_from(tmp_path):
    done = _run_without_pytest(
        tmp_path / "test_sample.py",
        "import os\n"
        "BEFORE = os.getcwd()\n"
        "def test_changes_the_folder_twice(monkeypatch, tmp_path):\n"
        "    for name in ('first', 'second'):\n"
        "        (tmp_path / name).mkdir()\n"
        "        monkeypatch.chdir(tmp_path / name)\n"
        "        assert os.path.samefile(os.getcwd(), tmp_path / name)\n"
        "def test_changes_are_undone_before_the_folder_is_deleted(monkeypatch, tmp_path):\n"
        "    class Target:\n"
        "        value = 'old'\n"
        "        def __setattr__(self, name, value):\n"
        "            assert tmp_path.exists()\n"
        "    monkeypatch.setattr(Target(), 'value', 'new')\n"
        "def test_is_back():\n"
        "    assert os.getcwd() == BEFORE\n")
    assert "passed=3 failed=0" in done.stdout, done.stderr


def test_runner_without_pytest_skips_a_test_that_calls_skip(tmp_path):
    done = _run_without_pytest(
        tmp_path / "test_sample.py",
        "import pytest\n"
        "def test_needs_a_tool():\n"
        "    try:\n"
        "        pytest.skip('needs Go')\n"
        "    except Exception:\n"
        "        assert False, 'pytest does not let a test catch the skip like this'\n"
        "def test_other():\n"
        "    pass\n")
    assert "SKIP test_needs_a_tool: needs Go" in done.stdout, done.stderr
    assert "passed=1 failed=0 skipped=1" in done.stdout
    assert done.returncode == 0


def test_runner_without_pytest_knows_everything_used_here():
    import run_pytestless
    code = Path(__file__).read_text(encoding="utf-8")
    for name, stand_in in {"capsys": run_pytestless.CaptureFixture, "monkeypatch": run_pytestless.MonkeyPatch,
                           "pytest": run_pytestless.pytest_stub()}.items():
        used = set(re.findall(rf"\b{name}\.(\w+)", code)) - {"ini"}  # pytest.ini is a file
        assert used, name
        assert used <= set(dir(stand_in)), name


def test_runner_without_pytest_can_start_every_test_of_this_file():
    # In a process of its own, because the stand-in takes the place of pytest there.
    done = subprocess.run([sys.executable, "-c", """
import functools, pathlib, sys
import run_pytestless as runner
sys.modules["pytest"] = runner.pytest_stub()
for _, test in runner.iter_tests(runner.load_module(pathlib.Path("test_gen_report.py").resolve())):
    @functools.wraps(test)
    def empty(**fixtures):
        pass
    for _, params in runner.expand_cases(test):
        runner.call_test(empty, params)
"""], cwd=_REFERENCES, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
