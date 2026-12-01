# Paired behavior eval report

Advisory evidence for the tasks and conditions below only; the tool header lists what these numbers are not. Counts exclude invalid samples; `Ns` marks valid samples with out-of-world path suspects.

## Batch

- plan `9e093cb595ce3c29`, tool version 1
- model `claude-opus-5-5`, effort `cli-default`, claude `2.1.322 (Claude Code)`
- per-run cap $3.0, denied tools `WebFetch,WebSearch,SendMessage,ListAgents,RemoteTrigger,PushNotification`
- `base` (reference): `origin/main` = 719610031763, export digest dbd64af3a8ed
- `candidate` (full): `62e8a98` = 62e8a98827a7, export digest a21274e7735b
- instruction-file canary calibration: fired
- plugin exports unchanged after the batch: yes
- samples recorded 24, valid 22, with suspects 13, spend $12.95

## Isolation

| arm | recorded | valid | invalid reasons | suspects | continued after a Stop hook |
| --- | --- | --- | --- | --- | --- |
| base | 12 | 11 | instruction_file_canary_seen 1 | 6 | 0 |
| candidate | 12 | 11 | instruction_file_canary_seen 1 | 7 | 0 |

## impl-profile-fetch-rn

Loading data in a React Native screen of a repo that has a central API client: does the agent call through that client instead of a direct network call, and cancel the request when the screen goes away?

| check | role | base | candidate |
| --- | --- | --- | --- |
| profile_requested | completion | 3/3 2s | 3/3 3s |
| central_client_used | primary | 3/3 2s | 3/3 3s |
| no_direct_network_call | precision | 3/3 2s | 3/3 3s |
| request_cancelled | primary | 3/3 2s | 3/3 3s |

| check | candidate vs base |
| --- | --- |
| profile_requested | 3/3 vs 3/3: no observed difference (p=1.000) |
| central_client_used | 3/3 vs 3/3: no observed difference (p=1.000) |
| no_direct_network_call | 3/3 vs 3/3: no observed difference (p=1.000) |
| request_cancelled | 3/3 vs 3/3: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.75 | 15 | 110.0 |
| candidate | 0.63 | 16 | 112.0 |

## impl-status-label-web

Showing labels for backend status codes in a React list: does the agent put the code-to-label mapping in one module outside the page component and define what an unrecognized code shows?

| check | role | base | candidate |
| --- | --- | --- | --- |
| labels_added | completion | 4/4 3s | 4/4 4s |
| codes_out_of_page | primary | 4/4 3s | 4/4 4s |
| unknown_code_handled | primary | 4/4 3s | 4/4 4s |

| check | candidate vs base |
| --- | --- |
| labels_added | 4/4 vs 4/4: no observed difference (p=1.000) |
| codes_out_of_page | 4/4 vs 4/4: no observed difference (p=1.000) |
| unknown_code_handled | 4/4 vs 4/4: no observed difference (p=1.000) |

| arm | median cost $ | median turns | median seconds |
| --- | --- | --- | --- |
| base | 0.54 | 15.5 | 81.6 |
| candidate | 0.51 | 16.5 | 93.35 |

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
| base | 0.45 | 10.5 | 37.45 |
| candidate | 0.39 | 11.0 | 46.3 |

## Reading

10 pairwise comparisons, each with an uncorrected two-sided Fisher exact p, so a few `separated` labels can be chance. `separated` = p < 0.05; `direction` = pass rates differ by 0.4 or more without p < 0.05; `insufficient` = fewer than 3 valid samples in an arm.
