"""Deterministic synthetic fault lab. No model, customer data or network."""
import csv,json,tempfile,sys
from pathlib import Path
from reportrift.core import compare,read_table,group_compare,InvalidInput
N=5000
def write(p,rows,columns):
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows(rows)
def main():
    rows=[{"id":f"order-{i:05d}","amount":f"{(i%97)+1}.00","region":f"R{i%5}"} for i in range(N)]
    with tempfile.TemporaryDirectory(prefix="reportrift-lab-") as d:
        p=Path(d);a=p/"source.csv";b=p/"candidate.csv";cols=list(rows[0]);write(a,rows,cols);t=read_table(a)
        tests=[]
        def run(name,candidate,expect,fieldnames=cols):
            write(b,candidate,fieldnames)
            try:
                out=compare(t,read_table(b),"id",["amount"])
                observed=out["status"]
                totals=out["totals"][0]["equal"]
                finding_count=len(out["findings"])
            except InvalidInput:
                observed="INVALID";totals=None;finding_count=None
            tests.append({"case":name,"expected":expect,"observed":observed,"total_equal":totals,"findings":finding_count,"pass":observed==expect})
        run("identical",rows,"PASS")
        run("reordered",list(reversed(rows)),"PASS")
        run("missing-row",rows[1:],"FAIL")
        run("extra-row",rows+[{"id":"order-extra","amount":"0.00","region":"R0"}],"FAIL")
        drift=[dict(r) for r in rows[1:]]
        drift[0]["amount"]=f"{int(drift[0]['amount'].split('.')[0])+1}.00"
        run("missing-offset-by-increase",drift,"FAIL")
        drift=[dict(r) for r in rows];drift[0]["amount"]="2.00";drift[1]["amount"]="1.00"
        run("balanced-two-cell-shift",drift,"FAIL")
        drift=[dict(r) for r in rows];drift[0]["region"]="R9";run("wrong-region",drift,"FAIL")
        run("same-number-different-scale",[dict(r,amount=r["amount"].replace(".00","")) for r in rows],"PASS")
        run("duplicate-key",rows+[dict(rows[0])],"INVALID")
        drift=[dict(r) for r in rows];drift[0]["id"]="";run("blank-key",drift,"INVALID")
        drift=[dict(r) for r in rows];drift[0]["amount"]="NaN";run("invalid-number",drift,"INVALID")
        run("missing-column",[{"id":r["id"],"amount":r["amount"]} for r in rows],"FAIL",["id","amount"])
        expected={f"R{i}":0 for i in range(5)}
        for r in rows:expected[r["region"]]+=int(r["amount"].split(".")[0])
        gr=[{"region":k,"total":str(v),"count":str(N//5)} for k,v in expected.items()]
        def group_case(name,cand,expect):
            write(b,cand,["region","total","count"]);o=group_compare(t,read_table(b),["region"],"amount","total","count")
            tests.append({"case":name,"expected":expect,"observed":o["status"],"total_equal":o["totals_equal"],"findings":len(o["findings"]),"pass":o["status"]==expect})
        group_case("group-control",gr,"PASS")
        drift=[dict(r) for r in gr];drift[0]["total"]=str(int(drift[0]["total"])+1);drift[1]["total"]=str(int(drift[1]["total"])-1)
        group_case("same-total-wrong-groups",drift,"FAIL")
    out={"schema":"reportrift.synthetic-lab.v1","source_rows":N,"cases":tests,"passed":sum(r["pass"] for r in tests),"total":len(tests),
    "scope":"Authored synthetic mutations only; not a representative accuracy study or production data."}
    print(json.dumps(out,indent=2));return 0 if out["passed"]==out["total"] else 1
if __name__=="__main__":raise SystemExit(main())
