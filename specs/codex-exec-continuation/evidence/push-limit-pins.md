# Push-limit text pins

Section 8b of `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh`
pins the canonical push-limit definition and every pointer to it. These are
source-contract checks: they prove the text is present, not that an agent
applies it.

On a tree with every file at `origin/main` the suite fails at the first pin.
Reverting one file at a time to its `origin/main` version, with the others at
the candidate, fails exactly that file's pin; with all files at the candidate
the suite passes.

| File reverted to base | Failing pin |
| --- | --- |
| `agent-context/session-policy.md` | push precondition is local verification; local verification includes conclusive required reviews |
| `agent-context/session-start.md` | bootstrap binds explicit limits only |
| `skills/defect-diagnosis/SKILL.md` | diagnosis limit points to session-policy |
| `skills/product-rd-workflow/references/pre-final-continuation-gate.md` | continuation gate reads no push as the whole task |
| `skills/code-review/references/development-completion.md` | review is not the push precondition |
| `skills/multi-agent-delegation/SKILL.md` | implementing briefs state push scope |
