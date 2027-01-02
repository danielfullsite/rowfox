"""Audit committed 0.7.8 published medians and counts; never rerun timing."""
import json
import statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(path):
    return json.loads((ROOT/path).read_text())
history=read("lab/history/v0.7.8-wheel.json")
formats=read("lab/formats/v0.7.8-wheel.json")
cases=[]
def add(label,record,counted=True):
    samples=record.get("samples_ms",record.get("ms"))
    medians=record["median_ms"]
    assert set(samples)==set(medians)
    for name,values in samples.items():
        assert values and all(isinstance(x,(int,float)) and x>0 for x in values)
        assert abs(statistics.median(values)-medians[name])<.0011,(label,name)
    own="gate" if "gate" in medians else "rowfox"
    nearest=min(v for k,v in medians.items() if k!=own)
    ratio=nearest/medians[own]
    cases.append((label,ratio,counted))
for name,record in history["pairs"].items(): add("CSV "+name,record)
for name,record in [("WTI",formats["wti"]),*formats["extra"].items()]:
    if name=="versions": continue
    for kind in ("json","xlsx"): add(kind.upper()+" "+name,record[kind])
for name in ("historical","shuffled","edited"):
    add("JSON S&P "+name,formats["sensitivity"][name],name!="historical")
counted=[r for _,r,c in cases if c]
assert len(counted)==14 and sum(r>1 for r in counted)==14 and sum(r>3 for r in counted)==7
for label,ratio,count in cases:
    print(f"{label}: {ratio:.2f}x"+("" if count else " (repeat control; excluded)"))
print("PASS: 14 distinct release scenarios; 14 lowest medians; 7 above 3x; 7 not above 3x.")
print("Evidence consistency only; not a fresh performance benchmark or independent certification.")
