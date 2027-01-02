import argparse,hashlib,json,itertools,time,math,tempfile
from pathlib import Path
from decimal import Decimal
import pyarrow as pa
from rowfox import core
from stream_bridge import compare_streams
def fmt(v):return f"{v//100}.{v%100:02d}"
def run(n,scratch):
    schemas=[pa.schema([('id',pa.string()),('amount',pa.decimal128(12,2)),('flag',pa.bool_()),('region',pa.string()),('obsolete',pa.string())]),
             pa.schema([('region',pa.string()),('amount',pa.decimal128(12,2)),('id',pa.string()),('flag',pa.bool_()),('new',pa.string())])]
    absent=(n-1)//997+1
    assert math.gcd(7919,n)==1
    regions=['Monterrey','a,b','"quoted"','中\nline','é']
    def batch_rows(side):
        ids=range(n) if not side else itertools.chain((i for k in range(n) if (i:=(k*7919)%n)%997),range(n,n+absent))
        while True:
            group=list(itertools.islice(ids,8192)) if not isinstance(ids,range) else None
            if group is None:raise AssertionError("iterator required")
            if not group:break
            yield pa.RecordBatch.from_pylist([{'id':f'{i:09}','amount':Decimal(fmt(i%10000+(2 if side and i<n and i%97==0 else 0))),'flag':i%2==0,'region':regions[i%len(regions)],('new' if side else 'obsolete'):'x'} for i in group],schema=schemas[side])
    # Wrap iterators rather than materializing all rows.
    def source_batches():
        for start in range(0,n,8192):
            ids=range(start,min(start+8192,n))
            yield pa.RecordBatch.from_pylist([{'id':f'{i:09}','amount':Decimal(fmt(i%10000)),'flag':i%2==0,'region':regions[i%len(regions)],'obsolete':'x'} for i in ids],schema=schemas[0])
    readers=[pa.RecordBatchReader.from_batches(schemas[0],source_batches()),pa.RecordBatchReader.from_batches(schemas[1],batch_rows(1))]
    start=time.monotonic();result=compare_streams(*readers,'id',['amount'],'0.01',scratch=scratch);seconds=time.monotonic()-start
    r=result['report']
    # Independent integer-cent oracle for every row and bounded public diagnostics.
    missing=[i for i in range(n) if i%997==0];added=range(n,n+absent)
    changed=[i for i in range(n) if i%997 and i%97==0]
    sa=sum(i%10000 for i in range(n));sb=sum(i%10000+(2 if i%97==0 else 0) for i in range(n) if i%997)+sum(i%10000 for i in added)
    findings=([{'code':'MISSING_COLUMN','field':'obsolete'},{'code':'ADDED_COLUMN','field':'new'}]+
              [{'code':'MISSING_ROW','row':f'{i:09}'} for i in missing]+[{'code':'ADDED_ROW','row':f'{i:09}'} for i in added]+
              [{'code':'CHANGED_CELL','row':f'{i:09}','field':'amount','expected':fmt(i%10000),'actual':fmt(i%10000+2)} for i in changed])
    expected={'status':'FAIL','source_rows':n,'candidate_rows':n,'matched_rows':n-absent,'missing_rows':absent,'added_rows':absent,'changed_rows':len(changed),'findings':findings[:5000],'totals':[{'field':'amount','source':fmt(sa),'candidate':fmt(sb),'equal':sa==sb}]}
    if len(findings)>5000:expected.update(findings_total=len(findings),findings_truncated=True)
    assert all(r[k]==v for k,v in expected.items()),[(k,str(r[k])[:180],str(v)[:180]) for k,v in expected.items() if r[k]!=v]
    return {"oracle":"PASS","rows_per_side":n,"seconds_end_to_end":seconds,"source_snapshot":result["source_snapshot"],"candidate_snapshot":result["candidate_snapshot"],"changed_rows":len(changed),"missing_rows":absent,"added_rows":absent,"totals":r["totals"],"report_sha256":hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),"canonical_snapshot_sha256":[r["source_sha256"],r["candidate_sha256"]],"scope":result["scope"],"synthetic":True}
def main():
    p=argparse.ArgumentParser();p.add_argument('--rows',type=int,default=1000000);p.add_argument('--output',type=Path,required=True);p.add_argument('--scratch',type=Path,required=True);a=p.parse_args()
    before=set(a.scratch.iterdir());r=run(a.rows,a.scratch);assert set(a.scratch.iterdir())==before
    a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r),flush=True)
if __name__=='__main__':main()
