# The worktree rule and the edit guard say the same thing

## Problem

The written rule puts every change, of any size, on a feature branch in its own worktree. The edit guard allowed edits in the main checkout of a repository with a single worktree and no `.worktree-only` marker, and never looked at files that a shell command writes. An agent that followed the guard broke the rule without being told.

## Decision

The rule stays as it is and the guard is tightened to match. The repository owner chose this over relaxing the rule for repositories with one developer.

A shorter path for small changes was built on this branch and withdrawn. The size of an edit says nothing about the size of its cause: a one-line symptom can come from the architecture, the process or an upstream design. The short path skipped the skills that ask that question. Every change keeps the same skills, tests, review and challenge as before.

## Design

| Part | Change |
| --- | --- |
| `hooks/guard-edit-isolation.sh` | Refuses edits in every main checkout, whichever branch it is on, and in a worktree that has the default branch checked out |
| `hooks/skill-loading.py` | Hands the source files that a shell command writes to the same guard and returns its refusal |
| `skills/worktree-isolation/SKILL.md` | Lists what the guard refuses and lets through; says where to put the worktree when the repository does not ignore `.work/`, without writing into `.git/`, which some hosts refuse |
| Handbook, OpenCode check command, `hooks/AGENTS.md` | Same scope as the guard |

The guard lets through what a worktree cannot serve: a repository without a commit, a file git ignores, a file with an unresolved merge conflict in that checkout, and personal configuration kept in git. A `.worktree-only` marker or another live worktree has no such exceptions, as before.

The guard remains the only place that decides. The shell check adds no rule of its own; it only finds the files. A refusal from it is final even when another policy would only ask a question.

Not covered: a shell write whose path cannot be read from the command, such as a path passed through a function or written by a script stored elsewhere. The text says that such a write breaks the same rule.

## Test cases, written as expected results

| Case | Expected |
| --- | --- |
| Edit in a main checkout: single worktree, on a feature branch, tracked file matching an ignore pattern | refused, with the command to go on |
| Edit in a worktree on the default branch, by name or by the remote's record | refused |
| No commit yet, ignored file, conflicted file, a dot-directory of the home directory kept in git | allowed |
| The last of these with a `.worktree-only` marker | refused |
| Shell command writing a source file in a main checkout | refused each time |
| Shell command that creates a worktree and edits in it; shell write inside a worktree | not refused by the guard |
| Shell command writing many files, a new directory, or a skill and a source file together | refused if any of them is in a main checkout |
| Shell write from a worktree into the main checkout; the same while another policy asks a question | refused |
| Shell command that creates a worktree and also writes a new directory in the main checkout | refused |
| The guard crashes, times out or lacks a tool while checking a shell command | a warning, and no allow |
| Shell write to a scratch repository in a temporary directory, from a session outside any repository | not refused |
| Shell command that writes nothing | the path parser is not loaded |

## Quality checks

- **Domain model, observability:** not applicable; no stored state, service or request path changes.
- **User experience:** the refusal names the reason and the command to go on.
- **Performance:** a shell command that writes no source file starts no new process. One that does starts the guard once for all its files.
- **Compatibility:** the guard is stricter. Editing a main checkout directly is refused in every repository; the user can turn the guard off in the host. This calls for a minor version.

## Verification stages

Local: hook suites, checks selected for the change, two live sessions. CI: the full suite. After release: nothing further is claimed.
