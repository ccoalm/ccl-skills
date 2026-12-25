# skills/test-artifact-management/references Agent Contract

References here define testcase/report generation behavior and helper
conventions consumed by product repositories.

Rules:

- Keep examples source-neutral and free of private project names, tokens,
  hostnames, or personal paths.
- Report generation must not fabricate pass status; blocked, skipped, failed,
  and unlinked cases must remain distinguishable.
- Read-modify-write examples must fail loudly on read/write errors and preserve
  existing state.
- Behavioral changes to report semantics need tests.
- A change to a set-up in `tc-marker-conventions.md` must also reach the header of its helper in
  `tc_helpers/`, because projects copy the helper without the page.
- `run_pytestless.py` must be able to run every test of `test_gen_report.py`, on a machine without pytest.
  If a new test uses something else of pytest, add it to the stand-in there.

Validation:

- `python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py`
- After a change to `run_pytestless.py`, in this folder:
  `python3 run_pytestless.py test_gen_report.py`
