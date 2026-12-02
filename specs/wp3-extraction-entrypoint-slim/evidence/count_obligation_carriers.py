#!/usr/bin/env python3
"""Count where each obligation that left or moved in SKILL.md is carried now.

Derives the row set with governing-chain-diff.py (BASE SKILL.md vs the working
tree), then counts verbatim occurrences of each normalized obligation across
SKILL.md and every reference except the append-only source register. Rows with
zero verbatim carriers are listed with the location of their longest surviving
prefix, so each can be read against its new wording (validation.md section 7);
rows with more than one carrier are listed as possible drift surface.

Usage: count_obligation_carriers.py [--repo DIR] [--base REV]
"""
import argparse
import importlib.util
import pathlib
import subprocess
import sys
from collections import Counter

PKG = "skills/skill-extraction-workflow"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default="origin/main")
    args = parser.parse_args()
    repo = pathlib.Path(args.repo).resolve()
    pkg = repo / PKG
    spec = importlib.util.spec_from_file_location("gcd", pkg / "scripts/governing-chain-diff.py")
    gcd = importlib.util.module_from_spec(spec)
    sys.modules["gcd"] = gcd
    spec.loader.exec_module(gcd)
    before = subprocess.run(
        ["git", "-C", str(repo), "show", f"{args.base}:{PKG}/SKILL.md"],
        capture_output=True, text=True, check=True,
    ).stdout
    after = (pkg / "SKILL.md").read_text(encoding="utf-8")
    raw = {"SKILL.md": after}
    for path in sorted((pkg / "references").glob("*.md")):
        if path.name != "source-register.md":
            raw[path.name] = path.read_text(encoding="utf-8")
    corpus = {name: gcd.normalize(text) for name, text in raw.items()}

    def survivor(text: str) -> str:
        for size in range(min(len(text), 120), 19, -5):
            prefix = text[:size]
            for name, body in raw.items():
                at = body.find(prefix)
                if at != -1:
                    return f"{name}:{body.count(chr(10), 0, at) + 1} (prefix {size} chars)"
        return "no prefix of 20+ chars found"
    rows = gcd.derive_row_set(before, after)
    dist: Counter[int] = Counter()
    zero, multi = [], []
    for row in rows:
        key = gcd.normalize(row.text)
        hits = {name: text.count(key) for name, text in corpus.items() if key in text}
        total = sum(hits.values())
        dist[total] += 1
        if total == 0:
            zero.append((key, survivor(row.text.strip())))
        elif total > 1:
            multi.append((key, hits))
    print(f"rows={len(rows)} carriers={dict(sorted(dist.items()))}")
    for index, (key, where) in enumerate(zero, 1):
        print(f"ZERO#{index:02d} {where} | {key[:100]}")
    for key, hits in multi:
        print(f"MULTI {key[:80]} {hits}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
