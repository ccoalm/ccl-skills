# Evidence controls, acquisition order and multi-round program mode

This page holds the detailed steps and limits behind the hard rules, program mode and closeout of `SKILL.md`.

## 1. Coverage preflight and claim types

### Limits of the coverage preflight

The four classes are an organizing control for the labels "complete" and "deep". They do not claim that every topic follows one systematic-review standard.

- By default, the user's material is a lead, not the boundary of the research. External search may be closed off only when the user explicitly asks to work "仅基于这些材料" ("from these materials only").
- "本轮不要执行检索" ("no searching this round") or "先给计划" ("give me the plan first") only leaves the retrieval status at `pending`. It does not limit the sources.
- **When the object is a specific organization rather than a topic, fix the estimand first and then walk the list of channel classes in `references/public-disclosure-channels.md`.** The list only guards against classes nobody thought of and adds no closing status of its own. A class you cannot get through counts as an open cell.

### The three claim types in the synthesis brief

Label each claim "stated by the source", "inference supported by evidence" or "author's judgment". These types are independent of the consensus, dispute and blind-spot **layers** from step 2: the layer says where a statement belongs, and the type says what it stands on.

- "Stated by the source" is an **attribution, not a guarantee of truth**. Write "source X claims"; credibility is still expressed separately through the `grounded` rules and the quality of the source.
- A sentence with the author's judgment carries an explicit marker such as "in our judgment".
- If the evidence reaches only as far as an inference, use graded wording, for example "the mechanism can be shown, the parameters cannot". Never let a judgment pass in the wording of a fact.
- The types apply to **interpretive and inferential claims**. The exemption for direct observations covers only **raw counts and measurements**: numbers really returned by a tool call in this session, which go in a `grounded` row of the evidence table and are stated as they are. A classification, score or verdict produced by a tool, such as a checker's pass or risk level, is still labelled as inference or judgment, with the name of the tool and the limits of its authority.
- **The rule covers every such claim in the brief.** The one-paragraph summary, the hidden connection, the actionable recommendation and the frontier question must not introduce a new load-bearing assertion that is not among the key findings. If one is needed, first add it to the key findings and to the evidence table.

## 2. Checks on evidence: reconciliation, controls, comparability, entity resolution

### Reconciliation within the source, and bounds

A `grounded` label (source link, excerpt actually retrieved, a call that can be found in the session) does not make what you **do with the data afterwards** correct. A row in a statutory report often contains both the components and the row total, so summing the whole row gives twice the value.

**How this fails:** the components and the row totals of a report were summed together, and the resulting "employees in country X" exceeded the organization's **global headcount**. The reverse has happened too: a number of unclear origin was discarded as "parsing noise", when it was in fact the total of several sub-items.

**Reconciliation proves only that you did not misread the table. It is not independent verification.** Components and totals often come from the same definition and the same program, so they are bound to agree. Reconciliation is also possible only against a control total with **the same estimand, scope, period and unit as the derived value, and with categories that are mutually exclusive and additive**. Using a "total" that fails these conditions forces you to add up categories that overlap, or makes you wrongly reject a legitimate derived value.

After the figures reconcile, you must still check separately the unit, the period, the legal and geographic scope, duplicate unique keys, and whether a missing partition is a true zero or was not reported. Comparing orders of magnitude with a separate, independent definition is only a sanity check: it can refute but not confirm.

When the figures do not reconcile, follow the order of diagnosis: parsing, units, rounding and versions → revisions, errata and internal contradictions of the source → if still unexplained, report the conflict as it is and do not let the figure enter a conclusion as a definite value. **What is forbidden is tuning parameters again and again to reach a target number**, not every parsing fix. A fix that the source's format or schema supports is legitimate (negative numbers in parentheses, thousands separators, units in footnotes), as long as you keep the difference before and after, and the basis.

### Two controls for a negative result

Any load-bearing negative result (two groups have no match, a channel has no record of a person, adding a variable makes no difference) has a twin explanation: the matching rule, similarity measure or pipeline cannot detect **anything**. A broken tool returns **exactly the same output** as a true "none". You can build two controls yourself, and neither needs external ground truth:

- **Positive control (self-matching).** Split the data of the same entities into two halves along a dimension unrelated to the conclusion, and build a profile from each half. Ask whether the nearest neighbor of each A-half profile among all B-half profiles is the entity itself. The objects and the features are the same, so the method **must** find this match. If it does, the original negative result says something about the objects. If it does not, the method is too weak, and this round's negative result drops to "untested".
  - **Self-matching counts only after you remove identifying shortcuts.** If the halves share a direct identifier (the same ID, name string or unique phrase), or a feature that only the target side has, self-matching succeeds through that shortcut. The real task offers no such overlap between the two sides, so the method "passes" the control and still cannot detect relations across groups.
  - Build the profiles from the features visible in the real task, remove the shortcuts, then run the self-matching. If you cannot remove them, this control does not suit this negative result: find another control, or record it as untested.
- **Null control (shuffling that preserves the distribution).** **Shuffle and recombine the identifiers and attributes within the target set**. This gives false targets with exactly the same distribution but destroyed identities. Run the same rules against them. The hit rate is the **rate of chance collisions**. It also answers whether the method matches generic features rather than identity: a method that scores wrong targets highly measures vocabulary, not objects.
- Together the controls give a **diagnostic range**: at the low end, exact-match hits minus the chance collision rate; at the high end, hits under a relaxed rule. This is more honest than a single percentage. **But it is not a statistical confidence interval and must not be reported as one.** It handles neither sampling error nor dependence between matches, and nothing guarantees that a relaxed rule errs in only one direction, so the true value may well lie outside the range. To put it into a conclusion as an interval, also state the identifying assumptions and give a proper estimate of the uncertainty. Otherwise use it only to diagnose the order of magnitude, and label it as a diagnosis, not an interval. If the self-review already knows the direction of a bias (for example "normalized but not disambiguated, so recall reads high"), use the control on that side to bound it.

"Reconciliation is not independent verification" and this rule are **two separate axes**. Reconciliation checks whether the data was misread; discriminating power checks whether the method can tell cases apart. A negative result stands only when both pass.

### Comparability across periods, and changes of coding

Two common reasons why one field cannot be compared across periods are periodicity and a change in how the field is reported. Both make a curve look like broken data.

**How this fails:** filing periods of different kinds were added and compared directly, and the conclusion was that "this field is reported inconsistently and is unusable". The data was cleanly periodic; it only needed like periods compared with like.

**The same form does not make figures comparable.** When a merger or reorganization changes which legal entities are included, comparing a fiscal quarter with the same fiscal quarter still gives a false trend. You must go through the comparability vector item by item: period, field definition, unit, currency and price basis, geographic scope, legal scope, coverage threshold, revision, method of measurement.

If there is an official bridge or mapping table, **assess** whether it can be used: whether its coverage is complete, whether it is many-to-many, whether the error can be quantified, and whether it was designed for a regulatory transition rather than for this analysis. You must not ignore it without a reason, but declining to harmonize after the assessment is a legitimate conclusion.

When one field collapses to near zero and another jumps in the same period, **raise a change of coding as a hypothesis to test** rather than declaring the data invalid. **Merging the two into one semantic bucket must first have a semantic basis**: field definitions, filing instructions, change records or a formal mapping table. **A numerical identity, such as the sum of two columns staying constant across periods, is only a sanity check or a sign of migration, not a basis.** Two fields with different meanings can easily rise and fall while their sum happens to stay stable. An identity cannot prove that categories are mutually exclusive and exhaustive, or that fields mean the same.

Without a semantic basis you may only report the fields side by side, marked "not comparable". They may be different concepts, have different statistical scopes or reflect a real structural change, and merging them without a basis creates new derived data that is not `grounded`.

When periods differ in length, choose by the meaning of the measure: the value for the same period, a rate per unit of exposure, an annualized value or a share. "Switch to shares" is not always right. With a stock as the denominator, a strongly seasonal flow, or a numerator and denominator that cover different periods, shares are no more comparable.

**A fix to a definition must become something the later steps reuse, not just a footnote in the deliverable.** A conversion, query or versioned mapping that can be recomputed within this analysis will do; you need not change shared rules each time. With only a footnote, the second half of the same research will make the mistake again.

### Entity resolution in third-party datasets, and the denominator of recall

Aggregated datasets merge organizations with similar names, or people who share a name, into one entity entry. Filtering by the entity ID then brings in a whole batch of unrelated records at once.

**How this fails:** an academic database's entry for an organization carried literature from fields that had nothing to do with its business. An author entry carried over a thousand institutions and several thousand papers, because people with the same name had been merged.

- Before you filter by entity ID, sample the raw fields and check them (the original signature string, the original institution name). **Fix the sampling frame, the selection method and the acceptance condition before you see the results**; otherwise even "sample size 1" complies in form. A convenience sample can only find errors. It cannot authorize an aggregate over the population.
- Check both directions, **merge** (different objects combined into one) and **split** (one object broken into several), with aliases and the history of the organization.
- **Reporting only precision is the most common false assurance.** Pick a few records that are obviously right and you get 100% precision, while the target may be split across several IDs, former names or sub-organizations. Recall is then only half: the sample is all correct and the total is systematically too low.
- **The denominator of recall is hard to get.** Sampling only the records that an ID already returned cannot show those it did not return. There is no observable test for whether two paths really are "independent". Their union `|A∪B|` gives only the **number of unique objects observed**, which is a lower bound on the size of the population, not on recall. Recall is a ratio, and with an unknown denominator it can be arbitrarily close to 0. The two paths may also share an upstream index, or the same bias in language, time, region or inclusion. The intersection `|A∩B|` is certainly not a coverage rate. If you estimate with capture–recapture or a similar method, you must state the independence assumption, the error and the limits of use. Without a candidate set whose completeness has a basis, or a validated gold set, record "recall unknown". **There is then no lower bound on recall that you can report, and you must not publish the population size or ratios either.**
- Recomputing along a second path that reads the same preprocessed result is only a **consistency check**. It cannot find an error the two share upstream.
- When entity resolution is unreliable, you must not use the data to estimate ratios of the original population. A subset that a person has confirmed record by record can still support a narrow conclusion **after you redefine the estimand and state the selection bias**, but say clearly that it no longer estimates the original population.
- When entity resolution is unreliable, a "strict subset" picked by a filter does not rescue the result either, because the condition that selects it is correlated with the property under study: filtering out entities with many attributes filters out the phenomenon you are looking for.

### Your own name matching

The previous section is about the entity resolution built into a dataset. This one is about **the filter you write yourself**.

- **Anchor the match; do not use a bare substring.** When you filter an entity by name, a bare substring also catches unrelated entities whose names contain the same word. A common word can bring in several institutions that have nothing to do with it. Use a start anchor plus a known set of legal suffixes, and **output the distinct name variants that matched, with their counts**. With thousands of variants, look at the distribution and the long tail, not at each one.
- **Do not normalize and count in the same step.** Normalize the spellings of one entity first (abbreviations, middle parts of names, differences in legal suffix), and keep the normalization table readable by a person. If normalization and counting share a line, you cannot tell whether an error comes from the matching or from the data.
- **Check for both too much and too little normalization; the two need different sampling frames.** Too much merges two different entities into one: **sample within one canonical bucket** and see whether everything in it really is the same. Too little splits one entity into two: **sample from the full candidate set or a gold set** and see whether all the aliases of the entity landed in the same bucket. Record the **sampling method, sample size and decision threshold**, as the sampling rule in `SKILL.md` requires. "We looked at a sample" is not evidence, because a few chosen positives will always confirm themselves.

### Did you get everything?

Paging, a result cap or a retry interrupted by `Retry-After` can each hand you **incomplete data in perfect syntax**, and nothing reports an error:

- A paging loop must assert its stop condition: a short page or zero rows. Compare the accumulated row count with the total that the dataset or report states.
- When you hit a server-side result cap (many interfaces have a hard one), fetch again in narrower slices. Do not settle for the one page at the cap.
- **How to notice a cap: a whole number exactly equal to the documented page limit (100, 500, 1000…) signals "this page is full" and is not enough to serve as a total.** It does not prove that there is another page, because the total may really be N. But if you did not page, it is often the only hint: the interface returns 200, all fields are there and the values look plausible. Before you use such a number as a size, a denominator or a base for a ratio, check in this order:
  1. **Request the next page.** An empty page supports the total but does not prove it: an expired cursor, trimmed permissions, a wrong paging parameter or a momentary server fault can all return one. So look at the empty page together with **the success status of that request and whether the paging cursor advanced normally**.
  2. **Compare with the total the source states, if it states one.**
  3. If neither check is possible, record the number as a lower bound, not as a count.
- After an interruption and retry you must be able to tell whether rows are repeated. That is why paging needs a stable sort key.

### Your checker can lie to you

These common false passes and false failures all look like "the checker says pass" or "the checker says fail" when the opposite is true:

| Failure | What you see | Prevention |
|---|---|---|
| A subshell loses its environment | `sed`/`cut` not found inside a loop, and output full of failures | A broken checker and a real failure look the same in the output. **First prove that the checker can correctly report both success and failure** |
| Reimplementing a gate instead of running it | Your own script says "all passed"; the real gate fails | **The gate itself is the test.** Do not rewrite its parsing logic |
| Capturing only stdout | The lines that matter went to stderr, so a "no new failures" comparison rests on partial output | Capture both streams: `> file 2>&1` |
| Reading the wrong exit code | After `cmd \| head`, `$?` is the status of `head`, not of `cmd` | To judge whether a command succeeded, do not pipe it; or read `PIPESTATUS`/`pipestatus` |
| **The checker works, but checked only some combinations** | A real conflict falls on a pair that was never compared, and the check passes quietly | **List which combinations the checker covers and which it does not. Work out the size before you decide.** All pairs is N(N-1)/2; for a few dozen members that is usually too cheap not to run. But it grows with the square: when N is in the thousands, or each pair needs parsing, a remote request or a model call, use stratified sampling along known risk dimensions, and state in the deliverable which combinations were checked |

**Being able to report a failure is not the same as checking enough.** In the first four rows the checker is **broken**. In the fifth it **works but covers too little**, which is harder to notice because its pass is genuine. The questions differ: one asks whether it can report an error, the other which combinations it compared. If you check only the relation you expect (adjacent, consecutive, same kind), you will miss a conflict that reaches past it.

**A conservative implementation sometimes saves you.** If it deduplicates by unique key instead of summing by file, the result is right even when the check missed something. Record clearly that the implementation saved the result, not your check, **and then still complete the check**. Nobody promised that protection. When the next refactoring removes it, the incomplete check will still show green.

The same holds for **parameters**. Checking that a parameter exists and works does not check under which conditions it has no effect. `--max-filesize` is an example: the size suffix does work, and it is also true that on older versions the option has no effect at all on responses of unknown length.

## 3. Baseline order: spend the effort where it counts

In deep research that collects public data, most of the time often goes not into fetching but into **rework**. The order below is a **default, not a universal requirement**.

| Step | What to do | Cost of skipping it |
|---|---|---|
| 1 | **Define the object of study and the estimand**: what the object, population and scope are, on what basis and as of which date. For an organization, also decide between a single legal entity, the consolidated group, a brand, a business unit or a network | Every later table collects evidence for the wrong object: correct in form, with the population swapped |
| 2 | **Walk the source or channel classes that apply to each load-bearing claim**, without digging into any yet. For an organization, use `public-disclosure-channels.md`; otherwise make your own list | The most valuable source turns up last. Using the wrong list also creates false coverage |
| 3 | **Rank by yield per unit of effort**, not by familiarity | Starting with large raw records because they are familiar yields far less per hour than structured summary reports |
| 4 | **Fix the definitions**: period, scope, unit, revision | You discover after fetching that figures cannot be compared, and compute the same data three times |
| 5 | Fetch, and self-check on the spot (`public-data-acquisition.md` §3) | A wrong value is found only after it is in the conclusion |
| 6 | Then dig into the remaining channels | — |
| 7 | Write last | An outline built first dictates what gets fetched |

**When you may reorder** (record why, and still freeze the estimand and the definitions before any load-bearing conclusion, as the baseline-order rule in `SKILL.md` requires):

- **Incremental update.** If the estimand and the definitions were fixed last round and have not changed, you may start at step 5. But last round's pipeline is a hypothesis. Sample-check it before you reuse its fetch scripts or parsing methods:
  - Running the self-check once and confirming one known value is only a smoke test, not a completed re-verification. Rerun the invariants that apply, according to risk: schema and fields, paging and completeness, reconciliation.
  - Write down which branches the check covered (paging, regions, error branches), since a known value may have used only the main path.
  - **Bind the record to the identity of the pipeline and the input**: a content hash of the script and a fingerprint of the response. Modification times and logical version numbers are only hints and do not keep a verification valid: `touch` or a cache restore can make the mtime meaningless, and content can be replaced under the same version number. If either identity changes, the coverage record is void and the pipeline is unverified again.
  - **While a branch on the path of a load-bearing conclusion is unverified, the reuse status is `pending` and its output must not enter a load-bearing conclusion.** Honestly recording a branch as uncovered does not permit reuse as usual; only a branch that touches no load-bearing conclusion may go through with residual risk. A redesigned source, a renamed file or a drifted field breaks an old script, and the most dangerous form is a silent false green: the script still reads a stale file, or finds no match by name and skips.
- **The user has already given material**: read it first, then return to step 2 to add channels.
- **A source with limited access time** (an interface about to be shut down, a short snapshot window): fetch first to secure the data, then complete the definitions before any conclusion, as the baseline-order rule in `SKILL.md` requires.
- **Unknown availability**: first run one cheap probe, with a single entry point per class, then return to step 3 to rank.

**Two things are easiest to underestimate when you rank in step 3:**

- **How many periods one document covers.** Many periodic reports **include the comparative figures of the previous period**, so N documents give at most `2N` period cells. But the **number of unique periods is the size of the set of those periods**. N consecutive documents (`2022,2021`, `2023,2022`, `2024,2023`…) overlap and give `N+1` unique periods, not `2N`. Only when the two periods of each document do not overlap with the others does the number approach `2N`. **Rank by unique periods, not by documents × 2.** This is also a trap: if you add up both periods of every document as independent data, the overlapping periods count twice.
- **How many orthogonal entry points one population has.** The same objects can often be listed along several dimensions: by category, by region, by time and so on. **List them along each and take the union**, which is more complete than one dimension alone, since any single dimension misses what it does not index. Deduplicate the union by a stable identifier, not by content (see "Your own name matching"). For what the counts `|A∪B|` and `|A∩B|` can and cannot show, see "Entity resolution in third-party datasets, and the denominator of recall" in §2.

Two supporting habits:

- **Build the parsing scaffold once** (`fetch`, streaming reads, columns by name, self-check) instead of rewriting it for each source. Every rewrite drops something.
- **Derive the skeleton of the deliverable from the register** (the table of data sources, the evidence table, the navigation) instead of editing it by hand each round. The hand-edited copy always ends up out of date.

## 4. Record what yielded nothing, too

Keep four kinds apart:

- **No match within the stated search boundary.** Record the register or database, the aliases used, the time window, whether you paged and whether there was a result cap. It supports "no match within the boundary", not proof of absence.
- **Retrieved but not enough to close**: only a title and abstract, redacted text, too few fields, conflicting versions, or authenticity that cannot be checked.
- **Blocked**: needs a key or account, interface taken down, stopped by anti-bot protection. Record what you tried and the next step to get through.
- **Not tried.**

Writing only "no result" disguises the last three as the first. None of the four is a judgment that something is closed. Use the coverage matrix in `SKILL.md` to decide which claim still lacks what.

Keep one line per channel you walked: the institution or database, the aliases, the time window, whether you paged or hit a cap, and the result: what it yielded, or which of the four kinds above. Without it, the next round walks the same path again, and "blocked" gets misread as "we checked and there is none".

## 5. Multi-round program mode and closeout in detail

### Set up quality first, and reconcile at the start of a round

The principle of this section is to **put the quality controls in place before the work that needs them**. The charter, the estimand and the definitions come before fetching. That is the default order; reordering still follows the exceptions and the recording duty of the baseline order in §3, so a source with limited access time may be fetched before its definitions are fixed, but they must be frozen before any load-bearing conclusion. The rendering pipeline starts with the first chart, and the register of copies starts with the second copy. A writing standard before the first draft, and separate reader and working versions when the conditions apply and the owner agrees, also come early; `tighten-doc` owns the conditions, timing and authorization for those two, and this is only a pointer.

- **State note: a single writer, and recovery from concurrent or half-finished work.**
  - If there is no note, create one this round. If there is one, reconcile with it before you fix the scope of the round, so that "今天目标完成了么" ("did we reach today's goal?") can be answered at once. **If you find several state notes, or notes that disagree, reconcile them into one before you start.** Never pick one and carry on.
  - The note assumes a **single writer**: only one session advances the program at a time. When you start, write "round N started" and the copies you plan to change. That is itself a write, so it also updates the round of the last update. Before every later write, check that this value is still the one you wrote last. If it is not, someone else has written: stop and reconcile. Working in parallel needs an explicit split and isolation, which belongs to the skills for concurrent execution.
  - **If a restarted session finds a start record while covered-through has not advanced, the last round stopped halfway.** First confirm that the original session has really ended. If you cannot confirm it, ask the user; you must not simply take over. Then take stock of the half-finished copies and continue. Never treat them as stable output.
  - The program-state note, the register of copies and the zero-loss checklist are **working records**. Keep them with the working version or in an access-controlled workspace, never in the directory published to readers. Exclude them before you publish or share a whole directory.
- **Version every change of definition.** Checking whether this round's estimand and definitions match earlier rounds does not end with a note that they changed. Record the old and the new definition side by side, list the conclusions, coverage matrix rows and derived products that are affected, and reopen or explicitly seal each one. Record covered-through separately for each branch of the definitions; one global mark must not span two definitions. Numbers under different definitions must not enter the same conclusion, and a footnote does not fix that (see "Comparability across periods, and changes of coding").
- **`grounded@round-N`: recency and downgrades.** **What you inherit is the original claim in its original words, with its definitions.** Any rewording, aggregation, extrapolation or change of definition makes a new claim. Under the hard rules it must be grounded again this round and must not hang on the old evidence row.
  - **Grounded then is not necessarily grounded now**, because the source may have changed. Before a load-bearing use of a time-sensitive claim (one whose recency class was marked in the coverage preflight), recheck it or fetch it again as its recency requires. Mark an inherited row that was not rechecked "retrieved in round N, current version not checked".
  - If a row of an earlier evidence table lacks the link or the excerpt, or its source can no longer be reached and the conclusion is load-bearing, downgrade it under the existing rules or fetch it again this round.
- **Register of copies: what to check, and how to retire a copy.** Once the register exists, any round that changes an active copy ends with one mechanical consistency check across the copies. A script or a line-by-line checklist will do, as long as it gives a clear verdict. First test the checker itself, as "Your checker can lie to you" requires.
  - **Check structure and entities.** For each load-bearing field, compare the value, unit, definition and qualifier **and what it belongs to**: which value sits on which entity, series or row. If all values are present but attached to the wrong things, the check fails. If one field conflicts between copies, the check fails. Also check the identity and freshness of the input.
  - **Do not key the check to file names or a list of title words, and do not settle for "the entity is present".** After a copy is renamed, a check keyed to words either fails wrongly (false red) or, when the checker still reads a stale file or skips by name, passes silently (false green). The second is more dangerous.
  - **Retiring a copy ends the duty to keep it in sync, but retiring is an action, not a statement.** Mark the copy as old and read-only, or redirect it (`superseded` must record a pointer to its successor), and only then change its status. **A copy that has been exposed must not be marked `ephemeral` to escape synchronization. It counts as exposed once a share link was generated, it was sent to someone, or it was put in a shared location, whether or not anyone looked at it.**
  - Retire a copy with collaborative comments without deleting it (the comment-safety rule belongs to `tighten-doc`). Deleting it needs the user's explicit authorization. An old copy that is still in circulation is not retired just because nobody wants to sync it.
  - A deliverable with a single copy has none of these duties.
- **Exposure, the provisional channel, and closing an internal round.**
  - **Formal circulation, or use for a decision**: close the exposed part with the full set of tables in "Closeout".
  - **When the owner asks for or agrees to an early look**, open numbers go through the provisional channel, which does not require the full set of tables. Only named recipients may receive them, **and access to the copy must be limited to the same people** (a cloud document that inherits organization-wide visibility is not limited to named people: narrow its permissions or use another copy first). Mark it prominently "open: do not decide on this or forward it", attach the current state of the evidence, and record the exposure in the state note. Complete the delivery closeout before you widen access. If it has been forwarded, cited in a decision or reached a wider audience, complete the delivery closeout before you go on. The provisional channel is not a way to excuse yourself from the closeout.
  - **A purely internal round** (fetching, repairing the pipeline): update at least the program-state note, the affected rows of the coverage matrix and the standing section on negative results. That section accumulates across rounds what is not in the corpus, what has no reliable source and which channels yielded nothing, so that nobody digs there again (see §4). Leave a cell whose fetch failed empty or record its status; never fill it with an estimate.

### Closeout: your own process, and the form of the presentation

- The tables in "Closeout" (coverage matrix, evidence table, estimand, channel record, self-review) are what a reader needs to judge credibility. **What the researcher got wrong, how it was found and how to avoid it next time are not.** Readers want conclusions, sources, definitions and limits, not a lab notebook. Multi-round research breaks this most easily: every round appends its corrections to the same document, and the account of the process keeps growing. There are two right places. **Rewrite the corrected conclusion in the text itself**, together with its definitions and limits, and **extract transferable method lessons into a skill**. Neither means adding a log of rounds at the end.
- When the **form** of a conclusion claims too much (a many-to-many relation drawn as one-to-one, an inference laid out as a conclusion, a lower bound written as a count), you **must change the structure**: split it, change the table header, tone down the wording or withdraw the whole passage. You **must not** just add "this is an interpretation, not verification" beside it and consider it handled, because readers still read the structure. The test: **delete the disclaimer and ask what is still being claimed.** If that still goes beyond the evidence, change it. A disclaimer works only where the structure is right and the evidence is thin.
