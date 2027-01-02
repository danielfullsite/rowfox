"""Expand pinned public distributions; verify complete scale report, never market observations."""
import argparse,csv,hashlib,itertools,json,math,os,platform,tempfile,time
from pathlib import Path
from decimal import Decimal
from rowfox.scale import compare_scaled
DIGESTS={"finance-vix":"91de01a4811f4edbedf7751988d7720e936b93440d909d5ca2cd69e05a6ece47","airport-codes":"c8a5fc38dec9e22898dfb96acedfdde010aff16d9318f36e3f313c361d35e955"}
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def micro(value):return int(Decimal(value)*1_000_000)
def fmt(n):return format(Decimal(n).scaleb(-6),".6f")
def run(dataset,root,n,scratch,out):
    fixture=root/(dataset+"0.csv");assert sha(fixture)==DIGESTS[dataset]
    with fixture.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.reader(f,strict=True);raw_header=next(reader);raw=list(reader)
    assert raw and all(len(r)==len(raw_header) for r in raw)
    numeric=["OPEN","CLOSE"] if dataset=="finance-vix" else []
    fields=["id",*raw_header,"old_schema"]
    right_fields=["new_schema",*reversed(raw_header),"id"]
    width=len(raw_header);num_idx=[raw_header.index(x) for x in numeric]
    scale_values=[[micro(r[i]) for i in num_idx] for r in raw]
    # Fixed, deterministic membership changes. ID is synthetic, not a market event.
    absent=(n+996)//997;mult=65537
    while math.gcd(mult,n)!=1:mult+=2
    def left_record(i):
        return [f"{i:09}",*raw[i%len(raw)],"old"]
    def right_record(i):
        r=list(raw[i%len(raw)])
        if i<n and i%97==0:
            if numeric:r[num_idx[0]]=fmt(scale_values[i%len(raw)][0]+20_000)
            else:r[raw_header.index("municipality")]+=" [test]"
        if i<n and numeric and i%101==0:r[num_idx[1]]=fmt(scale_values[i%len(raw)][1]+5_000)
        return ["new",*reversed(r),f"{i:09}"]
    def right_ids():
        for k in range(n):
            i=(k*mult)%n
            if i%997:yield i
        yield from range(n,n+absent)
    with tempfile.TemporaryDirectory(prefix="distribution-",dir=scratch) as d:
        d=Path(d);a=d/"source.csv";b=d/"candidate.csv"
        for p,header,ids,create in ((a,fields,range(n),left_record),(b,right_fields,right_ids(),right_record)):
            with p.open("w",newline="",encoding="utf8") as f:
                w=csv.writer(f);w.writerow(header);w.writerows(map(create,ids))
        # Entire fixtures re-read and checked (not samples); generate expected totals
        # from the pinned distribution and declared mutation schedule independently
        # of the Rowfox report. Arithmetic is integer micro-units, not float.
        for p,header,ids,create in ((a,fields,range(n),left_record),(b,right_fields,right_ids(),right_record)):
            with p.open("r",newline="",encoding="utf8") as f:
                r=csv.reader(f,strict=True);assert next(r)==header
                sentinel=object()
                for row,i in itertools.zip_longest(r,ids,fillvalue=sentinel):
                    assert row is not sentinel and i is not sentinel and row==create(i)
        hashes=[sha(a),sha(b)]
        sums_a=[0]*len(numeric);sums_b=[0]*len(numeric)
        missing=[];added=[];changed=[];change_count=0
        for i in range(n):
            vals=scale_values[i%len(raw)]
            for j,v in enumerate(vals):sums_a[j]+=v
            if i%997==0:
                if len(missing)<5000:missing.append({"code":"MISSING_ROW","row":f"{i:09}"})
                continue
            for j,v in enumerate(vals):sums_b[j]+=v+(20_000 if j==0 and i%97==0 else 5_000 if j==1 and i%101==0 else 0)
            if i%97==0:
                change_count+=1
                if len(changed)<5000:
                    field="OPEN" if numeric else "municipality";before=raw[i%len(raw)][raw_header.index(field)]
                    after=fmt(vals[0]+20_000) if numeric else before+" [test]"
                    changed.append({"code":"CHANGED_CELL","row":f"{i:09}","field":field,"expected":before,"actual":after})
        for i in range(n,n+absent):
            for j,v in enumerate(scale_values[i%len(raw)]):sums_b[j]+=v
            if len(added)<5000:added.append({"code":"ADDED_ROW","row":f"{i:09}"})
        tol="0.01" if numeric else "0"
        totals=[{"field":f,"source":fmt(u),"candidate":fmt(v),"equal":u==v} for f,u,v in zip(numeric,sums_a,sums_b)]
        findings=([{"code":"MISSING_COLUMN","field":"old_schema"},{"code":"ADDED_COLUMN","field":"new_schema"}]+missing+added+changed)[:5000]
        count=2+2*absent+change_count
        expected={"schema":"reportrift.compare.v1","status":"FAIL","source_sha256":hashes[0],"candidate_sha256":hashes[1],"source_rows":n,"candidate_rows":n,"matched_rows":n-absent,"missing_rows":absent,"added_rows":absent,"changed_rows":change_count,"findings":findings,"totals":totals,"tolerance":tol,"scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."}
        if count>5000:expected.update(findings_total=count,findings_truncated=True)
        start=time.monotonic();got=compare_scaled(a,b,"id",numeric,tol,scratch=d);elapsed=time.monotonic()-start
        assert got==expected,[(k,str(got.get(k))[:180],str(v)[:180]) for k,v in expected.items() if got.get(k)!=v]
        assert [sha(a),sha(b)]==hashes and set(d.iterdir())=={a,b}
        proof={"oracle":"PASS","fixture":dataset,"fixture_sha256":DIGESTS[dataset],"original_rows":len(raw),"expanded_rows_per_side":n,"synthetic_expansion":True,"changed_rows":change_count,"missing_rows":absent,"added_rows":absent,"findings_total":count,"numeric_totals":totals,"tolerance":tol,"seconds":elapsed,"input_bytes":[a.stat().st_size,b.stat().st_size],"hashes":hashes,"report_sha256":hashlib.sha256(json.dumps(got,sort_keys=True).encode()).hexdigest(),"platform":platform.platform(),"cpu_affinity":sorted(os.sched_getaffinity(0))}
        out.write_text(json.dumps(proof,indent=2)+"\n");print(json.dumps(proof),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--dataset",choices=DIGESTS,required=True);p.add_argument("--fixtures",type=Path,required=True);p.add_argument("--rows",type=int,required=True);p.add_argument("--scratch",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    assert 10000<=a.rows<=10000000
    run(a.dataset,a.fixtures,a.rows,a.scratch,a.output)
if __name__=="__main__":main()
