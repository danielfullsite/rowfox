"""Exact controlled full-report adapters for DeepDiff and DataComPy.

Runs the existing complete 120-case grid and optional larger 24-case holdout.
Dependency versions pinned by the caller. Zero tolerances; flat string schema.
"""
import argparse,csv,io,json,platform,random,statistics,tempfile,time
from pathlib import Path
import datacompy,deepdiff,pandas as pd,numpy as np
from lab import rowfox_benchmark as v1
from lab import rowfox_benchmark_v2 as v2

def parse(path,key,header):
    raw=path.read_bytes()
    if path.suffix==".json":
        rows=json.loads(raw)
    else:
        rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8"),newline=""),strict=True))
    if any(list(r)!=header or any(type(v) is not str for v in r.values()) for r in rows):
        raise ValueError("outside controlled schema")
    index={r[key]:r for r in rows}
    if len(index)!=len(rows) or any(not k.strip() for k in index):
        return None,v1.sha(raw)
    return index,v1.sha(raw)

def deepdiff_report(a,b,key,header):
    left,ah=parse(a,key,header);right,bh=parse(b,key,header)
    if left is None or right is None:return {"status":"INVALID"}
    fields=[f for f in header if f!=key]
    diff=deepdiff.DeepDiff(left,right,view="tree",verbose_level=2,threshold_to_diff_deeper=0,ignore_private_variables=False)
    if set(diff)-{"dictionary_item_added","dictionary_item_removed","values_changed"}:
        raise ValueError("unexpected DeepDiff categories")
    changes=set();rows=[]
    for node in diff.get("dictionary_item_removed",[]):
        path=node.path(output_format="list")
        if len(path)!=1:raise ValueError("unexpected path")
        rows.append((path[0],None,*([None]*(2*len(fields)))))
    for node in diff.get("dictionary_item_added",[]):
        path=node.path(output_format="list")
        if len(path)!=1:raise ValueError("unexpected path")
        rows.append((None,path[0],*([None]*(2*len(fields)))))
    for node in diff.get("values_changed",[]):
        path=node.path(output_format="list")
        if len(path)!=2 or path[1] not in fields:raise ValueError("unexpected path")
        changes.add(path[0])
    for k in changes:
        rows.append((k,k,*[x for f in fields for x in (left[k][f],right[k][f])]))
    return v2.project(rows,fields,len(left),len(right),ah,bh)

def datacompy_report(a,b,key,header):
    left,ah=parse(a,key,header);right,bh=parse(b,key,header)
    if left is None or right is None:return {"status":"INVALID"}
    fields=[f for f in header if f!=key]
    fn=["f"+str(i) for i in range(len(fields))]
    fs=[]
    for items in (left,right):
        fs.append(pd.DataFrame.from_records(([k]+[r[f] for f in fields] for k,r in items.items()),columns=["key"]+fn))
    comp=datacompy.Compare(*fs,join_columns="key",abs_tol=0,rel_tol=0,ignore_spaces=False,ignore_case=False,
                          cast_column_names_lower=False,df1_name="left",df2_name="right")
    rows=[]
    for k in comp.df1_unq_rows.key:rows.append((k,None,*([None]*(2*len(fields)))))
    for k in comp.df2_unq_rows.key:rows.append((None,k,*([None]*(2*len(fields)))))
    matched=comp.intersect_rows
    changed=matched.loc[~matched[[f+"_match" for f in fn]].all(axis=1),["key"]+[x for f in fn for x in (f+"_left",f+"_right")]]
    for k,*cells in changed.itertuples(index=False,name=None):rows.append((k,k,*cells))
    return v2.project(rows,fields,len(left),len(right),ah,bh)

def run(fixtures,trials,large):
    if trials<3:raise ValueError("at least three trials")
    result={"schema":"rowfox-benchmark-extra-v1","platform":platform.platform(),"python":platform.python_version(),"dependencies":{"deepdiff":deepdiff.__version__,"datacompy":datacompy.__version__,"pandas":pd.__version__,"numpy":np.__version__},"trials":trials,"cases":[]}
    with tempfile.TemporaryDirectory() as tmp:
        for name,key,digest in v1.DATASETS:
            rows=v1.load(fixtures,name,key,digest)
            for arm in (["small","large"] if large and name!="s-and-p-500-companies" else ["small"]):
                if arm=="large":
                    raw=(fixtures/(name+"0.csv")).read_bytes();assert v1.sha(raw)==digest
                    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
                    if name=="airport-codes":rows=random.Random(1401).sample(rows,20000)
                    rows.sort(key=lambda r:r[key])
                header=list(rows[0])
                for fmt in ("csv","json"):
                    a,b=(Path(tmp)/(x+"."+fmt) for x in ("a","b"))
                    v1.write(a,rows)
                    for order in ("ordered","shuffled"):
                        for scenario in (v1.SCENARIOS if arm=="small" else ("same","edit-100","mixed")):
                            right=v1.mutate(rows,key,scenario,order);v1.write(b,right)
                            expected={"status":"INVALID"} if scenario=="duplicate-key" else v1.report(rows,right,key,header,v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                            methods={"rowfox":lambda:v1.rowfox(a,b,key),"datacompy":lambda:datacompy_report(a,b,key,header),"deepdiff":lambda:deepdiff_report(a,b,key,header)}
                            samples={k:[] for k in methods};errors={};keys=list(methods)
                            for i in range(-1,trials):
                                shift=i%len(keys)
                                for m in keys[shift:]+keys[:shift]:
                                    if m in errors:continue
                                    st=time.perf_counter_ns()
                                    try:
                                        actual=methods[m]();ms=(time.perf_counter_ns()-st)/1e6
                                        if actual!=expected:errors[m]="report mismatch"
                                        elif i>=0:samples[m].append(ms)
                                    except Exception as exc:errors[m]=type(exc).__name__+": "+str(exc)[:160]
                            case={"id":"/".join((arm,name,fmt,order,scenario)),"source_rows":len(rows),"expected_status":expected["status"],"source_sha256":v1.sha(a.read_bytes()),"candidate_sha256":v1.sha(b.read_bytes()),"report_sha256":v1.sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),"observations":{k:({"status":"FAIL","error":errors[k]} if k in errors else {"status":"PASS",**v1.summary(samples[k])}) for k in keys}}
                            result["cases"].append(case)
                            print(case["id"],{k:round(v.get("median_ms",0),2) if v["status"]=="PASS" else v["error"] for k,v in case["observations"].items()},flush=True)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--fixtures",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--trials",type=int,default=3);p.add_argument("--large",action="store_true")
    a=p.parse_args();r=run(a.fixtures,a.trials,a.large);a.output.write_text(json.dumps(r,indent=2)+"\n");raise SystemExit(any(v["status"]!="PASS" for c in r["cases"] for v in c["observations"].values()))
if __name__=="__main__":main()
