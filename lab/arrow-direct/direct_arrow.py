"""Experimental exact, bounded, direct Arrow IPC partition reconciliation.

No CSV conversion; no floating point equality or implicit coercion.
Trusted local Arrow RecordBatchReader inputs, one signed int64 key.
Public report hash fields identify framed Arrow source batches, not files.
"""
from __future__ import annotations
from pathlib import Path
from contextlib import ExitStack
from decimal import Decimal
import hashlib,heapq,shutil,tempfile,struct,time
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

MAX_ROWS=100_000_000
MAX_BATCH_ROWS=1_048_576
MAX_BATCH_BYTES=96*1024**2
MAX_PARTITION_FILE=128*1024**2
MAX_PARTITION_ROWS=1_200_000
MAX_DISK=8*1024**3
RESERVE=256*1024**2
CAP=5000
MAX_FINDING_BYTES=16*1024**2

class InvalidInput(ValueError):pass

def schema_check(schema,key):
    names=schema.names
    if not names or len(names)>1000 or len(set(names))!=len(names) or any(not n.strip() for n in names):
        raise InvalidInput("Invalid column names")
    if key not in names or schema.field(key).type!=pa.int64() or len(names)<2:
        raise InvalidInput("Requires one int64 key and at least one value column")
    for f in schema:
        if not (f.type==pa.int64() or pa.types.is_string(f.type) or pa.types.is_boolean(f.type)):
            raise InvalidInput("Unsupported Arrow type; int64, string, boolean only")
    return names

def update_hash(h,buf):
    h.update(struct.pack("<Q",buf.size));h.update(memoryview(buf))

def split(reader,root,side,key,buckets,remaining):
    schema=reader.schema;schema_check(schema,key)
    # A framed IPC representation (including schema and original batch order).
    # Explicitly not a hash of an original container file.
    h=hashlib.sha256(b"rowfox-arrow-ipc-framed-v1\0");update_hash(h,schema.serialize())
    rows=0;counts=np.zeros(buckets,dtype=np.int64)
    paths=[root/f"{side}-{i:04}.arrow" for i in range(buckets)]
    with ExitStack() as stack:
        sinks=[stack.enter_context(pa.OSFile(str(p),"wb")) for p in paths]
        writers=[stack.enter_context(pa.ipc.new_stream(f,schema)) for f in sinks]
        for batch in reader:
            if not isinstance(batch,pa.RecordBatch) or batch.schema!=schema:
                raise InvalidInput("Batch schema changed")
            if batch.num_rows>MAX_BATCH_ROWS or batch.nbytes>MAX_BATCH_BYTES or rows+batch.num_rows>MAX_ROWS:
                raise InvalidInput("Batch or row budget exceeded")
            batch.validate(full=True)
            if any(a.null_count for a in batch.columns):raise InvalidInput("Null values outside typed contract")
            update_hash(h,batch.serialize())
            if not batch.num_rows:continue
            keys=batch.column(schema.get_field_index(key)).to_numpy(zero_copy_only=True)
            ids=np.remainder(keys,buckets).astype(np.int32,copy=False)
            if np.all(ids==ids[0]):
                bc=np.bincount(ids,minlength=buckets);counts+=bc
                if counts.max()>MAX_PARTITION_ROWS:raise InvalidInput("Partition row budget exceeded")
                writers[int(ids[0])].write_batch(batch)
            else:
                # Stable ordering within a partition; partitions retain every row.
                order=np.argsort(ids,kind="stable")
                bc=np.bincount(ids,minlength=buckets);counts+=bc
                if counts.max()>MAX_PARTITION_ROWS:raise InvalidInput("Partition row budget exceeded")
                sorted_batch=batch.take(pa.array(order))
                pos=0
                for i,n in enumerate(bc):
                    n=int(n)
                    if n:writers[i].write_batch(sorted_batch.slice(pos,n));pos+=n
            rows+=batch.num_rows
            sizes=[f.tell() for f in sinks]
            if max(sizes)>MAX_PARTITION_FILE or sum(sizes)>remaining or shutil.disk_usage(root).free<RESERVE:
                raise InvalidInput("Partition or scratch budget exceeded")
    sizes=[p.stat().st_size for p in paths]
    if not rows or max(sizes)>MAX_PARTITION_FILE or sum(sizes)>remaining:raise InvalidInput("Empty input or spill budget exceeded")
    return paths,rows,h.hexdigest(),sum(sizes)

def read_partition(path):
    if path.stat().st_size>MAX_PARTITION_FILE:raise InvalidInput("Partition byte budget exceeded")
    with pa.OSFile(str(path),"rb") as f:
        t=pa.ipc.open_stream(f).read_all().combine_chunks()
    if t.num_rows>MAX_PARTITION_ROWS or t.nbytes>MAX_PARTITION_FILE:raise InvalidInput("Partition memory budget exceeded")
    return t

def arr(t,name):return t[name].combine_chunks()
def ensure_unique(keys):
    if pc.count_distinct(keys).as_py()!=len(keys):raise InvalidInput("Duplicate row key")
def count(mask):return pc.sum(pc.cast(mask,pa.int64())).as_py() or 0
def text(v):
    if isinstance(v,bool):return "true" if v else "false"
    return str(v)
def top_positions(mask,keys):
    idx=pc.indices_nonzero(mask)
    if not len(idx):return []
    # Same lexicographic textual order as the public report; exact sort,
    # even for negative integers and varying digit widths.
    k=pc.cast(pc.take(keys,idx),pa.string())
    sorted_idx=pc.sort_indices(k)
    return pc.take(idx,sorted_idx.slice(0,CAP)).to_pylist()

class Top:
    class Item:
        def __init__(self,sort,record,size):self.sort,self.record,self.size=sort,record,size
        def __lt__(self,other):return self.sort>other.sort
    def __init__(self):self.heap=[];self.size=0;self.total=0
    def add(self,sort,record):
        if len(self.heap)==CAP and sort>=self.heap[0].sort:return
        if len(self.heap)==CAP:self.size-=heapq.heappop(self.heap).size
        size=sum(len(str(x).encode("utf-8")) for x in record.values())+256
        if self.size+size>MAX_FINDING_BYTES:raise InvalidInput("Finding memory budget exceeded")
        self.size+=size;heapq.heappush(self.heap,self.Item(sort,record,size))
    def list(self):return [x.record for x in sorted(self.heap,key=lambda x:x.sort)]

def verify(source,candidate,key,numeric=(),tolerance=0,*,scratch,buckets=128):
    """Exact typed verification for single int64 key, bounded Arrow spill.

    Integer numeric columns only, integer absolute tolerance, and all other
    shared cells exact. Rejects unsupported values rather than coerce them.
    """
    if type(buckets) is not int or not 1<=buckets<=128:raise InvalidInput("Invalid partition count")
    if type(tolerance) is not int or not 0<=tolerance<=2**64-1:raise InvalidInput("Invalid integer tolerance")
    if not isinstance(numeric,(list,tuple)) or any(type(n) is not str for n in numeric) or len(set(numeric))!=len(numeric) or key in numeric:
        raise InvalidInput("Invalid numeric fields")
    sn=schema_check(source.schema,key);cn=schema_check(candidate.schema,key)
    shared=[f for f in sn if f in cn and f!=key]
    if not shared:raise InvalidInput("No shared value columns")
    for f in shared:
        if source.schema.field(f).type!=candidate.schema.field(f).type:raise InvalidInput("Shared column type mismatch")
    for f in numeric:
        if f not in shared or source.schema.field(f).type!=pa.int64():raise InvalidInput("Numeric field requires shared int64")
    start=time.monotonic();root=Path(scratch).resolve(strict=True)
    if not root.is_dir():raise InvalidInput("Scratch must be directory")
    with tempfile.TemporaryDirectory(dir=root,prefix="rowfox-arrow-") as d:
        p=Path(d)
        ap,na,ah,ab=split(source,p,"a",key,buckets,MAX_DISK)
        bp,nb,bh,bb=split(candidate,p,"b",key,buckets,MAX_DISK-ab)
        split_seconds=time.monotonic()-start
        top=Top();missing=added=matched=changed=0
        totals={f:[0,0] for f in numeric}
        for i,f in enumerate(sn):
            if f not in cn:top.total+=1;top.add((0,"",i),{"code":"MISSING_COLUMN","field":f})
        for i,f in enumerate(cn):
            if f not in sn:top.total+=1;top.add((1,"",i),{"code":"ADDED_COLUMN","field":f})
        dec=pa.decimal128(38,0)
        # Each sum is at most 100M * max int64, safely within decimal128.
        for af,bf in zip(ap,bp):
            a,b=read_partition(af),read_partition(bf)
            ak,bk=arr(a,key),arr(b,key);ensure_unique(ak);ensure_unique(bk)
            bi=pc.index_in(ak,value_set=bk);ai=pc.index_in(bk,value_set=ak)
            am,bm=pc.is_null(bi),pc.is_null(ai)
            mc,ac=count(am),count(bm);missing+=mc;added+=ac;matched+=len(ak)-mc;top.total+=mc+ac
            for idx in top_positions(am,ak):
                k=str(ak[idx].as_py());top.add((2,k,0),{"code":"MISSING_ROW","row":k})
            for idx in top_positions(bm,bk):
                k=str(bk[idx].as_py());top.add((3,k,0),{"code":"ADDED_ROW","row":k})
            li=pc.indices_nonzero(pc.invert(am));ri=pc.take(bi,li)
            mk=pc.take(ak,li);row_changed=pa.array(np.zeros(len(li),dtype=np.bool_))
            for j,f in enumerate(sn):
                if f not in shared:continue
                aa,ba=arr(a,f),arr(b,f)
                if f in totals:
                    totals[f][0]+=int(pc.sum(pc.cast(aa,dec)).as_py() or 0)
                    totals[f][1]+=int(pc.sum(pc.cast(ba,dec)).as_py() or 0)
                x,y=pc.take(aa,li),pc.take(ba,ri)
                if f in totals and tolerance:
                    # 19-digit signed inputs, widened before subtraction.
                    v=pc.subtract(pc.cast(x,pa.decimal128(20,0)),pc.cast(y,pa.decimal128(20,0)))
                    diff=pc.greater(pc.abs(v),pa.scalar(Decimal(tolerance),type=pa.decimal128(21,0)))
                else:diff=pc.not_equal(x,y)
                n=count(diff);top.total+=n
                row_changed=pc.or_(row_changed,diff)
                if n:
                    for kidx in top_positions(diff,mk):
                        k=str(mk[kidx].as_py());top.add((4,k,j),{"code":"CHANGED_CELL","row":k,"field":f,"expected":text(x[kidx].as_py()),"actual":text(y[kidx].as_py())})
            changed+=count(row_changed)
            del a,b,ak,bk,bi,ai,am,bm,li,ri,mk,row_changed
        report={"schema":"reportrift.compare.v1","status":"FAIL" if top.total else "PASS","source_sha256":ah,"candidate_sha256":bh,
                "source_rows":na,"candidate_rows":nb,"matched_rows":matched,"missing_rows":missing,"added_rows":added,"changed_rows":changed,"findings":top.list(),
                "totals":[{"field":f,"source":str(totals[f][0]),"candidate":str(totals[f][1]),"equal":totals[f][0]==totals[f][1]} for f in numeric],
                "tolerance":str(tolerance),"scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."}
        if top.total>CAP:report.update(findings_total=top.total,findings_truncated=True)
        return {"report":report,"partition_seconds":split_seconds,"verification_seconds":time.monotonic()-start-split_seconds,"spill_bytes":ab+bb,"hash_scope":"framed Arrow IPC schema and original record batches; not original-container hashes"}
