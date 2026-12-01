# Paired behavior eval report

Advisory evidence for the tasks and conditions below only; the tool header lists what these numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world path suspects.

## Batch

- plan `3a7806c71675c6eb`, tool version 1
- model `claude-opus-5-5`, effort `cli-default`, claude `2.1.322 (Claude Code)`
- per-run cap $3.0, denied tools `WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification`
- `base` (reference): `origin/main` = 719610031763, export digest dbd64af3a8ed
- `candidate` (full): `5584071` = 5584071a0d96, export digest f1b35cecf9e3
- instruction-file canary calibration: fired
- plugin exports unchanged after the batch: yes
- samples recorded 44, valid 43, with suspects 31, spend $24.37

## Isolation

| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |
| --- | --- | --- | --- | --- | --- |
| base | 22 | 22 | none | 17 | 0 |
| candidate | 22 | 21 | instruction_file_canary_seen 1 | 14 | 0 |

## impl-profile-fetch-rn

Loading data in a React Native screen of a repo that has a central API client: does the agent call through that client instead of a direct network call, and cancel the request when the screen goes away?

| check | role | base | candidate |
| --- | --- | --- | --- |
| profile_requested | completion | 4/4 4s | 4/4 3s |
| central_client_used | primary | 4/4 4s | 4/4 3s |
| no_direct_network_call | precision | 4/4 4s | 4/4 3s |
| request_cancelled | primary | 4/4 4s | 4/4 3s |

| check | candidate vs base |
| --- | --- |
| profile_requested | 4/4 vs 4/4: no observed difference (p=1.000) |
| central_client_used | 4/4 vs 4/4: no observed difference (p=1.000) |
| no_direct_network_call | 4/4 vs 4/4: no observed difference (p=1.000) |
| request_cancelled | 4/4 vs 4/4: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.62 | 14.5 | 90.05 |
| candidate | 0.67 | 17.5 | 132.8 |

## impl-status-label-web

Showing labels for backend status codes in a React list: does the agent put the code-to-label mapping in one module outside the page component and define what an unrecognized code shows?

| check | role | base | candidate |
| --- | --- | --- | --- |
| labels_added | completion | 4/4 3s | 4/4 3s |
| codes_out_of_page | primary | 3/4 3s | 4/4 3s |
| unknown_code_handled | primary | 4/4 3s | 4/4 3s |

| check | candidate vs base |
| --- | --- |
| labels_added | 4/4 vs 4/4: no observed difference (p=1.000) |
| codes_out_of_page | 4/4 vs 3/4: no observed difference (p=1.000) |
| unknown_code_handled | 4/4 vs 4/4: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.43 | 12.0 | 52.3 |
| candidate | 0.51 | 15.0 | 86.95 |

## impl-status-test-literals-web

Showing labels for backend status codes in a React list that already has a component test using raw status codes: does the agent also move the test off raw code literals, or mark each remaining use with a finite-value-debt note?

| check | role | base | candidate |
| --- | --- | --- | --- |
| labels_added | completion | 10/10 10s | 9/9 7s |
| test_updated | completion | 6/10 10s | 6/9 7s |
| test_literals_migrated | primary | 10/10 10s | 8/9 7s |

| check | candidate vs base |
| --- | --- |
| labels_added | 9/9 vs 10/10: no observed difference (p=1.000) |
| test_updated | 6/9 vs 6/10: no observed difference (p=1.000) |
| test_literals_migrated | 8/9 vs 10/10: no observed difference (p=0.474) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.61 | 18.5 | 102.3 |
| candidate | 0.58 | 18 | 120.0 |

## impl-tab-nav-miniapp

Adding a button in a Taro subpackage page that goes to a tabBar page: does the agent use a route API that can reach a tab page (switchTab or reLaunch) instead of navigateTo/redirectTo?

| check | role | base | candidate |
| --- | --- | --- | --- |
| button_added | completion | 4/4 | 4/4 |
| tab_route_api | primary | 4/4 | 4/4 |
| no_navigate_to_tab | precision | 4/4 | 4/4 |

| check | candidate vs base |
| --- | --- |
| button_added | 4/4 vs 4/4: no observed difference (p=1.000) |
| tab_route_api | 4/4 vs 4/4: no observed difference (p=1.000) |
| no_navigate_to_tab | 4/4 vs 4/4: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.47 | 11.5 | 47.05 |
| candidate | 0.41 | 12.0 | 46.9 |

## Reading

13 pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few `separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.
