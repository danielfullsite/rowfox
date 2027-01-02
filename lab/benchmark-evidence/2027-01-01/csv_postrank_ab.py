import os,platform,csv,io,json,random,tempfile,time,statistics,importlib.util,sys
from pathlib import Path
from unittest.mock import patch
import rowfox
from rowfox import core,_scan as baseline
from lab import rowfox_benchmark as v1
candidate_path=next(Path("../csv-postrank-candidate/rowfox").glob("_scan*.so")).resolve()
spec=importlib.util.spec_from_file_location("trial._scan",candidate_path)
candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
cspec=importlib.util.spec_from_file_location("rowfox.alt_core",Path("../csv-postrank-candidate/rowfox/core.py").resolve())
alt=importlib.util.module_from_spec(cspec);sys.modules[cspec.name]=alt;cspec.loader.exec_module(alt)
csv_path=next(Path("../csv-postrank-candidate/rowfox").glob("_csvscan*.so")).resolve()
cs=importlib.util.spec_from_file_location("trial._csvscan",csv_path)
csvmod=importlib.util.module_from_spec(cs);cs.loader.exec_module(csvmod)
old_path=next(Path("../csv-speed-candidate/rowfox").glob("_csvscan*.so")).resolve()
oldspec=importlib.util.spec_from_file_location("old._csvscan",old_path)
oldcsv=importlib.util.module_from_spec(oldspec);oldspec.loader.exec_module(oldcsv)
def check(a,b,key,mod):
    c=alt
    with patch.object(rowfox,"_scan",mod),patch.object(c,"_text_table",mod.text_table),patch.object(v1,"core",c),patch.object(rowfox,"_csvscan",csvmod if mod is candidate else oldcsv,create=True):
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
out={"affinity":sorted(os.sched_getaffinity(0)),"platform":platform.platform(),"old_csv_extension_sha256":v1.sha(old_path.read_bytes()),"csv_extension_sha256":v1.sha(csv_path.read_bytes()),"candidate_sha256":v1.sha(candidate_path.read_bytes()),"candidate_source_sha256":v1.sha(Path("../csv-postrank-candidate/rowfox/core.py").read_bytes()),"base_binary_sha256":v1.sha(Path(baseline.__file__).read_bytes()),"controls":0,"cases":[]}
with tempfile.TemporaryDirectory() as tmp:
    a,b=[Path(tmp)/(x+".csv") for x in ("a","b")]
    # Fixed complete v0.1 JSON arm, including invalid duplicate-key cases.
    for name,key,digest in v1.DATASETS:
        rows=v1.load(Path("../rowfox-work/fixtures"),name,key,digest)
        for order in ("ordered","shuffled"):
            for scenario in v1.SCENARIOS:
                right=v1.mutate(rows,key,scenario,order)
                v1.write(a,rows);v1.write(b,right)
                expected={"status":"INVALID"} if scenario=="duplicate-key" else v1.report(rows,right,key,list(rows[0]),v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                out["cases"].append({"id":f"{name}/csv/{order}/{scenario}",**pair(a,b,key,expected,13)})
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
                result=pair(a,b,key,expected,7)
                case={"id":f"large/{name}/csv/{order}/{scenario}",**result};out["cases"].append(case)
                print(case["id"],round(case["ratio"],3),flush=True)
Path("csv-postrank-ab.json").write_text(json.dumps(out,indent=2)+"\n")
regular=[c["ratio"] for c in out["cases"] if not c["id"].startswith("large")]
print("controls",out["controls"],"cases",len(out["cases"]),"ordinary median",statistics.median(regular),"min",min(regular),"below .95",sum(x<.95 for x in regular))
