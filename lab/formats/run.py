"""WTI revisions as text-only JSON and XLSX. Run from repository root."""

import csv, json, os, hashlib, io, tempfile, time, statistics, urllib.request
from pathlib import Path
from importlib.metadata import version
import pandas as pd
import openpyxl, orjson, python_calamine
from rowfox.core import compare, read_table
from rowfox import __version__, core

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / "history/files.json").read_text())


def data(i):
    name = f"oil-prices{i}.csv"
    rec = manifest[name]
    p = Path(os.environ.get("ROWFOX_CSV_DIR", ".")) / name
    raw = (
        p.read_bytes()
        if p.exists()
        else urllib.request.urlopen(rec["url"], timeout=60).read()
    )
    assert hashlib.sha256(raw).hexdigest() == rec["sha256"]
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def save(path, rows):
    if path.suffix == ".json":
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
    else:
        wb = openpyxl.Workbook(write_only=True)
        ws = wb.create_sheet("prices")
        ws.append(["Date", "Price"])
        for r in rows:
            ws.append([r["Date"], r["Price"]])
        wb.save(path)


def read(path, method):
    payload = path.read_bytes()
    sha = hashlib.sha256(payload).hexdigest()
    if method == "orjson":
        rows = orjson.loads(payload)
    elif method == "stdlib":
        rows = json.loads(payload)
    elif method == "calamine":
        with python_calamine.CalamineWorkbook.from_filelike(
            io.BytesIO(payload)
        ) as book:
            cells = book.get_sheet_by_index(0).to_python()
        assert cells[0] == ["Date", "Price"]
        rows = [dict(zip(cells[0], v, strict=True)) for v in cells[1:]]
    else:
        f = io.BytesIO(payload)
        df = (
            pd.read_json(f, dtype=str, convert_dates=False)
            if path.suffix == ".json"
            else pd.read_excel(f, dtype=str, keep_default_na=False, engine="openpyxl")
        )
        rows = df.to_dict("records")
    index = {}
    for r in rows:
        k = r["Date"]
        if not k.strip() or k in index or set(r) != {"Date", "Price"}:
            raise ValueError(k)
        index[k] = r["Price"]
    return index, sha


def run(a, b, method):
    if method == "rowfox":
        r = compare(read_table(a), read_table(b), "Date", [])
        return (
            r["missing_rows"],
            r["added_rows"],
            r["changed_rows"],
            r["source_sha256"],
            r["candidate_sha256"],
        )
    x, h = read(a, method)
    y, j = read(b, method)
    return (
        len(x.keys() - y.keys()),
        len(y.keys() - x.keys()),
        sum(x[k] != y[k] for k in x.keys() & y.keys()),
        h,
        j,
    )


def main():
    result = {
        "rowfox": __version__,
        "checkout_core_sha256": hashlib.sha256(
            (ROOT.parent / "rowfox/core.py").read_bytes()
        ).hexdigest(),
        "native_text_reader": getattr(core, "_text_table", None) is not None,
        "versions": {
            m: version(m) for m in ["pandas", "openpyxl", "python-calamine", "orjson"]
        },
    }
    old, new = data(1), data(0)
    assert len(old) == 10314 and len(new) == 10318
    with tempfile.TemporaryDirectory() as tmp:
        for ext, tools in [
            ("json", ["rowfox", "stdlib", "orjson", "pandas"]),
            ("xlsx", ["rowfox", "calamine", "pandas"]),
        ]:
            a, b = [Path(tmp) / (n + "." + ext) for n in ["source", "export"]]
            save(a, old)
            save(b, new)
            expected = (
                0,
                4,
                0,
                *[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a, b)],
            )
            runs = {k: [] for k in tools}
            for i in range(-1, 12):
                offset = i % len(tools)
                for k in tools[offset:] + tools[:offset]:
                    start = time.perf_counter_ns()
                    r = run(a, b, k)
                    elapsed = (time.perf_counter_ns() - start) / 1e6
                    assert r == expected, (k, r, expected)
                    if i >= 0:
                        runs[k].append(round(elapsed, 3))
            result[ext] = {
                "samples_ms": runs,
                "median_ms": {
                    k: round(statistics.median(v), 3) for k, v in runs.items()
                },
            }
            print(ext, result[ext], flush=True)
            # Keep row count and total unchanged while moving two prices.
            swapped = [dict(x) for x in old]
            swapped[0]["Price"], swapped[1]["Price"] = (
                swapped[1]["Price"],
                swapped[0]["Price"],
            )
            save(b, swapped)
            for k in tools:
                assert run(a, b, k)[:3] == (0, 0, 2)
    Path("format-results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
