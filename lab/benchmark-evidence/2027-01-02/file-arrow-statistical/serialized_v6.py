"""Experimental explicit full-report JSON bytes API; no count-only shortcut.
For eligible flat JSON, construct native findings directly as JSON bytes.
Existing object API and its report semantics are unchanged.
"""
import hashlib,json
from pathlib import Path
from rowfox import core
LIMIT=128*1024**2

def encode_report(report):
    result=bytearray()
    enc=json.JSONEncoder(ensure_ascii=True,separators=(",",":"),allow_nan=False)
    for piece in enc.iterencode(report):
        raw=piece.encode("ascii")
        if len(raw)>LIMIT-len(result):raise core.InvalidInput("Serialized report exceeds 128 MiB.")
        result.extend(raw)
    return bytes(result)

def serialize_compare(source,candidate,key,numeric=(),tolerance="0",redact=False,
                      source_sheet=None,candidate_sheet=None):
    source,candidate=Path(source),Path(candidate)
    if not (source.suffix.lower()==candidate.suffix.lower()==".json" and source_sheet is None and candidate_sheet is None
            and core._text_table and type(key) is str and key.strip() and not numeric and tolerance=="0" and not redact):
        return encode_report(core.compare_files(source,candidate,key,list(numeric),tolerance,redact,source_sheet,candidate_sheet))
    from rowfox import _scan
    a,b=core.read_bytes(source),core.read_bytes(candidate)
    k=key.encode("utf8","surrogatepass")
    delta=None
    escaped=b"\\" in a or b"\\" in b
    try:
        if escaped and len(a)+len(b)>=131072:
            try:from rowfox import _escapescan
            except ImportError:_escapescan=None
            if _escapescan is not None and hasattr(_escapescan,"json_canonical_escape_bytes"):
                delta=_escapescan.json_canonical_escape_bytes(a,b,k)
        if delta is None and hasattr(_scan,"json_report_bytes"):delta=_scan.json_report_bytes(a,b,k)
        if delta is None and escaped and len(a)+len(b)<131072:
            try:from rowfox import _escapescan
            except ImportError:_escapescan=None
            if _escapescan is not None and hasattr(_escapescan,"json_canonical_escape_bytes"):
                delta=_escapescan.json_canonical_escape_bytes(a,b,k)
    except ValueError as e:raise core.InvalidInput(str(e)) from e
    if delta is False:raise core.InvalidInput("Duplicate row key; choose a unique identifier.")
    if delta is None:
        # The same immutable snapshots, never re-open the files after fallback.
        return encode_report(core.compare(core._read_data(source,a,None),core._read_data(candidate,b,None),key,list(numeric),tolerance,redact))
    header,na,nb,missing,added,cells,changed,count,mc,ac=delta
    core.names(header)
    membership=[{"code":"MISSING_ROW","row":x} for x in missing[:5000]]
    membership.extend({"code":"ADDED_ROW","row":x} for x in added[:5000-len(membership)])
    # Native serialized findings already apply the membership cap; empty
    # non-lazy paths may still return an empty ordinary list.
    if isinstance(cells,list):
        if cells:raise core.InvalidInput("Invalid serialized native response.")
        cells=b"[]"
    if not isinstance(cells,bytes) or not cells.startswith(b"[") or not cells.endswith(b"]"):
        raise core.InvalidInput("Invalid serialized native response.")
    if membership:
        # Small membership arrays use the C JSON encoder; for long keys keep
        # the bounded streaming encoder. Worst-case ASCII escapes <= 12 bytes
        # per Unicode codepoint, plus bounded structural overhead.
        if sum(len(f["row"]) for f in membership) <= 1024**2:
            prefix=json.dumps(membership,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode("ascii")[:-1]
        else:
            prefix=encode_report(membership)[:-1]
    else:
        prefix=b"["
    cellbody=memoryview(cells)[1:-1]
    sep=b"," if membership and cellbody else b""
    total=count+mc+ac
    ah=hashlib.sha256(a).hexdigest()
    bh=ah if a==b else hashlib.sha256(b).hexdigest()
    # Fixed single-key, nonnumeric, nonredacted report contract. Every
    # interpolation here is a verified count, ASCII SHA-256, or fixed token.
    # Keep the object API unchanged and parity-test all decoded fields.
    head=(b'{"schema":"reportrift.compare.v1","status":"%s","source_sha256":"%s","candidate_sha256":"%s",'
          b'"source_rows":%d,"candidate_rows":%d,"matched_rows":%d,"missing_rows":%d,"added_rows":%d,"changed_rows":%d,'
          b'"totals":[],"tolerance":"0","scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."'
          % (b"FAIL" if total else b"PASS",ah.encode("ascii"),bh.encode("ascii"),na,nb,na-mc,mc,ac,changed))
    if total>5000:head+=b',"findings_total":%d,"findings_truncated":true'%total
    head+=b',"findings":'
    if len(head)+len(prefix)+len(sep)+len(cellbody)+2>LIMIT:
        raise core.InvalidInput("Serialized report exceeds 128 MiB.")
    return b"".join((head,prefix,sep,cellbody,b"]}"))
