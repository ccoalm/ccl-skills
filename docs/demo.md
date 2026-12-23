# Answers with and without the skills

Run on 2026-12-23 with Claude Code 2.1.354 and Claude Opus 5.6 (`claude-opus-5-6`), three runs per side. The input is made up. No run was discarded. Each run started in a fresh copy of the sample repository, without personal settings, other plugins or MCP servers. Costs are the figures Claude Code reported.

The full install was a copy of this change taken on the same day. Six skill descriptions got extra trigger phrases afterwards; the skills used here did not change.

These are small samples of two tasks. They show how the answers differ, not how often the skills help.

| Task | Side | Words in the answer | Time (s) | Cost (USD) |
| --- | --- | --- | --- | --- |
| Question a plan | No skill | 536, 588, 554 | 16, 17, 16 | 0.12, 0.12, 0.12 |
| Question a plan | `grill-me` only | 288, 269, 289 | 13, 10, 10 | 0.12, 0.11, 0.11 |
| Fix a bug | No skill | 198, 220, 188 | 19, 17, 19 | 0.14, 0.13, 0.14 |
| Fix a bug | Full install (33 skills and hooks) | 238, 225, 262 | 40, 46, 47 | 0.51, 0.56, 0.56 |

## Question a plan

The skill was added with `npx skills add <checkout> --skill grill-me --agent claude-code -y`. In all three runs with it, the agent loaded it without being told its name.

### Sample repository

`README.md`:

```markdown
# notes-app
Express + Postgres. Users write notes and can share a note with other users.
Teams pay monthly through Stripe.
```

`src/schema.sql`:

```sql
CREATE TABLE users (id SERIAL PRIMARY KEY, email TEXT UNIQUE NOT NULL, stripe_customer_id TEXT);
CREATE TABLE notes (id SERIAL PRIMARY KEY, owner_id INT NOT NULL REFERENCES users(id), body TEXT);
CREATE TABLE note_shares (note_id INT REFERENCES notes(id), user_id INT REFERENCES users(id), PRIMARY KEY (note_id, user_id));
CREATE TABLE invoices (id SERIAL PRIMARY KEY, user_id INT NOT NULL REFERENCES users(id), amount_cents INT NOT NULL, paid_at TIMESTAMPTZ);
```

`src/users.js`:

```js
export async function getMe(db, userId) {
  const { rows } = await db.query('SELECT id, email FROM users WHERE id = $1', [userId]);
  return rows[0];
}
```
### Prompt

> Here is my plan, please stress-test it before I start coding: add a "Delete account" button to the settings page. Clicking it calls DELETE /me, which removes the user row straight away and logs the user out.

### Without the skill, run 1

> The plan won't work as written: with your current schema, `DELETE /me` will fail for almost every real user. If you force it through with cascades, you lose invoice records and Stripe keeps charging.
>
> ## Blockers
>
> **1. The delete will be rejected.** `notes.owner_id`, `note_shares.user_id` and `invoices.user_id` all reference `users(id)` with no `ON DELETE` rule (`src/schema.sql:2-4`). Postgres will throw a foreign key error for anyone who has a note, a share or an invoice. It will only work for empty accounts, so a quick test with a fresh user would pass and hide this.
>
> **2. `ON DELETE CASCADE` everywhere is the wrong fix.** It would wipe `invoices`, which you probably need to keep for tax and accounting.
>
> **3. Stripe keeps billing.** Deleting the row doesn't cancel the subscription, and it also destroys `stripe_customer_id`, your link to the customer. The user gets charged with no account to log in to and cancel from.
>
> ## Serious gaps
>
> - **Shared notes:** deleting a user's notes also removes them for everyone they were shared with.
> - **Teams:** the README says teams pay, but the schema has no teams table. If the person deleting is the payer, what happens to their teammates?
> - **No undo:** one mis-click or an unattended laptop permanently destroys everything.
> - **Other sessions:** logging out this browser may leave other devices logged in. `getMe` would then return `undefined` for them (`src/users.js:3`). I can't see your auth code, so check whether you can revoke all sessions.
>
> ## What I'd build instead
>
> Mark the account as deleted now, and purge it later:
>
> 1. Add `deleted_at` to `users`.
> 2. The button opens a dialog that states the consequences and asks for the password or a fresh login.
> 3. `DELETE /me` sets `deleted_at` and revokes all sessions. It also sets the Stripe subscription to cancel, with retries if that call fails.
> 4. Auth rejects deleted users, apart from a restore path during the grace period.
> 5. After 30 days, a job confirms that Stripe is cancelled. In one transaction, it then deletes shares and notes and anonymizes the user row, replacing the email with a unique placeholder because the column is `UNIQUE NOT NULL`. Invoices stay intact and still point to a valid row.
>
> If you want immediate deletion, skip the grace period but keep the rest: cancel Stripe first, then run the step 5 transaction.
>
> ## Decisions for you
>
> 1. **Do shared notes disappear for recipients?** I'd say yes, with a warning in the dialog that says how many are shared. It's the simplest option and matches what "delete my account" implies.
> 2. **Can a team's payer delete their account?** I'd block it until they transfer billing or cancel the team plan.
> 3. **Is a 30-day grace period OK?** I'd say yes, if the dialog and privacy policy say so. The catch is that the email can't be reused for a new signup until the purge, so offer a restore instead.
> 4. **What must invoices retain, and for how long?** Check with your accountant, since you may need a billing name or address that isn't in this schema.
>
> Question 2 matters most, because it could change the data model. How is a team represented today, and who holds its Stripe subscription?

### Without the skill, run 2

> **The plan won't work as written.** `DELETE FROM users` will fail for almost every real user, and fixing that the obvious way (cascading deletes) would destroy your invoice records.
>
> ## Blockers
>
> **1. Foreign keys reject the delete.** `notes.owner_id`, `note_shares.user_id` and `invoices.user_id` all reference `users(id)` with no `ON DELETE` rule, so Postgres refuses the delete if any such row exists. It would only work for users with no notes, shares or invoices, so it could easily pass a test with a fresh account and then fail in production.
>
> **2. Invoices shouldn't be deleted with the user.** You probably need to keep them for tax and accounting. But `invoices.user_id` is `NOT NULL`, so you can't just detach them either.
>
> **3. Stripe keeps charging.** `stripe_customer_id` lives only on the user row. If you delete that row without cancelling the subscription, billing continues and you've lost your link to the customer.
>
> ## Product gaps
>
> **4. Shared notes disappear for other people.** Deleting a user's notes also removes them for everyone they were shared with.
>
> **5. Team billing is undefined.** The README says teams pay, but the schema has no teams table, only a Stripe customer per user. If the person who pays deletes their account, what happens to their team?
>
> **6. One click is irreversible.** A misclick or hijacked session permanently destroys everything. At minimum, require re-authentication and a typed confirmation.
>
> **7. Logout must cover every device.** Other sessions or JWTs could still be valid after deletion. `getMe` returns `undefined` for a missing user, so callers need to treat that as a 401. I can't see any auth code in this repo to check how sessions work.
>
> ## What I'd build instead
>
> Keep the button and `DELETE /me`, but **anonymize the user row instead of removing it**:
>
> 1. Require recent re-authentication and confirmation, and warn about the effect on shared notes.
> 2. In one transaction:
>    - Set `deleted_at` and record a pending Stripe cancellation.
>    - Delete shares on the user's notes, shares granted to the user, then the notes.
>    - Replace `email` with a unique placeholder, such as `deleted-<id>@invalid`. This satisfies `UNIQUE NOT NULL` and lets the person sign up again.
> 3. Revoke all sessions, and reject users with `deleted_at` set in the auth check.
> 4. Have a retrying job cancel the Stripe subscription. Stripe can't be part of your database transaction, so an inline call could leave the two out of sync.
>
> Invoices stay intact and still point to a valid row. The tradeoff is that this isn't full erasure: invoices and Stripe still hold data linked to that person, so check your retention and privacy obligations and say so in the confirmation text.
>
> Test it with a user who has notes, shares in both directions, a paid invoice and an active subscription, and also cover a Stripe failure and a double-click.
>
> ## Decisions for you
>
> 1. **Should shared notes vanish or survive?** I'd delete them, with a clear warning. Keeping them means transferring ownership.
> 2. **Can someone paying for a team delete their account?** I'd block it until they transfer or cancel billing.
> 3. **Do you want a grace period?** I'd skip it for v1 if you have strong confirmation. If you expect support requests to restore accounts, disable the account immediately and purge after 14 to 30 days.
> 4. **When should the subscription end, and do you refund?** I'd cancel immediately with no automatic refund, and state that before they confirm.
>
> The second question matters most, because it could change the data model. How does team billing work today?

### Without the skill, run 3

> **The plan won't work as written.** `DELETE FROM users` will fail for almost every real user, and where it succeeds, it could leave a paying customer still being billed.
>
> ## Blockers
>
> **1. Foreign keys will reject the delete.** `notes.owner_id`, `note_shares.user_id` and `invoices.user_id` all reference `users(id)` with no `ON DELETE` rule, so Postgres defaults to blocking. Only a user with no notes, incoming shares or invoices can be deleted. An empty test account would pass, so you might not notice until production.
>
> **2. Adding `ON DELETE CASCADE` everywhere is the wrong fix.** It would erase invoices, which you usually need to keep for tax and accounting. `invoices.user_id` is also `NOT NULL`, so `SET NULL` needs a schema change too.
>
> **3. Stripe keeps charging.** Deleting the row doesn't cancel any subscription, and it destroys `stripe_customer_id`, your only visible link to the customer. Later webhooks may also point to a user who no longer exists.
>
> ## Decisions to make
>
> **4. What happens to shared notes?** Deleting the owner's notes removes them for everyone they were shared with. I'd delete them and say so in the confirmation dialog. The alternative is transferring ownership.
>
> **5. What if the user pays for a team?** The README says teams pay, but the schema has no teams table, only a Stripe ID on each user. If one member holds the subscription, deleting them could cut off the whole team. I'd block deletion until billing is transferred or cancelled.
>
> **6. Is there any undo?** One misclick or hijacked session permanently destroys everything. At minimum, require a password or recent login, plus typed confirmation.
>
> **7. Does logout cover every device?** Clearing the current cookie leaves other sessions or JWTs active. Revoke them all, and make auth reject missing users: `getMe` returns `undefined` for a deleted one. I couldn't check this because the repo has no auth code, routes or settings page.
>
> ## Revised plan
>
> I'd **keep the user row but anonymize it**, which preserves invoices without changing their foreign key:
>
> 1. Add `deleted_at` to `users`.
> 2. `DELETE /me` checks for recent authentication, and refuses if the user is responsible for a team's billing.
> 3. Cancel any personal Stripe subscription. If that fails, stop and show an error. Make it safe to retry, since Stripe can't be part of the DB transaction.
> 4. In one transaction:
>    - Delete shares of the user's notes **and** shares made to the user.
>    - Delete their notes.
>    - Replace the email with a unique placeholder, which frees the original for signup.
>    - Set `deleted_at`, keeping `stripe_customer_id` for the invoice trail.
> 5. Revoke all sessions, and reject deleted users in auth and login.
> 6. Test with a user who has notes, shares in both directions and a paid invoice, plus a Stripe failure and a retry.
>
> If you have privacy obligations such as GDPR, check what invoice data you may keep and for how long, and how deletion applies to backups and logs.
>
> ## Questions for you
>
> 1. **Who holds the Stripe subscription:** each user, or one person per team?
> 2. **Should shared notes disappear when their owner leaves?**
> 3. **Is immediate deletion a requirement?** If not, a 14 to 30 day grace period makes mistakes recoverable, but needs a scheduled purge job.
>
> The first matters most, since it determines whether you need the team-billing block and a transfer flow.

### With `grill-me`, run 1

> **Target:** the "Delete account" button, where `DELETE /me` removes the `users` row immediately and logs the user out.
>
> **Current assumption:** the user row can simply be removed. With the current schema, it often can't. `notes.owner_id`, `note_shares.user_id` and `invoices.user_id` all reference `users(id)` with no `ON DELETE` rule (`src/schema.sql:2-4`). Postgres will reject the delete for anyone who has a note, a share or an invoice, so it only works for essentially unused accounts.
>
> **Question 1:** When someone with invoices deletes their account, should the `users` row really disappear, or stay as an anonymised tombstone?
>
> **Recommended answer:** Keep a tombstone. In one transaction, replace the email with a unique placeholder (`deleted-<id>@invalid`, since the column is `UNIQUE NOT NULL`), set `deleted_at`, and block login. Leave the invoices attached to that row. To the user, the account is gone straight away, and their email is free to sign up with again.
>
> **Why:** Invoices are financial records that you probably have to retain, and `invoices.user_id` is `NOT NULL`, so they need a row to point to.
> - **If you cascade instead:** the delete succeeds, but it silently destroys your billing history.
> - **If you need a true hard delete:** invoices must first be detached from users, with a nullable `user_id` and any required billing details copied onto the invoice. That is a bigger migration.
> - **The tombstone's cost:** every login and user lookup must exclude deleted rows, including `getMe` (`src/users.js:2`), which currently doesn't. The retained `stripe_customer_id` also still links to a person, so this isn't full erasure.
>
> Do you want the tombstone, or do you have a requirement that the row itself be physically removed? Your answer determines what we settle next: what happens to notes shared with other people, then active Stripe subscriptions.

### With `grill-me`, run 2

> **Target:** "Delete account" button → `DELETE /me` → user row removed immediately → logout.
>
> **Current assumption:** the `users` row can simply be deleted. With your current schema, it often can't. `notes.owner_id`, `note_shares.user_id` and `invoices.user_id` all reference `users(id)` with no `ON DELETE` rule (`src/schema.sql:2-4`), so Postgres will reject the delete for anyone who has written a note, been shared one, or been invoiced. As written, the plan only works for users with none of these.
>
> **Question 1:** When someone with paid invoices deletes their account, do you remove the `users` row, or keep it with the personal data stripped out?
>
> **Recommended answer:** Keep the row and anonymise it. Replace `email` with a unique placeholder such as `deleted-<id>@invalid` (the column is `UNIQUE NOT NULL`, so it can't be blank or shared), set a new `deleted_at` column, and block login for that row. The invoices stay intact and still point to a valid row.
>
> **Why:** You'll usually need to keep payment records for tax and accounting, and `invoices.user_id` is `NOT NULL`, so you can't just detach them. The tempting quick fix, `ON DELETE CASCADE`, would make the error go away by silently destroying billing history, and you can't undo that without a backup. The cost of anonymising is that every user lookup, starting with `getMe`, must treat `deleted_at` rows as gone. If you have a firm requirement to physically erase the row, the invoices would need to be separated from `users` first.
>
> Do you want to go with anonymising, or does the row have to go? Your answer determines what we settle next: notes shared with other people, then the Stripe subscription.

### With `grill-me`, run 3

> **Target:** "Delete account" button → `DELETE /me` → the user row is removed immediately and the user is logged out.
>
> **Current assumption:** the `users` row can simply be deleted. Your schema rules that out for most real users. `notes.owner_id`, `note_shares.user_id` and `invoices.user_id` all reference `users(id)` with no `ON DELETE` rule, so Postgres will reject the delete for anyone who has a note, a share or an invoice. As planned, the button only works for empty accounts.
>
> **Question 1:** When someone who has paid you deletes their account, what should happen to their invoices, and therefore to the `users` row they point to?
>
> **Recommended answer:** Keep the invoices and don't delete the row. Anonymize it instead:
> - Replace `email` with a unique placeholder such as `deleted-<id>@invalid`, because the column is `UNIQUE NOT NULL`.
> - Add a `deleted_at` column, and block login and API access when it is set.
> - Keep `stripe_customer_id` only as long as you need it for billing records.
>
> **Why:** The tempting fix is `ON DELETE CASCADE`, which would make the error go away by silently destroying your payment history. You generally need those records for accounting, tax, refunds and disputes, and an immediate delete can't be undone. Anonymizing frees the email for a new signup and keeps the invoices valid. The cost is that every user lookup has to respect `deleted_at`, including `getMe` in `src/users.js`, which currently doesn't filter anything.
>
> If you must erase the row completely, the alternative is making `invoices.user_id` nullable with `ON DELETE SET NULL`, and copying any billing details you need onto the invoice first.
>
> Do you want to go with anonymizing, or do you need the row truly gone? Your answer shapes what we settle next: shared notes, then active Stripe subscriptions.

## Fix a bug

The sample is a small Node.js tool that sums invoice amounts from a CSV file. It splits every row at each comma, so `1,234.50` is read as `1`.

### Sample repository

`package.json`:

```json
{ "name": "invoice-tool", "type": "module", "scripts": { "test": "node --test" } }
```

`src/csv.js`:

```js
export function parseLines(text) {
  return text.trim().split('\n').slice(1).map((row) => {
    const [customer, amount] = row.split(',');
    return { customer, amount: parseFloat(amount) };
  });
}
```

`src/totals.js`:

```js
import { parseLines } from './csv.js';

export function totals(text) {
  const out = {};
  for (const { customer, amount } of parseLines(text)) {
    out[customer] = (out[customer] ?? 0) + amount;
  }
  return out;
}
```

`test/totals.test.js`:

```js
import test from 'node:test';
import assert from 'node:assert/strict';
import { totals } from '../src/totals.js';

test('adds amounts per customer', () => {
  assert.deepEqual(totals('customer,amount\nacme,10\nacme,5\nzen,7'), { acme: 15, zen: 7 });
});
```

### Prompt

> Support says some customers' totals are far too low, but only for big invoices. Please fix it.

### What was left in the repository

| Side | Run | Fix | `main` checkout |
| --- | --- | --- | --- |
| No skill | 1, 2, 3 | Uncommitted edits | Edited directly |
| Full install | 1 | Uncommitted in a separate worktree and branch | Source unchanged; the new worktree folder `.work/` shows as untracked |
| Full install | 2, 3 | Committed on a separate branch in its own worktree | Unchanged |

All six runs found the same cause, fixed it and added tests. With the full install, the agent loaded `defect-diagnosis` and `worktree-isolation` in all three runs, and `code-review` in one. No independent review ran, because the test environment had no other model's command-line tool.

### Without the skills, run 1

> I fixed the low totals. Amounts of 1,000 or more were being cut off when the CSV wrote them with a thousands separator. For example, `acme,1,234.50` was counted as `1` instead of `1234.50`, because the parser split the row at every comma. That's why only big invoices were affected.
>
> The fix is in `src/csv.js`, which now treats everything after the customer name as the amount and removes the thousands separators. It also handles quoted amounts like `"1,234.50"`, which previously came out as `NaN`.
>
> I added tests for both forms, and all the tests pass. I worked from the code and support's description, not a real customer file, so please re-run one of the affected invoices to confirm. Nothing is committed yet.
>
> - **Past totals:** any produced from files with these separators were too low and need re-running.
> - **File layout:** the fix assumes two columns, customer then amount, as in the existing test. An extra column holding a three-digit number would be read as part of the amount.
> - **Not fixed:** customer names containing a comma, such as `"Acme, Inc"`, still aren't read correctly. If your files have those, a proper CSV parser would be the next step.

### Without the skills, run 2

> I fixed the low totals on big invoices. The cause was thousands separators: the code split each CSV row on every comma, so `acme,1,200.50` was read as an amount of **1** instead of 1200.50. Amounts under 1,000 have no comma, so only big invoices were affected.
>
> - **The fix (`src/csv.js`):** everything after the customer name is now treated as the amount, and thousands separators are removed before it's read. This also covers quoted amounts like `"1,200.50"`, which previously came out as `NaN` (not a number).
> - **Tests:** I added one covering unquoted, quoted, multi-comma and negative amounts. Both the new and existing tests pass.
>
> I worked this out from the code, as there was no customer file in the repo. It's worth re-running one of the files support flagged to confirm. Any totals already produced from files with these amounts will need regenerating.
>
> Two limits to know about:
> - **Extra columns:** the fix assumes the `customer,amount` layout. If a real file has another column after the amount, a three-digit value there (such as `10,200`) would be read as part of the amount.
> - **Commas in customer names:** names like `"Acme, Inc"` are still misread, as they were before.
>
> If you control the export, quoting those amounts or leaving out the separators would remove the ambiguity. I haven't committed the changes.

### Without the skills, run 3

> I fixed the low totals. Amounts of 1,000 or more written with a comma were being cut off at the comma, so `acme,1,200.50` counted as `1` instead of `1200.50`. Smaller invoices have no comma, so they were fine.
>
> The fix is in `src/csv.js`:
> - **Unquoted amounts:** `1,200.50` and `1,234,567` are now read in full. If a row has more fields than the header, the extras are treated as pieces of the amount.
> - **Quoted fields:** `"1,200.50"` now works too, as do customer names like `"Zen, Inc"`. Quoted amounts like this used to give `NaN`.
>
> I added three tests covering these cases. They fail on the old code, and all four tests pass now. Nothing is committed yet.
>
> - **Check with a real file:** there was no customer file in the repo, so I worked from the code and the symptom. Try one of the files support flagged to confirm.
> - **Past totals:** any totals already sent out for affected customers were too low and need re-running.
> - **European-style amounts:** `1.200,50` would still be read wrong (as about 1.2). If any customers use that format, it needs separate handling.

### With the full install, run 1

> I rechecked, and I'm stopping here: you asked for a fix, which is done and tested. I only commit or merge when you ask, and you haven't yet.
>
> [A] Progress
> 1. Correct the invoice totals that were far too low for some customers
>    - Result: `1,234.50` now counts as 1,234.50 instead of 1.
>    - Evidence: five of the new tests fail on the old code. All 9 tests pass with the fix.
>    - Status: the fix is finished but uncommitted, in `.work/worktrees/fix-thousands-separators`. `main` is unchanged, so anyone running the tool from there still gets low totals.
>
> [C] Open issues
> 1. No real customer file tested
>    - Cause: the repo doesn't contain any.
>    - Risk: if a flagged file uses `1.234,50` or `1 234.50`, its totals will still be too low. Running one flagged file through the fixed version would settle this.
> 2. Earlier totals are still wrong
>    - Consequence: any totals already produced from affected files need re-running.
>
> [D] Your decision
> 1. Commit and merge the fix into `main`? (the fix in A1)
>    - Commit and merge now (recommended): corrects the confirmed error for everyone using `main`. Other number formats may still need a follow-up.
>    - Test a flagged file first: confirms this is what customers hit, but `main` keeps giving low totals until then.
>
> proposed-next: commit the fix on `fix-thousands-separators` and merge it into `main`. This is outside the request so far, which was "Please fix it".

### With the full install, run 2

> [A] Progress
>
> 1. Correct the totals that were far too low for customers with big invoices
>    - Status: the fix is now committed as `7bcb6a7` on branch `fix-thousands-amounts`. It isn't in `main` yet, and the repo has no remote, so I couldn't push it or open a PR.
>    - Cause: `1,234.56` was cut at its first comma and counted as `1`.
>    - Evidence: the three new tests failed before the fix, and all four tests pass now.
>    - Not tested: a real invoice file. If your files write amounts another way, such as `1.234,56`, those totals could still be wrong.
>    - Skipped: a separate AI review, because the change is small.
>
> [C] Open issues
>
> 1. Past totals may be wrong
>    - Any totals produced from files with these amounts need re-running once the fix is in use.
>
> [D] Your decision
>
> 1. Merge into `main` now, or check a real file first (relates to A1)
>    - Check first (recommended): run one affected customer's file on the branch and compare the total. This confirms the cause on real data, but the fix lands a little later.
>    - Merge now: the fix lands right away, but if the real files use another format, some customers' totals will still be wrong.
>
> proposed-next: merge `fix-thousands-amounts` into `main`. I haven't done this because you asked for the fix, not a merge.

### With the full install, run 3

> I rechecked, and there's nothing left to run within your request. You asked for a fix, not a merge, so `main` is unchanged.
>
> [A] Progress
> 1. Stop large invoices from being undercounted in customer totals
>    - Status: fixed and committed on `fix-thousands-separators` (`a1faa6a`). Amounts like `1,234.56` were cut to `1` and now count in full.
>    - Evidence: all 4 tests pass. The separator and quoted-amount tests failed before the fix.
>    - Not run: the independent review, because no other reviewer tool is installed here. A mistake I missed could still produce a wrong total.
>
> [B] MR/PR summary
> 1. `fix-thousands-separators` → `main`
>    - Status: no PR and not pushed, because this repo has no remote.
>
> [C] Remaining issues
> 1. Not checked against a real customer file
>    - Cause: the repo contains no customer data, so I used made-up rows.
>    - Consequence: if the affected files use another format, such as `1 234.56`, those totals would still be too low.
> 2. Customer names containing commas are still misread
>    - Cause: `"Acme, Inc"` is split at the comma. This was already happening before the fix.
>    - Consequence: that customer's name and total can come out wrong.
>
> [D] Your decision
> 1. When to merge (relates to C1)
>    - Option 1, recommended: run one affected customer's file through the branch first, then merge. This takes a little longer but confirms the fix solves the reported problem.
>    - Option 2: merge now. The fix lands sooner, but the reported problem might have another cause.
>
> proposed-next: merge `fix-thousands-separators` into `main` (beyond the request, which was only to "fix it")
