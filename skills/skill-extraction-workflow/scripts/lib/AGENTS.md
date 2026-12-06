# Checker module contract

These files run in the shell of the adjacent checker entrypoint. They are
not standalone commands. Keep module paths relative to the installed
checker, independent of the tree under inspection.

Preserve check order, stdout and stderr, verdict status, and shared trap
lifetime when moving a check. Do not add caller-selected source paths.
The modules ship together with the entrypoint.

Validate with:
- bash skills/skill-extraction-workflow/scripts/test_check_ccl_module_loading.sh
- bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .
