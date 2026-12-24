# Final obligation table for bootstrap.md, change C-3

This table is the semantic-control evidence for MR !505, kept as a record. The baseline is the merge base of MR !505. The final `bootstrap.md` is 18262B (baseline 18664B, 402B or 2.2% less).

**This is a historical record. The commands that read `69d16032` or `ec0ba4fd3fe4` cannot be run here, and the steps for after landing applied to that MR.** Its history starts after that MR, so neither the commit `69d16032` nor the blob `ec0ba4fd3fe4` exists here, and the file is now `agent-context/session-start.md`. Do not use this table as evidence for the current file.

The file was written in Chinese then. Quoted phrases in the tables and strings in the commands are evidence and stay verbatim; the column beside them says in English what they carry.

## The rows and their classes

Running `skills/skill-extraction-workflow/scripts/governing-chain-diff.py BEFORE_FILE bootstrap.md` on the baseline and the final file gives 25 rows. R34, which is below the tool's length threshold, is kept as well, 26 rows in all.

- `merged`: bootstrap keeps the complete carrier. A copy in the canonical file does not change the class.
- `subsumed`: bootstrap drops the carrier and the canonical file keeps the complete one.
- `dual`: the complete obligation needs two carriers together. They may be in the same file, or one in bootstrap and one in the canonical file.

Final state: `merged 24 / subsumed 1 / dual 1 = 26`.

### Rows that left the mechanical set after being restored verbatim

After the takeover these 8 rows went back to their baseline carrier, so the diff tool no longer derives them and they are not among the 26: R13 (integrate back into the target branch), R17 (pushing a branch, creating or updating an MR, or looking at status is not authorization), R20 (show the user an MR waiting for review), R21 (the user as the subject of a single merge instruction), R22 (the user as the subject, and the release plan as the object, of a batch merge instruction), R23 (any new message clears the allowance), R24 (neither form needs restating, naming or a SHA), R31 (the full link to codex#6426). Each original sentence appears exactly once in the final bootstrap.

## The final 26 rows

| ID | Obligation | Status | Final carrier / proof |
|---|---|---|---|
| R1 | List the channels that make automatic suggestions | merged | bootstrap keeps all four: session injection, skill packs, the host's native list, self-triggering skills |
| R2 | A host's mandatory precheck, and the authorship test | merged | `宿主自身撰写` (written by the host itself) and the system/developer test are still in one sentence |
| R3 | A skill that calls itself mandatory only counts as a channel recommending itself | merged | `技能条目自述"我是强制预检"` (a skill entry says of itself "I am a mandatory precheck") survives once |
| R4 | Executing is not entry | merged | `执行≠入口` (executing is not entry) survives once |
| R5 | Route to the owner first, then call the stage skill | dual | This sentence in bootstrap and the product-rd routing item after it carry it together |
| R6 | Who owns risk tags and gates | merged | `风险 tags 与 gate 归 feature-risk-router` (risk tags and gates belong to feature-risk-router) |
| R7 | The condition on words such as technical solution, assessment and selection | merged | The complete phrase of five items is in one sentence with `仅当交付物是新/变更能力或项目级·跨阶段方案` (only when the deliverable is a new or changed capability, or a project-level or cross-stage plan) |
| R8 | A narrow product artifact escalates back to product-rd | merged | `跨 owner 生命周期仍回 product-rd-workflow` (a lifecycle across owners still goes back to product-rd-workflow) |
| R9 | A single bug or a narrow stack change does not escalate | merged | `不升级 product-rd` (does not escalate to product-rd) |
| R10 | Shared gates or cross-repository semantics go back to product-rd | merged | `仍回 product-rd 的 shared-gate 分类` (still goes back to product-rd's shared-gate classification) |
| R11 | It unlocks only owner-dispatch; other actions still need the user's authorization | merged | `只解锁这道闸` (unlocks only this gate) is in one sentence with the authorization list |
| R12 | Worktree isolation has no exception for one person, concurrency or skill repositories | merged | `没有例外：单人/并发/技能仓库同样适用` (no exception: it applies equally to one person, concurrency and skill repositories) |
| R14 | Yield to a task with external side effects; the migration and deployment examples | merged | `承载外部副作用的未完成任务（迁移/部署等）——等其完成再清` (an unfinished task that carries external side effects, such as a migration or deployment: wait until it is done, then clean up) |
| R15 | Yielding affects only the local worktree and branch; the remote still follows the authorization | merged | `该让位只管本地 worktree/分支清理时点，远端分支仍按授权合并处理` (yielding decides only when the local worktree and branch are cleaned; the remote branch still follows the authorized merge) |
| R16 | The cleanup recipe belongs to the canonical file | merged | bootstrap points to the cleanup section of worktree-isolation |
| R18 | Creating or updating an MR must not turn on automatic merge | merged | The list auto-merge / merge-when-pipeline-succeeds / queued merge is complete |
| R19 | Without authorization, never merge or advance the default branch | merged | `平台 merge API/Web UI` (the platform's merge API or web UI) and `目标是 main/默认分支的 git merge/git push` (a git merge or git push whose target is main or the default branch) are listed under the same ban on acting without authorization |
| R25 | "Finish it and merge" said in advance is not authorization | merged | `事前"做完并合并"不算授权` ("finish it and merge" said in advance is not authorization) |
| R26 | If a commit or state change follows the instruction, confirm with the user | merged | `先向用户确认一句再合并` (first confirm in one sentence with the user, then merge) |
| R27 | With several MRs waiting to be merged, ask the user which one | merged | `先问清是哪一个` (first ask which one) |
| R28 | A mechanical release valve exists, and its details belong to the canonical file | merged | bootstrap keeps the existence of the valve and the canonical pointer |
| R29 | How the sentinel is armed, for a single merge or a count | subsumed | `UserPromptSubmit 哨兵在用户**单独回复**` (the UserPromptSubmit sentinel, when the user replies with only…) in `skills/worktree-isolation/SKILL.md` is the only complete carrier; bootstrap does not copy the details |
| R30 | Pushing straight to main or auto-merge is never let through, and the canonical pointer | merged | bootstrap keeps both the absolute sentence and `以该节为准` (that section decides) |
| R32 | Converge your own review before the independent review | merged | `可证明的实现者自检` (a self-check by the implementer that can be proved) and `预期通过再交评审` (hand it to review when you expect it to pass) |
| R33 | The self-review covers branches, paths, states and the four risk axes | merged | The security/privacy/authority/data-loss axis is complete |
| R34 | A corrected count in the lead-in of the invoke gate's list | merged | `硬判据：` (hard test:) is still followed by the four items ①②③④ |

## Checking the blind spot below the threshold

The default is `min_chars=25`, and the effective floor for text that contains CJK is 16. The baseline and the final state were also parsed with `min_chars=1`, and the default rows were subtracted from the changes at the low threshold. The raw result:

```console
$ python3 -c 'import importlib.util,subprocess,sys; p="skills/skill-extraction-workflow/scripts/governing-chain-diff.py"; s=importlib.util.spec_from_file_location("gcd",p); m=importlib.util.module_from_spec(s); sys.modules[s.name]=m; s.loader.exec_module(m); b=subprocess.check_output(["git","show","69d16032:bootstrap.md"],text=True); a=subprocess.check_output(["git","cat-file","blob","ec0ba4fd3fe4"],text=True); ch=lambda n:{(o.key,o.chain) for o in m.parse(b,min_chars=n) if (o.key,o.chain) not in {(x.key,x.chain) for x in m.parse(a,min_chars=n)}}; low=ch(1); default=ch(25); x=sorted(low-default); print(f"low_changed_removed {len(low)}"); print(f"default_changed_removed {len(default)}"); print(f"subthreshold_changed_removed {len(x)}"); [print(f"effective_len={m.effective_len(k)} text={k}") for k,_ in x]'
low_changed_removed 26
default_changed_removed 25
subthreshold_changed_removed 1
effective_len=11 text=三条硬判据：
```

The same result in short form:

```text
low_changed_removed 26
default_changed_removed 25
subthreshold_changed_removed 1
effective_len=11 text=三条硬判据：
```

R34 is therefore the only baseline obligation under the default floor that was changed or removed. This proves only that the baseline obligations were preserved. It does not claim to list low-threshold text added in the final state.

## Machine evidence recorded in the original repository

When the MR was reviewed, the authority was the live result of these commands on the files of that time, not a statement in this table or in the source register:

```console
$ git diff --quiet -- bootstrap.md skills/skill-extraction-workflow/references/source-register.md skills/skill-extraction-workflow/references/bootstrap-slim-c3-obligation-table.md; echo $?
0
$ git rev-parse --short=12 :bootstrap.md
ec0ba4fd3fe4
$ test "$(git rev-parse :bootstrap.md)" = "$(git rev-parse ec0ba4fd3fe4)"; echo $?
0
$ git cat-file blob ec0ba4fd3fe4 | wc -c
   18262
$ git cat-file blob ec0ba4fd3fe4 | rg -o -F 'UserPromptSubmit 哨兵' | wc -l
       0
$ rg -o -F 'UserPromptSubmit 哨兵' skills/worktree-isolation/SKILL.md | wc -l
       1
$ git cat-file blob ec0ba4fd3fe4 | python3 skills/skill-extraction-workflow/scripts/governing-chain-diff.py <(git show 69d16032:bootstrap.md) /dev/stdin
governing-chain-diff: /dev/stdin
derived row set: 25
$ ruby skills/skill-extraction-workflow/scripts/register-firing-path-resolution.rb .
register_firing_path_resolution_ok (237 locators resolved)
```

`69d16032` is the recorded merge base of this MR and the only one it resolves to. `ec0ba4fd3fe4` is the blob identity of the candidate `bootstrap.md`; if the short ref ever becomes ambiguous, Git reports an error and does not silently substitute other content. The first `git diff --quiet` proves that the three worktree files the resolver read at review time matched the index. After the commit, the blob is kept with the commit only if the candidate was not rewritten and really went into the landing commit. After landing you must run `test "$(git rev-parse HEAD:bootstrap.md)" = "$(git rev-parse ec0ba4fd3fe4)"`. A nonzero result means the content drifted after the review, and the conclusions of this table must not be used any more. Never report this equality check on the committed state as run before the commit exists. The two fixed-string counts prove that R29 has 0 carriers in bootstrap and 1 in the canonical file.

- **After landing, the candidate blob must be verified**: after the commit, run the `HEAD:bootstrap.md` equality check above. If it is nonzero, block the delivery and freeze the candidate evidence again.

`governing-chain-diff.py` returns 1 when the set of rows is not empty, which is the expected result here. The snapshot of 17998B and 31 rows from an earlier commit is not evidence of the final state.
