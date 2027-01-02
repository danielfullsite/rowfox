#!/usr/bin/env python3
"""Synthetic verification pilot; never connects to a POS, ERP or network."""
import csv, hashlib, json, subprocess, sys, platform, importlib.metadata
from pathlib import Path
from copy import deepcopy
FIELDS=["receipt_id","line_id","currency","amount_minor","tax_minor","payment_status","kind"]
KEYS=["receipt_id","line_id"]
NUMS=["amount_minor","tax_minor"]
BASE=[
["00123","01","THB","850","55","paid","sale"],
["00123","02","THB","350","23","paid","sale"],
["00124","01","THB","1250","82","paid","sale"],
["00125","01","THB","-200","-13","refunded","refund"],
["00126","01","THB","420","27","pending","sale"],
]
def changed(fn):
    r=deepcopy(BASE); fn(r); return r
def swap(r): r[0][3],r[2][3]=r[2][3],r[0][3]
def add(r): r.append(["00127","01","THB","700","46","paid","sale"])
def dup(r): r.append(r[0][:])
def leading(r): r[0][0]="123"
def status(r): r[4][5]="paid"
def malformed(r): r[0].pop()
def wrongnum(r): r[0][3]="not-a-number"
# Expected outcomes and exact semantic findings specified before invoking Rowfox.
cases={
"faithful_reordered":(list(reversed(BASE)),0,"PASS",(0,0,0),[]),
"same_total_swapped_amounts":(changed(swap),1,"FAIL",(0,0,2),[("CHANGED_CELL",("00123","01"),"amount_minor","850","1250"),("CHANGED_CELL",("00124","01"),"amount_minor","1250","850")]),
"missing_line":(BASE[1:],1,"FAIL",(1,0,0),[]),
"extra_line":(changed(add),1,"FAIL",(0,1,0),[]),
"duplicate_key":(changed(dup),2,"INVALID",None,[]),
"lost_leading_zero":(changed(leading),1,"FAIL",(1,1,0),[]),
"wrong_payment_status":(changed(status),1,"FAIL",(0,0,1),[("CHANGED_CELL",("00126","01"),"payment_status","pending","paid")]),
"malformed_row":(changed(malformed),2,"INVALID",None,[]),
"invalid_numeric":(changed(wrongnum),2,"INVALID",None,[]),
}
def write_csv(path,rows):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(FIELDS);w.writerows(rows)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    if len(sys.argv)!=2: raise SystemExit("usage: python pilot.py NEW_OUTPUT_DIR")
    if importlib.metadata.version("rowfox")!="0.7.8": raise SystemExit("pin rowfox==0.7.8")
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
    src=out/"approved.csv";write_csv(src,BASE)
    results=[]
    for name,(rows,rc,verdict,counts,findings) in cases.items():
        path=out/f"{name}.csv";write_csv(path,rows)
        cmd=[sys.executable,"-m","rowfox","compare",str(src),str(path),"--key","receipt_id","--key","line_id","--numeric","amount_minor","--numeric","tax_minor","--json"]
        run=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
        (out/f"{name}.stdout.json").write_text(run.stdout,encoding="utf-8")
        (out/f"{name}.stderr.txt").write_text(run.stderr,encoding="utf-8")
        problems=[]
        try: report=json.loads(run.stdout)
        except json.JSONDecodeError: report={};problems.append("invalid JSON")
        if run.returncode!=rc: problems.append("exit status")
        if report.get("status")!=verdict: problems.append("verdict")
        if counts is not None:
            actual=tuple(report.get(k) for k in ("missing_rows","added_rows","changed_rows"))
            if actual!=counts: problems.append("row counts")
            if report.get("source_sha256")!=sha(src) or report.get("candidate_sha256")!=sha(path): problems.append("file hashes")
            expected_cells=sorted(findings)
            actual_cells=sorted((f.get("code"),tuple(f.get("row",[])),f.get("field"),str(f.get("expected")),str(f.get("actual"))) for f in report.get("findings",[]) if f.get("code")=="CHANGED_CELL")
            if actual_cells!=expected_cells: problems.append("changed-cell findings")
            if name=="same_total_swapped_amounts":
                total=next((t for t in report.get("totals",[]) if t.get("field")=="amount_minor"),{})
                if total.get("equal") is not True or total.get("source")!="2670" or total.get("candidate")!="2670": problems.append("equal total")
        results.append({"case":name,"expected":verdict,"observed":report.get("status"),"exit":run.returncode,"expected_exit":rc,"problems":problems,"ok":not problems,"source_sha256":sha(src),"candidate_sha256":sha(path)})
    summary={"rowfox":importlib.metadata.version("rowfox"),"python":platform.python_version(),"platform":platform.system(),"machine":platform.machine(),"synthetic":True,"passed":sum(r["ok"] for r in results),"total":len(results),"results":results}
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
    return 0 if summary["passed"]==summary["total"] else 1
if __name__=="__main__": raise SystemExit(main())
