"""Actual compressed Arrow IPC files, known exact oracle, portable RAM counter."""
from pathlib import Path
from contextlib import ExitStack,contextmanager
from decimal import Decimal
import hashlib,json,math,os,platform,shutil,tempfile,time
import pyarrow as pa
import pyarrow.compute as pc
import numpy as np
from direct_arrow_v2 import verify,InvalidInput
from oracle_composite import BATCH,REGIONS,digit_sum,multiples,label,fmt

def peak_rss_bytes():
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD),
                     *[(n,ctypes.c_size_t) for n in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]]
        kernel=ctypes.WinDLL("kernel32",use_last_error=True);psapi=ctypes.WinDLL("psapi",use_last_error=True)
        kernel.GetCurrentProcess.restype=wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype=wintypes.BOOL
        c=Counters();c.cb=ctypes.sizeof(c)
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(c),c.cb):raise OSError(ctypes.get_last_error())
        return int(c.PeakWorkingSetSize)
    import resource,sys
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform=="darwin" else peak*1024)

def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def schema_for(side):
    typ=pa.decimal128(24,2)
    return pa.schema([("region",pa.string()),("id",pa.int64()),("amount",typ),("flag",pa.bool_()),("legacy",pa.bool_())] if not side else
                     [("new",pa.bool_()),("flag",pa.bool_()),("amount",typ),("id",pa.int64()),("region",pa.string())])
def batches(n,side):
    absent=multiples(n,997)
    def create(ids):
        v=ids%10
        if side:v=v+2*((ids<n)&(ids%97==0))
        region=pc.take(pa.array(REGIONS),pa.array(ids%len(REGIONS)));amount=pc.cast(pa.array(v),pa.decimal128(24,2))
        flag=pc.if_else(pa.array(ids%17==0),pa.scalar(None,type=pa.bool_()),pa.array(ids%2==0))
        if side:
            mask=pa.array((ids<n)&(ids%101==0))
            flag=pc.if_else(mask,pc.if_else(pc.is_null(flag),pa.scalar(True),pa.scalar(None,type=pa.bool_())),flag)
        keys=pa.array(ids);extra=pa.array(ids%3==0)
        return pa.RecordBatch.from_arrays([extra,flag,amount,keys,region] if side else [region,keys,amount,flag,extra],schema=schema_for(side))
    for start in range(0,n,BATCH):
        ids=np.arange(start,min(start+BATCH,n),dtype=np.int64)
        if side:ids=(ids*7919)%n;ids=ids[ids%997!=0]
        if len(ids):yield create(ids)
    if side:
        for start in range(n,n+absent,BATCH):yield create(np.arange(start,min(start+BATCH,n+absent),dtype=np.int64))

def prepare(n,root):
    if not 1<=n<=100_000_000 or math.gcd(7919,n)!=1:raise InvalidInput("Invalid oracle row count")
    a,b=root/"source.arrow",root/"candidate.arrow"
    start=time.monotonic()
    for side,path in enumerate((a,b)):
        with pa.OSFile(str(path),"wb") as sink,pa.ipc.new_file(sink,schema_for(side),options=pa.ipc.IpcWriteOptions(compression="zstd")) as writer:
            for batch in batches(n,side):
                if shutil.disk_usage(root).free<512*1024**2:raise InvalidInput("Insufficient input space")
                writer.write_batch(batch)
    metrics={"input_bytes":{p.name:p.stat().st_size for p in (a,b)},"input_sha256":{p.name:file_hash(p) for p in (a,b)},"prepare_seconds":time.monotonic()-start}
    return a,b,metrics

@contextmanager
def readers(a,b):
    try:
        with ExitStack() as stack:
            fs=[stack.enter_context(pa.OSFile(str(p),"rb")) for p in (a,b)]
            files=[pa.ipc.open_file(f) for f in fs]
            def file_batches(f):
                for i in range(f.num_record_batches):yield f.get_batch(i)
            rd=[pa.RecordBatchReader.from_batches(f.schema,file_batches(f)) for f in files]
            yield rd
    except (pa.ArrowException,OSError) as e:
        raise InvalidInput("Invalid or incomplete Arrow file") from e

def expected(n):
    absent=multiples(n,997);ea=multiples(n,97)-multiples(n,math.lcm(97,997));ef=multiples(n,101)-multiples(n,math.lcm(101,997))
    both=multiples(n,math.lcm(97,101))-multiples(n,math.lcm(97,101,997))
    sa=digit_sum(0,n);removed=absent//10*45+sum((j*997)%10 for j in range(absent%10));sb=sa-removed+digit_sum(n,n+absent)+2*ea
    findings=[{"code":"MISSING_COLUMN","field":"legacy"},{"code":"ADDED_COLUMN","field":"new"}]
    findings += [{"code":"MISSING_ROW","row":list(k)} for k in sorted(label(i) for i in range(0,n,997))[:5000]]
    findings += [{"code":"ADDED_ROW","row":list(k)} for k in sorted(label(i) for i in range(n,n+absent))[:5000]]
    if len(findings)<5000:
        keys=sorted(set(label(i) for i in range(0,n,97) if i%997)|set(label(i) for i in range(0,n,101) if i%997))
        for k in keys[:5000]:
            i=int(k[1])
            if i%97==0:findings.append({"code":"CHANGED_CELL","row":list(k),"field":"amount","expected":fmt(i%10),"actual":fmt(i%10+2)})
            if i%101==0:findings.append({"code":"CHANGED_CELL","row":list(k),"field":"flag","expected":None if i%17==0 else "true" if i%2==0 else "false","actual":"true" if i%17==0 else None})
    total=2+2*absent+ea+ef
    e=dict(status="FAIL",source_rows=n,candidate_rows=n,matched_rows=n-absent,missing_rows=absent,added_rows=absent,changed_rows=ea+ef-both,findings=findings[:5000],totals=[dict(field="amount",source=fmt(sa),candidate=fmt(sb),equal=sa==sb)],key_columns=["region","id"],tolerance="1.00")
    if total>5000:e.update(findings_total=total,findings_truncated=True)
    return e

def check(n,result):
    r=result["report"];e=expected(n)
    assert all(r.get(k)==v for k,v in e.items()),[(k,str(r.get(k))[:160],str(v)[:160]) for k,v in e.items() if r.get(k)!=v]
    return dict(oracle="PASS",rows_per_file=n,rows_total=2*n,changed_rows=e["changed_rows"],missing_rows=e["missing_rows"],added_rows=e["added_rows"],findings_total=e.get("findings_total",len(e["findings"])),totals=e["totals"],report_sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(),source_sha256=r["source_sha256"],candidate_sha256=r["candidate_sha256"])

def verify_files(a,b,scratch,buckets,method="rowfox"):
    start=time.monotonic();s=[p.stat() for p in (a,b)];hashes=[file_hash(p) for p in (a,b)]
    with readers(a,b) as rd:
        if method=="rowfox":res=verify(*rd,["region","id"],["amount"],"1.00",scratch=scratch,buckets=buckets)
        else:
            from rival_adapters import verify_rival
            res=verify_rival(*rd,method=method,scratch=scratch,buckets=buckets)
    after=[p.stat() for p in (a,b)]
    if any((x.st_size,x.st_mtime_ns)!=(y.st_size,y.st_mtime_ns) for x,y in zip(s,after)):raise InvalidInput("Source file changed")
    elapsed=time.monotonic()-start
    return res,dict(end_to_end_seconds=elapsed,peak_rss_bytes=peak_rss_bytes(),file_sha256=hashes,temporary_ipc_bytes=res["spill_bytes"],input_bytes=sum(x.st_size for x in s),platform=platform.platform(),method=method,arrow_version=pa.__version__,numpy_version=np.__version__,buckets=buckets)
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,required=True);p.add_argument("--scratch",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--buckets",type=int,default=128);p.add_argument("--method",default="rowfox");p.add_argument("--prepared",type=Path)
    a=p.parse_args();a.scratch.mkdir(exist_ok=True);before=set(a.scratch.iterdir())
    if a.prepared:
        source,candidate=a.prepared/"source.arrow",a.prepared/"candidate.arrow"
        r,m=verify_files(source,candidate,a.scratch,a.buckets,a.method);metrics={}
    else:
        with tempfile.TemporaryDirectory(dir=a.scratch,prefix="rowfox-input-") as d:
            source,candidate,metrics=prepare(a.rows,Path(d))
            r,m=verify_files(source,candidate,a.scratch,a.buckets,a.method)
    assert set(a.scratch.iterdir())==before
    proof={**check(a.rows,r),**m,**{k:v for k,v in r.items() if k!="report"},**metrics}
    a.output.write_text(json.dumps(proof,indent=2)+"\n");print(json.dumps(proof),flush=True)
