"""Deterministic artifact, JSON and approved-change checks.

No evaluation of expressions, regexes, document macros, code or network I/O.
"""
from __future__ import annotations

import hashlib
import re
from decimal import Decimal
from pathlib import Path

from .core import Table, InvalidInput, read_bytes, utf8, load_json, index_rows, scalar, decimal, compare, key_columns

MISSING = object()


def _pointer_tokens(pointer: str):
    if not isinstance(pointer, str) or len(pointer) > 4096:
        raise InvalidInput("JSON pointer must be a string up to 4096 characters.")
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise InvalidInput("JSON pointer must be empty or start with '/'.")
    tokens = pointer[1:].split("/")
    if len(tokens) > 100 or any(re.search(r"~(?![01])", t) for t in tokens):
        raise InvalidInput("Invalid or excessively deep JSON pointer.")
    return [t.replace("~1", "/").replace("~0", "~") for t in tokens]


def _at(obj, tokens):
    for token in tokens:
        if isinstance(obj, dict):
            obj = obj.get(token, MISSING)
        elif isinstance(obj, list) and re.fullmatch(r"0|[1-9][0-9]{0,8}", token):
            i = int(token)
            obj = obj[i] if i < len(obj) else MISSING
        else:
            return MISSING
        if obj is MISSING:
            break
    return obj


def _json_type(x):
    if x is None: return "null"
    if type(x) is bool: return "boolean"
    if type(x) in (int, Decimal): return "number"
    if type(x) is str: return "string"
    if type(x) is list: return "array"
    if type(x) is dict: return "object"
    return "missing"


def _equal_json(a, b, depth=0):
    if depth > 100:
        raise InvalidInput("JSON equality exceeds the nesting limit.")
    typ = _json_type(a)
    if typ != _json_type(b) or typ == "missing": return False
    if typ == "array":
        return len(a)==len(b) and all(_equal_json(x,y,depth+1) for x,y in zip(a,b))
    if typ == "object":
        return a.keys()==b.keys() and all(_equal_json(a[k],b[k],depth+1) for k in a)
    return a == b


def assert_json(path: Path, assertions, redact=False):
    if not isinstance(assertions,list) or not 1<=len(assertions)<=100:
        raise InvalidInput("JSON check needs 1–100 assertions.")
    raw=read_bytes(path)
    obj=load_json(raw)
    findings=[]
    for i, assertion in enumerate(assertions,1):
        if not isinstance(assertion,dict) or not {"pointer","op"}<=assertion.keys():
            raise InvalidInput("JSON assertions require pointer and op.")
        pointer=assertion["pointer"]
        tokens=_pointer_tokens(pointer)
        op=assertion["op"]
        has_value=op in ("equals","type","length")
        if set(assertion)!=({"pointer","op","value"} if has_value else {"pointer","op"}):
            raise InvalidInput("Unknown or missing JSON assertion fields.")
        value=assertion.get("value")
        got=_at(obj,tokens)
        if op=="exists": passed=got is not MISSING
        elif op=="absent": passed=got is MISSING
        elif op=="equals": passed=_equal_json(got,value)
        elif op=="type":
            if value not in ("null","boolean","number","string","array","object"):
                raise InvalidInput("Unsupported JSON type.")
            passed=_json_type(got)==value
        elif op=="length":
            if type(value) is not int or not 0<=value<=1_000_000:
                raise InvalidInput("JSON length must be an integer from 0 to 1,000,000.")
            passed=type(got) in (str,list,dict) and len(got)==value
        else: raise InvalidInput("Unsupported JSON assertion operation.")
        findings.append({"assertion":i,"pointer":f"pointer-{i}" if redact else pointer,"op":op,"status":"PASS" if passed else "FAIL"})
    return {"schema":"reportrift.json.v1","status":"PASS" if all(x["status"]=="PASS" for x in findings) else "FAIL","candidate_sha256":hashlib.sha256(raw).hexdigest(),"findings":findings,"scope":"Only explicit JSON Pointer assertions; not a complete JSON Schema implementation or semantic validation."}


def assert_artifact(path: Path, rules, redact=False):
    if not isinstance(rules,dict) or not rules or set(rules)-{"sha256","min_bytes","max_bytes","contains","not_contains"}:
        raise InvalidInput("Unsupported or empty artifact rules.")
    raw=read_bytes(path)
    sha=hashlib.sha256(raw).hexdigest()
    for field in ("min_bytes","max_bytes"):
        if field in rules and (type(rules[field]) is not int or not 0<=rules[field]<=16*1024*1024):
            raise InvalidInput("Artifact byte bounds must be integers from zero to 16 MiB.")
    if rules.get("min_bytes",0)>rules.get("max_bytes",16*1024*1024):
        raise InvalidInput("Artifact minimum exceeds maximum.")
    findings=[]
    def emit(op,yes,index=None):
        f={"op":op,"status":"PASS" if yes else "FAIL"}
        if index is not None: f["index"]=index
        findings.append(f)
    if "sha256" in rules:
        pin=rules["sha256"]
        if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-fA-F]{64}",pin):
            raise InvalidInput("Artifact SHA-256 must contain 64 hex characters.")
        emit("sha256",pin.lower()==sha)
    if "min_bytes" in rules: emit("min_bytes",len(raw)>=rules["min_bytes"])
    if "max_bytes" in rules: emit("max_bytes",len(raw)<=rules["max_bytes"])
    if "contains" in rules or "not_contains" in rules:
        content=utf8(raw)
        for op in ("contains","not_contains"):
            if op not in rules: continue
            patterns=rules[op]
            if not isinstance(patterns,list) or not 1<=len(patterns)<=100 or any(not isinstance(x,str) or not 1<=len(x)<=4096 for x in patterns):
                raise InvalidInput("Artifact text rules need 1–100 nonempty literals, each up to 4096 characters.")
            for n,pattern in enumerate(patterns,1):
                emit(op,(pattern in content)==(op=="contains"),n)
    return {"schema":"reportrift.artifact.v1","status":"PASS" if all(x["status"]=="PASS" for x in findings) else "FAIL","candidate_sha256":sha,"bytes":len(raw),"findings":findings,"scope":"Byte fingerprint, size and literal UTF-8 checks only; no document execution, visual inspection or semantic verification."}


def verify_edits(source: Table,candidate: Table,key: str | list[str],numeric: list[str],changes,redact=False):
    """Approved cells must change exactly; all other rows and cells must remain equivalent."""
    if not isinstance(changes,list) or not 1<=len(changes)<=1000:
        raise InvalidInput("Edit check requires 1–1000 explicit cell changes.")
    keys=key_columns(key)
    if not isinstance(numeric,list) or not all(isinstance(x,str) for x in numeric):
        raise InvalidInput("Edit key and numeric columns must be strings.")
    if set(keys).intersection(numeric) or len(set(numeric))!=len(numeric) or any(x not in source.columns for x in numeric):
        raise InvalidInput("Invalid edit numeric columns.")
    original=index_rows(source,key)
    replacements={}
    for edit in changes:
        if not isinstance(edit,dict) or set(edit)!={"row","field","before","after"}:
            raise InvalidInput("Edits require row, field, before and after.")
        row,field=edit["row"],edit["field"]
        if len(keys)>1:
            if not isinstance(row,list) or len(row)!=len(keys) or not all(isinstance(v,str) for v in row):
                raise InvalidInput("Composite edit row must list exact key components in declared order.")
            row=tuple(row)
        elif not isinstance(row,str):raise InvalidInput("Edit row must be a literal key string.")
        if not isinstance(field,str) or row not in original or field not in source.columns or field in keys:
            raise InvalidInput("Edit must target an existing non-key source cell.")
        if (row,field) in replacements: raise InvalidInput("Duplicate approved edit.")
        before,after=scalar(edit["before"]),scalar(edit["after"])
        actual=original[row][field]
        if field in numeric:
            if decimal(actual)!=decimal(before) or decimal(before)==decimal(after):
                raise InvalidInput("Approved numeric before must match source and after must change it.")
        elif actual!=before or before==after:
            raise InvalidInput("Approved before must match source and after must change it.")
        replacements[(row,field)]=after
    expected_rows=[]
    for row,val in original.items():
        expected_rows.append({f:replacements.get((row,f),v) for f,v in val.items()})
    expected=Table(source.columns,expected_rows,source.sha256,source.format)
    checked=compare(expected,candidate,key,numeric,redact=redact)
    return {"schema":"reportrift.edit.v1","status":checked["status"],"source_sha256":source.sha256,"candidate_sha256":candidate.sha256,"approved_edits":len(changes),"comparison":checked,"scope":"Compared candidate with a source-derived expected table: only explicitly approved edits may change, all other keyed cells and schema must match. Source digest identifies original bytes, not a serialized expected table."}
