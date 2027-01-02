"""Fresh-process Linux full serialized report RSS benchmark."""
import argparse,hashlib,importlib,json,resource,sys,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("--method",required=True);p.add_argument("--scenario",required=True);p.add_argument("--dir",type=Path,required=True);a=p.parse_args()
sys.path.insert(0,str(Path("world-benchmark-work/serialized_lab").resolve()))
manifest=json.loads((a.dir/"manifest.json").read_text());x=a.dir/"a.json";y=a.dir/(a.scenario+".json");key,header=manifest["key"],manifest["header"]
if a.method in ("rowfox-v2","rowfox-v3"):
    m=importlib.import_module("serialized_"+a.method[-2:])
    def run():return m.serialize_compare(x,y,key)
else:
    import orjson
    from lab import rowfox_benchmark as v
    if a.method=="rowfox-object":
        from rowfox import core
        def run():return orjson.dumps(core.compare_files(x,y,key,[]))
    elif a.method=="polars":
        import polars
        from lab.rowfox_benchmark_v2 import polars_report
        def run():return orjson.dumps(polars_report(x,y,key,header,polars))
    elif a.method=="duckdb":
        import duckdb
        from lab.rowfox_benchmark_v2 import duckdb_report
        con=duckdb.connect(":memory:",config={"threads":1})
        def run():return orjson.dumps(duckdb_report(x,y,key,header,con))
    else:
        mod=importlib.import_module(a.method)
        def run():return orjson.dumps(v.adapter(x,y,key,header,a.method,{a.method:mod}))
before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;start=time.perf_counter()
r=run();elapsed=time.perf_counter()-start;after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
digest=hashlib.sha256(json.dumps(json.loads(r),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
assert digest==manifest["expected"][a.scenario],(a.method,a.scenario,digest)
print(json.dumps(dict(method=a.method,scenario=a.scenario,start_peak_kib=before,end_peak_kib=after,peak_growth_kib=after-before,seconds=elapsed,report_sha256=digest,report_bytes=len(r))))
