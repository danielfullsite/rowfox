"""Preregistered larger holdout: full VIX and seeded 20k airport sample.
2 sizes/datasets x 2 formats x 2 orders x 3 scenarios, 3 rotated trials.
Local exploration; all cases retained. Uses the v0.2 full-report adapters.
"""
import argparse,csv,io,json,random,tempfile,time,platform
from pathlib import Path
import duckdb,polars,orjson
from lab import rowfox_benchmark as v1
from lab import rowfox_benchmark_v2 as v2
from rowfox import core

def load(fixtures,name,key,digest,limit):
    raw=(fixtures/(name+"0.csv")).read_bytes()
    assert v1.sha(raw)==digest
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
    assert all(None not in r and all(v is not None for v in r.values()) for r in rows)
    assert len({r[key] for r in rows})==len(rows)
    if limit is not None:rows=random.Random(1401).sample(rows,min(limit,len(rows)))
    return sorted(rows,key=lambda r:r[key])

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--fixtures",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
root=Path(core.__file__).parent
out={"protocol":__doc__,"source_fingerprints":{f.name:v1.sha(f.read_bytes()) for f in root.iterdir() if f.name in ("core.py","text_tables.hpp","_scan.cpp") or (f.name.startswith("_scan.") and f.suffix in (".so",".pyd"))},"trials":3,"platform":platform.platform(),"python":platform.python_version(),"polars_threads":polars.thread_pool_size(),"dependencies":{"duckdb":duckdb.__version__,"polars":polars.__version__,"orjson":orjson.__version__},"cases":[]}
con=duckdb.connect(":memory:",config={"threads":1})
try:
 with tempfile.TemporaryDirectory() as tmp:
  for name,key,digest in v1.DATASETS[1:]:
   rows=load(args.fixtures,name,key,digest,None if name=="finance-vix" else 20000)
   header=list(rows[0])
   for ext in ("csv","json"):
    a,b=(Path(tmp)/(n+"."+ext) for n in ("a","b"))
    v1.write(a,rows)
    for order in ("ordered","shuffled"):
     for scenario in ("same","edit-100","mixed"):
      right=v1.mutate(rows,key,scenario,order);v1.write(b,right)
      expected=v1.report(rows,right,key,header,v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
      methods={"rowfox":lambda:v1.rowfox(a,b,key),"duckdb":lambda:v2.duckdb_report(a,b,key,header,con),"polars":lambda:v2.polars_report(a,b,key,header,polars)}
      if ext=="json":methods["orjson"]=lambda:v1.adapter(a,b,key,header,"orjson",{"orjson":orjson})
      samples={k:[] for k in methods};errors={};keys=list(methods)
      for i in range(-1,3):
       shift=i%len(keys)
       for k in keys[shift:]+keys[:shift]:
        if k in errors:continue
        st=time.perf_counter_ns()
        try:
         result=methods[k]();ms=(time.perf_counter_ns()-st)/1e6
         if result!=expected:errors[k]="report mismatch: "+str(result.get("status"))
         elif i>=0:samples[k].append(ms)
        except Exception as e:errors[k]=type(e).__name__+": "+str(e)[:150]
      obs={k:({"status":"FAIL","error":errors[k]} if k in errors else {"status":"PASS",**v1.summary(samples[k])}) for k in keys}
      case={"id":"/".join((name,ext,order,scenario)),"source_rows":len(rows),"fixture_sha256":digest,"input_bytes":[a.stat().st_size,b.stat().st_size],"source_sha256":expected["source_sha256"],"candidate_sha256":expected["candidate_sha256"],"report_sha256":v1.sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),"observations":obs}
      out["cases"].append(case);print(case["id"],{k:round(v.get("median_ms",0),1) if v["status"]=="PASS" else v["error"] for k,v in obs.items()},flush=True)
finally:con.close()
args.output.write_text(json.dumps(out,indent=2)+"\n")
