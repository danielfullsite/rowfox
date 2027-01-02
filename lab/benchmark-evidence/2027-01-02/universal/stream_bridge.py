"""Experimental trusted Arrow record-batch -> existing exact CSV scale engine.

No materialized whole table, no lossy casts or null-as-empty conversion.
The returned hashes identify the canonical CSV snapshots actually verified,
not source Parquet/Arrow containers or external database truth.
Linux-only scale backend, caller-provided scratch, no network.
"""
import csv,io,tempfile
from pathlib import Path
from rowfox import core
from rowfox.scale import compare_scaled
import pyarrow as pa
MAX_BATCH_ROWS=8192
MAX_BATCH_BYTES=16*1024**2
MAX_ROWS=100_000_000

def category(t):
    if pa.types.is_string(t) or pa.types.is_large_string(t):return "string"
    if pa.types.is_boolean(t):return "boolean"
    if pa.types.is_integer(t):return "integer"
    if pa.types.is_decimal(t):return "decimal"
    raise core.InvalidInput("Scale bridge requires explicit flat text, boolean, integer or decimal columns.")

def schema_map(schema):
    core.names(schema.names)
    return {f.name:category(f.type) for f in schema}

def value_text(v,kind):
    if v is None:raise core.InvalidInput("Null is not equivalent to empty CSV text.")
    if kind=="decimal":return format(v,"f")
    return core.scalar(v)

def snapshot(reader,path,max_bytes):
    kinds=schema_map(reader.schema);n=0;written=0
    def make_bytes(rows):
        s=io.StringIO(newline="");w=csv.writer(s);w.writerows(rows)
        return s.getvalue().encode("utf8")
    def write(out,data):
        nonlocal written
        if written+len(data)>max_bytes:raise core.InvalidInput("Canonical snapshot exceeds requested byte bound.")
        out.write(data);written+=len(data)
    with path.open("xb") as out:
        write(out,make_bytes([reader.schema.names]))
        for batch in reader:
            if not isinstance(batch,pa.RecordBatch) or batch.schema!=reader.schema:
                raise core.InvalidInput("Arrow batch schema changed during verification.")
            if batch.num_rows>MAX_BATCH_ROWS or batch.nbytes>MAX_BATCH_BYTES or n+batch.num_rows>MAX_ROWS:
                raise core.InvalidInput("Arrow batch or row limit exceeded.")
            batch.validate(full=True)
            rows=([value_text(row[name],kind) for name,kind in kinds.items()] for row in batch.to_pylist())
            write(out,make_bytes(rows));n+=batch.num_rows
    if not n:raise core.InvalidInput("Empty scale source is unsupported.")
    return {"rows":n,"canonical_bytes":written}

def compare_streams(source,candidate,key,numeric=(),tolerance="0",*,scratch,max_bytes=1024**3):
    if not isinstance(source,pa.RecordBatchReader) or not isinstance(candidate,pa.RecordBatchReader):
        raise core.InvalidInput("Supply explicit local Arrow record-batch readers.")
    if type(max_bytes) is not int or max_bytes<1:raise core.InvalidInput("Invalid scratch byte bound.")
    a,b=schema_map(source.schema),schema_map(candidate.schema)
    for f in a.keys()&b.keys():
        if a[f]!=b[f]:raise core.InvalidInput("Shared Arrow column kind differs; explicit conversion required.")
    keys=core.key_columns(key)
    if any(a.get(k)!="string" or b.get(k)!="string" for k in keys):raise core.InvalidInput("Scale bridge keys must be textual.")
    if any(a.get(k) not in ("integer","decimal") or b.get(k) not in ("integer","decimal") for k in numeric):
        raise core.InvalidInput("Numeric columns require explicit integer or decimal types.")
    root=Path(scratch).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="rowfox-arrow-",dir=root) as d:
        d=Path(d);x=d/"source.csv";y=d/"candidate.csv"
        sx=snapshot(source,x,max_bytes);sy=snapshot(candidate,y,max_bytes)
        report=compare_scaled(x,y,key,numeric,tolerance,scratch=d)
        return {"schema":"rowfox.lab.arrow-scale.v1","source_snapshot":sx,"candidate_snapshot":sy,
                "scope":"Canonical CSV bytes derived losslessly from trusted flat Arrow batches; hashes refer to those bytes, not source containers.",
                "report":report}
