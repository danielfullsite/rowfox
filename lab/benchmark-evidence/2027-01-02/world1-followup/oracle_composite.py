"""Synthetic scale: composite UTF-8/int64 keys, decimal128 and nullable bool."""
import argparse,hashlib,json,math,os,platform,time
from pathlib import Path
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
from direct_arrow_v2 import verify
BATCH=1_000_000
REGIONS=["A:","B\0","中"]
def digit_sum(start,end):
    def p(n):return n//10*45+sum(range(n%10))
    return p(end)-p(start)
def multiples(n,k):return (n-1)//k+1
def label(i):return (REGIONS[i%len(REGIONS)],str(i))
def fmt(n):return str(n)+".00"
def run(n,root,buckets):
    assert 1<=n<=100_000_000 and math.gcd(7919,n)==1
    missing_stride=997;edit_amt=97;edit_flag=101
    absent=multiples(n,missing_stride);typ=pa.decimal128(24,2)
    schemas=[pa.schema([("region",pa.string()),("id",pa.int64()),("amount",typ),("flag",pa.bool_())]),
             pa.schema([("flag",pa.bool_()),("amount",typ),("id",pa.int64()),("region",pa.string())])]
    def create(ids,side):
        v=ids%10
        if side:v=v+2*((ids<n)&(ids%edit_amt==0))
        region=pc.take(pa.array(REGIONS),pa.array(ids%len(REGIONS)))
        amount=pc.cast(pa.array(v),typ);flag=pc.if_else(pa.array(ids%17==0),pa.scalar(None,type=pa.bool_()),pa.array(ids%2==0))
        if side:
            mask=pa.array((ids<n)&(ids%edit_flag==0))
            reversed_flag=pc.if_else(pc.is_null(flag),pa.scalar(True),pa.scalar(None,type=pa.bool_()))
            flag=pc.if_else(mask,reversed_flag,flag)
        keys=pa.array(ids)
        return pa.RecordBatch.from_arrays([flag,amount,keys,region] if side else [region,keys,amount,flag],schema=schemas[side])
    def batches(side):
        for start in range(0,n,BATCH):
            ids=np.arange(start,min(start+BATCH,n),dtype=np.int64)
            if side:ids=(ids*7919)%n;ids=ids[ids%missing_stride!=0]
            if len(ids):yield create(ids,side)
        if side:
            for start in range(n,n+absent,BATCH):yield create(np.arange(start,min(start+BATCH,n+absent),dtype=np.int64),side)
    rds=[pa.RecordBatchReader.from_batches(schemas[i],batches(i)) for i in (0,1)]
    t=time.monotonic();res=verify(*rds,["region","id"],["amount"],"1.00",scratch=root,buckets=buckets);elapsed=time.monotonic()-t;r=res["report"]
    edits_a=multiples(n,edit_amt)-multiples(n,math.lcm(edit_amt,missing_stride))
    edits_f=multiples(n,edit_flag)-multiples(n,math.lcm(edit_flag,missing_stride))
    both=multiples(n,math.lcm(edit_amt,edit_flag))-multiples(n,math.lcm(edit_amt,edit_flag,missing_stride))
    changed=edits_a+edits_f-both
    sa=digit_sum(0,n);removed=absent//10*45+sum((j*missing_stride)%10 for j in range(absent%10));sb=sa-removed+digit_sum(n,n+absent)+2*edits_a
    miss=sorted(label(i) for i in range(0,n,missing_stride))
    add=sorted(label(i) for i in range(n,n+absent))
    findings=[{"code":"MISSING_ROW","row":list(k)} for k in miss[:5000]]+[{"code":"ADDED_ROW","row":list(k)} for k in add[:5000]]
    if len(findings)<5000:
        affected=sorted(set(label(i) for i in range(0,n,edit_amt) if i%missing_stride)|set(label(i) for i in range(0,n,edit_flag) if i%missing_stride))
        for k in affected[:5000]:
            i=int(k[1])
            if i%edit_amt==0:findings.append({"code":"CHANGED_CELL","row":list(k),"field":"amount","expected":fmt(i%10),"actual":fmt(i%10+2)})
            if i%edit_flag==0:findings.append({"code":"CHANGED_CELL","row":list(k),"field":"flag","expected":None if i%17==0 else "true" if i%2==0 else "false","actual":"true" if i%17==0 else None})
    total=2*absent+edits_a+edits_f
    expected=dict(status="FAIL",source_rows=n,candidate_rows=n,matched_rows=n-absent,missing_rows=absent,added_rows=absent,changed_rows=changed,findings=findings[:5000],totals=[dict(field="amount",source=fmt(sa),candidate=fmt(sb),equal=sa==sb)],key_columns=["region","id"],tolerance="1.00")
    if total>5000:expected.update(findings_total=total,findings_truncated=True)
    assert all(r.get(k)==v for k,v in expected.items()),[(k,str(r.get(k))[:200],str(v)[:200]) for k,v in expected.items() if r.get(k)!=v]
    out=dict(oracle="PASS",synthetic=True,rows_per_side=n,rows_total=2*n,distribution="UTF-8 and int64 composite keys, decimal128 exact numeric tolerance, nullable bool changes, reordered rows and columns",changed_rows=changed,missing_rows=absent,added_rows=absent,findings_total=total,totals=r["totals"],source_sha256=r["source_sha256"],candidate_sha256=r["candidate_sha256"],report_sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),**{k:v for k,v in res.items() if k!="report"},end_to_end_seconds=elapsed,platform=platform.platform(),arrow_version=pa.__version__,numpy_version=np.__version__,buckets=buckets)
    if hasattr(os,"sched_getaffinity"):out["affinity"]=sorted(os.sched_getaffinity(0))
    try:
        import resource
        out["peak_self_rss_platform_units"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except ImportError:pass
    return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,required=True);p.add_argument("--scratch",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--buckets",type=int,default=128);a=p.parse_args()
    before=set(a.scratch.iterdir());result=run(a.rows,a.scratch,a.buckets);assert set(a.scratch.iterdir())==before
    a.output.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result),flush=True)
