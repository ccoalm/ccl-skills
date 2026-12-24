# Coverage of the figure-lint and doc-lint checks: evidence you can rerun

**This file is useful because others can rerun it, not because it says something passed.** The frozen review packet contains only the diff, so nobody can check a claim of "green on my machine" from it. The three commands below and their expected output are in tracked files of the package.

| Command | Expected exit code | Expected lines |
| --- | --- | --- |
| `bash skills/tighten-doc/scripts/test_figure_and_doc_lint.sh` | 0 | `OK: figure-lint / doc-lint 逐谓词差分与契约五态全部符合预期` |
| `bash skills/tighten-doc/scripts/mutation_probe.sh` | 0 | `differential_sensitivity=37/37` and `mutation_probe_ok`, with no `DERIVATION-GAP` line |
| `make test-repo-gates` | 0 | `alias_audit_ok`, `r0_status=private-ok` |

The counts are those of the recorded run. Checks added later make them higher.

The success line of the first script was in Chinese at the time. It says that every check and all five contract states behaved as expected.

The first two depend **only on files in the package**: the scripts, the fixtures and the checkers are all in the diff. The third needs the maintainer's private alias file. It passed locally but **cannot be verified independently from the package**, and it is not counted as verified.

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
