"""Local paired A/A/B screen of the separate canonical-escape extension."""
import csv,io,json,random,tempfile,time,statistics,importlib.util,sys,os,platform
from pathlib import Path
import rowfox
from rowfox import core
from lab import rowfox_benchmark as v1
root=Path("../escape-isolated-candidate/rowfox").resolve()
spec=importlib.util.spec_from_file_location("rowfox._escapescan",next(root.glob("_escapescan*.so")))
ext=importlib.util.module_from_spec(spec);spec.loader.exec_module(ext)
rowfox._escapescan=ext
cs=importlib.util.spec_from_file_location("rowfox.alt_core",root/"core.py")
alt=importlib.util.module_from_spec(cs);sys.modules[cs.name]=alt;cs.loader.exec_module(alt)
def check(m,a,b,key):
    try:return m.compare_files(a,b,key,[])
    except m.InvalidInput:return {"status":"INVALID"}
def pair(a,b,key,expected,trials,loops):
    samples={k:[] for k in ("base-a","base-b","candidate")}
    methods={"base-a":core,"base-b":core,"candidate":alt}
    rng=random.Random(871)
    for i in range(-1,trials):
        order=list(methods);rng.shuffle(order)
        for k in order:
            m=methods[k];st=time.perf_counter_ns()
            for j in range(loops):
                got=check(m,a,b,key)
            ms=(time.perf_counter_ns()-st)/1e6/loops
            assert got==expected,(a,b,key,k)
            if i>=0:samples[k].append(ms)
    return {"samples_ms":samples,"ratio":statistics.median(samples["base-a"])/statistics.median(samples["candidate"]),
            "aa_ratio":statistics.median(samples["base-a"])/statistics.median(samples["base-b"])}
out={"protocol":"A/A/B random within each block; identical primary extension; separate canonical fallback; raw timing; no result promotion","affinity":sorted(os.sched_getaffinity(0)),"platform":platform.platform(),"files":{p.name:v1.sha(p.read_bytes()) for p in root.iterdir() if p.name in ("core.py","_scan.cpp","canonical_escape_tables.hpp","json_escape_scan.cpp") or p.name.endswith(".so")},"controls":0,"cases":[]}
with tempfile.TemporaryDirectory() as tmp:
    a,b=[Path(tmp)/(x+".json") for x in ("a","b")]
    rng=random.Random(1337)
    chars=['a','b','"','\\','\n','\r','\t','\b','\f','é','中','😀']
    for count in (1,5,30,100):
        for i in range(40):
            rows=[{"id":str(j),"value":"".join(rng.choices(chars,k=48)),"other":"".join(rng.choices(chars,k=20))} for j in range(count)]
            right=[dict(r) for r in rows]
            for r in right[::2]:r["value"]+="\n\"\\"
            if count>1:rng.shuffle(right)
            v1.write(a,rows);v1.write(b,right)
            expected=v1.report(rows,right,"id",list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
            assert check(core,a,b,"id")==check(alt,a,b,"id")==expected
            assert ext.json_canonical_escape_changes(a.read_bytes(),b.read_bytes(),b"id") is not None
            out["controls"]+=1
    raws=[b'[{"id":"1","v":"a\\u0022b"}]',b'[{"id":"1","v":"a\\/b"}]',b'[{"id":"\\u0031","v":"a"}]',b'[{"id":"1","\\u0076":"a"}]',b'[{"id":"1","v":"a\\q"}]',b'[{"id":"1","v":"a\\\\\\u0022b"}]',b'[{"id":"1","v":"a","\\u0076":"b"}]',b'[{"id":"1","v":"a\n"}]',b'[{"id":"1","v":"\\uD800"}]',b'[{"id":"1","v":"\\u0000"}]',b'[{"id":"1","v":"\\n"},{"id":"\\u0031","v":"x"}]',b'[{"id":"1","v":"\\n"}]x',b'[{"id":"1","v":"\\n\xff"}]']
    for raw in raws:
        a.write_bytes(raw);b.write_bytes(raw)
        assert check(core,a,b,"id")==check(alt,a,b,"id"),raw
        out["controls"]+=1
    for name,key,digest in v1.DATASETS:
        rows=v1.load(Path("../rowfox-work/fixtures"),name,key,digest)
        for order in ("ordered","shuffled"):
            for scenario in v1.SCENARIOS:
                right=v1.mutate(rows,key,scenario,order);v1.write(a,rows);v1.write(b,right)
                expected={"status":"INVALID"} if scenario=="duplicate-key" else v1.report(rows,right,key,list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                out["cases"].append({"id":f"{name}/json/{order}/{scenario}",**pair(a,b,key,expected,21,3)})
        print(name,"small complete",flush=True)
    for name,key,digest in v1.DATASETS[1:]:
        raw=(Path("../rowfox-work/fixtures")/(name+"0.csv")).read_bytes();assert v1.sha(raw)==digest
        rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
        if name=="airport-codes":rows=random.Random(1401).sample(rows,20000)
        rows.sort(key=lambda r:r[key])
        for order in ("ordered","shuffled"):
            for scenario in ("same","edit-100","mixed"):
                right=v1.mutate(rows,key,scenario,order);v1.write(a,rows);v1.write(b,right)
                expected=v1.report(rows,right,key,list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                c={"id":f"large/{name}/json/{order}/{scenario}",**pair(a,b,key,expected,7,1)}
                out["cases"].append(c);print(c["id"],round(c["ratio"],3),round(c["aa_ratio"],3),flush=True)
Path("escape-isolated-ab-confirmation.json").write_text(json.dumps(out,indent=2)+"\n")
small=[c for c in out["cases"] if not c["id"].startswith("large")]
print("controls",out["controls"],"cases",len(out["cases"]),"ordinary median",statistics.median(c["ratio"] for c in small),"minimum",min(c["ratio"] for c in small),"below .95",sum(c["ratio"]<.95 for c in small),"A/A below .95",sum(c["aa_ratio"]<.95 for c in small))
