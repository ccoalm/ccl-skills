# specs/test-names/evidence Agent Contract

This folder has the script that records the results of the real test tools, and the review records of
this change.

Rules:

- `record_results.py` writes test data to
  `skills/test-artifact-management/references/recorded_results/`. Never edit those files by hand.
- Run the script in the sandbox that its docstring shows. Before you commit new files, search them for
  private paths and for the name of your computer.
- The script runs each tool with the command from `makefile-template.md`. If that command changes,
  change it here too, and record the tool again.

Validation:

- `python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py -k recorded_results`
