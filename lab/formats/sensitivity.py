"""Stress the paired reader with reordered and heavily edited company data."""

import hashlib
import json
import random
import statistics
import tempfile
import time
from pathlib import Path

from rowfox import __version__

from .holdout import diff, index, load, run, version, write


def main():
    old, new = [load(f"s-and-p-500-companies{i}.csv") for i in (1, 0)]
    header = old[0].keys()
    shuffled = new.copy()
    random.Random(77).shuffle(shuffled)
    changed = [dict(row, Security=row["Security"] + " revised") for row in new]
    results = {"rowfox": __version__, "orjson": version("orjson")}
    with tempfile.TemporaryDirectory() as folder:
        a, b = [Path(folder) / name for name in ("a.json", "b.json")]
        write(a, old)
        for case, rows in [
            ("historical", new),
            ("shuffled", shuffled),
            ("edited", changed),
        ]:
            write(b, rows)
            counts = diff(index(old, "Symbol", header), index(rows, "Symbol", header))
            expected = (
                *counts,
                *[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a, b)],
            )
            methods = ["rowfox", "orjson"]
            samples = {method: [] for method in methods}
            for trial in range(101):
                for method in methods:
                    start = time.perf_counter_ns()
                    actual = run(a, b, "Symbol", header, method)
                    elapsed = time.perf_counter_ns() - start
                    if actual != expected:
                        raise AssertionError((case, method, actual, expected))
                    if trial:
                        samples[method].append(elapsed / 1e6)
                methods.reverse()
            results[case] = {
                "counts": counts,
                "median_ms": {k: statistics.median(v) for k, v in samples.items()},
                "samples_ms": samples,
            }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
