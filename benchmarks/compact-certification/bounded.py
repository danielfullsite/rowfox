"""Isolated experimental comparison; never modifies the original candidate wheel."""
import json, random, statistics, subprocess, sys, time, os, hashlib
from pathlib import Path
src=Path(sys.argv[1]).resolve();work=Path(sys.argv[2]).resolve();work.mkdir()
here=src/"benchmarks/compact-native"
sys.path.insert(0,str(here))
from matrix import env,large_files
def run(cmd):
    p=subprocess.run([str(x) for x in cmd],capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stdout+"\n"+p.stderr)
    return p.stdout
assert run(["git","-C",src,"rev-parse","HEAD"]).strip()=="a6a8789cf5b6c4291e39d38771a4060b72e74c23"
for d,req in [("original",["rowfox==0.7.8"]),("dd",["deepdiff==8.5.0","orderly-set==5.5.0"])]:
    print(run([sys.executable,"-m","pip","download","--no-deps","--only-binary=:all:","-d",work/d,*req]),flush=True)
old=next((work/"original").glob("*.whl"))
print(run([sys.executable,here/"build_balanced.py",old,work/"candidate"]),flush=True)
cand=next((work/"candidate").glob("*.whl"))
methods={"original":env(work,"original-env",[old]),"candidate":env(work,"candidate-env",[cand]),"bounded":env(work,"bounded-env",[cand]),"deepdiff":env(work,"deepdiff-env",list((work/"dd").glob("*.whl")))}
gate=Path(run([methods["bounded"],"-I","-c","import rowfox.gate; print(rowfox.gate.__file__)"]).strip())
text=gate.read_text();base=text.index("def _read(");end=text.index("\ndef _portable_aligned",base)
source=(src/"rowfox/gate.py").read_text();a=source.index("def _read(");b=source.index("\ndef _portable_aligned",a)
assert "raw = stream.read(MAX_FILE + 1)" in text[base:end]
assert "raw = stream.read(size + 1)" in source[a:b]
gate.write_text(text[:base]+source[a:b]+text[end:])
print("Isolated _read replacement, before/after",hashlib.sha256(text.encode()).hexdigest(),hashlib.sha256(gate.read_bytes()).hexdigest(),flush=True)
adapter=src/"benchmarks/adoption-challenge/adapters";probe=Path(__file__).with_name("probe.py")
small=work/"small";small.mkdir()
for name,value in [("left",10),("right",11)]:
    (small/(name+".csv")).write_text(f"store,invoice,amount,note\nS,1,{value},x\n")
cases={"tiny":(small/"left.csv",small/"right.csv"),"large":large_files(work/"large",True)}
rng=random.Random(55);data={}
for label,(left,right) in cases.items():
    rows=[];data[label]={"raw":rows}
    for i in range(9 if label=="tiny" else 3):
        order=list(methods);rng.shuffle(order);row={};rows.append(row)
        for m in order:
            t=time.perf_counter_ns();r=json.loads(run([methods[m],"-I",probe,m,adapter,left,right,3]));r["process_wall_ns"]=time.perf_counter_ns()-t
            row[m]=r
        assert row["bounded"]["results"]==row["original"]["results"]==row["candidate"]["results"]
        (work/"bounded-results.json").write_text(json.dumps(data,indent=2))
    data[label]["summary"]={m:{"peak_rss_bytes":statistics.median(x[m]["peak_rss_bytes"] for x in rows),"first_ns":statistics.median(x[m]["work_ns"][0] for x in rows),"warm_ns":statistics.median(statistics.median(x[m]["work_ns"][1:]) for x in rows)} for m in methods}
    (work/"bounded-results.json").write_text(json.dumps(data,indent=2));print(label,json.dumps(data[label]["summary"]),flush=True)
