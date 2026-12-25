# A pytest set-up that starts with every version from 7.0 on

## Problem

A Python project needs two settings for the test helper: pytest has to find `tc.py`, and it has to load the file as a plugin. The page about the helpers put both into the pytest config, with `pythonpath = ["test"]` and `addopts = ["-p", "tc"]`.

With pytest 8.3 and older, no test runs any more:

```text
ImportError: Error importing plugin "tc": No module named 'tc'
```

The page does not say which versions work, and the message does not say what to change.

## Cause

pytest imports the plugins that `-p` names while it still reads its settings. Up to version 8.3, it adds the folders of `pythonpath` only after that. Since 8.4, it adds them first. The page had only been checked with a newer version.

The tests could not show this, because they did not follow the page. They put the folder into the variable `PYTHONPATH`, and that works with every version.

## Change

The project loads the plugin in the `conftest.py` next to the pytest config:

```python
pytest_plugins = ["tc"]
```

Every version that knows `pythonpath` (7.0 and newer) adds its folders before it reads this file.

| Place | Change |
| --- | --- |
| `tc-marker-conventions.md`, set-up for Python | The new set-up. It also says what to do if the project already has pytest settings or already loads plugins, why `-p tc` is wrong, where to start pytest, and how to see that the set-up works |
| Instructions at the top of `tc.py` | The same set-up |
| `docs/auto-test-manual.md`, set-up and questions | The same set-up |
| `docs/feishu-binding-handbook.md`, table of problems | Names the new setting |
| `python-service-dev`, page on tests | Names the new setting. The search for tests that already have a case now also finds calls in the body of a test, and markers that span several lines |
| `test_gen_report.py` | Every test with a real Python project takes the set-up from the page |
| `specs/test-names/evidence/record_results.py` | The script that records real test results uses the same set-up |

## Other ways that were rejected

- **Keep `-p tc` and ask for pytest 8.4.** A project would have to update pytest before it could link its first test.
- **Both settings.** The older versions stop as before.
- **Set `PYTHONPATH` in the Makefile.** Then pytest works with `make`, but not in an editor or when someone starts it by hand.
- **Put the line into `tests/conftest.py`.** pytest reads this file early enough only if the folder's name starts with `test`, or if the command or the setting `testpaths` names the folder.

## What changes for a project

- A project that has the old set-up and pytest 8.4 or newer can leave it as it is. Both set-ups link the same tests, as long as pytest loads the `conftest.py` next to the config. With `--noconftest`, for example, only the old one does.
- If someone starts plain `pytest` in a folder above the project, it now stops, and the message names the file and the rule. With the old set-up, the tests ran without the config of the project and without links, and pytest only warned about an unknown marker.

## Quality checks

- **User experience:** someone who follows the page gets tests that start, with every version from 7.0 on. Older versions do not know `pythonpath`, and the page says so.
- **Business rules, observability, performance, security:** not affected. Only the place where the plugin is named changes, not what it does.

## Acceptance

- With the set-up on the page, pytest 7.0.1 to 9.2.0 start and link every test, for all tests, one file, one test, a subfolder, a full path, and tests in parallel.
- A test sets up one project with `pyproject.toml` and one with `pytest.ini`, both from the page. With the old page, it fails in every version of pytest, also in the newest, which would accept the old set-up.

**Review:** one independent review and one challenge, and another pass over every later change.
