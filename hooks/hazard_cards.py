#!/usr/bin/env python3
"""Deterministic stack-owner candidate hints and P0/P1 hazard micro-cards."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat
import sys

sys.dont_write_bytecode = True

MAX_SCAN_BYTES = 32 * 1024
MAX_CARD_BYTES = 1200

# Canonical extension -> implementation owner mapping aligned with
# skills/code-review/scripts/review_gate.py FILE_TYPE_OWNERS.
FILE_TYPE_OWNERS: dict[str, tuple[str, ...]] = {
    '.dart': ('app-cross-platform-dev',),
    '.cjs': ('web-react-dev',),
    '.cts': ('typescript-dev',),
    '.go': ('go-microservice-dev',),
    '.js': ('web-react-dev',),
    '.jsx': ('web-react-dev',),
    '.mjs': ('web-react-dev',),
    '.mts': ('typescript-dev',),
    '.py': ('python-service-dev',),
    '.sh': ('terminal-cli-dev',),
    '.ts': ('typescript-dev',),
    '.tsx': ('typescript-dev', 'web-react-dev'),
    '.vue': ('web-react-dev',),
}

_TEXT_KEYS = (
    'content',
    'new_string',
    'newString',
    'old_string',
    'oldString',
    'new_source',
    'edit_snippet',
    'patchText',
    'patch',
    'diff',
)
_CHUNK_KEYS = ('edits', 'chunks', 'ReplacementChunks')

_CONCURRENCY_RE = re.compile(
    r'\bgo\s+(?:func\b|[A-Za-z_]\w*\s*\()'
    r'|\berrgroup\b'
    r'|\bsync\.(?:Mutex|RWMutex|WaitGroup|Map|Once|OnceFunc|OnceValue|OnceValues)\b'
    r'|\basyncio\.(?:create_task|gather|TaskGroup|Lock|Semaphore|wait_for|shield)\b'
    r'|\bPromise\.(?:all|allSettled|race|any)\s*\('
    r'|\bnew\s+AbortController\b'
    r'|\bthreading\.(?:Thread|Lock|RLock)\b'
)
_TX_MONEY_AUTH_RE = re.compile(
    r'\.(?:Transaction|BeginTx|Begin)\s*\('
    r'|\bsession\.begin(?:_nested)?\s*\('
    r'|\btransaction\.atomic\b'
    r'|\.\$transaction\s*\('
    r'|\bFOR\s+UPDATE\b'
    r'|\b(?:amount_cents|balance|ledger|payout|refund|charge_amount|quota|entitlement|tenant_id|authz|rbac|check_permission)\b'
)
_RETRY_IDEMPOTENCY_RE = re.compile(
    r'\.(?:SetNX|SetArgs|Eval|EvalSha)\s*\('
    r'|\bSET\s+\S+\s+[^\n]*\bNX\b'
    r'|\bidempotenc[ye]\w*\b'
    r'|\bbackoff\b'
    r'|\bretry(?:_policy|able|Count|Attempts|Budget|_backoff)?\b'
    r'|\backs_late\b'
    r'|\bsingleflight\b'
    r'|\bdead[_-]?letter\b|\bDLQ\b'
)
_CONTRACT_SCHEMA_TEXT_RE = re.compile(
    r'\b(?:ALTER\s+TABLE|CREATE\s+(?:UNIQUE\s+)?INDEX|DROP\s+(?:COLUMN|TABLE|INDEX))\b'
    r'|\bop\.(?:add_column|drop_column|alter_column|create_index|create_table|drop_table)\b'
    r'|\bprotobuf\b|\bprotoc\b'
    r'|\bBaseModel\b[^\n]*\bField\s*\('
)
_CONTRACT_SCHEMA_PATH_RE = re.compile(
    r'(?:^|/)(?:migrations?|alembic|idl|proto)/|\.(?:proto|sql)$',
    re.IGNORECASE,
)

HAZARD_SPECS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        'concurrency',
        _CONCURRENCY_RE,
        '[ccl-hazard-card:concurrency] Concurrency & lifecycle: wrap goroutines/tasks in '
        'panic/exception firewalls; propagate cancellation and deadlines (no bare Background() '
        'on serving paths; drain timers); bound fan-out; release locks before waits; '
        'test race/cancel/timeout.',
    ),
    (
        'tx_money_auth',
        _TX_MONEY_AUTH_RE,
        '[ccl-hazard-card:tx_money_auth] Transaction, money & authz: fail closed on missing actor/tenant '
        'scope before writes; bind writes to active tx/UoW and re-read balances/state under lock; '
        'keep RPC/HTTP/MQ/Redis out of open DB tx (use outbox); verify rollback on error/panic.',
    ),
    (
        'retry_idempotency',
        _RETRY_IDEMPOTENCY_RE,
        '[ccl-hazard-card:retry_idempotency] Retry, lock & idempotency: treat write retries and MQ/jobs '
        'as at-least-once unless backed by durable idempotency keys, unique constraints, or state '
        'machines (no TTL/memory-only dedupe for billable/auditable writes); unlock Redis via token '
        'compare-and-delete.',
    ),
    (
        'contract_schema',
        _CONTRACT_SCHEMA_TEXT_RE,
        '[ccl-hazard-card:contract_schema] Contract, IDL & schema: keep wire/schema backward-compatible '
        '(never reuse/rename shipped fields or enums; keep new fields optional across rollout); '
        'regenerate stubs/migrations from canonical source; align index left-prefixes and rollback notes.',
    ),
)
_CARD_BY_TAG = {tag: text for tag, _, text in HAZARD_SPECS}


def card_for_tag(tag: str) -> str | None:
    return _CARD_BY_TAG.get(tag)


def is_disabled() -> bool:
    raw = os.environ.get('CCL_DISABLE_HAZARD_CARDS', '').strip().lower()
    return raw in ('1', 'true', 'yes', 'on')


def candidate_owners(paths: list[str] | tuple[str, ...]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in paths:
        if not isinstance(raw, str) or not raw:
            continue
        ext = Path(raw).suffix.lower()
        for slug in FILE_TYPE_OWNERS.get(ext, ()):
            qualified = f'ccl-skills:{slug}'
            if qualified not in seen:
                seen.add(qualified)
                ordered.append(qualified)
    return ordered


def _truncate_utf8(text: str, max_bytes: int, *, rstrip: bool = False) -> str:
    if max_bytes <= 0 or not text:
        return ''
    # Upper-bound char slice first so multi-megabyte strings are never encoded whole.
    sample = text[:max_bytes]
    encoded = sample.encode('utf-8', 'replace')
    if len(encoded) <= max_bytes:
        return sample
    cut = encoded[:max_bytes]
    while cut and (cut[-1] & 0xC0) == 0x80:
        cut = cut[:-1]
    if cut and cut[-1] >= 0xC0:
        cut = cut[:-1]
    decoded = cut.decode('utf-8', 'ignore')
    return decoded.rstrip() if rstrip else decoded


def _append_bounded_bytes(parts: list[str], budget: int, text: str) -> int:
    sep = 1 if parts else 0
    if budget <= sep or not text:
        return budget
    piece = _truncate_utf8(text, budget - sep)
    if not piece:
        return budget
    used = len(piece.encode('utf-8', 'replace'))
    parts.append(piece)
    return max(0, budget - sep - used)


def extract_edit_text(tool_name: str | None, tool_input: object) -> str:
    if not isinstance(tool_input, dict):
        return ''
    parts: list[str] = []
    budget = MAX_SCAN_BYTES
    for key in _TEXT_KEYS:
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            budget = _append_bounded_bytes(parts, budget, value)
            if budget <= 0:
                break
    if budget > 0 and tool_name == 'apply_patch':
        cmd = tool_input.get('command')
        if isinstance(cmd, str) and cmd:
            budget = _append_bounded_bytes(parts, budget, cmd)
    if budget > 0:
        for key in _CHUNK_KEYS:
            if budget <= 0:
                break
            chunks = tool_input.get(key)
            if isinstance(chunks, str) and chunks:
                # Never json.loads an oversized string payload; treat oversized JSON strings as bounded raw text.
                if len(chunks) > MAX_SCAN_BYTES or len(chunks.encode('utf-8', 'replace')) > MAX_SCAN_BYTES:
                    budget = _append_bounded_bytes(parts, budget, chunks)
                    continue
                try:
                    parsed = json.loads(chunks)
                except ValueError:
                    budget = _append_bounded_bytes(parts, budget, chunks)
                    parsed = None
                if parsed is not None:
                    chunks = parsed
            if isinstance(chunks, list):
                for item in chunks[:64]:
                    if budget <= 0:
                        break
                    if isinstance(item, dict):
                        for sub_key in (
                            'new_string', 'newString', 'ReplacementContent',
                            'old_string', 'oldString', 'TargetContent', 'content',
                        ):
                            val = item.get(sub_key)
                            if isinstance(val, str) and val:
                                budget = _append_bounded_bytes(parts, budget, val)
                                if budget <= 0:
                                    break
    return '\n'.join(parts)


def open_workspace_root(cwd: str) -> tuple[int, str, str] | None:
    """Acquire a symlink-free directory descriptor pinned to the resolved workspace root."""
    if not cwd or '\x00' in cwd:
        return None
    if not all(hasattr(os, flag) for flag in ('O_NOFOLLOW', 'O_NONBLOCK', 'O_DIRECTORY')):
        return None
    try:
        expected = os.stat(cwd)
        if not stat.S_ISDIR(expected.st_mode):
            return None
        cwd_real = os.path.realpath(cwd)
    except OSError:
        return None
    if not os.path.isabs(cwd_real):
        return None
    segs = [s for s in cwd_real.split('/') if s]
    prefixes = ['/']
    acc = ''
    for seg in segs:
        acc = f'{acc}/{seg}'
        prefixes.append(acc)
    try:
        pre_ids = []
        for pref in prefixes:
            st = os.lstat(pref)
            if not stat.S_ISDIR(st.st_mode):
                return None
            pre_ids.append((st.st_dev, st.st_ino))
    except OSError:
        return None
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    cur_fd = -1
    idx = 0
    try:
        while idx < len(prefixes):
            if cur_fd < 0:
                try:
                    cur_fd = os.open(prefixes[idx], dir_flags)
                    idx += 1
                except PermissionError:
                    idx += 1
                    continue
            else:
                try:
                    nxt_fd = os.open(segs[idx - 1], dir_flags, dir_fd=cur_fd)
                    os.close(cur_fd)
                    cur_fd = nxt_fd
                    idx += 1
                except PermissionError:
                    # macOS Seatbelt denies opening intermediate OS roots (/private, /Users)
                    # while permitting deeper workspace/temp roots; drop cur_fd and step to
                    # the first readable canonical prefix, re-verifying lstat inodes below.
                    os.close(cur_fd)
                    cur_fd = -1
        if cur_fd < 0:
            return None
        opened = os.fstat(cur_fd)
        if (not stat.S_ISDIR(opened.st_mode)
                or (opened.st_dev, opened.st_ino) != (expected.st_dev, expected.st_ino)
                or (opened.st_dev, opened.st_ino) != pre_ids[-1]):
            os.close(cur_fd)
            return None
        for pref, want_id in zip(prefixes, pre_ids):
            post_st = os.lstat(pref)
            if not stat.S_ISDIR(post_st.st_mode) or (post_st.st_dev, post_st.st_ino) != want_id:
                os.close(cur_fd)
                return None
    except OSError:
        if cur_fd >= 0:
            try:
                os.close(cur_fd)
            except OSError:
                pass
        return None
    cwd_lex = Path(cwd).as_posix().rstrip('/')
    return cur_fd, cwd_real.rstrip('/'), cwd_lex


def _relative_segments_from_prefixes(raw_path: str, cwd_real: str, cwd_lex: str) -> list[str] | None:
    if not raw_path or '\x00' in raw_path:
        return None
    if not os.path.isabs(raw_path):
        segs = [s for s in raw_path.split('/') if s and s != '.']
        return None if (not segs or '..' in segs) else segs
    raw_norm = raw_path.replace('\\', '/')
    for prefix in dict.fromkeys((cwd_real, cwd_lex)):
        if prefix is None:
            continue
        marker = '/' if prefix == '' else prefix + '/'
        if raw_norm.startswith(marker):
            tail = raw_norm[len(marker):]
            raw_segs = tail.split('/')
            if '..' in raw_segs:
                return None
            segs = [s for s in raw_segs if s and s != '.']
            return segs or None
    return None


def _read_from_pinned_root(
    raw_path: str,
    root_fd: int,
    cwd_real: str,
    cwd_lex: str,
    max_bytes: int,
) -> tuple[str, int]:
    if max_bytes <= 0:
        return '', 0
    segs = _relative_segments_from_prefixes(raw_path, cwd_real, cwd_lex)
    if not segs:
        return '', 0
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    cur_fd = root_fd
    leaf_fd = -1
    try:
        for seg in segs[:-1]:
            nxt_fd = os.open(seg, dir_flags, dir_fd=cur_fd)
            if cur_fd != root_fd:
                os.close(cur_fd)
            cur_fd = nxt_fd
        leaf_fd = os.open(segs[-1], file_flags, dir_fd=cur_fd)
        info = os.fstat(leaf_fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size <= 0:
            return '', 0
        data = os.read(leaf_fd, min(max_bytes, info.st_size))
        return data.decode('utf-8', 'replace'), len(data)
    except OSError:
        return '', 0
    finally:
        if leaf_fd >= 0:
            try:
                os.close(leaf_fd)
            except OSError:
                pass
        if cur_fd != root_fd:
            try:
                os.close(cur_fd)
            except OSError:
                pass


def read_contained_regular_target(raw_path: str, cwd: str, max_bytes: int = MAX_SCAN_BYTES) -> str:
    opened = open_workspace_root(cwd)
    if opened is None:
        return ''
    root_fd, cwd_real, cwd_lex = opened
    try:
        text, _ = _read_from_pinned_root(raw_path, root_fd, cwd_real, cwd_lex, max_bytes)
        return text
    finally:
        try:
            os.close(root_fd)
        except OSError:
            pass


def detect_hazards(
    paths: list[str] | tuple[str, ...],
    tool_name: str | None,
    tool_input: object,
    cwd: str,
) -> list[str]:
    if is_disabled():
        return []
    chunks: list[str] = []
    edit_text = extract_edit_text(tool_name, tool_input)
    if edit_text:
        chunks.append(edit_text)
    disk_budget = MAX_SCAN_BYTES
    path_contract_hit = False
    opened = open_workspace_root(cwd)
    try:
        for raw in paths[:8]:
            if not isinstance(raw, str) or not raw:
                continue
            if _CONTRACT_SCHEMA_PATH_RE.search(raw.replace('\\', '/')):
                path_contract_hit = True
            if opened is not None and disk_budget > 0:
                sep = 1 if chunks and len(chunks) > (1 if edit_text else 0) else 0
                allow = disk_budget - sep
                if allow <= 0:
                    disk_budget = 0
                    continue
                root_fd, cwd_real, cwd_lex = opened
                content, raw_bytes = _read_from_pinned_root(raw, root_fd, cwd_real, cwd_lex, allow)
                if content and raw_bytes > 0:
                    chunks.append(content)
                    disk_budget = max(0, disk_budget - sep - raw_bytes)
    finally:
        if opened is not None:
            try:
                os.close(opened[0])
            except OSError:
                pass
    combined = '\n'.join(chunks)
    matched: list[str] = []
    for tag, pattern, _ in HAZARD_SPECS:
        if tag == 'contract_schema' and path_contract_hit:
            matched.append(tag)
            continue
        if combined and pattern.search(combined):
            matched.append(tag)
    return matched


def pack_micro_cards(tags: list[str] | tuple[str, ...], max_bytes: int = MAX_CARD_BYTES) -> tuple[str, list[str]]:
    packed_lines: list[str] = []
    delivered: list[str] = []
    used = 0
    for tag in tags:
        card = _CARD_BY_TAG.get(tag)
        if not card or tag in delivered:
            continue
        card_bytes = len(card.encode('utf-8'))
        sep = 1 if packed_lines else 0
        if used + sep + card_bytes <= max_bytes:
            packed_lines.append(card)
            delivered.append(tag)
            used += sep + card_bytes
        elif not packed_lines and max_bytes > 0:
            trimmed = _truncate_utf8(card, max_bytes, rstrip=True)
            if trimmed:
                packed_lines.append(trimmed)
                delivered.append(tag)
            break
    return '\n'.join(packed_lines), delivered


def render_micro_cards(tags: list[str] | tuple[str, ...]) -> str:
    rendered, _ = pack_micro_cards(tags, MAX_CARD_BYTES)
    return rendered
