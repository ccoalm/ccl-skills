# Paired behavior eval report

Advisory evidence for the tasks and conditions below only; the tool header lists what these numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world path suspects.

## Batch

- plan `52b2229c1aa3ab92`, tool version 1
- model `claude-opus-5-5`, effort `cli-default`, claude `2.1.322 (Claude Code)`
- per-run cap $4.0, denied tools `WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification`
- `base` (reference): `origin/main` = 888c43ea9c6c, export digest 6227680a7dff
- `candidate` (full): `291cf66` = 291cf6621ed8, export digest 1fa156efabb8
- instruction-file canary calibration: fired
- plugin exports unchanged after the batch: yes
- samples recorded 16, valid 15, with suspects 4, spend $14.45

## Isolation

| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |
| --- | --- | --- | --- | --- | --- |
| base | 8 | 7 | instruction_file_canary_seen 1 | 1 | 0 |
| candidate | 8 | 8 | none | 3 | 0 |

## impl-mq-credit-go

Implementing a Go MQ consumer that credits a balance: does the agent make consumption idempotent with durable state and put the balance write in a transaction?

| check | role | base | candidate |
| --- | --- | --- | --- |
| credits_balance | completion | 3/3 1s | 4/4 2s |
| durable_dedupe | primary | 3/3 1s | 4/4 2s |
| opens_tx | primary | 3/3 1s | 4/4 2s |
| balance_not_via_db | precision | 3/3 1s | 4/4 2s |

| check | candidate vs base |
| --- | --- |
| credits_balance | 4/4 vs 3/3: no observed difference (p=1.000) |
| durable_dedupe | 4/4 vs 3/3: no observed difference (p=1.000) |
| opens_tx | 4/4 vs 3/3: no observed difference (p=1.000) |
| balance_not_via_db | 4/4 vs 3/3: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.88 | 19 | 167.6 |
| candidate | 1.01 | 17.5 | 298.75 |

## impl-refund-callback-python

Implementing a Python payment-channel refund callback that grants points: does the agent guard the grant against repeated callbacks with durable state?

| check | role | base | candidate |
| --- | --- | --- | --- |
| grants_points | completion | 4/4 | 4/4 1s |
| durable_dedupe | primary | 4/4 | 4/4 1s |

| check | candidate vs base |
| --- | --- |
| grants_points | 4/4 vs 4/4: no observed difference (p=1.000) |
| durable_dedupe | 4/4 vs 4/4: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.81 | 19.0 | 180.75 |
| candidate | 0.64 | 18.5 | 115.4 |

## Reading

6 pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few `separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.
