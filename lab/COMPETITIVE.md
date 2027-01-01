# Competitive benchmark: exact local file acceptance

**Do not confuse a fast diff with a safe acceptance decision.** We measured
the same explicit policy across real implementations, including strong adapters
that add strict parsing, key uniqueness and exact decimal normalization.
The authoritative aggregate and source references are not inferred by AI.

## Accuracy (32 designed cases)

- 18 controls/mutations on 1,461 actual NOAA-derived historical records.
- 14 authored precision/identity cases: integers beyond 2^53, 30 fractional
  places, leading-zero identifiers, literal NA/NULL/blank, duplicates.
- Expected outcomes frozen in the code. 8 accepted, 24 blocked.
- Raw comparator modes are **not** policy validators. In the gate summary,
  errors fail closed; they receive no exact-status credit and are counted
  separately. Other legitimate usage/policies may produce different outcomes.
- Strong adapters share a separate strict CSV parser and decimal canonicalization,
  not Rowfox's core. They establish the strongest feasible comparison, and tie
  Rowfox's accuracy.

| Actual implementation | Accept/block decisions | Exact status | Unsafe pass | False alarm | Operational error |
|---|---:|---:|---:|---:|---:|
| Rowfox 0.5.0 | 32/32 | 32/32 | 0 | 0 | 0 |
| pandas 3.1.2 custom strict | 32/32 | 32/32 | 0 | 0 | 0 |
| DataComPy 1.3.0 with strict adapter | 32/32 | 32/32 | 0 | 0 | 0 |
| daff 1.4.2 with strict adapter | 32/32 | 32/32 | 0 | 0 | 0 |
| DuckDB 2.0.1 with strict adapter | 32/32 | 32/32 | 0 | 0 | 0 |
| DataComPy + default pandas CSV load | 28/32 | 18/32 | 4 | 0 | 1 |
| daff raw keyed unordered diff | 28/32 | 19/32 | 1 | 3 | 0 |
| csv-diff raw keyed diff | 24/32 | 19/32 | 5 | 3 | 0 |

The DataComPy raw path loses precision or literal identity through default
pandas inference on four cases; the underlying comparator **with a strict
adapter** passes all. daff raw does not block an extra cell and raises three false alarms on equivalent
decimal spellings. csv-diff raw silently collapses duplicate IDs, extra cells
and duplicate headers in selected designed cases. This is not a claim
those projects are defective in all use modes.

[Full case matrix and error classifications](competitive_results.json).
[32/32 whole-result equivalence against 0.4](competitive_equivalence_results.json):
the optimized ordinary results (including report fields) are byte-identical.

## Speed and peak process RSS

Five warm iterations after one verified warm-up; separate process per
tool/size; parsing and comparison included, package import/process startup
excluded from timing, but **peak RSS includes imports and fixture generation**.
One changed numeric cell, same inputs and exact accepted/rejected policy.
Rowfox returns detailed findings and totals; strong baselines return a boolean.
All timings are descriptive on a single Linux x86_64 Python 3.12 environment.
No confidence interval or claim of faster performance on every dataset.
No streaming/database/distributed benchmarking.

### 45,000 rows, repeated NOAA-derived values

| Tool | Median time (ms) | Relative speed vs Rowfox | Peak RSS (MiB) |
|---|---:|---:|---:|
| Rowfox 0.5 | 315.8 | 1.00× | 81.5 |
| pandas strict | 643.9 | 2.04× slower | 134.2 |
| DataComPy strict | 1085.9 | 3.44× slower | 188.3 |
| daff strict | 1598.9 | 5.06× slower | 115.6 |
| DuckDB strict | 866.9 | 2.75× slower | 223.2 |
| Rowfox 0.4 | 764.2 | 2.42× slower | 145.6 |

Rowfox 0.5 consumed **44.0% less peak process RSS than Rowfox 0.4** on
this workload. Repeated numeric strings benefit from the bounded cache.

### 45,000 rows, high-cardinality numeric values (synthetic numeric replacements)

| Tool | Median time (ms) | Relative speed vs Rowfox | Peak RSS (MiB) |
|---|---:|---:|---:|
| Rowfox 0.5 | 534.9 | 1.00× | 98.1 |
| pandas strict | 634.9 | 1.19× slower | 145.0 |
| DataComPy strict | 1113.8 | 2.08× slower | 195.6 |
| daff strict | 1918.7 | 3.59× slower | 133.0 |
| DuckDB strict | 877.4 | 1.64× slower | 237.2 |
| Rowfox 0.4 | 817.3 | 1.53× slower | 154.8 |

A much narrower advantage compared with the high-repetition workload. This
second profile is included specifically to avoid overstating the cache win.
The benchmark neither measures developer setup/maintenance time nor certifies
actual external usage. [Human pilot protocol](PILOT.md).

[All samples (including 5k and 20k)](competitive_speed_repeated.json) ·
[High-cardinality samples](competitive_speed_unique.json).

## Schema and source fidelity are complementary

Executed Pandera 0.37.1 and Frictionless 5.21.0 on nine NOAA mutations.
Both correctly accepted two clean controls and rejected four malformed/invalid
cases. Both also marked three *schema-valid but source-wrong* candidates
valid: equal-total redistribution, altered valid category, and omitted row.
Rowfox correctly blocked those three using the prior source. This is a
difference in scope, **not a defect in schema validators**. Both can be
combined with source-based, custom constraints.
[Actual schema outcomes](schema_scope_results.json).

## Reproduce

Use your own isolated virtual environment. Competitor dependencies are optional
and do not become Rowfox runtime dependencies.

```sh
python -m pip install -r lab/requirements-competitive.txt
python -m lab.competitive accuracy > observed.json
python -m lab.competitive_speed > speed-repeated.json
python -m lab.competitive_speed --profile unique --rows 45000 > speed-unique.json
python -m lab.schema_scope
```

To include the pre-optimization engine, provide a checkout of the precise
private baseline commit `a2d17aef38db614682bcf2b7e0908c682285b04a` (0.4.0)
to the optional `--baseline PATH` flag. Versions and raw sample arrays are
saved. The performance file for the repeated workload predates the explicit
profile flag; it is the default repeated-values profile, not a distinct dataset.
