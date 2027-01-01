# A stronger native DuckDB baseline

January 1, 2027, one Linux host with Python 3.12.16, DuckDB 2.0.1 and the Rowfox 0.7.1 source, then the 0.7.2 candidate. Both tools checked exact keyed source fidelity, parsed both files, validated keys and numerical values, reported counts and SHA-256 of both inputs. Not a general database benchmark.

**Accuracy:** 32/32 expected status decisions for both before and after the Rowfox change. The independent DuckDB adapter uses native CSV reading, literal VARCHAR keys, strict schema and duplicate/blank checks, full-range exact decimal string canonicalization, and a null-safe full outer join. On the timed weather dataset (small values fitting the range), a faster native validated DECIMAL(38,12) route is used; out-of-range values are rejected rather than rounded. It is deliberately a narrower numeric-domain timing baseline.

## Where 0.7.1 won and lost

Three warm measurements following one warm-up, alternating method order. Synthetic repetitions of 1,461 historical NOAA observations with generated IDs and one altered numerical cell. Both returned FAIL, exactly one changed row, all expected matched rows and the same hashes.

| Rows per file and layout | Rowfox 0.7.1 | DuckDB, one thread |
|---|---:|---:|
| 2M ordered ASCII | 475 ms | 6,262 ms |
| 2M reversed ASCII | 1,154 ms | 6,624 ms |
| 200k ordered simple quoted + Unicode | 2,991 ms (Python) | 423 ms |

The quoted fallback was about 7.1x slower than DuckDB; do not hide it.

## Candidate fix, same fixture hashes

0.7.2 adds a conservative native aligned simple-quoted/UTF-8 path and faster paired portable parsing. The native path validates every byte as strict UTF-8 without allocating a decoded copy, recognizes straightforward quoted fields, preserves the portable cell limit, and falls back to the standard CSV reader for complex syntax, non-ASCII keys, nonaligned layouts or unsupported cases.

| Rows per file and layout | Rowfox candidate median | DuckDB median | Threads (DuckDB) |
|---|---:|---:|---:|
| 200k ordered quoted + Unicode | 146 ms | 956 ms | 1 |
| 1M ordered quoted + Unicode | 365 ms | 2,750 ms | 1 |
| 2M seeded random ASCII | 2,468 ms | 6,756 ms | 1 |
| 1M ordered quoted + Unicode | 375 ms | 1,155 ms | 4 |
| 2M seeded random ASCII | 2,869 ms | **2,280 ms** | 4 |

Rowfox wins these ordered quoted cases, including against DuckDB using four threads; DuckDB wins the 2M random four-thread comparison. No claim to win all workloads. Times vary across rounds; see raw samples, not just best numbers. Quoted profile contains simple quoted Unicode category fields, not arbitrary escaped quotes or embedded newlines; those use the portable path. Baseline 'shuffled' raw records are deterministic reverse order; random profile is a seeded shuffle. Peak RSS is for the combined two-method process (not a per-tool memory comparison).

The 500 seeded differential controls produced matching full results (excluding engine) between old portable, new portable and new auto paths, including escaped quotes, embedded newlines, Unicode, changed values, duplicate/blank keys, invalid decimal and missing rows. The tests also exercise invalid UTF-8 sequences. These are designed controls, not a measured production failure rate.

## Reproduce

```sh
python -m pip install 'duckdb==2.0.1' 'setuptools>=77'
python setup.py build_ext --inplace
python -m lab.duckdb_duel
python -m lab.duckdb_duel 1000000 quoted 3
python -m lab.duckdb_duel 2000000 random 3
DUCKDB_THREADS=4 python -m lab.duckdb_duel 1000000 quoted 3
DUCKDB_THREADS=4 python -m lab.duckdb_duel 2000000 random 3
python -m unittest discover -s tests -v
```

[Raw records and case decisions](duckdb-results.json).

## 0.7.3: disordered native gate

We then measured the exact same 0.7.2 native scanner, the 0.7.3 candidate
scanner and DuckDB with four threads in one warm process, rotating order
over three measured runs after one warm-up. All three verify the same
counts and input digests.

| Layout | Rowfox 0.7.2 | Rowfox 0.7.3 | DuckDB, 4 threads |
|---|---:|---:|---:|
| 500k seeded random | 531 ms | 299 ms | 835 ms |
| 2M seeded random | 3,014 ms | 1,552 ms | 2,557 ms |
| 2M reversed | 1,129 ms | 883 ms | 4,273 ms |

The once-losing 2M random case is now 1.65x faster than that DuckDB adapter
on this machine. The 0.7.3 native path uses an exact bounded flat index
and up to four matching workers on large disordered ASCII tables, plus
parallel parsing and reverse-order handling. Hashes never decide equality.
Long probe chains fall back to exact deterministic sorting. The 500
additional random parity cases, including duplicate absent keys and late
invalid values, matched the portable result; a 150-key same-bucket
collision test preserved PASS, FAIL and INVALID.

To reproduce, save and compile the baseline's scanner from commit
`1fb08fce723a2a1d451130375ee7f99884e64806` as a separate extension
named `_scan` in a temporary folder. In this checkout build the candidate,
then run (Linux example):

```sh
c++ -std=c++17 -O3 -shared -fPIC $(python3-config --includes) /path/to/baseline/_scan.cpp -o /tmp/baseline/_scan$(python3-config --extension-suffix)
python setup.py build_ext --inplace
python -m lab.random_duel /tmp/baseline/_scan$(python3-config --extension-suffix)
```

[Raw rotated measurements](random-results.json). The test is limited to
native ASCII keyed fidelity and the same NOAA-derived records, not
arbitrary SQL, contracts, or hardware.
