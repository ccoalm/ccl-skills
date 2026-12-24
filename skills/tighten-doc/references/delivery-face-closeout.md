# Closing out delivery surfaces: publishing / retiring / faithful exports

This page expands the "Delivery surfaces" rule in `SKILL.md` and item 7 of the closeout checklist. Two rules in `closeout-reread.md` cover the inside of a document: the zero-loss check for final revisions guards against loss, and the separation of reader's and working editions decides which copy is authoritative. This page covers only the surfaces **outside** it: remote copies (Feishu / wiki pages), attachments (pdf / large images), exports (png / jpg), and earlier generations that were produced under the same name.

Decide the state of each surface. Until you have, do not report "updated" or "synced".

## ① Publishing: read it back; a local action proves nothing

Has this round's change reached **every** surface?

- **A successful upload or push command does not mean that the copy has changed.** A timeout that left it half done, a refused permission, an overwrite of the wrong page or a cache that still serves the old version all look published locally while the remote is old. Read back **the remote copy**. It counts as published only when you find an identifiable marker of this round there (a new paragraph / version number / revision time).
- **If the surface has a machine validator, run it** on the remote content you read back (the platform's script for checking content structure, a lint for exports and so on). If it fails, rework before you publish; "the link has been sent" is not a finished delivery. **A green validator is only a proxy for readability, not a replacement**: the deliverable is written for people, so the human read of the closeout still runs. This applies to every surface, whether collaborative doc, wiki or export, not to one platform. A surface without a validator is not exempt from reading back or from the human read.
- **"Not published" can only be an authorized exclusion**, a decision such as "the working edition does not go out".
- **A failed push is blocked, not "not published".** Permission refused, remote unreachable, tool unavailable: record all of these as blocked, with the remedy tried, the remaining risk and the next action to unblock it. **While any surface is blocked, do not report "updated" or "synced"**; report only "N surfaces published + list still to publish".
- Ticking off a blocked surface as "not published + reason" is the main way around this rule, and exactly the failure it is meant to prevent.

## ①b Location: is it in the right place? Check before and after

Section ① checks whether the copy changed. This one checks whether it is in the right place: a document under the wrong directory, space or parent is a wrong delivery, however well its content marker matches. It applies to any surface with nested containers (a knowledge base, a wiki, a folder tree, a document set), on any platform.

### Choosing the place

- **You must read the target structure live before placing anything.** Go by the directory tree or container levels as read this time, not by a structure in skill text, memory or an old snapshot, because structures change. Do not guess the parent from the title of a link either, because titles mislead.
- **Choose the most specific stable container.** Only the deepest directory, or the clearly dedicated container, that can hold content of this kind for the long term is a valid parent. **A similar title alone is no basis for a parent-child relation**: never hang a new document under an existing one just because their titles are close. On surfaces where a page is itself a container, a page may be the parent if reading the structure live confirms that it really is the stable container for this kind of content.

### Reading the location back

After creating or moving, read back the node's parent, space and full path. It is in the right place only if they match what was expected. How much that proves depends on where the expectation comes from:

- **The delivery task or requirement record states the location.** That record is the expectation. It is independent of whoever publishes, so the readback can prove that the document is in the right place.
- **No record states it.** The expectation is only the place you chose by the criteria above. The readback proves that **the execution did not go astray** (it landed where you decided), not that you chose correctly. What supports the choice is those criteria, plus the boundary and owner checks below.
  - In this case report the state honestly: the "published" mark must carry the full path and the note **"location self-assessed, not independently reviewed"**. Never report a check of the execution as "location verified". The note goes to the reader and the owner with the delivery message, so that the review channel is part of the report and not an optional follow-up.
  - The full path in the delivery message is what lets the reader and the owner review your choice. If they find that it is in the wrong place, record it as blocked, fix it and publish again.

Give the full path in the delivery message, not only the link. A wrong location is the one failure that a content marker cannot show. But disclose the path only **as far as that reader can already see the structure**: if the name of a level is itself restricted and the reader may not see it, leave that segment out of the message to them. The **full path must still stay in the verification record and go to the owner and readers who have rights to the structure**. The omission applies only to the message for a reader without those rights; no one entitled to review may be left without the full path. Disclosing a path must not become a new leak of the structure.

### The access boundary: the right place can still leak

A container passes its access boundary on to its content. Moving into a more open space spreads the content silently; moving into a more closed one hides it from people who should see it.

**1. Before placing, write down the expected audience / access boundary and the expected owner.**

- Take both from an **existing record**: the delivery task, the requirement, the classification of the content. The record must be **independent of this choice of location and of the person publishing**: only one produced or confirmed by the owner or process of that task, requirement or classification counts. A record you drafted yourself, or wrote for this publication, is no baseline and counts as no existing basis.
- The **target container's own owner and boundary records are not a source of the expectation**. You picked the container, so comparing it with itself always matches.
- An authorized body that the expected owner belongs to may stand in for the owner, but the membership or authorization must itself be stated in an independent record or a record on the authority's side. Never decide yourself that some body is authorized by the expected owner. If you cannot establish it, treat the owner as unexpected / cannot be verified.

**2. If there is no existing basis, do not draft a baseline of your own.** There are two ways on. Neither lets you set an outward baseline yourself, so nobody can write the expectation wide, or name themselves owner, and then claim a match.

- **Ask the authority for a ruling** whose record states both the access boundary and the expected owner of this surface. The boundary half belongs to the authority for the boundary. The owner half must be made or confirmed by **the party that governs content ownership**: whoever has the right to decide who is in charge of this content, on the side of the task, requirement or classification system.
  - **Whoever currently controls the target container does not get that right by controlling it.** A record they sign that names themselves as expected owner is self-certification, not a baseline.
  - An authority for the boundary who also governs content ownership may rule on both. An owner named by one who does not is no baseline; treat it as a missing owner.
  - A ruling that lacks either half is no baseline. Record the surface as blocked until there is a ruling.
- **Hold it in a private / working container**, but only one whose effective boundary you have **read back and confirmed to be reachable by you alone**. Do not call a container private by its name or your impression: colleagues can often reach working containers, or they inherit wider permissions. If you cannot read the boundary, if it includes others or if you cannot verify it, this way is closed; go back to asking the authority.
  - Once confirmed, there is no new exposure. The expected audience and the expected owner of this holding place are both you; if the owner you read back afterwards is someone else, that is a mismatch and goes to pending security disposition as described in step 6.
  - **This is holding, not delivery.** The original obligation is not met, and the surface you were to deliver to stays blocked (next step = obtain a baseline from the authority and publish again). Never count "put into a private container" as having published that surface.
  - It **does not authorize making any copy**. It covers only a working copy that you **may already hold** under the content's own rules, such as a draft you wrote. If holding or copying the content is restricted (classification, special storage and so on), this way is closed and only the authority remains.

**3. Then read the target container's effective access boundary and its controller (owner) before you place anything.**

- **Do not place the content** if the boundary is wider than the expected audience; if the container's owner is an unexpected party (placing it hands that party control and the right to grant access, and finding out afterwards is too late); or if you **cannot read or verify** either and so cannot rule these out. Choose a compliant container, or stop and hand over the question in step 4.
- **If you know that the boundary is narrower than expected**, so that people who should see it cannot, do not place it either. That is a delivery defect you already know about: fix the boundary or change the container first. Record it as blocked (publish after the fix). Do not "put it in first and fix it later".

**4. Hand each question to the authority it belongs to.**

- **May it be published with a wider boundary?** Widening the audience is a decision about the access boundary and belongs to **the authority for that boundary**: the security / content owner, the same people who decide on containment when a boundary is found too wide after placement. The document's expected owner may decide only if they are also that authority. If you are not sure that they are, hand over that question too.
- **Who owns this container, and may this content be placed under that party's control?** For an owner that is unexpected or cannot be verified, the party that governs content ownership decides (as defined in step 2, with the same exclusion). The authority for the boundary may decide this only if they also govern content ownership.
- If both apply, both must be closed before you may go on.
- Until there is a ruling, record the surface as blocked (next step = the ruling). **This "blocked" is only for a surface where nothing has been placed yet**: nothing placed means no exposure and no security incident, only an ordinary obstacle. Once content has been placed or published and the boundary turns out to be wider than expected, it is exposed and can only be pending security disposition. **Never record an exposed surface as blocked because the same authority rules on both**; the two states exclude each other and differ in what is done and when they are closed.

**5. Only the authority's own record counts.**

- **The identity of the authority must be anchored independently too.** Who is the authority for this boundary, and who governs content ownership, follows from the **existing roster or governance records** of the surface or organization (admin settings of the space or platform, governance records of the task system and so on). Never name the authority yourself: picking a cooperative party as "the authority" is the same thing as drafting your own baseline. If the records do not show who it is, treat the **authority's identity as impossible to verify**: ask through the existing escalation channel of the surface or organization, and keep the surface blocked until it is clear.
- The ruling belongs to that authority. Never accept it on their behalf, relay it or record an authorization yourself. Only a ruling you can **read back from the authority's side** counts. (This path once let a publisher proceed on an authorization record. It was removed because the publisher could write that record, the same flaw as the three conditions for deletion that were also removed.)
- **The recorded audience / boundary and the expected owner are then updated together from the ruling.** Both halves form the new baseline, later readbacks are compared with it, and a scope or owner that has been ruled on is not judged an exposure or mismatch again.

**6. After placing, read it back again.** Content is exposed the moment it enters a wider container; reading back can only discover that, not undo it. After you create or move something, read back the **effective audience, permissions and owner** along with the location. The placement itself may change inheritance and settings, so a check before it does not exempt you. Then sort the result, **security first**:

- **Pending security disposition**: the boundary is wider than expected (the content is already exposed to unexpected readers); you cannot verify it and so cannot rule out that it is wider; the owner is an unexpected party; or you cannot read or verify the owner and so cannot rule that out. (When unsure, treat it as triggered, as in the closeout.) An owner brings control and the right to grant access. Whether that party may keep it is decided by the owner who closes the case; never certify an exemption yourself. (There was once an exception for an owner who was "authorized and provably does not widen the boundary"; it was removed because it could be self-certified, like the three conditions for deletion.)
  - Hand over the containment and the closing by the same types: exposure and boundary go to the security / content owner (the authority for the boundary); an owner who does not match or cannot be verified goes to the party that governs content ownership (as defined in step 2, with the same exclusion). Whoever closes the case must actually hold that right. Do not merge it into the ordinary list still to publish.
- **Blocked (fix and publish again)**: you know that the boundary is narrower than expected and the owner and all other security checks are as expected, which is a delivery defect that can be fixed; or the boundary and the owner are as expected and only another check failed, such as the path.
- If any reason for pending security disposition applies to a surface, that state absorbs the rest. For example, a narrower boundary with an owner who is unexpected or cannot be verified is pending security disposition. Never use blocked to get around the handover.

None of these states may be reported as synced. This section only checks and changes nothing: moving structure and changing permissions each need their own authorization, and checking a location is neither.

## ② Make the current version recognizable, and retire old ones

When several generations exist, a reader must be able to tell which one to read without asking the author.

- Give the current version a **stable entry point**: a fixed file name / link / pin.
- Retire old versions only in **two reversible ways**: archive them in a clearly named history directory, or mark them in place as "expired → see the new version". Where comments must stay safe or records must be kept, use a versioned replacement as the rule on not appending to final versions allows.
- **This rule does not authorize deletion.** Retiring is meant to stop readers from reading the wrong version, and the two reversible ways achieve that completely. Deleting adds only an irreversible risk. If something really has to be deleted, that goes through the content owner's own process for authorizing deletion. It is not an option on this checklist, and nobody should do it in passing because something "has been retired".
  - History: this rule once allowed deletion. Two rounds of adversarial review each exposed a path to data loss (deletion was listed as an equal option; the three conditions "owner / not the only copy / recoverable" could be self-certified by writing three sentences), so the option was removed.

### When deletion is required: hand it over, do not decide it here

If an old version contains credentials or keys, personal information under a deletion request, or operating instructions already judged incorrect and harmful, archiving it or marking it as expired **does not deal with it**: old links, search, caches and the archive directory still reach it.

But dealing with it **does not belong to this skill**. How much has to go before it counts as clean; what to do about caches, indexes, CDNs, backups and other people's copies; whether comments are to be preserved or destroyed; whether a duty to retain or a demand to delete comes first: all of this belongs to the security / legal / content owner. **Deciding it here would be one more conclusion you certify yourself**, the same flaw as in the three conditions for deletion that were removed.

**Stop and hand it over:**

- Mark the surface separately as `pending security disposition`. **List it apart from blocked and do not merge it into the summary of what is still to publish.** What has to be done and when it is closed both differ, and mixing them hides a security item among ordinary to-dos.
- State the rule or owner decision that triggered it, with its **source and the person responsible**, and give it to that owner to close.
- Until the owner has closed it, the surface does not pass item 7 and must not be reported as synced.
- If dealing with it takes longer than this delivery, that owner may authorize **closing this document delivery on its own**, but the surface stays open. **Never reclassify it as ordinary "still to publish" because you want to finish**; this keeps a deadlock from tempting anyone into a wrong classification.

## ③ Expand everything before a static export

When an interactive source (collapsible nodes, hover labels, scroll areas, paginated tables) is exported to a static image / pdf, the information in its interactive states is cut off silently.

- **Expand** all of these states before you export.
- Afterwards, **count the load-bearing entities against the interactive source**. If any are missing, export again or publish in an interactive form instead.
- **The oracle here is not that of the zero-loss check.** That check compares the output before and after a regeneration (one path, two outputs) and cannot see what is lost once, on the way from interactive to static.

## How to work through item 7 of the closeout

Go through it as an enumeration, not as one ✓:

1. First list **all** surfaces of this deliverable: remote copies, each attachment, each export, earlier generations. A checklist without the list of surfaces has not been run.
2. Then mark each surface with **one of four states. They are mutually exclusive, cover every case and are never combined**:
   - **Published**, with the marker you read back (a new paragraph / version number / revision time); "uploaded" or "command succeeded" alone does not count. **If this round created or moved the surface or changed its location, the location readback and the boundary and owner readbacks in ①b must also have run and matched the expectation.** A surface without these checks must not be marked published: skipping a check triggers none of the states above, and that is the way around this rule that has to stay closed.
   - **Not published by authorization**, with the reason **and the source of the authorization**: who authorized it, on which record or decision that can be read back. As with every other ruling, what counts is a record you can read back from the side that authorized it; a reason you wrote yourself is no authorization. A surface without such a record is not in this state: mark it blocked or sort it as its actual state requires. **Whether the authorizing party has the right to decide this exclusion is checked by the same rule for anchoring the authority's identity as in ①b**: an existing roster or governance record must show that they may decide to exclude this content from delivery. If it does not, there is no authorization that can be read back, and a party without that right who helpfully writes a record is not an authorizing party.
   - **Blocked**, with the remedy tried and the next step. Publishing or placing is held up or waits for a fix: permissions, network, tools, or a check in ①b that found a wrong location, a wrong path or too narrow a boundary to be corrected before publishing again.
   - **Pending security disposition**: a deletion requirement applies to the surface, **or the location check found that its effective visibility is wider than expected, that a wider one cannot be ruled out, that its owner is unexpected, or that the owner cannot be verified and an unexpected one cannot be ruled out (see ①b)**. For the triggers see item 4. It **replaces** the other three states and is not added to them: such a surface is no longer marked published, not published by authorization or blocked. List it separately, not in the summary of blocked surfaces or of those still to publish.
3. If several generations exist, also mark the entry point of the current version and how the old ones were retired (only one of the two: archived, or marked as expired in place).
4. `Pending security disposition` is triggered by **an objective finding or the decision of an owner with that authority, not by free judgment**:
   - credentials or keys, personal information under a deletion request, or operating instructions already judged incorrect and harmful are found on the surface;
   - the content / security / legal owner has decided on deletion;
   - **the location check in ①b confirms that the effective visibility is wider than expected (already exposed), cannot be verified so that a wider one cannot be ruled out, or shows an owner who is unexpected or cannot be verified.** This trigger leads to containment (the owner decides whether to narrow permissions, move it back, notify people and so on), which differs from cleaning up by deletion, but **the matching authority** closes it too: exposure and boundary go to the security / content owner; for an owner who does not match or cannot be verified, whoever closes it must actually govern content ownership, not merely control the target container.

   When triggered, hand it over as described under "When deletion is required" (exposure goes to containment). Neither deciding the scope nor carrying it out belongs to this skill. **If you are not sure that it is triggered, treat it as triggered and ask the owner**: a needless handover costs one question, a missed one leaves leaked content within reach.
5. If there is an export from an interactive source, also mark that it was expanded completely, exported again and counted against the source.

While any surface is blocked or `pending security disposition`, do not report "optimized" or "synced".

**If any surface is marked "location self-assessed, not independently reviewed", the word "synced" must not appear in the closing report.** Report "N surfaces published, M of them with a self-assessed location awaiting review". Whether the location is right has not been decided, and any form of "synced" would report an open question as settled.

- The note is **attached to the published state; it is not a fifth state**. The four states and their exclusivity do not change.
- The note stands for an **open review item**. The qualified report must include the list awaiting review: each surface, its full path, who is responsible for the review. The list is part of the closing report, not an optional remark.
- Until the review confirms it, or the mistake is fixed and published again, this surface stays open in the workflow. You may change the report to "synced" only when an owner or maintainer **other than the person who published**, with **the authority to judge where content belongs** in that structure, has confirmed every such surface (or it was corrected and published again) and all are closed. Being able to see the structure does not qualify anyone to review: seeing the levels is not the same as judging where content belongs.
- The confirmation needs the same evidence as any other ruling: **only a confirmation record that can be read back from the side of whoever confirmed counts**. A completion report in which the publisher says "they have confirmed" does not. Even a publisher who is also the authorized owner must not confirm their own choice, because the review has to be independent.
- The note and the list are how the risk of that choice travels with the surface; they are not optional wording. Changing the report to "synced" early reports an unreviewed choice of your own as verified.
