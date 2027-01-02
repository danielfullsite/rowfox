"""Local, trusted in-memory verification prototype; not a production API.

Arrow is the interchange boundary. This is a new explicit typed contract,
not a replacement for the existing Rowfox flat string/reconciliation report.
All numeric equality/tolerance uses exact rational arithmetic. No hidden
coercion from binary float into an apparent decimal. No file/network reads,
queries, agents or publication; callers supply already materialized tables.
"""
from fractions import Fraction
from decimal import Decimal
import math
from rowfox import core

MAX_BYTES=64*1024*1024
MAX_NODES=1_000_000
MAX_DEPTH=64

def check_shape(rows,columns):
    if rows>core.MAX_ROWS or columns>core.MAX_COLS or rows*columns>MAX_NODES:
        raise core.InvalidInput("Universal lab table exceeds row/column/cell bounds.")

def from_pandas(frame,schema):
    """Require an explicit Arrow schema; reject NaN rather than map it to null."""
    import pandas as pd
    import pyarrow as pa
    if not isinstance(frame,pd.DataFrame) or not isinstance(schema,pa.Schema):
        raise core.InvalidInput("Expected pandas DataFrame and explicit Arrow schema.")
    check_shape(len(frame),len(frame.columns))
    if list(frame.columns)!=schema.names:
        raise core.InvalidInput("Pandas columns must match the explicit Arrow schema.")
    if int(frame.memory_usage(index=False,deep=True).sum())>MAX_BYTES:
        raise core.InvalidInput("Pandas input exceeds lab memory bounds.")
    # This adapter accepts scalar values only, with no implicit cross-kind
    # conversions. Check each converted Arrow scalar against the exact
    # original stored pandas scalar to catch narrowing, including float32.
    import numpy as np
    core.names(schema.names)
    def original(v,t):
        if v is None or v is pd.NA:return ("null",None)
        if isinstance(v,(bool,np.bool_)):
            if not pa.types.is_boolean(t):raise core.InvalidInput("Explicit boolean conversion required.")
            return ("boolean",bool(v))
        if isinstance(v,(float,np.floating)):
            if isinstance(v,np.floating) and v.dtype.itemsize>8:raise core.InvalidInput("Unsupported wide float.")
            if not math.isfinite(float(v)):raise core.InvalidInput("Nonfinite pandas input.")
            if not pa.types.is_floating(t):raise core.InvalidInput("Explicit conversion required for floating pandas value.")
            return ("number",Fraction(float(v)))
        if isinstance(v,(int,np.integer)):
            if not pa.types.is_integer(t):raise core.InvalidInput("Explicit integer conversion required.")
            return ("number",Fraction(int(v)))
        if isinstance(v,Decimal):
            if not v.is_finite() or not pa.types.is_decimal(t):raise core.InvalidInput("Explicit decimal conversion required.")
            return ("number",Fraction(v))
        if isinstance(v,str):
            if not (pa.types.is_string(t) or pa.types.is_large_string(t)):raise core.InvalidInput("Explicit string conversion required.")
            return ("string",v)
        raise core.InvalidInput("Unsupported pandas scalar; supply an explicit Arrow table.")
    for name,field in zip(frame.columns,schema):
        for v in frame[name]:original(v,field.type)
    try:table=pa.Table.from_pandas(frame,schema=schema,preserve_index=False,safe=True)
    except (pa.ArrowException,ValueError,TypeError) as e:raise core.InvalidInput("Pandas conversion failed.") from e
    if table.nbytes>MAX_BYTES:raise core.InvalidInput("Arrow conversion exceeds lab bounds.")
    remaining=[MAX_NODES]
    for name,field in zip(frame.columns,schema):
        for before,after in zip(frame[name],table[name]):
            if original(before,field.type)!=normalized(after.as_py(),field.type,remaining):
                raise core.InvalidInput("Pandas conversion would change a stored value.")
    return table

def as_arrow(value):
    import pyarrow as pa
    if isinstance(value,pa.RecordBatch):return pa.Table.from_batches([value])
    if isinstance(value,pa.Table):return value
    # A materialized Polars DataFrame can export Arrow directly. Lazy frames,
    # query objects, readers and generic duck-typed code are not executed.
    try:
        import polars as pl
        if isinstance(value,pl.DataFrame):
            check_shape(value.height,value.width)
            if value.estimated_size()>MAX_BYTES:raise core.InvalidInput("Polars input exceeds lab bounds.")
            return value.to_arrow()
    except ImportError:pass
    raise core.InvalidInput("Supply a materialized Arrow/Polars table; explicitly adapt pandas or materialize DuckDB results.")

def logical_type(t,depth=0):
    import pyarrow as pa
    if depth>MAX_DEPTH:raise core.InvalidInput("Nested schema exceeds depth limit.")
    p=pa.types
    if p.is_null(t):return "null"
    if p.is_boolean(t):return "boolean"
    if p.is_integer(t) or p.is_floating(t) or p.is_decimal(t):return "number"
    if p.is_string(t) or p.is_large_string(t):return "string"
    if p.is_struct(t):
        fields=list(t);core.names([f.name for f in fields])
        return ("object",tuple(sorted((f.name,logical_type(f.type,depth+1)) for f in fields)))
    if p.is_list(t) or p.is_large_list(t) or p.is_fixed_size_list(t):
        return ("array",logical_type(t.value_type,depth+1))
    raise core.InvalidInput("Unsupported Arrow logical type: "+str(t))

def normalized(value,t,remaining,depth=0):
    import pyarrow as pa
    remaining[0]-=1
    if remaining[0]<0 or depth>MAX_DEPTH:raise core.InvalidInput("Nested data exceeds node/depth limit.")
    if value is None:return ("null",None)
    p=pa.types
    if p.is_boolean(t):return ("boolean",value)
    if p.is_string(t) or p.is_large_string(t):return ("string",value)
    if p.is_integer(t) or p.is_decimal(t) or p.is_floating(t):
        if isinstance(value,float) and not math.isfinite(value):raise core.InvalidInput("Nonfinite Arrow value.")
        return ("number",Fraction(value))
    if p.is_struct(t):
        return ("object",{f.name:normalized(value[f.name],f.type,remaining,depth+1) for f in t})
    if p.is_list(t) or p.is_large_list(t) or p.is_fixed_size_list(t):
        return ("array",[normalized(v,t.value_type,remaining,depth+1) for v in value])
    raise core.InvalidInput("Unsupported Arrow value.")

def indexed(value,keys):
    a=as_arrow(value)
    check_shape(a.num_rows,a.num_columns)
    if a.nbytes>MAX_BYTES:raise core.InvalidInput("Arrow input exceeds lab memory bounds.")
    core.names(a.column_names)
    schema={f.name:logical_type(f.type) for f in a.schema}
    if any(schema.get(k)!="string" for k in keys):raise core.InvalidInput("Keys must be explicitly textual columns.")
    a.validate(full=True)
    remaining=[MAX_NODES];rows={}
    for batch in a.to_batches(max_chunksize=512):
        for raw in batch.to_pylist():
            row={f.name:normalized(raw[f.name],f.type,remaining) for f in a.schema}
            # Check every supported value, including unshared rows.
            key=tuple(row[k][1] for k in keys)
            if any(not isinstance(v,str) or not v.strip() for v in key):
                raise core.InvalidInput("Blank row key.")
            if key in rows:raise core.InvalidInput("Duplicate row key; choose a unique identifier.")
            rows[key]=row
    return schema,rows

def compare(source,candidate,key,*,tolerances=None):
    """Typed rows keyed by exact strings, ordered lists, unordered structs.
    Numeric comparison: Fractions of exact stored values (including binary64);
    explicit tolerance is an exact decimal at a typed path, relative to row.
    Schema differences are reported, not cast away. Values omitted by design.
    """
    keys=core.key_columns(key)
    tolerances={} if tolerances is None else tolerances
    if not isinstance(tolerances,dict):raise core.InvalidInput("Tolerances must map path tuples to decimals.")
    tol={}
    for path,v in tolerances.items():
        if type(path) is not tuple or not path or type(path[0]) is not str or path[0] in keys or any(type(x) not in (str,int) or (type(x) is int and x<0) for x in path):
            raise core.InvalidInput("Invalid tolerance path.")
        n=core.decimal(v)
        if n<0:raise core.InvalidInput("Negative tolerance.")
        tol[path]=Fraction(n)
    sa,a=indexed(source,keys);sb,b=indexed(candidate,keys)
    seen=set();total=0;findings=[]
    def emit(code,path,row=None,**extra):
        nonlocal total
        total+=1
        if len(findings)<5000:
            item=dict(code=code,path=list(path),**extra)
            if row is not None:item["row"]=list(row)
            findings.append(item)
    for f in sorted(sa.keys()|sb.keys()):
        if f not in sa:emit("ADDED_COLUMN",(f,))
        elif f not in sb:emit("MISSING_COLUMN",(f,))
        elif sa[f]!=sb[f]:emit("LOGICAL_TYPE_CHANGED",(f,))
    missing=a.keys()-b.keys();added=b.keys()-a.keys()
    for row in sorted(missing):emit("MISSING_ROW",(),row)
    for row in sorted(added):emit("ADDED_ROW",(),row)
    def walk(x,y,path,row):
        k,v=x;l,w=y
        if path in tol:
            if k=="number" and l=="number":seen.add(path)
            elif k!="null" or l!="null":raise core.InvalidInput("Tolerance does not refer to two numeric values.")
        if k!=l:emit("TYPE_CHANGED",path,row,expected_type=k,actual_type=l);return
        if k=="object":
            for f in sorted(v.keys()|w.keys()):
                if f not in v:emit("ADDED_VALUE",path+(f,),row)
                elif f not in w:emit("MISSING_VALUE",path+(f,),row)
                else:walk(v[f],w[f],path+(f,),row)
        elif k=="array":
            for i in range(max(len(v),len(w))):
                if i>=len(v):emit("ADDED_VALUE",path+(i,),row)
                elif i>=len(w):emit("MISSING_VALUE",path+(i,),row)
                else:walk(v[i],w[i],path+(i,),row)
        elif k=="number":
            if abs(v-w)>tol.get(path,0):emit("VALUE_CHANGED",path,row,value_type=k)
        elif v!=w:emit("VALUE_CHANGED",path,row,value_type=k)
    changed=0
    for row in sorted(a.keys()&b.keys()):
        before=total
        for f in sorted((a[row].keys()&b[row].keys())-set(keys)):
            walk(a[row][f],b[row][f],(f,),row)
        changed+=total!=before
    if seen!=set(tol):raise core.InvalidInput("A tolerance path had no comparable numeric values.")
    return dict(schema="rowfox.lab.universal.typed.v1",status="FAIL" if total else "PASS",
                source_rows=len(a),candidate_rows=len(b),matched_rows=len(a.keys()&b.keys()),
                missing_rows=len(missing),added_rows=len(added),changed_rows=changed,
                findings_total=total,findings_truncated=total>len(findings),findings=findings,
                scope="Exact typed in-memory values and declared path tolerances; logical schema and row membership; no source-truth or file-provenance claim.")
