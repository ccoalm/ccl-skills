# Private replay readout

Material: one real Codex code-mode repair session, truncated at each of its four
stops (labels S1 to S4), with the Stop payload the host would send. The material
is private local data and is not committed; only these labels and results are.

Each stop ran `host-input.py proposed-next` with a fresh empty `HOME` and
`TMPDIR` (the once-per-turn claim lives under the temp directory, so a reused
one turns a second run silent), in three packages:

- base: the installed plugin release the session ran with;
- branch + installed skills: this branch's `hooks/` beside the installed
  `skills/` bodies the session actually read (the shape of the next release,
  whose bundled skills match what its hook compares against);
- branch worktree: this branch as checked out, including its `defect-diagnosis`
  text edit.

| Stop | Final message shape | base | branch + installed skills | branch worktree |
| --- | --- | --- | --- | --- |
| S1 | verified repair report, no label, changes kept uncommitted | silent | handoff reminder | silent |
| S2 | answer to the user's question about why nothing was committed | silent | handoff reminder | silent |
| S3 | local commit reported, not pushed, no label | silent | handoff reminder | silent |
| S4 | asks whether to push and open the MR now | silent | decision recheck | decision recheck |

Before the `defect-diagnosis` text edit, the branch-worktree column matched the
branch + installed skills column on all four stops.

Transcript summary from the branch package for S1 and S4: one edit path (the
single applied patch; the patch a `PreToolUse` hook denied has no `FileChange`
record and is not counted), six skills completed through chunked `sed -n` reads,
including `defect-diagnosis`, and `unverifiable_reads` true because several
compound commands also named `SKILL.md`.

The worktree column is silent on S1 to S3 because the session read the older
`defect-diagnosis/SKILL.md` bytes, which no longer match this branch's copy; S4
still gets the decision recheck from the edit alone. That is the intended safe
degradation: a read is credited only against the bytes the hook's own package
ships.

Not covered: no host-generated transcript pairs this branch's hook with this
branch's own skill bodies, because the session read the older bytes and its
events cannot be regenerated without inventing them. The matching-bytes path is
covered by the branch + installed skills column and the synthetic tests; the
first live Codex session on the next release is the remaining check.
