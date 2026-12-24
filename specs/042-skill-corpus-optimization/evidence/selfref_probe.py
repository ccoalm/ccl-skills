import re,sys
rows=[];fence=False
for n,line in enumerate(open(sys.argv[1]+"/"+"skills/skill-extraction-workflow/references/source-register.md",encoding='utf-8'),1):
    if line.strip().startswith("```"): fence=not fence; continue
    if fence or not line.startswith("|"): continue
    m=re.search(r"(?<!`)firing-path:\s*([^|;]*)",line)
    if not m: continue
    locs=[l.strip() for l in re.split(r",(?=\s*(?:file|command):)",m.group(1)) if l.strip().startswith(("file:","command:"))]
    cols=[c.strip() for c in line.strip().strip("|").split("|")]
    rows.append((n,locs,cols[4] if len(cols)>4 else ""))
EXEC=(".sh",".py",".rb")
def ext(t):
    t=t.split("#",1)[0]; b=t.rsplit("/",1)[-1]
    return "."+b.rsplit(".",1)[-1] if "." in b else "(none)"
def tgt(l): return l.split(":",1)[1].split("#",1)[0].lstrip("./")
cand=0
for n,locs,ev in rows:
    evp=[p.lstrip("./") for p in re.findall(r"`([^`]*?\.(?:md|rb|sh|py))`",ev)]
    ks=set()
    for l in locs:
        t=tgt(l)
        if l.startswith("command:") or ext(t) in EXEC: ks.add("exec")
        elif ext(t)==".md": ks.add("selftext" if any(t==e or t.endswith("/"+e) for e in evp) else "othertext")
        else: ks.add("other")
    if ks=={"selftext"}: cand+=1
print("corrected 自指(全部定位符指向本行落地文本):",cand,"/",len(rows))
# The condition (corrected in 042): count a row when *all* its firing-path locators point at the text the row itself landed in.
#   - A command: target, or a file: target ending in .sh/.py/.rb, is executable. By keep (a) it is a valid firing point. Not counted.
#   - A .md target that also appears in the row's Evidence column points at the row's own text. Counted.
#   - A .md target that is not in the Evidence column points at other text, perhaps another skill's closeout row. Not counted.
# For the difference from 041's `d2_strict.py`, see control-legs-out.txt. That version asks whether the target is one of the files
# in the Evidence column. It also counts an executable that is merely listed there, so it does not react when the 13 rows are repaired.
