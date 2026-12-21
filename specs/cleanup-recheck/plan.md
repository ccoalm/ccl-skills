# Check why a merged worktree was kept

A worker can mistake an assignment's temporary restriction for a request from the user to keep a merged worktree. The first cleanup reminder already explains the distinction. A reply that repeats the claim without checking anything can still end the turn.

## Scope and safeguards

Change the shared Codex Stop gate in the Python hook and its local contract. The initial reminder uses the delivery check. A retention claim without intervening work can then use the separate, existing re-stop check once. The per-turn claim and the recorded re-stop prompt each prevent a third block. Ask who set the restriction and whether it still applies. Respect earlier and relayed user instructions, binding contracts and other occupants. Keep the tree on unresolved uncertainty.

Transcript text and the reported outcome can be wrong. They can prompt a check but never authorize removal. Keep the integration, ignored file, active use and completion checks in worktree isolation. Do not repeat scheduled cleanup. No change to the worker, Git commands, installation channels or other hosts. Reverting the hook and tests restores the previous reminder behavior.

## Acceptance and verification

Run the existing Stop test suite with synthetic transcripts and a temporary Git repository using `python3 hooks/test_proposed_next.py`. Exercise the hook entry point, including the user turn boundary, instead of adding a second parser.

| Input | Expected hook output | Baseline |
| --- | --- | --- |
| Merge, cleanup reminder alone, unsupported claim that the user kept the tree, no tool | One source check, including after a completion label | Fails |
| Same turn after the check, either retry flag | No further cleanup check | Existing retry limit |
| New user turn, tool use, another hook or no retention claim | No extra cleanup check | Already quiet |
| User asks to keep the tree during the merge turn | No initial cleanup reminder | Already quiet |
| Worker assignment recorded as a user message, earlier direct or relayed hold | Check the source without overriding the hold | Missing |
| Combined delivery and cleanup reminders | Include the source check in the same retry and preserve delivery checks | Missing source check |

Check the installed worker separately. Compare the invoked script with the deployed revision and the target branch, then inspect Git registration, terminal and workspace state independently. An older worker that removes the directory on idle cannot close the session. A review of the Stop hook cannot establish a host upgrade.

Local verification includes focused hook tests, a counterexample with a different reminder, the existing cleanup worker tests, repository checks and independent review and challenge. Record results under evidence here. Check PR CI separately. This is an advisory check. A live terminal shutdown or a plugin release cannot be inferred from a hook test.
