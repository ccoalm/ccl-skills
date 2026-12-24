# Coverage of the figure-lint and doc-lint checks: evidence you can rerun

**This file is useful because others can rerun the commands, not because it says that they passed.** A reviewer receives only the diff and cannot check a claim of "green on my machine" from it. The three commands below run tracked files, and their expected output is in tracked files too.

| Command | Expected exit code | Expected lines |
| --- | --- | --- |
| `bash skills/tighten-doc/scripts/test_figure_and_doc_lint.sh` | 0 | `OK: figure-lint / doc-lint 逐谓词差分与契约五态全部符合预期` |
| `bash skills/tighten-doc/scripts/mutation_probe.sh` | 0 | `differential_sensitivity=37/37` and `mutation_probe_ok`, with no `DERIVATION-GAP` line |
| `make test-repo-gates` | 0 | `alias_audit_ok`, `r0_status=private-ok` |

The counts are from the recorded run and grow as checks are added.

The success line of the first script was in Chinese at the time. It says that every check behaved as expected, and so did all five states of the figure contract. That is `figure-contract.json`, the file that declares the allowed canvas ratios, font sizes and colors; it can be missing, matched, not matched, corrupt, or spread over several directories.

`mutation_probe.sh` removes one check at a time and runs the first script again. `differential_sensitivity=37/37` means that the script failed for each of the 37. A `DERIVATION-GAP` line would name a check that the probe had left out of its list.

The first two depend **only on files in the reviewed diff**: the scripts, the fixtures and the checkers. The third needs the maintainer's private alias file, a list of private names that must not appear in the repository. Its two expected lines mean that the search for those names ran and found none. It passed locally, but **a reviewer cannot verify it independently**, and it is not counted as verified.

## Results of this run

For comparison only; they do not replace a rerun.

- `test_figure_and_doc_lint.sh` exit=0 — OK: figure-lint / doc-lint 逐谓词差分与契约五态全部符合预期
- `mutation_probe.sh` exit=0 — differential_sensitivity=37/37

`mutation_probe.sh` derives the list of checks from the checkers' source with a regular expression; it is not written by hand:

```
C4-EDGE-DIRECTION C4-EDGE-LABEL C4-EDGE-VAGUE C4-LEGEND C4-TITLE C4-VIEWBOX 
CARRIER-IMBALANCE CONTRACT-COLOR-TOKEN CONTRACT-FONT-SCALE CONTRACT-INVALID 
CONTRACT-MISSING CONTRACT-RATIO CONTRAST-UNSUPPORTED CVD-DISTANCE FIG-ORPHAN 
FIG-REF-DANGLING FIGURE-A11Y-STRUCTURE FIGURE-IS-A-LIST FLOW-DIRECTION-MIXED GEOMETRY 
GRAPH-CROSSINGS GROUPING ICD203-9-SHOULD-BE-CHART PARSE READ SVG-OVERFLOW TABLE-NO-UNIT 
TABLE-UNFILLED TABLE-WIDE THEME-CONTRAST THEME-PURE-BLACK THEME-UNASSESSED 
VALUE-SHOULD-BE-TOKEN WCAG-131-FAKE-HEADING WCAG-131-TABLE WCAG-143 
```

## The denominator shrank twice without anyone noticing

Both were defects in the probe itself.

1. The regular expression recognized only `add(...)` and error tuples. It missed `CONTRACT-MISSING` and `CONTRACT-INVALID`, which go through `findings.append({'code': ...})`.
2. It listed the severities as `ERROR|WARN`, so changing a check to `INFO` **removed it from the denominator**. The total looked complete while one check was no longer covered. It now matches severities with `[A-Z]+` instead of a list.

**Lesson:** if a property of the code under test decides the denominator of a coverage score, changing that property can improve the score without anyone noticing.
