# Validation

## OpenCode idle probe

OpenCode (external) 2.5.1 and 2.4.4 both returned the following sequences through
the session context method at experimental idle. The 2.4.4 plugin session source
defines the idle hook before transition to idle.

In an empty working directory with isolated HOME and XDG paths, a loopback
OpenAI-compatible mock replied according to the prompt. A probe plugin recorded
message types and the last text for the session ID supplied to the callback.

| Command | Exit | Ordered types | Final text prefix |
| --- | --- | --- | --- |
| `opencode run --standalone "first prompt"` | 0 | user, assistant | Turn 1 reply. |
| `opencode run --standalone --continue "second prompt"` | 0 | user, assistant, idle, user, assistant | Turn 2 reply. |

Both calls used the same session within each pair. Version numbers describe observations only.

## Regression evidence and self-review

* Before the change, idle returned null on the first answer, the new owner hint
  and failure card were absent, and doctor lacked both the recovery instruction
  and the client list. The pipeline fixtures had no corresponding hook.
* The helper benchmark used 1,000 warm calls to candidate selection and scanning,
  targeting the npm CLI with 2,400 copies of a simple return statement (31,200
  bytes). The 95th percentile moved from 5.80 ms to 1.15 ms. This measures one
  negative scan, excluding interpreter startup and host dispatch.
* TC-SEC-05a covers manifest and parent swaps, persistent symlinks and a FIFO.
  Mutations in disposable copies removing no-follow or nonblocking flags both
  failed the package walk test. Removing tail recognition failed the pipeline test.
* The session lookup uses only text parts of the terminal answer. The missing
  answer warning contains no transcript. Package hints use fixed names. Shell
  advice leaves the original command and permission decision untouched. The
  guard recognizes common literal commands and does not evaluate shell programs.
* Doctor reports executable presence and default family hints. The inventory
  distinguishes an entirely untrusted bundle from mixed trust. Only the former
  receives the approval instructions. No trust state is written by the diagnostic.
* The four-host smoke test passed. Hook field checks passed 576 cases and the
  required historic baseline matched 532 remaining cases. All nine heavy suites passed.

## Review follow-up

The initial review raised four P2 and eight P3 findings. The new Bash group now
follows the previous groups, preserving their indices. The package walk resolves
the session anchor only, requires a framework signal for Node and suppresses
later hints when load evidence is incomplete.

OpenCode bounds context lookup to 1.5 seconds and admits at most one synthetic
Stop retry per prompt. Truncation avoids a leading low surrogate. A missing
reply on the v2 callback produces a warning and a temporary metadata record
without storing the answer. Legacy events stay quiet. With a 200,000-character
prefix the live second answer kept 65,536 code units and its final handoff.
With lookup disabled in a disposable plugin copy both Stop calls saw null
and both observed the unverified marker before teardown.

The pipeline note now reaches tool results on both OpenCode paths. Added cases
cover command prefixes, separate lines and failure-only push. Doctor describes
mixed trust separately and avoids the update notifier's cache writes. The
multi-host summary retains recovery instructions. Eight focused host and
inventory tests passed after the fixes.
