#!/usr/bin/env python3
"""042: reproduce defect 1 (`dormant` defined as zero search hits cannot be satisfied) on the current tree.

Main leg: run a repository-wide `git grep -F` for the anchor text of every `file:` locator in the
     register and count the anchors with zero hits. Version 1 of the 039 rules defined `dormant` as
     zero hits; if every real anchor matches, that definition cannot be satisfied.
Control leg: two made-up anchors that must return 0. A check that cannot return zero cannot tell
     anything apart, and its "0 anchors with zero hits" would prove nothing.
Exit: 0 = both legs as expected (defect 1 reproduced); non-zero = unexpected result or failed scan.
"""
import re, subprocess, sys, os
root = sys.argv[1] if len(sys.argv) > 1 else "."
reg = os.path.join(root, "skills/skill-extraction-workflow/references/source-register.md")
anchors, fence = [], False
for line in open(reg, encoding="utf-8"):
    if line.strip().startswith("```"): fence = not fence; continue
    if fence or not line.startswith("|"): continue
    m = re.search(r"(?<!`)firing-path:\s*([^|;]*)", line)
    if not m: continue
    for loc in re.split(r",(?=\s*(?:file|command):)", m.group(1)):
        loc = loc.strip()
        if loc.startswith("file:") and "#" in loc:
            a = loc.split("#", 1)[1].strip()
            if len(a) >= 8: anchors.append(a)
def hits(pat):
    r = subprocess.run(["git", "-C", root, "grep", "-cF", "--", pat],
                       capture_output=True, text=True)
    if r.returncode >= 2: return None
    return sum(int(x.rsplit(":", 1)[1]) for x in r.stdout.strip().split("\n") if ":" in x)
rc = 0
scanned = [(a, hits(a)) for a in anchors]
failed = [a for a, h in scanned if h is None]
zero = [a for a, h in scanned if h == 0]
print(f"  实腿  锚数={len(anchors)} 扫描失败={len(failed)} 零命中={len(zero)}")
if failed or zero != []:
    print("  FAIL  期望：扫描失败=0 且零命中=0"); rc = 1
else:
    print("  PASS  每个真实锚都至少命中一次——`休眠`=零命中 不可满足")
# Put the control anchors together at run time. As literals they would match themselves
# through `git grep -F` as soon as Git tracks this file, and the control leg would stay red.
# That is the very rule this probe demonstrates: a rule's own text always matches. An
# independent review found that the probe had been caught by it, and that the PASS output in
# the tree was a false green from before the file was tracked.
ctl = ["".join(["ZZZ-anch", "or-that-cannot", "-exist-042"]),
       "".join(["另一条不可能", "存在的锚文", "本-042"])]
bad = [(c, hits(c)) for c in ctl if hits(c) != 0]
if bad:
    print(f"  FAIL  对照腿：合成锚未返回 0 -> {bad}，检查无鉴别力"); rc = 1
else:
    print("  PASS  对照腿：合成锚返回 0，检查确有鉴别力")
print("anchor_zero_hit_reproduced: 缺陷 #1 未闭合" if rc == 0 else "anchor_zero_hit_probe_FAILED")
sys.exit(rc)
