# Larger holdout: 24 additional full-report scenarios

This extends the fixed 120-case v0.2 matrix; it does not replace any unfavorable result. Two larger inputs: all 9,349 VIX rows and a deterministic 20,000-airport sample from the same pinned public snapshots. Cross CSV/JSON, ordered/shuffled, identical/all rows edited/mixed. The case grid and seed were fixed locally before measurement, not formally publicly preregistered.

All applicable adapters matched the independent expected report in both local runs (orjson 12/12, DuckDB and Polars 24/24 each, Rowfox 24/24). Same restricted flat string schema and bounded full report as [v0.2](README.md), one relational thread, one warmup, three rotated measurements. No third-party execution or general-purpose query performance claim.

| Adapter | Median ratio run 1 / 2 | ≥3× run 1 / 2 | Rowfox losses run 1 / 2 |
|---|---:|---:|---:|
| orjson + Python report | 5.28× / 3.45× | 6 / 6 of 12 | 4 / 5 |
| DuckDB full join + projection | 1.07× / 0.81× | 6 / 6 of 24 | 11 / 13 |
| Polars full join + projection | 0.72× / 0.62× | 5 / 6 of 24 | 17 / 14 |

Ratios are comparator median time / Rowfox median time, median across applicable cases. A ratio below one is a Rowfox loss. Raw timings and all cases: [exploration](holdout-run-1.json), [confirmation](holdout-run-2.json). Run 1 used the [original local runner](holdout-exploration.py); run 2 uses the parameterized runner. Pin the input snapshots as in v0.2, build the native extension and install the same dependency versions. From repository root:

```sh
POLARS_MAX_THREADS=1 python -m lab.rowfox_benchmark_holdout --fixtures /path/to/verified-fixtures --output holdout.json
```

The larger airport JSON exposes a whole-input fallback for uncommon escaped values. A local diagnostic on the 20k fixture found 20 cells with quote/backslash/control characters; native pair and packed-report routes returned no result. A modified copy with escapes removed was used solely to diagnose the fallback, never for competitor timings. A first experimental exact escape parser passed 88 control checks and 72 paired cases, with 9.24–14.57× improvement over baseline on the six large-airport JSON cases, but 15 of 60 ordinary JSON cases were below 0.95× (worst 0.79×). It is **not promoted**; the benchmark does not change the runtime engine. A separate fallback-only approach needs validation.
