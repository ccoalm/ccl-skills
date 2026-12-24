# S2: validation of the content update

The checks against official sources, and the comparison of old and new wording, are in [`s2-content-refresh.md`](s2-content-refresh.md).

## Reviews

Codex ran every round on a read-only snapshot. The commits were combined into one before the push, with the same content, so the commit ids below are not on the branch.

The first review is void because the worktree changed while it ran, and it gave no verdict. Its 9 leads were checked anyway: 8 were accepted. The ninth said that starting the next slice automatically after a merge was not authorized; it was rejected because the user had asked for exactly that.

**Implementation review** of `c18fe50c`: 3 P2, 1 P3, all accepted (`s2-review.json`).

| Finding | What was done |
| --- | --- |
| Comparing only the output is not enough when Argo CD moves from a plugin to its built-in generator | Compare the whole contract of inputs and outputs |
| Vitest before version 4 needs different packages | Stated separately per major version |
| Sending native histograms through remote write must be turned on separately (`send_native_histograms`) | Added |
| The time to recheck model defaults had been removed | Restored, and no longer tied to one version |

**Challenge** of `6def15e9`: 2 P1, 1 P2, all accepted (`s2-challenge.json`).

| Finding | What was done |
| --- | --- |
| P1: once native histograms are scraped, the classic `_bucket` series are no longer scraped by default, and alerts silently stop working | fixed: turn on `always_scrape_classic_histograms` first and turn it off after all queries have moved; source: [Prometheus documentation](https://prometheus.io/docs/specs/native_histograms/) |
| P1: OpenAI's implicit cache adds breakpoints itself, so tenant content after a breakpoint you set can still be cached | fixed: require the mode that honors only explicit breakpoints, or isolate by organization or account where that mode is missing; source: [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) |
| P2: a Go 1.27 build with `GOEXPERIMENT=nojsonv2` has no v2 package | fixed: check the build environment as well; source: the build tags in the v2 source |

**Incremental review 1**, only the changes after the challenge, at `5fb03c86`: 2 P1, both accepted (`s2-delta.json`).

| Finding | What was done |
| --- | --- |
| P1: `_sum` and `_count` are classic series too, so turning the option off after moving only `_bucket` loses them | fixed: turn it off only after the queries on all three series have moved |
| P1: seeing no cache hit across tenants does not prove isolation | fixed: rely on the isolation boundary that the provider documents |

**Incremental review 2**, only those two fixes, at `c8690dcf`: no findings (`s2-delta-2.json`). Only this record and the review result were added afterwards.

## Local checks

- `make test-affected`, and `check-ccl-skills.sh` with the private-information audit, passed on the final commit.
- They had failed three times on the way: a register row cited an incomplete path; two register anchors pointed to lines that were not rules, and those lines were rewritten as rules; a fix and its register row were in different commits, which ended when the commits were combined.
- The full test suite was left to CI.
