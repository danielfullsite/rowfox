"""Approximate per-object contributions from a link.exe map, including aliases.

This is attribution, not an additive exact size model: gaps, padding, ICF
aliases and unlabelled ranges are not reliably assigned to object files.
"""
import collections, re
from pathlib import Path

def report(path):
    text=Path(path).read_text(encoding="utf-8",errors="replace")
    rows=collections.defaultdict(set)
    for line in text.splitlines():
        m=re.match(r"^\s*([0-9A-Fa-f]{4}):([0-9A-Fa-f]{8,16})\s+\S+\s+[0-9A-Fa-f]{8,16}\s+(.*)$",line)
        if not m:continue
        sec,offset,tail=m.groups()
        obj=tail.split()[-1] if tail.split() else ""
        if not obj.lower().endswith((".obj",".o")):continue
        rows[(int(sec,16),int(offset,16))].add(obj)
    sizes=collections.Counter();aliases=0
    ordered=sorted(rows)
    for (sec,start),(nsec,end) in zip(ordered,ordered[1:]):
        if sec!=nsec:continue
        owners=rows[sec,start]
        if len(owners)!=1:aliases+=end-start;continue
        sizes[next(iter(owners))]+=end-start
    print("Approximate map span attribution (not exact object byte sizes):",flush=True)
    print("Map symbols:",len(rows),"ambiguous alias span bytes:",aliases,flush=True)
    print("Top object spans:",sizes.most_common(30),flush=True)
    bylib=collections.Counter()
    for obj,n in sizes.items():bylib[obj.split(":")[0]]+=n
    print("Approximate by-library spans:",bylib.most_common(20),flush=True)
