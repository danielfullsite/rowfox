"""Compare two trusted local native builds in one process, with full report parity.

Build both extensions for the current Python/OS in separate checkouts, then run:
    python -m lab.formats.native_ab --baseline /path/to/old/_scan...so \
        --candidate /path/to/new/_scan...so --trials 160
Add --dense-matrix for both datasets, five edit densities and full-report
comparison against an orjson adapter. Set ROWFOX_CSV_DIR to the pinned CSV
fixtures. The Python wrapper is the same
for both builds; this measures native-only changes, not arbitrary releases.
"""
import argparse
import hashlib
import importlib.util
import json
import platform
import random
import statistics
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import rowfox
from rowfox import core
from .holdout import load, read, run, version, write


def native(label, path):
    path = Path(path).resolve(strict=True)
    spec = importlib.util.spec_from_file_location(f"{label}._scan", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load native extension: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, hashlib.sha256(path.read_bytes()).hexdigest()


def orjson_report(a, b, key, header):
    """Same report on the pinned flat-string domain, not a general validator.

    orjson's object parser does not detect duplicate field names; no claim of
    equivalent validation outside this controlled domain is made.
    """
    left, ha = read(a, key, header, "orjson")
    right, hb = read(b, key, header, "orjson")
    missing, added = sorted(left.keys()-right.keys()), sorted(right.keys()-left.keys())
    findings = [{"code": "MISSING_ROW", "row": k} for k in missing[:5000]]
    findings.extend({"code": "ADDED_ROW", "row": k} for k in added[:5000-len(findings)])
    total, changed = len(missing)+len(added), 0
    fields = [f for f in header if f != key]
    for k in sorted(left.keys() & right.keys()):
        u, v = left[k], right[k]
        if u == v:
            continue
        changed += 1
        for f in fields:
            if u[f] != v[f]:
                total += 1
                if len(findings) < 5000:
                    findings.append({"code": "CHANGED_CELL", "row": k, "field": f,
                                     "expected": u[f], "actual": v[f]})
    return core._report(ha, hb, len(left), len(right), missing, added, changed,
                        findings, total, [], "0", [key], False)


def same_width_edit(value):
    """Change the final code point without changing its UTF-8 byte length."""
    if not value:
        return value
    width = len(value[-1].encode("utf8"))
    a,b = {1:("x","y"),2:("é","ö"),3:("漢","字"),4:("😀","😁")}[width]
    return value[:-1]+(b if value[-1]==a else a)


def matrix_cases(same_length=False):
    """Fixed workloads, generated before timing; never select by outcome."""
    for dataset, key in (("s-and-p-500-companies", "Symbol"), ("finance-vix", "DATE")):
        old, new = [load(f"{dataset}{i}.csv") for i in (1, 0)]
        yield f"{dataset}/historical", old, new, key
        rng = random.Random(77)
        order = list(range(len(new)))
        rng.shuffle(order)
        fields = [f for f in new[0] if f != key]
        for percent in (0, 1, 10, 50, 100):
            selected = set(order[:len(new)*percent//100])
            edited = [
                {f: (same_width_edit(v) if same_length else v + " revised")
                 if i in selected and f in fields else v
                 for f, v in row.items()}
                for i, row in enumerate(new)
            ]
            yield f"{dataset}/edit-{percent}", new, edited, key
            yield f"{dataset}/shuffle-edit-{percent}", new, [edited[i] for i in order], key


def compare_pair(baseline, candidate, trials, dense_matrix=False, same_length=False):
    if trials < 1:
        raise ValueError("trials must be positive")
    mods = {}
    fingerprints = {}
    for label, path in (("baseline", baseline), ("candidate", candidate)):
        mods[label], fingerprints[label] = native(label, path)
    if mods["baseline"] is mods["candidate"] or fingerprints["baseline"] == fingerprints["candidate"]:
        raise ValueError("Use distinct local extension builds; identical binaries cannot test an optimization")
    old, new = [load(f"s-and-p-500-companies{i}.csv") for i in (1, 0)]
    shuffled = new.copy()
    random.Random(77).shuffle(shuffled)
    edited = [dict(row, Security=row["Security"] + " revised") for row in new]
    output = {
        "python": platform.python_version(), "platform": platform.platform(),
        "rowfox_wrapper": rowfox.__version__, "orjson": version("orjson"),
        "native_sha256": fingerprints, "trials": trials, "cases": {},
        "orjson_scope": "validated key/schema and row counts plus hashes; not full Rowfox findings",
        "dense_matrix": dense_matrix, "same_length": same_length,
        "orjson_report_scope": "full report parity on pinned string fixtures only; not equivalent general validation",
    }
    had_module = hasattr(rowfox, "_scan")
    saved_module, saved_reader = getattr(rowfox, "_scan", None), core._text_table
    try:
        with tempfile.TemporaryDirectory() as folder:
            a, b = [Path(folder) / f"{name}.json" for name in ("a", "b")]
            cases = matrix_cases(same_length) if dense_matrix else (
                ("historical", old, new, "Symbol"),
                ("shuffled", old, shuffled, "Symbol"),
                ("edited", old, edited, "Symbol"),
            )
            for case, source, rows, key in cases:
                header = source[0].keys()
                write(a, source)
                write(b, rows)
                with patch.object(core, "_text_table", None):
                    expected = core.compare_files(a, b, key, [])
                counts = tuple(expected[x] for x in (
                    "missing_rows", "added_rows", "changed_rows",
                    "source_sha256", "candidate_sha256",
                ))
                methods = ["baseline", "candidate", "orjson", "orjson_report"] if dense_matrix else ["baseline", "candidate", "orjson"]
                samples = {m: [] for m in methods}
                for trial in range(trials+1):
                    rotation = trial % len(methods)
                    order = methods[rotation:] + methods[:rotation]
                    if trial % (2*len(methods)) >= len(methods):
                        order.reverse()
                    for method in order:
                        if method in mods:
                            rowfox._scan = mods[method]
                            core._text_table = mods[method].text_table
                        start = time.perf_counter_ns()
                        actual = (run(a,b,key,header,method) if method=="orjson"
                                  else orjson_report(a,b,key,header) if method=="orjson_report"
                                  else core.compare_files(a,b,key,[]))
                        elapsed = (time.perf_counter_ns()-start)/1e6
                        if actual != (counts if method=="orjson" else expected):
                            raise AssertionError((case, method, "report parity failure"))
                        if trial:
                            samples[method].append(elapsed)
                medians = {k:statistics.median(v) for k,v in samples.items()}
                output["cases"][case] = {
                    "counts_and_hashes": counts, "median_ms": medians,
                    "finding_count": expected.get("findings_total", len(expected["findings"])),
                    "rows": [len(source), len(rows)], "columns": len(header),
                    "p95_ms": {k:sorted(v)[(95*len(v)+99)//100-1] for k,v in samples.items()},
                    "candidate_over_baseline": medians["baseline"]/medians["candidate"],
                    "orjson_over_candidate": medians["orjson"]/medians["candidate"],
                    "samples_ms": samples,
                    **({"orjson_report_over_candidate": medians["orjson_report"]/medians["candidate"]} if dense_matrix else {}),
                }
    finally:
        core._text_table = saved_reader
        if had_module:
            rowfox._scan = saved_module
        elif hasattr(rowfox, "_scan"):
            del rowfox._scan
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--trials", type=int, default=160)
    p.add_argument("--dense-matrix", action="store_true", help="two pinned datasets, five edit densities, ordered and shuffled")
    p.add_argument("--same-length-matrix", action="store_true",
                   help="also select dense matrix; edits preserve UTF-8 byte width of nonempty cells")
    args = p.parse_args()
    print(json.dumps(compare_pair(args.baseline, args.candidate, args.trials,
                                 args.dense_matrix or args.same_length_matrix,
                                 args.same_length_matrix), indent=2))


if __name__ == "__main__":
    main()
