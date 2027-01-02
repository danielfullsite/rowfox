"""Shared acceptance-policy code used by all custom adapters, not by Rowfox."""
import csv
import json
import re
from decimal import Decimal
from pathlib import Path

KEYS = ("store", "invoice")
NUMERIC = ("amount",)
DECIMAL = re.compile(r"[+-]?[0-9]{1,60}(?:\.[0-9]{1,30})?\Z")

class Invalid(ValueError):
    pass

def canonical(value):
    if not DECIMAL.fullmatch(value):
        raise Invalid("Invalid decimal")
    d = Decimal(value)
    if not d:
        return "0"
    s = format(d, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s

def read(path):
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, [])
            if not header or any(not x.strip() for x in header) or len(header) != len(set(header)):
                raise Invalid("Invalid header")
            if not set(KEYS + NUMERIC) <= set(header):
                raise Invalid("Missing required column")
            indexed = {}
            for values in reader:
                if len(values) != len(header):
                    raise Invalid("Ragged row")
                row = dict(zip(header, values))
                parts = tuple(row[k] for k in KEYS)
                if any(not part.strip() for part in parts):
                    raise Invalid("Blank key")
                # JSON array encoding is unambiguous for the composite tuple.
                key = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
                if key in indexed:
                    raise Invalid("Duplicate key")
                for field in NUMERIC:
                    row[field] = canonical(row[field])
                indexed[key] = row
    except (csv.Error, UnicodeError, OSError) as exc:
        raise Invalid("Unreadable or malformed CSV") from exc
    if not indexed:
        raise Invalid("Empty dataset outside exercise")
    return set(header), indexed
