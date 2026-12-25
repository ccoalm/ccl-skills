# Checks of the pages about calls between services and observability

The pages are the `SKILL.md` files of `platform-service-connectivity` and `platform-observability`, compared with commit `e2d6d407`. They had not changed on `main` up to `8b8f67b2`, on which this change is based. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. A script compared the commands, file names, field names, status names and links: none is missing.

Both pages stated many rules twice, once as a numbered rule and once as a phase of the workflow. Now the full text of each rule stands in one place. The workflow still names what to check in each step, and only some of its steps give the number of the rule. The numbers of the rules are unchanged, because references use them. Long paragraphs that held several rules are now lists with one rule per line.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered situations about it: 15 for `platform-service-connectivity` and 17 for `platform-observability`. It answered twice for the old page and twice for the new one. The answers led to the same decisions. This covers only the rules that the situations touch: the review below found others that had become weaker, and no answer had shown it. It also does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository. The question was how to set timeouts and retries for a gRPC call between two services, which log fields and metric labels are needed, and what shows that it works. The session loaded both new pages without being told to, and then the reference about retries. It set a deadline from the caller's remaining time, gave retries one owner, did not retry writes without a proof that a replay is safe, kept IDs out of metric labels, and asked for a test in a separate lane with traces and access logs. It changed no files.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice.

| Page | Old page | New page |
| --- | --- | --- |
| `platform-service-connectivity` | 43 and 42 places | 30 and 33 places |
| `platform-observability` | 50 and 60 places | 42 and 42 places |

The new pages were read before the corrections that followed the second review below. Marks that asked for another status name or another rule were not followed.

## Reviews

Gemini reviewed commit `ff9e2dcf` and had ten findings: one P1, five P2 and four P3. All were right and were corrected:

- **Observability page:** the exact text of the burn-rate tiers, which a check looks for; the rule that a routing key is never trusted from inbound Baggage; the work that this skill does not own, which had become only a matter of order; and the scope of saved telemetry queues and configuration caches, which had come to hold only after a change of state.
- **Connectivity page:** headers that a service defines for itself, which the text had confused with headers found in one service; business and vertical terms, which a new rule must not contain; and two names that had become less exact.
- **This record:** it claimed that the workflow only points to the rules, and did not say that `main` had not changed the two pages.

The observability page was also longer than the limit of 5,000 words. Repeated explanations were removed until it fitted.

Gemini then attacked commit `02ae6d05`, which has these corrections, and had nine findings: six P2 and three P3. All were right and were corrected:

- **Work that belongs to another skill:** the connectivity page no longer said clearly that signals and alerts, and the decision to promote a change, belong to other skills. The observability page had given away a task that is its own: to judge whether a release has enough observability evidence to be promoted.
- **Requirements that had become descriptions:** the checks of the framework's entry point and health endpoints; what every local diagnostic sink is bound to; and the single outcome and the cleanup of a browser callback.
- **Scope:** the search for internal names, on both pages, which had come to hold only when a rule is added and not for every edit; and the list of diagnostic metadata, which had become a closed list and named a final state instead of whether a state is final.

Gemini then reviewed only the corrections made after the attack, against `02ae6d05`, and had one finding, a P3. It was right: a sentence shortened to keep the page within its limit of 5,000 words said to multiply by a label's largest value instead of by how many values it has. It is corrected.
