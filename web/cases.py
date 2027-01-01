"""Generate 1,000 corrupted exports and 100 valid controls. Run via node web/cases.cjs."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from rowfox.core import compare, read_table, InvalidInput


def variants(n):
    a, b, c = 200 + n, 101 + n, 999 + n
    # The comma and non-ASCII characters exercise quoted and UTF-8 fields.
    first = [f"A{n}", a, "México, MX"]
    second = [f"B{n}", b, "London"]
    third = [f"C{n}", c, "Tokyo"]
    original = [first, second, third]
    yield original, "reorder", "PASS", [third, second, first]
    yield original, "missing", "FAIL", [first, second]
    yield original, "extra", "FAIL", original + [[f"D{n}", 0, "Paris"]]
    yield original, "swap", "FAIL", [[first[0], b, first[2]], [second[0], a, second[2]], third]
    yield original, "compensate", "FAIL", [[first[0], a+1, first[2]], [second[0], b-1, second[2]], third]
    yield original, "tiny", "FAIL", [first, second, [third[0], f"{c}.00000001", third[2]]]
    yield original, "label", "FAIL", [first, second, [third[0], c, "Kyoto"]]
    yield original, "key", "FAIL", [first, second, [f"0C{n}", c, third[2]]]
    yield original, "duplicate", "INVALID", original + [second]
    yield original, "empty_id", "INVALID", [first, second, ["", c, third[2]]]
    yield original, "bad_number", "INVALID", [first, second, [third[0], "N/A", third[2]]]


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["id", "amount", "city"])
        writer.writerows(rows)
    return path.read_text(encoding="utf-8")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        left, right = (Path(folder) / name for name in ["source.csv", "export.csv"])
        for i in range(100):
            for source, case, expected, candidate in variants(i):
                a, b = write(left, source), write(right, candidate)
                try:
                    status = compare(read_table(left), read_table(right), "id", ["amount"])["status"]
                except InvalidInput:
                    status = "INVALID"
                if status != expected:
                    raise RuntimeError((i, case, status, expected))
                print(json.dumps([i, case, expected, a, b]))
