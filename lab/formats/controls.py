"""Check whether the exact adapters from run.py accept ambiguous inputs."""

import json
import tempfile
import zipfile
from pathlib import Path

import openpyxl

from .run import run, save
from rowfox.core import InvalidInput


def probe(a, b, method):
    try:
        counts = run(a, b, method)[:3]
    except (InvalidInput, ValueError) as e:
        return "rejected: " + str(e)
    return "equal" if counts == (0, 0, 0) else "different"


def main():
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for ext, methods in (
            ("json", ["rowfox", "stdlib", "orjson", "pandas"]),
            ("xlsx", ["rowfox", "calamine", "pandas"]),
        ):
            a, b = [Path(tmp) / (s + "." + ext) for s in ("a", "b")]
            rows = [
                {"Date": "2025-01-01", "Price": "10"},
                {"Date": "2025-01-02", "Price": "20"},
            ]
            save(a, rows)

            def check(case, want):
                result = {m: probe(a, b, m) for m in methods}
                assert result["rowfox"].startswith(want), result
                results[ext + " " + case] = result

            save(b, rows[::-1])
            check("reordered", "equal")
            save(b, [rows[0], dict(rows[1], Price="21")])
            check("one edit", "different")
            save(b, [rows[0], rows[0]])
            check("duplicate date", "rejected")
            if ext == "json":
                raw = json.dumps(rows)
                for label, extra in [
                    ("duplicate price", '"Price":"99",'),
                    ("escaped duplicate", '"Pri\\u0063e":"99",'),
                ]:
                    b.write_text(
                        raw.replace('"Price":', extra + '"Price":', 1), encoding="utf8"
                    )
                    check(label, "rejected")
            else:
                with zipfile.ZipFile(a) as src, zipfile.ZipFile(b, "w") as dest:
                    for entry in src.namelist():
                        body = src.read(entry)
                        if entry == "xl/worksheets/sheet1.xml":
                            cell = b'<c r="B2"'
                            assert body.count(cell) == 1
                            body = body.replace(
                                cell,
                                b'<c r="B2" t="inlineStr"><is><t>99</t></is></c>'
                                + cell,
                            )
                        dest.writestr(entry, body)
                check("duplicate B2", "rejected")
                for label, value in [
                    ("formula", "=5+5"),
                    ("error", "#DIV/0!"),
                    ("second sheet", None),
                ]:
                    book = openpyxl.load_workbook(a)
                    if value is None:
                        book.create_sheet("other").append(["unreviewed"])
                    else:
                        book.active["B2"] = value
                    book.save(b)
                    book.close()
                    check(label, "rejected")
    Path("format-controls.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
