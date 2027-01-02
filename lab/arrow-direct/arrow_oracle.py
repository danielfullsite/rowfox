"""Independent closed-form arithmetic proof on synthetic Arrow batches."""
import argparse,hashlib,json,math,os,platform,time
from pathlib import Path
import numpy as np
import pyarrow as pa
from direct_arrow import verify
BATCH=1_000_000
def sum_digits(start,end):
    def prefix(n):return n//10*45+sum(range(n%10))
    return prefix(end)-prefix(start)
def run(n,root,buckets):
    assert 1<=n<=100_000_000 and math.gcd(7919,n)==1
    absent=(n-1)//997+1
    schemas=[pa.schema([("id",pa.int64()),("amount",pa.int64()),("old",pa.string()),("flag",pa.bool_())]),
             pa.schema([("new",pa.string()),("flag",pa.bool_()),("amount",pa.int64()),("id",pa.int64())])]
    def create(ids,side):
        v=ids%10
        if side:v=v+2*((ids<n)&(ids%97==0))
        keys=pa.array(ids);amount=pa.array(v);tag=pa.repeat(pa.scalar("x"),len(ids));flag=pa.array(ids%2==0)
        return pa.RecordBatch.from_arrays([tag,flag,amount,keys] if side else [keys,amount,tag,flag],schema=schemas[side])
    def batches(side):
        for start in range(0,n,BATCH):
            ids=np.arange(start,min(start+BATCH,n),dtype=np.int64)
            if side:ids=(ids*7919)%n;ids=ids[ids%997!=0]
            if len(ids):yield create(ids,side)
        if side:
            for start in range(n,n+absent,BATCH):yield create(np.arange(start,min(start+BATCH,n+absent),dtype=np.int64),side)
    readers=[pa.RecordBatchReader.from_batches(schemas[i],batches(i)) for i in (0,1)]
    start=time.monotonic();result=verify(*readers,"id",["amount"],1,scratch=root,buckets=buckets);elapsed=time.monotonic()-start
    r=result["report"];sa=sum_digits(0,n);removed=absent//10*45+sum((j*997)%10 for j in range(absent%10))
    edits=(n-1)//97+1-((n-1)//math.lcm(97,997)+1);sb=sa-removed+sum_digits(n,n+absent)+2*edits
    missing=sorted(str(i) for i in range(0,n,997));added=sorted(str(i) for i in range(n,n+absent));changes=[]
    if 2+2*absent<5000:changes=sorted(str(i) for i in range(0,n,97) if i%997)[:5000]
    f=([{"code":"MISSING_COLUMN","field":"old"},{"code":"ADDED_COLUMN","field":"new"}]+
       [{"code":"MISSING_ROW","row":i} for i in missing[:5000]]+
       [{"code":"ADDED_ROW","row":i} for i in added[:5000]]+
       [{"code":"CHANGED_CELL","row":i,"field":"amount","expected":str(int(i)%10),"actual":str(int(i)%10+2)} for i in changes])[:5000]
    total=2+2*absent+edits
    expected=dict(status="FAIL",source_rows=n,candidate_rows=n,matched_rows=n-absent,missing_rows=absent,added_rows=absent,changed_rows=edits,findings=f,totals=[dict(field="amount",source=str(sa),candidate=str(sb),equal=sa==sb)])
    if total>5000:expected.update(findings_total=total,findings_truncated=True)
    assert all(r.get(k)==v for k,v in expected.items()),[(k,str(r.get(k))[:200],str(v)[:200]) for k,v in expected.items() if r.get(k)!=v]
    out=dict(oracle="PASS",synthetic=True,rows_per_side=n,rows_total=2*n,changed_rows=edits,missing_rows=absent,added_rows=absent,findings_total=total,totals=r["totals"],source_sha256=r["source_sha256"],candidate_sha256=r["candidate_sha256"],report_sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),**{k:v for k,v in result.items() if k!="report"},end_to_end_seconds=elapsed,platform=platform.platform(),arrow_version=pa.__version__,numpy_version=np.__version__,buckets=buckets)
    if hasattr(os,"sched_getaffinity"):out["affinity"]=sorted(os.sched_getaffinity(0))
    try:
        import resource
        out["peak_self_rss_platform_units"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except ImportError:pass
    return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,required=True);p.add_argument("--scratch",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--buckets",type=int,default=128)
    a=p.parse_args();before=set(a.scratch.iterdir());result=run(a.rows,a.scratch,a.buckets);assert set(a.scratch.iterdir())==before
    a.output.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result),flush=True)
