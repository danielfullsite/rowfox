"""Experimental, local-only adapters. Not a production reader or security-reviewed API.

Nested JSON uses exact typed value semantics, independent of the flat-table
report contract. Columnar input uses the existing flat-table scalar contract.
Arrow IPC and Parquet inputs here must be trusted local fixtures: metadata
bounds are useful checks, not a guarantee against hostile compressed input.
"""
from decimal import Decimal
from pathlib import Path
import hashlib
from rowfox import core

MAX_NODES=1_000_000
MAX_DEPTH=64
MAX_COLUMNAR_BYTES=64*1024*1024

def kind(x):
    t=type(x)
    if t is dict:return "object"
    if t is list:return "array"
    if t is str:return "string"
    if t is bool:return "boolean"
    if t in (int,Decimal):return "number"
    if x is None:return "null"
    raise core.InvalidInput("Unsupported nested value.")

def validate_nested(root):
    nodes=0;stack=[(root,0)]
    while stack:
        v,d=stack.pop();nodes+=1
        if nodes>MAX_NODES or d>MAX_DEPTH:
            raise core.InvalidInput("Nested document exceeds node/depth limit.")
        t=kind(v)
        if t=="object":stack.extend((x,d+1) for x in v.values())
        elif t=="array":stack.extend((x,d+1) for x in v)
    return nodes

def compare_nested(a,b):
    """JSON objects unordered, arrays ordered, bool/null/string typed;
    equivalent exact decimal numeric values compare equal. Paths are typed
    JSON segment arrays, not ambiguous dotted strings."""
    raw_a,raw_b=(core.read_bytes(Path(x)) for x in (a,b))
    x,y=(core.load_json(raw) for raw in (raw_a,raw_b))
    source_nodes,candidate_nodes=validate_nested(x),validate_nested(y)
    total=0;findings=[]
    def emit(code,path,**extra):
        nonlocal total
        total+=1
        if len(findings)<5000:findings.append(dict(code=code,path=list(path),**extra))
    def walk(x,y,path):
        k,l=kind(x),kind(y)
        if k!=l:emit("TYPE_CHANGED",path,expected_type=k,actual_type=l);return
        if k=="object":
            for key in sorted(x.keys()|y.keys()):
                p=path+(key,)
                if key not in y:emit("MISSING_VALUE",p)
                elif key not in x:emit("ADDED_VALUE",p)
                else:walk(x[key],y[key],p)
        elif k=="array":
            for i in range(max(len(x),len(y))):
                p=path+(i,)
                if i>=len(y):emit("MISSING_VALUE",p)
                elif i>=len(x):emit("ADDED_VALUE",p)
                else:walk(x[i],y[i],p)
        elif x!=y:emit("VALUE_CHANGED",path,value_type=k)
    walk(x,y,())
    return dict(schema="rowfox.lab.nested.v1",status="FAIL" if total else "PASS",source_sha256=hashlib.sha256(raw_a).hexdigest(),candidate_sha256=hashlib.sha256(raw_b).hexdigest(),source_nodes=source_nodes,candidate_nodes=candidate_nodes,findings_total=total,findings_truncated=total>len(findings),findings=findings,scope="Exact typed JSON values, ordered arrays, unordered object fields; no source-truth claim.")

def arrow_schema(schema,pa):
    core.names(schema.names)
    for f in schema:
        t=f.type
        if not (pa.types.is_string(t) or pa.types.is_large_string(t) or pa.types.is_boolean(t) or pa.types.is_integer(t) or pa.types.is_decimal(t) or pa.types.is_null(t)):
            raise core.InvalidInput("Unsupported columnar type; explicit conversion required: "+str(t))

def table_from_arrow(table, raw_sha256):
    import pyarrow as pa
    arrow_schema(table.schema,pa)
    if table.num_rows>core.MAX_ROWS or table.nbytes>MAX_COLUMNAR_BYTES or table.num_columns*table.num_rows>MAX_NODES:
        raise core.InvalidInput("Columnar table exceeds lab bounds.")
    table.validate(full=True)
    rows=[]
    for batch in table.to_batches(max_chunksize=1024):
        rows.extend({k:core.scalar(v) for k,v in row.items()} for row in batch.to_pylist())
    return core.Table(list(table.column_names),rows,raw_sha256,"arrow")

def read_trusted_columnar(path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    path=Path(path);raw=core.read_bytes(path);buf=pa.BufferReader(raw)
    try:
        if path.suffix.lower()==".parquet":
            r=pq.ParquetFile(buf)
            m=r.metadata
            arrow_schema(r.schema_arrow,pa)
            if m.num_rows>core.MAX_ROWS or m.num_columns>core.MAX_COLS or m.num_row_groups>1024 or sum(m.row_group(i).total_byte_size for i in range(m.num_row_groups))>MAX_COLUMNAR_BYTES:
                raise core.InvalidInput("Parquet metadata exceeds lab bounds.")
            if m.num_rows*m.num_columns>MAX_NODES:raise core.InvalidInput("Parquet cell limit.")
            table=r.read(use_threads=False)
        elif path.suffix.lower() in (".arrow",".feather"):
            r=pa.ipc.open_file(buf)
            arrow_schema(r.schema,pa)
            if r.num_record_batches>1024:raise core.InvalidInput("Arrow batch count exceeds lab bounds.")
            batches=[];rows=bytes_=0
            for i in range(r.num_record_batches):
                batch=r.get_batch(i);rows+=batch.num_rows;bytes_+=batch.nbytes
                if rows>core.MAX_ROWS or bytes_>MAX_COLUMNAR_BYTES or rows*len(r.schema)>MAX_NODES:
                    raise core.InvalidInput("Arrow batch exceeds lab bounds.")
                batches.append(batch)
            table=pa.Table.from_batches(batches,schema=r.schema)
        else: raise core.InvalidInput("Unsupported columnar format.")
        return table_from_arrow(table,hashlib.sha256(raw).hexdigest())
    except (pa.ArrowException,OverflowError) as exc:
        raise core.InvalidInput("Invalid columnar input.") from exc

def compare_columnar(a,b,key,numeric=(),tolerance="0"):
    def read(p):
        p=Path(p)
        return read_trusted_columnar(p) if p.suffix.lower() in (".parquet",".arrow",".feather") else core.read_table(p)
    return core.compare(read(a),read(b),key,list(numeric),tolerance)
