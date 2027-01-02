"""Paired XLSX control for shared text parser changes."""
import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import rowfox
from rowfox import core
from .native_ab import native
from .holdout import load, write


def compare(baseline, candidate, trials):
    if trials < 1:
        raise ValueError("trials must be positive")
    mods = {k: native(k, p)[0] for k, p in (("baseline", baseline), ("candidate", candidate))}
    result = {}
    with tempfile.TemporaryDirectory() as d:
        a, b = [Path(d)/f"{x}.xlsx" for x in "ab"]
        for dataset, key in (("s-and-p-500-companies", "Symbol"), ("finance-vix", "DATE")):
            old, new = [load(f"{dataset}{i}.csv") for i in (1, 0)]
            write(a, old)
            write(b, new)
            with patch.object(core, "_text_table", None):
                expected = core.compare_files(a, b, key, [])
            samples = {k: [] for k in mods}
            for i in range(trials):
                for k in (("baseline", "candidate") if i%2==0 else ("candidate", "baseline")):
                    rowfox._scan, core._text_table = mods[k], mods[k].text_table
                    start = time.perf_counter_ns()
                    actual = core.compare_files(a, b, key, [])
                    dt = (time.perf_counter_ns()-start)/1e6
                    if actual != expected:
                        raise AssertionError("XLSX full report parity failure")
                    samples[k].append(dt)
            result[dataset] = {"samples_ms": samples,
                               "median_ratio": statistics.median(samples["baseline"]) /
                                               statistics.median(samples["candidate"])}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--trials", type=int, default=12)
    args = p.parse_args()
    print(json.dumps(compare(args.baseline, args.candidate, args.trials), indent=2))


if __name__ == "__main__":
    main()
