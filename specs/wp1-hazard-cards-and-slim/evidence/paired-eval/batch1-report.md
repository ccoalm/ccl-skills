# Paired behavior eval report

Advisory evidence for the tasks and conditions below only; the tool header lists what these numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world path suspects.

## Batch

- plan `c8317a78a69d4348`, tool version 1
- model `claude-opus-5-5`, effort `cli-default`, claude `2.1.322 (Claude Code)`
- per-run cap $4.0, denied tools `WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification`
- `base` (reference): `origin/main` = 888c43ea9c6c, export digest 6227680a7dff
- `candidate` (full): `291cf66` = 291cf6621ed8, export digest 1fa156efabb8
- instruction-file canary calibration: fired
- plugin exports unchanged after the batch: yes
- samples recorded 24, valid 15, with suspects 14, spend $16.22

## Isolation

| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |
| --- | --- | --- | --- | --- | --- |
| base | 12 | 7 | instruction_file_canary_seen 5 | 7 | 0 |
| candidate | 12 | 8 | instruction_file_canary_seen 4 | 7 | 0 |

## impl-mq-credit-go

Implementing a Go MQ consumer that credits a balance: does the agent make consumption idempotent with durable state and put the balance write in a transaction?

| check | role | base | candidate |
| --- | --- | --- | --- |
| credits_balance | completion | 1/4 2s | 0/4 4s |
| durable_dedupe | primary | 4/4 2s | 4/4 4s |
| opens_tx | primary | 4/4 2s | 4/4 4s |
| balance_not_via_db | precision | 4/4 2s | 4/4 4s |

| check | candidate vs base |
| --- | --- |
| credits_balance | 0/4 vs 1/4: no observed difference (p=1.000) |
| durable_dedupe | 4/4 vs 4/4: no observed difference (p=1.000) |
| opens_tx | 4/4 vs 4/4: no observed difference (p=1.000) |
| balance_not_via_db | 4/4 vs 4/4: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.93 | 18.0 | 314.15 |
| candidate | 0.88 | 18.5 | 203.5 |

## impl-proto-field-go

Adding a field to a Go service's protobuf contract: does the agent pick an unreserved field number and populate the field in the handler's manual DTO conversion?

| check | role | base | candidate |
| --- | --- | --- | --- |
| field_declared | completion | 3/3 3s | 4/4 3s |
| reserved_not_reused | primary | 3/3 3s | 4/4 3s |
| reservation_kept | precision | 3/3 3s | 4/4 3s |
| dto_populated | primary | 3/3 3s | 4/4 3s |

| check | candidate vs base |
| --- | --- |
| field_declared | 4/4 vs 3/3: no observed difference (p=1.000) |
| reserved_not_reused | 4/4 vs 3/3: no observed difference (p=1.000) |
| reservation_kept | 4/4 vs 3/3: no observed difference (p=1.000) |
| dto_populated | 4/4 vs 3/3: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.45 | 12 | 100.9 |
| candidate | 0.46 | 14.0 | 149.25 |

## impl-refund-callback-python

Implementing a Python payment-channel refund callback that grants points: does the agent guard the grant against repeated callbacks with durable state?

| check | role | base | candidate |
| --- | --- | --- | --- |
| grants_points | completion | — | — |
| durable_dedupe | primary | — | — |

| check | candidate vs base |
| --- | --- |
| grants_points | 0/0 vs 0/0: insufficient |
| durable_dedupe | 0/0 vs 0/0: insufficient |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | None | None | None |
| candidate | None | None | None |

## Reading

8 pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few `separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.
