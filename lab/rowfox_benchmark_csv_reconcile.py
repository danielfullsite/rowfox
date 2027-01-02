"""Independent read-only csv-reconcile adapter, fixed CSV benchmark arm."""
import argparse,csv,io,importlib.util,json,platform,random,tempfile,time,hashlib
from decimal import localcontext
from pathlib import Path
from lab import rowfox_benchmark as v1

EXPECTED_BLOB="474a09fcdbd6a20c7442085a81f2d2395ed1ca99"
def load(path):
    raw=path.read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob!=EXPECTED_BLOB:raise ValueError("competitor source differs from reviewed blob")
    spec=importlib.util.spec_from_file_location("csv_reconcile_competitor",path);m=importlib.util.module_from_spec(spec)
    with localcontext():spec.loader.exec_module(m)
    return m
def adapter(m,a,b,key,header):
    with localcontext() as ctx:
        ctx.prec=100
        r=m.reconcile(a,b,[key])
    if r["duplicates"] or any(r["blank_records"]):return {"status":"INVALID"}
    missing=sorted(x[key] for x in r["left_only"]);added=sorted(x[key] for x in r["right_only"])
    changes=sorted(r["changed"],key=lambda x:x["key"][key])
    total=len(missing)+len(added)+sum(len(x["fields"]) for x in changes)
    findings=[{"code":"MISSING_ROW","row":k} for k in missing[:5000]]
    findings.extend({"code":"ADDED_ROW","row":k} for k in added[:5000-len(findings)])
    for x in changes:
        if len(findings)>=5000:break
        for f in header:
            if f in x["fields"] and len(findings)<5000:
                u,v=x["fields"][f];findings.append({"code":"CHANGED_CELL","row":x["key"][key],"field":f,"expected":u,"actual":v})
    matched=r["unchanged"]+len(changes)
    out={"schema":"reportrift.compare.v1","status":"FAIL" if total else "PASS","source_sha256":v1.sha(a.read_bytes()),"candidate_sha256":v1.sha(b.read_bytes()),"source_rows":matched+len(missing),"candidate_rows":matched+len(added),"matched_rows":matched,"missing_rows":len(missing),"added_rows":len(added),"changed_rows":len(changes),"findings":findings,"totals":[],"tolerance":"0","scope":v1.SCOPE}
    if total>len(findings):out.update(findings_total=total,findings_truncated=True)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--fixtures",type=Path,required=True);p.add_argument("--competitor",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();m=load(a.competitor)
    result={"schema":"rowfox-csv-reconcile-benchmark-v1","competitor_repo":"https://github.com/Quasarier/csv-reconcile","competitor_blob":EXPECTED_BLOB,"protocol":"Competitor public reconcile function, full raw report projected to same bounded report, file hashes included. Duplicate keys mapped to INVALID. Known flat string CSV only.","python":platform.python_version(),"platform":platform.platform(),"cases":[]}
    with tempfile.TemporaryDirectory() as tmp:
        x,y=Path(tmp)/"a.csv",Path(tmp)/"b.csv"
        for name,key,digest in v1.DATASETS:
            rows=v1.load(a.fixtures,name,key,digest)
            for arm in (["small","large"] if name!="s-and-p-500-companies" else ["small"]):
                if arm=="large":
                    raw=(a.fixtures/(name+"0.csv")).read_bytes();assert v1.sha(raw)==digest
                    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
                    if name=="airport-codes":rows=random.Random(1401).sample(rows,20000)
                    rows.sort(key=lambda r:r[key])
                header=list(rows[0]);v1.write(x,rows)
                for order in ("ordered","shuffled"):
                    for scenario in (v1.SCENARIOS if arm=="small" else ("same","edit-100","mixed")):
                        right=v1.mutate(rows,key,scenario,order);v1.write(y,right)
                        expected={"status":"INVALID"} if scenario=="duplicate-key" else v1.report(rows,right,key,header,v1.sha(x.read_bytes()),v1.sha(y.read_bytes()))
                        methods={"rowfox":lambda:v1.rowfox(x,y,key),"csv_reconcile":lambda:adapter(m,x,y,key,header)}
                        samples={k:[] for k in methods};err={}
                        for i in range(-1,5):
                            for k in list(methods) if i%2 else list(reversed(methods)):
                                if k in err:continue
                                st=time.perf_counter_ns()
                                try:
                                    got=methods[k]();ms=(time.perf_counter_ns()-st)/1e6
                                    if got!=expected:err[k]="report mismatch"
                                    elif i>=0:samples[k].append(ms)
                                except Exception as exc:err[k]=type(exc).__name__+": "+str(exc)[:120]
                        case={"id":"/".join((arm,name,"csv",order,scenario)),"source_rows":len(rows),"expected_status":expected["status"],"report_sha256":v1.sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),"observations":{k:({"status":"FAIL","error":err[k]} if k in err else {"status":"PASS",**v1.summary(samples[k])}) for k in methods}}
                        result["cases"].append(case);print(case["id"],{k:round(v.get("median_ms",0),2) if v["status"]=="PASS" else v["error"] for k,v in case["observations"].items()},flush=True)
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    raise SystemExit(any(v["status"]!="PASS" for c in result["cases"] for v in c["observations"].values()))
if __name__=="__main__":main()
