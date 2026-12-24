# 039: shrink the skill texts, starting from a design

Status: **carried out**. The method below was frozen before the first slot was judged. The 30 results are in [`dispositions.md`](dispositions.md), and `specs/041-039-debt-repayment/` and `specs/042-skill-corpus-optimization/` continued the work.

The repository only ever added rules. This round took a random sample of 30 existing rules and asked of each one whether it still earns its place. (A *round* is one piece of work with its own folder under `specs/`.) It built no new gate and no new mechanism.

## What the round delivers, and who judges it

The round delivers 30 disposition records and the diffs they lead to. **It does not declare itself passed.** The user decides whether it was worth doing.

The sample is drawn from the *source register*, the table that records rule changes and their evidence. Each sampled row is a *slot*. Every slot must end with:

| Element | Requirement |
| --- | --- |
| Terminal state | One of `keep`, `superseded`, `dormant`, `narrowed`. No "to be decided" |
| Evidence | `keep` needs a firing path: the decision point that mechanically reaches the rule. The other three need a zero-loss table, which says for each obligation of the rule where it went |
| Owner | The skill or reference, and its section, that the verdict lands in |
| Action | A slot that has to change is changed inside this round, with no follow-up left over |

The distribution of terminal states is delivered as a fact. This plan does not say which distribution would be informative or what it would prove.

Some files of 039 and 041 are frozen or sealed by a hash, so they still use the Chinese names: `休眠` is `dormant`, `收窄` is `narrowed`, `证据不足` is `insufficient evidence`, `未完成` is `incomplete` and `不可解析` is `unresolvable`.

### Why the author no longer declares success

This was the third version of the success criterion. The first was "`skills/` loses net bytes" and the second was "all 30 dispositions are done, so the round passed". Five rounds of challenge (outside reviewers trying to break the plan) raised 16 P1 findings against them, all of one class: each found a way to report success without really judging anything. After every hole had been closed, the fifth round still found new ones.

The repository's own rule says that when the same class of finding keeps coming back, the design is wrong and another patch will not help. What had to go was the author's own verdict: the author judged the slots and also announced the result. Without that verdict there is no pass state to fake, so the round needs no sign-offs, thresholds or blocking clauses to protect it. The independent reviewer can check single dispositions and does not have to approve the whole program.

What stayed in force are the constraints on what is produced: the frozen sample, the frozen judgment rules, a denominator that is always 30, an action bound to each terminal state, `insufficient evidence` as a non-terminal state, and the zero-loss table.

Three other criteria were rejected:

| Rejected | Why |
| --- | --- |
| Net bytes of `skills/` go down | A proxy. It can be met by moving text or squeezing the wording (a gate here has already made text move elsewhere), and it turns an honest empty result into a failure |
| Build a mechanism that can judge both ways | It would measure a program against process bloat by whether it built more process |
| Both together | Keeps every defect of the first |

The size of the repository is only observed: report the net bytes of the repository and of `skills/`, whichever way they went. If they did not shrink, the reading is that there was less redundancy than assumed. Neither outcome changes the criterion.

The criterion also makes new mechanism optional. If 30 rules can be judged by hand, then none of the ideas on the table (a `write_op` field in the register, behavior probes, replaying the register) has to be built.

## Background: what the repository showed

All numbers come from the Git objects of one commit, `5146b3b`, the head of `origin/dev` when the round opened. They were not updated when `dev` moved, because the point of freezing a sample is that it does not move. During the round `dev` advanced to `e139424`, where the added-to-deleted ratio went from 12.9 to 12.3 (added 9157 → 9295, deleted 708 → 754), the register from 183 to 186 rows, the sampling pool from 126 to 129 and `specs/` from 29 to 30 rounds. The direction is the same at both commits.

The commands with their unedited output are in [`evidence-capture.txt`](evidence-capture.txt). That output was written by the author's own script, so what it guarantees is that anyone can run it again. What this plan says about the coverage of the behavior probe comes from the header of `eval/body-compliance-eval.rb` and was not checked independently.

### Rules pile up in the process layer

| Measure | Value |
| --- | --- |
| Register rows with `behavioral-evidence` | 183 |
| Owned by `skill-extraction-workflow` (86) or `code-review` (40) | **126 = 68.9%** |
| Owned by the five client and design packages (UI/UX, cross-platform app, mini-program, React web, terminal CLI) | **3** |
| Rounds under `specs/` whose deliverable was the process or tooling itself | **22 of 29**, listed in [`specs-classification.tsv`](specs-classification.tsv). The labels are the author's judgment and each can be disputed. Most of the other 7 are also about the skills themselves; hardly any round was aimed at product delivery |

A rough keyword scan of the register gave the same direction: at least 38% of the rows mention machine review or a challenge, and 3% mention a real user correction or a production incident. An earlier scan with a different pattern gave 66% and 17%. The direction holds under both, but the exact shares depend on the pattern and support no decision here.

### Growth goes one way

The repository was re-initialized once, and the first commit (`206facb`) counts the whole tree of 79990 lines as added. That commit has to be left out:

| Counting | Added | Deleted | Added : deleted | Deleted as a share of added |
| --- | --- | --- | --- | --- |
| With the re-init snapshot (**do not use**) | 89147 | 708 | 125.9 : 1 | 0.79% |
| Without the first commit | **9157** | **708** | **12.9 : 1** | **7.7%** |

An earlier note had said 139:1 and 0.7%, which was wrong by an order of magnitude. The history before the re-init cannot be seen, so 12.9:1 covers only what came after it.

The largest entry page was `skills/skill-extraction-workflow/SKILL.md` with **122101 bytes**.

### The process layer is about as large as the product layer and grows faster

A package is *meta* if it says how the process runs, and *domain* if it is about building a product.

| Grouping | Share of size | Share of added lines (snapshot included, for comparison between rows only) |
| --- | --- | --- |
| The extraction and review packages alone | **40.5%** | **51.1%** |
| Meta, narrow (plus delivery routing, risk levels, edit isolation, parallel delegation, release coordination, contract coverage) | 47.8% | 57.3% |
| Meta plus four borderline packages (testing strategy, defect diagnosis, grill-me, multi-perspective research) | 55.6% | 62.8% |
| Domain | 44.4% | 37.2% |

Sizes are bytes of the Git objects. An earlier 38.6% came from `du` and counted filesystem blocks; it is void. The width of the range comes from the four borderline packages, of which only testing strategy is large (5.7%). The plan uses no single number, only what is true in all three groupings: the two layers are about the same size, and growth leans clearly toward the process layer.

### What is missing is a target

A failure only ever says that something is missing. It never says that something is superfluous. Judging redundancy needs a model of what the set of skills should contain, and the repository had none, so nothing could carry out its own rule that a rule set must not grow without limit.

Starting from a design does not break the evidence-first rule. A design says what to look for evidence of, and evidence decides what may become an executable rule. The limit runs the other way too: spec 028 retired a gate that was well designed but whose grader was only a regular expression, and several ways of evading gates could be found only by running into them. Design supplies targets and reasons to delete. What can only be learned by running into it still has to come from failures.

### What outside mechanisms say about these facts

| Fact here | Mechanism from outside | Conclusion |
| --- | --- | --- |
| 86 register rows are owned by the extraction workflow itself | Four write operations: ADD, REINFORCE, SUPERSEDE, NOOP | How many of the 86 should have been REINFORCE or NOOP can be measured, so each sampled slot also records it |
| Client and design packages have 3 rows, because no evidence is ever produced there | A cold start uses general guidance distilled from public methods | A surface without evidence needs a general baseline first. It would later serve as the control arm for specific rules. That is follow-up work, outside this round |
| Every register row weighs the same | Weight evidence by how wrong it proved the prediction to be | Equal weight dilutes the most expensive signal and lets the cheapest evidence drive growth. Retiring a rule must look at how strong its evidence was, and not only at how often it was hit |
| Every rule is treated as valid forever | Retire a handwritten rule once a stronger base model does as well without it | Never used here. It is a reason to delete that needs no runtime data |
| 22 of 29 rounds worked on the process | Put a stop line on process investment: a preregistered window, and no new building if it shows no measurable gain | The only part that limits the rate. This round has to accept it first |
| 028 retired a gate whose grader was a regular expression | Write the judge's independence as a clause that can be checked: list what the judge cannot see. A published hash only records a claim and does not prove independence | The repository had learned this only as one past case. Say which things are hidden from the reviewer. "Must be independent" is not enough |

Some outside mechanisms fit less well. The first draft said that replay had no counterpart here at all, which was wrong:

| Mechanism | State here | Conclusion |
| --- | --- | --- |
| Replaying cases to see whether a rule is really followed | It exists with narrow coverage. `eval/body-compliance-eval.rb` asks whether an agent applied a skill's hard rules and supports two arms with `--arm`, but it has 12 probes for four `requirement-*` skills and none for the other 28. It is advisory and needs a local Claude CLI | Not built yet, but possible. Extending the probes is more direct than waiting for a replayable register, and does not depend on 038 |
| A general-guidance or control arm | `--arm LABEL` supports it, and `code-review` owns the independent reviewers of another model family | Possible, but a plan must name who writes the general arm |
| Random assignment, exposure attribution, hit-rate statistics | There is no runtime and no user behavior data | Cannot be carried over. Copying it would produce another fake gate |

One rule of that harness applies to every probe here: only a probe that can fail is evidence. Its own oracle counts because 14 of 36 probes failed in one arm. A probe used to retire a rule must first be shown to go red in the arm without the rule.

## Why the repository only grows

The first diagnosis was "nothing stops bloat". That was wrong:

- `skills/skill-extraction-workflow/scripts/check-size-budget.sh` already limits the growth of entry pages (`SKILL.md`) and of the always-loaded layer. It refuses a new entry page above the severe limit (50000 bytes) and an existing one that crosses it. An entry page already above the limit, and the always-loaded layer, may only stay level or shrink.
- It works. Appending about 3 KB to an entry page that was already over the severe limit turned `entrypoint_size_block` and `entrypoint_word_budget_block` red, naming the file and the bytes (122101 → 125103). Restoring the file turned both green again, and the control stayed green.
- What it stops moves elsewhere. The implementation record of 038 describes a new rule that the word budget kept out of `SKILL.md` and that went into `references/` instead. For that round the record calls it a good objection by the gate (this rests on the record's text and was not checked again). Across the whole program, `references/` had no gate at the time, so the total kept growing while the entry page looked clean.

Four things were missing:

1. **No list of write operations.** The only modeled action is ADD. There is no accepted way to write "same rule, one more piece of evidence" (REINFORCE) or "nothing new here" (NOOP).
2. **Rules have no state.** Every rule is active. Without a reversible middle state the only options are keep and delete, deletion is final, and so the answer is always keep.
3. **Nothing asks which rule to retire.** Every extraction starts from a correction, and corrections never point at what already works and could be merged.
4. **No comparison shows whether a rule still helps.** "With this rule or without it" credits a specific rule with what general discipline would have achieved.

**Therefore no byte gate for `references/`.** Growth would only move again, into script comments, templates and examples. What helps is a legitimate alternative to adding (REINFORCE, NOOP) and a reversible exit for existing rules (dormant, superseded).

## The sample

| Item | Frozen value |
| --- | --- |
| Frame | Git object `1fc647e2113db1a827611f2152d5de5a25847f33` (sha256 `b654f5ab…d09618`), which is `references/source-register.md` at `5146b3b`. The draw reads only this blob |
| Pool | Rows with `behavioral-evidence` whose owner is `skill-extraction-workflow` or `code-review`, numbered in file order: **126** |
| Size | 30 |

Three earlier ways to choose the seed were dropped before any slot was judged, each because the author could influence it: a bare number, the hash of a base commit whose moment the author picks, and the hash of the merge commit, which can be previewed and retried. The plan then asked for a one-time random string (a nonce) of at least 8 hexadecimal digits from the user, to be bound to the first valid value received.

**The draw was carried out differently.** The seed is `44c11cb7`, the start of the commit just before the list was written. (That commit is no longer in the history.) [`sample-slots.txt`](sample-slots.txt) gives the reason: the author alone cannot make a draw impossible to repeat, and asking the user for a random string turns the author's constraint into the user's work. The guarantee was lowered from "cannot be redrawn" to "a redraw would show up as another commit". The frozen plan had set a consequence for using any value other than the first valid one from the user: the round is recorded as `incomplete`, with the reason. No page of the round says whether this was applied or waived.

**The unit is a rule.** Each register row is resolved to the rule it points at, a concrete anchor that `grep` finds in the owner's package. This is done and recorded before judging starts.

**The denominator is always 30:**

- Two rows that resolve to the same rule keep two separate terminal states. They may share one action.
- A row that resolves to no single rule is `unresolvable`, which makes the delivery `incomplete`.
- There is no replacement draw and no redraw. If the judgment rules turn out to be defective, this round is recorded as `incomplete` with the defect, and corrected rules belong to a new, separately preregistered experiment and may not be used to complete this round. Patching them in place and redrawing under the same name are both forbidden. Whether to stop there is the user's decision.

## Terminal states

Frozen. Test the states in this order. **The first one that holds is the terminal state.**

| Order | State | It holds when all of this is true |
| --- | --- | --- |
| 1 | `superseded` | Another existing rule or mechanical gate covers every obligation of this one: the zero-loss table can be filled in without an `intentionally-dropped` row |
| 2 | `narrowed` | There is at least one concrete case in which the current wording fires and should not, written as a statement that can be decided |
| 3 | `keep` | Both: (a) the firing point lies **outside the rule's own text**, at a decision point that uses the rule (a closeout row, a validator, a gate script, a trigger surface), and a rule citing itself does not count; (b) there is a **causal artifact** in one of the three forms below, which a third party can check without trusting the author's account |
| 4 | `dormant` | The search protocol was carried out and its record kept, and **no** evidence was found that the rule fired after it landed |
| none | `insufficient evidence` (**not terminal**) | The search could not be carried out or was inconclusive. Gather more evidence under the same protocol and apply the same rules again. A slot still here at the end makes the delivery `incomplete`, which is a mechanical status and no judgment |

A register row's `observed-failure` field plays no part. It records that a failure led to the rule, and says nothing about whether the rule fired later. 101 rows carry `yes`.

**A rule that cannot show it changed a decision after it landed is not `keep`.** It does not become `dormant` automatically either; it goes back through the ordered test. This stops both shortcuts: calling everything `keep` because it is reachable in general, and turning a slot terminal without the search.

### Search protocol

The search produces material. It does not produce the verdict. The first two versions defined `dormant` as "zero hits", and twice that proved impossible to satisfy: a rule's own name, heading and wording are always found, however many exclusions are added.

Run all three searches and keep the full raw output:

1. `git log -S <required string> <introducing commit>..HEAD`, leaving out the introducing commit.
2. A search of the whole repository for the required strings and any approved extra strings. Label every hit with its file, line and kind (definition, heading, citation).
3. A look for tests or gates in the owner's package and in `scripts/` that assert the rule.

The *required strings* are the first 12 words of the first sentence in the definition span, plus the heading of its section. The *definition span* is the smallest Markdown block that contains the anchor (in "the blob"; the plan does not say whether that is the register or the rule's own file), ending at the next item of the same level, a blank line or the next heading, whichever comes first. If the structure allows two readings, the slot is `insufficient evidence`. Extra strings need the independent reviewer's agreement one by one before the search; a disagreement also means `insufficient evidence`.

**The independent reviewer gives the verdict**, after seeing all raw output and labels, on one question: does any of these hits show the rule actually firing after it landed?

- Yes: the slot goes to `keep`, which still needs its causal artifact.
- No: `dormant`. This is a positive finding by someone who has seen every hit.
- The material does not allow an answer, or one of the three searches could not run: `insufficient evidence`.

### Evidence that a rule changed a decision

Any one of these three forms satisfies `keep` (b):

| Form | Content | How a third party checks it |
| --- | --- | --- |
| Mutation | Two arms that differ only in this rule, where the **output or decision** differs in the way the rule describes, and the unmutated control stays green | The two outputs show that without the rule the result would have been different, and chance does not explain it |
| Machine artifact | Output a machine produced at the time that shows a specific decision made **through that firing point**: a gate refused a landing, CI failed, a review finding changed a disposition. An artifact that only mentions the rule does not qualify, and neither does one produced by putting the rule into the prompt | Reading it shows that the decision would not have happened without the rule |
| Someone else's change | A diff attributable to the rule whose author did not write the rule | Read the diff and who committed it |

Anything that rests on the author's own account is excluded: an `observed-failure: yes` mark, this plan, a register row's text, or a round record the author wrote.

**What does not count as a mutation.** The check that turns red must observe behavior. It must not be a check that the rule's text, hash, anchor or schema exists: deleting text turns "this text exists" red and proves nothing. A check or artifact built just to back this rule is also excluded, and so is a machine artifact that claims causation without an arm that lacks the rule.

**If the observed system is random**, such as a sampled model, prefer something that replays deterministically. Otherwise all four conditions apply, and missing one means `insufficient evidence`:

1. The manifest (prompts, decoding parameters, runs per arm, decision function) is written down with a hash **before the first run**.
2. There is **one** decision function, fixed in advance. "Any of the following counts as a difference" is not allowed.
3. The false-positive bound is a **meaningful number**, controlled over the whole family of comparisons. A bound of 1.0, or any other that rules nothing out, is no bound.
4. A placebo arm changes a similar amount of unrelated text **at the same injection point**. Show separately that such a change can affect the output at all; a placebo that never could is no control. If the placebo arm then also shows a difference, the result is `insufficient evidence`.

### Zero-loss table

Every slot judged `superseded`, `dormant` or `narrowed` gets a table with one row for each obligation it had before:

| Field | Value |
| --- | --- |
| Obligation before | Quoted word for word |
| Where it went | `survives-verbatim`, `subsumed-by <anchor>` or `intentionally-dropped` |
| Anchor that carries it | File and section, found by `grep` |
| Verification | A command that proves the obligation is still enforced |

`survives-verbatim` must sit on a firing path that has been verified to work. Text that merely survives in an archive carries no obligation. What cannot be verified, or no longer lies where anyone will read it, becomes `intentionally-dropped`. There is no `unverified` value.

An `intentionally-dropped` row needs a reason and a person who accepts the risk. **In this round an agent may not accept it; the user decides.**

### What each state requires

The action follows from the state. The author does not decide whether to act, because otherwise all 30 labels could be recorded without changing a line.

| State | Required action | Evidence |
| --- | --- | --- |
| `keep` | No change. **The only state that allows this** | The two items of `keep` (a) and (b) |
| `superseded` | The text leaves the path agents read, or is marked in place as no longer valid, with something that enforces the mark | Diff and zero-loss table |
| `dormant` | The same, but it can still be looked up and restored | Diff, zero-loss table and search record |
| `narrowed` | The scope edit is **made** | Diff with the changed wording, and zero-loss table |

"Leaves the path agents read" means that an agent reading the owner's package normally no longer comes across the text (it moved to an archive section or out of the referenced files), which one `grep` or an existing gate can confirm.

Record the time spent on each slot, as a reading of whether judging by hand would scale, and whether the rule would have been ADD, REINFORCE or NOOP. Neither has a threshold.

### Review by someone else

The author may not both judge and certify, so an independent model family (`code-review` provides the Kimi, OpenCode and Codex reviewers) checks each slot. The reviewer gets the anchor; the frame's object id, the definition span and how it was derived; the required and extra search strings; the proposed state and action; the causal artifact or zero-loss table; the diff; the logs of all three searches; and the raw start and end times with the reason for every interruption that was subtracted. The span and extra strings must be agreed **before** the search. Only the counts for each state are held back, so that they do not steer the verdict. The reviewer signs each slot with "agree" or "disagree" and a reason. Where the two differ, the reviewer's verdict stands; the author may only add material and resubmit. A slot with missing material counts as not done.

The round is complete when every slot has a verdict and the bound actions have been carried out.

## Work that may follow

These are outside this round and have no preset trigger:

- **Write operations and a retirement table.** If many slots should have been REINFORCE or NOOP, make `ADD / REINFORCE / SUPERSEDE / NOOP` a required register field, with a reversible dormant state and a list of retirement triggers. The design points are settled: every value states what it excludes; most retirements do not delete by default; entry and exit thresholds differ and a cooling period prevents flapping; and "new models do this anyway" is a trigger not yet used.
- **Seeing whether rules fire.** If many slots end as `insufficient evidence`, extend the probes of `eval/body-compliance-eval.rb` from the four `requirement-*` skills to the process skills (no dependency), or make the register replayable (needs 038).

An earlier draft preset numeric triggers, sampling times and dependencies for both. The challenge kept finding contradictions in them, because they were machinery for a need nobody had shown, which is the bloat this round is about. Removing them saved about 70 lines.

## Gates

1. Each round loads `skill-extraction-workflow` again and writes its own charter.
2. All edits happen in a worktree, never on `main` or `dev`.
3. No private source leaks: the audit must have zero hits, and no change is exempt from it. The outside source is a private product design document. Its title, URL, tenant, product name and domain terms stay in the private alias file on the host, and the shared tree describes only the mechanism.
4. Every change gets an independent review and a challenge. A change beyond wording needs a behavioral-evidence row, and a change to a `description` or the frontmatter runs `make eval-routing`.
5. A change to the register schema changes a shared gate, so it goes through `feature-risk-router` as `shared-gate`. This plan must exist and be reviewed first.
6. Existing regressions stay green, above all `check-ccl-skills.sh`, `check-size-budget.sh` and the firing-path and impact-chain suites. The same command runs before and after a change, and its verdict must not flip unexpectedly.
7. This work is about the workflow that governs it, so any rule it changes also applies to its own register rows. Decide in the implementation which comes first, and do not grant the round an exemption.

## Risks and the stop line

- **A fake gate (the main risk).** A field like `write_op` can be filled in without doing the work. Every value therefore needs a test for when it may be used, and the challenge must ask specifically whether it can be satisfied without acting.
- **Copying what does not fit.** Mechanisms that need real user behavior have no counterpart here. Checking whether a rule is applied does have one, with narrow coverage.
- **Shrinking too far.** The zero-loss table is a hard limit. Deleting a useful narrow gate costs more than keeping one redundant rule.
- **Mechanisms this work adds can be retired too.** Each one goes into the retirement table with a date for checking it again, by default the same window as the stop line. If it was only filled in and changed no decision, it is narrowed or goes back to being a candidate. The register is append-only, so retiring a field means no longer asking for it and noting from which round it stopped counting.
- **The stop line is a time box:** six rounds or four weeks from the start, whichever comes first. A milestone can be stretched or skipped, and a time box cannot. If the 30 slots do not all have terminal states, or a required change is not finished, the delivery is `incomplete`, and the program stops investing and adds no mechanism. Starting again takes new evidence, a new kind of failure or a new decision by the user. The values do not change once results are visible.
- **Being allowed to merge is a different question from being worth continuing.** Record the two separately.

## Acceptance

- The sample and the rules were frozen before any row was looked at. All 30 slots have a state, evidence and an owner, required changes are finished, and the independent check ran with its disagreements settled.
- Observed values are reported alongside: net bytes of the repository and of `skills/`, and the count for each state.
- Work that has not been opened as a round counts neither for nor against this one.

## Neighboring rounds

- **038-impact-chain-attribution** owns how the gate attributes register rows. This round does not touch `impact-chain-gate.rb`.
- **037-ci-intra-job-parallel** is about CI and does not overlap.
