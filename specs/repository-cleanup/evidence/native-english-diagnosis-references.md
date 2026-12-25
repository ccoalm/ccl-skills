# Checks of the diagnosis references

The change covers the dense passages of `diagnosis-playbook.md` and `prevention-routing.md` in `skills/defect-diagnosis/references/`, compared with `main` `0969b3f1`. They had not changed on `main` up to `2b1500ba`, the newest `main` that is merged into this change. The main page of the skill is not part of it.

## Rules

Each changed sentence was compared with its old version. Nothing was moved to another file, and no rule was meant to change. The largest changes are the four classes of a red CI result and the order of probes. Each was one paragraph and is now a list. Headings and the phrases that the source register points at are unchanged.

## Situations

These are answers of a model, not of people. Gemini got the two files and answered 17 situations, twice with the old text and twice with the new one. Both pairs of answer sets were compared line by line, and the decisions were the same. The answers came before the last corrections of single sentences and before the corrections from the reviews, and were not repeated. There were no real sessions for this change.

## Wording

Gemini also read the files without knowing whether they were old or new, and marked what a native speaker would not write or had to read twice. It marked 46 and 46 places in the old text and 38 and 38 in a version before the last corrections. Of the 38, one mark in the first reading and two in the second concern sentences that this change wrote. One of these sentences and one word in another were changed after that, and later the sentences that the reviews name below. The final text was not read again.

A first version rewrote almost every sentence of the two files and had 59 marks in one reading. It was withdrawn. The same happened to a rewrite of three references of `nodejs-service-dev`: 70 marks in one reading, against 32 and 32 for the old text. Those files stay as they are.

## Reviews

Gemini reviewed commit `794ab2f6` and had five findings, two P2 and three P3. All were right and are corrected. In the playbook, "a minimal ordered subsequence" had become "the shortest sequence", which the method cannot promise. "A non-gating trigger" had become one that does not gate the merge, which would have included gates for a release or deployment. The condition for a restricted search named any evidence instead of evidence that confines the cause. The other two findings were about this record.

Gemini then attacked commit `63fcb4ab`, which has these corrections, and had one P3 finding: this record spoke of corrections from the reviews without listing them. This section was added.

The change was then joined with the one to the release and terminal references, on `main` `2b1500ba`. A short review by Gemini of the whole, commit `cae9e935`, had two P3 findings about sentences in the two records. They are corrected; no reference file changed after that review.
