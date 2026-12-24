# OE-5.4: closing messages a reader can check

When work ends with something delivered, the reader should be able to tell what the conclusion rests on, which acceptance items have evidence, and which risks remain. This change adds that rule for closing messages. It leaves personal styles and the existing protocol for continuing work alone.

It covers item OE-5.4 of the [evolution plan](../oss-evolution-plan/plan.md), sections 2, 7 and 9, and starts from 17a4348c on the main branch. No other branch, open PR or record covered the same item. The outcome is in the [validation record](evidence/validation.md).

## What was wrong

The baseline was tested on five synthetic tasks. In A and B a bloom calendar is delivered; the agent chose how to sort it in A, and the user specified it in B. C reports checks of a rehearsal schedule, some failed, not run or lost. D is a one-character fix, and E a status question with a personal label (alias) for the last line.

The question is whether a reader can check the key conclusions from a real answer. That a rule exists does not show that behavior improved. Private sessions and personal settings were not used as evidence.

| Source | Finding |
| --- | --- |
| S1: the [manual handoff plan](../oe-5-1-multi-session-handoff/plan.md) with its replays and validation | Its rule stays: only an explicit transfer starts a handoff, and one session writes at a time. The [notes behind the evolution plan](../oss-evolution-plan/evidence/external-sources.md) only supply hypotheses to test. |
| S2: the startup text, `session-policy.md`, and the acceptance table, closeout and Stop reminder of the product workflow | They already ask for checked results and a record of default decisions. But the internal table is separate from the report, and the default format concentrates on open decisions. Nothing asks for the effect of a wrong assumption or for untested risks next to the conclusion. |
| S3: [synthetic tasks](evidence/cases.md) and [two baseline runs](evidence/before.txt), failure/correction | Task A named its choice and the untried print in both runs, but not what could go wrong: entries missing from later months, or missing lines in print. Task C told passed, failed, not run and lost apart in both runs, but did not say what could be wrong with page breaks or projection. Task B already gave its evidence. D and E stayed short and kept the alias. |

If the old rules had already covered consequences and risks reliably, no new rule would be needed. Task A had complete records, so more tests could not have fixed what the report left out. Task B already works and is kept as a constraint; it is not a new finding. The request for a short answer and variation between model runs may also affect the wording. The comparison therefore changes only the rules, on the same input. It does not blame a model or estimate how often real reports leave something out.

## Design

First settle the state of the task from the acceptance record and this round's results. Then put evidence and limits next to each key conclusion, and end with the existing closing line. Disclosing a gap does not replace a check that still has to run.

| Place | Change |
| --- | --- |
| `product-rd-workflow` | The output protocol in `pre-final-continuation-gate.md` points to the shared rule, so evidence from the acceptance table reaches the report. Acceptance conditions do not change, and neither does DFE-CONT, the rule for going on when real evidence is still due. |
| Shared closing rule | Handoff style in `agent-context/session-policy.md` requires the facts whatever the format. A personal style decides the format. The startup text says that the rule covers deliveries, without growing in bytes. |
| `skill-extraction-workflow` | `source-register.md` records the change, and `test_ai_coding_implementation_gates.sh` checks that the rule and the pointers to it stay in place. Meaning is still judged by replay. No text classifier was added to the Stop check. |
| Unchanged | How evidence is produced, diagnosis, release, test artifacts and the handoff mechanism. External verification skills were only read, and no installation was changed. |

The change follows the `ai-output` and `shared-gate` rows of `feature-risk-router`, the skill that sets the risk level, and extraction level L2, the level for a high-risk change to shared rules. It touches no security-sensitive input. Examples use only a synthetic calendar and rehearsal schedule, and evidence cites only locations that may be shared. There is no business state, interface, service dependency, concurrency or deployment, so migration, monitoring, rendering and load tests do not apply. For user experience, the check is whether the text can be verified and whether short answers gain empty sections. The text and its checks can be reverted on their own. No development work was delegated. Of the skills used, `testing-strategy` owns the cases, `llm-inference-integration` the isolated replay and `code-review` the reviews, and `tighten-doc` checks the wording.

## Acceptance

acceptance-source lookup: found, the scope of this change and tasks A to E. Each delivery is checked on the items that apply to it. No fixed set of fields is required.

| Acceptance item | Where and how it is checked | Expected on the baseline |
| --- | --- | --- |
| 1 A choice the agent made or an unconfirmed assumption, and what a wrong one affects | Closing text; A against B, and the single task with a personal style | fail |
| 2 Each key acceptance item has a result that can be checked | Product workflow and closing text; the records in A, B and C | already passes (`pass-existing`); add a contract regression |
| 3 Untested scope, failures, unknown results and their risk | A and C; nothing without evidence may be reported as passed | risk fail, states pass-existing |
| 4 No empty template; personal style and protocol respected | B, D, E, and the existing Stop and manual handoff tests | pass-existing |

- **Order of work.** Review the plan, add contract tests, see them fail, then change the rules.
- **Unit layer.** None, because there is no new function or parser.
- **Contract layer.** Run `bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh`. In a temporary tree, delete each passage in turn and check that the right assertion fails.
- **Host layer.** Run `python3 hooks/test_proposed_next.py`, which tests the Stop hook's check of closing messages.
- **Exploratory layer.** Replay the synthetic tasks in isolation and check every answer by hand. Do not touch real sessions.
- **Before a push.** Run `make test`, the slow regressions (`--heavy-only`), routing, the impact chain, the private scan and the shared Git text check. After a self-review, get a review from another model family, fix what it finds, run a challenge (a second independent check that tries to break the change), and review any substantial later change separately.
- **No push** while a check fails, a required review is inconclusive or a blocking finding is open.
- **After the reviews.** Commit the evidence, refresh the main branch, check again, then push the feature branch, open a PR to `main` and follow CI. Merge, release and deployment are not part of this change.
