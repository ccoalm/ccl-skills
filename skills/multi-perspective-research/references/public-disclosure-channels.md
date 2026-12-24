# Researching an organization: where to look

This page supports the coverage preflight and the hard rules in `SKILL.md`.

**It covers only one kind of research, that on a specific organization. It does not mark the limits of `multi-perspective-research`.** Research on a topic, policy, technology, market or anything else must list its source classes from its own load-bearing claims and must not copy the list below.

**This page defines no statuses, defines no closing condition and never decides that a search is exhaustive.** Closing and downgrading belong entirely to the coverage matrix in `SKILL.md`, which asks which load-bearing claim needs which class of evidence. This page gives only a starting list of disclosure channels, **so that no class goes unconsidered**.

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
| 5 | **Statutory registers in other or multiple jurisdictions** | Statutory accounts in each jurisdiction's company register. **Some** jurisdictions require entities above a size threshold to disclose the average number of employees and a breakdown of staff costs | When a filing exists, it is one of the few ways to get the headcount and cost structure of a single legal entity. Duties, thresholds, availability and fees differ enormously between jurisdictions |
| 6 | **Intellectual property and technical output** | Patents, papers, standards proposals | Some interfaces need a key or registration. Good entity resolution is a precondition (see §2) |
| 7 | **Archives and historical snapshots** | Web archives | Only for material that is **officially taken down, replaced, or needed in a historical version**. If a source still serves the file and only refuses automated access, you **must not switch to an archive to get around that**; it counts as bypassing an access restriction (see `public-data-acquisition.md` §1.2 and §1.4) |
| 8 | **Open data portals** | Dataset interfaces of governments at every level | Often have query interfaces that need no key. Searching the catalog is more efficient than guessing URLs one by one |
| 9 | **Judicial and regulatory action** | Court files, penalty decisions, regulatory inquiries | A low hit rate, but a single item can carry a lot of information. Usually needs the exact case number |
| 10 | **Third-party aggregators and communities** | Commercial databases, review sites and community platforms | Grade them by provenance, transparency of method, coverage and bias, and whether the figures can be recomputed. Do not cap them all just for being third parties |

**One document counts as one source of evidence.** The same annual report can be cited under both "the organization about itself" and "statutory securities disclosures", and retrieving it from an archive adds no source either. Record the underlying artifact, its publisher and how you got it, so that one document does not produce four hits across the channel classes and create an illusion of breadth and independence.

**First say who the target is**, as step 0 of `SKILL.md` requires. If you blend a brand, its parent group, a single legal entity and historical sub-organizations into "this organization", every later table may be correct in form while the estimand was swapped from the start.

**Write facts, not "exhausted".** Do not call a set of channels "exhausted", "mined out" or "with nothing more to find", and do not write "we checked and there is none". The last one reads like proof of absence, but all it can support is **"no match within the stated search boundary"**. Go item by item instead: which classes you walked; the search boundary of each (register or database, aliases used, time window, whether you paged and whether there was a result cap); which you did not try; and which you could not get through, and why. The difference can be tested: the first wording cannot be falsified, and the second can be checked line by line.

**Finishing the list does not mean there is nothing left to find: apply the classes you have already walked again along five dimensions.** The list above answers which classes exist. This table answers how to keep producing candidates once the classes are done. In practice, nearly every gain came from **changing one dimension within a known class**, not from inventing an 11th class:

| Dimension | How to change it | Why it adds something |
|---|---|---|
| **Jurisdiction** | The same kind of disclosure duty in another country, state or province | Duties, thresholds and registers differ by jurisdiction. This matters most for class 5, one of the few ways to get figures **for a single legal entity** when a filing exists |
| **Regime** | One subject is often covered by several independent statutory reports | Mass layoff notices, workforce composition reports and pay gap reports are separate regimes with different definitions and thresholds. None can stand in for another |
| **Format** | The same document in a form that is easier for a machine to read | Structured interface > PDF with a text layer > image-only PDF. **Running your own OCR on an image-only PDF is still legitimate retrieval** and has nothing to do with bypassing access restrictions (for those, see `public-data-acquisition.md` §1.2) |
| **Entity key** | The same organization has different keys in different datasets | Company registration number, employer name, patent assignee, academic institution identifier, hiring entity. A new key means a new dataset, but you must redo entity resolution after the change (see §2) |
| **Aggregation level** | If the parent is not available, get the sub-entities separately and reconcile, or the other way round | Threshold-based disclosure often applies only to sub-entities. When the direction of aggregation changes, redo the reconciliation and the bounds check (see §2) |

Two constraints apply. **Every changed dimension is a new search boundary**: record each one as the previous paragraphs require, and never merge them into "the search was extended". New sources found this way **must also pass the checks in §2**; being "supplementary" does not lower the standard.

**Start this rotation at the moment you think there is nothing left to find, not after someone pushes back.** The failure at the start of this section, where each push after a "mined out" declaration hit an unconsidered class, also shows that the method works and only fails to start by itself. Treat "I think we have mined it out" as the trigger for this rotation, not as a conclusion.

## 2. After you have the data

A figure can still go wrong after it has been retrieved correctly. Before you use figures from these channels, apply `evidence-controls-and-program-mode.md` §2: reconciliation (a row that contains both components and a total), comparability across periods, and entity resolution (organizations or people with similar names merged into one ID, or one split across several).

## 3. Sample a channel before you recommend it

When a channel yields nothing, record which of the four kinds it was, as `evidence-controls-and-program-mode.md` §4 describes.

**Before you list a channel as "the best value for the next round", take a small, cheap sample to see what it really yields.** The value of an entry point is set by **what it actually gives you**, not by its legal force, its authority or whether you can reach it. "There is a mandatory disclosure duty" and "the link opens" are not evidence of yield. The test is whether you can name one item **already retrieved from that channel and of the same class as this round's load-bearing claim**. If you cannot, sample a few documents and read them before you decide to spend a round on it. This prevents recommending the same authoritative but empty entry point two rounds in a row and finding out only after walking it.
