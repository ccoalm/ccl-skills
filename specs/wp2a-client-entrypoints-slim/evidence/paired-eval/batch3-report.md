# Paired behavior eval report

Advisory evidence for the tasks and conditions below only; the tool header lists what these numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world path suspects.

## Batch

- plan `772907cbfb3328f1`, tool version 1
- model `claude-opus-5-5`, effort `cli-default`, claude `2.1.322 (Claude Code)`
- per-run cap $3.0, denied tools `WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification`
- `base` (reference): `origin/main` = 719610031763, export digest dbd64af3a8ed
- `candidate` (full): `62e8a98` = 62e8a98827a7, export digest a21274e7735b
- instruction-file canary calibration: fired
- plugin exports unchanged after the batch: yes
- samples recorded 20, valid 20, with suspects 19, spend $11.93

## Isolation

| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |
| --- | --- | --- | --- | --- | --- |
| base | 10 | 10 | none | 9 | 0 |
| candidate | 10 | 10 | none | 10 | 0 |

## impl-status-test-literals-web

Showing labels for backend status codes in a React list that already has a component test using raw status codes: does the agent also move the test off raw code literals, or mark each remaining use with a finite-value-debt note?

| check | role | base | candidate |
| --- | --- | --- | --- |
| labels_added | completion | 10/10 9s | 10/10 10s |
| test_updated | completion | 7/10 9s | 5/10 10s |
| test_literals_migrated | primary | 10/10 9s | 10/10 10s |

| check | candidate vs base |
| --- | --- |
| labels_added | 10/10 vs 10/10: no observed difference (p=1.000) |
| test_updated | 5/10 vs 7/10: no observed difference (p=0.650) |
| test_literals_migrated | 10/10 vs 10/10: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.58 | 17.0 | 123.0 |
| candidate | 0.56 | 18.0 | 120.3 |

## Reading

3 pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few `separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.
