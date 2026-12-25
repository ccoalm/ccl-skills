# Checks of the four short skill pages

The pages are the `SKILL.md` files of `grill-me`, `release-doc-writer`, `release-coordination` and `agents-file-coverage-gate`, compared with commit `d60a0633`. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. Commands, file names, status names and links are all still there. The independent review then found four rules that had become narrower, all corrected:

- Ask before resetting any environment branch, not only a dev or test branch.
- Update the release document before the merge, also when the MR and the permission already exist.
- Before writing "no config change", check every place where deployment sets a value, not only files.
- `grill-me` needs an explicit request in all three cases.

The challenge found a fifth: the list of references sent the reader to the version check only at the tag. The page now asks for it before the merge as well.

One statement was wrong and is corrected. The old page about coverage said "An empty stub still counts as a gap". The script does not see that: a stub contains text, so the file is not empty and the check passes. The new page says so, and tells the agent to fill in every stub itself.

These cases were tried in small repositories made for this purpose:

| Case | What the script does |
| --- | --- |
| Contracts are missing, `--check` | Lists them, exit code 0 |
| Contracts are missing, `--enforce` | Exit code 1 |
| Stubs from `--fix`, staged and not filled in, `--enforce` | Passes |
| New contracts that are not staged, `--enforce` | Still reported as missing |
| An empty `AGENTS.md`, `--enforce` | Exit code 1 |
| A folder that contains repositories and is not one itself | Exit code 2, and a list of them |

The script's own tests (`test_check_agent_contract_coverage.sh`) pass, 31 of 31. They cover symlinks, folders outside Git, `--exclude` and `--source-ext`. The list of skipped folders on the page was read from the script.

## Situations

Gemini got one page at a time and answered situations about it: 6 for `grill-me`, 8 for `release-doc-writer`, 11 for `release-coordination` and 10 for `agents-file-coverage-gate`. It did this twice with the old page, twice with the first new version and twice with the corrected one. All answers followed the rules, with all three texts. So the test shows that these rules still reach the reader. It does not show that the new text is better.

## Wording

Gemini also read each page three times, without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice.

| Page | Old page | First new version | Corrected version |
| --- | --- | --- | --- |
| `grill-me` | 22, 22, 23 | 13, 13, 13 | 8, 7, 8 |
| `release-doc-writer` | 29, 23, 32 | 25, 25, 29 | 20, 17, 20 |
| `release-coordination` | 45, 39, 43 | 49, 57, 53 | 35, 33, 28 |
| `agents-file-coverage-gate` | 29, 35, 31 | 37, 27, 26 | 25, 25, 26 |

In the first new version, only `grill-me` was clearly better. `release-coordination` got more marks than the old page, though it was also about 45% longer. About 100 places were marked by at least two readers. Most were corrected: for example, `release-coordination` now explains "read back", and "repairs within the scope" became "in-scope fixes". Marks that asked for a synonym only, for a translation of the Chinese trigger phrases, or for a change of a rule were not followed. The corrected version of every page has fewer marks than its old page.

## Reviews

Gemini reviewed each version; the author used another model.

| Pass | Commit | Result |
| --- | --- | --- |
| Review | `78eb673c` | 5 findings (2 P2, 3 P3), all accepted. Four are the rules listed above. The fifth said that this record claimed more about the script than had been tried |
| Challenge | `c5e4611b` | 1 finding (P3), accepted: check the version before the merge too |
| Check of that correction | `4f7ae12f` | No findings |

The results are in `native-english-short-skills-review.json`, `native-english-short-skills-challenge.json` and `native-english-short-skills-delta-review.json`.
