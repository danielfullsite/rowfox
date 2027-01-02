# Rowfox Benchmark v0.2 — orjson, DuckDB and Polars

Two new runs on the **same fixed 120-case v0.1 matrix**, with pinned public snapshots and controlled artificial mutations. Rowfox source files and native build fingerprints are recorded in the results. These are full report object comparisons on a known flat-string schema, not general parser or query-engine rankings, not third-party certification and not a promise of 3×.

## Results

Linux x86-64, Python 3.12.16; orjson 3.10.18, DuckDB 1.3.2 and Polars 1.31.0; one thread for each relational adapter, warm process, rotating method order, uncontrolled OS cache. Timed: reading input, hashing both files, comparing keys and values, constructing a complete bounded report (no output serialization). One warmup, then 3 and 7 measurements per method. Tail numbers based on this small sample are descriptive.

| Method | Valid report parity, each run | Median ratio (3 trials / 7 trials) | ≥3× (3 / 7) | Rowfox losses (3 / 7) |
|---|---:|---:|---:|---:|
| orjson + keyed Python report (JSON only) | 54/54 | 4.88× / 4.55× | 33 / 33 | 18 / 18 |
| DuckDB typed native full join + bounded report | 108/108 | 2.67× / 2.60× | 49 / 44 | 9 / 4 |
| Polars typed native full join + bounded report | 108/108 | 1.34× / 1.23× | 33 / 31 | 35 / 32 |

Ratio = comparator per-case median / Rowfox default per-case median, followed by median across applicable cases. A value below 1 means Rowfox lost. All 120/120 local default and portable outcomes matched the independent oracle in both runs. DuckDB and Polars also rejected the 12 designed duplicate-key inputs per run (120/120 total), not timed as valid throughput. orjson is not compared on CSV or duplicate-key invalid cases. No broader invalid-schema or full validation equivalence is claimed.

**S&P 500 dense JSON, run 2:** against orjson full-report adapter, ordered 100% edited 2.58×, shuffled 100% edited 2.67×, ordered dense same-length 3.38×, shuffled dense same-length 3.14×. These are controlled sampled-snapshot cases, different from previous historical-pair benchmark fixtures and count-only measurements. The same ordered/shuffled edit-100 cases remain below 3× versus orjson and Polars; report all losses.

DuckDB and Polars compare typed string columns using native full joins and filter changed/missing/added rows before the Python report projection. Both explicitly check key uniqueness. DuckDB reads named file paths plus a separate hash read and materializes both inputs; connection startup is excluded but table creation/cleanup are included. Polars parses the same bytes used for hashing. Explicit fixture schema is supplied to both relational engines. orjson reads JSON bytes and performs the keyed projection in Python. These are specific adapter implementations, not limits on what a competitor could achieve with a different strategy; other implementers are encouraged to improve them.

## All raw results

- Run 1: [S&P](run-1-s-and-p-500-companies.json), [VIX](run-1-finance-vix.json), [airports](run-1-airport-codes.json).
- Run 2: [S&P](run-2-s-and-p-500-companies.json), [VIX](run-2-finance-vix.json), [airports](run-2-airport-codes.json).

Every case carries the source/candidate and oracle report SHA-256, exact verdict, per-method timing samples (or explicit mismatch/error), environment and source/binary fingerprints. No cases selected by performance.

## Reproduce

Use the [v0.1 fixture instructions](../world-benchmark/README.md) to download the pinned fixture bytes and build Rowfox. Install into an isolated Python 3.12 environment; these are **benchmark-only** optional dependencies, not Rowfox runtime dependencies.

```sh
python -m pip install -r lab/world-benchmark-v2/requirements.txt
POLARS_MAX_THREADS=1 python -m unittest discover -s tests -p test_world_benchmark_v2.py -v
POLARS_MAX_THREADS=1 python -m lab.rowfox_benchmark_v2 --fixtures /path/to/fixtures --trials 7 --output v2-results.json
```

On PowerShell use `$env:POLARS_MAX_THREADS = "1"` before the commands. The runner makes no network calls, requires the pinned hashes and records actual package versions plus thread counts. If native Rowfox is unavailable the default path is portable; do not compare that run with a native run as if they were equivalent. The projection tests cover sorting, cap semantics, membership changes, quoting, Unicode, empty strings, leading-zero IDs and duplicate keys. Optional adapter tests skip if dependencies are absent; the separate public standard-runner workflow explicitly installs them.

## Remaining

Independent outside-party reproductions, larger full-snapshot cases, multi-threaded arms, independent memory/RSS isolation and broader validity coverage are still required. The 3× target remains open; a high median does not erase losses. The 100M experimental lab is a separate capability and not included in this speed table.
