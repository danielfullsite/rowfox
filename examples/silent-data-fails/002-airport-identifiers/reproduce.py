"""Check text fidelity of installed readers. Work only in a temporary directory."""

import csv
import hashlib
import importlib.metadata as md
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from rowfox.core import compare_files

SHA256 = "c8a5fc38dec9e22898dfb96acedfdde010aff16d9318f36e3f313c361d35e955"
CASES = ["control", "countries", "codes", "lines", "literal", "numbers", "airport"]


def write(p, rows):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "value"])
        w.writerows(rows)


def fixtures(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Use the exact airport-codes.csv snapshot listed in README.md")
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    lines = [(r["ident"], r["iso_country"]) for r in rows if r["iso_country"]]
    subset = lines[:100] + [r for r in lines[100:] if r[1] == "NA"]
    airports = [x for x in rows if re.fullmatch("[1-9]+E[0-9]+", x["ident"])]
    if len(subset) != 403 or len(airports) != 12:
        raise ValueError("Unexpected subset")
    write("airport.csv", [(f"r{i}", r["ident"]) for i, r in enumerate(airports)])
    with open("real.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "value", "lat", "lon"])
        for i, x in enumerate(airports):
            w.writerow([f"r{i}", x["ident"], *x["coordinates"].split(", ")])
    write("countries.csv", subset)
    write("codes.csv", [("A", "00123"), ("B", "123")])
    write("lines.csv", [("A", "some\r\ntext"), ("B", '"a,b"'), ("C", "x\ry")])
    write(
        "literal.csv",
        [("A", "NA"), ("B", "NULL"), ("C", "null"), ("D", "N/A"), ("E", "foo")],
    )
    write(
        "numbers.csv",
        [("A", "1234567890123456789012345"), ("B", "1234567890123456789012346")],
    )
    write("control.csv", [("A", "Mexico"), ("B", "United States")])


def read(k, p):
    if k == "pandas":
        import pandas as pd

        return pd.read_csv(p).itertuples(index=False, name=None)
    if k == "polars":
        import polars as pl

        return pl.read_csv(p).rows()
    if k == "duckdb":
        import duckdb

        return duckdb.read_csv(str(p)).fetchall()
    if k == "pyarrow":
        import pyarrow.csv as pc

        return zip(*pc.read_csv(p).to_pydict().values())
    if k == "dask":
        import dask.dataframe as dd

        return dd.read_csv(str(p)).compute().itertuples(index=False, name=None)
    if k == "tablib":
        import tablib

        return list(tablib.Dataset().load(p.read_bytes().decode(), format="csv"))
    if k == "petl":
        import petl

        return list(petl.fromcsv(str(p), encoding="utf-8"))[1:]
    if k == "csvkit":
        b = subprocess.check_output(
            [str(Path(sys.executable).parent / "csvjson"), str(p)]
        )
        return [(r["id"], r["value"]) for r in json.loads(b)]
    if k == "sqlmesh":
        from sqlmesh.core.model.seed import Seed

        return next(Seed(content=p.read_bytes().decode()).reader().read()).itertuples(
            index=False, name=None
        )
    if k == "geoparquet-io":
        import geoparquet_io as gpio

        geo = Path("point.csv")
        with geo.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "value", "lat", "lon"])
            with p.open(newline="") as src:
                for r in csv.DictReader(src):
                    w.writerow([r["id"], r["value"], 10, 20])
        t = gpio.convert(
            Path("real.csv") if p.name == "airport.csv" else geo
        ).to_arrow()
        return zip(t["id"].to_pylist(), t["value"].to_pylist())
    raise KeyError(k)


def typed(k, p):
    if k == "pandas":
        import pandas as pd

        return pd.read_csv(p, dtype=str, keep_default_na=False).itertuples(
            index=False, name=None
        )
    if k == "polars":
        import polars as pl

        return pl.read_csv(p, infer_schema=False).rows()
    if k in ("duckdb", "geoparquet-io"):
        import duckdb

        return (
            duckdb.read_csv(str(p), dtype={"value": "VARCHAR"})
            .project("id, value")
            .fetchall()
        )
    if k == "pyarrow":
        import pyarrow.csv as pc

        return zip(
            *pc.read_csv(
                p, convert_options=pc.ConvertOptions(column_types={"value": "string"})
            )
            .to_pydict()
            .values()
        )
    if k == "dask":
        import dask.dataframe as dd

        return (
            dd.read_csv(str(p), dtype=str, keep_default_na=False)
            .compute()
            .itertuples(index=False, name=None)
        )
    if k == "csvkit":
        b = subprocess.check_output(
            [str(Path(sys.executable).parent / "csvjson"), "-I", "--blanks", str(p)]
        )
        return [(r["id"], r["value"]) for r in json.loads(b)]
    if k == "sqlmesh":
        from sqlmesh.core.model.seed import CsvSettings, Seed

        return next(
            Seed(content=p.read_bytes().decode())
            .reader(settings=CsvSettings(keep_default_na=False))
            .read()
        ).itertuples(index=False, name=None)
    return read(k, p)


def check(k, name, guard):
    p = Path(name + ".csv")
    geo_control = guard and k == "geoparquet-io"
    data = (
        typed(k, Path("real.csv") if geo_control and name == "airport" else p)
        if guard
        else read(k, p)
    )
    out = Path("observed.csv")
    write(out, data)
    with p.open(encoding="utf-8", newline="") as f:
        source = list(csv.reader(f))[1:]
    with out.open(encoding="utf-8", newline="") as f:
        target = list(csv.reader(f))[1:]
    a, b = dict(source), dict(target)
    if len(a) != len(source) or len(b) != len(target) or a.keys() != b.keys():
        raise ValueError(f"{k} {name}: changed keys or row count")
    changed = sum(v != b[key] for key, v in a.items())
    report = compare_files(str(p), str(out), "id", [])
    if report["status"] != ("FAIL" if changed else "PASS") or (
        changed and not any(x["code"] == "CHANGED_CELL" for x in report["findings"])
    ):
        raise RuntimeError(f"{k} {name}: independent check disagrees with Rowfox")
    if guard and changed:
        raise ValueError(f"{k} {name}: {changed} changes with text settings")
    mode = "duckdb-bypass" if geo_control else ("guard" if guard else "default")
    print(
        k,
        md.version(k),
        mode,
        name,
        len(a),
        changed,
        report["status"],
        sep=",",
        flush=True,
    )


def main():
    if len(sys.argv) < 3:
        raise SystemExit("Usage: python reproduce.py airport-codes.csv READER ...")
    path = Path(sys.argv[1]).resolve()
    work = Path.cwd()
    with TemporaryDirectory() as folder:
        try:
            os.chdir(folder)
            fixtures(path)
            for k in sys.argv[2:]:
                for name in CASES:
                    check(k, name, False)
                for name in ["countries", "airport"]:
                    if k == "sqlmesh" and name == "airport":
                        continue
                    check(k, name, True)
        finally:
            os.chdir(work)


if __name__ == "__main__":
    main()
