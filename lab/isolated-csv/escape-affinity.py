import os,platform,csv,io,json,random,tempfile,time,statistics,importlib.util,sys
from pathlib import Path
from unittest.mock import patch
import rowfox
from rowfox import core,_scan as baseline
from lab import rowfox_benchmark as v1
candidate_path=next(Path("../escape2-candidate/rowfox").glob("_scan*.so")).resolve()
spec=importlib.util.spec_from_file_location("trial._scan",candidate_path)
candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
cspec=importlib.util.spec_from_file_location("rowfox.alt_core",Path("../escape2-candidate/rowfox/core.py").resolve())
alt=importlib.util.module_from_spec(cspec);sys.modules[cspec.name]=alt;cspec.loader.exec_module(alt)
def check(a,b,key,mod):
    c=alt if mod is candidate else core
    with patch.object(rowfox,"_scan",mod),patch.object(c,"_text_table",mod.text_table),patch.object(v1,"core",c):
        return v1.rowfox(a,b,key)
def compare(a,b,key,expected):
    assert check(a,b,key,baseline)==expected
    assert check(a,b,key,candidate)==expected
def pair(a,b,key,expected,trials=7):
    ts={"main":[],"candidate":[]}
    for i in range(-1,trials):
        for name,mod in ([("main",baseline),("candidate",candidate)] if i%2 else [("candidate",candidate),("main",baseline)]):
            start=time.perf_counter_ns();result=check(a,b,key,mod);ms=(time.perf_counter_ns()-start)/1e6
            assert result==expected
            if i>=0:ts[name].append(ms)
    return {"samples_ms":ts,"ratio":statistics.median(ts["main"])/statistics.median(ts["candidate"])}
out={"affinity":sorted(os.sched_getaffinity(0)),"platform":platform.platform(),"candidate_sha256":v1.sha(candidate_path.read_bytes()),"candidate_source_sha256":v1.sha(Path("../escape2-candidate/rowfox/text_tables.hpp").read_bytes()),"base_binary_sha256":v1.sha(Path(baseline.__file__).read_bytes()),"controls":0,"cases":[]}
with tempfile.TemporaryDirectory() as tmp:
    a,b=[Path(tmp)/(x+".json") for x in ("a","b")]
    rng=random.Random(1337)
    chars=['a','b','"','\\','\n','\r','\t','\b','\f','é','中']
    for count in (1,5,30,100):
        for i in range(20):
            rows=[{"id":str(j),"value":"".join(rng.choices(chars,k=20)),"other":"".join(rng.choices(chars,k=10))} for j in range(count)]
            right=[dict(r) for r in rows]
            for r in right[::2]:r["value"]+="\n\"\\"
            if count>1:rng.shuffle(right)
            v1.write(a,rows);v1.write(b,right)
            expected=v1.report(rows,right,"id",list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
            compare(a,b,"id",expected)
            native=candidate.json_canonical_escape_changes(a.read_bytes(),b.read_bytes(),b"id")
            assert native is not None
            out["controls"]+=1
    for raw in [b'[{"id":"1","v":"a\\u0022b"}]',b'[{"id":"1","v":"a\\/b"}]',b'[{"id":"\\u0031","v":"a"}]',b'[{"id":"1","\\u0076":"a"}]',b'[{"id":"1","v":"a\\q"}]',b'[{"id":"1","v":"a\\\\\u0022b"}]',b'[{"id":"1","v":"a","\\u0076":"b"}]',b'[{"id":"1","v":"a\n"}]']:
        a.write_bytes(raw);b.write_bytes(raw)
        expected=v1.rowfox(a,b,"id",True)
        compare(a,b,"id",expected)
        out["controls"]+=1
    # Fixed complete v0.1 JSON arm, including invalid duplicate-key cases.
    for name,key,digest in v1.DATASETS:
        rows=v1.load(Path("../rowfox-work/fixtures"),name,key,digest)
        for order in ("ordered","shuffled"):
            for scenario in v1.SCENARIOS:
                right=v1.mutate(rows,key,scenario,order)
                v1.write(a,rows);v1.write(b,right)
                expected={"status":"INVALID"} if scenario=="duplicate-key" else v1.report(rows,right,key,list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                out["cases"].append({"id":f"{name}/json/{order}/{scenario}",**pair(a,b,key,expected,31)})
    # Larger holdout fixed VIX and airports.
    for name,key,digest in v1.DATASETS[1:]:
        raw=(Path("../rowfox-work/fixtures")/(name+"0.csv")).read_bytes();assert v1.sha(raw)==digest
        rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
        if name=="airport-codes":rows=random.Random(1401).sample(rows,20000)
        rows.sort(key=lambda r:r[key])
        for order in ("ordered","shuffled"):
            for scenario in ("same","edit-100","mixed"):
                right=v1.mutate(rows,key,scenario,order);v1.write(a,rows);v1.write(b,right)
                expected=v1.report(rows,right,key,list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                result=pair(a,b,key,expected,11)
                case={"id":f"large/{name}/json/{order}/{scenario}",**result};out["cases"].append(case)
                print(case["id"],round(case["ratio"],3),flush=True)
Path("escape2-affinity-results.json").write_text(json.dumps(out,indent=2)+"\n")
regular=[c["ratio"] for c in out["cases"] if not c["id"].startswith("large")]
print("controls",out["controls"],"cases",len(out["cases"]),"ordinary median",statistics.median(regular),"min",min(regular),"below .95",sum(x<.95 for x in regular))
