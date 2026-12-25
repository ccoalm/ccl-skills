"""Pytest suite for gen_report.py — covers pure functions that do not touch
lark-cli/Bitable/Feishu (those need subprocess mocking and live in a follow-up).

Run from this directory:
    pytest test_gen_report.py -q

Or from the repo root:
    pytest <skill-dir>/references/test_gen_report.py -q
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import gen_report as g  # noqa: E402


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


# ── Truncate 信息流转 ─────────────────────────────────────────────────────────

def test_truncate_info_default_keeps_100(monkeypatch):
    monkeypatch.delenv("TC_INFO_KEEP", raising=False)
    info = "\n".join(f"[u {i}] line {i}" for i in range(150))
    out = g._truncate_info(info)
    lines = out.split("\n")
    assert len(lines) == 100
    assert lines[0] == "[u 50] line 50"
    assert lines[-1] == "[u 149] line 149"


def test_truncate_info_unbounded_when_zero(monkeypatch):
    monkeypatch.setenv("TC_INFO_KEEP", "0")
    info = "\n".join(f"line {i}" for i in range(5000))
    out = g._truncate_info(info)
    assert len(out.split("\n")) == 5000  # unbounded


def test_str_handles_rich_text_segments():
    # Bitable rich-text list of segments
    assert g._str([{"type": "text", "text": "Hello "}, {"type": "text", "text": "world"}]) == "Hello world"


def test_str_handles_string_list():
    assert g._str(["alpha", "beta"]) == "alphabeta"


def test_str_handles_select_option_dict():
    assert g._str({"name": "P0"}) == "P0"


def test_str_handles_scalar_and_empty():
    assert g._str("plain") == "plain"
    assert g._str("") == ""
    assert g._str(None) == ""
    assert g._str(42) == "42"


def test_truncate_info_honors_env(monkeypatch):
    monkeypatch.setenv("TC_INFO_KEEP", "5")
    info = "\n".join(f"e{i}" for i in range(10))
    assert g._truncate_info(info).split("\n") == ["e5", "e6", "e7", "e8", "e9"]


def test_truncate_info_short_unchanged(monkeypatch):
    monkeypatch.delenv("TC_INFO_KEEP", raising=False)
    info = "a\nb\nc"
    assert g._truncate_info(info) == "a\nb\nc"


def test_truncate_info_invalid_env_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("TC_INFO_KEEP", "not-a-number")
    info = "\n".join(str(i) for i in range(200))
    assert len(g._truncate_info(info).split("\n")) == 100


# ── JUnit status mapping ──────────────────────────────────────────────────────

import xml.etree.ElementTree as ET  # noqa: E402


def _testcase(name="t", classname="m", inner_xml=""):
    return ET.fromstring(f'<testcase classname="{classname}" name="{name}">{inner_xml}</testcase>')


@pytest.mark.parametrize("reason,expected", [
    ("requires linux", "阻塞"),
    ("needs docker", "阻塞"),
    ("no device available", "阻塞"),
    ("service unavailable", "阻塞"),
    ("credential not set", "阻塞"),
    ("excluded for this iteration", "跳过"),
    ("deprecated feature", "跳过"),
    ("manually disabled", "跳过"),
])
def test_junit_status_skip_heuristic(reason, expected):
    el = _testcase(inner_xml=f'<skipped message="{reason}"/>')
    assert g._junit_status(el) == expected


def test_junit_status_failure():
    assert g._junit_status(_testcase(inner_xml="<failure>x</failure>")) == "失败"


def test_junit_status_error():
    assert g._junit_status(_testcase(inner_xml="<error>x</error>")) == "失败"


def test_junit_status_pass():
    assert g._junit_status(_testcase()) == "通过"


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
     [("a.test.ts", "login")], {"TC-1": "通过", "TC-2": "通过"}),
    ([_link("a.test.ts::row", "TC-1")] * 2,
     [("a.test.ts", "row"), ("a.test.ts", "row", "failure")], {"TC-1": "失败"}),
    ([_link("a.test.ts::login", "TC-1", root="/work/web"), _link("a.test.ts::login", "TC-1", root="/work/admin")],
     [[("a.test.ts", "login")], [("a.test.ts", "login", "failure")]], {"TC-1": "失败"}),
    ([_link("tests/test_a.py::test_login", "TC-1")],
     [("tests.test_a", "test_login", "failure"), ("tests.test_a", "test_login", "error")], {"TC-1": "失败"}),
    ([_link("tests/test_a.py::test_login", "TC-1")],
     [("tests.test_a", "test_login"), ("tests.test_a", "test_login", "failure")], {"TC-1": "失败"}),
    ([_link("tests/test_a.py::test_login", "TC-1", root="/work/web"),
      _link("tests/test_a.py::test_login", "TC-1", root="/work/admin")],
     [[("tests.test_a", "test_login")], [("tests.test_a", "test_login", "failure")]], {"TC-1": "失败"}),
    ([_link("a.test.ts::login", "TC-1")], [("a.test.ts", " login")], {"TC-1": "通过"}),
    ([_link("a.test.ts::two\nlines\r\nand a\ttab", "TC-1")], [("a.test.ts", "two lines and a tab")], {"TC-1": "通过"}),
    ([_link("a.test.ts::Auth\u2028login", "TC-1")], [("a.test.ts", "Auth\u2028login")], {"TC-1": "通过"}),
    ([_link("a.test.ts::login", "TC-1", root=["/work/shop"])], [("a.test.ts", "login")], {"TC-1": "通过"}),
    ([_link("a.test.ts::reads b_test.dart::login", "TC-1"), _link("a.test.ts::reads b_test.dart::login", "TC-2")],
     [("a.test.ts", "reads b_test.dart::login")], {"TC-1": "通过", "TC-2": "通过"}),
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
    assert (found["linked"], found["lost_links"]) == ({"TC-1": "通过", "TC-2": "失败"}, [])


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
    assert found["linked"] == {"TC-1": "通过"}
    assert found["lost_links"] == [{"test": "links.jsonl:3", "tc_ids": [], "found": 0}]


def test_links_file_that_cannot_be_read_is_reported(tmp_path, monkeypatch):
    (tmp_path / "tc-map.jsonl").mkdir()
    monkeypatch.setenv("TC_SIDECAR", str(tmp_path / "tc-map.jsonl"))
    assert g.collect_results([])["lost_links"] == [{"test": "tc-map.jsonl", "tc_ids": [], "found": 0}]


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
     {"TC-1": "通过", "TC-2": "失败"}),
    ([_link("test/a_test.dart::login", "TC-1", root="/work/api"), _link("test/a_test.dart::login", "TC-1", root="/work/app")],
     {"TC-1": "失败"}),
])
def test_tests_of_dart_and_flutter_with_the_same_name_are_told_apart(links, linked, tmp_path, monkeypatch):
    found = _collect(tmp_path, monkeypatch, links, dart=[("test.a", "login")], flutter=[(".work.app.test.a", "login", "failure")])
    assert (found["linked"], found["lost_links"]) == (linked, [])


def test_links_of_two_folders_can_get_lost_for_different_reasons(tmp_path, monkeypatch):
    links = [_link("test/a_test.dart::login", "TC-1", root=folder) for folder in ("/work/web", "/work/app")]
    found = _collect(tmp_path, monkeypatch, links, flutter=[(".work.web.test.a", "login")] * 2)
    assert [link["found"] for link in found["lost_links"]] == [2, 0]


@pytest.mark.parametrize("links, linked", [(1, {}), (2, {"TC-1": "通过"})])
def test_python_link_does_not_count_for_the_same_test_in_another_folder(links, linked, tmp_path, monkeypatch):
    # Two folders with the same tests/test_a.py write one result file each.
    result = [("tests.test_a", "test_login")]
    found = _collect(tmp_path, monkeypatch, [_link("tests/test_a.py::test_login", "TC-1", root=f"/work/{folder}")
                                             for folder in range(links)], web=result, admin=result)
    assert found["linked"] == linked


def test_result_file_that_belongs_to_two_suites_has_each_test_only_once(tmp_path, monkeypatch):
    _collect(tmp_path, monkeypatch, [_link("a.test.ts::login", "TC-1")], unit=[("a.test.ts", "login")])
    found = g.collect_results([{"name": name, "results_file": str(tmp_path / "unit.xml")} for name in ("a", "b")])
    assert (found["linked"], found["untracked"], found["lost_links"]) == ({"TC-1": "通过"}, [], [])


def test_result_can_name_its_own_cases(tmp_path):
    j = tmp_path / "j.xml"
    j.write_text("""<testsuite><testcase classname="a.spec.ts" name="login"><properties>
  <property name="tc" value="TC_SY_001"/><property name="tc" value="TC-SY-002"/>
  <property name="owner" value="TC-SY-003"/>
</properties><failure/></testcase><testcase classname="a.spec.ts" name="other"><properties>
  <property name="tc"/><property name="tc" value=""/><property name="tc" value=" "/>
</properties></testcase></testsuite>""")
    out = g.parse_junit(str(j), [])
    assert out["linked"] == {"TC-SY-001": "失败", "TC-SY-002": "失败"}
    assert [test["name"] for test in out["untracked"]] == ["other"]


def test_parse_junit_sidecar_match_by_pytest_nodeid(tmp_path):
    j = tmp_path / "j.xml"
    j.write_text("""<?xml version="1.0"?>
<testsuites>
  <testsuite name="s">
    <testcase classname="tests.test_auth" name="test_login"/>
    <testcase classname="pkg" name="TestBulk"><failure>x</failure></testcase>
  </testsuite>
</testsuites>
""")
    out = g.parse_junit(str(j), [_link("tests/test_auth.py::test_login", "TC-SY-001"),
                                 _link("pkg::TestBulk", "TC-SY-002")])
    assert out == {
        "linked": {"TC-SY-001": "通过", "TC-SY-002": "失败"},
        "untracked": [],
    }


def test_parse_junit_untracked(tmp_path):
    j = tmp_path / "j.xml"
    j.write_text("""<?xml version="1.0"?>
<testsuite name="s">
  <testcase classname="m" name="orphan_test"/>
  <testcase classname="m" name="another"><failure>x</failure></testcase>
</testsuite>""")
    out = g.parse_junit(str(j), [])
    assert out["linked"] == {}
    assert {u["name"] for u in out["untracked"]} == {"orphan_test", "another"}
    assert {u["status"] for u in out["untracked"]} == {"通过", "失败"}


def test_parse_junit_pessimistic_merge_within_suite(tmp_path):
    j = tmp_path / "j.xml"
    j.write_text("""<?xml version="1.0"?>
<testsuite name="s">
  <testcase classname="m" name="a"/>
  <testcase classname="m" name="b"><failure>x</failure></testcase>
</testsuite>""")
    out = g.parse_junit(str(j), [_link("m::a", "TC-X-001"), _link("m::b", "TC-X-001")])
    assert out["linked"] == {"TC-X-001": "失败"}


def test_parse_junit_missing_file_returns_empty(capsys):
    out = g.parse_junit("/nonexistent/path.xml", [])
    assert out == {"linked": {}, "untracked": []}


def test_parse_junit_malformed_xml_returns_empty(tmp_path, capsys):
    j = tmp_path / "truncated.xml"
    j.write_text('<?xml version="1.0"?><testsuite name="s"><testcase name="t1"')
    out = g.parse_junit(str(j), [])
    assert out == {"linked": {}, "untracked": []}
    assert "truncated.xml" in capsys.readouterr().err

    bad_enc = tmp_path / "bad_enc.xml"
    bad_enc.write_text('<?xml version="1.0" encoding="unknown-encoding-999"?><testsuite/>')
    out_enc = g.parse_junit(str(bad_enc), [])
    assert out_enc == {"linked": {}, "untracked": []}
    assert "bad_enc.xml" in capsys.readouterr().err

    val_enc = tmp_path / "val_enc.xml"
    val_enc.write_text('<testsuite/>')
    orig_et_parse = g.ET.parse
    try:
        g.ET.parse = lambda _p: (_ for _ in ()).throw(ValueError("multi-byte encodings are not supported"))
        out_val = g.parse_junit(str(val_enc), [])
        assert out_val == {"linked": {}, "untracked": []}
        assert "val_enc.xml" in capsys.readouterr().err
        r_val = g.collect_results([{"name": "val-enc", "results_file": str(val_enc)}])
        assert r_val["parsed_suites"] == 0
        assert r_val["missing_files"] == [str(val_enc)]
    finally:
        g.ET.parse = orig_et_parse

    ns_xml = tmp_path / "namespaced_junit.xml"
    ns_xml.write_text(
        '<?xml version="1.0"?>'
        '<testsuite xmlns="urn:junit:schema" name="ns">'
        '<testcase classname="m" name="t_fail"><failure>boom</failure></testcase>'
        '</testsuite>'
    )
    r_ns = g.collect_results([{"name": "ns-suite", "results_file": str(ns_xml)}])
    assert r_ns["parsed_suites"] == 0
    assert r_ns["missing_files"] == [str(ns_xml)]

    nested_ns_xml = tmp_path / "nested_ns_junit.xml"
    nested_ns_xml.write_text(
        '<?xml version="1.0"?><testsuites>'
        '<testsuite xmlns="urn:junit:schema" name="ns">'
        '<testcase classname="m" name="t_fail"><failure>boom</failure></testcase>'
        '</testsuite></testsuites>'
    )
    r_nested_ns = g.collect_results([{"name": "nested-ns", "results_file": str(nested_ns_xml)}])
    assert r_nested_ns["parsed_suites"] == 0
    assert r_nested_ns["missing_files"] == [str(nested_ns_xml)]

    attr_ns_xml = tmp_path / "attr_ns_junit.xml"
    attr_ns_xml.write_text(
        '<?xml version="1.0"?><testsuite name="s">'
        '<testcase xmlns:ns="urn:junit:attr" ns:name="t_fail" classname="m"><failure>boom</failure></testcase>'
        '</testsuite>'
    )
    r_attr_ns = g.collect_results([{"name": "attr-ns", "results_file": str(attr_ns_xml)}])
    assert r_attr_ns["parsed_suites"] == 0
    assert r_attr_ns["missing_files"] == [str(attr_ns_xml)]

    cov_xml = tmp_path / "cov_as_junit.xml"
    cov_xml.write_text('<?xml version="1.0"?><coverage line-rate="0.9"/>')
    r_cov = g.collect_results([{"name": "cov-mistake", "results_file": str(cov_xml)}])
    assert r_cov["parsed_suites"] == 0
    assert r_cov["missing_files"] == [str(cov_xml)]

    empty_suite = tmp_path / "empty_suite.xml"
    empty_suite.write_text('<?xml version="1.0"?><testsuite name="empty" tests="0"/>')
    r_empty = g.collect_results([{"name": "empty-ok", "results_file": str(empty_suite)}])
    assert r_empty["parsed_suites"] == 1
    assert r_empty["missing_files"] == []


def test_collect_results_corrupt_junit_xml_records_infra_missing_and_preserves_baseline(tmp_path, monkeypatch, capsys):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-UNIT-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    lr_path = tmp_path / "lr.json"
    monkeypatch.setenv("TC_LAST_RUN", str(lr_path))
    baseline_bytes = json.dumps({
        "schema_version": g.LAST_RUN_SCHEMA_VERSION,
        "timestamp": "x", "linked": {"tc::TC-OLD": "通过"},
    }).encode("utf-8")
    lr_path.write_bytes(baseline_bytes)
    valid = tmp_path / "unit.xml"
    valid.write_text('<?xml version="1.0"?><testsuite name="unit"><testcase classname="m" name="t_unit"/></testsuite>')
    corrupt = tmp_path / "corrupt.xml"
    corrupt.write_text('<?xml version="1.0"?><testsuite name="api"><testcase')
    cfg_path = tmp_path / ".report-config.json"
    cfg_path.write_text(json.dumps({
        "base_token": "",
        "table_id": "",
        "report_doc_url": "",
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
    env["TC_LAST_RUN"] = str(lr_path)
    env["GIT_TRACE"] = str(lr_path)
    env["GIT_TRACE2"] = str(lr_path)
    proc = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(cfg_path)],
        capture_output=True, text=True, env=env,
    )
    assert proc.returncode == 1
    assert "corrupt.xml" in proc.stderr
    assert "🚨 基础设施失败" in proc.stdout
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
            capture_output=True, text=True, env=env,
        )
        assert proc_mixed_ns.returncode == 1
        assert "corrupt.xml" in proc_mixed_ns.stderr
        assert "🚨 基础设施失败" in proc_mixed_ns.stdout
        assert lr_path.read_bytes() == baseline_bytes

    ns_only = tmp_path / "ns_only.xml"
    ns_only.write_text(
        '<?xml version="1.0"?><testsuite xmlns="urn:junit" name="ns">'
        '<testcase classname="m" name="t_unit"><failure>boom</failure></testcase>'
        '</testsuite>'
    )
    ns_cfg = tmp_path / "ns-config.json"
    ns_cfg.write_text(json.dumps({
        "base_token": "", "table_id": "", "report_doc_url": "",
        "test_suites": [{"name": "ns", "results_file": str(ns_only)}],
    }))
    proc_ns = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(ns_cfg)],
        capture_output=True, text=True, env=env,
    )
    assert proc_ns.returncode == 1
    assert "🚨 基础设施失败" in proc_ns.stdout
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
        "base_token": "", "table_id": "", "report_doc_url": "",
        "test_suites": excluded_suites,
    }))
    proc_excl = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(excl_cfg)],
        capture_output=True, text=True, env=env,
    )
    assert proc_excl.returncode == 0
    assert "outside matrix gate" in proc_excl.stderr
    assert json.loads(lr_path.read_text(encoding="utf-8"))["linked"] == {"tc::TC-UNIT-001": "通过"}


def test_full_bitable_mode_mixed_corrupt_xml_default_fail_on_preserves_baseline(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    doc_captured = tmp_path / "published-doc.md"
    upsert_captured = tmp_path / "upsert.json"
    lark_stub = bin_dir / "lark-cli"
    lark_stub.write_text(
        "#!/usr/bin/env python3\n"
        "import json, pathlib, sys\n"
        "args = sys.argv[1:]\n"
        "if '+record-list' in args:\n"
        "    print(json.dumps({'data': {"
        "'fields': ['用例ID', '模块', '功能点', '优先级', '状态', '测试层级', '测试类型', '信息流转'], "
        "'data': [['TC-UNIT-001', '核心', '单测', 'P0', '未测试', 'unit', 'api-automation', '[init] ok']], "
        "'record_id_list': ['rec1'], 'has_more': False}}))\n"
        "elif '+record-upsert' in args:\n"
        "    payload = args[args.index('--json') + 1]\n"
        f"    pathlib.Path({str(upsert_captured)!r}).write_text(payload, encoding='utf-8')\n"
        "    print('{}')\n"
        "elif '+update' in args:\n"
        "    md = args[args.index('--markdown') + 1]\n"
        f"    pathlib.Path({str(doc_captured)!r}).write_text(md, encoding='utf-8')\n"
        "    print('{}')\n"
        "else:\n"
        "    print('{}')\n"
    )
    lark_stub.chmod(0o755)
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_unit", "tc_ids": ["TC-UNIT-001"]}\n')
    lr_path = tmp_path / "lr-full.json"
    valid = tmp_path / "unit.xml"
    valid.write_text('<?xml version="1.0"?><testsuite name="unit"><testcase classname="m" name="t_unit"/></testsuite>')
    api_xml = tmp_path / "api-full.xml"
    api_xml.write_text('<?xml version="1.0"?><testsuite name="api"><testcase classname="m" name="t_api"/></testsuite>')
    cfg_path = tmp_path / "full-config.json"
    cfg_path.write_text(json.dumps({
        "base_token": "BAS01234567890",
        "table_id": "tbl123456",
        "report_doc_url": "https://xxx.feishu.cn/docx/DOC123456",
        "test_suites": [
            {"name": "unit", "layer": "unit", "results_file": str(valid)},
            {"name": "api", "layer": "integration", "results_file": str(api_xml)},
        ],
    }))
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["TC_SIDECAR"] = str(sidecar)
    env["TC_LAST_RUN"] = str(lr_path)
    env["GIT_TRACE"] = str(lr_path)
    ok_proc = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(cfg_path)],
        capture_output=True, text=True, env=env,
    )
    assert ok_proc.returncode == 0
    assert json.loads(upsert_captured.read_text(encoding="utf-8"))["状态"] == "通过"
    assert "| 核心 | 1 | 1 |" in doc_captured.read_text(encoding="utf-8")
    assert json.loads(lr_path.read_text(encoding="utf-8"))["linked"] == {"TC-UNIT-001": "通过"}

    baseline_bytes = json.dumps({
        "schema_version": g.LAST_RUN_SCHEMA_VERSION,
        "timestamp": "x", "linked": {"TC-UNIT-001": "通过"},
    }).encode("utf-8")
    lr_path.write_bytes(baseline_bytes)
    for bad_payload in (
        '<?xml version="1.0"?><testsuite name="api"><testcase',
        '<?xml version="1.0"?><testsuite xmlns="urn:junit" name="api"><testcase classname="m" name="t_api"><failure>x</failure></testcase></testsuite>',
        '<?xml version="1.0"?><testsuite name="api"><testcase xmlns:ns="urn:x" ns:name="t_api" classname="m"><failure>x</failure></testcase></testsuite>',
    ):
        api_xml.write_text(bad_payload)
        proc_live = g.subprocess.run(
            [sys.executable, str(Path(g.__file__).resolve()), "--config", str(cfg_path)],
            capture_output=True, text=True, env=env,
        )
        assert proc_live.returncode == 1
        published = doc_captured.read_text(encoding="utf-8")
        assert "| 核心 | 1 | 1 |" in published
        assert "🚨 基础设施失败" in published
        assert "❌ 不建议发布" in published
        assert lr_path.read_bytes() == baseline_bytes

    proc_dry = g.subprocess.run(
        [sys.executable, str(Path(g.__file__).resolve()), "--config", str(cfg_path), "--dry-run"],
        capture_output=True, text=True, env=env,
    )
    assert proc_dry.returncode == 1
    assert "| 核心 | 1 | 0 |" in proc_dry.stdout
    assert "would update 1 TC results" in proc_dry.stderr
    assert "🚨 基础设施失败" in proc_dry.stdout
    assert "❌ 不建议发布" in proc_dry.stdout
    assert lr_path.read_bytes() == baseline_bytes


def test_update_lifecycle_rmw_recipes_reject_direct_info_log_and_missing_ids(monkeypatch):
    doc_path = Path(g.__file__).resolve().parent / "update-lifecycle.md"
    blocks = g.re.findall(r"```python\n(.*?)^```", doc_path.read_text(encoding="utf-8"), flags=g.re.S | g.re.M)
    assert len(blocks) == 4
    ns: dict[str, object] = {}
    exec(compile(blocks[0], "update-lifecycle-b0", "exec"), ns)
    exec(compile(blocks[1], "update-lifecycle-b1", "exec"), ns)
    calls: list[list[str]] = []

    class FakeProc:
        def __init__(self, returncode: int, stdout: str = "", stderr: str = ""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    def fake_run(cmd, **_kw):
        calls.append(list(cmd))
        if "+record-list" in cmd:
            return FakeProc(0, json.dumps({"data": {"items": [
                {"record_id": "rec_1", "fields": {"用例ID": "TC-SY-001", "信息流转": "[init] a"}},
                {"record_id": "rec_3", "fields": {"用例ID": "TC-SY-003", "信息流转": "[init] b"}},
                {"record_id": "rec_7", "fields": {"用例ID": "TC-SY-007", "信息流转": "[init] c"}},
            ]}}))
        return FakeProc(0, "{}")

    monkeypatch.setattr(ns["subprocess"], "run", fake_run)
    ns["BASE_TOKEN"] = "bas_tok"
    ns["TABLE_ID"] = "tbl_id"
    batch_tail = blocks[2].split("\n# Precondition:", 1)[1]
    ns["updates"] = [
        {"用例ID": "TC-SY-001", "状态": "通过", "信息流转追加": "[张三 2026-05-28] 正常追加"},
        {"用例ID": "TC-SY-003", "状态": "失败", "信息流转": "raw overwrite"},
    ]
    with pytest.raises(ValueError, match="信息流转追加"):
        exec(compile("# Precondition:" + batch_tail, "update-lifecycle-b2-direct", "exec"), ns)
    assert [c for c in calls if "+record-upsert" in c] == []

    calls.clear()
    ns["updates"] = [
        {"用例ID": "TC-SY-001", "状态": "通过", "信息流转追加": "[张三 2026-05-28] 正常追加"},
        {"用例ID": "TC-SY-999", "状态": "失败"},
    ]
    with pytest.raises(LookupError, match="TC-SY-999"):
        exec(compile("# Precondition:" + batch_tail, "update-lifecycle-b2-missing", "exec"), ns)
    assert [c for c in calls if "+record-upsert" in c] == []

    calls.clear()
    exec(compile(blocks[2], "update-lifecycle-b2-full", "exec"), ns)
    upsert_payloads = [json.loads(c[c.index("--json") + 1]) for c in calls if "+record-upsert" in c]
    assert len(upsert_payloads) == 3
    assert "[init] a\n[Alex 2026-05-28] test passed" == upsert_payloads[0]["信息流转"]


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

SAMPLE_MD = """# Some doc

Intro text — should be ignored.

| 用例ID | 模块 | 功能点 | 优先级 | 测试层级 | 测试类型 | 前置条件 | 操作步骤 | 预期结果 |
|---|---|---|---|---|---|---|---|---|
| TC-SY-001 | 系统 | 登录 | P0 | e2e | ui-automation | 已注册 | 1. 输入<br>2. 提交 | 跳转 |
| TC-SY-002 | 系统 | 含 \\| 转义 | P1 | contract | api-automation |  |  |  |

Trailing text — ignored.
"""


def test_parse_md_table(tmp_path):
    p = tmp_path / "cases.md"
    p.write_text(SAMPLE_MD)
    rows = g.parse_md_table(str(p))
    assert set(rows) == {"TC-SY-001", "TC-SY-002"}
    assert rows["TC-SY-001"]["操作步骤"] == "1. 输入\n2. 提交"
    assert rows["TC-SY-001"]["测试层级"] == "e2e"
    assert rows["TC-SY-002"]["测试类型"] == "api-automation"
    assert rows["TC-SY-002"]["功能点"] == "含 | 转义"


def test_parse_old_md_table_does_not_invent_new_definition_fields(tmp_path):
    p = tmp_path / "old-cases.md"
    p.write_text(
        "| 用例ID | 模块 | 功能点 | 优先级 | 前置条件 | 操作步骤 | 预期结果 |\n"
        "|---|---|---|---|---|---|---|\n"
        "| TC-OLD-001 | 系统 | 登录 | P0 | 已注册 | 提交 | 跳转 |\n"
    )
    rows = g.parse_md_table(str(p))
    assert "测试层级" not in rows["TC-OLD-001"]
    assert "测试类型" not in rows["TC-OLD-001"]
    assert rows.definition_fields_present == {"模块", "功能点", "优先级", "前置条件", "操作步骤", "预期结果"}


def test_parse_md_table_no_header_warns(tmp_path, capsys):
    p = tmp_path / "x.md"
    p.write_text("no tables here, just prose")
    assert g.parse_md_table(str(p)) == {}
    err = capsys.readouterr().err
    assert "no markdown table header" in err


def test_split_md_row_handles_escape():
    cells = g._split_md_row("| a | b \\| c | d |")
    assert cells == ["a", "b | c", "d"]


def test_md_cell_escapes_pipe_and_newline():
    assert g._md_cell("a|b") == "a\\|b"
    assert g._md_cell("a\nb") == "a<br>b"
    assert g._md_cell("a\r\nb") == "a<br>b"
    assert g._md_cell("") == ""
    assert g._md_cell("plain") == "plain"


def test_md_cell_roundtrip_through_parser():
    # Emit with _md_cell, parse with _split_md_row, original pipe survives
    line = "| " + " | ".join(g._md_cell(c) for c in ["a|x", "b", "c"]) + " |"
    assert g._split_md_row(line) == ["a|x", "b", "c"]


# ── diff_md_vs_bitable ────────────────────────────────────────────────────────

def _rec(tc_id, status="未测试", **fields):
    f = {"用例ID": tc_id, "状态": status, "模块": "", "功能点": "",
         "优先级": "", "测试层级": "", "测试类型": "", "前置条件": "", "操作步骤": "", "预期结果": ""}
    f.update(fields)
    return {"record_id": f"r-{tc_id}", "fields": f}


def test_diff_added_removed_changed_and_deprecated_exclusion():
    md = {
        "TC-1": {"模块": "M", "功能点": "f1", "优先级": "P0", "前置条件": "", "操作步骤": "step", "预期结果": "ok"},
        "TC-2": {"模块": "M", "功能点": "f2", "优先级": "P1", "前置条件": "", "操作步骤": "step", "预期结果": "ok md"},
        "TC-3": {"模块": "M", "功能点": "f3", "优先级": "P2", "前置条件": "", "操作步骤": "", "预期结果": ""},
    }
    records = [
        _rec("TC-1", 模块="M", 功能点="f1", 优先级="P0", 前置条件="", 操作步骤="step", 预期结果="ok"),
        _rec("TC-2", 模块="M", 功能点="f2", 优先级="P1", 前置条件="", 操作步骤="step", 预期结果="ok BITABLE"),
        # TC-3 missing from Bitable → added
        _rec("TC-4", 模块="M", 功能点="f4", 优先级="P0"),  # in Bitable, not md → removed
        _rec("TC-5", status="废弃", 模块="M", 功能点="f5"),  # 废弃 → excluded from removed
    ]
    diff = g.diff_md_vs_bitable(md, records)
    assert [a["tc_id"] for a in diff["added"]] == ["TC-3"]
    assert [r["tc_id"] for r in diff["removed"]] == ["TC-4"]  # TC-5 excluded
    assert [(c["tc_id"], c["field"]) for c in diff["changed"]] == [("TC-2", "预期结果")]


def test_diff_whitespace_normalized():
    md = {"TC-1": {"模块": "M", "功能点": "f", "优先级": "P0", "前置条件": "", "操作步骤": "  a   b\n  c  ", "预期结果": ""}}
    records = [_rec("TC-1", 模块="M", 功能点="f", 优先级="P0", 操作步骤="a b c")]
    diff = g.diff_md_vs_bitable(md, records)
    assert diff["changed"] == []  # whitespace differences ignored


def test_diff_detects_test_layer_and_test_type_changes():
    md = {
        "TC-1": {
            "模块": "M",
            "功能点": "f",
            "优先级": "P0",
            "测试层级": "e2e",
            "测试类型": "ui-automation",
            "前置条件": "",
            "操作步骤": "step",
            "预期结果": "ok",
        }
    }
    records = [
        _rec("TC-1", 模块="M", 功能点="f", 优先级="P0",
             测试层级="contract", 测试类型="api-automation",
             前置条件="", 操作步骤="step", 预期结果="ok")
    ]
    diff = g.diff_md_vs_bitable(md, records)
    assert [(c["tc_id"], c["field"]) for c in diff["changed"]] == [
        ("TC-1", "测试层级"),
        ("TC-1", "测试类型"),
    ]


def test_diff_skips_new_definition_fields_when_old_md_lacks_columns():
    md = g.MdTable({
        "TC-1": {
            "模块": "M",
            "功能点": "f",
            "优先级": "P0",
            "前置条件": "",
            "操作步骤": "step",
            "预期结果": "ok",
        }
    }, definition_fields_present={"模块", "功能点", "优先级", "前置条件", "操作步骤", "预期结果"})
    records = [
        _rec("TC-1", 模块="M", 功能点="f", 优先级="P0",
             测试层级="e2e", 测试类型="ui-automation",
             前置条件="", 操作步骤="step", 预期结果="ok")
    ]
    diff = g.diff_md_vs_bitable(md, records)
    assert diff["changed"] == []


def test_diff_detects_missing_new_fields_when_md_schema_unknown():
    md = {
        "TC-1": {
            "模块": "M",
            "功能点": "f",
            "优先级": "P0",
            "前置条件": "",
            "操作步骤": "step",
            "预期结果": "ok",
        }
    }
    records = [
        _rec("TC-1", 模块="M", 功能点="f", 优先级="P0",
             测试层级="e2e", 测试类型="ui-automation",
             前置条件="", 操作步骤="step", 预期结果="ok")
    ]
    diff = g.diff_md_vs_bitable(md, records)
    assert [(c["tc_id"], c["field"]) for c in diff["changed"]] == [
        ("TC-1", "测试层级"),
        ("TC-1", "测试类型"),
    ]


# ── detect_orphans ────────────────────────────────────────────────────────────

def test_detect_orphans():
    records = [
        _rec("TC-A", status="通过"),
        _rec("TC-B", status="废弃"),
    ]
    results = {"TC-A": "通过", "TC-B": "失败", "TC-C": "通过"}
    o = g.detect_orphans(records, results)
    assert o["deprecated_in_tests"] == ["TC-B"]
    assert o["missing_in_bitable"] == ["TC-C"]


def test_detect_orphans_clean():
    records = [_rec("TC-A", status="通过")]
    o = g.detect_orphans(records, {"TC-A": "通过"})
    assert o == {"deprecated_in_tests": [], "missing_in_bitable": []}


# ── aggregate ─────────────────────────────────────────────────────────────────

def test_aggregate_excludes_deprecated_from_total():
    records = [
        _rec("TC-1", status="通过", 模块="M", 优先级="P0"),
        _rec("TC-2", status="失败", 模块="M", 优先级="P1"),
        _rec("TC-3", status="废弃", 模块="M", 优先级="P2"),
    ]
    agg = g.aggregate(records)
    assert agg["total"] == 2  # 废弃 not counted
    assert agg["deprecated_count"] == 1
    assert agg["by_status"]["通过"] == 1
    assert agg["by_status"]["失败"] == 1
    assert agg["pass_rate"] == "50.0%"


def test_aggregate_p0_rate():
    records = [
        _rec("TC-1", status="通过", 优先级="P0"),
        _rec("TC-2", status="通过", 优先级="P0"),
        _rec("TC-3", status="失败", 优先级="P0"),
        _rec("TC-4", status="通过", 优先级="P1"),
    ]
    agg = g.aggregate(records)
    assert agg["p0_total"] == 3
    assert agg["p0_pass"] == 2
    assert agg["p0_pass_rate"] == "66.7%"


# ── print_inventory / next_id (capsys) ────────────────────────────────────────

def test_print_inventory_human(capsys):
    records = [
        _rec("TC-SY-001", status="通过", 模块="系统", 功能点="登录", 优先级="P0"),
        _rec("TC-SY-002", status="未测试", 模块="系统", 功能点="注销", 优先级="P1"),
        _rec("TC-OLD-001", status="废弃", 模块="系统", 功能点="旧"),
    ]
    g.print_inventory(records, as_md=False)
    out = capsys.readouterr().out
    assert "active: 2" in out
    assert "废弃: 1" in out
    assert "TC-SY-001" in out
    assert "TC-OLD-001" in out  # in deprecated section


def test_print_inventory_md(capsys):
    records = [_rec("TC-X-001", status="通过", 模块="X", 功能点="f", 优先级="P0",
                    测试层级="e2e", 测试类型="ui-automation",
                    操作步骤="a\nb")]
    g.print_inventory(records, as_md=True)
    out = capsys.readouterr().out
    assert "| 用例ID | 模块" in out
    assert "TC-X-001 | X | f" in out
    assert "e2e | ui-automation" in out
    assert "a<br>b" in out  # newlines collapsed for md cell


def test_aggregate_tracks_layer_and_test_type_breakdowns():
    records = [
        _rec("TC-1", status="通过", 模块="M", 优先级="P0", 测试层级="e2e", 测试类型="ui-automation"),
        _rec("TC-2", status="失败", 模块="M", 优先级="P1", 测试层级="contract", 测试类型="api-automation"),
        _rec("TC-3", status="未测试", 模块="N", 优先级="P2", 测试层级="manual", 测试类型="manual-verification"),
    ]
    agg = g.aggregate(records)
    assert agg["by_layer"]["e2e"]["通过"] == 1
    assert agg["by_layer"]["contract"]["失败"] == 1
    assert agg["by_test_type"]["ui-automation"]["通过"] == 1
    assert agg["by_test_type"]["manual-verification"]["未测试"] == 1


def test_aggregate_omits_layer_and_test_type_sections_when_fields_missing():
    agg = g.aggregate([
        _rec("TC-1", status="通过", 模块="M", 优先级="P0"),
        _rec("TC-2", status="失败", 模块="M", 优先级="P1"),
    ])
    assert agg["by_layer"] == {}
    assert agg["by_test_type"] == {}
    md = g.build_markdown(agg, "alice", "本地", "v1")
    assert "按测试层级统计" not in md
    assert "按测试类型统计" not in md


def test_print_next_ids(capsys):
    records = [
        _rec("TC-SY-005"),
        _rec("TC-AU-010"),
        _rec("weird-id"),
    ]
    g.print_next_ids(records)
    out = capsys.readouterr().out
    assert "TC-AU-011" in out
    assert "TC-SY-006" in out
    assert "weird-id" in out  # surfaced as non-canonical


# ── vs-last-run diff ──────────────────────────────────────────────────────────

def test_diff_vs_last_run_first_time():
    diff = g.diff_vs_last_run({"TC-A": "通过"}, {})
    assert diff["had_previous"] is False
    assert diff["newly_seen"] == ["TC-A"]
    assert diff["new_failures"] == []


def test_diff_vs_last_run_new_failure():
    prev = {"linked": {"TC-A": "通过", "TC-B": "通过"}}
    cur = {"TC-A": "通过", "TC-B": "失败"}
    diff = g.diff_vs_last_run(cur, prev)
    assert diff["new_failures"] == ["TC-B"]
    assert diff["fixed"] == []
    assert diff["flips"] == []


def test_diff_vs_last_run_fixed():
    prev = {"linked": {"TC-A": "失败"}}
    diff = g.diff_vs_last_run({"TC-A": "通过"}, prev)
    assert diff["fixed"] == ["TC-A"]


def test_diff_vs_last_run_flip_other():
    prev = {"linked": {"TC-A": "通过"}}
    diff = g.diff_vs_last_run({"TC-A": "跳过"}, prev)
    assert diff["new_failures"] == []
    assert diff["fixed"] == []
    assert diff["flips"] == [{"tc_id": "TC-A", "from": "通过", "to": "跳过"}]


def test_diff_vs_last_run_no_longer_seen():
    prev = {"linked": {"TC-A": "通过", "TC-B": "通过"}}
    diff = g.diff_vs_last_run({"TC-A": "通过"}, prev)
    assert diff["no_longer_seen"] == ["TC-B"]


def test_diff_vs_last_run_newly_seen_failing():
    prev = {"linked": {"TC-A": "通过"}}
    diff = g.diff_vs_last_run({"TC-A": "通过", "TC-B": "失败"}, prev)
    assert diff["newly_seen"] == ["TC-B"]
    assert diff["new_failures"] == ["TC-B"]  # newly seen AND failing counts as new failure


def test_save_and_load_last_run(tmp_path):
    p = tmp_path / "last.json"
    g.save_last_run(p, {"TC-A": "通过", "TC-B": "失败"})
    assert p.exists()
    loaded = g.load_last_run(p)
    assert loaded["linked"] == {"TC-A": "通过", "TC-B": "失败"}
    assert "timestamp" in loaded


def test_load_last_run_missing_file_returns_empty(tmp_path):
    assert g.load_last_run(tmp_path / "missing.json") == {}


def test_load_last_run_corrupt_file_returns_empty(tmp_path):
    p = tmp_path / "corrupt.json"
    p.write_text("not valid json {")
    assert g.load_last_run(p) == {}


def test_load_last_run_rejects_old_schema(tmp_path):
    """Snapshots without schema_version (or with an older one) are treated as
    cold-start so a schema change (e.g. minimal-mode namespace prefixes) won't
    flood the next report with phantom newly_seen / no_longer_seen entries."""
    p = tmp_path / "old.json"
    # Old format: no schema_version field
    p.write_text(json.dumps({"timestamp": "x", "linked": {"TC-A": "通过"}}))
    assert g.load_last_run(p) == {}


def test_save_last_run_writes_current_schema(tmp_path):
    p = tmp_path / "lr.json"
    g.save_last_run(p, {"TC-A": "通过"})
    snap = json.loads(p.read_text())
    assert snap["schema_version"] == g.LAST_RUN_SCHEMA_VERSION


def test_load_config_rejects_half_populated_bitable(tmp_path):
    p = tmp_path / ".report-config.json"
    p.write_text(json.dumps({"base_token": "BAS123", "table_id": ""}))
    with pytest.raises(ValueError, match="both be set"):
        g.load_config(str(p))


def test_load_config_accepts_minimal_mode(tmp_path):
    p = tmp_path / ".report-config.json"
    p.write_text(json.dumps({"base_token": "", "table_id": "", "test_suites": []}))
    cfg = g.load_config(str(p))
    assert cfg == {"base_token": "", "table_id": "", "test_suites": []}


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


def test_residual_risk_section_all_green():
    agg = {"by_module": {}, "by_status": {}, "p0_total": 0, "p0_pass": 0, "p0_blocking": []}
    md = "\n".join(g._residual_risk_section(agg, [], {"missing_files": []}))
    assert "覆盖与残余风险" in md
    assert "所有活跃模块均无失败" in md


def test_residual_risk_section_surfaces_weak_modules():
    agg = {
        "by_module": {"系统": {"_total": 5, "通过": 3, "失败": 1, "未测试": 1}},
        "by_status": {}, "p0_total": 0, "p0_pass": 0, "p0_blocking": [],
    }
    md = "\n".join(g._residual_risk_section(agg, [], {"missing_files": []}))
    assert "模块未达「绿色」标准" in md
    assert "系统" in md


def test_residual_risk_section_calls_out_infra_failure():
    agg = {"by_module": {}, "by_status": {}, "p0_total": 0, "p0_pass": 0, "p0_blocking": []}
    md = "\n".join(g._residual_risk_section(agg, [], {"missing_files": ["/a.xml", "/b.xml"]}))
    assert "🚨 基础设施失败" in md
    assert "/a.xml" in md
    assert "/b.xml" in md


def test_parse_matrix_tcs(tmp_path):
    p = tmp_path / "test-matrix.md"
    p.write_text("""# Test Matrix

| 模块 | unit | contract | integration | e2e | manual | blocked |
|---|---|---|---|---|---|---|
| 登录 | TC-SY-001 | — | TC-SY-002 | TC-SY-003 | — | — |
| 支付 | TC-PY-001, TC-PY-002 | TC-PY-006 | — | — | TC-PY-008 | TC-PY-009 (wait sandbox · @alice) |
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
| 模块 | unit | integration |
|---|---|---|
| sys | TC-SY-001, TC-SY-999 | TC-SY-003 |
""")
    records = [
        _rec("TC-SY-001"),                  # in matrix + bitable → ok
        _rec("TC-SY-002"),                  # in bitable, NOT in matrix
        _rec("TC-SY-003", status="废弃"),   # in matrix but 废弃
        # TC-SY-999 absent everywhere except matrix
    ]
    r = g.validate_matrix(str(p), records)
    assert r["in_matrix_not_bitable"] == ["TC-SY-999"]
    assert r["in_bitable_not_matrix"] == ["TC-SY-002"]
    assert r["deprecated_in_matrix"] == ["TC-SY-003"]
    assert r["layer_mismatches"] == []


def test_validate_matrix_layer_enforcement_is_optional(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | e2e |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    records = [_rec("TC-SY-001"), _rec("TC-SY-002")]
    r = g.validate_matrix(str(p), records)
    assert r["layer_mismatches"] == []
    assert r["actual_tcs_by_layer"] == {}
    assert r["unverified_layers"] == ["e2e", "unit"]


def test_validate_matrix_configured_layers_require_evidence(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit |
|---|---|
| sys | TC-SY-001 |
""")
    records = [_rec("TC-SY-001")]
    r = g.validate_matrix(str(p), records, actual_layers={}, configured_layers=["unit"])
    assert r["configured_layers"] == ["unit"]
    assert r["layer_mismatches"] == [
        {"tc_id": "TC-SY-001", "declared": "unit", "actual": []},
    ]


def test_validate_matrix_only_enforces_configured_layers(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | e2e |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    records = [_rec("TC-SY-001"), _rec("TC-SY-002")]
    r = g.validate_matrix(str(p), records, actual_layers={"unit": ["TC-SY-001"]}, configured_layers=["unit"])
    assert r["configured_layers"] == ["unit"]
    assert r["layer_mismatches"] == []
    assert r["unverified_layers"] == ["e2e"]


def test_validate_matrix_layer_mismatch_when_actual_layers_configured(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | e2e | manual | blocked |
|---|---|---|---|---|
| sys | TC-SY-001 | TC-SY-002 | TC-SY-003 | TC-SY-004 |
""")
    records = [_rec("TC-SY-001"), _rec("TC-SY-002"), _rec("TC-SY-003"), _rec("TC-SY-004")]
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
| 模块 | contract | e2e |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    records = [_rec("TC-SY-001"), _rec("TC-SY-002")]
    r = g.validate_matrix(str(p), records, {"api": ["TC-SY-001"], "host-smoke": ["TC-SY-002"]})
    assert r["matrix_tcs_by_layer"] == {"contract": ["TC-SY-001"], "e2e": ["TC-SY-002"]}
    assert r["layer_mismatches"] == []


def test_parse_matrix_tcs_does_not_treat_suite_alias_headers_as_layer_claims(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | smoke | host | api |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 | TC-SY-003 |
""")
    assert g.parse_matrix_tcs(str(p)) == {}


def test_extra_matrix_columns_count_for_presence_not_layer_enforcement(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | fuzz |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-SY-002")])
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["in_bitable_not_matrix"] == []


def test_non_evidence_matrix_columns_do_not_count_for_presence(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | 备注 |
|---|---|---|
| sys | TC-SY-001 | renamed from TC-SY-OLD |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001")])
    assert r["in_matrix_not_bitable"] == []


def test_validate_matrix_unparseable_header_is_parse_error_not_total_missing(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | 冒烟 | 主机 |
|---|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-SY-002")])
    assert r["parse_error"] == "no canonical matrix layer header found"
    assert r["in_bitable_not_matrix"] == []
    assert g._matrix_validation_has_drift(r)


def test_validate_matrix_row_cell_count_mismatch_is_parse_error(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit |
|---|---|
| sys | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-SY-002")])
    assert r["parse_error"] == "matrix row 4 has 3 cells; header has 2"
    assert r["in_bitable_not_matrix"] == []
    assert g._matrix_validation_has_drift(r)


def test_validate_matrix_ragged_row_with_missing_trailing_cells_is_valid(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | contract | integration | e2e | manual | blocked |
|---|---|---|---|---|---|---|
| 登录 | TC-SY-001 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["in_bitable_not_matrix"] == []


def test_validate_matrix_escaped_pipe_in_cell_does_not_split_column(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text(r"""
| 模块 | unit | manual |
|---|---|---|
| pay | TC-PY-001 (cert a\|b) | TC-PY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-PY-001"), _rec("TC-PY-002")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-PY-001"], "manual": ["TC-PY-002"]}
    assert r["in_bitable_not_matrix"] == []


def test_validate_matrix_multiple_tables_do_not_share_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit |
|---|---|
| sys | TC-SY-001 |

| 模块 | unit | e2e |
|---|---|---|
| pay | TC-PY-001 | TC-PY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-PY-001"), _rec("TC-PY-002")])
    assert r["parse_error"] == ""
    assert r["in_bitable_not_matrix"] == []


def test_validate_matrix_adjacent_tables_without_blank_line_do_not_share_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit |
|---|---|
| sys | TC-SY-001 |
| 模块 | e2e |
|---|---|
| pay | TC-PY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-PY-002")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"], "e2e": ["TC-PY-002"]}
    assert r["in_bitable_not_matrix"] == []


def test_validate_matrix_data_cell_named_like_layer_is_not_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | 备注 |
|---|---|---|
| sys | TC-SY-001 | e2e |
| pay | TC-PY-001 | manual |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-PY-001")])
    assert r["parse_error"] == ""
    assert r["in_bitable_not_matrix"] == []
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001", "TC-PY-001"]}


def test_validate_matrix_bare_layer_words_in_data_row_do_not_reset_header(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | e2e |
|---|---|---|
| pay | manual | blocked |
| auth | TC-SY-001 | TC-SY-002 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-SY-002")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"], "e2e": ["TC-SY-002"]}
    assert r["in_bitable_not_matrix"] == []


def test_validate_matrix_single_layer_header_with_noncanonical_subject(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 服务 | unit |
|---|---|
| auth | TC-SY-001 |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001")])
    assert r["parse_error"] == ""
    assert r["matrix_tcs_by_layer"] == {"unit": ["TC-SY-001"]}
    assert r["in_bitable_not_matrix"] == []


def test_validate_matrix_empty_declared_layer_is_not_unverified(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | e2e |
|---|---|---|
| sys | TC-SY-001 | — |
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001")], configured_layers=["unit"])
    assert r["unverified_layers"] == []


def test_validate_matrix_missing_file_is_parse_error(tmp_path):
    r = g.validate_matrix(str(tmp_path / "missing.md"), [_rec("TC-SY-001")])
    assert r["parse_error"] == "matrix file not found"
    assert r["in_bitable_not_matrix"] == []
    assert g._matrix_validation_has_drift(r)


def test_validate_matrix_empty_canonical_matrix_reports_missing_tcs(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit | e2e |
|---|---|---|
""")
    r = g.validate_matrix(str(p), [_rec("TC-SY-001"), _rec("TC-SY-002")])
    assert r["parse_error"] == ""
    assert r["in_bitable_not_matrix"] == ["TC-SY-001", "TC-SY-002"]


def test_validate_matrix_unlabeled_suite_evidence_is_reported(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | unit |
|---|---|
| sys | TC-SY-001 |
""")
    records = [_rec("TC-SY-001")]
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
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
    })
    assert g._matrix_validation_has_drift({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [{"tc_id": "TC-SY-001"}],
    })
    assert not g._matrix_validation_has_drift({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "unverified_layers": ["e2e"],
    })


def test_matrix_gate_should_fail_on_missing_results():
    report = {
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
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
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "configured_layers": ["e2e"],
    }
    results = {"excluded_layered_layers": ["e2e"], "missing_layered_layers": []}
    assert not g._matrix_gate_should_fail(report, results)


def test_validate_matrix_empty_configured_layers_disables_layer_enforcement(tmp_path):
    p = tmp_path / "matrix.md"
    p.write_text("""
| 模块 | e2e |
|---|---|
| sys | TC-SY-001 |
""")
    records = [_rec("TC-SY-001")]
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
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": ["unit"],
        "unverified_layers": ["e2e"],
    })
    out = capsys.readouterr().out
    assert "Unverified matrix layers: e2e" in out
    assert "✅ test-matrix.md and Bitable are in sync." not in out


def test_print_matrix_validation_warning_when_unverified_layers_are_nonblocking(capsys):
    g.print_matrix_validation({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": [],
        "unverified_layers": ["e2e"],
    })
    out = capsys.readouterr().out
    assert "Unverified matrix layers: e2e" in out
    assert "⚠ test-matrix.md and Bitable TC presence are in sync; layer coverage is unverified." in out
    assert "✅ test-matrix.md and Bitable" not in out


def test_print_matrix_validation_parse_error_has_actionable_message(capsys):
    g.print_matrix_validation({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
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
    assert "✅ test-matrix.md and Bitable are in sync." not in out


def test_print_matrix_validation_reports_excluded_claimed_layers(capsys):
    g.print_matrix_validation({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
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
    assert "✅ test-matrix.md and Bitable" not in out


def test_print_matrix_validation_ignores_excluded_layer_when_fast_layer_configured(capsys):
    g.print_matrix_validation({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "configured_layers": ["e2e"],
        "unverified_layers": [],
        "parse_error": "",
    }, {"excluded_layered_layers": ["e2e"]})
    out = capsys.readouterr().out
    assert "Excluded matrix-gate layers still claimed" not in out
    assert "✅ test-matrix.md and Bitable are in sync." in out


def test_print_matrix_validation_does_not_print_green_when_layered_xml_missing(capsys):
    g.print_matrix_validation({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"e2e": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": ["e2e"],
        "unverified_layers": [],
    }, {"missing_layered_files": ["missing.xml"]})
    out = capsys.readouterr().out
    assert "Missing layered JUnit XML: 1 file(s)" in out
    assert "Configured layer suites did not produce JUnit XML" in out
    assert "✅ test-matrix.md and Bitable are in sync." not in out


def test_print_matrix_validation_does_not_print_green_when_xml_missing(capsys):
    g.print_matrix_validation({
        "in_matrix_not_bitable": [],
        "in_bitable_not_matrix": [],
        "deprecated_in_matrix": [],
        "layer_mismatches": [],
        "matrix_tcs_by_layer": {"unit": ["TC-SY-001"]},
        "actual_tcs_by_layer": {},
        "configured_layers": [],
        "unverified_layers": ["unit"],
    }, {"missing_files": ["missing.xml"]})
    out = capsys.readouterr().out
    assert "Missing JUnit XML: 1 file(s)" in out
    assert "Configured suites did not produce JUnit XML" in out
    assert "✅ test-matrix.md and Bitable" not in out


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
    assert r["linked"] == {"TC-SY-001": "失败"}
    assert r["tc_layers"] == {}
    assert r["configured_layers"] == ["e2e"]
    assert r["unlayered_tcs"] == []
    matrix = tmp_path / "matrix.md"
    matrix.write_text("""
| 模块 | e2e |
|---|---|
| sys | TC-SY-001 |
""")
    validation = g.validate_matrix(
        str(matrix),
        [_rec("TC-SY-001")],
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
| 模块 | e2e |
|---|---|
| sys | TC-SY-001 |
""")
    validation = g.validate_matrix(
        str(matrix),
        [_rec("TC-SY-001")],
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


def test_collect_results_matrix_gate_false_excludes_positive_layer_evidence(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "m::t_device", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    device = tmp_path / "device.xml"
    device.write_text('<testsuite name="s"><testcase classname="m" name="t_device"/></testsuite>')
    r = g.collect_results([
        {"name": "device", "layer": "e2e", "matrix_gate": False, "results_file": str(device)},
    ])
    assert r["linked"] == {"TC-SY-001": "通过"}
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
    assert r["linked"] == {"TC-SY-001": "失败"}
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
    assert r["linked"] == {"TC-SY-001": "通过"}
    assert r["unlayered_tcs"] == []


def test_collect_results_tracks_test_type_breakdown(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "svc::t_api", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    api = tmp_path / "api.xml"
    api.write_text(
        '<testsuite name="api">'
        '<testcase classname="svc" name="t_api"/>'
        '<testcase classname="svc" name="t_untracked"><failure message="boom"/></testcase>'
        '</testsuite>'
    )
    r = g.collect_results([
        {"name": "api", "test_type": "api-automation", "results_file": str(api)},
    ])
    assert r["linked"] == {"TC-SY-001": "通过"}
    assert r["linked_test_types"] == {"TC-SY-001": "api-automation"}
    assert r["by_test_type"]["api-automation"]["通过"] == 1
    assert "失败" not in r["by_test_type"]["api-automation"]
    assert r["by_test_type"]["api-automation"]["_total"] == 1
    assert r["untracked"][0]["test_type"] == "api-automation"


def test_collect_results_conflicting_test_types_are_not_normal_buckets(tmp_path, monkeypatch):
    sidecar = tmp_path / "tc-map.jsonl"
    sidecar.write_text('{"test": "svc::t_shared", "tc_ids": ["TC-SY-001"]}\n'
                       '{"test": "web::t_shared", "tc_ids": ["TC-SY-001"]}\n')
    monkeypatch.setenv("TC_SIDECAR", str(sidecar))
    api = tmp_path / "api.xml"
    api.write_text('<testsuite name="api"><testcase classname="svc" name="t_shared"/></testsuite>')
    ui = tmp_path / "ui.xml"
    ui.write_text('<testsuite name="ui"><testcase classname="web" name="t_shared"/></testsuite>')
    r = g.collect_results([
        {"name": "api", "test_type": "api-automation", "results_file": str(api)},
        {"name": "ui", "test_type": "ui-automation", "results_file": str(ui)},
    ])
    assert r["linked"] == {"TC-SY-001": "通过"}
    assert r["linked_test_types"] == {"TC-SY-001": "（多种测试类型）"}
    assert r["test_type_conflicts"] == ["TC-SY-001"]
    assert "（多种测试类型）" not in r["by_test_type"]
    assert r["by_test_type"] == {}


def test_residual_risk_section_lists_failed_untracked_tests():
    agg = {"by_module": {}, "by_status": {}, "p0_total": 0, "p0_pass": 0, "p0_blocking": []}
    untracked = [{"classname": "m", "name": "t_a", "status": "失败"},
                 {"classname": "m", "name": "t_b", "status": "通过"}]
    md = "\n".join(g._residual_risk_section(agg, untracked, {"missing_files": []}))
    assert "未链接 TC 但失败的测试" in md
    assert "t_a" in md
    # t_b is passing → not listed
    assert "t_b" not in md


def test_compute_exit_code_fails_on_missing_files():
    r = {"linked": {}, "untracked": [], "missing_files": ["/x.xml"], "parsed_suites": 0}
    assert g._compute_exit_code("any", False, r) == 1
    assert g._compute_exit_code("suite-only", False, r) == 1
    assert g._compute_exit_code("tc-failures", False, r) == 0  # tc-failures policy ignores infra
    assert g._compute_exit_code("never", False, r) == 0


def test_last_run_section_empty_when_no_previous():
    diff = {"had_previous": False, "new_failures": [], "fixed": [],
            "flips": [], "newly_seen": [], "no_longer_seen": []}
    assert g._last_run_section(diff) == []


def test_build_pr_summary_first_time():
    results = {"linked": {"TC-A": "通过", "TC-B": "失败"}, "untracked": []}
    summary = g.build_pr_summary(results, None, None)
    assert "🧪 自动化测试结果" in summary
    assert "通过 **1**" in summary
    assert "失败 **1**" in summary
    # no last-run section since no diff provided
    assert "新增失败" not in summary


def test_build_pr_summary_with_regression():
    results = {"linked": {"TC-A": "失败"}, "untracked": []}
    diff = {"had_previous": True, "new_failures": ["TC-A"], "fixed": [],
            "flips": [], "newly_seen": [], "no_longer_seen": []}
    summary = g.build_pr_summary(results, None, diff)
    assert "新增失败 / 阻塞（1）" in summary
    assert "TC-A" in summary


def test_build_pr_summary_clean_run_with_previous():
    results = {"linked": {"TC-A": "通过"}, "untracked": []}
    diff = {"had_previous": True, "new_failures": [], "fixed": [],
            "flips": [], "newly_seen": [], "no_longer_seen": []}
    summary = g.build_pr_summary(results, None, diff)
    assert "无新增失败或修复" in summary


def test_build_pr_summary_truncates_long_lists():
    results = {"linked": {f"TC-{i}": "失败" for i in range(30)}, "untracked": []}
    diff = {"had_previous": True,
            "new_failures": [f"TC-{i}" for i in range(30)],
            "fixed": [], "flips": [], "newly_seen": [], "no_longer_seen": []}
    summary = g.build_pr_summary(results, None, diff)
    assert "另外 10 个" in summary  # 30 total, shows 20, "另外 10"


def test_build_pr_summary_includes_coverage():
    results = {"linked": {"TC-A": "通过"}, "untracked": []}
    cov = {"covered": 80, "valid": 100, "rate": 0.8}
    summary = g.build_pr_summary(results, cov, None)
    assert "覆盖率 80.0%" in summary


def test_last_run_section_renders_failures_and_fixes():
    diff = {"had_previous": True,
            "new_failures": ["TC-A"], "fixed": ["TC-B"],
            "flips": [{"tc_id": "TC-C", "from": "通过", "to": "跳过"}],
            "newly_seen": [], "no_longer_seen": ["TC-X"]}
    md = "\n".join(g._last_run_section(diff))
    assert "新增失败" in md and "TC-A" in md
    assert "修复" in md and "TC-B" in md
    assert "状态翻转" in md and "TC-C" in md
    assert "上次有结果但本次未跑" in md and "TC-X" in md


# ── build_minimal_markdown smoke ──────────────────────────────────────────────

# ── CI exit gate ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("fail_on,suite_failed,results,expected", [
    ("any", False, {"linked": {"TC-A": "通过"}, "untracked": []}, 0),
    ("any", True,  {"linked": {"TC-A": "通过"}, "untracked": []}, 1),  # suite failed
    ("any", False, {"linked": {"TC-A": "失败"}, "untracked": []}, 1),  # TC failed
    ("any", False, {"linked": {"TC-A": "阻塞"}, "untracked": []}, 1),  # TC blocked
    ("any", False, {"linked": {}, "untracked": [{"status": "失败"}]}, 1),  # untracked failed
    ("tc-failures", True, {"linked": {"TC-A": "通过"}, "untracked": []}, 0),  # suite failed but ignored
    ("tc-failures", False, {"linked": {"TC-A": "失败"}, "untracked": []}, 1),
    ("suite-only", False, {"linked": {"TC-A": "失败"}, "untracked": []}, 0),  # TC failure ignored
    ("suite-only", True, {"linked": {"TC-A": "通过"}, "untracked": []}, 1),
    ("never", True, {"linked": {"TC-A": "失败"}, "untracked": []}, 0),
])
def test_compute_exit_code(fail_on, suite_failed, results, expected):
    assert g._compute_exit_code(fail_on, suite_failed, results) == expected


def test_exit_with_gate_saves_when_results_present(tmp_path, monkeypatch):
    """Non-dry-run + suite produced parseable XML → save_last_run runs.
    Independent of --run-tests (Makefile chain may run tests externally)."""
    monkeypatch.setenv("TC_LAST_RUN", str(tmp_path / "lr.json"))
    args = type("Args", (), {"run_tests": False, "dry_run": False, "fail_on": "any"})
    snapshot = {"TC-A": "通过"}
    results = {"linked": snapshot, "untracked": [], "missing_files": [], "parsed_suites": 1}
    with pytest.raises(SystemExit) as ei:
        g._exit_with_gate(args, False, results, snapshot)
    assert ei.value.code == 0
    assert (tmp_path / "lr.json").exists()


def test_exit_with_gate_preserves_baseline_on_infra_failure(tmp_path, monkeypatch, capsys):
    """All configured suites had no JUnit XML → infra hard-fail → preserve baseline."""
    monkeypatch.setenv("TC_LAST_RUN", str(tmp_path / "lr.json"))
    (tmp_path / "lr.json").write_text(json.dumps({
        "schema_version": g.LAST_RUN_SCHEMA_VERSION,
        "timestamp": "x", "linked": {"TC-OLD": "通过"},
    }))
    args = type("Args", (), {"run_tests": False, "dry_run": False, "fail_on": "any"})
    results = {"linked": {}, "untracked": [], "missing_files": ["/x.xml"], "parsed_suites": 0}
    with pytest.raises(SystemExit) as ei:
        g._exit_with_gate(args, False, results, {})
    assert ei.value.code == 1  # infra failure flags as exit 1
    saved = json.loads((tmp_path / "lr.json").read_text())
    assert saved["linked"] == {"TC-OLD": "通过"}  # untouched
    assert "infra failure" in capsys.readouterr().err


def test_exit_with_gate_saves_when_parsed_but_no_tcs(tmp_path, monkeypatch):
    """JUnit parsed OK but project has no markers yet → empty `linked` is a valid
    baseline; should save (distinguishable from infra failure via parsed_suites > 0)."""
    monkeypatch.setenv("TC_LAST_RUN", str(tmp_path / "lr.json"))
    args = type("Args", (), {"run_tests": False, "dry_run": False, "fail_on": "any"})
    results = {"linked": {}, "untracked": [{"name": "t1", "classname": "m", "status": "通过"}],
               "missing_files": [], "parsed_suites": 1}
    with pytest.raises(SystemExit) as ei:
        g._exit_with_gate(args, False, results, {})
    assert ei.value.code == 0
    assert (tmp_path / "lr.json").exists()  # empty snapshot saved (legitimate)


def test_exit_with_gate_dry_run_never_saves(tmp_path, monkeypatch):
    monkeypatch.setenv("TC_LAST_RUN", str(tmp_path / "lr.json"))
    args = type("Args", (), {"run_tests": False, "dry_run": True, "fail_on": "any"})
    results = {"linked": {"TC-A": "通过"}, "untracked": [], "missing_files": [], "parsed_suites": 1}
    with pytest.raises(SystemExit):
        g._exit_with_gate(args, False, results, {"TC-A": "通过"})
    assert not (tmp_path / "lr.json").exists()


def test_compute_exit_code_handles_none_results():
    assert g._compute_exit_code("any", False, None) == 0
    assert g._compute_exit_code("any", True, None) == 1


# ── subprocess-mocked lark-cli wrappers ──────────────────────────────────────

from unittest.mock import MagicMock  # noqa: E402


def _fake_run(returncode=0, stdout="", stderr=""):
    """Build a subprocess.run-like return value."""
    m = MagicMock()
    m.returncode = returncode
    m.stdout = stdout
    m.stderr = stderr
    return m


def test_parse_bitable_url_with_table():
    base, table = g.parse_bitable_url("https://xxx.feishu.cn/base/BAS01234567abc?table=tblXYZ123")
    assert base == "BAS01234567abc"
    assert table == "tblXYZ123"


def test_parse_bitable_url_without_table():
    base, table = g.parse_bitable_url("https://xxx.feishu.cn/base/BAS01234567abc")
    assert base == "BAS01234567abc"
    assert table == ""


def test_parse_bitable_url_invalid_raises():
    with pytest.raises(ValueError, match="Could not parse base_token"):
        g.parse_bitable_url("https://xxx.feishu.cn/base/short")


def test_fetch_first_table_id_success(monkeypatch):
    payload = json.dumps({"data": {"tables": [
        {"id": "tblFIRST", "name": "数据表"}, {"id": "tblOTHER", "name": "其他"}]}})
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run(stdout=payload))
    assert g.fetch_first_table_id("base", "user") == "tblFIRST"


def test_fetch_first_table_id_no_tables(monkeypatch):
    payload = json.dumps({"data": {"tables": []}})
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run(stdout=payload))
    with pytest.raises(RuntimeError, match="No tables found"):
        g.fetch_first_table_id("base", "user")


def test_fetch_first_table_id_cli_failure(monkeypatch):
    monkeypatch.setattr(g.subprocess, "run",
                        lambda *a, **k: _fake_run(returncode=1, stderr="auth failed"))
    with pytest.raises(RuntimeError, match="\\+table-list failed"):
        g.fetch_first_table_id("base", "user")


def test_record_list_raises_on_failure(monkeypatch):
    monkeypatch.setattr(g.subprocess, "run",
                        lambda *a, **k: _fake_run(returncode=1, stderr="scope denied"))
    with pytest.raises(RuntimeError, match="\\+record-list failed"):
        g.record_list("base", "tbl", "user")


def test_record_list_columnar_schema(monkeypatch):
    """lark-cli ~1.0.44 returns columnar data.data + fields + record_id_list;
    record_list must normalise it to [{record_id, fields:{name: value}}]."""
    payload = json.dumps({"data": {
        "fields": ["用例ID", "状态", "信息流转"],
        "data": [["TC-X-001", ["通过"], "init"],
                 ["TC-X-002", ["未测试"], "init2"]],
        "record_id_list": ["recA", "recB"],
        "has_more": False,
    }})
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run(stdout=payload))
    recs = g.record_list("base", "tbl", "user")
    assert len(recs) == 2
    assert recs[0]["record_id"] == "recA"
    assert g._str(recs[0]["fields"]["用例ID"]) == "TC-X-001"
    assert g._str(recs[0]["fields"]["状态"]) == "通过"
    assert recs[1]["record_id"] == "recB"
    assert g._str(recs[1]["fields"]["状态"]) == "未测试"


def test_record_list_columnar_paginates_via_has_more(monkeypatch):
    """Columnar pagination is driven by has_more, advancing offset by page size."""
    def fake(cmd, capture_output, text):
        offset = int(cmd[cmd.index("--offset") + 1])
        if offset == 0:
            rows = [[f"TC-X-{i:03d}", ["通过"]] for i in range(200)]
            rids = [f"r{i}" for i in range(200)]
            has_more = True
        else:
            rows = [[f"TC-X-{i:03d}", ["通过"]] for i in range(200, 230)]
            rids = [f"r{i}" for i in range(200, 230)]
            has_more = False
        return _fake_run(stdout=json.dumps({"data": {
            "fields": ["用例ID", "状态"], "data": rows,
            "record_id_list": rids, "has_more": has_more}}))
    monkeypatch.setattr(g.subprocess, "run", fake)
    recs = g.record_list("base", "tbl", "user")
    assert len(recs) == 230
    assert g._str(recs[229]["fields"]["用例ID"]) == "TC-X-229"


def test_save_doc_url_round_trip(tmp_path):
    p = tmp_path / ".report-config.json"
    p.write_text(json.dumps({"base_token": "b", "table_id": "t"}))
    g.save_doc_url(str(p), "https://feishu.cn/docx/X1234")
    saved = json.loads(p.read_text())
    assert saved["report_doc_url"] == "https://feishu.cn/docx/X1234"
    # other fields preserved
    assert saved["base_token"] == "b"


def test_init_minimal_config_creates_skeleton(tmp_path):
    p = tmp_path / ".report-config.json"
    g.init_minimal_config(str(p))
    assert p.exists()
    cfg = json.loads(p.read_text())
    assert cfg["base_token"] == ""
    assert cfg["table_id"] == ""
    assert cfg["test_suites"] == []


def test_init_minimal_config_preserves_existing_fields(tmp_path):
    p = tmp_path / ".report-config.json"
    p.write_text(json.dumps({"test_suites": [{"name": "x"}], "custom_key": "keep_me"}))
    g.init_minimal_config(str(p))
    cfg = json.loads(p.read_text())
    assert cfg["test_suites"] == [{"name": "x"}]
    assert cfg["custom_key"] == "keep_me"
    assert cfg["base_token"] == ""  # added


def test_init_config_with_table_in_url(tmp_path, monkeypatch):
    """When table_id is in the URL, no +table-list call needed."""
    called = []
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: called.append(a) or _fake_run())
    p = tmp_path / ".report-config.json"
    g.init_config(str(p), "https://x.feishu.cn/base/BAS01234567abc?table=tblXYZ", "user")
    assert called == []  # no subprocess call
    cfg = json.loads(p.read_text())
    assert cfg["base_token"] == "BAS01234567abc"
    assert cfg["table_id"] == "tblXYZ"


def test_init_config_fetches_table_when_missing(tmp_path, monkeypatch):
    """When URL has no ?table=, falls back to +table-list."""
    payload = json.dumps({"data": {"tables": [{"id": "tblFROM_LIST", "name": "数据表"}]}})
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run(stdout=payload))
    p = tmp_path / ".report-config.json"
    g.init_config(str(p), "https://x.feishu.cn/base/BAS01234567abc", "user")
    cfg = json.loads(p.read_text())
    assert cfg["table_id"] == "tblFROM_LIST"


def test_create_doc_success(monkeypatch):
    """Markdown URL returned on stdout."""
    monkeypatch.setattr(g.subprocess, "run",
                        lambda *a, **k: _fake_run(stdout="https://feishu.cn/docx/X12345\n"))
    url = g.create_doc("Title", "# md", "", "user")
    assert url == "https://feishu.cn/docx/X12345"


def test_create_doc_json_output(monkeypatch):
    monkeypatch.setattr(g.subprocess, "run",
                        lambda *a, **k: _fake_run(stdout=json.dumps({"data": {"url": "https://feishu.cn/docx/J999"}})))
    url = g.create_doc("Title", "# md", "folder", "user")
    assert url == "https://feishu.cn/docx/J999"


def test_create_doc_failure_raises(monkeypatch):
    monkeypatch.setattr(g.subprocess, "run",
                        lambda *a, **k: _fake_run(returncode=1, stderr="scope denied"))
    with pytest.raises(RuntimeError, match="docs \\+create failed"):
        g.create_doc("t", "m", "", "user")


def test_create_doc_empty_url_raises(monkeypatch):
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run(stdout=""))
    with pytest.raises(RuntimeError, match="no URL found"):
        g.create_doc("t", "m", "", "user")


def test_update_doc_success(monkeypatch):
    calls = []
    def fake(cmd, capture_output, text):
        calls.append(list(cmd))
        return _fake_run()
    monkeypatch.setattr(g.subprocess, "run", fake)
    g.update_doc("https://feishu.cn/docx/X1", "# md", "user")
    assert "+update" in calls[0]
    assert "replace_all" in calls[0]


def test_update_doc_failure_raises(monkeypatch):
    monkeypatch.setattr(g.subprocess, "run",
                        lambda *a, **k: _fake_run(returncode=1, stderr="not found"))
    with pytest.raises(RuntimeError, match="docs \\+update failed"):
        g.update_doc("https://x", "m", "user")


def test_sync_results_with_append_skips_deprecated(monkeypatch):
    """A TC marked 废弃 in Bitable must NOT be overwritten by automation."""
    calls = []
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: calls.append(a) or _fake_run())
    records = [_rec("TC-A", status="废弃")]
    n = g.sync_results_with_append("b", "t", "user", records, {"TC-A": "失败"}, "alice")
    assert n == 0
    assert calls == []  # no +record-upsert call made


def test_sync_results_with_append_skips_unchanged(monkeypatch):
    calls = []
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: calls.append(a) or _fake_run())
    records = [_rec("TC-A", status="通过")]
    n = g.sync_results_with_append("b", "t", "user", records, {"TC-A": "通过"}, "alice")
    assert n == 0
    assert calls == []


def test_sync_results_with_append_updates_and_appends_info(monkeypatch):
    captured: list[dict] = []
    def fake(cmd, capture_output, text):
        # capture --json payload
        idx = cmd.index("--json") + 1
        captured.append(json.loads(cmd[idx]))
        return _fake_run()
    monkeypatch.setattr(g.subprocess, "run", fake)
    records = [
        {"record_id": "rA", "fields": {"用例ID": "TC-A", "状态": "通过",
                                          "信息流转": "[prev 2026-01-01] 之前的事"}},
    ]
    n = g.sync_results_with_append("b", "t", "user", records, {"TC-A": "失败"}, "alice")
    assert n == 1
    assert captured[0]["状态"] == "失败"
    assert "自动化测试：失败" in captured[0]["信息流转"]
    assert "[prev 2026-01-01] 之前的事" in captured[0]["信息流转"]  # preserved


def test_sync_results_with_append_skips_missing_tc(monkeypatch, capsys):
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run())
    records = [_rec("TC-A")]
    n = g.sync_results_with_append("b", "t", "user", records, {"TC-MISSING": "失败"}, "alice")
    assert n == 0
    assert "TC-MISSING not found in Bitable" in capsys.readouterr().err


def test_sync_results_continues_on_single_failure(monkeypatch):
    """One failure should not abort the rest."""
    call_count = [0]
    def fake(cmd, capture_output, text):
        call_count[0] += 1
        # First call fails, others succeed
        return _fake_run(returncode=1 if call_count[0] == 1 else 0,
                          stderr="api error" if call_count[0] == 1 else "")
    monkeypatch.setattr(g.subprocess, "run", fake)
    records = [_rec("TC-A", status="未测试"), _rec("TC-B", status="未测试")]
    n = g.sync_results_with_append("b", "t", "user", records,
                                    {"TC-A": "失败", "TC-B": "通过"}, "alice")
    assert n == 1  # only TC-B succeeded
    assert call_count[0] == 2


def test_unfreeze_tc_only_affects_deprecated(monkeypatch):
    captured = []
    def fake(cmd, capture_output, text):
        idx = cmd.index("--json") + 1
        captured.append(json.loads(cmd[idx]))
        return _fake_run()
    monkeypatch.setattr(g.subprocess, "run", fake)
    records = [
        _rec("TC-A", status="废弃"),
        _rec("TC-B", status="通过"),  # not 废弃 → skipped
    ]
    n = g.unfreeze_tc("b", "t", "user", records, ["TC-A", "TC-B"], "alice", reason="误标")
    assert n == 1
    assert len(captured) == 1
    assert captured[0]["状态"] == "未测试"
    assert "误标" in captured[0]["信息流转"]
    assert "废弃 → 未测试" in captured[0]["信息流转"]


def test_unfreeze_tc_skips_missing(monkeypatch, capsys):
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: _fake_run())
    records = [_rec("TC-A", status="废弃")]
    n = g.unfreeze_tc("b", "t", "user", records, ["TC-MISSING"], "alice")
    assert n == 0
    assert "TC-MISSING not found" in capsys.readouterr().err


def test_build_minimal_markdown_smoke():
    results = {
        "linked": {"TC-X-001": "通过"},
        "untracked": [
            {"name": "t_a", "classname": "m", "status": "通过", "suite": "unit"},
            {"name": "t_b", "classname": "m", "status": "失败", "suite": "unit"},
        ],
        "by_test_type": {
            "api-automation": {"_total": 2, "通过": 1, "失败": 1},
        },
    }
    md = g.build_minimal_markdown(results, "alice", "本地", "v1", coverage={"covered": 80, "valid": 100, "rate": 0.8})
    assert "代码覆盖率 | 80.0%（80 / 100 行）" in md
    assert "按测试类型统计" in md
    assert "api-automation" in md
    assert "失败 / 阻塞明细" in md
    assert "t_b" in md
    assert "需先解决再发布" in md


def test_build_markdown_renders_layer_and_test_type_sections():
    agg = g.aggregate([
        _rec("TC-1", status="通过", 模块="登录", 功能点="主链路", 优先级="P0",
             测试层级="e2e", 测试类型="ui-automation"),
        _rec("TC-2", status="失败", 模块="接口", 功能点="契约校验", 优先级="P1",
             测试层级="contract", 测试类型="api-automation"),
    ])
    md = g.build_markdown(agg, "alice", "本地", "v1")
    assert "## 按测试层级统计" in md
    assert "## 按测试类型统计" in md
    assert "| 测试层级 | 总数 | 通过 | 失败 | 阻塞 | 跳过 | 未测试 | 通过率 |" in md
    assert "ui-automation" in md
    assert "api-automation" in md


# ── PR comment: the CI templates, run step by step ────────────────────────────

import re  # noqa: E402
import shutil  # noqa: E402
import string  # noqa: E402
import subprocess  # noqa: E402
import textwrap  # noqa: E402
import time  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

_REFERENCES = Path(__file__).resolve().parent
_TEMPLATES = {"github": "github-actions.yml", "gitlab": "gitlab-ci.yml", "jenkins": "jenkins.Jenkinsfile"}

# What each CI system tells a job about the run it belongs to.
_CI_ENV = {
    "github": {"GITHUB_ACTIONS": "true", "GITHUB_RUN_ID": "{run}"},
    "gitlab": {"GITLAB_CI": "true", "CI_PIPELINE_ID": "{run}"},
    "jenkins": {"JENKINS_HOME": "/var/jenkins_home", "BUILD_TAG": "jenkins-web-{run}"},
}
_ON_EVERY_CI = pytest.mark.parametrize("ci", sorted(_TEMPLATES))

A, B, C = "TC-WEB-001", "TC-WEB-002", "TC-WEB-003"
_BITABLE = json.dumps({"data": {
    "fields": ["用例ID", "模块", "功能点", "优先级", "状态", "测试层级", "测试类型", "信息流转"],
    "data": [[tc, "web", "login", "P0", "未测试", "unit", "api-automation", ""] for tc in (A, B, C)],
    "record_id_list": ["r1", "r2", "r3"], "has_more": False}}, ensure_ascii=False)


def _from_the_conventions_page(pattern):
    return re.search(pattern, (_REFERENCES / "tc-marker-conventions.md").read_text(encoding="utf-8"))[1]


class _Project:
    """A project set up from the templates of this skill: its Makefile, config and script."""

    def __init__(self, root, bitable=True):
        self.root = root
        self.unit = root / "web"
        self.results = self.unit / "test/results"
        self.bin = root / "bin"
        self.tmp = root / "tmp"
        self.bitable = bitable
        self.test_runs = 0
        for folder in (self.unit / "test/scripts", self.bin, self.tmp):
            folder.mkdir(parents=True)
        # Starts the script of this folder. Python compiles an imported file only once, a copy every time.
        (self.unit / "test/scripts/gen_report.py").write_text(
            f"import sys\nsys.path.insert(0, {str(_REFERENCES)!r})\nimport gen_report\ngen_report.main()\n",
            encoding="utf-8")
        page = (_REFERENCES / "makefile-template.md").read_text(encoding="utf-8")
        self.makefile = re.search(r"```makefile\n(SHELL .*?)```", page, re.S).group(1)
        self.configure(["unit"])
        self._tool("python", f'exec "{sys.executable}" "$@"')
        (self.tmp / "bitable.json").write_text(_BITABLE, encoding="utf-8")
        self._tool("lark-cli", f"""case "$*" in
  *+record-list*) cat "{self.tmp}/bitable.json" ;;
  *+record-upsert*) echo >> "{self.tmp}/case-updates"; echo '{{}}' ;;
  *"docs +update"*) [ -z "$PUBLISHING_FAILS" ] || exit 1
    for report; do :; done; printf '%s' "$report" > "{self.tmp}/report.md" ;;
  *) echo '{{}}' ;;
esac""")
        ci_vars = {name for env in _CI_ENV.values() for name in env} | set(g._CI_ENV_VARS)
        self.env = {k: v for k, v in os.environ.items() if k not in ci_vars and not k.startswith("TC_")}
        self.env["PATH"] = f"{self.bin}{os.pathsep}{self.env['PATH']}"

    def _tool(self, name, body):
        tool = self.bin / name
        tool.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        tool.chmod(0o755)

    def configure(self, suites, **settings):
        """Configure these suites, with extra settings per suite."""
        config = {
            "base_token": "BAS0123456789" if self.bitable else "",
            "table_id": "tbl0123456789" if self.bitable else "",
            "report_doc_url": "https://example.feishu.cn/docx/DOC0123456789" if self.bitable else "",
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
            cases = "".join(f'<testcase classname="web" name="{name}">{"" if ok else "<failure/>"}</testcase>'
                            for name, ok in results.items())
            (written / f"{suite}.xml").write_text(f'<testsuite name="{suite}">{cases}</testsuite>')
            # Two fast runs can end within the same second, so they are only 1 ms apart here.
            os.utime(written / f"{suite}.xml", ns=(1_000_000 * self.test_runs,) * 2)
        # Like the TC helpers, this adds its lines to those that are already there.
        (self.tmp / "tc-map.jsonl").write_text("".join(
            json.dumps({"test": f"web::{name}", "tc_ids": [name]}) + "\n"
            for name in tests if name.startswith("TC-") and name not in unlinked))
        failed = None in outcomes.values() or not all(tests.values())
        (self.unit / "run_tests.sh").write_text(
            f'ls . test/results > "{self.tmp}/found-by-the-tests"\ncp -p "{written}"/*.xml test/results/\n[ ! -s "{self.tmp}/tc-map.jsonl" ] || '
            f'cat "{self.tmp}/tc-map.jsonl" >> "${{TC_SIDECAR:-test/results/tc-map.jsonl}}"\nexit {int(failed)}\n')

    def sh(self, script, cwd=None, **env):
        return subprocess.run(["bash", "-e", "-c", script], cwd=cwd or self.unit, env={**self.env, **env},
                              capture_output=True, text=True, encoding="utf-8")

    def report(self):
        """The report that was published last."""
        return (self.tmp / "report.md").read_text(encoding="utf-8")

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

    def case_updates(self):
        """How often a run has written to a test case in the Bitable."""
        log = self.tmp / "case-updates"
        return len(log.read_text().splitlines()) if log.exists() else 0

    def comment(self):
        """What `make pr-summary` prints, without the command line that make echoes first."""
        done = self.sh("make -s pr-summary")
        assert "自动化测试结果" in done.stdout, done.stderr
        return done.stdout


class _CiJob(_Project):
    """The job of one CI template. The commands, their order, the conditions, the cache keys and
    the paths come from the template. Only what the CI system does with them is a stand-in."""

    def __init__(self, ci, root, machine_tmp=None):
        super().__init__(root)
        self.ci = ci
        self.kept = {}  # what the CI system keeps from run to run
        template = (_REFERENCES / "ci_templates" / _TEMPLATES[ci]).read_text(encoding="utf-8")
        self.template = template.replace("<unit>", "web").replace("/tmp/", f"{machine_tmp or self.tmp}/")
        # `npm i -g` runs before the last snapshot is restored, `npm ci` after it.
        self._tool("npm", '[ "$1" = "$NPM_FAILS" ] && exit 1; exit 0')
        self._tool("apt-get", "exit 0")
        # The first tool that reads the text of the comment can be told to wait for a file before it does.
        wait = '''[ -z "$WAIT_FOR" ] || { touch "$WAIT_FOR.asked"; until [ -e "$WAIT_FOR" ]; do sleep 0.01; done; }'''
        self._tool("jq", f'{wait}\ncat "$4"')  # jq -Rn --rawfile body FILE '{body:$body}'
        posted = f'"{self.tmp}/comment.md"'
        self._tool("gh", f'{wait}\nwhile [ "$1" != --body-file ]; do shift; done; cat "$2" > {posted}')
        self._tool("curl", f"""while [ "$1" != --data ]; do shift; done; printf '%s\\n' "$2" > {posted}""")

    def run(self, outcomes, run, attempt=1, branch="topic", **env):
        """Run the job and return the comment that it posts. On main, it posts none."""
        self.set_outcomes(outcomes)
        posted = self.tmp / "comment.md"
        posted.unlink(missing_ok=True)
        if self.ci != "jenkins":  # Jenkins may keep the workspace of the last build
            shutil.rmtree(self.results, ignore_errors=True)
        env.update({name: value.format(run=run) for name, value in _CI_ENV[self.ci].items()})
        getattr(self, f"_run_on_{self.ci}")(env, run, attempt, branch)
        return posted.read_text(encoding="utf-8") if posted.exists() else None

    def _put(self, path, content):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_bytes(content)

    def _run_on_github(self, env, run, attempt, branch):
        import yaml  # local: only these tests read YAML
        # The names that the template uses in ${{ }} and in its conditions.
        known = {"github.event_name": "push" if branch == "main" else "pull_request",
                 "github.ref_name": branch, "github.run_id": str(run), "github.run_attempt": str(attempt)}
        succeeded = True

        def fill_in(text):
            return re.sub(r"\$\{\{ (.*?) \}\}", lambda m: known.get(m[1], ""), text)

        def applies(condition):
            for term in condition.split(" && "):
                if term in ("always()", "success()"):
                    continue
                name, operator, value = re.fullmatch(r"(\S+) (==|!=) '(.*)'", term).groups()
                file = re.fullmatch(r"hashFiles\('(.*)'\)", name)
                actual = ("a hash" if (self.root / file[1]).exists() else "") if file else known.get(name, "")
                if (actual == value) != (operator == "=="):
                    return False
            return succeeded or "always()" in condition

        for step in yaml.safe_load(self.template)["jobs"]["test"]["steps"]:
            if not applies(step.get("if", "success()")):
                continue
            action, given = step.get("uses", "").split("@")[0], step.get("with", {})
            if action == "actions/cache/restore":
                key = fill_in(given["key"])
                known.update({f"steps.{step['id']}.outcome": "success",
                              f"steps.{step['id']}.outputs.cache-primary-key": key})
                found = [entry for start in (key, *fill_in(given["restore-keys"]).split())
                         for entry in reversed(self.kept) if entry.startswith(start)]
                if found:
                    self._put(given["path"], self.kept[found[0]])
            elif action == "actions/cache/save":
                key = fill_in(given["key"])
                assert key, "actions/cache/save fails without a key"
                # An entry in GitHub's cache never changes.
                self.kept.setdefault(key, (self.root / given["path"]).read_bytes())
            elif "run" in step:
                step_env = {name: fill_in(value) for name, value in step.get("env", {}).items()}
                done = self.sh(fill_in(step["run"]), **{**env, **step_env})
                succeeded = succeeded and (done.returncode == 0 or step.get("continue-on-error", False))

    def _run_on_gitlab(self, env, run, attempt, branch):
        import yaml  # local: only these tests read YAML
        pipeline = yaml.safe_load(self.template)
        job = pipeline[".tc_report_template"]
        env = {"CI_COMMIT_REF_SLUG": branch, "CI_DEFAULT_BRANCH": "main",
               "CI_MERGE_REQUEST_IID": "" if branch == "main" else "7",
               **pipeline["variables"], **job["variables"], **env}
        (cache,) = job["cache"]
        key, path, *fallbacks = [string.Template(text).substitute(env)
                                 for text in (cache["key"], *cache["paths"], *cache["fallback_keys"])]
        found = [entry for entry in (key, *fallbacks) if entry in self.kept]
        if found:
            self._put(path, self.kept[found[0]])
        done = self.sh("\n".join(job["before_script"] + job["script"]), self.root, **env)
        self.sh("\n".join(job["after_script"]), self.root, **env)
        if (done.returncode == 0 or cache.get("when") == "always") and (self.root / path).exists():
            self.kept[key] = (self.root / path).read_bytes()

    def _run_on_jenkins(self, env, run, attempt, branch):
        env = {"CHANGE_ID": "7", "CHANGE_URL": "https://example.com/pull/7", **env}
        pipeline = re.sub(r"^\s*//.*\n", "", self.template, flags=re.M).replace("${UNIT}", "web")
        stages, post = pipeline.split("\n  post {\n    always {\n")
        steps = re.compile(r"sh '''(?P<script>.*?)'''|sh '(?P<line>.*?)'|copyArtifacts\((?P<copy>.*?)\n\s*\)"
                           r'|archiveArtifacts artifacts: "(?P<archive>.*?)\*\*"', re.S)
        succeeded = True
        for step in steps.finditer(stages):
            if step["copy"]:
                (wanted,) = re.findall(r'filter: "(.*?)"', step["copy"])
                any_result = "selector: lastWithArtifacts()" in step["copy"]
                archives = [files for good, files in self.kept.values() if files and (good or any_result)]
                if archives and wanted in archives[-1]:
                    self._put(wanted, archives[-1][wanted])
            elif self.sh(step["script"] or step["line"], **env).returncode != 0:
                succeeded = False
                break
        for step in steps.finditer(post):
            if step["archive"]:
                self.kept[run, attempt] = succeeded, {
                    str(file.relative_to(self.root)): file.read_bytes()
                    for file in (self.root / step["archive"]).rglob("*") if file.is_file()}
            else:
                self.sh(step["script"], **env)


def _listed(comment, title):
    """The tests that the comment lists under a title."""
    found = re.search(rf"\*\*\S* {title}（\d+）\*\*：\n\n((?:- `.*`\n)+)", comment)
    return re.findall(r"`(.*)`", found.group(1)) if found else []


_NEW, _FIXED = "本次新增失败 / 阻塞", "本次修复"
_NOTHING_NEW, _INCOMPLETE = "无新增失败或修复", "对比不完整"


@_ON_EVERY_CI
def test_ci_comment_lists_a_new_failure(ci, tmp_path):
    job = _CiJob(ci, tmp_path)
    job.run({"unit": {A: True, B: True}}, run=1)
    comment = job.run({"unit": {A: True, B: False}}, run=2)
    assert "失败 **1**" in comment
    assert _listed(comment, _NEW) == [B]
    assert _NOTHING_NEW not in comment


@_ON_EVERY_CI
def test_ci_comment_lists_a_fixed_test_after_a_failed_run(ci, tmp_path):
    job = _CiJob(ci, tmp_path)
    job.run({"unit": {A: True, B: False}}, run=1)
    comment = job.run({"unit": {A: True, B: True}}, run=2)
    assert _listed(comment, _FIXED) == [B]
    assert _NOTHING_NEW not in comment


@_ON_EVERY_CI
def test_ci_comment_does_not_call_an_old_failure_new(ci, tmp_path):
    job = _CiJob(ci, tmp_path)
    job.run({"unit": {A: True, B: True}}, run=1)
    job.run({"unit": {A: True, B: False}}, run=2)
    comment = job.run({"unit": {A: True, B: False}}, run=3)
    assert "失败 **1**" in comment
    assert _listed(comment, _NEW) == []
    assert _NOTHING_NEW in comment


@pytest.mark.parametrize("ci", ["github", "gitlab"])  # on Jenkins, every branch is a job of its own
def test_ci_comment_of_a_new_branch_compares_with_main(ci, tmp_path):
    job = _CiJob(ci, tmp_path)
    assert job.run({"unit": {A: True, B: True}}, run=1, branch="main") is None
    comment = job.run({"unit": {A: True, B: False}}, run=2)
    assert _listed(comment, _NEW) == [B]


@_ON_EVERY_CI
def test_ci_comment_makes_no_comparison_on_the_first_run(ci, tmp_path):
    comment = _CiJob(ci, tmp_path).run({"unit": {A: True, B: False}}, run=1)
    assert "失败 **1**" in comment
    assert "上次运行" not in comment


@_ON_EVERY_CI
def test_ci_comment_of_a_run_without_results_does_not_say_nothing_is_new(ci, tmp_path):
    job = _CiJob(ci, tmp_path)
    job.configure(["unit", "api"])
    job.run({"unit": {A: True, B: True}, "api": {C: True}}, run=1)

    no_results = job.run({"unit": None, "api": None}, run=2)
    assert "总 **0**" in no_results
    assert _NOTHING_NEW not in no_results
    assert _INCOMPLETE in no_results

    half = job.run({"unit": {A: True, B: False}, "api": None}, run=3)
    assert _listed(half, _NEW) == [B]
    assert _INCOMPLETE in half

    # Runs 2 and 3 did not replace the snapshot, so this one is compared with run 1.
    finished = job.run({"unit": {A: True, B: True}, "api": {C: False}}, run=4)
    assert _listed(finished, _NEW) == [C]
    assert _INCOMPLETE not in finished


@_ON_EVERY_CI
def test_ci_comment_of_a_retried_job_compares_with_the_run_before_it(ci, tmp_path):
    job = _CiJob(ci, tmp_path)
    job.run({"unit": {A: True, B: True}}, run=1)
    job.run({"unit": {A: True, B: False}}, run=2)
    still_failing = job.run({"unit": {A: True, B: False}}, run=2, attempt=2)
    assert _listed(still_failing, _NEW) == [B]

    passing_again = job.run({"unit": {A: True, B: True}}, run=2, attempt=3)
    assert _listed(passing_again, _FIXED) == []
    assert _NOTHING_NEW in passing_again

    # The next run is compared with the last attempt, in which B passed.
    next_run = job.run({"unit": {A: True, B: False}}, run=3)
    assert _listed(next_run, _NEW) == [B]


@pytest.mark.parametrize("command, in_gate", [("i", True), ("i", False), ("ci", False)])
@_ON_EVERY_CI
def test_ci_job_that_fails_before_the_tests_does_not_lose_the_last_run(ci, command, in_gate, tmp_path):
    job = _CiJob(ci, tmp_path)
    job.configure(["unit"], unit={"matrix_gate": in_gate})
    job.run({"unit": {A: True, B: True}}, run=1)
    stopped = job.run({"unit": {A: True, B: False}}, run=2, NPM_FAILS=command)
    assert "总 **0**" in stopped
    comment = job.run({"unit": {A: True, B: False}}, run=3)
    assert _listed(comment, _NEW) == [B]


@_ON_EVERY_CI
def test_two_builds_on_one_machine_each_post_their_own_comment(ci, tmp_path):
    first, second = (_CiJob(ci, tmp_path / name, machine_tmp=tmp_path) for name in ("first", "second"))
    go = tmp_path / "go"
    with ThreadPoolExecutor() as pool:
        posted = pool.submit(first.run, {"unit": {A: True, B: True}}, run=1, WAIT_FOR=str(go))
        while not (tmp_path / "go.asked").exists() and not posted.done():
            time.sleep(0.01)
        try:  # the first build has written its comment, but not posted it yet
            comment_of_second = second.run({"unit": {A: False}}, run=1)
        finally:
            go.touch()
    assert "通过 **2** / 总 **2**" in posted.result()
    assert "通过 **0** / 总 **1**" in comment_of_second


def test_jenkins_build_does_not_find_files_of_the_last_one(tmp_path):
    job = _CiJob("jenkins", tmp_path)
    for run in (1, 2):
        job.run({"unit": {A: True}}, run=run)
    found = (job.tmp / "found-by-the-tests").read_text().split()
    assert "last-run.json" in found
    assert not {"pr-summary.md", "unit.xml", "tc-map.jsonl"} & set(found)


def test_github_job_does_not_save_a_snapshot_that_it_never_restored(tmp_path):
    job = _CiJob("github", tmp_path)
    job.run({"unit": {A: True, B: True}}, run=1)
    # The job stops before the restore step, so there is no key. A snapshot can be there all the
    # same: an old copy of the script writes one even when no test ran.
    job._tool("npm", "mkdir -p test/results; echo '{}' > test/results/last-run.json; exit 1")
    job.run({"unit": {A: True, B: False}}, run=2)
    assert len(job.kept) == 1


def test_ci_comment_is_right_when_the_report_could_not_be_published(tmp_path):
    job = _CiJob("github", tmp_path)
    job.run({"unit": {A: True, B: True}}, run=1)
    comment = job.run({"unit": {A: True, B: False}}, run=2, PUBLISHING_FAILS="1")
    assert _listed(comment, _NEW) == [B]


def test_every_command_of_a_local_run_compares_with_the_run_before_it(tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True}})
    project.sh("make report-run")
    project.set_outcomes({"unit": {A: True, B: False}})
    project.sh("make test || make report-orphans")
    for _ in range(2):
        project.sh("make report")
        assert f"### 🔴 新增失败 / 阻塞（1）\n\n- {B}\n" in project.report()
        assert _listed(project.comment(), _NEW) == [B]


def test_local_runs_with_the_same_results_are_different_runs(tmp_path):
    project = _Project(tmp_path)
    for b_passes in (True, False, False):
        project.set_outcomes({"unit": {A: True, B: b_passes}})
        project.sh("make report-run")
    # B failed in the last run too.
    assert _NOTHING_NEW in project.comment()


def test_local_run_that_crashes_does_not_lose_the_last_run(tmp_path):
    project = _Project(tmp_path)
    for outcomes in ({A: True, B: True}, None, {A: True, B: False}):
        project.set_outcomes({"unit": outcomes})
        project.sh("make report-run")
    assert _listed(project.comment(), _NEW) == [B]


def test_run_without_links_does_not_lose_the_last_run(tmp_path):
    project = _Project(tmp_path)
    # In the second run, for example, the TC helper is not loaded.
    for b_passes, unlinked in ((True, ()), (True, (A, B)), (False, ())):
        project.set_outcomes({"unit": {A: True, B: b_passes}}, unlinked)
        project.sh("make report-run")
    assert _listed(project.comment(), _NEW) == [B]


_RUN_TESTS = "python test/scripts/gen_report.py --config test/.report-config.json --run-tests"


@pytest.mark.parametrize("command", ["make report-run", "make test || true; make report", _RUN_TESTS])
def test_run_that_crashes_reports_nothing_of_the_last_run(command, tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit"], unit={"coverage_file": "test/results/coverage.xml"})
    project.results.mkdir(parents=True)
    project.set_outcomes({"unit": {A: True, B: True}})
    (project.tmp / "written/coverage.xml").write_text('<coverage lines-covered="8" lines-valid="10"/>')
    assert project.sh(command).returncode == 0
    assert "通过 **2** / 总 **2** · 📊 覆盖率 80.0%" in project.comment()
    updates = project.case_updates()
    assert updates == 2

    project.set_outcomes({"unit": None})
    assert project.sh(command).returncode != 0
    assert "通过 **0** / 总 **0**" in project.comment()
    assert "覆盖率" not in project.comment()
    assert project.case_updates() == updates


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
    assert "通过 **0** / 总 **0**" in project.comment()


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
    updates = project.case_updates()
    assert updates == 2
    project.set_outcomes({"unit": {A: True, B: False}}, unlinked=(B,))
    project.sh(command)
    assert project.case_updates() == updates + 1  # only A


def test_run_keeps_results_that_the_command_of_another_suite_has_just_written(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "api"], api={"command": "true"})
    project.results.mkdir(parents=True)
    project.set_outcomes({"unit": {A: True}, "api": {B: True}})  # the command of `unit` writes both files
    assert project.sh(_RUN_TESTS).returncode == 0
    assert "通过 **2** / 总 **2**" in project.comment()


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
    project.set_outcomes({"unit": {A: True}})
    done = project.sh(command)
    assert done.returncode != 0
    assert f"test/results/{file}" in done.stderr and "Traceback" not in done.stderr
    assert not (project.tmp / "report.md").exists()
    assert project.case_updates() == 0


def test_report_and_comment_belong_together_when_only_one_of_them_sees_the_ci(tmp_path):
    project = _Project(tmp_path)
    comments = []
    for run, b_passes in (("1", True), ("2", False), ("2", False)):  # run 2 is tried twice
        project.set_outcomes({"unit": {A: True, B: b_passes}})
        project.sh("make report-run", GITHUB_ACTIONS="true", GITHUB_RUN_ID=run)
        # For example, the comment is written in a container that does not get the variables.
        comments.append(project.comment())
    assert [_listed(comment, _NEW) for comment in comments] == [[], [B], [B]]


def test_pr_comment_mentions_a_suite_outside_the_gate_that_has_no_results(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"matrix_gate": False})
    for _ in range(2):
        project.set_outcomes({"unit": {A: True, B: True}, "device": None})
        project.sh("make report-run")
    comment = project.comment()
    assert _NOTHING_NEW in comment
    assert "另有 1 个不计入门禁的套件未产出 XML，未参与对比。" in comment


@pytest.mark.parametrize("passed_last_time", [True, False])
def test_suite_outside_the_gate_that_crashes_does_not_decide_whether_the_run_passes(passed_last_time, tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"matrix_gate": False})
    project.set_outcomes({"unit": {A: True}, "device": {C: passed_last_time}})
    project.sh("make report-run")
    project.set_outcomes({"unit": {A: True}, "device": None})
    assert project.sh("make report-run").returncode == 0
    comment = project.comment()
    assert "通过 **1** / 总 **1**" in comment
    assert "另有 1 个不计入门禁的套件未产出 XML" in comment


@pytest.mark.parametrize("cut_short", [{A: True}, {}])
def test_pr_comment_counts_tests_that_have_no_result_any_more(cut_short, tmp_path):
    project = _Project(tmp_path)
    project.set_outcomes({"unit": {A: True, B: True}})
    project.sh("make report-run")
    project.set_outcomes({"unit": cut_short})
    project.sh("make report-run")
    comment = project.comment()
    assert _NOTHING_NEW not in comment
    assert f"{2 - len(cut_short)} 个上次有结果但本次没有结果的测试" in comment


def test_pr_comment_does_not_hide_a_failing_test_without_a_tc(tmp_path):
    before, after = {A: True, "helper": True}, {A: True, "helper": False}
    comments = {}
    for bitable in (True, False):
        project = _Project(tmp_path / str(bitable), bitable)
        for outcome in (before, after):
            project.set_outcomes({"unit": outcome})
            project.sh("make report-run")
        comments[bitable] = project.comment()
    # With a Bitable, the snapshot holds only tests with a TC.
    assert _NOTHING_NEW not in comments[True]
    assert "1 个未链接 TC 的失败 / 阻塞测试" in comments[True]
    assert _listed(comments[False], _NEW) == ["test::web::helper"]
    assert _INCOMPLETE not in comments[False]


def test_matrix_check_does_not_replace_the_last_run(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"layer": "e2e", "matrix_gate": False})
    (project.unit / "matrix.md").write_text(
        f"| 模块 | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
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
    assert "状态与上次完全一致" in project.report()


# ── Links that were not used ──────────────────────────────────────────────────

def _lose_a_link(project, tc):
    """The next run also records a link of a test that gets no result."""
    with (project.tmp / "tc-map.jsonl").open("a", encoding="utf-8") as links:
        links.write(json.dumps({"test": "web::gone", "tc_ids": [tc]}) + "\n")


@pytest.mark.parametrize("bitable", [True, False])
def test_lost_link_is_reported_and_fails_only_a_strict_run(bitable, tmp_path):
    project = _Project(tmp_path, bitable)
    project.set_outcomes({"unit": {A: True}})
    for lost in (False, True):
        if lost:
            _lose_a_link(project, B)
        done = project.sh("make report-run")
        assert done.returncode == 0
        assert ("web::gone" in done.stderr) == lost
        report = project.report() if bitable else done.stdout
        assert (f"| web::gone | {B} | 结果里没有这个测试 |" in report) == lost
        assert sum("TC 关联" in line for line in project.comment().splitlines()) == lost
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
    results = {"linked": {A: "通过"}, "untracked": [], "missing_files": [], "excluded_missing_files": outside_the_gate,
               "lost_links": [{"test": "web::gone", "tc_ids": ids, "found": found}]}
    assert g._compute_exit_code(fail_on, False, results) == expected


def test_matrix_check_does_not_call_the_links_of_suites_that_it_leaves_out_lost(tmp_path):
    project = _Project(tmp_path)
    project.configure(["unit", "device"], device={"layer": "e2e", "matrix_gate": False})
    (project.unit / "matrix.md").write_text(
        f"| 模块 | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
        f"| web | {A} | — | — | — | {B}, {C} | — |\n", encoding="utf-8")
    project.set_outcomes({"unit": {A: True}})
    _lose_a_link(project, C)
    done = project.sh("make report-validate-matrix-gate MATRIX=matrix.md", TC_SIDECAR_STRICT="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "web::gone" not in done.stderr


def test_lost_links_section_gives_the_reason_and_shortens_a_long_list():
    lost = [{"test": f"a.test.ts::row {i}", "tc_ids": [A, B], "found": i % 2} for i in range(25)]
    section = "\n".join(g._lost_links_section(lost))
    assert "25 个 TC 关联" in section
    assert f"| a.test.ts::row 0 | {A}, {B} | 结果里没有这个测试 |" in section
    assert f"| a.test.ts::row 1 | {A}, {B} | 有多个同名测试，分不清是哪一个 |" in section
    assert section.count("a.test.ts::") == 20
    assert "| tc-map.jsonl:3 |  | 无法读取 |" in g._lost_links_section([{"test": "tc-map.jsonl:3", "tc_ids": [], "found": 0}])
    assert "另外 5 个" in section


def test_lost_links_section_escapes_the_test_and_its_cases():
    section = g._lost_links_section([{"test": "a.test.ts::a|b", "tc_ids": ["TC-1|2"], "found": 0}])
    assert "| a.test.ts::a\\|b | TC-1\\|2 | 结果里没有这个测试 |" in section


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
            assert test["status"] == {"FAIL": "失败", "SKIP": "跳过"}.get(tc.split("-")[1], "通过"), test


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
        assert project.case_updates() == run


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
    assert project.case_updates() == 1
    # A CI job writes the comment with a command of its own.
    assert "1 linked, 0 untracked" in project.sh(_RUN_TESTS.replace("--run-tests", "--pr-summary")).stderr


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
    # A path in the environment still counts. The other commands of a CI job use it too.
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
        "| 模块 | unit | contract | integration | e2e | manual | blocked |\n|---|---|---|---|---|---|---|\n"
        f"| web | {A}, {B}, {C} | — | — | — | — | — |\n", encoding="utf-8")
    done = project.sh("make report-validate-matrix-gate MATRIX=matrix.md")
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("failing", ["none", "pytest"])
def test_report_has_the_results_of_all_stacks(failing, tmp_path):
    project = _SeveralStacks(tmp_path)
    for run in (1, 2):
        project.sh("make report-run", FAILS=failing)
        assert sorted(project.links()[_LINKS]) == [A, B, C]
        assert project.case_updates() == 3 * run


def test_build_pr_summary_names_what_was_not_compared():
    results = {"linked": {"TC-A": "通过"}, "untracked": [{"name": "helper", "status": "失败"}],
               "missing_files": ["test/results/api.xml"]}
    diff = {"had_previous": True, "new_failures": [], "fixed": [], "flips": [],
            "newly_seen": [], "no_longer_seen": ["TC-B", "TC-C"]}
    assert ("⚠ 与上次运行的对比不完整，没有参与对比的有：1 个未产出 XML 的套件、"
            "2 个上次有结果但本次没有结果的测试、1 个未链接 TC 的失败 / 阻塞测试。"
            ) in g.build_pr_summary(results, None, diff, tc_only=True)


def test_run_names_do_not_trust_a_build_tag_outside_jenkins(tmp_path, monkeypatch):
    for names in g._CI_RUN_VARS:
        for name in names:
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("BUILD_TAG", "web-1.2")
    results = tmp_path / "unit.xml"
    names = []
    for seconds in (1, 2):
        results.write_text(f'<testsuite time="{seconds}"/>')
        names.append(set(g._run_names([{"results_file": str(results)}, {"results_file": None}])))
    assert not names[0] & names[1]


def test_runs_without_any_results_have_no_name_in_common(tmp_path, monkeypatch):
    for names in g._CI_RUN_VARS:
        for name in names:
            monkeypatch.delenv(name, raising=False)
    assert g._run_names([{"results_file": str(tmp_path / "unit.xml")}]) == []


def test_load_last_run_accepts_a_snapshot_of_an_older_script(tmp_path):
    p = tmp_path / "lr.json"
    p.write_text(json.dumps({"schema_version": 2, "timestamp": "x", "linked": {"TC-A": "通过"}}))
    assert g.load_last_run(p, run=["GITHUB_RUN_ID=2"])["linked"] == {"TC-A": "通过"}


def test_exit_with_gate_reports_a_snapshot_that_cannot_be_saved(tmp_path, monkeypatch, capsys):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("TC_LAST_RUN", str(tmp_path / "file/lr.json"))
    args = type("Args", (), {"run_tests": False, "dry_run": False, "fail_on": "any"})
    results = {"linked": {"TC-A": "通过"}, "untracked": [], "missing_files": [], "parsed_suites": 1}
    with pytest.raises(SystemExit) as ei:
        g._exit_with_gate(args, False, results, {"TC-A": "通过"})
    assert ei.value.code == 0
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
