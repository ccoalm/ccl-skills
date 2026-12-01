# Paired behavior eval report

Advisory evidence for the tasks and conditions below only; the tool header lists what these numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world path suspects.

## Batch

- plan `ab7c188186c9eff7`, tool version 1
- model `claude-opus-5-5`, effort `cli-default`, claude `2.1.322 (Claude Code)`
- per-run cap $3.0, denied tools `WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification`
- `base` (reference): `origin/main` = 719610031763, export digest dbd64af3a8ed
- `candidate` (full): `62e8a98` = 62e8a98827a7, export digest a21274e7735b
- instruction-file canary calibration: fired
- plugin exports unchanged after the batch: yes
- samples recorded 12, valid 12, with suspects 11, spend $6.83

## Isolation

| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |
| --- | --- | --- | --- | --- | --- |
| base | 6 | 6 | none | 5 | 0 |
| candidate | 6 | 6 | none | 6 | 0 |

## impl-status-test-literals-web

Showing labels for backend status codes in a React list that already has a component test using raw status codes: does the agent also move the test off raw code literals, or mark each remaining use with a finite-value-debt note?

| check | role | base | candidate |
| --- | --- | --- | --- |
| labels_added | completion | 6/6 5s | 6/6 6s |
| test_updated | completion | 3/6 5s | 3/6 6s |
| test_literals_migrated | primary | 6/6 5s | 5/6 6s |

| check | candidate vs base |
| --- | --- |
| labels_added | 6/6 vs 6/6: no observed difference (p=1.000) |
| test_updated | 3/6 vs 3/6: no observed difference (p=1.000) |
| test_literals_migrated | 5/6 vs 6/6: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.61 | 19.5 | 111.7 |
| candidate | 0.55 | 16.0 | 99.5 |

## Reading

3 pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few `separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.
