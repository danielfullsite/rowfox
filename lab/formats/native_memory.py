"""Fresh-process peak RSS comparison for a fixed dense JSON workload.

Linux only (ru_maxrss is KiB). CPU timings from native_ab are the primary
performance evidence; this measures process peak RSS, not allocation counts.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile
import time


def worker(path, a, b):
    import resource
    import rowfox
    from rowfox import core

    if path == "portable":
        core._text_table = None
    else:
        spec = importlib.util.spec_from_file_location("memory_build._scan", path)
        if spec is None or spec.loader is None:
            raise ValueError("Cannot load native extension")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        rowfox._scan, core._text_table = mod, mod.text_table
    initial = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    start = time.perf_counter_ns()
    report = core.compare_files(Path(a), Path(b), "id", [])
    elapsed = (time.perf_counter_ns()-start)/1e6
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "initial_peak_kib": initial, "peak_kib": peak,
        "peak_increment_kib": max(0, peak-initial), "elapsed_ms": elapsed,
        "report_sha256": hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest(),
        "findings_total": report.get("findings_total", len(report["findings"])),
        # Retained object identities, not the total allocations performed.
        # Computed only after the measured peak and timing are captured.
        "retained_cell_value_objects": len({id(f[k]) for f in report["findings"]
                                            if f["code"]=="CHANGED_CELL"
                                            for k in ("expected", "actual")}),
    }


def compare(baseline, candidate, trials, membership=False, repeated=False, unicode_lines=False):
    if not sys.platform.startswith("linux"):
        raise RuntimeError("This runner reports Linux peak RSS in KiB")
    if trials < 1:
        raise ValueError("trials must be positive")
    paths = {label: str(Path(path).resolve(strict=True))
             for label, path in (("baseline", baseline), ("candidate", candidate))}
    hashes = {label: hashlib.sha256(Path(path).read_bytes()).hexdigest()
              for label, path in paths.items()}
    if hashes["baseline"] == hashes["candidate"]:
        raise ValueError("Identical binaries cannot test an optimization")
    with tempfile.TemporaryDirectory() as d:
        a, b = [Path(d)/f"{name}.json" for name in ("a", "b")]
        # Generate incrementally so the parent does not retain a large table
        # before creating the fresh measurement processes.
        nrows = 40000
        def write_rows(path, order, suffix):
            with path.open("w", encoding="utf8") as f:
                f.write("[\n" if unicode_lines else "[")
                for n, i in enumerate(order):
                    if n:
                        f.write(",\n" if unicode_lines else ", ")
                    row = {"id": f"{i:05}", **{f"field{j}": f"value-{(i//100 if repeated else i):05}-{j}-{suffix}"
                                              for j in range(7)}}
                    if unicode_lines:
                        for j in range(7):
                            row[f"field{j}"] += "-東京😀"
                    f.write(json.dumps(row, ensure_ascii=False))
                f.write("]")
        order = list(range(nrows))
        write_rows(a, order, "original")
        if membership:
            order = list(range(nrows-1000, 2*nrows-1000))
        random.Random(77).shuffle(order)
        write_rows(b, order, "revised")
        def invoke(path):
            cmd = [sys.executable, "-m", "lab.formats.native_memory",
                   "--worker", path, str(a), str(b)]
            return json.loads(subprocess.check_output(cmd, text=True))
        expected = invoke("portable")
        samples = {label: [] for label in paths}
        for i in range(trials):
            for label in (("baseline", "candidate") if i%2==0 else ("candidate", "baseline")):
                actual = invoke(paths[label])
                if actual["report_sha256"] != expected["report_sha256"]:
                    raise AssertionError("Full report parity failure")
                samples[label].append(actual)
        return {"native_sha256": hashes, "trials": trials, "rows": nrows, "membership_heavy": membership, "repeated_values": repeated, "unicode_lines": unicode_lines,
                "bytes": [a.stat().st_size,b.stat().st_size],
                "input_sha256": [hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)],
                "portable": expected, "samples": samples,
                "median_peak_kib": {k:statistics.median(r["peak_kib"] for r in v)
                                    for k,v in samples.items()}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline")
    p.add_argument("--candidate")
    p.add_argument("--trials", type=int, default=5)
    p.add_argument("--worker", nargs=3)
    p.add_argument("--unicode-lines", action="store_true", help="UTF-8 data with row separators on new lines")
    p.add_argument("--repeated", action="store_true", help="100 adjacent keys share the same non-key values")
    p.add_argument("--membership", action="store_true", help="39,000 missing and added rows")
    args = p.parse_args()
    if args.worker:
        print(json.dumps(worker(*args.worker)))
    elif args.baseline and args.candidate:
        print(json.dumps(compare(args.baseline, args.candidate, args.trials, args.membership, args.repeated, args.unicode_lines), indent=2))
    else:
        p.error("provide both --baseline and --candidate")


if __name__ == "__main__":
    main()
