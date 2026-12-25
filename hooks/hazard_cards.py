#!/usr/bin/env python3
"""Deterministic stack-owner candidate hints and P0/P1 hazard micro-cards.

Advisory only. The scanner reads the edit text the host already put in the hook
payload, never the target file, and every card is fixed text, so a card cannot
carry workspace content. Callers own delivery and deduplication.
"""
from __future__ import annotations

import json
import os
import stat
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
SCRIPT_SUFFIXES = ('.ts', '.tsx', '.js', '.jsx', '.mts', '.cts', '.cjs', '.mjs')
# Any one of these is a suitable skill for a script file whose stack is unknown.
SCRIPT_OWNERS = ('typescript-dev', 'nodejs-service-dev', 'web-react-dev', 'app-cross-platform-dev',
                 'miniapp-product-dev')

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

_FAILURE_RE = re.compile(
    r'\bexcept\b[^:\n]{0,120}:\s*(?:pass\b|\.\.\.)|\bcatch\b[^{\n]{0,120}\{\s*\}'
    r'|\b(?:fetch|requests\.(?:get|post|put|delete|patch)|axios\.\w+|http\.Get)\s*\('
    r'|\b(?:execute|query|exec|system|eval)\s*\([^\n)]{0,200}(?:\+|\$\{|f["\x27])'
)

HAZARD_SPECS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        'concurrency',
        _CONCURRENCY_RE,
        '[ccl-hazard-card:concurrency] Catch task failures. Propagate cancellation and deadlines, '
        'limit fan-out and release locks before waits. Test races and timeouts.',
    ),
    (
        'tx_money_auth',
        _TX_MONEY_AUTH_RE,
        '[ccl-hazard-card:tx_money_auth] Fail closed without actor/tenant scope. Lock and recheck '
        'balances in the write tx. Keep RPC/HTTP/MQ/Redis outside it via outbox. Test rollback.',
    ),
    (
        'retry_idempotency',
        _RETRY_IDEMPOTENCY_RE,
        '[ccl-hazard-card:retry_idempotency] MQ/jobs and write retries are at-least-once. Dedupe '
        'billable/auditable writes via durable keys or state machines, never TTL alone. '
        'Use atomic token compare-delete for Redis locks.',
    ),
    (
        'contract_schema',
        _CONTRACT_SCHEMA_TEXT_RE,
        '[ccl-hazard-card:contract_schema] Preserve field and enum identities. Add optional fields. '
        'Regenerate stubs and migrations from source. Check index prefixes and rollback.',
    ),
    (
        'failure_timeout',
        _FAILURE_RE,
        '[ccl-hazard-card:failure_timeout] Surface errors, bound calls '
        'with deadlines, parameterize SQL and commands. Test timeouts.',
    ),
)
_CARD_BY_TAG = {tag: text for tag, _, text in HAZARD_SPECS}


UNREADABLE_STACK = ''


def _package_owner(raw, root):
    """The runtime skill the nearest package.json names, None when it names none.

    UNREADABLE_STACK when a manifest or path could not be inspected. Walks lexical
    parents from a pinned root. Never retry a rejected component by pathname.
    """
    try:
        base = Path(root)
        parts = (base / raw).parent.relative_to(base).parts
        if '..' in parts or len(parts) > 64:
            return UNREADABLE_STACK
        flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
        dirs = [os.open(base, flags | os.O_DIRECTORY)]
        try:
            for part in parts:
                try:
                    dirs.append(os.open(part, flags | os.O_DIRECTORY, dir_fd=dirs[-1]))
                except FileNotFoundError:
                    break
            for parent in reversed(dirs):
                try:
                    fd = os.open('package.json', flags, dir_fd=parent)
                except FileNotFoundError:
                    continue
                with os.fdopen(fd, 'rb') as stream:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SCAN_BYTES:
                        return UNREADABLE_STACK
                    data = json.loads(stream.read(MAX_SCAN_BYTES))
                deps = {name for key in ('dependencies', 'devDependencies', 'peerDependencies')
                        for name in data.get(key, {}) if isinstance(data.get(key), dict)}
                if deps & {'react-native', 'expo'}:
                    return 'app-cross-platform-dev'
                if deps & {'react', 'react-dom', 'next'}:
                    return 'web-react-dev'
                if deps & {'express', 'fastify', 'koa', '@nestjs/core', 'hapi', '@hapi/hapi'}:
                    return 'nodejs-service-dev'
                return None
        finally:
            for directory in dirs:
                os.close(directory)
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return UNREADABLE_STACK


def candidate_owners(paths, root=None) -> list[str]:
    ordered: list[str] = []
    for raw in paths:
        if not isinstance(raw, str) or not raw:
            continue
        suffix = Path(raw).suffix.lower()
        slugs = FILE_TYPE_OWNERS.get(suffix, ())
        if root and suffix in SCRIPT_SUFFIXES:
            stack = _package_owner(raw, root)
            if stack:
                slugs = tuple(s for s in slugs if s != 'web-react-dev') + (stack,)
        for slug in slugs:
            qualified = f'ccl-skills:{slug}'
            if qualified not in ordered:
                ordered.append(qualified)
    return ordered


def owners_loaded(paths, loaded, root=None) -> bool:
    """Whether every path has a language or runtime skill for it among ``loaded``.

    One suitable skill is enough: `.ts` accepts the language skill or a runtime
    skill. A package manifest that names the stack narrows the runtime choice; one
    that cannot be read leaves only the language skill, which fits every stack.
    A path with no owner here is never covered. Some hosts load bare names.
    """
    for raw in paths:
        suffix = Path(raw).suffix.lower()
        accepted = FILE_TYPE_OWNERS.get(suffix, ())
        if suffix in SCRIPT_SUFFIXES:
            stack = _package_owner(raw, root) if root else None
            accepted = SCRIPT_OWNERS if stack is None else (stack, 'typescript-dev') + (
                ('miniapp-product-dev',) if stack == 'web-react-dev' else ())
        if not any(slug in loaded or 'ccl-skills:' + slug in loaded for slug in accepted):
            return False
    return True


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
    if 'BaseModel' not in text:
        return False
    for line in text.split('\n'):
        found = _BASE_MODEL_RE.search(line)
        if found and _FIELD_CALL_RE.search(line, found.end()):
            return True
    return False


# Cheap literal prefilters for large edits. Each regex alternative needs a corresponding anchor.
_ANCHORS = {
    'concurrency': ('go', 'errgroup', 'sync.', 'asyncio.', 'Promise.', 'AbortController', 'threading.'),
    'tx_money_auth': ('.', 'FOR', 'amount', 'balance', 'ledger', 'payout', 'refund', 'quota',
                      'entitlement', 'tenant_id', 'authz', 'rbac', 'check_permission'),
    'retry_idempotency': ('.', 'SET', 'idempotenc', 'backoff', 'retry', 'acks_late', 'singleflight', 'dead', 'DLQ'),
    'contract_schema': ('ALTER', 'CREATE', 'DROP', 'op.', 'proto'),
    'failure_timeout': ('except', 'catch', 'fetch', 'requests.', 'axios.', 'http.Get', 'exec', 'query', 'system', 'eval'),
}


def detect_hazards(paths, tool_input) -> list[str]:
    """Hazard tags matched by the target paths or the payload's edit text, in spec order."""
    text = extract_edit_text(tool_input)
    path_hit = any(isinstance(p, str) and _CONTRACT_SCHEMA_PATH_RE.search(p.replace('\\', '/'))
                   for p in paths)
    contract_hit = path_hit or bool(text) and _pydantic_field_line(text)
    return [tag for tag, pattern, _ in HAZARD_SPECS
            if (tag == 'contract_schema' and contract_hit) or (
                text and any(token in text for token in _ANCHORS[tag]) and pattern.search(text))]


def pack_cards(tags, claim=lambda _tag: True, max_bytes: int = MAX_CARD_BYTES) -> str:
    """Cards for ``tags`` joined by newlines within ``max_bytes``, keeping tags ``claim`` accepts.

    ``claim`` runs only for a card that fits, so a tag is never spent on a dropped card.
    The five cards fit the default budget together; truncation is only a backstop.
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
