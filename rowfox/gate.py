"""Exact CSV/TSV acceptance with counts, no values or full findings in output."""
import csv
import hashlib
import io
from pathlib import Path
from .core import InvalidInput, decimal, names

try:
    from . import _scan
except ImportError:
    _scan = None

MAX_FILE = 512 * 1024**2
MAX_ROWS = 10_000_000


def _read(path):
    path = Path(path)
    delimiter = {".csv": ",", ".tsv": "\t"}.get(path.suffix.lower())
    if not delimiter or not path.is_file():
        raise InvalidInput("Gate requires regular CSV or TSV files.")
    if path.stat().st_size > MAX_FILE:
        raise InvalidInput("Gate input exceeds 512 MiB.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise InvalidInput("Gate input exceeds 512 MiB.")
    return raw, delimiter


def _portable(left, right, sa, sb, key, numeric):
    # Preserve decoded field values exactly, including embedded newlines.
    def parse(raw, sep):
        reader = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig",
                                             newline=""), delimiter=sep, strict=True)
        header = names(next(reader, []))
        if not set(key).issubset(header) or not set(numeric).issubset(header):
            raise InvalidInput("Missing required column.")
        idx = [header.index(k) for k in key]
        numbers = [header.index(n) for n in numeric]
        rows = {}
        for fields in reader:
            if (len(rows)+1)*len(header) > 8_000_000:
                raise InvalidInput("Portable gate exceeds 8 million cells per file.")
            if len(fields) != len(header) or len(rows) >= MAX_ROWS:
                raise InvalidInput("Invalid row width or too many rows.")
            k = tuple(fields[j] for j in idx)
            if any(not part.strip() for part in k) or k in rows:
                raise InvalidInput("Blank or duplicate key.")
            for j in numbers:
                fields[j] = decimal(fields[j])
            rows[k] = fields
        if not rows:
            raise InvalidInput("Empty dataset.")
        return header, rows

    try:
        a, source = parse(left, sa)
        b, output = parse(right, sb)
    except (csv.Error, UnicodeError) as exc:
        raise InvalidInput("Malformed CSV or UTF-8.") from exc
    common = [(i, b.index(name)) for i, name in enumerate(a) if name not in key and name in b]
    if not common:
        raise InvalidInput("No shared value column.")
    matched = changed = 0
    for k, r in source.items():
        s = output.get(k)
        if s is not None:
            matched += 1
            changed += any(r[i] != s[j] for i, j in common)
    return len(source), len(output), matched, changed, set(a) != set(b)


def gate(source, candidate, key, numeric=(), *, engine="auto"):
    """Return exact keyed equivalence. No tolerance, receipts or semantic claims."""
    numeric = tuple(numeric)
    keys = tuple(key) if isinstance(key,(tuple,list)) else (key,)
    if (not 1 <= len(keys) <= 8 or any(not isinstance(k,str) or not k.strip() for k in keys+numeric)
            or len(set(keys+numeric)) != len(keys)+len(numeric)):
        raise InvalidInput("Use distinct key and numeric columns.")
    if engine not in ("auto", "native", "python"):
        raise InvalidInput("Unknown gate engine.")
    a, sa = _read(source)
    b, sb = _read(candidate)
    counts = None
    if engine != "python" and _scan is not None and len(keys) == 1:
        try:
            counts = _scan.run(a, b, ord(sa), ord(sb), keys[0], numeric)
        except ValueError as exc:
            raise InvalidInput(str(exc)) from exc
    if counts is None:
        if engine == "native":
            raise InvalidInput("Native module unavailable or file requires the Python parser.")
        counts = _portable(a, b, sa, sb, keys, numeric)
        used = "python"
    else:
        used = "native"
    n, m, matched, changed, schema = counts
    ok = n == m == matched and not changed and not schema
    return dict(schema="rowfox.gate.v1", status="PASS" if ok else "FAIL", engine=used,
                source_rows=n, candidate_rows=m, matched_rows=matched, changed_rows=changed,
                missing_rows=n-matched, added_rows=m-matched, columns_changed=bool(schema),
                source_sha256=hashlib.sha256(a).hexdigest(),
                candidate_sha256=hashlib.sha256(b).hexdigest())
