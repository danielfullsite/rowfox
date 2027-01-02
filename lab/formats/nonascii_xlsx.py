"""Compare historical XLSX files in a fixed local directory, without changing checks."""
import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from .holdout import diff, index, load, run, version, write
from rowfox import core


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, help="Dedicated local fixture directory")
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    old, new = [load(f"s-and-p-500-companies{i}.csv") for i in (1, 0)]
    header = old[0].keys()
    a, b = [args.directory / (n + ".xlsx") for n in ("source", "candidate")]
    if a.exists() != b.exists():
        raise ValueError("Use either both existing generated files or an empty directory")
    if not a.exists():
        write(a, old)
        write(b, new)
    # Verify the existing or generated XLSX contents with the independent reader,
    # against the pinned original CSVs, before timing anything.
    from .holdout import read
    for p, rows in ((a, old), (b, new)):
        actual, _ = read(p, "Symbol", header, "calamine")
        assert actual == index(rows, "Symbol", header)
    counts = diff(index(old, "Symbol", header), index(new, "Symbol", header))
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (a, b)]
    expected = (*counts, *hashes)
    methods = ["rowfox", "calamine", "pandas"]
    samples = {m: [] for m in methods}
    for trial in range(-1, 12):
        i = trial % len(methods)
        for method in methods[i:] + methods[:i]:
            start = time.perf_counter_ns()
            actual = run(a, b, "Symbol", header, method)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            assert actual == expected, (method, actual, expected)
            if trial >= 0:
                samples[method].append(elapsed)
    print(json.dumps({
        "native_delta": core._xlsx_delta(a.read_bytes(), b.read_bytes(), b"Symbol") is not None,
        "hashes": hashes, "counts": counts, "rows": [len(old), len(new)],
        "versions": {m: version(m) for m in ("openpyxl", "python-calamine", "pandas")},
        "samples_ms": samples, "median_ms": {m: statistics.median(v) for m,v in samples.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
