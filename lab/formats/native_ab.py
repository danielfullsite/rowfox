"""Compare two trusted local native builds in one process, with full report parity.

Build both extensions for the current Python/OS in separate checkouts, then run:
    python -m lab.formats.native_ab --baseline /path/to/old/_scan...so \
        --candidate /path/to/new/_scan...so --trials 160
Set ROWFOX_CSV_DIR to the pinned CSV fixtures. The Python wrapper is the same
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
from .holdout import load, run, version, write


def native(label, path):
    path = Path(path).resolve(strict=True)
    spec = importlib.util.spec_from_file_location(f"{label}._scan", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load native extension: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, hashlib.sha256(path.read_bytes()).hexdigest()


def compare_pair(baseline, candidate, trials):
    if trials < 1:
        raise ValueError("trials must be positive")
    mods = {}
    fingerprints = {}
    for label, path in (("baseline", baseline), ("candidate", candidate)):
        mods[label], fingerprints[label] = native(label, path)
    if mods["baseline"] is mods["candidate"]:
        raise ValueError("Use distinct local extension files")
    old, new = [load(f"s-and-p-500-companies{i}.csv") for i in (1, 0)]
    header = old[0].keys()
    shuffled = new.copy()
    random.Random(77).shuffle(shuffled)
    edited = [dict(row, Security=row["Security"] + " revised") for row in new]
    output = {
        "python": platform.python_version(), "platform": platform.platform(),
        "rowfox_wrapper": rowfox.__version__, "orjson": version("orjson"),
        "native_sha256": fingerprints, "trials": trials, "cases": {},
    }
    had_module = hasattr(rowfox, "_scan")
    saved_module, saved_reader = getattr(rowfox, "_scan", None), core._text_table
    try:
        with tempfile.TemporaryDirectory() as folder:
            a, b = [Path(folder) / f"{name}.json" for name in ("a", "b")]
            write(a, old)
            for case, rows in (("historical", new), ("shuffled", shuffled), ("edited", edited)):
                write(b, rows)
                with patch.object(core, "_text_table", None):
                    expected = core.compare_files(a, b, "Symbol", [])
                counts = tuple(expected[x] for x in (
                    "missing_rows", "added_rows", "changed_rows",
                    "source_sha256", "candidate_sha256",
                ))
                methods = ["baseline", "candidate", "orjson"]
                samples = {m: [] for m in methods}
                for trial in range(trials+1):
                    order = methods[trial%3:] + methods[:trial%3]
                    if trial%6 >= 3:
                        order.reverse()
                    for method in order:
                        if method != "orjson":
                            rowfox._scan = mods[method]
                            core._text_table = mods[method].text_table
                        start = time.perf_counter_ns()
                        actual = (run(a,b,"Symbol",header,method) if method=="orjson"
                                  else core.compare_files(a,b,"Symbol",[]))
                        elapsed = (time.perf_counter_ns()-start)/1e6
                        if actual != (counts if method=="orjson" else expected):
                            raise AssertionError((case, method, "report parity failure"))
                        if trial:
                            samples[method].append(elapsed)
                medians = {k:statistics.median(v) for k,v in samples.items()}
                output["cases"][case] = {
                    "counts_and_hashes": counts, "median_ms": medians,
                    "candidate_over_baseline": medians["baseline"]/medians["candidate"],
                    "orjson_over_candidate": medians["orjson"]/medians["candidate"],
                    "samples_ms": samples,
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
    args = p.parse_args()
    print(json.dumps(compare_pair(args.baseline, args.candidate, args.trials), indent=2))


if __name__ == "__main__":
    main()
