"""Rowfox Benchmark v0.1: fixed, offline, reproducible, controlled full reports.

Run from a checkout: python -m lab.rowfox_benchmark --fixtures DIR --output results.json
Fixtures are pinned to lab/history/files.json. No package installs or network calls.
"""
import argparse
import csv
import hashlib
import importlib
import importlib.metadata
import io
import json
import math
import platform
import random
import statistics
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from rowfox import core

VERSION = "rowfox-benchmark-v0.1"
DATASETS = (
    ("s-and-p-500-companies", "Symbol", "2d77a78a569d00c0ecc915d982c023d3a91598f21045877dd975c364eb276c0f"),
    ("finance-vix", "DATE", "91de01a4811f4edbedf7751988d7720e936b93440d909d5ca2cd69e05a6ece47"),
    ("airport-codes", "ident", "c8a5fc38dec9e22898dfb96acedfdde010aff16d9318f36e3f313c361d35e955"),
)
SCENARIOS = ("same", "edit-1", "edit-10", "edit-50", "edit-100",
             "dense-same-length", "missing", "added", "mixed", "duplicate-key")
SCOPE = "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
CAP = 5000
OPTIONAL = ("orjson", "pandas", "duckdb", "polars", "datacompy", "deepdiff", "great_expectations")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(directory, dataset, key, digest):
    raw = (directory / (dataset + "0.csv")).read_bytes()
    if sha(raw) != digest:
        raise ValueError("Fixture hash mismatch: " + dataset)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    rows = list(reader)
    # Take a bounded, seeded subset; never choose rows based on benchmark results.
    if any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError("Nonrectangular fixture")
    if len({r[key] for r in rows}) != len(rows) or any(not r[key].strip() for r in rows):
        raise ValueError("Nonunique or blank key")
    rows = random.Random(1401).sample(rows, min(1024, len(rows)))
    return sorted(rows, key=lambda r: r[key])


def mutate(rows, key, scenario, order):
    n = len(rows)
    candidate = [dict(r) for r in rows]
    ranks = list(range(n))
    random.Random(77).shuffle(ranks)
    fields = [f for f in rows[0] if f != key]
    if scenario.startswith("edit-"):
        count = max(1, n * int(scenario[5:]) // 100)
        for i in ranks[:count]:
            for f in fields:
                candidate[i][f] += " revised"
    elif scenario == "dense-same-length":
        for r in candidate:
            for f in fields:
                value = r[f]
                if value:
                    r[f] = ("X" if value[0] != "X" else "Y") + value[1:]
    elif scenario in ("missing", "mixed"):
        candidate = candidate[1:]
        if scenario == "mixed":
            for f in fields:
                candidate[0][f] += " revised"
    elif scenario == "duplicate-key":
        candidate.append(dict(candidate[0]))
    if scenario in ("added", "mixed"):
        extra = dict(rows[-1])
        extra[key] = "__rowfox_benchmark_extra__"
        if any(r[key] == extra[key] for r in rows):
            raise ValueError("Generated key already exists")
        candidate.append(extra)
    if order == "shuffled":
        random.Random(91).shuffle(candidate)
    else:
        candidate.sort(key=lambda r: r[key])
    return candidate


def write(path, rows):
    if path.suffix == ".json":
        path.write_bytes(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    else:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\r\n")
            writer.writeheader()
            writer.writerows(rows)


def indexed(rows, key, header):
    out = {}
    for r in rows:
        if set(r) != set(header) or any(type(v) is not str for v in r.values()):
            raise ValueError("Outside controlled flat-string scope")
        k = r[key]
        if not k.strip() or k in out:
            raise ValueError("Invalid row key")
        out[k] = r
    return out


def report(left, right, key, header, a_hash, b_hash):
    """Independent reference projection for the controlled exact-text domain."""
    a, b = indexed(left, key, header), indexed(right, key, header)
    missing, added = sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())
    findings = []
    changed = total = 0

    def emit(item):
        nonlocal total
        total += 1
        if len(findings) < CAP:
            findings.append(item)

    for k in missing:
        emit({"code": "MISSING_ROW", "row": k})
    for k in added:
        emit({"code": "ADDED_ROW", "row": k})
    for k in sorted(a.keys() & b.keys()):
        different = False
        if a[k] != b[k]:
            for f in header:
                if f != key and a[k][f] != b[k][f]:
                    different = True
                    emit({"code": "CHANGED_CELL", "row": k, "field": f,
                          "expected": a[k][f], "actual": b[k][f]})
        changed += different
    out = {"schema": "reportrift.compare.v1", "status": "FAIL" if total else "PASS",
           "source_sha256": a_hash, "candidate_sha256": b_hash,
           "source_rows": len(a), "candidate_rows": len(b),
           "matched_rows": len(a) - len(missing), "missing_rows": len(missing),
           "added_rows": len(added), "changed_rows": changed,
           "findings": findings, "totals": [], "tolerance": "0", "scope": SCOPE}
    if total > len(findings):
        out.update(findings_total=total, findings_truncated=True)
    return out


def read(path, method, modules):
    raw = path.read_bytes()
    if method == "pandas":
        pd = modules["pandas"]
        if path.suffix == ".csv":
            frame = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
        else:
            frame = pd.read_json(io.BytesIO(raw), dtype=str, convert_dates=False)
        rows = frame.to_dict("records")
    elif path.suffix == ".csv":
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True))
    elif method == "orjson":
        rows = modules["orjson"].loads(raw)
    else:
        rows = json.loads(raw)
    return rows, sha(raw)


def adapter(a, b, key, header, method, modules):
    left, ah = read(a, method, modules)
    right, bh = read(b, method, modules)
    return report(left, right, key, header, ah, bh)


def rowfox(a, b, key, portable=False):
    try:
        if portable:
            with patch.object(core, "_text_table", None):
                return core.compare_files(a, b, key, [])
        return core.compare_files(a, b, key, [])
    except core.InvalidInput:
        return {"status": "INVALID"}


def summary(samples):
    ordered = sorted(samples)
    return {"samples_ms": samples, "median_ms": statistics.median(samples),
            "p95_ms": ordered[math.ceil(.95 * len(ordered)) - 1]}


def run(fixtures, trials):
    if trials < 3:
        raise ValueError("At least three measured trials required")
    modules = {}
    versions = {}
    for name in OPTIONAL:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
        if name in ("orjson", "pandas") and versions[name]:
            try:
                modules[name] = importlib.import_module(name)
            except ImportError:
                pass
    root = Path(core.__file__).parent
    fingerprint = {f.name: sha(f.read_bytes()) for f in root.iterdir()
                   if f.name in ("core.py", "text_tables.hpp", "_scan.cpp") or
                   (f.name.startswith("_scan.") and f.suffix in (".so", ".pyd"))}
    result = {"schema": VERSION, "environment": {"python": platform.python_version(),
              "platform": platform.platform(), "machine": platform.machine(),
              "native_available": core._text_table is not None, "dependencies": versions,
              "source_fingerprints": fingerprint}, "trials": trials,
              "protocol": "One warmup; rotated order; full report object including input hashes and capped exact diagnostics; no output serialization. Comparable only on controlled flat-string valid inputs. Invalid tests derived from duplicate keys; other validation capabilities unranked.",
              "cases": []}
    with tempfile.TemporaryDirectory() as tmp:
        for name, key, digest in DATASETS:
            left = load(fixtures, name, key, digest)
            header = list(left[0])
            for fmt in ("csv", "json"):
                a, b = (Path(tmp) / (x + "." + fmt) for x in ("source", "candidate"))
                write(a, left)
                for order in ("ordered", "shuffled"):
                    for scenario in SCENARIOS:
                        right = mutate(left, key, scenario, order)
                        write(b, right)
                        expected = ({"status": "INVALID"} if scenario == "duplicate-key" else
                                    report(left, right, key, header, sha(a.read_bytes()), sha(b.read_bytes())))
                        methods = {"rowfox-default": lambda: rowfox(a,b,key),
                                   "rowfox-portable": lambda: rowfox(a,b,key,True)}
                        if scenario != "duplicate-key":
                            methods["stdlib-adapter"] = lambda: adapter(a,b,key,header,"stdlib",modules)
                            if "pandas" in modules:
                                methods["pandas-adapter"] = lambda: adapter(a,b,key,header,"pandas",modules)
                            if fmt == "json" and "orjson" in modules:
                                methods["orjson-adapter"] = lambda: adapter(a,b,key,header,"orjson",modules)
                        samples = {m: [] for m in methods}
                        errors = {}
                        keys = list(methods)
                        for i in range(-1, trials):
                            offset = i % len(keys)
                            for m in keys[offset:] + keys[:offset]:
                                if m in errors:
                                    continue
                                start = time.perf_counter_ns()
                                try:
                                    actual = methods[m]()
                                    elapsed = (time.perf_counter_ns()-start)/1e6
                                    if actual != expected:
                                        errors[m] = "full report mismatch"
                                    elif i >= 0:
                                        samples[m].append(elapsed)
                                except Exception as exc:
                                    errors[m] = type(exc).__name__ + ": " + str(exc)[:180]
                        observations = {m: ({"status": "FAIL", "error": errors[m]} if m in errors
                                             else {"status": "PASS", **summary(samples[m])}) for m in keys}
                        result["cases"].append({"id": "/".join((name,fmt,order,scenario)),
                            "fixture_sha256": digest, "source_rows": len(left), "candidate_rows": len(right),
                            "source_sha256": sha(a.read_bytes()), "candidate_sha256": sha(b.read_bytes()),
                            "expected_status": expected["status"], "report_sha256": sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),
                            "observations": observations})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=7)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.fixtures, args.trials)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    failures = [(c["id"], m) for c in result["cases"] for m, v in c["observations"].items()
                if v["status"] != "PASS" and m.startswith("rowfox-")]
    print(f"{len(result['cases'])} cases; {len(failures)} Rowfox failures; results at {args.output}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
