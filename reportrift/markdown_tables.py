"""Deliberately strict Markdown pipe-table verification against a trusted table.

Only explicit pipe cells, a separator row, and optional surrounding prose are
supported. No Markdown rendering, HTML parsing, OCR or semantic inference.
"""
from __future__ import annotations
import hashlib,re
from decimal import Decimal,InvalidOperation
from pathlib import Path
from .core import Table,InvalidInput,read_bytes,utf8,names,compare,decimal,MAX_ROWS,MAX_COLS

SEPARATOR=re.compile(r":?-{3,}:?\Z")
NUMBER=re.compile(r"[+-]?[0-9]{1,60}(?:\.[0-9]{1,30})?(?:[eE][+-]?[0-9]{1,3})?\Z")
ORDINAL="__reportrift_ordinal__"

def _cells(line):
    line=line.strip()
    if not line.startswith("|") or not line.endswith("|") or len(line)<2:
        raise InvalidInput("Markdown table rows must begin and end with an explicit pipe.")
    backslashes=len(line[:-1])-len(line[:-1].rstrip("\\"))
    if backslashes%2:raise InvalidInput("Ambiguous final Markdown delimiter.")
    out=[];buf=[];i=1
    while i<len(line)-1:
        ch=line[i]
        if ch=="\\" and i+1<len(line)-1 and line[i+1] in ("|","\\"):
            buf.append(line[i+1]);i+=2;continue
        if ch=="|":
            out.append("".join(buf).strip(" \t"));buf=[]
            if len(out)>=MAX_COLS:raise InvalidInput("Markdown row exceeds column limit.")
        else:buf.append(ch)
        i+=1
    out.append("".join(buf).strip(" \t"))
    return out

def read_markdown(path:Path,table_index=None):
    if Path(path).suffix.lower() not in (".md",".markdown"):
        raise InvalidInput("Markdown candidate must end in .md or .markdown.")
    if table_index is not None and (type(table_index) is not int or table_index<1 or table_index>100):
        raise InvalidInput("Markdown table index must be 1–100.")
    raw=read_bytes(path)
    chunks=[];current=[]
    def close():
        if current:
            chunks.append(current[:]);current.clear()
            if len(chunks)>100:raise InvalidInput("Expected at most 100 Markdown pipe tables.")
    for line in utf8(raw).splitlines():
        stripped=line.strip()
        if stripped.startswith(("```","~~~")):
            raise InvalidInput("Fenced Markdown blocks are unsupported for table verification.")
        if stripped.startswith("|"):
            if line.startswith("    ") or line.startswith("\t"):
                raise InvalidInput("Indented code blocks are unsupported for table verification.")
            if len(current)>MAX_ROWS+1:raise InvalidInput("Markdown exceeds 50,000 rows.")
            current.append(_cells(stripped))
        elif stripped.endswith("|"):
            raise InvalidInput("Ambiguous partial Markdown pipe row.")
        else:close()
    close()
    if not chunks or len(chunks)>100:raise InvalidInput("Expected 1–100 explicit Markdown pipe tables.")
    if table_index is None and len(chunks)!=1:raise InvalidInput("Multiple Markdown tables: supply an explicit 1-based table index.")
    idx=(table_index or 1)-1
    if idx>=len(chunks):raise InvalidInput("Markdown table index does not exist.")
    table=chunks[idx]
    if len(table)<3:raise InvalidInput("Markdown table must contain header, separator and data.")
    def unsupported(cell):
        # Deliberate plain-cell subset: do not silently pretend to render markup.
        return any(c in cell for c in ("`","<",">","*","~~","__","](")) or ("&" in cell and ";" in cell) or bool(re.search(r"(?<![A-Za-z0-9])_[^_]+_(?![A-Za-z0-9])",cell))
    if any(unsupported(x) for x in table[0]):raise InvalidInput("Markdown formatting is unsupported in table headers.")
    cols=names(table[0])
    if len(table[1])!=len(cols) or not all(SEPARATOR.fullmatch(x) for x in table[1]):
        raise InvalidInput("Malformed Markdown table separator.")
    rows=[]
    for row in table[2:]:
        if len(row)!=len(cols):raise InvalidInput("Markdown row width differs from header.")
        if all(SEPARATOR.fullmatch(x) for x in row):raise InvalidInput("Repeated Markdown separator inside data.")
        # Refuse ambiguous markup; literal plain data only (including text such as NA/NULL).
        if any(unsupported(x) for x in row):
            raise InvalidInput("Markdown formatting, links, HTML or entities are unsupported; export a plain table.")
        rows.append(dict(zip(cols,row)))
    return Table(cols,rows,hashlib.sha256(raw).hexdigest(),"markdown"),idx+1

def _plain_numeric(value):
    if value is None or not isinstance(value,str) or not NUMBER.fullmatch(value):
        raise InvalidInput("Declared Markdown numeric cells must be bounded decimal or scientific notation.")
    try:normalized=format(Decimal(value),"f")
    except InvalidOperation as e:raise InvalidInput("Invalid Markdown numeric value.") from e
    # Existing exact decimal bounds apply to normalized representation. No rounding.
    decimal(normalized)
    return normalized

def verify_markdown(source:Table,candidate:Path,*,key=None,ordered=False,numeric=None,table_index=None,blank_as_empty=False,redact=False):
    numeric=[] if numeric is None else numeric
    if type(ordered) is not bool or type(blank_as_empty) is not bool:
        raise InvalidInput("Markdown ordered/blank_as_empty must be boolean.")
    if (key is None)==(not ordered) or (key is not None and (not isinstance(key,str) or not key)):
        raise InvalidInput("Choose an explicit unique key or opt in to ordered row comparison, not both.")
    if not isinstance(numeric,list) or not all(isinstance(x,str) for x in numeric) or len(set(numeric))!=len(numeric):
        raise InvalidInput("Numeric columns must be distinct strings.")
    output,chosen=read_markdown(candidate,table_index)
    if any(n not in source.columns or n not in output.columns for n in numeric):
        raise InvalidInput("Declared numeric column missing from Markdown or source.")
    if ordered and ORDINAL in source.columns+output.columns:
        raise InvalidInput("Reserved ordinal column already exists.")
    if key is not None and key in numeric:raise InvalidInput("Markdown key cannot be numeric-normalized.")
    def project(t):
        cols=list(t.columns)
        if ordered:cols=[ORDINAL]+cols
        rows=[]
        for i,row in enumerate(t.rows,1):
            new={}
            for k,v in row.items():
                if k in numeric:new[k]=_plain_numeric(v)
                elif v is None and blank_as_empty:new[k]=""
                else:new[k]=v
            if ordered:new[ORDINAL]=str(i)
            rows.append(new)
        return Table(cols,rows,t.sha256,t.format)
    result=compare(project(source),project(output),ORDINAL if ordered else key,numeric,redact=redact)
    return {"schema":"reportrift.markdown.v1","status":result["status"],"source_sha256":source.sha256,"candidate_sha256":output.sha256,"table_index":chosen,"ordered":ordered,"blank_as_empty":blank_as_empty,"comparison":result,"scope":"Explicit plain Markdown pipe table only; declared numeric scientific notation normalized exactly, no rendering or prose verification. Ordered mode compares row positions; blank equivalence is opt-in."}
