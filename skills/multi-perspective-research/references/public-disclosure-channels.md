# Researching an organization: where to look, and three data traps

This page supports the coverage preflight and the hard rules in `SKILL.md`.

**It covers only one kind of research, that on a specific organization. It does not mark the limits of `multi-perspective-research`.** Research on a topic, policy, technology, market or anything else must list its source classes from its own load-bearing claims and must not copy the list below.

**This page defines no statuses, defines no closing condition and never decides that a search is exhaustive.** Closing and downgrading belong entirely to the coverage matrix in `SKILL.md`, which asks which load-bearing claim needs which class of evidence. This page gives only two things: a starting list of disclosure channels, **so that no class goes unconsidered**, and three **data-handling traps seen in real work**.

The limit is deliberate. Any second set of status words or closing rules here would conflict with the coverage matrix, and would offer the excuse that "the table is full, so we are done".

## 1. Starting list of channels

When the object of research is a specific organization, the four evidence classes (user leads, first-hand or official, independent external, counterexamples) ask what kind of evidence you have. They do not ask which channels you tried. Reading only the official site and the annual report **can legitimately close the "first-hand or official" cell**, while several channel classes that hold far more information never come to mind.

How this fails: over several rounds the researcher declares that the public channels are mined out, and each time someone pushes back, the next hit comes from a **channel class nobody had thought of**, not from one more source in a known class. The cause is not a lack of effort. Nobody had ever gone through the classes themselves.

**This is a starting list, not the full set.** It was drawn from common for-profit organizations in common jurisdictions. Whether other classes exist depends on the type of object and the jurisdictions involved: public procurement and subsidy disclosures, lobbying and political donation disclosures, tax filings of non-profits, industry licenses and inspection records, collective bargaining and union filings, freedom-of-information requests, certification and audit reports, investigative journalism and so on. **Walking all 10 classes does not amount to any final judgment.**

| # | Channel class | Typical content | What to judge |
|---|---|---|---|
| 1 | **The organization about itself** | Official site, annual report, board materials, careers site, engineering blog, official talks | The easiest to get and the easiest to stop at. Careers sites and official talks often carry first-hand signals about the organization's structure |
| 2 | **Statutory securities and investor disclosures** | Annual report, shareholder meeting materials, statutory filings on executives, interfaces to structured financial tags | Once you have checked the tag definitions and the filing basis, a structured interface suits comparison across years and entities better than PDFs |
| 3 | **Mandatory disclosure regimes** | Notices of mass layoffs above a threshold, workforce composition reports, pay gap reports, environment and safety reports | **The class most often missed.** Being a legal duty, it is strong in both coverage and comparability. Some organizations publish part of it voluntarily on their own site |
| 4 | **Labor and immigration regulatory data** | Work authorization filings, job level and pay reports, yearly approval counts | Often has case-level detail. Covers only the people subject to that regime |
| 5 | **Statutory registers in other or multiple jurisdictions** | Statutory accounts in each jurisdiction's company register. **Some** jurisdictions require entities above a size threshold to disclose the average number of employees and a breakdown of staff costs | When it hits, one of the few ways to get the headcount and cost structure of a single legal entity. Duties, thresholds, availability and fees differ enormously between jurisdictions |
| 6 | **Intellectual property and technical output** | Patents, papers, standards proposals | Some interfaces need a key or registration. Good entity resolution is a precondition (see trap 3) |
| 7 | **Archives and historical snapshots** | Web archives | Only for material that is **officially taken down, replaced, or needed in a historical version**. If a source still serves the file and only refuses automated access, you **must not switch to an archive to get around that**; it counts as bypassing an access restriction (see `public-data-acquisition.md` §1.2 and §1.4) |
| 8 | **Open data portals** | Dataset interfaces of governments at every level | Often have query interfaces that need no key. Searching the catalog is more efficient than guessing URLs one by one |
| 9 | **Judicial and regulatory action** | Court files, penalty decisions, regulatory inquiries | A low hit rate, but a single item can carry a lot of information. Usually needs the exact case number |
| 10 | **Third-party aggregators and communities** | Commercial databases, review sites and community platforms | Grade them by provenance, transparency of method, coverage and bias, and whether the figures can be recomputed. Do not cap them all just for being third parties |

**One document counts as one source of evidence.** The same annual report can be cited under both "the organization about itself" and "statutory securities disclosures", and retrieving it from an archive adds no source either. Record the underlying artifact, its publisher and how you got it, so that one document does not produce four hits across the channel classes and create an illusion of breadth and independence.

**First say who the target is.** Is it a single legal entity, the consolidated group, a brand or business unit, or a network? What is the basis, and what is the as-of date? If the basis is weak, call it only a "bounded working definition", and keep headcounts and ratios out of load-bearing conclusions. If you blend a brand, its parent group, a single legal entity and historical sub-organizations into "this organization", every later table may be correct in form while the estimand was swapped from the start.

**Write facts, not "exhausted".** Do not call a set of channels "exhausted", "mined out" or "with nothing more to find", and do not write "we checked and there is none". The last one reads like proof of absence, but all it can support is **"no match within the stated search boundary"**. Go item by item instead: which classes you walked; the search boundary of each (register or database, aliases used, time window, whether you paged and whether there was a result cap); which you did not try; and which you could not get through, and why. The difference can be tested: the first wording cannot be falsified, and the second can be checked line by line.

**Finishing the list does not mean there is nothing left to find: apply the classes you have already walked again along five dimensions.** The list above answers which classes exist. This table answers how to keep producing candidates once the classes are done. In practice, nearly every gain came from **changing one dimension within a known class**, not from inventing an 11th class:

| Dimension | How to change it | Why it adds something |
|---|---|---|
| **Jurisdiction** | The same kind of disclosure duty in another country, state or province | Duties, thresholds and registers differ by jurisdiction. This matters most for class 5, one of the few ways to get figures **for a single legal entity** when it hits |
| **Regime** | One subject is often covered by several independent statutory reports | Mass layoff notices, workforce composition reports and pay gap reports are separate regimes with different definitions and thresholds. None can stand in for another |
| **Format** | The same document in a form that is easier for a machine to read | Structured interface > PDF with a text layer > image-only PDF. **Running your own OCR on an image-only PDF is still legitimate retrieval** and has nothing to do with bypassing access restrictions (for those, see `public-data-acquisition.md` §1.2) |
| **Entity key** | The same organization has different keys in different datasets | Company registration number, employer name, patent assignee, academic institution identifier, hiring entity. A new key means a new dataset, but you must redo entity resolution after the change (see trap 3) |
| **Aggregation level** | If the parent is not available, get the sub-entities separately and reconcile, or the other way round | Threshold-based disclosure often applies only to sub-entities. When the direction of aggregation changes, redo the reconciliation and the bounds check (see trap 1) |

Two constraints apply. **Every changed dimension is a new search boundary**: record each one as the previous paragraphs require, and never merge them into "the search was extended". New sources found this way **must also pass the three traps in §2**; being "supplementary" does not lower the standard.

**Start this rotation at the moment you think there is nothing left to find, not after someone pushes back.** The failure at the start of this section, where each push after a "mined out" declaration hit an unconsidered class, also shows that the method works and only fails to start by itself. Treat "I think we have mined it out" as the trigger for this rotation, not as a conclusion.

## 2. Three data traps

What the three have in common: the error remains **even when every condition for `grounded` is met** (source link, excerpt actually retrieved, a call that can be found in the session). It happens in **what you do with the data after you have it**.

### Trap 1: taking reconciliation for verification

A row in a statutory report often contains both the components and the row total. Add up every number in the row and you get twice the value.

**How this fails:** the components and the row totals of a report were summed together, and the resulting "employees in country X" exceeded the organization's **global headcount**. The reverse has happened too: a number of unclear origin was discarded as "parsing noise", when it was in fact the total of several sub-items.

**Reconciliation proves only that you did not misread the table. It is not independent verification.** Components and totals often come from the same definition and the same program, so they are bound to agree. Reconciliation is also possible only against a control total with **the same estimand, scope, period and unit as the derived value, and with categories that are mutually exclusive and additive**. Using a "total" that fails these conditions forces you to add up categories that overlap, or makes you wrongly reject a legitimate derived value.

After the figures reconcile, still check separately: the unit, the period, the legal and geographic scope, duplicate unique keys, and whether a missing partition is a true zero or was not reported.

When they do not reconcile, first look at parsing, units, rounding and versions. **A parsing fix that the source's format or schema supports is legitimate** (negative numbers in parentheses, thousands separators, units in footnotes); keep the difference before and after, and the basis. What is forbidden is **tuning parameters again and again to reach a target number**. If you still cannot explain the difference, report the conflict as it is and do not let the figure enter a conclusion as a definite value.

### Trap 2: taking periods that cannot be compared for broken data

**How this fails:** filing periods of different kinds were added and compared directly, and the conclusion was that "this field is reported inconsistently and is unusable". The data was cleanly periodic; it only needed like periods compared with like.

**The same form does not make figures comparable.** If a merger or reorganization changed which legal entities are included, comparing a fiscal quarter with the same fiscal quarter still gives a false trend. At the very least, look at the period, the field definition, the unit, the currency and price basis, the geographic and legal scope, the coverage threshold, the revision and the method of measurement.

If there is an official bridge or mapping table, **assess** whether it can be used: whether its coverage is complete, whether it is many-to-many, whether the error can be quantified, and whether it was designed for a regulatory transition rather than for this analysis. You must not ignore it without a reason, but declining to harmonize after the assessment is a legitimate conclusion.

When one field collapses to near zero and another jumps in the same period, **raise a change of coding as a hypothesis to test**. Merging the two into one semantic bucket, however, needs a basis in field definitions, filing instructions, change records or a formal mapping. **That "the sum of the two columns is constant across periods" is only a signal, not a basis**: two columns with different meanings can easily rise and fall while their sum happens to stay stable. Without a semantic basis, report them side by side.

When periods differ in length, choose by the meaning of the measure: the value for the same period, a rate per unit of exposure, an annualized value or a share. "Switch to shares" is not always right. With a stock as the denominator, a strongly seasonal flow, or a numerator and denominator that cover different periods, shares are no more comparable.

A fix to a definition must become **something the later steps reuse**. A conversion, query or versioned mapping that can be recomputed within this analysis is enough; you do not have to change shared rules. If it exists only as a footnote in the deliverable, the second half of the same research will make the mistake again.

### Trap 3: trusting the dataset's own entity resolution

Aggregated datasets merge organizations with similar names, or people who share a name, into one entity entry. Filtering by the entity ID then brings in a whole batch of unrelated records at once.

**How this fails:** an academic database's entry for an organization carried literature from fields that had nothing to do with its business. An author entry carried over a thousand institutions and several thousand papers, because people with the same name had been merged.

- Before you filter by entity ID, sample the raw fields and check them (the original signature string, the original institution name). **Fix the sampling frame, the selection method and the acceptance condition before you see the results**; otherwise even "sample size 1" complies in form. A convenience sample can only find errors. It cannot authorize an aggregate over the population.
- Check both directions, **merge** (different objects combined into one) and **split** (one object broken into several), with aliases and the history of the organization.
- **Reporting only precision is the most common false assurance.** Pick a few records that are obviously right and you get 100% precision, while the target may be split across several IDs, former names or sub-organizations. Recall is then only half: the sample is all correct and the total is systematically too low.
- **The denominator of recall is hard to get.** Sampling only the records that an ID already returned cannot show those it did not return. The union of two "independent" paths gives only the **number of unique objects observed**, which is a lower bound on the size of the population, not on recall. Recall is a ratio, and with an unknown denominator it can be arbitrarily close to 0. The two paths may also share an upstream index, or the same bias in language, time, region or inclusion. Without a candidate set whose completeness has a basis, or a validated gold set, record "recall unknown". **There is then no lower bound on recall that you can report, and you must not publish the population size or ratios either.**
- Recomputing along a second path that reads the same preprocessed result is only a **consistency check**. It cannot find an error the two share upstream.
- When entity resolution is unreliable, you must not use the data to estimate ratios of the original population. A subset that a person has confirmed record by record can still support a narrow conclusion **after you redefine the estimand and state the selection bias**, but say clearly that it no longer estimates the original population.

## 3. When a channel yields nothing, record why

Say which kind it was: **no match within the stated search boundary**; **retrieved but not enough to close** (only a title and abstract, redacted text, too few fields, conflicting versions, authenticity that cannot be checked); **blocked** (needs a key or account, interface taken down, stopped by anti-bot protection); or **not tried**. Writing only "no result" disguises the last three as the first. None of the four is a judgment that something is closed. Use the coverage matrix in `SKILL.md` to decide which claim still lacks what.

**The reverse also holds: before you list a channel as "the best value for the next round", take a small, cheap sample to see what it really yields.** The value of an entry point is set by **what it actually gives you**, not by its legal force, its authority or whether you can reach it. "There is a mandatory disclosure duty" and "the link opens" are not evidence of yield. The test is whether you can name one item **already retrieved from that channel and of the same class as this round's load-bearing claim**. If you cannot, sample a few documents and read them before you decide to spend a round on it. This prevents recommending the same authoritative but empty entry point two rounds in a row and finding out only after walking it.
