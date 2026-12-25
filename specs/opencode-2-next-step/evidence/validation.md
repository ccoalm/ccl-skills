# The next-step check in OpenCode 2

**What went wrong.** When an agent stops although it has named a next step, a hook asks it once whether it can go on. In OpenCode 2 this never happened. The plugin ran the hook and gave it the last message, but the hook answered that the "user turn or attempt state is unavailable" and let the agent stop.

**Why.** The hook asks at most once for each prompt, so it has to know which prompt a stop belongs to. Claude Code writes an ID for each prompt into the transcript, and Codex and Antigravity send one with the event. The plugin for OpenCode did neither. The tests did not show this, because they used a small stand-in for the hook.

**What changed.** In OpenCode 2, the plugin now makes an ID for each prompt that the user writes, and sends it as `turn_id` when the session stops. The hook itself has not changed.

The plugin also let only one reminder through for each prompt, whatever its source. The hooks did not know that. The two that look at owner dispatch and at edits of shared skills speak only once in a session, so a reminder that the plugin dropped was lost for good. With the next-step check working, this would have happened more often. Now each different reminder gets through once, and at most four for each prompt.

| Question | Answer |
| --- | --- |
| Can the agent be asked again and again? | No. The hook remembers the ID, and the plugin sends the same reminder only once for each prompt, and never more than four in all |
| What happens after a restart of OpenCode? | The IDs are random, so a new one is never taken for an old one. A session that stops without a new prompt is not checked |
| What about subagents? | They are not asked, as in Claude Code. They hand their work back to the main agent |
| What about automations and goals? | Their prompts get no ID, because the user did not write them. The next-step check skips them |
| What if a new prompt comes in while the plugin handles a stop? | It drops that stop, also when neither prompt has an ID. The new prompt has its own |
| What if the plugin reads one prompt slowly and the next one is faster? | Each prompt keeps its own ID. The slow one cannot give its ID to the next |
| What about OpenCode 1? | No change. It does not give the last message to hooks |

**Checks**

- The new test in `packages/ccl-skills-npm/test/opencode-v2-plugin.test.mjs` uses the hook that we ship. Before the change it failed with "the agent is asked to go on", 0 instead of 1. Now all 71 tests of the plugin pass, also when the machine has `auto_continue: off` in its own settings. The test fails for each of these changes to the plugin: no upper limit, only one reminder for each prompt, a new ID for each stop, an ID for automations, an ID for a stop with `blocked: reserved`, a stop that goes on after a new prompt, the same between two automations, an ID that a slow prompt gives to a later one, and a check that stays off because the text mentions `blocked: reserved` somewhere. `tsc -p packages/opencode-plugin/tsconfig.json` finds nothing.
- `npm --prefix packages/ccl-skills-npm test` passes: 577 tests, 574 passed, none failed.
- OpenCode 2.5.1 was run in an empty home folder, with a fake model on the same machine that names a next step. With the plugin from `main`, OpenCode stopped there. With the change, the model got the reminder, went on, and stopped at `done`. It was asked once.
- Each kind of reminder was tried through the plugin:

| Last message | Reminder |
| --- | --- |
| Names a next step | yes |
| `blocked:` and waits for approval | yes |
| "Next, I'll…", with and without an edit | yes |
| "Should I proceed?" after an edit | yes |
| "Should I proceed?" without an edit | no, as in Claude Code |
| A page was rewritten without `tighten-doc` | yes |
| `done`, or `none — status only` | no |

**What still differs in OpenCode**

- The hook can also point out messages that the user sent while the agent was working. It finds them in records that only Claude Code writes, so this does not work here.
- With `blocked: reserved`, the agent quotes the words with which the user kept a step for themselves, and the hook looks for them in the prompts. The plugin does not store the text of prompts, so the hook would object to every correct quote. The plugin therefore sends no ID for such a stop, and the next-step check skips it.
- The reminder to clean up after a merge comes right after the merge, not when the agent stops. The plugin does not store the text of commands either.

**Reviews**

Another model (Gemini) reviewed the first version and then tried to break the second one. It found 13 things, and all of them are corrected. The most important:

- The plugin let only one reminder through for each prompt, so one check could silence another for the whole session.
- Automations got an ID, although no user wrote their prompt.
- A prompt that was read slowly could give its ID to a later prompt, for example one of an automation, or to a session that was already deleted.
- The words `blocked: reserved` anywhere in the last message turned the check off, also in a quotation. Now only a line that starts with `proposed-next:`, or with the label that the user prefers, does.
