# A review finding that names a range of lines

**What went wrong.** `skills/code-review/scripts/review_diff.py` asks the reviewer for findings of the form `<path>:<line>`. On 2026-12-24, a review of nine minutes ended with a finding at `docs/installation.md:45-52`. The script could not read this line, so the whole answer counted as unreadable, and the review had to run again.

**Why the script is strict.** A finding that it cannot read must not disappear in the text of the finding before it. So one such line makes the whole answer unreadable. For a range this is not necessary: it says clearly where the problem starts.

**What changed.** A range with a hyphen or an en dash counts at its first line. The result still holds one number for each finding, so nothing that reads the results has to change.

| Line at the end of a finding | Before | Now |
| --- | --- | --- |
| `a.py:2` | read | read |
| `docs/installation.md:45-52`, `a.py:2–4` | unreadable | read, at the first line |
| `a.py:52-45` | unreadable | read, at the first number |
| `a.py:2-`, `a.py:2, 4`, `a.py:2-4 and b.py:3` | unreadable | unreadable |
| a range after a path with a colon or a comma: `a.py:2-4,b.py:3-5`, `a.py,b.py:3-5`, `a.py:2:10-20`, and also `logs/10:30.txt:4-5` | unreadable | unreadable |
| `a.py:2-4,b.py:3` | read, with the wrong path `a.py:2-4,b.py` | the same: this line ends in one number, and the change is only about ranges |
| a path with a space | unreadable | unreadable |

**Checks**

- The new case in `skills/code-review/scripts/test_review_diff.sh` has one finding with a hyphen and one with an en dash. It failed before the change: "expected 'findings', got 'inconclusive'". Now the whole file passes.
- A second case has eight unreadable forms with half a range or more than one place. The first version of the change read two of them with a wrong path (`a.py:2-4,b.py`, `a.py:2`), and the second version three others (`a.py,b.py`, `a.py:L2-L4,b.py`, `a.py:`). Each time, the case failed first. Now it passes.
- A third case has a finding that can be read, followed by one that cannot. The answer still counts as unreadable, so the second finding does not disappear in the text of the first.
- The line from the real answer is read as `docs/installation.md`, line 45.

**Only one place reads this form.** The other runner, `review_gate.sh`, gets JSON in which `line` is a number.

**Reviews.** An independent review of the first version and a challenge found three things, and two were right: the two forms with a wrong path, and the missing case for unreadable forms. The third is declined: a range that runs backwards, such as `a.py:52-45`, is read at its first number. It still names one place in one file, and to refuse it would mean to throw away the whole review again, which is the mistake that this change corrects.

A last pass over the corrected version found four more points. Three are corrected: the three other forms with a wrong path, a test that could have read the result of the run before it, and the missing case for a finding that hides behind another. The fourth asked to describe exactly which forms are unreadable, and the table above now does. That pass also named `a.py:2-4,b.py:3`. It was read with a wrong path before this change, too, and stays as it is.
