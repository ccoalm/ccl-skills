# Update lifecycle in detail

The full lifecycle rules behind the "Update (requirement change or iteration)" section of `SKILL.md`. That section keeps the table of change types and a summary of the hard rules: when the cascade must run, the safety gate for a mistaken mark, and the three principles on key, mirror and drift. This page holds the steps and commands. Read it before you cascade a retired feature, deal with test code that has no TC ID, recover a mistaken mark, or run a drift check after several people have edited.

Field names, option values and the log text that `gen_report.py` writes stay exactly as shown; `SKILL.md`, "Field Schema", explains them. Write the rest of the field content in the user's language.

## Retired feature → test-code cascade

After you mark a TC `废弃` (deprecated), carry out these steps at once. Do not leave them for a later iteration:

1. Find the tests linked to the TC. You must run [both searches](tc-marker-conventions.md#discovery-grep-friendly): one in the sidecar `test/results/tc-map.jsonl`, and one for the ID in the test code, where it can be in a marker, in a call of the helper, or in the annotation of a Playwright test
2. Decide whether the business code that the test covers is still in use, or has been deleted or taken offline with the feature. Use the import-graph command under "Deprecation cascade: is the business code still in use?" in the stack's dev skill, not grep alone:
   - Business code deleted or feature offline → delete the test function in the same commit
   - Business code still in use → do nothing by default (the TC may have been deprecated early, before the code was cleaned up)
3. When one test is linked to several TCs (such as `tc("TC-SY-001", "TC-SY-002")`) and only some are deprecated → remove the deprecated IDs from the marker, the call or the annotation; do not delete the whole test
4. A test linked to no TC (no marker, no call of the helper, no annotation) is outside this flow; see "Test code without a TC ID" below

## Test code without a TC ID

Test code without a TC ID covers a wider range (unit logic, boundary conditions, internal invariants). By default, deprecating a TC does not affect it.
When the business code itself is deleted or the feature goes offline, check further:

1. Grep all test files for test functions that cover the deleted business code and have no TC ID
2. Decide whether those tests are still worth anything, that is, whether what they test still exists:
   - It no longer exists → **ask the user whether to delete them**; never delete them automatically
   - It still exists → do nothing

## Recovering a mistaken mark (`废弃` → `未测试`)

`废弃` is meant to be permanent, but people mark things by mistake. To recover:

```bash
python test/scripts/gen_report.py \
  --config test/.report-config.json \
  --unfreeze "TC-SY-001,TC-SY-003" \
  --unfreeze-reason "the feature was never taken offline"
```

Result: the status goes from `废弃` to `未测试` (not tested), and `信息流转` gains the entry `[<author> <date>] 误标恢复（the feature was never taken offline）：废弃 → 未测试` (recovered from a mistaken mark).
**`--unfreeze-reason` is required** (the script refuses an empty reason with `parser.error`): a later audit has to see why a permanent state was reopened. TCs in any other state, such as `未测试` or `通过`, are skipped; the command only acts on `废弃`.

**Do not run it together with `--run-tests`.** `--unfreeze` writes to the Bitable, and its gate looks only at the exit code of the suite command, not at the test results. If the suite command exits 0 although tests failed inside it, `--unfreeze` still runs. If you want "no unfreezing while tests are red", run `make test` alone first, see it pass, and then run `--unfreeze` alone.

## Principles for updates

- `用例ID` is the only stable key and must not be changed; match records by `用例ID`
- `信息流转` is a rolling log: read the current value, append `[name date] text`, and write it back, keeping only the last N entries (100 by default, configurable with `TC_INFO_KEEP`; `=0` means unlimited, bounded only by Bitable's length limit for one field)
- Check the current value before you change `状态`, so that `通过` is not rolled back to `未测试` by mistake
- For a batch update, list the affected `用例ID` values first, and run it only after the user has confirmed the list
- The Bitable is the authoritative source for execution. The local md file is a readable mirror of the fields that define a test case. Sync only those definition fields to md (`用例ID`, `模块`, `功能点`, `优先级`, `测试层级`, `测试类型`, `前置条件`, `操作步骤`, `预期结果`), not `状态` / `跟进人` / `信息流转`
- When syncing md, `用例ID` must be the only matching key; the same module name or feature does not make two records the same
- If md was changed before the Bitable (for example, someone edited the file directly), sync the md change back to the Bitable first, then add the `信息流转` entry through the update workflow
- **Drift check**: run `python gen_report.py --config test/.report-config.json --diff-md test/cases/all.md` regularly to see what was added, removed or changed between md and the Bitable. Deprecated records are excluded automatically (it is normal for them to be missing from md). After several people have edited, always run it once before you commit
- **Never overwrite `信息流转` in a batch update**: the pre-check of a batch update must reject a direct write to the `信息流转` field. Only `信息流转追加` (append) is allowed, which reads the field, merges, and applies the `TC_INFO_KEEP` rolling limit. Otherwise an unconditional `+record-upsert` overwrites the audit history
- **Pin the revision**: when test code or a script in the repository implements a TC, record that TC's revision on the implementation side. Use a **hash of a normalized snapshot of the definition fields**, or the Bitable's immutable record revision number if you can get it. `[name date]` is not enough: two revisions by the same person on the same day share it, and a pin to the old one still compares as equal. Compare before you implement, and **check once more before you write back or hand over for testing. The write-back itself must be the same revision-conditioned update as the claim**: checking and then writing is still two steps, and only a conditional write stops a concurrent change between them. A hash can only tell equal from not equal, so **treat any mismatch as a divergence: stop and reconcile the source first** (update the pinned side and make the difference reviewable before you continue). Say "newer" or "older" only when the platform provides an immutable, monotonic revision number. When you find a source record that is stale or contradicts itself, **stop and fix the source record first**; do not implement the old version and repair the record afterwards
- **Claim without collisions**: when several people or agents implement TCs in parallel, a claim must be an **atomic, revision-conditioned update** (write only if the record's revision is still the one you read, using the CAS or optimistic locking the platform supports), or go through a **coordinator that serializes claims** (a single writer). "Read empty → write" is a TOCTOU race. "Write, then read back" is not equivalent either: B can still replace A after A's read-back succeeds, and both have then verified their claim. When neither safe mechanism is available, **this table does not support concurrent claims: stop and assign the work by hand or give it all to one worker, and do not continue on the strength of a read-back**. Never overwrite someone else's active claim in the field; contact the claimant or pick another entry
- The record_id in `+record-upsert --record-id` is the Bitable's internal ID. Look it up from the `用例ID` with `get_record_index()` first; never pass the `用例ID` in its place

### Damaged JUnit XML and the baseline snapshot

- **Damaged JUnit XML must not overwrite the baseline**: this applies when `gen_report.py` parses the results of a suite that counts toward the gate (`matrix_gate: true`, the default) and meets XML that is truncated, has an illegal or unsupported multi-byte encoding, has an XML namespace on an element or attribute, or has a root node other than `testsuite`/`testsuites`. It must record the suite as missing, as an infrastructure failure, and keep the existing `last-run.json` baseline. It must not overwrite the complete snapshot, in minimal mode just as in full Bitable mode. A suite outside the gate, explicitly configured with `matrix_gate: false`, is only listed in `excluded_missing_files` with an `outside matrix gate` warning; it must not count as a missing gate suite or stop the remaining valid gate suites from updating the snapshot

## Update workflow

1. **Pin down the scope of the change**: which features changed, and which cases are affected? List the `用例ID` values
2. **Fetch the existing records**: check their current state with `lark-cli base +record-list`; see "Step 8: List and Search Existing Records" below
3. **Classify the changes**: decide the action for each record from the table of change types
4. **Update**: `+record-upsert --record-id` for one record, the Python script for a batch, with a rolling append to `信息流转` (the last 100 entries are kept by default)
5. **Add records**: for a new feature, call `+record-upsert` without --record-id, and number the ID on from the current maximum
6. **Sync the local md**: following the table of change types, add, change or mark as deprecated in the matching module of the local md
7. **Check the result**: confirm that the status and `信息流转` of the affected records are right and that the local md matches the Bitable

## Step 8: List and Search Existing Records

Required scope: `base:record:read`

```bash
lark-cli auth login --domain base --scope "base:record:read base:record:update"
```

### List all records (paginated)

```bash
lark-cli base +record-list --base-token "<base_token>" --table-id "<table_id>" \
  --limit 200 --format json
```

`+record-list` uses `--limit` (max 200) and `--offset` for pagination. Default output is markdown; pass `--format json` for machine-readable output.

### Python: build a lookup index by 用例ID

```python
import os, subprocess, json

def _extract_page_items(stdout_text):
    data = json.loads(stdout_text)
    if not isinstance(data, dict) or not isinstance(data.get("data"), dict) or not isinstance(data["data"].get("items"), list):
        raise RuntimeError(f"Unexpected +record-list payload shape (missing data.items list): {stdout_text[:200]}")
    return data["data"]["items"]

def get_record_index(base_token, table_id):
    """Returns dict: {用例ID → record_id}. Raises on CLI/schema failure or duplicate 用例ID."""
    index = {}
    offset = 0
    limit = 200
    while True:
        result = subprocess.run(
            ["lark-cli", "base", "+record-list",
             "--base-token", base_token,
             "--table-id", table_id,
             "--limit", str(limit),
             "--offset", str(offset),
             "--format", "json"],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"+record-list failed: {result.stderr}")
        items = _extract_page_items(result.stdout)
        for record in items:
            case_id = record["fields"].get("用例ID", "")
            if case_id:
                if case_id in index:
                    raise ValueError(f"Duplicate 用例ID '{case_id}' found; fix Bitable before updating")
                index[case_id] = record["record_id"]
        if len(items) < limit:
            break
        offset += limit
    return index
```

## Step 9: Update Records

### Update a single record

```bash
lark-cli base +record-upsert --base-token "<base_token>" --table-id "<table_id>" \
  --record-id "<record_id>" \
  --json '{"状态": "通过"}'
```

`--json` payload is the fields dict directly (not wrapped in `{"fields": ...}`).
`record_id` is the internal ID from `+record-list`; never use 用例ID directly as record_id.

### Append to 信息流转 (read-then-write, single-writer precondition, rolling retention)

- **Single-writer precondition**: `+record-upsert` performs an unconditional field PUT with no conditional-revision/ETag flag, so single-writer / serialized execution per table or record is a required precondition; do not run concurrent uncoordinated RMW updaters against the same record (route multi-editor updates through one serialized runner).
- **Paginated named-field read & rolling retention**: `+record-get` returns fields as a positional array, not by name — use `+record-list` with full pagination to read a known record's named fields and apply `TC_INFO_KEEP` rolling retention (`100` by default; `0` = unlimited):

```python
def get_record_fields(base_token, table_id, record_id):
    """Read fields of a specific record by record_id (paginates fully). Raises if not found or CLI/schema fails."""
    offset = 0
    limit = 200
    while True:
        result = subprocess.run(
            ["lark-cli", "base", "+record-list",
             "--base-token", base_token,
             "--table-id", table_id,
             "--limit", str(limit),
             "--offset", str(offset),
             "--format", "json"],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"+record-list failed: {result.stderr}")
        items = _extract_page_items(result.stdout)
        for rec in items:
            if rec["record_id"] == record_id:
                return rec["fields"]
        if len(items) < limit:
            break
        offset += limit
    raise LookupError(f"record_id '{record_id}' not found in table")

def format_rolling_info_log(current, entry):
    """Append entry to rolling 信息流转 log (retains last TC_INFO_KEEP entries, default 100; 0 = unlimited)."""
    keep = int(os.environ.get("TC_INFO_KEEP", "100"))
    lines = [ln for ln in (current or "").splitlines() if ln.strip()]
    lines.append(entry.strip())
    if keep > 0:
        lines = lines[-keep:]
    return "\n".join(lines)

def append_info_log(base_token, table_id, record_id, entry):
    """entry: '[name 2026-05-25] text'. Precondition: single serialized writer for record_id."""
    fields = get_record_fields(base_token, table_id, record_id)
    new_value = format_rolling_info_log(fields.get("信息流转", ""), entry)
    result = subprocess.run(
        ["lark-cli", "base", "+record-upsert",
         "--base-token", base_token,
         "--table-id", table_id,
         "--record-id", record_id,
         "--json", json.dumps({"信息流转": new_value})],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"信息流转 write failed for {record_id}: {result.stderr}")
```

### Python: batch update records by 用例ID

```python
updates = [
    {"用例ID": "TC-SY-001", "状态": "通过",  "信息流转追加": "[Alex 2026-05-28] test passed"},
    {"用例ID": "TC-SY-003", "状态": "失败",  "信息流转追加": "[Alex 2026-05-28] step 2 does not match the expected result"},
    {"用例ID": "TC-SY-007", "状态": "跳过",  "信息流转追加": "[Sam 2026-05-28] not run in this iteration"},
]

# Precondition: single serialized writer for TABLE_ID. Reject direct 信息流转 overwrites,
# validate all target IDs up front, read/merge 信息流转追加, and send one +record-upsert per record.
direct_log_ids = [u.get("用例ID", "<missing>") for u in updates if "信息流转" in u]
if direct_log_ids:
    raise ValueError(f"Use '信息流转追加' instead of direct '信息流转' overwrite for: {direct_log_ids}")
index = get_record_index(BASE_TOKEN, TABLE_ID)
missing_ids = [u["用例ID"] for u in updates if u["用例ID"] not in index]
if missing_ids:
    raise LookupError(f"Target 用例ID not found in Bitable: {missing_ids}")

for u in updates:
    case_id = u["用例ID"]
    record_id = index[case_id]
    payload = {k: v for k, v in u.items() if k not in ("用例ID", "信息流转追加")}
    if "信息流转追加" in u:
        existing = get_record_fields(BASE_TOKEN, TABLE_ID, record_id)
        payload["信息流转"] = format_rolling_info_log(existing.get("信息流转", ""), u["信息流转追加"])
    if not payload:
        continue
    result = subprocess.run(
        ["lark-cli", "base", "+record-upsert",
         "--base-token", BASE_TOKEN,
         "--table-id", TABLE_ID,
         "--record-id", record_id,
         "--json", json.dumps(payload)],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"+record-upsert failed for {case_id} ({record_id}): {result.stderr}")
```

### Python: update test case content (requirement changed)

```python
content_updates = [
    {
        "用例ID": "TC-SY-002",
        "操作步骤": "1. New step one\n2. New step two",
        "预期结果": "New expected result",
        "信息流转追加": "[PM 2026-05-28] requirement changed: steps and expected result updated"
    },
]
# same loop as batch update above
```
