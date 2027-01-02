"""Exact CSV/TSV acceptance with counts, no values or full findings in output."""
import csv
import hashlib
import io
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path
from .core import InvalidInput, decimal, names

try:
    from . import _scan
except ImportError:
    _scan = None

MAX_FILE = 512 * 1024**2
MAX_ROWS = 10_000_000
_HASH_MIN_FILE = 4 * 1024**2
_HASH_MIN_TOTAL = 16 * 1024**2


def _read(path):
    path = Path(path)
    delimiter = {".csv": ",", ".tsv": "\t"}.get(path.suffix.lower())
    if not delimiter or not path.is_file():
        raise InvalidInput("Gate requires regular CSV or TSV files.")
    size = path.stat().st_size
    if size > MAX_FILE:
        raise InvalidInput("Gate input exceeds 512 MiB.")
    with path.open("rb") as stream:
        # Bound the initial allocation by the observed size. Still detect
        # growth between stat and read, including an oversized replacement.
        raw = stream.read(size + 1)
        if len(raw) > size and size < MAX_FILE:
            raw += stream.read(MAX_FILE + 1 - len(raw))
    if len(raw) > MAX_FILE:
        raise InvalidInput("Gate input exceeds 512 MiB.")
    return raw, delimiter


def _portable_aligned(left, right, sa, sb, key, numeric):
    """One paired CSV-reader scan when unique keys are strictly ordered and aligned.
    Return None on layout/order mismatch; the indexed portable path validates all rows.
    """
    if sa != sb:
        return None
    def reader(raw):
        return csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""),
                          delimiter=sa, strict=True)
    a,b=reader(left),reader(right)
    try:
        head=names(next(a,[]));other=names(next(b,[]))
        if head!=other or any(c not in head for c in (*key,*numeric)):
            return None
        if len(head)==len(key):raise InvalidInput("No shared value column.")
        ids=[head.index(c) for c in key]
        nums=[head.index(c) for c in numeric]
        nonkeys=[j for j in range(len(head)) if j not in ids and j not in nums]
        parse=lru_cache(maxsize=8192)(decimal)
        previous=None;count=changed=0;width=len(head)
        for x,y in zip_longest(a,b):
            if x is None or y is None:return None
            count+=1
            if len(x)!=width or len(y)!=width or count>MAX_ROWS or count*width>8_000_000:
                raise InvalidInput("Invalid row width or too many rows.")
            k=tuple(x[j] for j in ids)
            if any(not part.strip() for part in k):raise InvalidInput("Blank row key.")
            if previous is not None and k<=previous:return None
            if any(x[j]!=y[j] for j in ids):return None
            previous=k
            if x==y:
                for j in nums:parse(x[j])
            else:
                numeric_diff=False
                for j in nums:
                    if parse(x[j])!=parse(y[j]):numeric_diff=True
                changed+=bool(numeric_diff or any(x[j]!=y[j] for j in nonkeys))
        if not count:raise InvalidInput("Empty dataset.")
        return count,count,count,changed,False
    except (csv.Error,UnicodeError) as exc:
        raise InvalidInput("Malformed CSV or UTF-8.") from exc


def _portable(left, right, sa, sb, key, numeric):
    aligned=_portable_aligned(left,right,sa,sb,key,numeric)
    if aligned is not None:return aligned
    # Preserve decoded field values exactly, including embedded newlines.
    parse_decimal=lru_cache(maxsize=8192)(decimal)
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
                fields[j] = parse_decimal(fields[j])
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
    counts, used, source_hash, candidate_hash = _checked_pair(a, b, sa, sb, keys, numeric, engine)
    n, m, matched, changed, schema = counts
    ok = n == m == matched and not changed and not schema
    return dict(schema="rowfox.gate.v1", status="PASS" if ok else "FAIL", engine=used,
                source_rows=n, candidate_rows=m, matched_rows=matched, changed_rows=changed,
                missing_rows=n-matched, added_rows=m-matched, columns_changed=bool(schema),
                source_sha256=source_hash,
                candidate_sha256=candidate_hash)


def _checked_pair(a, b, sa, sb, keys, numeric, engine):
    # Hash immutable snapshots while the native scanner runs. SHA-256 releases
    # the GIL for large buffers. Two bounded workers, never used as proof of
    # equality; the full scanner still validates each input. Small/pure calls
    # stay sequential to avoid thread startup overhead.
    if (engine != "python" and _scan is not None
            and min(len(a), len(b)) >= _HASH_MIN_FILE
            and len(a) + len(b) >= _HASH_MIN_TOTAL):
        with ThreadPoolExecutor(max_workers=2) as pool:
            try:
                left_hash = pool.submit(hashlib.sha256, a)
                right_hash = pool.submit(hashlib.sha256, b)
            except RuntimeError:
                # Restricted runtimes can refuse to create a worker thread.
                # Fall back without bypassing validation or either fingerprint.
                pass
            else:
                counts, used = _counts(a, b, sa, sb, keys, numeric, engine)
                return counts, used, left_hash.result().hexdigest(), right_hash.result().hexdigest()
    counts, used = _counts(a, b, sa, sb, keys, numeric, engine)
    return counts, used, hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest()


def _counts(a, b, sa, sb, keys, numeric, engine):
    counts = None
    if engine != "python" and _scan is not None:
        try:
            if len(keys) == 1:
                counts = _scan.run(a, b, ord(sa), ord(sb), keys[0], numeric)
            if counts is None and hasattr(_scan, "run_multi"):
                counts = _scan.run_multi(a, b, ord(sa), ord(sb), keys, numeric)
        except ValueError as exc:
            raise InvalidInput(str(exc)) from exc
    if counts is None:
        if engine == "native":
            raise InvalidInput("Native module unavailable or file requires the Python parser.")
        counts = _portable(a, b, sa, sb, keys, numeric)
        used = "python"
    else:
        used = "native"
    return counts, used
