#!/usr/bin/env python3
"""Decide the daily post-challenge test exception. Run only on trusted tests."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def challenge(candidate, receipts):
    path = candidate.git_dir / receipts.DIRECTORY
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        receipt = receipts.read(fd)
    finally:
        os.close(fd)
    head = receipt.get("head")
    require(receipt.get("mode") == "challenge" and receipt.get("status") in ("passed", "findings")
            and receipt.get("worktree_clean") is True and (
                (receipt.get("runner") == "review_diff" and receipt.get("host") == "local"
                 and receipt.get("candidate_digest") == hashlib.sha256((str(head) + "\0").encode()).hexdigest())
                or ("runner" not in receipt and "host" not in receipt and receipt.get("candidate_sha256")))
            and isinstance(head, str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", head),
            "missing clean local challenge")
    return head


def addition(old, new):
    """Require byte identity after removing one new, standalone final assertion."""
    lines = new.splitlines(keepends=True)
    tree = ast.parse(new)
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or cls.decorator_list:
            continue
        if [ast.unparse(base) for base in cls.bases] != ["unittest.TestCase"]:
            continue
        for test in cls.body:
            if not (isinstance(test, ast.FunctionDef) and test.name.startswith("test_")
                    and not test.decorator_list and len(test.body) >= 2):
                continue
            last = test.body[-1]
            if last.lineno != last.end_lineno or last.lineno <= test.body[-2].end_lineno:
                continue
            line = last.lineno
            if b"".join(lines[:line-1] + lines[line:]) != old:
                continue
            call = last.value if isinstance(last, ast.Expr) else None
            require(isinstance(call, ast.Call) and ast.unparse(call.func) == "self.assertEqual"
                    and not call.keywords and len(call.args) == 2
                    and isinstance(call.args[0], ast.Name) and isinstance(call.args[1], ast.Constant),
                    "unsupported assertion")
            # A continuation or a different parse of the old text is not an insertion.
            test.body.pop()
            require(ast.dump(tree) == ast.dump(ast.parse(old)), "other syntax changed")
            return cls.name, test.name, line, call.args[0].id
    raise ValueError("not a proven assertion addition")


def check_delta(git, base, head):
    git.raw("merge-base", "--is-ancestor", base, head)
    delta = git.raw("diff-tree", "-r", "--no-commit-id", "--no-abbrev", "--no-renames",
                    "--raw", "-z", base, head, "--")
    fields = delta.split(b"\0")
    require(len(fields) == 3 and re.fullmatch(rb"(?:[\w-]+/)*test_\w+\.py", fields[1]),
            "expected one existing unittest module")
    before, after, old, new, status = fields[0].split()
    require(before == b":" + after and before in (b":100644", b":100755") and status == b"M",
            "test type or mode changed")
    path = os.fsdecode(fields[1])
    sources = []
    for oid in (old, new):
        require(int(git.out("cat-file", "-s", oid.decode())) <= 1024 * 1024, "test module too large")
        sources.append(git.raw("cat-file", "blob", oid.decode()))
    return path, *addition(*sources)


def exercise(path, cls, method, line, variable):
    """In a fresh interpreter, observe the real unittest call and its outcome."""
    import unittest
    sys.path.insert(0, os.getcwd())
    suite = unittest.TestLoader().discover(str(Path(path).parent), pattern=Path(path).name)
    target = str(Path(path).resolve())
    observed = []
    assertion = unittest.TestCase.assertEqual.__code__

    def observe(frame, event, arg):
        if event != "call" or frame.f_code is not assertion:
            return
        caller = frame.f_back
        obj = frame.f_locals["self"]
        if (caller.f_code.co_filename == target and caller.f_lineno == int(line)
                and caller.f_code.co_name == method and type(obj).__name__ == cls
                and obj._testMethodName == method and variable in caller.f_locals
                and caller.f_locals[variable] is frame.f_locals["first"]
                and type(frame.f_locals["first"]) in (int, str, bool, float, bytes, type(None))):
            observed.append(obj)

    class Result(unittest.TestResult):
        passed = []

        def addSuccess(self, test):
            self.passed.append(test)
            super().addSuccess(test)

    result = Result()
    sys.setprofile(observe)
    try:
        suite.run(result)
    finally:
        sys.setprofile(None)
    require(result.wasSuccessful() and not result.skipped and not result.expectedFailures
            and len(observed) == 1 and any(test is observed[0] for test in result.passed),
            "unconfirmed execution")
    print("assertion passed")


def decide(cwd, run):
    import review_diff as review

    require(run, "no trusted test run")
    candidate = review.Candidate.bind(cwd, "HEAD", snapshot=True)
    git, head = candidate.git, candidate.head
    base = challenge(candidate, review.receipts)
    require(not git.raw("status", "--porcelain", "--untracked-files=all"), "dirty candidate")
    path, cls, method, line, variable = check_delta(git, base, head)
    with tempfile.TemporaryDirectory() as folder:
        candidate.materialize(Path(folder), time.monotonic() + 60)
        cmd = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
               "--exercise", path, cls, method, str(line), variable]
        result = subprocess.run(cmd, cwd=folder, timeout=60, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        require(result.returncode == 0 and result.stdout == b"assertion passed\n", "test run unproven")
    require(git.out("rev-parse", "HEAD") == head and challenge(candidate, review.receipts) == base
            and not git.raw("status", "--porcelain", "--untracked-files=all"), "candidate moved")
    return {"review_required": False, "challenged": base, "head": head, "test": f"{path}:{cls}.{method}"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", type=os.path.realpath, default=".")
    parser.add_argument("--run", action="store_true", help="execute trusted local unittest code")
    parser.add_argument("--exercise", nargs=5, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.exercise:
        exercise(*args.exercise)
        sys.exit(0)
    # The isolated test process must never inherit the installed skill's
    # modules or search path in place of the candidate's own imports.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import review_diff as review

    try:
        decision = decide(args.cwd, args.run)
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError, review.DiffExpired, RecursionError) as exc:
        decision = {"review_required": True, "reason": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}
    print(json.dumps(decision))
    sys.exit(int(decision["review_required"]))
