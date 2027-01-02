"""Strict, bounded reconciliation. No network, file mutation or formula execution."""
from __future__ import annotations

import csv
import hashlib
import io
import os
import json
import re
import zipfile
from functools import lru_cache
from dataclasses import dataclass
from decimal import Decimal, localcontext, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLS = 1000
MAX_ZIP_BYTES = 64 * 1024 * 1024
DECIMAL = re.compile(r"[+-]?[0-9]{1,60}(?:\.[0-9]{1,30})?\Z")

class InvalidInput(ValueError):
    pass

def read_bytes(path: Path) -> bytes:
    if not path.is_file():
        raise InvalidInput("Input must be an existing regular file.")
    with path.open("rb") as f:
        # Avoid reserving the entire input limit for each small file. Keep
        # the hard cap even if the file grows after the descriptor is open.
        size = min(os.fstat(f.fileno()).st_size, MAX_BYTES)
        data = f.read(size + 1)
        if len(data) > size and size < MAX_BYTES:
            data += f.read(MAX_BYTES + 1 - len(data))
    if len(data) > MAX_BYTES:
        raise InvalidInput("Input exceeds 16 MiB.")
    return data

def utf8(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise InvalidInput("Input must be UTF-8.") from exc

def duplicate_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise InvalidInput("Duplicate JSON object field.")
        out[k] = v
    return out

def load_json(data: bytes):
    def reject_constant(_):
        raise InvalidInput("Non-finite JSON number.")
    def bounded_int(value):
        if len(value.lstrip("-")) > 90:
            raise InvalidInput("JSON integer exceeds limit.")
        return int(value)
    def bounded_float(value):
        if len(value)>128:
            raise InvalidInput("JSON decimal exceeds limit.")
        try:
            number=Decimal(value)
            if not number.is_finite() or abs(number.adjusted())>1000:
                raise InvalidInput("JSON decimal exponent exceeds limit.")
            return number
        except InvalidOperation as exc:
            raise InvalidInput("Invalid JSON decimal.") from exc
    try:
        return json.loads(utf8(data), object_pairs_hook=duplicate_pairs,
                          parse_float=bounded_float, parse_int=bounded_int, parse_constant=reject_constant)
    except (json.JSONDecodeError, RecursionError) as e:
        raise InvalidInput("Invalid JSON.") from e

def scalar(v, *, xlsx=False):
    # Textual cross-format equivalence; numeric comparison is explicit.
    if v is None: return None
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (str, int, Decimal)) and not isinstance(v, bool):
        return str(v)
    if xlsx and isinstance(v, float):
        # XLSX numeric cells are read through openpyxl as Python numbers.
        # Exact financial audit should use decimal strings in the source.
        return str(v)
    raise InvalidInput("Only scalar cells are supported; convert dates/nested data to explicit strings.")

def decimal(v) -> Decimal:
    if v is None or not isinstance(v, (str, Decimal, int)):
        raise InvalidInput("Numeric value is missing or invalid.")
    text = str(v)
    if not DECIMAL.fullmatch(text):
        raise InvalidInput("Use plain decimal values, up to 60 integer and 30 fractional digits (no currency, grouping, exponent or NaN).")
    try: return Decimal(text)
    except InvalidOperation as e: raise InvalidInput("Invalid numeric value.") from e

def names(values):
    if not values or len(values) > MAX_COLS or any(not isinstance(x, str) or not x.strip() for x in values):
        raise InvalidInput("A nonempty unique header with at most 1,000 columns is required.")
    if len(set(values)) != len(values):
        raise InvalidInput("Duplicate column names.")
    return list(values)

@dataclass(frozen=True)
class Table:
    columns: list[str]
    rows: list[dict[str, str | None]]
    sha256: str
    format: str

try:
    from ._scan import text_table as _text_table
except ImportError:
    _text_table = None


def _inline_parts(payload):
    """Recognize a single, dense inline-string grid. Parse its XML envelope too."""
    if _text_table is None or not payload.startswith(b'<worksheet '):
        return None
    start = payload.find(b'<sheetData>')
    end = payload.rfind(b'</sheetData>')
    if start < 0 or end <= start:
        return None
    start += len(b'<sheetData>')
    if start + len(payload) - end > 65536:
        return None
    envelope = payload[:start] + payload[end:]
    # The native grammar consumes every byte of the grid and rejects markup
    # inside values. Only the bounded envelope goes through an XML parser.
    if b'<!' in envelope or b'<?' in envelope:
        return None
    root = ET.fromstring(envelope)
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    grids = list(root.iter(ns + 'sheetData'))
    if root.tag != ns + 'worksheet' or len(grids) != 1 or grids[0] not in root:
        return None
    if any(e.tag.rsplit('}', 1)[-1] in ('row', 'c', 'f') for e in root.iter()):
        return None
    return start, end, envelope


def _inline_rows(payload):
    parts = _inline_parts(payload)
    if parts is None:
        return None
    start, end, envelope = parts
    grid = _text_table(payload[start:end], True)
    if grid is not None:
        return grid, envelope


def _open_tables(data, fast):
    import openpyxl
    if fast:
        # Read original workbook metadata and relationships. The dense grid
        # was parsed in full already. Avoid walking it again for dimensions.
        from openpyxl.reader.excel import ExcelReader
        reader = ExcelReader(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        archive = reader.archive
        original = archive.open

        def open_entry(name, *args, **kwargs):
            if name in fast:
                return io.BytesIO(fast[name][1])
            return original(name, *args, **kwargs)

        try:
            archive.open = open_entry
            reader.read()
            return reader.wb
        finally:
            del archive.open
    return openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)


class _SheetBounds:
    """Check coordinates on start events without building a second element tree."""

    def __init__(self):
        self.row_number = 0
        self.column = 0

    def start(self, tag, attrs):
        kind = tag.rsplit("}", 1)[-1]
        raw = attrs.get("r")
        if kind == "row":
            self.column = 0
            if raw is None:
                self.row_number += 1
                return
            if not raw.isdigit() or len(raw) > 6 or int(raw) > MAX_ROWS + 1:
                raise InvalidInput("XLSX row coordinate exceeds limits.")
            if int(raw) <= self.row_number:
                raise InvalidInput("Duplicate or out-of-order XLSX row.")
            self.row_number = int(raw)
        elif kind == "c" and not raw:
            self.column += 1
        elif kind == "c":
            match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,5})", raw)
            if not match:
                raise InvalidInput("Unsupported XLSX cell coordinate.")
            n = 0
            for letter in match.group(1):
                n = n * 26 + ord(letter) - 64
            if n > MAX_COLS or int(match.group(2)) > MAX_ROWS + 1:
                raise InvalidInput("XLSX cell coordinate exceeds limits.")

            if int(match.group(2)) != self.row_number or n <= self.column:
                raise InvalidInput("Ambiguous XLSX cell position.")
            self.column = n

    def doctype(self, name, pubid, system):
        raise InvalidInput("XLSX DTDs/entities unsupported.")


def read_table(path: Path, sheet: str | None = None) -> Table:
    path = Path(path)
    return _read_data(path, read_bytes(path), sheet)


def _dense_sheet(data):
    """Extract a single inline worksheet and its bounded, uncompressed metadata."""
    name = "xl/worksheets/sheet1.xml"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if (len(entries) > 32 or sum(i.file_size for i in entries) > MAX_ZIP_BYTES
                or any(i.flag_bits & 1 for i in entries)
                or len({i.filename for i in entries}) != len(entries)
                or sum(i.file_size for i in entries if i.filename != name) > 65536
                or [i.filename for i in entries if i.filename.startswith("xl/worksheets/")] != [name]):
            return None
        payload = archive.read(name)
        parts = _inline_parts(payload)
        if parts is None:
            return None
        start, end, envelope = parts
        metadata = {i.filename: archive.read(i) for i in entries if i.filename != name}
        metadata[name] = envelope
        return payload[start:end], metadata


@lru_cache(maxsize=1)
def _default_metadata():
    """Generate one reference layout in RAM. Never cache input files or user metadata."""
    from openpyxl import Workbook
    from openpyxl.writer.excel import ExcelWriter

    class MetadataWriter(ExcelWriter):
        def write_worksheet(self, ws):
            # Register the empty sheet without creating any temporary files.
            self.manifest.append(ws)

    book = Workbook()
    book.active.title = "RowfoxReference"
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        MetadataWriter(book, archive).write_data()
    with zipfile.ZipFile(stream) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _default_layout(meta):
    """Fast path only for one ordinary sheet with default workbook metadata."""
    from openpyxl.packaging.core import DocumentProperties

    template = _default_metadata()
    sheet = "xl/worksheets/sheet1.xml"
    if meta.keys() != template.keys() | {sheet}:
        return False
    for name, expected in template.items():
        value = meta[name]
        if name == "xl/workbook.xml":
            # XML serializers may place the relationship namespace before
            # the name attribute. Match the locally generated reference
            # byte-for-byte except for that one restricted sheet name.
            prefix, marker, suffix = expected.partition(b'name="RowfoxReference"')
            if not marker or not value.startswith(prefix + b'name="') or not value.endswith(b'"' + suffix):
                return False
            name_bytes = value[len(prefix) + len(b'name="') : len(value) - len(b'"' + suffix)]
            if not re.fullmatch(rb'[A-Za-z0-9_ .-]{1,31}', name_bytes):
                return False
            value = expected
        elif name == "docProps/core.xml":
            if b"<!" in value or b"\x00" in value or not value.startswith(b"<cp:coreProperties "):
                return False
            DocumentProperties.from_tree(ET.fromstring(value))
            continue
        if value != expected:
            return False
    # The grid grammar already verified each cell. Dimension metadata and
    # nonstandard sheet features must go through the ordinary workbook reader.
    envelope = meta[sheet]
    return (envelope.startswith(b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">')
            and envelope.count(b"xmlns") == 1 and b"dimension" not in envelope
            and b"sheetData></sheetData>" in envelope)


def _xlsx_delta(a, b, key):
    from . import _scan
    if not hasattr(_scan, "inline_changes"):
        return None
    try:
        left, right = _dense_sheet(a), _dense_sheet(b)
        if not left or not right:
            return None
        delta = _scan.inline_changes(left[0], right[0], key)
        if delta is None:
            return None
        # Validate workbook relationships and dimensions with openpyxl.
        # Only share validation for byte-identical metadata in this pair.
        name = "xl/worksheets/sheet1.xml"
        books = [(a, left[1])]
        if left[1] != right[1]:
            books.append((b, right[1]))
        for data, meta in books:
            if _default_layout(meta):
                continue
            wb = _open_tables(data, {name: (None, meta[name])})
            try:
                if len(wb.sheetnames) != 1:
                    return None
                ws = wb[wb.sheetnames[0]]
                if (getattr(ws, "_worksheet_path", None) != name or
                        (ws.max_row and ws.max_row > MAX_ROWS+1) or
                        (ws.max_column and ws.max_column > MAX_COLS)):
                    return None
            finally:
                wb.close()
        return delta
    except (ValueError, KeyError, OSError, RuntimeError, ImportError, TypeError,
            AttributeError, IndexError, ET.ParseError, zipfile.BadZipFile):
        # The regular path converts workbook errors into InvalidInput.
        return None


def compare_files(source, candidate, key, numeric, tolerance="0", redact=False,
                  source_sheet=None, candidate_sheet=None):
    """Read both snapshots exactly once. Shared rows stay private to this comparison."""
    source, candidate = Path(source), Path(candidate)
    if (source.suffix.lower() == candidate.suffix.lower()
            and source.suffix.lower() in (".json", ".xlsx")
            and source_sheet is None and candidate_sheet is None and _text_table):
        from . import _scan
        a, b = read_bytes(source), read_bytes(candidate)
        excel = source.suffix.lower() == ".xlsx"
        if (hasattr(_scan, "json_changes") and not redact and type(key) is str
                and key.strip() and not numeric and tolerance == "0"):
            encoded = key.encode("utf8", "surrogatepass")
            delta = _xlsx_delta(a, b, encoded) if excel else getattr(_scan, "json_report_changes", _scan.json_changes)(a, b, encoded)
            if delta is not None:
                header, na, nb, missing, added, cells, changed, count = delta[:8]
                missing_count, added_count = delta[8:] if len(delta)==10 else (len(missing), len(added))
                names(header)
                # The native delta caps cell findings at 5000 already.
                # Avoid generators and list copies on the frequent no-row-change case.
                if cells and isinstance(cells[0], dict):
                    # New native report path has already applied the membership
                    # cap and built the final cell dictionaries.
                    if not missing and not added:
                        findings = cells
                    else:
                        findings = [{"code": "MISSING_ROW", "row": k} for k in missing[:5000]]
                        findings.extend({"code": "ADDED_ROW", "row": k} for k in added[:5000-len(findings)])
                        findings.extend(cells)
                elif not missing and not added:
                    findings = [
                        {"code": "CHANGED_CELL", "row": k, "field": f, "expected": u, "actual": v}
                        for k, f, u, v in cells
                    ]
                else:
                    findings = [{"code": "MISSING_ROW", "row": k} for k in missing[:5000]]
                    findings.extend([{"code": "ADDED_ROW", "row": k} for k in added[:5000-len(findings)]])
                    findings.extend([
                        {"code": "CHANGED_CELL", "row": k, "field": f, "expected": u, "actual": v}
                        for k, f, u, v in cells[:5000-len(findings)]
                    ])
                return _report(hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest(),
                               na, nb, missing, added, changed, findings,
                               count + missing_count + added_count, [], "0", [key], False,
                               missing_count=missing_count, added_count=added_count)
        pair = _scan.json_pair(a,b) if not excel and hasattr(_scan, "json_pair") else None
        if pair is not None:
            left, right = (Table(names(cols), rows, hashlib.sha256(raw).hexdigest(), "json")
                           for (cols,rows),raw in zip(pair,(a,b)))
        else:
            left, right = _read_data(source,a,None), _read_data(candidate,b,None)
    else:
        left = read_table(source,source_sheet)
        right = read_table(candidate,candidate_sheet)
    return compare(left,right,key,numeric,tolerance,redact)


def _read_data(path, data, sheet):
    digest = hashlib.sha256(data).hexdigest()
    ext = path.suffix.lower()
    rows = []
    if ext in (".csv", ".tsv"):
        if sheet is not None: raise InvalidInput("Sheet options require XLSX.")
        try:
            reader = csv.reader(io.StringIO(utf8(data), newline=""), delimiter="\t" if ext == ".tsv" else ",", strict=True)
            cols = names(next(reader, []))
            for line in reader:
                if len(rows) >= MAX_ROWS: raise InvalidInput("Input exceeds 50,000 data rows.")
                if len(line) != len(cols): raise InvalidInput("CSV/TSV row width differs from header.")
                rows.append(dict(zip(cols, line)))
        except csv.Error as e:
            raise InvalidInput("Malformed CSV/TSV.") from e
    elif ext == ".json":
        if sheet is not None: raise InvalidInput("Sheet options require XLSX.")
        fast = _text_table(data, False) if _text_table else None
        if fast is not None:
            return Table(names(fast[0]), fast[1], digest, "json")
        obj = load_json(data)
        if not isinstance(obj, list) or not obj or not all(isinstance(x,dict) for x in obj):
            raise InvalidInput("JSON must be a nonempty array of flat objects.")
        if len(obj) > MAX_ROWS: raise InvalidInput("Input exceeds 50,000 data rows.")
        cols = names(list(obj[0]))
        # The decoder owns these dictionaries. Preserve input order and normalize
        # only non-text values, without allocating a second set of rows.
        header = obj[0].keys()
        for row in obj:
            if row.keys() != header:
                raise InvalidInput("JSON rows must have identical columns.")
            for k, value in row.items():
                if type(value) is not str:
                    row[k] = scalar(value)
        rows = obj
    elif ext == ".xlsx":
        try:
            import openpyxl
        except ImportError as e:
            raise InvalidInput("XLSX support needs the optional rowfox[xlsx] dependency; export CSV instead.") from e
        # Guard against unexpectedly expansive archives before opening.
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                info = z.infolist()
                if len(info) > 5000 or sum(i.file_size for i in info) > MAX_ZIP_BYTES:
                    raise InvalidInput("XLSX decompression exceeds limits.")
                if any(i.flag_bits & 1 for i in info): raise InvalidInput("Encrypted XLSX unsupported.")
                if len({item.filename for item in info}) != len(info):
                    raise InvalidInput("Duplicate XLSX archive entry.")
                fast = {}
                # Bound actual worksheet coordinates, not just claimed dimension metadata.
                for entry in info:
                    if entry.filename.startswith("xl/worksheets/") and entry.filename.endswith(".xml"):
                        payload=z.read(entry)
                        grid = _inline_rows(payload) if not fast else None
                        if grid is not None:
                            fast[entry.filename] = grid
                            continue
                        upper = payload.upper()
                        if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
                            raise InvalidInput("XLSX DTDs/entities unsupported.")
                        parser = ET.XMLParser(target=_SheetBounds())
                        parser.feed(payload)
                        parser.close()
            wb = _open_tables(data, fast)
            try:
                if sheet is None and len(wb.sheetnames) != 1:
                    raise InvalidInput("Multiple sheets: specify the exact sheet with --source-sheet or --candidate-sheet.")
                if sheet is not None and sheet not in wb.sheetnames:
                    raise InvalidInput("Requested worksheet does not exist.")
                ws = wb[sheet] if sheet is not None else wb[wb.sheetnames[0]]
                if ws.max_row and ws.max_row > MAX_ROWS+1 or ws.max_column and ws.max_column > MAX_COLS:
                    raise InvalidInput("XLSX dimensions exceed limits.")
                grid = fast.get(getattr(ws, "_worksheet_path", None))
                if grid is not None:
                    return Table(names(grid[0][0]), grid[0][1], digest, "xlsx")
                # Iterate without trusting a stale dimension range; bounded in-loop.
                ws.reset_dimensions()
                it = ws.iter_rows()
                header = next(it, [])
                if len(header)>MAX_COLS: raise InvalidInput("XLSX columns exceed limit.")
                if any(c.data_type in ("f","e") for c in header):
                    raise InvalidInput("Formula/error cells unsupported; export verified values.")
                cols = names([scalar(c.value, xlsx=True) for c in header])
                for rr in it:
                    if len(rows)>=MAX_ROWS: raise InvalidInput("Input exceeds 50,000 data rows.")
                    if len(rr)>len(cols): raise InvalidInput("Worksheet has cells beyond header.")
                    if any(c.data_type in ("f","e") for c in rr):
                        raise InvalidInput("Formula/error cells unsupported; export verified values without claiming formula calculation.")
                    vals = [scalar(c.value, xlsx=True) for c in rr]
                    vals += [None]*(len(cols)-len(vals))
                    rows.append(dict(zip(cols, vals)))
            finally: wb.close()
        except InvalidInput: raise
        except Exception as e: raise InvalidInput("XLSX could not be safely read.") from e
    else:
        raise InvalidInput("Supported table formats: CSV, TSV, JSON; optional XLSX.")
    if not rows:
        # zero-row data is useful only if represented by an explicit nonempty table
        raise InvalidInput("Empty dataset; cannot establish coverage.")
    return Table(cols, rows, digest, ext[1:])

def key_columns(key):
    """Normalize an existing scalar key or an explicit ordered list of columns."""
    cols=[key] if isinstance(key,str) else key
    if not isinstance(cols,list) or not 1<=len(cols)<=8 or any(not isinstance(k,str) or not k.strip() for k in cols) or len(set(cols))!=len(cols):
        raise InvalidInput("Specify 1–8 distinct nonempty key columns.")
    return cols

def index_rows(table: Table, key: str | list[str]):
    cols=key_columns(key)
    if any(k not in table.columns for k in cols): raise InvalidInput("Key column missing.")
    result = {}
    if len(cols)==1:
        key=cols[0]
        for row in table.rows:
            k=row[key]
            if k is None or not k.strip():raise InvalidInput("Blank row key.")
            if k in result:raise InvalidInput("Duplicate row key; choose a unique identifier.")
            result[k]=row
    else:
        for row in table.rows:
            k=tuple(row[c] for c in cols)
            if any(v is None or not v.strip() for v in k):raise InvalidInput("Blank row key component.")
            if k in result:raise InvalidInput("Duplicate composite row key; choose a unique identifier.")
            result[k]=row
    return result

def compare(source: Table, candidate: Table, key: str | list[str], numeric: list[str], tolerance: str="0", redact=False):
    """Exact keyed comparison with bounded diagnostics and streaming decimal totals."""
    keys=key_columns(key); keyset=set(keys)
    if keyset.intersection(numeric): raise InvalidInput("Key must be nonnumeric and compared exactly.")
    if len(set(numeric)) != len(numeric): raise InvalidInput("Duplicate numeric column option.")
    tol = decimal(tolerance)
    if tol < 0: raise InvalidInput("Tolerance must be nonnegative.")
    a,b = index_rows(source,key),index_rows(candidate,key)
    source_cols=set(source.columns);candidate_cols=set(candidate.columns);numeric_cols=set(numeric)
    if not numeric_cols<=source_cols or not numeric_cols<=candidate_cols:
        raise InvalidInput("Numeric column must exist in both datasets.")
    common = [x for x in source.columns if x in candidate_cols and x not in keyset]
    if not common: raise InvalidInput("No shared value columns; only matching keys would be misleading.")
    # Bounded per-call cache accelerates repeated decimal strings without retaining
    # entire secondary copies of both tables. A unique-value table still has
    # bounded auxiliary decimal memory. All numeric cells are validated.
    parse=lru_cache(maxsize=8192)(decimal)
    akeys,bkeys=a.keys(),b.keys()
    missing=sorted(k for k in a if k not in b)
    added=sorted(k for k in b if k not in a)
    # Only differing rows need sorted diagnostics in exact text mode.
    if not numeric and source_cols == candidate_cols:
        matched=sorted(k for k, row in a.items() if row is not (other := b.get(k)) and row != other and k in b)
    else:
        matched=sorted(akeys&bkeys)
    labels = {k:f"row-{i+1}" for i,k in enumerate(sorted(akeys|bkeys))} if redact else None
    findings=[];finding_count=0;limit=5000
    def emit(code, row=None, field=None, expected=None, actual=None):
        nonlocal finding_count
        finding_count+=1
        if len(findings)>=limit:return
        entry={"code":code}
        if row is not None: entry["row"]=labels[row] if redact else list(row) if isinstance(row,tuple) else row
        if field is not None: entry["field"]="redacted-column" if redact else field
        if expected is not None or actual is not None:
            entry.update(expected="<redacted>" if redact else expected,actual="<redacted>" if redact else actual)
        findings.append(entry)
    for f in source.columns:
        if f not in candidate_cols: emit("MISSING_COLUMN",field=f)
    for f in candidate.columns:
        if f not in source_cols: emit("ADDED_COLUMN",field=f)
    for k in missing: emit("MISSING_ROW",row=k)
    for k in added: emit("ADDED_ROW",row=k)
    changed_count=0
    sum_a={f:Decimal(0) for f in numeric};sum_b={f:Decimal(0) for f in numeric}
    with localcontext() as ctx:
        ctx.prec=110
        for k in missing:
            for f in numeric:sum_a[f]+=parse(a[k][f])
        for k in added:
            for f in numeric:sum_b[f]+=parse(b[k][f])
        for k in matched:
            left,right=a[k],b[k];changed=False
            for f in common:
                va,vb=left[f],right[f]
                if f in numeric_cols:
                    da=parse(va);db=da if va==vb else parse(vb)
                    sum_a[f]+=da;sum_b[f]+=db
                    bad=(da!=db) if tol==0 else abs(da-db)>tol
                else:bad=va!=vb
                if bad:
                    changed=True;emit("CHANGED_CELL",k,f,va,vb)
            if changed:changed_count+=1
        totals=[{"field":"redacted-column" if redact else f,
            "source":"<redacted>" if redact else str(sum_a[f]),"candidate":"<redacted>" if redact else str(sum_b[f]),
            "equal":sum_a[f]==sum_b[f]} for f in numeric]
    return _report(source.sha256, candidate.sha256, len(a), len(b), missing, added,
                   changed_count, findings, finding_count, totals, tol, keys, redact)


def _report(source_hash, candidate_hash, na, nb, missing, added, changed_count,
            findings, finding_count, totals, tol, keys, redact, *,
            missing_count=None, added_count=None):
    missing_count = len(missing) if missing_count is None else missing_count
    added_count = len(added) if added_count is None else added_count
    limit = 5000
    result={"schema":"reportrift.compare.v1","status":"FAIL" if finding_count else "PASS","source_sha256":source_hash,"candidate_sha256":candidate_hash,
            "source_rows":na,"candidate_rows":nb,"matched_rows":na-missing_count,
            "missing_rows":missing_count,"added_rows":added_count,"changed_rows":changed_count,
            "findings":findings,"totals":totals,"tolerance":str(tol),
            "scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."}
    if len(keys)>1:
        result["key_columns"]=[f"key-{i+1}" for i in range(len(keys))] if redact else keys
    if finding_count>len(findings):
        result.update(findings_total=finding_count,findings_truncated=True)
    return result

def verify_claims(source: Table, report: bytes, spec: bytes, redact=False):
    config=load_json(spec)
    if not isinstance(config,list) or not config or len(config)>100:
        raise InvalidInput("Claim spec must be an array of 1–100 objects.")
    lines=utf8(report).splitlines()
    claims=[];seen=set()
    with localcontext() as ctx:
        ctx.prec=110
        for item in config:
            if not isinstance(item,dict) or set(item)-{"label","op","column","tolerance"}:
                raise InvalidInput("Unknown claim specification fields.")
            label=item.get("label");op=item.get("op")
            if not isinstance(label,str) or not label.strip() or ":" in label or any(c in label for c in "\r\n") or label in seen:
                raise InvalidInput("Claim labels must be unique single-line labels without colon.")
            seen.add(label)
            tol=decimal(str(item.get("tolerance","0")))
            if tol<0: raise InvalidInput("Tolerance must be nonnegative.")
            if op=="count":
                if "column" in item: raise InvalidInput("Count does not accept a column.")
                expected=Decimal(len(source.rows))
            elif op=="sum":
                f=item.get("column")
                if f not in source.columns: raise InvalidInput("Sum column missing.")
                expected=sum((decimal(row[f]) for row in source.rows),Decimal(0))
            else: raise InvalidInput("Supported claim operations: count or sum.")
            prefix=label+":"
            hits=[l[len(prefix):].strip() for l in lines if l.startswith(prefix)]
            actual=None
            result="MISSING_CLAIM" if not hits else "DUPLICATE_CLAIM" if len(hits)>1 else "PASS"
            if len(hits)==1:
                try:
                    value=decimal(hits[0]);actual=str(value)
                    if abs(value-expected)>tol: result="MISMATCH"
                except InvalidInput: result="INVALID_CLAIM"
            claims.append({"label":f"claim-{len(claims)+1}" if redact else label,"status":result,
                "expected":"<redacted>" if redact else str(expected),"actual":"<redacted>" if redact else actual})
    return {"schema":"reportrift.claims.v1","status":"PASS" if all(c["status"]=="PASS" for c in claims) else "FAIL",
        "source_sha256":source.sha256,"report_sha256":hashlib.sha256(report).hexdigest(),"spec_sha256":hashlib.sha256(spec).hexdigest(),
        "source_rows":len(source.rows),"claims":claims,
        "scope":"Exact label: decimal lines only. Recomputes declared sums/counts; no claim extraction, prose verification, OCR, or semantic validation."}

def run_contract(path: Path, expected_sha: str | None = None, redact=False):
    """Run a user-reviewed manifest without executing code or following paths outside its folder."""
    data=read_bytes(path)
    digest=hashlib.sha256(data).hexdigest()
    if expected_sha is not None:
        if not re.fullmatch(r"[0-9a-fA-F]{64}",expected_sha) or digest != expected_sha.lower():
            raise InvalidInput("Contract SHA-256 does not match the independently supplied digest.")
    spec=load_json(data)
    if not isinstance(spec,dict) or set(spec)!={"version","checks"} or type(spec["version"]) is not int or spec["version"]!=1:
        raise InvalidInput("Contract must contain version: 1 and checks only.")
    checks=spec["checks"]
    if not isinstance(checks,list) or not 1<=len(checks)<=20:
        raise InvalidInput("Contract must have 1–20 checks.")
    folder=path.resolve().parent
    def resolve(value):
        if not isinstance(value,str) or not value or Path(value).is_absolute() or ".." in Path(value).parts:
            raise InvalidInput("Contract paths must be explicit and relative to its folder.")
        try:
            p=(folder/value).resolve(strict=True)
            p.relative_to(folder)
        except (OSError,ValueError,RuntimeError) as exc:
            raise InvalidInput("Contract path missing or escapes its folder.") from exc
        return p
    # Only contracts opting into group_link get the shared-byte guard.
    # Record digests, not parsed tables: this keeps memory bounded by the
    # usual per-check limits. The final reread is not a filesystem lock.
    link_fields={"id","kind","detail","summary","by","amount","total"}
    link_optional={"count","tolerance","detail_sheet","summary_sheet"}
    linked_names={}
    for item in checks:
        if isinstance(item,dict) and item.get("kind")=="group_link":
            if not link_fields<=set(item) or set(item)-link_fields-link_optional:
                raise InvalidInput("Unknown or missing group link check fields.")
            for name in (item["detail"],item["summary"]):
                target=resolve(name)
                linked_names[name]=target
    linked_paths=set(linked_names.values())
    observed={}
    def linked_resolve(name):
        p=resolve(name)
        if isinstance(name,str) and name in linked_names and linked_names[name]!=p:
            raise InvalidInput("A linked artifact path changed during verification.")
        return p
    def observe(p,sha):
        if p in linked_paths:
            if p in observed and observed[p]!=sha:
                raise InvalidInput("Linked artifact bytes differ between contract checks.")
            observed[p]=sha
    def contract_table(name,sheet=None):
        p=linked_resolve(name)
        t=read_table(p,sheet)
        observe(p,t.sha256)
        return t
    def pinned_table(row):
        t=contract_table(row["source"],row.get("source_sheet"))
        pin=row["source_sha256"]
        if not isinstance(pin,str) or t.sha256!=pin.lower():
            raise InvalidInput("Source hash differs from the reviewed contract.")
        return t
    def validate_id(item):
        if not isinstance(item,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",item):
            raise InvalidInput("Check ID must be 1–80 ASCII letters, digits, underscores or hyphens.")
    results=[];seen=set()
    for row in checks:
        if not isinstance(row,dict): raise InvalidInput("Contract checks must be objects.")
        cid=row.get("id");validate_id(cid)
        if cid in seen: raise InvalidInput("Duplicate check ID.")
        seen.add(cid)
        from .deliverables import assert_json, assert_artifact, verify_edits
        kind=row.get("kind")
        if kind=="xlsx_integrity":
            from .xlsx_integrity import inspect_xlsx
            if not {"id","kind","candidate"}<=set(row) or set(row)-{"id","kind","candidate","require_no_formulas"}:
                raise InvalidInput("Unknown or missing XLSX integrity check fields.")
            candidate=linked_resolve(row["candidate"])
            result=inspect_xlsx(candidate,redact,row.get("require_no_formulas",False))
            observe(candidate,result["candidate_sha256"])
            results.append({"id":f"check-{len(results)+1}" if redact else cid,"result":result})
            continue
        if kind in ("json","artifact"):
            prop="assertions" if kind=="json" else "rules"
            if set(row)!={"id","kind","candidate",prop}:
                raise InvalidInput("Unknown or missing deliverable check fields.")
            candidate=linked_resolve(row["candidate"])
            result=assert_json(candidate,row[prop],redact) if kind=="json" else assert_artifact(candidate,row[prop],redact)
            observe(candidate,result["candidate_sha256"])
            results.append({"id":f"check-{len(results)+1}" if redact else cid,"result":result})
            continue
        if kind=="group_link":
            by=row["by"]
            if not isinstance(by,list) or not all(isinstance(x,str) for x in by):
                raise InvalidInput("Group columns must be a list of names.")
            detail_sheet=row.get("detail_sheet")
            summary_sheet=row.get("summary_sheet")
            if any(v is not None and (not isinstance(v,str) or not v) for v in (detail_sheet,summary_sheet)):
                raise InvalidInput("Group link worksheet names must be nonempty strings.")
            if linked_resolve(row["detail"])==linked_resolve(row["summary"]) and (
                    not detail_sheet or not summary_sheet or detail_sheet.casefold()==summary_sheet.casefold()):
                raise InvalidInput("Group link requires distinct files or distinct explicitly named worksheets.")
            detail=contract_table(row["detail"],detail_sheet)
            summary=contract_table(row["summary"],summary_sheet)
            result=group_compare(detail,summary,by,row["amount"],row["total"],
                                 row.get("count"),str(row.get("tolerance","0")),redact)
            result["relationship"]="delivered_detail_to_delivered_summary"
            result["scope"]="Declared grouped sums and optional counts recomputed from delivered detail; both artifact digests observed. Not source truth, row identity, or semantic review."
            results.append({"id":f"check-{len(results)+1}" if redact else cid,"result":result})
            continue
        base={"id","kind","source","source_sha256"}
        if not base<=set(row): raise InvalidInput("Missing required check fields.")
        if kind=="markdown":
            from .markdown_tables import verify_markdown
            required=base|{"candidate"}
            if not required<=set(row) or set(row)-required-{"key","ordered","numeric","table_index","blank_as_empty","source_sheet"}:
                raise InvalidInput("Unknown or missing Markdown check fields.")
            candidate=linked_resolve(row["candidate"])
            result=verify_markdown(pinned_table(row),candidate,key=row.get("key"),ordered=row.get("ordered",False),numeric=row.get("numeric",[]),table_index=row.get("table_index"),blank_as_empty=row.get("blank_as_empty",False),redact=redact)
            observe(candidate,result["candidate_sha256"])
        elif kind=="edit":
            required=base|{"candidate","key","changes"}
            if not required<=set(row) or set(row)-required-{"numeric","source_sheet","candidate_sheet"}:
                raise InvalidInput("Unknown or missing edit check fields.")
            result=verify_edits(pinned_table(row),contract_table(row["candidate"],row.get("candidate_sheet")),row["key"],row.get("numeric",[]),row["changes"],redact)
        elif kind=="compare":
            required=base|{"candidate","key"}
            if not required<=set(row) or set(row)-required-{"numeric","tolerance","source_sheet","candidate_sheet"}:
                raise InvalidInput("Unknown or missing compare check fields.")
            nums=row.get("numeric",[])
            if not isinstance(nums,list) or not all(isinstance(n,str) for n in nums) or not isinstance(row["key"],(str,list)):
                raise InvalidInput("Compare key and numeric fields must be column names.")
            t=pinned_table(row)
            result=compare(t,contract_table(row["candidate"],row.get("candidate_sheet")),row["key"],nums,str(row.get("tolerance","0")),redact)
        elif kind=="group":
            required=base|{"candidate","by","amount","total"}
            if not required<=set(row) or set(row)-required-{"count","tolerance","source_sheet","candidate_sheet"}:
                raise InvalidInput("Unknown or missing group check fields.")
            by=row["by"]
            if not isinstance(by,list) or not all(isinstance(x,str) for x in by):
                raise InvalidInput("Group columns must be a list of names.")
            result=group_compare(pinned_table(row),contract_table(row["candidate"],row.get("candidate_sheet")),
                  by,row["amount"],row["total"],row.get("count"),str(row.get("tolerance","0")),redact)
        elif kind=="claims":
            required=base|{"report","spec","spec_sha256"}
            if not required<=set(row) or set(row)-required-{"source_sheet"}:
                raise InvalidInput("Unknown or missing claims check fields.")
            t=pinned_table(row);spec_path=linked_resolve(row["spec"]);claim_data=read_bytes(spec_path)
            if not isinstance(row["spec_sha256"],str) or hashlib.sha256(claim_data).hexdigest()!=row["spec_sha256"].lower():
                raise InvalidInput("Claim spec hash differs from the reviewed contract.")
            report_path=linked_resolve(row["report"])
            result=verify_claims(t,read_bytes(report_path),claim_data,redact)
            observe(spec_path,result["spec_sha256"])
            observe(report_path,result["report_sha256"])
        else: raise InvalidInput("Unsupported check kind.")
        results.append({"id":f"check-{len(results)+1}" if redact else cid,"result":result})
    for name,target in linked_names.items():
        if linked_resolve(name)!=target or target not in observed:
            raise InvalidInput("Linked artifact was not completely observed.")
        if hashlib.sha256(read_bytes(target)).hexdigest()!=observed[target]:
            raise InvalidInput("Linked artifact bytes changed during verification.")
    return {"schema":"reportrift.contract.v1","status":"PASS" if all(x["result"]["status"]=="PASS" for x in results) else "FAIL",
        "contract_sha256":digest,"contract_pin_verified":expected_sha is not None,
        "checks":results,"scope":"Only reviewed manifest checks and pinned source bytes. A contract hash is meaningful only when independently trusted; this is not an attestation, semantic review or sandbox."}

def group_compare(source: Table, candidate: Table, by: list[str], amount: str, total: str,
                  count: str | None=None, tolerance="0", redact=False):
    """Recompute group totals from unaggregated rows; compare exact decimal results."""
    if not by or len(by)>8 or len(set(by))!=len(by) or not all(isinstance(k,str) and k for k in by):
        raise InvalidInput("Provide 1–8 unique group columns.")
    if not isinstance(amount,str) or not isinstance(total,str) or amount in by or total in by or (count is not None and (not isinstance(count,str) or count in by or count==total)):
        raise InvalidInput("Group and metric columns must be distinct.")
    required=set(by)|{total}|({count} if count is not None else set())
    if not set(by+[amount])<=set(source.columns) or set(candidate.columns)!=required:
        raise InvalidInput("Source or candidate schema does not match the declared group and metric columns.")
    tol=decimal(tolerance)
    if tol<0: raise InvalidInput("Tolerance must be nonnegative.")
    def key(r):
        vals=tuple(r[f] for f in by)
        if any(v is None or not v.strip() for v in vals):
            raise InvalidInput("Blank group key.")
        return vals
    findings=[];expected={};actual={}
    with localcontext() as ctx:
        ctx.prec=110
        for r in source.rows:
            k=key(r)
            prev=expected.get(k,(Decimal(0),0))
            expected[k]=(prev[0]+decimal(r[amount]),prev[1]+1)
        for r in candidate.rows:
            k=key(r)
            if k in actual: raise InvalidInput("Duplicate group key in candidate.")
            n=None if count is None else decimal(r[count])
            if n is not None and (n<0 or n!=n.to_integral_value()):
                raise InvalidInput("Declared group count must be a nonnegative integer.")
            actual[k]=(decimal(r[total]),n)
        aliases={k:f"group-{i+1}" for i,k in enumerate(sorted(set(expected)|set(actual)))}
        def emit(k,code,metric=None,want=None,got=None):
            f={"code":code,"group":aliases[k] if redact else list(k)}
            if metric is not None:
                f.update(metric=metric,expected="<redacted>" if redact else str(want),actual="<redacted>" if redact else str(got))
            findings.append(f)
        for k in sorted(set(expected)-set(actual)):emit(k,"MISSING_GROUP")
        for k in sorted(set(actual)-set(expected)):emit(k,"ADDED_GROUP")
        for k in sorted(set(expected)&set(actual)):
            want,n_want=expected[k];got,n_got=actual[k]
            if abs(want-got)>tol:emit(k,"GROUP_TOTAL_MISMATCH","sum",want,got)
            if count is not None and n_want!=n_got:emit(k,"GROUP_COUNT_MISMATCH","count",n_want,n_got)
        a=sum((v[0] for v in expected.values()),Decimal(0))
        b=sum((v[0] for v in actual.values()),Decimal(0))
    return {"schema":"reportrift.group.v1","status":"FAIL" if findings else "PASS",
        "source_sha256":source.sha256,"candidate_sha256":candidate.sha256,
        "source_rows":len(source.rows),"source_groups":len(expected),"candidate_groups":len(actual),
        "source_total":"<redacted>" if redact else str(a),"candidate_total":"<redacted>" if redact else str(b),"totals_equal":a==b,
        "findings":findings,"tolerance":str(tol),"scope":"Declared grouped sums and optional counts only; not row-level equivalence, source truth or semantic review."}

def make_receipt(result,redact=False):
    from . import __version__
    if not result.get("contract_pin_verified"):
        raise InvalidInput("A receipt requires an independently supplied contract SHA-256.")
    return {"schema":"reportrift.receipt.v1","engine_version":__version__,"redacted":bool(redact),"result":result}

def canonical_json(obj):
    try: return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
    except (TypeError,ValueError,RecursionError) as exc:
        raise InvalidInput("Receipt has unsupported content.") from exc

def replay_receipt(contract: Path, receipt: Path, expected_sha: str):
    from . import __version__
    saved=load_json(read_bytes(receipt))
    if not isinstance(saved,dict) or set(saved)!={"schema","engine_version","redacted","result"} or saved["schema"]!="reportrift.receipt.v1" or saved["engine_version"]!=__version__ or type(saved["redacted"]) is not bool:
        raise InvalidInput("Unsupported receipt structure or engine version.")
    fresh=run_contract(contract,expected_sha,saved["redacted"])
    actual=make_receipt(fresh,saved["redacted"])
    if canonical_json(actual)!=canonical_json(saved):
        raise InvalidInput("Receipt does not reproduce against current contract, sources and candidate bytes.")
    return {"schema":"reportrift.replay.v1","status":fresh["status"],"receipt_reproduced":True,"result":fresh,
        "scope":"Reexecution matches this receipt exactly for current bytes. Not a signature, independent service, or proof of semantic correctness."}

def draft_compare_contract(source: Path, candidate: Path, output: Path, key: str | list[str], numeric: list[str],
                           tolerance="0",source_sheet=None,candidate_sheet=None):
    """Prepare unapproved criteria before the agent creates a candidate."""
    if output.suffix.lower()!=".json":raise InvalidInput("Contract output must end in .json.")
    folder=output.resolve().parent
    try:
        src=source.resolve(strict=True).relative_to(folder).as_posix()
        dst=candidate.resolve(strict=False).relative_to(folder).as_posix()
    except (OSError,ValueError,RuntimeError) as exc:
        raise InvalidInput("Both data paths must be below the contract's folder.") from exc
    if src==dst or source.resolve()==output.resolve() or candidate.resolve()==output.resolve():
        raise InvalidInput("Source, candidate and contract must be different paths.")
    table=read_table(source,source_sheet)
    index_rows(table,key)
    if set(key_columns(key)).intersection(numeric) or any(x not in table.columns for x in numeric) or len(set(numeric))!=len(numeric):
        raise InvalidInput("Numeric columns must be distinct source value columns, not the key.")
    tol=decimal(tolerance)
    if tol<0:raise InvalidInput("Tolerance must be nonnegative.")
    for row in table.rows:
        for field in numeric:decimal(row[field])
    check={"id":"rows","kind":"compare","source":src,"source_sha256":table.sha256,
           "candidate":dst,"key":key,"numeric":numeric,"tolerance":str(tol)}
    if source_sheet is not None:check["source_sheet"]=source_sheet
    if candidate_sheet is not None:check["candidate_sheet"]=candidate_sheet
    raw=(json.dumps({"version":1,"checks":[check]},indent=2,ensure_ascii=True)+"\n").encode("utf-8")
    try:
        with output.open("xb") as f:f.write(raw)
    except FileExistsError as exc:raise InvalidInput("Contract already exists; choose a new file.") from exc
    return {"schema":"reportrift.draft.v1","status":"DRAFT","contract_sha256":hashlib.sha256(raw).hexdigest(),
            "source_sha256":table.sha256,"source_rows":len(table.rows),"candidate_read":False,
            "scope":"Draft criteria only. Reviewer must approve and retain the digest independently before candidate generation."}
