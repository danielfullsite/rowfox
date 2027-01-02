"""Independent, constructed oracle for a small exact CSV delivery contract."""
import csv
import json
import hashlib
from pathlib import Path

HEADER = ["store", "invoice", "amount", "note"]
ROWS = [
    ["A", "001", "90.00", "coffee"],
    ["A", "002", "10", "NA"],
    ["B", "001", "100", 'café, "special"\r\nsecond line'],
    ["B", "003", "0.123456789012345678901234567890", ""],
]

def create(root):
    root.mkdir(parents=True, exist_ok=True)
    def write(name, rows, header=HEADER, *, bom=False):
        p = root / (name + ".csv")
        with p.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
            csv.writer(f).writerows([header, *rows])
        return p
    def edit(i, j, value):
        rows = [r.copy() for r in ROWS]; rows[i][j] = value; return rows
    source = write("approved", ROWS)
    cases = []
    def case(name, expected, rows=None, header=HEADER, raw=None, bom=False):
        p = root / (name + ".csv")
        if raw is not None:p.write_bytes(raw)
        else:write(name, rows, header, bom=bom)
        cases.append(dict(id=name, expected=expected, path=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    # First measured decision is the deliberate value swap. Totals match.
    swapped = edit(0, 2, "10")
    swapped[1][2] = "90.00"
    case("same-total-swap", "FAIL", swapped)
    case("identical", "PASS", ROWS)
    case("reordered", "PASS", ROWS[::-1])
    case("decimal-equivalent", "PASS", edit(0, 2, "90.000"))
    case("bom-and-quoted-unicode", "PASS", ROWS, bom=True)
    case("column-order", "PASS", [[r[i] for i in [1,0,3,2]] for r in ROWS], ["invoice","store","note","amount"])
    case("missing-row", "FAIL", ROWS[:-1])
    case("added-row", "FAIL", ROWS + [["C", "001", "0", "x"]])
    case("leading-zero-lost", "FAIL", edit(0, 1, "1"))
    case("literal-na-lost", "FAIL", edit(1, 3, ""))
    case("embedded-newline-changed", "FAIL", edit(2, 3, 'café, "special"\nsecond line'))
    case("precision-changed", "FAIL", edit(3, 2, "0.123456789012345678901234567891"))
    case("extra-column", "FAIL", [[*r,"x"] for r in ROWS], HEADER+["extra"])
    case("missing-nonnumeric-column", "FAIL", [r[:3] for r in ROWS], HEADER[:3])
    case("duplicate-key", "INVALID", ROWS + [ROWS[0]])
    case("blank-key", "INVALID", edit(0, 1, " "))
    case("invalid-decimal", "INVALID", edit(0, 2, "NaN"))
    case("missing-numeric-column", "INVALID", [[r[0],r[1],r[3]] for r in ROWS], ["store","invoice","note"])
    case("missing-key-column", "INVALID", [[r[1],r[2],r[3]] for r in ROWS], HEADER[1:])
    case("duplicate-header", "INVALID", ROWS, ["store","invoice","amount","amount"])
    case("ragged-record", "INVALID", [ROWS[0][:-1], *ROWS[1:]])
    case("unclosed-quote", "INVALID", raw=b'store,invoice,amount,note\nA,001,90,"unterminated\n')
    manifest = dict(scope="CSV composite exact key and selected exact decimal comparison", source=source.name,
                    source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), cases=cases)
    (root/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    return manifest
