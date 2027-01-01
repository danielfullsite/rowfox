"""Extra complete (no empty cells), in-limit historical pairs from the CSV lab."""

import csv, hashlib, io, json, os, statistics, tempfile, time, urllib.request
from pathlib import Path
from .run import manifest, pd, openpyxl, orjson, python_calamine, version
from rowfox.core import compare, read_table


def load(name):
    meta = manifest[name]
    path = Path(os.environ.get("ROWFOX_CSV_DIR", ".")) / name
    payload = (
        path.read_bytes()
        if path.exists()
        else urllib.request.urlopen(meta["url"], timeout=60).read()
    )
    assert hashlib.sha256(payload).hexdigest() == meta["sha256"]
    rows = list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))
    assert all(v and not v.startswith("=") for row in rows for v in row.values())
    return rows


def write(p, rows):
    if p.suffix == ".json":
        p.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
        return
    book = openpyxl.Workbook(write_only=True)
    ws = book.create_sheet()
    ws.append(list(rows[0]))
    for r in rows:
        ws.append(list(r.values()))
    book.save(p)
    book.close()


def index(rows, key, header):
    out = {}
    for r in rows:
        k = r[key]
        if not k.strip() or k in out or r.keys() != header:
            raise ValueError(k)
        out[k] = r
    return out


def diff(a, b):
    return (
        len(a.keys() - b.keys()),
        len(b.keys() - a.keys()),
        sum(a[k] != b[k] for k in a.keys() & b.keys()),
    )


def read(p, k, header, method):
    payload = p.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if method == "stdlib":
        rows = json.loads(payload)
    elif method == "orjson":
        rows = orjson.loads(payload)
    elif method == "calamine":
        with python_calamine.CalamineWorkbook.from_filelike(
            io.BytesIO(payload)
        ) as book:
            cells = book.get_sheet_by_index(0).to_python()
        assert cells[0] == list(header)
        rows = [dict(zip(cells[0], row, strict=True)) for row in cells[1:]]
    else:
        f = io.BytesIO(payload)
        df = (
            pd.read_json(f, dtype=str, convert_dates=False)
            if p.suffix == ".json"
            else pd.read_excel(f, dtype=str, keep_default_na=False, engine="openpyxl")
        )
        rows = df.to_dict("records")
    return index(rows, k, header), digest


def run(a, b, k, header, method):
    if method == "rowfox":
        r = compare(read_table(a), read_table(b), k, [])
        return tuple(
            r[x]
            for x in (
                "missing_rows",
                "added_rows",
                "changed_rows",
                "source_sha256",
                "candidate_sha256",
            )
        )
    x, h = read(a, k, header, method)
    y, j = read(b, k, header, method)
    return (*diff(x, y), h, j)


def main():
    results = {
        "versions": {
            k: version(k) for k in ["openpyxl", "python-calamine", "orjson", "pandas"]
        }
    }
    with tempfile.TemporaryDirectory() as d:
        for name, key in [("finance-vix", "DATE"), ("s-and-p-500-companies", "Symbol")]:
            old, new = [load(name + str(i) + ".csv") for i in (1, 0)]
            header = old[0].keys()
            counts = diff(index(old, key, header), index(new, key, header))
            record = results[name] = dict(
                rows=[len(old), len(new)], columns=len(header), counts=counts
            )
            for ext, methods in [
                ("json", ["rowfox", "stdlib", "orjson", "pandas"]),
                ("xlsx", ["rowfox", "calamine", "pandas"]),
            ]:
                a, b = [Path(d) / (n + "." + ext) for n in ("a", "b")]
                write(a, old)
                write(b, new)
                expected = (
                    *counts,
                    *[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a, b)],
                )
                samples = {m: [] for m in methods}
                for i in range(-1, 12):
                    j = i % len(methods)
                    for m in methods[j:] + methods[:j]:
                        start = time.perf_counter_ns()
                        got = run(a, b, key, header, m)
                        elapsed = (time.perf_counter_ns() - start) / 1e6
                        assert got == expected, (got, expected, m)
                        if i >= 0:
                            samples[m].append(round(elapsed, 3))
                med = {m: round(statistics.median(v), 3) for m, v in samples.items()}
                record[ext] = dict(samples_ms=samples, median_ms=med)
                print(name, ext, counts, med, flush=True)
    Path("holdout.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
