"""Great Expectations comparison: overlapping unique + nonblank key checks only."""
import argparse,csv,io,json,os,platform,tempfile,time
from pathlib import Path
os.environ["GX_ANALYTICS_ENABLED"]="false"
import pandas as pd,great_expectations as gx
from lab import rowfox_benchmark as v1
from rowfox import core

def rowfox_check(path,key):
    try:core.index_rows(core.read_table(path),key)
    except core.InvalidInput:return False
    return True

def gx_check(path,key,definition):
    raw=path.read_bytes()
    rows=json.loads(raw) if path.suffix==".json" else list(csv.DictReader(io.StringIO(raw.decode("utf8"),newline=""),strict=True))
    frame=pd.DataFrame.from_records(rows)
    batch=definition.get_batch(batch_parameters={"dataframe":frame})
    u=batch.validate(gx.expectations.ExpectColumnValuesToBeUnique(column=key)).success
    b=batch.validate(gx.expectations.ExpectColumnValuesToNotMatchRegex(column=key,regex=r"^\s*$")).success
    return bool(u and b)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--fixtures",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();ctx=gx.get_context(mode="ephemeral");ds=ctx.data_sources.add_pandas(name="rowfox_reference");asset=ds.add_dataframe_asset(name="rows");definition=asset.add_batch_definition_whole_dataframe("whole")
    result={"schema":"rowfox-key-constraint-benchmark-v1","protocol":"Only nonblank + unique string-key constraints, not full report comparison. Context creation excluded; reads, batch construction and both expectations included. Telemetry disabled.","platform":platform.platform(),"python":platform.python_version(),"dependencies":{"great_expectations":gx.__version__,"pandas":pd.__version__},"cases":[]}
    with tempfile.TemporaryDirectory() as tmp:
        for name,key,digest in v1.DATASETS:
            left=v1.load(a.fixtures,name,key,digest)
            for fmt in ("csv","json"):
                path=Path(tmp)/("input."+fmt)
                for scenario in ("valid","duplicate","blank"):
                    rows=[dict(r) for r in left]
                    if scenario=="duplicate":rows.append(dict(rows[0]))
                    if scenario=="blank":rows[0][key]=" \t"
                    v1.write(path,rows)
                    expect=scenario=="valid"
                    methods={"rowfox":lambda:rowfox_check(path,key),"great_expectations":lambda:gx_check(path,key,definition)}
                    samples={k:[] for k in methods};errors={}
                    for i in range(-1,5):
                        for k in (list(methods) if i%2 else list(reversed(methods))):
                            st=time.perf_counter_ns()
                            try:
                                actual=methods[k]();ms=(time.perf_counter_ns()-st)/1e6
                                if actual!=expect:errors[k]="verdict mismatch"
                                elif i>=0:samples[k].append(ms)
                            except Exception as e:errors[k]=type(e).__name__+": "+str(e)[:160]
                    case={"id":"/".join((name,fmt,scenario)),"rows":len(rows),"expected":expect,"input_sha256":v1.sha(path.read_bytes()),"observations":{k:({"status":"FAIL","error":errors[k]} if k in errors else {"status":"PASS",**v1.summary(samples[k])}) for k in methods}}
                    result["cases"].append(case);print(case["id"],case["observations"],flush=True)
    a.output.write_text(json.dumps(result,indent=2)+"\n");raise SystemExit(any(v["status"]!="PASS" for c in result["cases"] for v in c["observations"].values()))
if __name__=="__main__":main()
