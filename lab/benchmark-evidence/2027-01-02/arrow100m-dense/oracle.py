"""Vectorized synthetic Arrow batches, closed-form integer oracle; no external data."""
import argparse,hashlib,json,math,os,platform,resource,time
from pathlib import Path
import numpy as np
import pyarrow as pa,pyarrow.compute as pc
from fast_bridge import compare_streams
BATCH=65536
def sum_digits_range(start,end):
    def prefix(n):return n//10*45+sum(range(n%10))
    return prefix(end)-prefix(start)

def run(n,root):
    assert 1<=n<=100_000_000 and math.gcd(7919,n)==1
    absent=(n-1)//997+1
    schemas=[pa.schema([("id",pa.string()),("amount",pa.int64()),("old",pa.string())]),
             pa.schema([("new",pa.string()),("amount",pa.int64()),("id",pa.string())])]
    def create(ids,side):
        v=ids%10
        if side:v=v+2*((ids<n)&(ids%97==0))
        keys=pc.cast(pa.array(ids),pa.string());amount=pa.array(v);tag=pa.repeat(pa.scalar("x"),len(ids))
        return pa.RecordBatch.from_arrays([tag,amount,keys] if side else [keys,amount,tag],schema=schemas[side])
    def batches(side):
        for start in range(0,n,BATCH):
            ids=np.arange(start,min(start+BATCH,n),dtype=np.int64)
            if side:ids=(ids*7919)%n;ids=ids[ids%997!=0]
            if len(ids):yield create(ids,side)
        if side:
            for start in range(n,n+absent,BATCH):
                yield create(np.arange(start,min(start+BATCH,n+absent),dtype=np.int64),side)
    readers=[pa.RecordBatchReader.from_batches(schemas[i],batches(i)) for i in (0,1)]
    start=time.monotonic()
    result=compare_streams(*readers,"id",["amount"],"1",scratch=root,max_bytes=2*1024**3)
    elapsed=time.monotonic()-start;r=result["report"]
    # Separate arithmetic oracle: sum source and removed digit cycles,
    # add new keys and count the edited, non-removed multiples of 97.
    sa=sum_digits_range(0,n);removed=absent//10*45+sum((j*997)%10 for j in range(absent%10))
    edits=(n-1)//97+1-((n-1)//math.lcm(97,997)+1)
    sb=sa-removed+sum_digits_range(n,n+absent)+2*edits
    missing=sorted(str(i) for i in range(0,n,997))
    added=sorted(str(i) for i in range(n,n+absent))
    # Only enumerate changed keys if they can appear in the bounded report.
    changes=[]
    if 2+2*absent<5000:
        changes=sorted((str(i) for i in range(0,n,97) if i%997))[:5000]
    expected_findings=([{"code":"MISSING_COLUMN","field":"old"},{"code":"ADDED_COLUMN","field":"new"}]+
        [{"code":"MISSING_ROW","row":i} for i in missing[:5000]]+
        [{"code":"ADDED_ROW","row":i} for i in added[:5000]]+
        [{"code":"CHANGED_CELL","row":i,"field":"amount","expected":str(int(i)%10),"actual":str(int(i)%10+2)} for i in changes])[:5000]
    expected=dict(status="FAIL",source_rows=n,candidate_rows=n,matched_rows=n-absent,missing_rows=absent,added_rows=absent,changed_rows=edits,findings=expected_findings,totals=[dict(field="amount",source=str(sa),candidate=str(sb),equal=sa==sb)])
    total=2+2*absent+edits
    if total>5000:expected.update(findings_total=total,findings_truncated=True)
    assert all(r.get(k)==v for k,v in expected.items()),[(k,str(r.get(k))[:200],str(v)[:200]) for k,v in expected.items() if r.get(k)!=v]
    return dict(oracle="PASS",synthetic=True,rows_per_side=n,rows_total=2*n,changed_rows=edits,missing_rows=absent,added_rows=absent,findings_total=total,totals=r["totals"],source=result["source_snapshot"],candidate=result["candidate_snapshot"],snapshot_seconds=result["snapshot_seconds"],verification_seconds=result["verification_seconds"],end_to_end_seconds=elapsed,canonical_snapshot_sha256=[r["source_sha256"],r["candidate_sha256"]],report_sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),scope=result["scope"],platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),peak_self_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,peak_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,arrow_version=pa.__version__)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,required=True);p.add_argument("--scratch",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    before=set(a.scratch.iterdir());result=run(a.rows,a.scratch);assert set(a.scratch.iterdir())==before
    a.output.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result),flush=True)
