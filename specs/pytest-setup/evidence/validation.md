# Checks of the pytest set-up

The cause, the new set-up and the ways that were rejected are in the [plan](../plan.md).

## With real pytest

A small project in a folder with a space in its name has six tests: in two folders, in a class, one skipped, and one that names its case with a call in its body. The set-up runs in eight versions of pytest (7.0.1, 7.4.4, 8.0.2, 8.1.2, 8.2.2, 8.3.5, 8.4.2 and 9.2.0), started in nine ways:

- all tests, with `python -m pytest` and with `pytest`
- one file, and one test
- from the folder of the tests, and from the folder above the project
- with the full path, with `--import-mode=importlib`, and in parallel with `pytest-xdist`

A way counts as right if pytest runs all the tests that it should and the report script finds the link of each.

| Set-up | 7.0.1 to 8.3.5 | 8.4.2 and 9.2.0 |
| --- | --- | --- |
| Before: `-p tc` in `addopts`, in `pyproject.toml` or in `pytest.ini` | 0 of 9 | 8 of 9 |
| Now: `pytest_plugins` in `conftest.py`, with `pyproject.toml` or with `pytest.ini` | 8 of 9 | 8 of 9 |
| Now, and the folder of the tests has a `conftest.py` of its own | 8 of 9 | 8 of 9 |
| Now, and the setting `testpaths` names the folder of the tests | 8 of 9 | 8 of 9 |
| Both at once | 0 of 9 | 8 of 9 |

- Every 0 is the same error, before the first test: `ImportError: Error importing plugin "tc": No module named 'tc'`.
- The ninth way is `pytest "my shop"` in the folder above the project. The tests run, but the links go into that folder, where the report of the project does not look. The page says to start pytest in the folder of the project.
- Plain `pytest` in the folder above stops with the new set-up: `Defining 'pytest_plugins' in a non-top-level conftest is no longer supported`. With the old one, the tests ran without the settings of the project and without links, and pytest only warned about an unknown marker.

Some ways of starting pytest leave out the `conftest.py` next to the config. They were tried in 7.4.4, 8.3.5 and 9.2.0, with the same result in all three:

| Way | Result |
| --- | --- |
| `--noconftest` | The test runs, but nothing links it. pytest warns: `Unknown pytest.mark.tc` |
| `--confcutdir=tests` | The same |
| A test in a folder next to the project, `pytest ../shared/tests` | The same |
| `--noconftest --strict-markers` | pytest stops: `'tc' not found in markers configuration option` |

pytest reads its settings from only one file. This was tried in the same three versions:

- The set-up also works in `.pytest.ini`, `tox.ini` and `setup.cfg`.
- If a project has its settings in `tox.ini` or `setup.cfg`, and `pythonpath` is added in `pyproject.toml`, the tests are linked, but pytest ignores the settings of the project. Only 9.2.0 says so.
- If a project has a `pytest.ini`, pytest ignores `pyproject.toml` and stops with `No module named 'tc'`. An empty `pytest.ini` is enough.

So the page says to add the setting to the file that the project already uses. It also says how to see that the set-up works.

The plan rejects `pytest_plugins` in the `conftest.py` of the test folder. With a folder named `tests`, this works like the new set-up. With a folder named `checks`, plain `pytest` stops with the same message in 7.4.4, 8.3.5 and 9.2.0. It works only if the command or `testpaths` names the folder.

## The tests of the report script

`test_gen_report.py` now takes the set-up of its Python projects from the page. These are the results of `python -m pytest -k "python or pytest" test_gen_report.py`, once with the new page and once with the old one:

| pytest | New page | Old page |
| --- | --- | --- |
| 7.4.4, 8.0.2, 8.1.2, 8.2.2, 8.3.5 | 154 passed, 22 failed | 135 passed, 41 failed |
| 8.4.2 | 154 passed, 22 failed | 152 passed, 24 failed |
| 9.2.0 | 45 passed | 43 passed, 2 failed |

- The 22 failures are tests of the CI templates. They need PyYAML, which these environments do not have, and fail with both pages. In the older versions, `-k pytest` also selects every test with a mark, so the number of selected tests is higher than in 9.2.0.
- Up to 8.3.5, the 19 more failures with the old page are exactly the tests with a real Python project.
- CI installs the newest pytest, where both set-ups work. So the test for the set-up on the page also refuses `addopts` in the config. These are the two failures in 8.4.2 and 9.2.0.

The same test was run with 9.2.0 while something on the page was broken on purpose:

| The page | Result |
| --- | --- |
| Unchanged | 2 passed |
| `pytest_plugin` instead of `pytest_plugins` | 2 failed |
| The same, and the variables `PYTEST_ADDOPTS` and `PYTHONPATH` load the helper | 2 failed |
| Without the step for `conftest.py` | 2 failed |
| Without `pythonpath` | 2 failed |
| With `-p tc` in `addopts` again | 2 failed |

## The search for tests that already have a case

The page for Python services says to search for a case before writing a new test. A project has four IDs: in a marker, in a marker that spans several lines, and in two calls in the body of a test, one of them with underscores instead of hyphens in the ID. The old command `grep -rn 'pytest\.mark\.tc' tests/` shows one of the four. The new one, `grep -rnE 'TC[-_][A-Z]' --include='*.py' tests/`, shows all four.
