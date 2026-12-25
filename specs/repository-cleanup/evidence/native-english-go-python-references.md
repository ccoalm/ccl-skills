# Checks of the Go and Python references

The change covers dense passages in 22 files in the `references/` directories of `go-microservice-dev`, `python-service-dev`, compared with `main` `f5468c49`. The main pages of the skills are not part of it.

## Rules

Only wording that was hard to read was changed: sentences without a verb, sentences with several rules, and chains of nouns. Nothing was moved to another file, and no rule was meant to change. Headings, code, links and the phrases that the source register or tests point at are unchanged.

Gemini compared the old and the new text of each file, rule by rule, and listed every difference in meaning. The differences that it found in the first version are corrected. In a second comparison it found none in 17 of the 22 files, and 9 places in the other five, for example "purely internal data" for "internal pure data". Those 9 are corrected too, in most cases by going back to the old words. Those five files were not compared again after that.

One real session ran with this branch. The agent loaded the main page of `python-service-dev` and wrote a deadline for three parallel calls, but it opened none of the changed files. So the new text has not been seen in use, and nothing here shows that agents work better with it.

## Wording

Gemini saw changed passages of each file in the old and the new version, in random order and without knowing which was which. Where a block of neighboring changed lines has the same number of lines in both versions, each line is one passage. Otherwise the whole block is one passage, so a file can have fewer passages than changed rules. A file with more than 14 passages is represented by 14 of them, picked at random. Blocks of more than 9,000 characters were left out at first; they were then cut into one passage per old line and compared in the same way (9 passages in `engineering-patterns.md` and `async-and-worker-patterns.md`, included in the table). For each passage it chose the one that a native speaker would rather have written and would understand at the first reading:

| Skill | File | Words | New preferred | Old preferred | Same |
| --- | --- | --- | --- | --- | --- |
| `go-microservice-dev` | `audit-history-patterns.md` | 574 → 627 | 2 | 0 | 0 |
| `go-microservice-dev` | `domain-feature-patterns.md` | 1,179 → 1,215 | 12 | 1 | 1 |
| `go-microservice-dev` | `engineering-patterns.md` | 2,186 → 2,254 | 19 | 0 | 0 |
| `go-microservice-dev` | `error-contract-patterns.md` | 1,201 → 1,295 | 9 | 1 | 0 |
| `go-microservice-dev` | `feature-playbook.md` | 432 → 473 | 14 | 0 | 0 |
| `go-microservice-dev` | `http-gateway-client-patterns.md` | 1,376 → 1,418 | 12 | 1 | 0 |
| `go-microservice-dev` | `mq-consumer-patterns.md` | 809 → 852 | 12 | 2 | 0 |
| `go-microservice-dev` | `observability-implementation-patterns.md` | 1,462 → 1,525 | 13 | 0 | 1 |
| `go-microservice-dev` | `release-ops-patterns.md` | 1,641 → 1,706 | 14 | 0 | 0 |
| `go-microservice-dev` | `source-evidence-map.md` | 687 → 760 | 13 | 0 | 0 |
| `python-service-dev` | `ai-service-wiring-patterns.md` | 345 → 356 | 6 | 1 | 0 |
| `python-service-dev` | `async-and-worker-patterns.md` | 1,142 → 1,225 | 4 | 0 | 0 |
| `python-service-dev` | `dependency-client-patterns.md` | 1,139 → 1,220 | 6 | 0 | 0 |
| `python-service-dev` | `error-handling-patterns.md` | 591 → 618 | 4 | 0 | 1 |
| `python-service-dev` | `feature-playbook.md` | 461 → 515 | 8 | 0 | 0 |
| `python-service-dev` | `notification-patterns.md` | 510 → 565 | 7 | 0 | 0 |
| `python-service-dev` | `project-structure-and-tooling.md` | 1,187 → 1,251 | 3 | 0 | 0 |
| `python-service-dev` | `public-api-security-patterns.md` | 696 → 726 | 8 | 0 | 0 |
| `python-service-dev` | `schema-and-validation-patterns.md` | 1,263 → 1,360 | 8 | 0 | 0 |
| `python-service-dev` | `source-evidence-map.md` | 688 → 760 | 12 | 2 | 0 |
| `python-service-dev` | `testing-and-quality-patterns.md` | 1,769 → 1,859 | 14 | 0 | 0 |
| `python-service-dev` | `web-framework-patterns.md` | 530 → 561 | 8 | 0 | 0 |
| All | | 21,868 → 23,141 | 208 | 8 | 3 |

To see whether this comparison only rewards longer sentences, Gemini also got a rewrite that had been withdrawn because it was worse: three references of `nodejs-service-dev`, in which nearly every compound had been taken apart. There it preferred the old text in 36 of 42 passages.

The eight passages in which the old text was preferred went back to the old text.
