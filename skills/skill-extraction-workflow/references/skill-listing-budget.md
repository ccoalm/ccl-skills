# Claude Code skill-listing budget — mechanism, repository budget, levers

Companion to the listing-budget axis in `description-authoring.md`. Before fixing a routing miss with a trigger-word edit, check what the host listing actually showed.

## Mechanism

Claude Code puts the names and descriptions of every installed skill into one listing with a fixed budget (default ~1% of the context window, `skillListingBudgetFraction`). When the listing is full, descriptions of some skills are cut short or dropped, and the least-used skills lose theirs first; the name always stays. `/doctor` shows the overflow.

Observed on one machine with about 100 installed skills, one run per row, changing only this package's descriptions:

| Total of this package's descriptions (characters) | Shortest description still shown |
| ---: | ---: |
| 15,833 | 9 |
| 7,000 | 51 |
| 6,000 | 85 |
| 5,500 | 85 |
| 5,320 | 107 |

The figures move with the other installed plugins and the host version. They show that the total matters, not what another machine will display.

## Repository budget

`scripts/check-size-budget.sh` blocks a change that raises the total above 5,500 characters. The per-description cap of 800 stays, but it does not protect the listing: every description can be under it while the total overflows. To add a trigger when the budget is full, shorten another description.

- Put the words that tell this skill from its neighbours in the first 100 characters.
- Keep phrases users really say, the deliverable, and one or two redirects for real collisions. Technology inventories and detailed ownership rules belong in the body.

## What a cut description does and does not show

A cut description makes trigger words invisible, so a trigger edit cannot help while it is cut. It does not by itself explain why a skill was not loaded. Before blaming the listing, check that users asked for that skill's work in the same period, and that the skill they got was wrong. In one measured case a skill group had zero loads and cut descriptions, but there had been no matching requests either; the full routing bank also scored the same with full and with cut descriptions, because the names alone were enough for its cases.

## Levers

- **Shorten descriptions** — the only lever this repository controls.
- **Raise `skillListingBudgetFraction`** — a user setting that applies to all skills; every session pays for the longer listing.
- **Invoke the skill once** — use lifts it out of the least-used set.
- `skillOverrides: name-only` does not apply to plugin skills (personal and project skills only).
