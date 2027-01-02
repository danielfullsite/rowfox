"""Experimental trusted Arrow batch bridge with native Arrow CSV encoding.
Uses existing exact Linux scale reconciliation; not a production file reader.
"""
from pathlib import Path
import shutil,tempfile,time
import pyarrow as pa
import pyarrow.csv as csv
from rowfox import core
from rowfox.scale import compare_scaled
MAX_ROWS=100_000_000
MAX_BATCH_ROWS=65_536
MAX_BATCH_BYTES=32*1024**2
RESERVE=512*1024**2

def category(t):
    if pa.types.is_string(t) or pa.types.is_large_string(t):return "string"
    if pa.types.is_boolean(t):return "boolean"
    if pa.types.is_integer(t):return "integer"
    if pa.types.is_decimal(t):
        # The scale worker accepts exact ordinary decimal notation, with
        # 60 integer/30 fractional digits. Reject out-of-contract declared scales.
        if not 0<=t.scale<=30 or max(t.precision-t.scale,0)>60:
            raise core.InvalidInput("Decimal schema exceeds exact scale contract.")
        return "decimal"
    raise core.InvalidInput("Unsupported flat Arrow scale type: "+str(t))

def schema_map(schema):
    core.names(schema.names)
    return {f.name:category(f.type) for f in schema}

def snapshot(reader,path,max_bytes):
    schema_map(reader.schema);n=written=0
    # Native CSV encoding quotes strings and emits exact scalar representations.
    # No nulls, nonfinite floats, nested values or implicit casts are admitted.
    def encode(batch,header):
        sink=pa.BufferOutputStream()
        csv.write_csv(batch,sink,write_options=csv.WriteOptions(include_header=header,batch_size=MAX_BATCH_ROWS,quoting_style="needed"))
        return sink.getvalue()
    def write(out,data):
        nonlocal written
        if written+data.size>max_bytes:raise core.InvalidInput("Canonical snapshot exceeds byte budget.")
        if shutil.disk_usage(path.parent).free<data.size+RESERVE:raise core.InvalidInput("Insufficient local scratch capacity.")
        out.write(memoryview(data));written+=data.size
    try:
        with path.open("xb") as out:
            empty=pa.RecordBatch.from_arrays([pa.array([],type=f.type) for f in reader.schema],schema=reader.schema)
            write(out,encode(empty,True))
            for batch in reader:
                if not isinstance(batch,pa.RecordBatch) or batch.schema!=reader.schema:
                    raise core.InvalidInput("Arrow batch schema changed.")
                if batch.num_rows>MAX_BATCH_ROWS or batch.nbytes>MAX_BATCH_BYTES or n+batch.num_rows>MAX_ROWS:
                    raise core.InvalidInput("Arrow batch or row budget exceeded.")
                batch.validate(full=True)
                if any(x.null_count for x in batch.columns):
                    raise core.InvalidInput("Null cannot be represented as empty CSV text.")
                write(out,encode(batch,False));n+=batch.num_rows
    except (pa.ArrowException,UnicodeError,OSError) as e:
        raise core.InvalidInput("Arrow snapshot did not complete.") from e
    if not n:raise core.InvalidInput("Empty input.")
    return {"rows":n,"canonical_bytes":written}

def compare_streams(source,candidate,key,numeric=(),tolerance="0",*,scratch,max_bytes=1024**3):
    if not isinstance(source,pa.RecordBatchReader) or not isinstance(candidate,pa.RecordBatchReader):
        raise core.InvalidInput("Supply trusted local Arrow record-batch readers.")
    if type(max_bytes) is not int or max_bytes<1:raise core.InvalidInput("Invalid snapshot budget.")
    a,b=schema_map(source.schema),schema_map(candidate.schema)
    for f in a.keys()&b.keys():
        if a[f]!=b[f]:raise core.InvalidInput("Shared Arrow column type kind differs.")
    keys=core.key_columns(key)
    if any(a.get(k)!="string" or b.get(k)!="string" for k in keys):raise core.InvalidInput("Explicit textual keys required.")
    if any(a.get(k) not in ("integer","decimal") or b.get(k) not in ("integer","decimal") for k in numeric):
        raise core.InvalidInput("Explicit integer or decimal numeric columns required.")
    root=Path(scratch).resolve(strict=True)
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="rowfox-arrow-fast-",dir=root) as d:
        d=Path(d);x=d/"source.csv";y=d/"candidate.csv"
        sx=snapshot(source,x,max_bytes);sy=snapshot(candidate,y,max_bytes);snapshot_seconds=time.monotonic()-start
        r=compare_scaled(x,y,key,numeric,tolerance,scratch=d)
        return {"schema":"rowfox.lab.arrow-scale.native.v1","source_snapshot":sx,"candidate_snapshot":sy,
                "snapshot_seconds":snapshot_seconds,"verification_seconds":time.monotonic()-start-snapshot_seconds,
                "scope":"Exact trusted flat Arrow values converted to canonical CSV; hashes refer to generated CSV snapshots, not original containers.",
                "report":r}
