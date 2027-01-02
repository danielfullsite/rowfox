"""Second independent large distribution: negative keys, two integer totals."""
import argparse,hashlib,json,math,os,platform,time
from pathlib import Path
import numpy as np
import pyarrow as pa
from direct_arrow import verify
BATCH=1_000_000
def series(start,end,period,mul,bias):
    def prefix(n):
        q,r=divmod(n,period)
        return q*(mul*period*(period-1)//2+bias*period)+mul*r*(r-1)//2+bias*r
    return prefix(end)-prefix(start)
def removed_sum(count,period,mul,bias,stride):
    q,r=divmod(count,period)
    assert math.gcd(period,stride)==1
    return q*(mul*period*(period-1)//2+bias*period)+sum(mul*((i*stride)%period)+bias for i in range(r))
def run(n,root,buckets):
    assert 1<=n<=100_000_000 and math.gcd(7919,n)==1
    stride,edit=991,89;absent=(n-1)//stride+1
    schemas=[pa.schema([("id",pa.int64()),("p",pa.int64()),("q",pa.int64()),("ok",pa.bool_())]),
             pa.schema([("q",pa.int64()),("id",pa.int64()),("p",pa.int64()),("ok",pa.bool_())])]
    def create(ids,side):
        p=ids%9-4;q=2*(ids%11)-10
        if side:
            change=(ids<n)&(ids%edit==0);p=p+3*change;q=q-4*change
        arrays=[pa.array(ids-n),pa.array(p),pa.array(q),pa.array(ids%3==0)]
        return pa.RecordBatch.from_arrays([arrays[i] for i in ([2,0,1,3] if side else [0,1,2,3])],schema=schemas[side])
    def batches(side):
        for start in range(0,n,BATCH):
            ids=np.arange(start,min(start+BATCH,n),dtype=np.int64)
            if side:ids=(ids*7919)%n;ids=ids[ids%stride!=0]
            if len(ids):yield create(ids,side)
        if side:
            for start in range(n,n+absent,BATCH):yield create(np.arange(start,min(start+BATCH,n+absent),dtype=np.int64),side)
    readers=[pa.RecordBatchReader.from_batches(schemas[i],batches(i)) for i in (0,1)]
    start=time.monotonic();res=verify(*readers,"id",["p","q"],2,scratch=root,buckets=buckets);elapsed=time.monotonic()-start
    r=res["report"];edits=(n-1)//edit+1-((n-1)//math.lcm(stride,edit)+1)
    totals=[]
    for f,period,mul,bias,delta in [("p",9,1,-4,3),("q",11,2,-10,-4)]:
        a=series(0,n,period,mul,bias);b=a-removed_sum(absent,period,mul,bias,stride)+series(n,n+absent,period,mul,bias)+delta*edits
        totals.append(dict(field=f,source=str(a),candidate=str(b),equal=a==b))
    missing=sorted(str(i-n) for i in range(0,n,stride));added=sorted(str(i) for i in range(absent))
    findings=[{"code":"MISSING_ROW","row":i} for i in missing[:5000]]+[{"code":"ADDED_ROW","row":i} for i in added[:5000]]
    if len(findings)<5000:
        for k in sorted(str(i-n) for i in range(0,n,edit) if i%stride)[:5000]:
            i=int(k)+n;p=i%9-4;q=2*(i%11)-10
            findings.extend([{"code":"CHANGED_CELL","row":k,"field":"p","expected":str(p),"actual":str(p+3)},{"code":"CHANGED_CELL","row":k,"field":"q","expected":str(q),"actual":str(q-4)}])
    total=2*absent+2*edits
    expected=dict(status="FAIL",source_rows=n,candidate_rows=n,matched_rows=n-absent,missing_rows=absent,added_rows=absent,changed_rows=edits,findings=findings[:5000],totals=totals)
    if total>5000:expected.update(findings_total=total,findings_truncated=True)
    assert all(r.get(k)==v for k,v in expected.items()),[(k,str(r.get(k))[:200],str(v)[:200]) for k,v in expected.items() if r.get(k)!=v]
    out=dict(oracle="PASS",synthetic=True,distribution="negative int64 keys; two signed reconciled totals; permuted rows",rows_per_side=n,rows_total=2*n,changed_rows=edits,missing_rows=absent,added_rows=absent,findings_total=total,totals=r["totals"],source_sha256=r["source_sha256"],candidate_sha256=r["candidate_sha256"],report_sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),**{k:v for k,v in res.items() if k!="report"},end_to_end_seconds=elapsed,platform=platform.platform(),arrow_version=pa.__version__,numpy_version=np.__version__,buckets=buckets)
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
