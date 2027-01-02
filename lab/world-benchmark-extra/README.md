# Additional competitor comparisons

All eight original candidates have now been exercised locally. This folder extends the existing controlled orjson, DuckDB, Polars and pandas full-report adapters. No universal speed claim: each benchmark is scoped to equivalent work.

| Adapter | Cases with exact comparable result | Valid timing cases | Median speed ratio | >=3x | Rowfox losses |
|---|---:|---:|---:|---:|---:|
| DataComPy | 120/120 | 108 | 7.57x | 99 | 0 |
| DeepDiff | 120/120 | 108 | 33.81x | 108 | 0 |
| csv-reconcile | 72/72 | 66 | 2.06x | 0 | 0 |
| Great Expectations | 18/18 key verdicts | 18 key checks | 18.63x | 18 | 0 |

For DataComPy and DeepDiff, the fixed 120-case v0.1 input grid (flat string CSV/JSON, unique key, same header) was used, including 12 duplicate-key invalid controls. DataComPy runs Compare at zero tolerance with case and spaces preserved, then projects the actual membership and column mismatch flags. DeepDiff compares keyed dictionaries with tree paths and private-variable filtering disabled; its actual membership/change paths feed the same capped report. The first adapter test used DeepDiff's default private-variable filtering, which omitted the generated key starting with two underscores. This was an adapter configuration error, not a competitor defect; the aborted screen is retained as a log. Final runs compare all keys. csv-reconcile uses its public MIT implementation from the reviewed GitHub blob 474a09fcdbd6a20c7442085a81f2d2395ed1ca99 in Quasarier/csv-reconcile, scripts/reconcile.py; no source changes. Its complete report is projected to the common capped report, including separate input hashing. No third-party source redistributed. Great Expectations validates the intersection of key constraints (unique/nonblank) only; it is NOT a full reconciliation/report comparison and must not be included in a full-report ranking.

Rowfox uses the existing baseline engine, not the unmerged native CSV/escape prototypes. All measurements are local, not independent reproduction. Ratios use median competitor/Rowfox case times then the median over applicable valid scenarios. No claims about unrestricted schemas or alternative implementations. The competitor versions and raw samples are recorded in the result files. Timings were collected in a shared local environment; not a controlled bare-metal publication. Every result is included.

From the repository root, build Rowfox and provide the verified snapshots described in the v0.2 benchmark docs. Use separate environments for the conflicting dependency versions:

```sh
python -m pip install datacompy==0.17.0 deepdiff==8.5.0 numpy==2.2.6 pandas==2.2.3 polars==1.31.0
python -m lab.rowfox_benchmark_extra --fixtures /path/to/fixtures --output results.json
# In a separate environment:
python -m pip install great-expectations==1.5.5 pandas==2.1.4 numpy==1.26.4
GX_ANALYTICS_ENABLED=false python -m lab.rowfox_benchmark_ge --fixtures /path/to/fixtures --output ge.json
# Obtain the reviewed public competitor script locally and verify its blob:
python -m lab.rowfox_benchmark_csv_reconcile --fixtures /path/to/fixtures --competitor /path/to/reconcile.py --output csv-reconcile.json
```

Independent reproductions welcome as an issue in Rowfox's own repository, with the exact commit, dependency versions, hardware, input hashes, all raw timings and discrepancies. Do not request stars or count a self-run as a third-party reproduction.
