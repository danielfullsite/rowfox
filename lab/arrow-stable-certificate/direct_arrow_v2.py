"""Direct Arrow lab V2: exact composite/string keys, decimals, nullable values.

Trusted flat RecordBatchReader; explicit same physical types for shared fields.
Hash routing never determines equality. Numeric nulls, floats, nested values
and unsupported decimal precision are fail-closed, not coerced.
"""
from __future__ import annotations
from pathlib import Path
from contextlib import ExitStack
from decimal import Decimal
import hashlib,shutil,tempfile,time,re,zlib
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
try:import _arrow_crc
except ImportError:_arrow_crc=None
try:import _arrow_match
except ImportError:_arrow_match=None
from direct_arrow_v1 import (InvalidInput,MAX_ROWS,MAX_BATCH_ROWS,MAX_BATCH_BYTES,MAX_PARTITION_FILE,
    MAX_PARTITION_ROWS,MAX_DISK,RESERVE,CAP,Top,update_hash,read_partition,arr,count,ensure_unique)

def keys_arg(key):
    keys=[key] if isinstance(key,str) else list(key) if isinstance(key,(list,tuple)) else []
    if not 1<=len(keys)<=8 or any(type(k) is not str or not k.strip() for k in keys) or len(set(keys))!=len(keys):
        raise InvalidInput("Invalid key columns")
    return keys

def decimal_type(t):
    return pa.types.is_decimal128(t) and 0<=t.scale<=12 and t.precision<=24
def schema_check(schema,keys):
    names=schema.names
    if not names or len(names)>1000 or len(set(names))!=len(names) or any(not n.strip() for n in names):
        raise InvalidInput("Invalid column names")
    if any(k not in names or not (schema.field(k).type==pa.int64() or pa.types.is_string(schema.field(k).type)) for k in keys):
        raise InvalidInput("Keys require int64 or UTF-8 string")
    for f in schema:
        if not (f.type==pa.int64() or pa.types.is_string(f.type) or pa.types.is_boolean(f.type) or decimal_type(f.type)):
            raise InvalidInput("Unsupported Arrow type")
    return names

def arrays(table,keys):
    return [table.column(table.schema.get_field_index(k)) if isinstance(table,pa.RecordBatch) else arr(table,k) for k in keys]

PYTHON_WHITESPACE='\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000'

def key_arrays(table,keys):
    vals=arrays(table,keys)
    if any(a.null_count for a in vals):raise InvalidInput("Null key")
    # Python's Unicode whitespace set is explicit; Arrow trims exactly
    # those code points rather than using its own whitespace definition.
    for a in vals:
        if pa.types.is_string(a.type):
            if pc.any(pc.equal(pc.utf8_trim(a,characters=PYTHON_WHITESPACE),"")).as_py():raise InvalidInput("Blank key")
    text=[pc.cast(a,pa.string()) if a.type==pa.int64() else a for a in vals]
    if len(text)==1:return vals[0],text
    # Injective: each component is byte-length ':' UTF-8 bytes, concatenated.
    # Lengths are unambiguous, including keys containing colon and NUL.
    parts=[pc.binary_join_element_wise(pc.cast(pc.binary_length(a),pa.string()),a,":") for a in text]
    return pc.binary_join_element_wise(*parts,""),text

def route(encoded,buckets):
    if encoded.type==pa.int64():return np.remainder(encoded.to_numpy(zero_copy_only=True),buckets).astype(np.int32,copy=False)
    # CRC32 is only partition routing; full exact key is retained and compared.
    # Collisions merely share a bucket. Partition budgets reject pathological skew.
    binary=pc.cast(encoded,pa.binary())
    if _arrow_crc is not None:
        _,offsets,data=binary.buffers()
        try:return np.frombuffer(_arrow_crc.route(offsets,data,binary.offset,len(binary),buckets),dtype="<i4")
        except ValueError as e:raise InvalidInput("Invalid routing buffers") from e
    return np.fromiter((zlib.crc32(v)%buckets for v in binary.to_pylist()),dtype=np.int32,count=len(encoded))

def split(reader,root,side,keys,numeric,buckets,remaining):
    schema=reader.schema;schema_check(schema,keys)
    h=hashlib.sha256(b"rowfox-arrow-ipc-framed-v1\0");update_hash(h,schema.serialize())
    rows=0;counts=np.zeros(buckets,dtype=np.int64)
    paths=[root/f"{side}-{i:04}.arrow" for i in range(buckets)]
    with ExitStack() as stack:
        sinks=[stack.enter_context(pa.OSFile(str(p),"wb")) for p in paths]
        writers=[stack.enter_context(pa.ipc.new_stream(f,schema)) for f in sinks]
        for batch in reader:
            if not isinstance(batch,pa.RecordBatch) or batch.schema!=schema:raise InvalidInput("Batch schema changed")
            if batch.num_rows>MAX_BATCH_ROWS or batch.nbytes>MAX_BATCH_BYTES or rows+batch.num_rows>MAX_ROWS:
                raise InvalidInput("Batch or row budget exceeded")
            batch.validate(full=True)
            if any(batch.column(schema.get_field_index(f)).null_count for f in numeric):
                raise InvalidInput("Numeric null outside reconciliation contract")
            update_hash(h,batch.serialize())
            if not batch.num_rows:continue
            encoded,_=key_arrays(batch,keys)
            # Encoded composite keys can exceed original raw string bytes;
            # bound the intermediate independently before conversion to Python.
            if encoded.nbytes>MAX_BATCH_BYTES:raise InvalidInput("Encoded key byte budget exceeded")
            ids=route(encoded,buckets)
            bc=np.bincount(ids,minlength=buckets);counts+=bc
            if counts.max()>MAX_PARTITION_ROWS:raise InvalidInput("Partition row budget exceeded")
            if np.all(ids==ids[0]):writers[int(ids[0])].write_batch(batch)
            else:
                order=np.argsort(ids,kind="stable")
                sorted_batch=batch.take(pa.array(order));pos=0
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

def text(v):
    if v is None:return None
    if isinstance(v,bool):return "true" if v else "false"
    if isinstance(v,Decimal):return format(v,"f")
    return str(v)

def top_positions(mask,keys,top=None,category=None):
    if top is not None and len(top.heap)==CAP:
        cutoff=top.heap[0].sort
        if cutoff[0]<category:return []
        if cutoff[0]==category:
            # Componentwise lexicographic order. Keep equality for the
            # field-index tiebreaker, so identical keys cannot be lost.
            eligible=pc.equal(keys[0],cutoff[1][0])
            earlier=pc.less(keys[0],cutoff[1][0])
            for x,v in zip(keys[1:],cutoff[1][1:]):
                earlier=pc.or_(earlier,pc.and_(eligible,pc.less(x,v)))
                eligible=pc.and_(eligible,pc.equal(x,v))
            mask=pc.and_(mask,pc.or_(earlier,eligible))

    idx=pc.indices_nonzero(mask)
    if not len(idx):return []
    ks=[pc.take(x,idx) for x in keys]
    if len(ks)==1:order=pc.sort_indices(ks[0])
    else:
        names=[str(i) for i in range(len(ks))]
        order=pc.sort_indices(pa.table(dict(zip(names,ks))),sort_keys=[(n,"ascending") for n in names])
    return pc.take(idx,order.slice(0,CAP)).to_pylist()

def row_key(keys,i):return tuple(x[i].as_py() for x in keys)
def row_display(k):return k[0] if len(k)==1 else list(k)

def tolerance_value(v):
    if type(v) not in (str,int) or not re.fullmatch(r"[+]?[0-9]{1,60}(?:\.[0-9]{1,30})?",str(v)):
        raise InvalidInput("Tolerance must be nonnegative plain decimal")
    return Decimal(str(v))

def units(v,scale):
    # Exact integer conversion without the default Decimal context rounding.
    t=v.as_tuple();digits=int("".join(map(str,t.digits)) or "0")
    shift=t.exponent+scale
    u=digits*10**shift if shift>=0 else digits//10**(-shift)
    return -u if t.sign else u

def from_units(value,scale):
    return Decimal((int(value<0),tuple(map(int,str(abs(value)))),-scale))
def numeric_params(t):
    return (19,0) if t==pa.int64() else (t.precision,t.scale)
def numeric_diff(x,y,t,tol):
    precision,scale=numeric_params(t)
    threshold=units(tol,scale)
    # Difference of two signed values cannot reach 2*10**precision.
    if threshold>=2*10**precision:return pa.array(np.zeros(len(x),dtype=np.bool_))
    if threshold==0:return pc.not_equal(x,y)
    wide=pa.decimal128(precision+1,scale)
    delta=pc.subtract(pc.cast(x,wide),pc.cast(y,wide))
    return pc.greater(pc.abs(delta),pa.scalar(from_units(threshold,scale),type=delta.type))
def numeric_sum(a,t):
    _,scale=numeric_params(t)
    s=pc.sum(pc.cast(a,pa.decimal128(38,scale))).as_py()
    return units(s,scale) if s is not None else 0

def verify(source,candidate,key,numeric=(),tolerance="0",*,scratch,buckets=128):
    keys=keys_arg(key);tol=tolerance_value(tolerance)
    if type(buckets) is not int or not 1<=buckets<=128:raise InvalidInput("Invalid partition count")
    if not isinstance(numeric,(list,tuple)) or any(type(n) is not str for n in numeric) or len(set(numeric))!=len(numeric) or set(keys)&set(numeric):
        raise InvalidInput("Invalid numeric fields")
    sn=schema_check(source.schema,keys);cn=schema_check(candidate.schema,keys)
    shared=[f for f in sn if f in cn and f not in keys]
    if not shared:raise InvalidInput("No shared value columns")
    for f in shared+keys:
        if source.schema.field(f).type!=candidate.schema.field(f).type:raise InvalidInput("Shared column type mismatch")
    for f in numeric:
        if f not in shared or not (source.schema.field(f).type==pa.int64() or decimal_type(source.schema.field(f).type)):
            raise InvalidInput("Numeric field requires int64 or decimal128")
    start=time.monotonic();root=Path(scratch).resolve(strict=True)
    if not root.is_dir():raise InvalidInput("Scratch must be directory")
    with tempfile.TemporaryDirectory(dir=root,prefix="rowfox-arrow-v2-") as d:
        p=Path(d);ap,na,ah,ab=split(source,p,"a",keys,numeric,buckets,MAX_DISK)
        bp,nb,bh,bb=split(candidate,p,"b",keys,numeric,buckets,MAX_DISK-ab)
        split_seconds=time.monotonic()-start
        top=Top();missing=added=matched=changed=0
        totals={f:[0,0] for f in numeric}
        for i,f in enumerate(sn):
            if f not in cn:top.total+=1;top.add((0,(),i),{"code":"MISSING_COLUMN","field":f})
        for i,f in enumerate(cn):
            if f not in sn:top.total+=1;top.add((1,(),i),{"code":"ADDED_COLUMN","field":f})
        for af,bf in zip(ap,bp):
            a,b=read_partition(af),read_partition(bf)
            native=None
            # Partitioning has already validated all key bytes and null/blank rules.
            # Mixed string/int64 keys can be matched directly in the trusted
            # partition buffers without creating two length-framed strings per row.
            av,bv=arrays(a,keys),arrays(b,keys)
            mixed=(len(keys)==2 and len([x for x in av if pa.types.is_string(x.type)])==1
                   and len([x for x in av if x.type==pa.int64()])==1
                   and _arrow_match is not None and hasattr(_arrow_match,"match_mixed"))
            if mixed:
                si=next(i for i,x in enumerate(av) if pa.types.is_string(x.type));ii=1-si
                def mixed_args(v):
                    st,it=v[si],v[ii]
                    if st.null_count or it.null_count:raise InvalidInput("Null key")
                    _,offsets,data=st.buffers();_,ints=it.buffers()
                    return offsets,data,st.offset,len(st),ints,it.offset
                try:native=_arrow_match.match_mixed(*mixed_args(av),*mixed_args(bv))
                except ValueError as e:raise InvalidInput("Invalid Arrow key buffers") from e
                if native is False:raise InvalidInput("Duplicate row key")
                if native is not None:
                    # Only textual components for the existing report ordering.
                    akt=[pc.cast(x,pa.string()) if x.type==pa.int64() else x for x in av]
                    bkt=[pc.cast(x,pa.string()) if x.type==pa.int64() else x for x in bv]
                    ak,bk=av[0],bv[0]
            if native is None:
                ak,akt=key_arrays(a,keys);bk,bkt=key_arrays(b,keys)
                if not mixed and _arrow_match is not None and pa.types.is_string(ak.type):
                    def args(k):
                        _,offsets,data=k.buffers();return offsets,data,k.offset,len(k)
                    try:native=_arrow_match.match(*args(ak),*args(bk))
                    except ValueError as e:raise InvalidInput("Invalid Arrow key buffers") from e
                    if native is False:raise InvalidInput("Duplicate row key")
            if native is None:
                ensure_unique(ak);ensure_unique(bk)
                bi=pc.index_in(ak,value_set=bk)
                am=pc.is_null(bi)
                li=pc.indices_nonzero(pc.invert(am));ri=pc.take(bi,li)
            else:
                ix=np.frombuffer(native,dtype="<i4")
                present=ix>=0
                am=pa.array(~present)
                li=pa.array(np.flatnonzero(present));ri=pa.array(ix[present])
            unmatched=np.ones(len(bk),dtype=np.bool_)
            unmatched[ri.to_numpy(zero_copy_only=True)]=False
            bm=pa.array(unmatched)
            mc,ac=len(ak)-len(li),len(bk)-len(ri);missing+=mc;added+=ac;matched+=len(li);top.total+=mc+ac
            for idx in top_positions(am,akt,top,2):
                k=row_key(akt,idx);top.add((2,k,0),{"code":"MISSING_ROW","row":row_display(k)})
            for idx in top_positions(bm,bkt,top,3):
                k=row_key(bkt,idx);top.add((3,k,0),{"code":"ADDED_ROW","row":row_display(k)})
            mk=None;row_changed=pa.array(np.zeros(len(li),dtype=np.bool_))
            for j,f in enumerate(sn):
                if f not in shared:continue
                aa,ba=arr(a,f),arr(b,f);t=aa.type
                if f in totals:
                    totals[f][0]+=numeric_sum(aa,t);totals[f][1]+=numeric_sum(ba,t)
                x,y=pc.take(aa,li),pc.take(ba,ri)
                if f in totals:diff=numeric_diff(x,y,t,tol)
                else:diff=pc.or_(pc.fill_null(pc.not_equal(x,y),False),pc.xor(pc.is_null(x),pc.is_null(y)))
                n=count(diff);top.total+=n;row_changed=pc.or_(row_changed,diff)
                if n and (len(top.heap)<CAP or top.heap[0].sort[0]>=4):
                    if mk is None:mk=[pc.take(k,li) for k in akt]
                    for index in top_positions(diff,mk,top,4):
                        k=row_key(mk,index);top.add((4,k,j),{"code":"CHANGED_CELL","row":row_display(k),"field":f,"expected":text(x[index].as_py()),"actual":text(y[index].as_py())})
            changed+=count(row_changed)
        ts=[]
        for f in numeric:
            _,scale=numeric_params(source.schema.field(f).type);av,bv=totals[f]
            ts.append({"field":f,"source":str(from_units(av,scale)),"candidate":str(from_units(bv,scale)),"equal":av==bv})
        report={"schema":"reportrift.compare.v1","status":"FAIL" if top.total else "PASS","source_sha256":ah,"candidate_sha256":bh,
                "source_rows":na,"candidate_rows":nb,"matched_rows":matched,"missing_rows":missing,"added_rows":added,"changed_rows":changed,"findings":top.list(),
                "totals":ts,"tolerance":str(tol),"scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."}
        if len(keys)>1:report["key_columns"]=keys
        if top.total>CAP:report.update(findings_total=top.total,findings_truncated=True)
        return {"report":report,"partition_seconds":split_seconds,"verification_seconds":time.monotonic()-start-split_seconds,"spill_bytes":ab+bb,"hash_scope":"framed Arrow IPC schema and original record batches; not original-container hashes"}
