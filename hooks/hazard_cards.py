#!/usr/bin/env python3
"""Deterministic stack-owner candidate hints and P0/P1 hazard micro-cards.

Advisory only. The scanner reads the edit text the host already put in the hook
payload, never the target file, and every card is fixed text, so a card cannot
carry workspace content. Callers own delivery and deduplication.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True

MAX_SCAN_BYTES = 32 * 1024
MAX_CARD_BYTES = 1200
MAX_CHUNKS = 64

# Kept equal to skills/code-review/scripts/review_gate_profile.py FILE_TYPE_OWNERS
# (hooks/test_skill_loading.py pins the parity).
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

# Edit-text fields across Claude Code, Codex (`command` carries apply_patch),
# OpenCode and the Antigravity bridge (`edit_snippet`).
_TEXT_KEYS = (
    'content', 'new_string', 'newString', 'old_string', 'oldString', 'new_source',
    'edit_snippet', 'patchText', 'patch', 'diff', 'command',
)
_CHUNK_KEYS = ('edits', 'chunks', 'ReplacementChunks')
_CHUNK_TEXT_KEYS = (
    'new_string', 'newString', 'ReplacementContent',
    'old_string', 'oldString', 'TargetContent', 'content',
)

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
    r'\.(?:SetNX|SetArgs|Eval|EvalSha|setnx)\s*\('
    # Bounded gaps keep a long line of near misses linear instead of quadratic.
    r'|\.set\s*\([^)\n]{0,200}\bnx\s*=\s*True\b'
    r'|\bSET\s+\S{1,200}\s+[^\n]{0,200}\bNX\b'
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
)
_BASE_MODEL_RE = re.compile(r'\bBaseModel\b')
_FIELD_CALL_RE = re.compile(r'\bField\s*\(')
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


def candidate_owners(paths) -> list[str]:
    ordered: list[str] = []
    for raw in paths:
        if not isinstance(raw, str) or not raw:
            continue
        for slug in FILE_TYPE_OWNERS.get(Path(raw).suffix.lower(), ()):
            qualified = f'ccl-skills:{slug}'
            if qualified not in ordered:
                ordered.append(qualified)
    return ordered


def truncate_utf8(text: str, max_bytes: int) -> str:
    """Longest prefix of ``text`` whose UTF-8 encoding fits ``max_bytes``."""
    if max_bytes <= 0 or not text:
        return ''
    # Each character encodes to at least one byte, so this slice keeps every fitting
    # prefix and never encodes a multi-megabyte value whole.
    encoded = text[:max_bytes].encode('utf-8', 'replace')
    if len(encoded) <= max_bytes:
        return encoded.decode('utf-8')
    return encoded[:max_bytes].decode('utf-8', 'ignore')


def _chunk_texts(value):
    if isinstance(value, str):
        if len(value) > MAX_SCAN_BYTES:
            # Never parse an oversized string: scan its bounded prefix as raw text.
            yield value
            return
        try:
            value = json.loads(value)
        except ValueError:
            yield value
            return
    if not isinstance(value, list):
        return
    for item in value[:MAX_CHUNKS]:
        if isinstance(item, dict):
            for key in _CHUNK_TEXT_KEYS:
                if isinstance(item.get(key), str):
                    yield item[key]


def extract_edit_text(tool_input) -> str:
    """The payload's edit text joined by newlines, at most ``MAX_SCAN_BYTES`` UTF-8 bytes."""
    if not isinstance(tool_input, dict):
        return ''
    texts = [tool_input.get(key) for key in _TEXT_KEYS]
    for key in _CHUNK_KEYS:
        texts.extend(_chunk_texts(tool_input.get(key)))
    parts: list[str] = []
    budget = MAX_SCAN_BYTES
    for text in texts:
        if not isinstance(text, str) or not text:
            continue
        sep = 1 if parts else 0
        piece = truncate_utf8(text, budget - sep)
        if not piece:
            break
        budget -= sep + len(piece.encode('utf-8'))
        parts.append(piece)
    return '\n'.join(parts)


def _pydantic_field_line(text: str) -> bool:
    """A line where ``Field(`` follows ``BaseModel``: one search per line keeps it linear."""
    for line in text.split('\n'):
        found = _BASE_MODEL_RE.search(line)
        if found and _FIELD_CALL_RE.search(line, found.end()):
            return True
    return False


def detect_hazards(paths, tool_input) -> list[str]:
    """Hazard tags matched by the target paths or the payload's edit text, in spec order."""
    text = extract_edit_text(tool_input)
    path_hit = any(isinstance(p, str) and _CONTRACT_SCHEMA_PATH_RE.search(p.replace('\\', '/'))
                   for p in paths)
    contract_hit = path_hit or bool(text) and _pydantic_field_line(text)
    return [tag for tag, pattern, _ in HAZARD_SPECS
            if (tag == 'contract_schema' and contract_hit) or (text and pattern.search(text))]


def pack_cards(tags, claim=lambda _tag: True, max_bytes: int = MAX_CARD_BYTES) -> str:
    """Cards for ``tags`` joined by newlines within ``max_bytes``, keeping tags ``claim`` accepts.

    ``claim`` runs only for a card that fits, so a tag is never spent on a dropped card.
    The four cards fit the default budget together; truncation is only a backstop.
    """
    lines: list[str] = []
    used = 0
    for tag in dict.fromkeys(tags):
        card = _CARD_BY_TAG.get(tag)
        if not card:
            continue
        sep = 1 if lines else 0
        if used + sep + len(card.encode('utf-8')) > max_bytes:
            if lines:
                continue
            card = truncate_utf8(card, max_bytes).rstrip()
            if not card:
                break
        if claim(tag):
            lines.append(card)
            used += sep + len(card.encode('utf-8'))
    return '\n'.join(lines)
