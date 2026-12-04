"""The worktree's review receipt, written by both review runners.

`<git-dir>/ccl-code-review/last-review.json` records the last review of this
worktree. The packet controller (review_gate.py) and the diff-first runner
(review_diff.py) write it through `update()`, under one lock on the receipt
directory; the pull-request reminder hook and the continuation checkpoint
read it. One rule decides what a run's outcome does to it:

- a verdict (`passed` or `findings`) replaces it;
- a run that may hide a finding replaces it too, so an earlier pass on the
  same HEAD cannot stand;
- a run that failed for reasons unrelated to the change (`keep_verdict`)
  leaves an earlier verdict in place.

The receipt carries the chain fields the continuation checkpoint reads:
`conclusive_runs` (formal conclusive review and challenge runs; a caller that
counts adds to it, the others carry it) and `first_recorded_at`.

Each caller opens the receipt directory its own way and records its own
fields. Loaded by path, never imported by name; standard library only.
"""
import fcntl
import json
import os
import secrets
import stat
import time
from typing import Optional

DIRECTORY = "ccl-code-review"
FILE = "last-review.json"
LIMIT = 1024 * 1024  # bytes read from a prior receipt
LOCK_WAIT = 30  # default seconds to wait for the directory lock
VERDICTS = ("passed", "findings")
COUNTED_MODES = ("review", "challenge")


class ReceiptLocked(OSError):
    """The receipt directory's lock stayed held; the receipt was not updated."""


def read(dir_fd: int) -> dict:
    """The current receipt, or {} when it is missing, a link, not a regular
    file, larger than LIMIT or not a JSON object. Opened without blocking, so
    a FIFO cannot hold the caller back."""
    try:
        fd = os.open(FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except OSError:
        return {}
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return {}
        data = os.read(fd, LIMIT + 1)
    except OSError:
        return {}
    finally:
        os.close(fd)
    if len(data) > LIMIT:
        return {}
    try:
        value = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def _count(value) -> Optional[int]:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _stamp(value) -> Optional[str]:
    if not isinstance(value, str) or not value or not value.isprintable():
        return None
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return value


def _verdict(receipt: dict) -> bool:
    # A receipt with no status is a legacy packet receipt: the controller only
    # ever recorded verdicts and completions.
    return receipt.get("mode") in COUNTED_MODES and receipt.get("status") in (*VERDICTS, None)


def chain_fields(prior: dict, new: dict, counts: bool) -> dict:
    """`conclusive_runs` and `first_recorded_at` for `new`, given the receipt it replaces."""
    runs = _count(prior.get("conclusive_runs"))
    if runs is None and "runner" not in prior and "host" not in prior and _verdict(prior):
        # A packet receipt written before the count existed still proves one
        # run. A diff-first receipt (it names its runner and host) never
        # counts: its runs carry the count, and an Orca worker's pass is not
        # formal.
        runs = 1
    if counts and _verdict(new):
        runs = (runs or 0) + 1
    fields = {}
    if runs is not None:
        fields["conclusive_runs"] = runs
    first = (_stamp(prior.get("first_recorded_at")) or _stamp(prior.get("recorded_at"))
             or _stamp(new.get("recorded_at")))
    if first:
        fields["first_recorded_at"] = first
    return fields


def _lock(dir_fd: int, wait: float) -> bool:
    end = time.monotonic() + max(0.0, wait)
    while True:
        try:
            fcntl.flock(dir_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            pass
        left = end - time.monotonic()
        if left <= 0:
            return False
        time.sleep(min(0.05, left))


def _keeps(prior: dict, receipt: dict) -> bool:
    """A verdict this run did not overwrite the result file of."""
    return (prior.get("status") in VERDICTS
            and (receipt.get("result_path") is None or prior.get("result_path") != receipt.get("result_path")))


def update(dir_fd: int, receipt: dict, *, counts: bool, keep_verdict: bool = False,
           wait: Optional[float] = None) -> Optional[dict]:
    """Write `receipt` with its chain fields and return what was written.

    Returns None, writing nothing, when `keep_verdict` is set and the current
    receipt is a verdict this run did not overwrite the result file of.
    Raises ReceiptLocked, leaving the receipt as it is, when the directory
    lock stays held for `wait` seconds (LOCK_WAIT when None; one try at 0):
    a healthy writer holds it for milliseconds, so this is a stuck process,
    and nothing is changed without the lock. Raises OSError when the write
    fails."""
    if not _lock(dir_fd, LOCK_WAIT if wait is None else wait):
        raise ReceiptLocked("the receipt lock stayed held; the receipt was not updated")
    temporary = None
    try:
        prior = read(dir_fd)
        if keep_verdict and _keeps(prior, receipt):
            return None
        written = {k: v for k, v in receipt.items() if k not in ("conclusive_runs", "first_recorded_at")}
        written.update(chain_fields(prior, receipt, counts))
        temporary = f".{FILE}.{os.getpid()}.{secrets.token_hex(8)}"
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dir_fd)
        try:
            # ASCII JSON: a value with a lone surrogate is escaped, never an encoding error.
            data = json.dumps(written, sort_keys=True).encode("ascii") + b"\n"
            while data:
                data = data[os.write(fd, data):]
        finally:
            os.close(fd)
        os.replace(temporary, FILE, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
        temporary = None
        return written
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary, dir_fd=dir_fd)
            except OSError:
                pass
        fcntl.flock(dir_fd, fcntl.LOCK_UN)
