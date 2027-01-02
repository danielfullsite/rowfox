"""Run the existing Airports comparison against the previously nearest Polars adapter."""
import json
import os
import statistics
import time
from pathlib import Path

from . import run


def main():
    root = Path(os.environ["ROWFOX_CSV_DIR"])
    a, b = [root / f"airport-codes{i}.csv" for i in "10"]
    h, x = run.reference(a)
    g, y = run.reference(b)
    assert h == g
    expected = (len(x.keys() - y.keys()), len(y.keys() - x.keys()),
                sum(x[i] != y[i] for i in x.keys() & y.keys()))
    del x, y
    digests = tuple(run.manifest[p.name]["sha256"] for p in (a, b))
    assert tuple(run.digest(p) for p in (a, b)) == digests
    samples = {"gate": [], "polars": []}
    for i in range(7):
        methods = [run.gate, run.polars] if i % 2 == 0 else [run.polars, run.gate]
        for fn in methods:
            start = time.perf_counter_ns()
            result = fn(a, b, h[0])
            if fn == run.gate:
                actual = (result["missing_rows"], result["added_rows"], result["changed_rows"])
                hashes = (result["source_sha256"], result["candidate_sha256"])
            else:
                actual = result
                hashes = tuple(run.digest(p) for p in (a, b))
            elapsed = (time.perf_counter_ns() - start) / 1e6
            assert actual == expected and hashes == digests, (fn.__name__, actual, expected)
            if i:
                samples[fn.__name__].append(elapsed)
    print(json.dumps({
        "scope": "gate vs previously fastest Polars adapter; full six-way comparison not run",
        "counts": expected, "hashes": digests,
        "samples_ms": samples,
        "median_ms": {k: statistics.median(v) for k, v in samples.items()},
    }, indent=2))

if __name__ == "__main__":
    main()
