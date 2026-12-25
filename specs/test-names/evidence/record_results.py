#!/usr/bin/env python3
"""Run the real test tools with the TC helpers, and keep what they write as test data.

    record_results.py <tool> <folder>

The folder is empty. For Vitest, Jest and Playwright it has a node_modules folder with the tools.

The result file (.xml) and the links (.jsonl) go to the folder recorded_results next to
test_gen_report.py. A test there checks that each link finds its own test.

All projects have the same kinds of tests: equal names in different groups and files, names with
blanks and special characters, rows of a table, skipped and failing tests. The ID of a case says
which result its test gets. A second file has the same tests without IDs.

The files must not show on which computer they were made. So give the folder and the computer
neutral names:

    bwrap --dev-bind / / --tmpfs /mnt --bind <node_modules> /mnt/shop/node_modules \\
        --unshare-uts --hostname shop python3 record_results.py vitest /mnt/shop
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[3] / "skills/test-artifact-management/references"

TYPESCRIPT = """import { describe, test } from '%s'
import { createTcSuite, tc } from '../../test/tc'

const { tcTest, tcDescribe } = createTcSuite(test, describe)
const passes = () => {}
const fails = () => { throw new Error('as planned') }

tcTest('TC-PASS-01', 'login', passes)

tcDescribe('Auth', () => {
  tcTest('TC-FAIL-02', 'login', fails)
  tcDescribe('as admin', () => {
    tcTest('TC-PASS-03', 'login', passes)
  })
  tcTest.skip('TC-SKIP-04', 'skipped', fails)
  tcTest.todo('TC-SKIP-05', 'planned')
  tcTest('TC-PASS-06', 'quotes \\' " & <tag> $name 100%%', passes)
  tcTest('TC-PASS-11', 'its case again in the body', () => { tc('TC-PASS-11'); tc('TC_PASS_11') })
  tcTest('TC-PASS-13', 'a b', passes)
  tcTest('TC-FAIL-14', 'a  b', fails)
  tcTest('TC-PASS-15', 'two\\nlines and a\\ttab', passes)
})

tcDescribe('Rows', () => {
  tcTest.each([['a b', 1], ['c', 2]])('TC-PASS-07', '%%s is %%i%%%%', passes)
  tcTest.each([{ name: 'x', role: { id: 1 } }])('TC-FAIL-08', '$name has $role.id and $role', fails)
  tcTest.each([1, 2])('TC-FAIL-09', 'the same title for each row', fails)
  tcTest.each([[null, [1, 2]], [{ a: 1 }, 'b']])('TC-PASS-12', '$0 and $1', passes)
})

describe('Plain group', () => {
  test('in the body', () => { tc('TC-PASS-10') })
})
"""

DART = """import 'package:test/test.dart';

import '../tc.dart';

void main() {
  tcTest(['TC-PASS-01'], 'login', () {});

  tcGroup('Auth', () {
    tcTest(['TC-FAIL-02'], 'login', () => fail('as planned'));
    tcGroup('as admin', () {
      tcTest(['TC-PASS-03'], 'login', () {});
    });
    tcTest(['TC-SKIP-04'], 'skipped', () => fail('no'), skip: true);
    tcTest(['TC-PASS-05'], 'quotes \\' " & <tag> \\$name 100%', () {});
    tcTest(['TC-PASS-12'], 'a b', () {});
    tcTest(['TC-FAIL-13'], 'a  b', () => fail('as planned'));
    tcTest(['TC-PASS-14'], 'two\\nlines and a\\ttab', () {});
  });

  tcGroup('Skipped group', () {
    tcTest(['TC-SKIP-06'], 'login', () => fail('no'));
  }, skip: true);
"""

OPTIONS = """
  tcGroup('Skipped by the platform', () {
    tcTest(['TC-SKIP-10'], 'login', () => fail('no'));
  }, onPlatform: {'vm': Skip('not here')});

  tcGroup('Too slow', () {
    tcTest(['TC-FAIL-11'], 'login', () => Future.delayed(Duration(seconds: 1)));
  }, testOn: 'vm', timeout: Timeout(Duration(milliseconds: 50)));
"""

WIDGETS = """
  tcGroup('Widgets', () {
    tcTestWidgets(['TC-FAIL-07'], 'login', (tester) async => fail('as planned'));
    tcTestWidgets(['TC-SKIP-08'], 'skipped', (tester) async => fail('no'), skip: true);
    tcTestWidgets(['TC-PASS-09'], 'on each side', (tester) async {},
        variant: ValueVariant({'left', 'right'}));
  });
"""

PLAYWRIGHT = """import { test } from '@playwright/test'

test('login', { annotation: { type: 'tc', description: 'TC-PASS-01' } }, () => {})

test.describe('Auth', () => {
  test('login', { annotation: { type: 'tc', description: 'TC-FAIL-02' } }, () => { throw new Error('as planned') })
  test.skip('skipped', { annotation: { type: 'tc', description: 'TC-SKIP-03' } }, () => {})
})

test.describe('Billing', { annotation: { type: 'tc', description: 'TC-PASS-04' } }, () => {
  test('login', () => {})
})
"""


def without_links(code):
    """The same tests, but they do not say which case they belong to."""
    code = re.sub(r"(?m)^.*(createTcSuite|tc\.dart).*\n", "", code)
    code = re.sub(r"\btc\('.*?'\)|\[?'TC-\w+-\d+'\]?, |\{ annotation: .*? \} \}, ", "", code)
    return re.sub(r"\btc(Test|TestWidgets|Describe|Group)\b", lambda name: name[1][0].lower() + name[1][1:], code)


def helper(name):
    return (REFERENCES / "tc_helpers" / name).read_text(encoding="utf-8")


def files_of(tool):
    if tool in ("pytest", "go"):
        sys.path.insert(0, str(REFERENCES))
        import test_gen_report  # its Python and Go tests also run in CI. It needs pytest, so only import it here.
    if tool == "pytest":
        code = test_gen_report._PYTHON_NAMES
        return {"tests/v1.2/test_names.py": code, "tests/unlinked/test_unlinked.py": test_gen_report._without_links(code),
                "test/tc.py": helper("tc.py"), "conftest.py": 'pytest_plugins = ["tc"]\n',
                "pytest.ini": "[pytest]\npythonpath = test\naddopts = -m 'not slow'\nmarkers = slow\n"}
    if tool == "go":
        code = test_gen_report._GO_NAMES
        return {"auth.v2/login_test.go": code, "unlinked/login_test.go": test_gen_report._without_links(code),
                "testkit/tc/tc.go": helper("tc.go"), "go.mod": "module example.test/shop\n\ngo 1.18\n"}
    if tool in ("vitest", "jest"):
        code = TYPESCRIPT % {"vitest": "vitest", "jest": "@jest/globals"}[tool]
        package = {"type": "module"} if tool == "vitest" else {"jest": {"preset": "ts-jest"}}
        options = {"module": "node16", "strict": True, "skipLibCheck": True}
        return {"src/sign in/auth.test.ts": code, "src/unlinked/auth.test.ts": without_links(code),
                "test/tc.ts": helper("tc.ts"), "tsconfig.json": json.dumps({"compilerOptions": options}),
                "package.json": json.dumps({"name": "shop", "private": True, **package})}
    if tool == "playwright":
        return {"tests/auth.spec.ts": PLAYWRIGHT, "tests/unlinked.spec.ts": without_links(PLAYWRIGHT),
                "package.json": '{"name": "shop", "private": true}'}
    code, tc_dart = DART + OPTIONS + "}\n", helper("tc.dart")
    pubspec = "name: shop\nenvironment: {sdk: ^3.0.0}\ndev_dependencies: {test: any}\n"
    if tool == "flutter":
        # What the note above tcTestWidgets says: remove the `//`, and import flutter_test.
        start = tc_dart.index("// void tcTestWidgets(")
        tc_dart = tc_dart[:start] + re.sub(r"(?m)^// ?", "", tc_dart[start:])
        code, tc_dart = (text.replace("package:test/test.dart", "package:flutter_test/flutter_test.dart")
                         for text in (DART + WIDGETS + "}\n", tc_dart))
        pubspec = ("name: shop\nenvironment: {sdk: ^3.0.0}\ndependencies: {flutter: {sdk: flutter}}\n"
                   "dev_dependencies: {flutter_test: {sdk: flutter}}\n")
    return {"test/sign-in/auth_test.dart": code, "test/unlinked/auth_test.dart": without_links(code),
            "test/tc.dart": tc_dart, "pubspec.yaml": pubspec}


# As on the page makefile-template.md. It has no command for Playwright, and none for Dart without Flutter.
COMMANDS = {
    "pytest": "pytest tests/ --junit-xml=test/results/test.xml -v",
    "go": "go test -count=1 ./... -v 2>&1 | go-junit-report -set-exit-code > test/results/go.xml",
    "vitest": "npx vitest run --reporter=junit --outputFile=test/results/test.xml",
    "jest": "JEST_JUNIT_OUTPUT_DIR=test/results JEST_JUNIT_CLASSNAME='{filepath}' npx jest --reporters=default --reporters=jest-junit",
    "dart": "dart pub get --offline && dart test --reporter json | tojunit --output test/results/dart.xml",
    "flutter": "flutter pub get --offline && flutter test --machine | tojunit --output test/results/flutter.xml",
    "playwright": "PLAYWRIGHT_JUNIT_OUTPUT_NAME=test/results/test.xml npx playwright test --reporter=junit",
}


def version(command, before=""):
    done = subprocess.run(command, shell=True, capture_output=True, text=True, check=True)
    return re.search(before + r"\D*(\d+\.\d+\.\d+)", done.stdout)[1]


def node_version(package):
    return json.loads(Path("node_modules", package, "package.json").read_text())["version"]


def name_with_versions(tool):
    if tool == "pytest":
        return f"pytest-{version('pytest --version')}"
    if tool == "go":
        return f"go-junit-report-{version('go version -m $(which go-junit-report)', 'go-junit-report/v2')}"
    if tool in ("dart", "flutter"):
        return f"{tool}-{version(f'{tool} --version')}-junitreport-{version('dart pub global list', 'junitreport')}"
    if tool == "jest":
        return f"jest-{node_version('jest')}-jest-junit-{node_version('jest-junit')}"
    return f"{tool}-{node_version({'playwright': '@playwright/test'}.get(tool, tool))}"


def main(tool, folder):
    root = Path(folder)
    for file, text in {**files_of(tool), "test/.report-config.json": "{}"}.items():
        (root / file).parent.mkdir(parents=True, exist_ok=True)
        (root / file).write_text(text, encoding="utf-8")
    (root / "test/results").mkdir()
    os.chdir(root)
    env = {name: value for name, value in os.environ.items() if not name.startswith("TC_") and name != "CI"}
    subprocess.run(["bash", "-c", COMMANDS[tool]], env={**env, "TC_SIDECAR_STRICT": "1"})
    recorded = REFERENCES / "recorded_results"
    recorded.mkdir(exist_ok=True)
    for old in recorded.glob(f"{tool}-*"):
        old.unlink()
    name = name_with_versions(tool)
    [results] = Path("test/results").glob("*.xml")
    shutil.copyfile(results, recorded / f"{name}.xml")
    if tool != "playwright":  # it writes the IDs into the result file
        shutil.copyfile("test/results/tc-map.jsonl", recorded / f"{name}.jsonl")
    print(f"\nrecorded {name}")


if __name__ == "__main__":
    main(*sys.argv[1:])
