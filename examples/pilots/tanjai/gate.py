#!/usr/bin/env python3
"""Fail-closed local staging gate; no import, promotion or network operations."""
import argparse, csv, hashlib, importlib.metadata, json, subprocess, sys
from pathlib import Path
from pilot import FIELDS

def sha(p):
    with p.open("rb") as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def check_shape(p):
    with p.open(encoding="utf-8",newline="") as f:
        reader=csv.reader(f,strict=True)
        if next(reader,[])!=FIELDS: raise ValueError("unexpected column order/schema")
        n=0
        for row in reader:
            if len(row)!=len(FIELDS) or not row[0] or not row[1]: raise ValueError("malformed row or empty key")
            n+=1
        if not n: raise ValueError("empty batch; require separate owner approval")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("approved",type=Path);ap.add_argument("staged",type=Path)
    ap.add_argument("--report",type=Path,required=True)
    ap.add_argument("--timeout",type=int,default=120)
    a=ap.parse_args()
    try:
        f=a.report.open("x",encoding="utf-8") # never overwrite old evidence
    except OSError:
        print("BLOCK: unable to create new report",file=sys.stderr);return 2
    decision={"status":"BLOCK","detail":"verification did not complete"}
    code=2
    try:
        if importlib.metadata.version("rowfox")!="0.7.8": raise ValueError("unapproved Rowfox version")
        if a.approved.resolve()==a.staged.resolve() or a.approved.samefile(a.staged): raise ValueError("same physical input")
        before=[sha(a.approved),sha(a.staged)]
        check_shape(a.approved);check_shape(a.staged)
        cmd=[sys.executable,"-m","rowfox","compare",str(a.approved),str(a.staged),"--key","receipt_id","--key","line_id","--numeric","amount_minor","--numeric","tax_minor","--json","--redact"]
        run=subprocess.run(cmd,capture_output=True,text=True,timeout=a.timeout)
        report=json.loads(run.stdout)
        if not isinstance(report,dict): raise ValueError("unexpected report type")
        decision={"status":"BLOCK","rowfox_exit":run.returncode,"rowfox_report":report}
        if [sha(a.approved),sha(a.staged)]!=before: raise ValueError("inputs changed during verification")
        if run.returncode==0 and report.get("status")=="PASS" and [report.get("source_sha256"),report.get("candidate_sha256")]==before:
            if any(report.get(k)!=0 for k in ("missing_rows","added_rows","changed_rows")) or report.get("findings")!=[] or not report.get("source_rows") or report.get("source_rows")!=report.get("candidate_rows") or report.get("source_rows")!=report.get("matched_rows"): raise ValueError("inconsistent positive report")
            decision["status"]="PASS";code=0
        elif run.returncode==1 and report.get("status")=="FAIL": code=1
        else: decision["detail"]="invalid/incomplete or inconsistent result"
    except (OSError,ValueError,csv.Error,subprocess.TimeoutExpired,importlib.metadata.PackageNotFoundError) as e:
        decision={"status":"BLOCK","detail":type(e).__name__}
    with f: json.dump(decision,f,indent=2);f.write("\n")
    print(decision["status"])
    return code

if __name__=="__main__": raise SystemExit(main())
