# Updating and tidying a wiki

To make one page easy to understand, follow the five questions of the entry page. This page covers two other things: bringing new information into an old page, and putting several pages in order.

## Bringing new information into an old page

The common mistake is to add the new content in one place while the conclusion at the top, the risks and the questions and answers stay as they were. The reader sees two statements and does not know which to believe.

1. **Look for the affected places one fact at a time.** For each new fact, search the whole page from the top: the opening conclusion, the table of numbers, causes, work in progress, risks, to-dos, frequent questions, contacts, the date of the last update. One fact often means changes in three or four places.
2. **Change the text in place; do not add an "Updates" section at the end.** Three cases are exceptions; handle them as "Zero-loss check for final revisions" in `closeout-reread.md` says: a page that exists to record history; a document that has been signed off and must keep its original; a place with other people's comments on it that a change would lose.
3. **When an old statement has been overturned, delete or rewrite it.** Keep only what holds now. If the old page told readers to do or avoid something ("do not upgrade yet", "use the old entry for now", "wait for notice") and that has changed, do not just delete the sentence: write what to do now. People who read the old page will go on as before, and a deletion does not tell them. If the new information does not say explicitly that something is allowed now, for example it only says that a problem was fixed, keep the old restriction.
4. **Where there is no new number, keep the old value and say when it was measured.** Never cover an old value with "to be measured". An old value that was withdrawn or proved wrong falls under item 3 and does not stay. Write "to be measured" for something never measured, and "measured, result not received yet" when it was measured but the result has not come in.
5. **Take finished work off the to-do list, but keep the facts readers still need in the text**: for example how it works, when it went live and who is responsible, as far as the material says. If only part is done, write how much is done and how much is left, and where it is stuck if it is. You may merge or drop routine items that no longer matter once done; tell the user.
6. **For something that takes effect later, write both the old and the new, and state the date of the change.**
7. **Check the conclusion again; do not just swap the numbers.** Once the main cause is solved, which remaining problem comes first? Do the old risks still exist? Change these only when the new information gives a basis. Otherwise say which point is not known yet, or ask the content owner; do not rank or judge on your own.

**Do not say for the material what it does not say.** Write a date, a cause, an owner, whether something was tested or what is being waited for only when the material has it. If the reader needs it and the material does not have it, write "not known" or ask the content owner.

Afterwards, check against two lists: every item of the old page, and the new information, with a sentence that holds several facts split into several items. You must find every KEEP item and every fact of the new information. Only what was overturned, and what readers no longer need, may be left out; tell the user about it. If you then delete sentences to remove repetition, check once more.

Then read the page again as someone who read it last time. Which sentence is still from last time? Do I still have to do what it told me then?

Tell the user what you changed, what you deleted, and what you left alone because there was no new information.

Other copies, such as a web version or the one in the repository: first see whether this request includes them, then whether their readers may see this content. Update a copy only if both hold, and regenerate it from the authoritative one. Leave the rest alone and tell the user which copies are still old. Internal results must never go to a public page for the sake of "keeping it in sync". For how, see `delivery-face-closeout.md`.

## Tidying several pages

1. **Make a list first.** For each page write three things: who it is for, what it covers, and when it was last updated. Then look at it by topic: on which pages does each topic appear, and do they say the same?
2. **Keep only one authoritative place for each topic.** Replace the others with a sentence and a link. Before you do, confirm that every kind of reader can open the authoritative page. If some cannot, first find out whether they are not meant to see it. If so, keep a separate copy of the part they may see and publish it only after the owner of the authoritative page has confirmed it; write neither the content they may not see nor its source into it.
3. **When statements conflict, look for the basis.** First see which scope each one covers and from when it applies. Within the same scope, if the newer one is already in effect, use it; if it is not yet, write both and the date of the change. If you cannot decide, list both for the content owner to decide. Do not choose for them, and do not quietly delete one.
4. **Compare item by item.** Every item on the list has a place in the new pages, or you tell the user why it is dropped. A rule that appeared on only one page is the easiest to lose.
5. **Do not delete an old page yourself, and do not be in a hurry to retire it.** While a statement is undecided or content has not been moved, the old page stays as it is, with only a mark on the point that is undecided. Retire it once everything has been moved and confirmed: keep the text and comments, write "Retired; the content is now in <page>" at the top and link to it. If readers of the old page cannot see the new one, write only "Retired" and where they can go, not the name or link of the new page. Do not add a single character to a document that was signed off and must keep its original; at this same point, and not before, state in the new page or the index that it has been superseded. The user decides about deleting, emptying, moving and changing permissions.
6. **Before you rename or merge, find out who links to the page.** Links between wiki pages have to be found with the platform's own backlinks or search; if you cannot, tell the user that the check was incomplete. For references in the repository, follow "After renaming or deleting a heading, look for references elsewhere" in `closeout-reread.md`.
7. **State on every page who is responsible and when it was updated.** If you do not know who is responsible, ask; do not make it up.
