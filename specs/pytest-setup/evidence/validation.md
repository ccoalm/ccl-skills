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
| The old and the new one together: `-p tc` in `addopts`, and `pytest_plugins` in `conftest.py` | 0 of 9 | 8 of 9 |

- Every 0 is the same error, before the first test: `ImportError: Error importing plugin "tc": No module named 'tc'`.
- The ninth way is `pytest "my shop"` in the folder above the project. The tests run, but the links go into that folder, where the report of the project does not look. The page says to start pytest in the folder of the project.
- Plain `pytest` in the folder above stops with the new set-up: `Defining 'pytest_plugins' in a non-top-level conftest is no longer supported`. With the old one, the tests ran without the settings of the project and without links, and pytest only warned about an unknown marker.

Some ways of starting pytest leave out the `conftest.py` next to the config. They were tried in 7.4.4, 8.3.5 and 9.2.0, with the same result in all three:

| Way | Result |
| --- | --- |
| `--noconftest` | The test runs, but nothing links it. pytest warns: `Unknown pytest.mark.tc` |
| `--confcutdir=tests` | The same |
| A test in a folder next to the project, `pytest ../shared/tests` | The same |
| pytest starts in `tests/`, and the config has `--confcutdir=.` | The test runs, but nothing links it, and pytest warns as above |
| `--noconftest --strict-markers` | pytest stops: `'tc' not found in markers configuration option` |
| `pytest --strict-markers ../shared/tests` | The same |
| `pytest ../shared/tests`, and only the config has `--strict-markers` | The test runs, but nothing links it. pytest only warns, because it does not read this config |
| `--noconftest --strict-markers`, and the config declares the marker `tc` | The test runs, nothing links it, and pytest says nothing |

If pytest starts in a folder above the project, and that folder is a unit of its own, the links go into the file of that unit. If it starts in `tests/`, and the project has no `test/.report-config.json` yet, they go to `tests/test/results/tc-map.jsonl`.

pytest reads its settings from only one place. This was tried in the same three versions:

- The set-up also works in `.pytest.ini`, `tox.ini` and `setup.cfg`. Version 9.2.0 also knows `[tool.pytest]` and `pytest.toml`, and the set-up works there too.
- If a project has its settings in `tox.ini` or `setup.cfg`, and `pythonpath` is added in `pyproject.toml`, the tests are linked, but pytest ignores the settings of the project. Only 9.2.0 says so.
- If a project has a `pytest.ini`, pytest ignores `pyproject.toml` and stops with `No module named 'tc'`. An empty `pytest.ini` is enough. In 9.2.0, the same happens with a `pytest.toml` and with an empty `.pytest.ini`.
- With `[tool.pytest]` and `[tool.pytest.ini_options]` in one file, 9.2.0 stops: `Cannot use both`.
- `pythonpath` starts in the folder of the config. With the config in `tests/pytest.ini`, pytest stops if the setting is `test`, and links the test if it is `../test`.
- If `pythonpath` already names another folder, both folders work together, in `pyproject.toml` and in `pytest.ini`.
- The form for TOML in a `pytest.ini`, `pythonpath = ["test"]`, stops pytest: `Error importing plugin "tc": No module named 'tc'`. With `pythonpath = test`, the test passes and has its link.

So the page says to add the setting where the project already has its settings, and where its path starts. It also says how to see that the set-up works.

The plan rejects `pytest_plugins` in the `conftest.py` of the test folder. With a folder named `tests`, this works like the new set-up. With a folder named `checks`, plain `pytest` stops with the same message in 7.4.4, 8.3.5 and 9.2.0. It works only if the command or `testpaths` names the folder.

## The tests of the report script

`test_gen_report.py` now takes the set-up of its Python projects from the page. These are the results of `python -m pytest -k "python or pytest" test_gen_report.py`, once with the new page and once with the old one:

| pytest | New page | Old page |
| --- | --- | --- |
| 7.0.1, 7.4.4, 8.0.2, 8.1.2, 8.2.2, 8.3.5, 8.4.2 | 154 passed, 22 failed | 135 passed, 41 failed |
| 9.2.0 | 45 passed | 26 passed, 19 failed |

- The 22 failures are tests of the CI templates. They need PyYAML, which these environments do not have, and fail with both pages. In the older versions, `-k pytest` also selects every test with a mark, so the number of selected tests is higher than in 9.2.0.
- The 19 more failures with the old page are the tests with a real Python project. They stop at once, because the old page does not show a `conftest.py`.
- An earlier form of the tests did not check which files the page shows. With it, pytest itself stopped in the same 19 tests up to 8.3.5. In 8.4.2 and 9.2.0, where both set-ups work, only two tests failed: those for the set-up on the page, which also refuse `addopts` in the config. CI installs the newest pytest, so without this check it would not notice the old set-up.

The two tests for the set-up on the page were run with 9.2.0 while something on the page was broken on purpose:

| The page | Result |
| --- | --- |
| Unchanged | 2 passed |
| `pytest_plugin` instead of `pytest_plugins` | 2 failed |
| The same, and the variables `PYTEST_ADDOPTS` and `PYTHONPATH` load the helper | 2 failed |
| Without the step for `conftest.py` | 2 failed |
| Without `pythonpath` | 2 failed |
| With `-p tc` in `addopts` again | 2 failed |
| `tc.py` goes to another folder | 2 failed |
| Another file is named in front of the block for `conftest.py` | 2 failed |

The first run used a test that did not create the folder for `tc.py`. With another folder on the page, it stopped before pytest started. The test now creates the folder, and all eight rows were run again with the same results. With another folder, pytest itself now stops: `No module named 'tc'`.

## The header of the helper

Projects copy `tc.py` without the page, so its header repeats the set-up. After the page had changed, the header still spoke only of settings "in another file". A project with `[tool.pytest]` that followed it got a second table in the same file, and 9.2.0 stops there: `Cannot use both`. The header now says to add the setting wherever the project already has its settings.

No contract asked to change both together. The rule was first added only to `tc_helpers/AGENTS.md`, which somebody who edits the page does not read, because the page is one folder above. Now `skills/test-artifact-management/references/AGENTS.md` has it too.

## The script that records real results

`specs/test-names/evidence/record_results.py` now sets up its pytest project like the page. It ran again with pytest 9.2.0. The links are the same, byte for byte, and so are the results, apart from times and memory addresses. After the header of the helper had changed, it ran once more, with the same result.

## The search for tests that already have a case

The page for Python services says to search for a case before writing a new test. A project has four IDs: in a marker, in a marker that spans several lines, and in two calls in the body of a test, one of them with underscores instead of hyphens in the ID. The old command `grep -rn 'pytest\.mark\.tc' tests/` shows one of the four. The new one, `grep -rnE 'TC[-_][A-Z]' --include='*.py' tests/`, shows all four.

## Reviews

An independent reviewer (Gemini) read the change in five passes. The first two covered all of it. Each later pass covered what had changed since the one before.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| Review | `7c35b6ee` | `af1e5d87` | 8 | [review.json](review.json) |
| Challenge: an attempt to break the change | `f0b0eb8a` | `b633730f` | 13 | [challenge.json](challenge.json) |
| Later changes, first pass | `d218a014` | `f0b0eb8a` | 6 | [delta-1.json](delta-1.json) |
| Later changes, second pass | `96caafa9` | `d218a014` | 4 | [delta-2.json](delta-2.json) |
| Later changes, third pass | `e63a5698` | `96caafa9` | 4 | [delta-3.json](delta-3.json) |

The first two were compared with main as it was then. After the last pass, one sentence in the register was corrected, see its finding 4. This replaced the commit `e63a5698` before anything was pushed.

What became of each finding:

**Review**

1. **The test passes without the `conftest.py`, or with a misspelled setting in it.** Correct. The test now also uses a marker, which needs the plugin.
2. **The test passes with the old set-up, because CI has only the newest pytest.** Correct. The test now refuses `addopts` in the config from the page.
3. **`PYTHONPATH` and `PYTEST_ADDOPTS` of the computer can hide a broken page.** Correct. The test empties both.
4. **Some ways of starting pytest leave the helper out, and the page does not say so.** Correct. The page now names them, and says how to see that the set-up works.
5. **The folder `api` in the examples can be misunderstood.** Correct. The page now says without an example where to start pytest.
6. **The guide and the header of the helper do not say what to do with an existing `pytest_plugins`, `-p tc` or `pytest.ini`.** Correct. Now they do.
7. **"The top `conftest.py`" can be misunderstood, and the search for a case misses IDs with underscores.** Correct, both.
8. **The script that records real results still uses the old set-up.** Rejected at first, because it sets the path itself, and corrected after the challenge.

**Challenge**

1. **pytest 9 also reads `[tool.pytest]` and `pytest.toml`.** Correct. The page names them.
2. **With the config in a folder below, `pythonpath` starts there.** Correct. The page says where the path starts.
3. **An empty `pytest.ini` counts, and `pythonpath` can already be set.** Correct. The page says both.
4. **`--confcutdir=.` and `--pyargs`.** Not taken. The page names `--confcutdir` for a folder below and tests outside of the folder, and both cases belong to these. pytest warns as the page says.
5. **`--strict-markers` stops pytest only on the command line, and a declared marker hides the warning.** Correct. The page says both.
6. **The links can go into the file of another unit.** Correct. The page says so.
7. **The test takes the blocks from the page without checking which ones it got, and copies the helper to a fixed place.** Correct. It now checks the list of files, and takes the place from the page.
8. **An unusual computer can change the result of the test.** Not taken. With pytest only in `PYTHONPATH`, or with pytest 6, the test fails, and nobody takes it for a success. Only an installed module named `tc` could hide a missing `pythonpath`, and CI has none.
9. **The script that records real results.** Correct, see finding 8 of the review.
10. **The guide sends people to the `conftest.py` next to `pyproject.toml`, also if the config is elsewhere.** Correct.
11. **The plan says that both set-ups link the same tests, and speaks of every version.** Correct. It now names the exceptions and version 7.0.
12. **One table leaves out version 7.0.1.** Correct. It was run and added.
13. **The row "Both at once" can be misunderstood.** Correct. It now says what "both" means.

**Later changes, first pass**

1. **The page does not say that `pytest.toml` needs the form for TOML, and names only one empty file.** Not taken. pytest stops before the first test and names the cause.
2. **A `conftest.py` next to a config outside of the tests is not loaded.** Not taken. The page says that pytest does not load it for tests outside of its folder, and how to notice.
3. **`--confcutdir=.` and `--pyargs`, as in the challenge.** Not taken.
4. **An unusual computer, as in the challenge.** Not taken.
5. **The test does not create the folder for the helper. It also passes if the page puts the helper into the project folder.** The first half is correct, and the test now creates the folder. The second is not taken: in pytest's usual import mode, a helper in the project folder is found, so such a page would work.
6. **The header of the helper has fallen behind the page.** Correct, see "The header of the helper" above.

**Later changes, second pass**

1. **The header does not list every file, the form for INI files, the start of the path and the version.** Not taken. It says to add the setting where the project already has its settings, and a wrong form stops pytest before the first test. The complete list is on the page.
2. **The rule to change the page and the header together is not in the contract of the folder with the page.** Correct. Now it is.
3. **The test passes with the helper in the project folder, as in the first pass.** Not taken. `--import-mode=importlib` was tried by hand in eight versions with the place on the page, see "With real pytest" above.
4. **A row in the register says that the header names the same places as the page, and this record does not mention the header.** Correct. The next row says what the header really covers, and this record has a section about it.

**Later changes, third pass**

1. **The header, as in the second pass.** Not taken, for the same reason.
2. **The contract of the helpers now repeats a rule of the folder above.** Not taken. The two say the same, and the rule in `tc_helpers/AGENTS.md` also covers the other direction, from the helper to the page. A row in the register points to its words.
3. **The test and the helper in the project folder, as before.** Not taken.
4. **The new row in the register gives a wrong cause: the rule was added together with the correction of the header, so it cannot be why the header fell behind.** Correct. The history of the file confirms it, and the row now says that no contract asked for both at that time. The missing notes in this record are added.
