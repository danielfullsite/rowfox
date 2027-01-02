"""Separate serialized full-report benchmark. All 60 JSON cases, not a substitute for object gate."""
import json,random,statistics,time,tempfile,sys,os
from pathlib import Path
from lab import rowfox_benchmark as v
from lab.rowfox_benchmark_v2 import polars_report,duckdb_report
import polars,duckdb,orjson
sys.path.insert(0,str(Path("world-benchmark-work/serialized_lab").resolve()))
from serialized_v6 import serialize_compare as prior_compare
import importlib.util,types
p=Path("combined-serialized-sourcebulk-candidate/rowfox").resolve()
tag="rowfox_plainfast"
spec=importlib.util.spec_from_file_location(tag,p/"__init__.py",submodule_search_locations=[str(p)])
pkg=importlib.util.module_from_spec(spec);sys.modules[tag]=pkg;spec.loader.exec_module(pkg)
wrapper=types.ModuleType("serialized_v4_alternate")
exec(compile(Path("world-benchmark-work/serialized_lab/serialized_v6.py").read_text().replace("from rowfox import","from rowfox_plainfast import"),"serialized_v6.py","exec"),wrapper.__dict__)
serialize_compare=wrapper.serialize_compare

from rowfox import core
assert "combined-serialized-fusedvalid-candidate" in str(Path(core.__file__).resolve())
ps=Path("rowfox-public-main-44df/rowfox").resolve()
spec=importlib.util.spec_from_file_location("rowfox_public",ps/"__init__.py",submodule_search_locations=[str(ps)])
pub=importlib.util.module_from_spec(spec);sys.modules["rowfox_public"]=pub;spec.loader.exec_module(pub)
from rowfox_public import core as pubcore
def public_report(a,b,key):
    try:return orjson.dumps(pubcore.compare_files(a,b,key,[]))
    except pubcore.InvalidInput:return b'{"status":"INVALID"}'
rng=random.Random(1902)
out={"scope":"Full serialized JSON report, equivalent decoded object. Fast orjson serialization for competing full-report adapters and object baseline; invalid decision encoded explicitly. This separate protocol does not replace object-report comparison.","trials":15,"affinity":sorted(os.sched_getaffinity(0)),"versions":{"polars":polars.__version__,"duckdb":duckdb.__version__,"orjson":orjson.__version__},"fingerprints":{p.name:v.sha(p.read_bytes()) for p in Path(core.__file__).parent.iterdir() if p.suffix in (".py",".hpp",".cpp",".so")},"cases":[]}
out["alternate_fingerprints"]={p.name:v.sha(p.read_bytes()) for p in Path(pkg.core.__file__).parent.iterdir() if p.suffix in (".py",".hpp",".cpp",".so")}
out["public_main_fingerprints"]={p.name:v.sha(p.read_bytes()) for p in ps.iterdir() if p.suffix in (".py",".hpp",".cpp",".so")}
con=duckdb.connect(":memory:",config={"threads":1})
def native(a,b,key):
    try:return serialize_compare(a,b,key)
    except (core.InvalidInput,pkg.core.InvalidInput):return b'{"status":"INVALID"}'
def prior(a,b,key):
    try:return prior_compare(a,b,key)
    except (core.InvalidInput,pkg.core.InvalidInput):return b'{"status":"INVALID"}'
def object_report(a,b,key):
    return orjson.dumps(v.rowfox(a,b,key))
with tempfile.TemporaryDirectory() as d:
    a,b=(Path(d)/x for x in ("a.json","b.json"))
    for name,key,digest in v.DATASETS:
        rows=v.load(Path("rowfox-work/fixtures"),name,key,digest);header=list(rows[0]);v.write(a,rows)
        for order in ("ordered","shuffled"):
            for scenario in v.SCENARIOS:
                right=v.mutate(rows,key,scenario,order);v.write(b,right)
                expected={"status":"INVALID"} if scenario=="duplicate-key" else v.report(rows,right,key,header,v.sha(a.read_bytes()),v.sha(b.read_bytes()))
                funcs={"rowfox-public-main+orjson":lambda:public_report(a,b,key),"rowfox-serialized":lambda:native(a,b,key),"rowfox-prior-serialized":lambda:prior(a,b,key),"rowfox-object+orjson":lambda:object_report(a,b,key),"polars+orjson":lambda:orjson.dumps(polars_report(a,b,key,header,polars)),"duckdb+orjson":lambda:orjson.dumps(duckdb_report(a,b,key,header,con))}
                if scenario!="duplicate-key":funcs["orjson-adapter+orjson"]=lambda:orjson.dumps(v.adapter(a,b,key,header,"orjson",{"orjson":orjson}))
                samples={k:[] for k in funcs}
                for i in range(-2,15):
                    names=list(funcs);rng.shuffle(names)
                    for k in names:
                        start=time.perf_counter_ns();got=funcs[k]();elapsed=(time.perf_counter_ns()-start)/1e6
                        assert json.loads(got)==expected,(name,order,scenario,k)
                        if i>=0:samples[k].append(elapsed)
                med={k:statistics.median(s) for k,s in samples.items()}
                out["cases"].append(dict(id="/".join((name,"json",order,scenario)),report_sha256=v.sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),samples_ms=samples,medians_ms=med))
        print(name,"complete",flush=True)
con.close()
Path("world-benchmark-work/serialized-v10-public-control.json").write_text(json.dumps(out,indent=2)+"\n")
