# Egress secret patterns: part of review_gate.py, not a module of its own.
#
# review_gate.py reads this file by path and runs it in its own namespace
# (CONTROLLER_PARTS there), so these names are attributes of the controller and
# review_diff.py reads them from it. Names used from the controller: re.
# No module docstring here: it would replace the controller's __doc__, which
# is its --help description.

from __future__ import annotations


# High-signal credential patterns for the non-Claude egress tripwire. Precision
# over recall by design: a false positive blocks a legitimate review, so these
# target machine-detectable credential material only. Broad semantic
# confidentiality -- a named person tied to a judgment, customer/vendor nouns,
# unannounced strategy -- is NOT covered here and stays operator-owned per the
# Diff Confidentiality prose in SKILL.md and the product-rd artifact-egress gate.
EGRESS_SECRET_PATTERNS: tuple[tuple[str, "re.Pattern[bytes]"], ...] = (
    ("private_key", re.compile(rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
    ("aws_access_key_id", re.compile(rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    (
        "github_token",
        re.compile(rb"\b(?:gh[posru]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    ),
    # Named-prefix form allows the token's -/_ (the sk-proj-/svcacct-/admin-
    # prefix is a strong signal); the legacy form is alphanumeric-only so an
    # ordinary hyphen-separated config-name slug cannot match.
    (
        "openai_api_key",
        re.compile(
            rb"\bsk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}|\bsk-[A-Za-z0-9]{20,}"
        ),
    ),
    ("slack_token", re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("slack_webhook", re.compile(rb"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]{40,}")),
    ("google_api_key", re.compile(rb"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("stripe_secret_key", re.compile(rb"\b[sr]k_(?:live|test)_[A-Za-z0-9]{20,}\b")),
    (
        "jwt",
        re.compile(
            rb"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
        ),
    ),
    ("credentialed_url", re.compile(rb"[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:[^/\s:@]+@")),
)

# Generic `secret = "value"` assignment, minus obvious placeholders. This one
# trades a little precision for coverage of hand-written credentials that match
# no vendor prefix.
_SECRET_ASSIGNMENT = re.compile(
    rb"(?i)(?:pass(?:word|wd)?|secret|api[_-]?key|access[_-]?token|auth[_-]?token"
    rb"|client[_-]?secret|private[_-]?key)"
    rb"[\"' ]*[:=][ ]*(['\"])(?P<value>[^'\"\n]{8,})\1"
)
_SECRET_ASSIGNMENT_PLACEHOLDER_PREFIXES = (
    b"<",
    b"${",
    b"{{",
    b"your_",
    b"your-",
    b"example",
    b"changeme",
    b"change_me",
    b"redacted",
    b"placeholder",
    b"xxx",
    b"****",
    b"...",
)
_SECRET_ASSIGNMENT_PLACEHOLDERS = frozenset(
    {
        b"password",
        b"secret",
        b"token",
        b"changeme",
        b"none",
        b"null",
        b"test",
        b"dummy",
        b"replaceme",
        b"todo",
        b"undefined",
    }
)


def scan_egress_secrets(packet: bytes) -> list[str]:
    """Return sorted, de-duplicated credential categories found in a packet.

    Used only to decide whether a non-Claude reviewer needs explicit egress
    approval: a clean packet may egress automatically, a hit requires
    ``--allow-fallback-egress``. See ``EGRESS_SECRET_PATTERNS`` for the
    precision-over-recall contract and its deliberate scope limits.
    """

    hits: set[str] = set()
    for category, pattern in EGRESS_SECRET_PATTERNS:
        if pattern.search(packet):
            hits.add(category)
    for match in _SECRET_ASSIGNMENT.finditer(packet):
        normalized = match.group("value").strip().lower()
        if not normalized or normalized in _SECRET_ASSIGNMENT_PLACEHOLDERS:
            continue
        if normalized.startswith(_SECRET_ASSIGNMENT_PLACEHOLDER_PREFIXES):
            continue
        hits.add("secret_assignment")
    return sorted(hits)
