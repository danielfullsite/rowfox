# Benchmark evidence

[Interactive performance explorer](https://danielfullsite.github.io/rowfox/performance.html) — inspect medians, individual timing samples, accuracy, memory and separate experimental package measurements.

Rowfox is a deterministic verification tool for AI-generated files, not a general-purpose query engine. A benchmark is meaningful only if inputs and work are comparable.

## The Rowfox Benchmark — v0.2

[120 fixed scenarios with orjson, DuckDB and Polars, raw samples and losses](lab/world-benchmark-v2/). Includes native relational full joins with bounded exact report projection, independent controlled oracle parity, pinned versions, two local runs and a separate adapter parity workflow. These are controlled source-build adapter results, not a universal 3× claim.

## The Rowfox Benchmark — v0.1

[120 fixed scenarios, exact report parity, and all raw samples](lab/world-benchmark/): pinned public snapshots with controlled mutations, ordered and shuffled CSV/JSON, two repeats. This is an in-house source-build benchmark, distinct from the release-wheel comparisons below. It publishes losses and does not claim universal 3× or independent certification.

## Published release: 0.7.8

![All 14 published release comparisons, including cases below three times the measured nearest adapter](assets/brand/launch/release-benchmarks.png)

The published Linux x86-64 wheel had the lowest median in 14 of 14 distinct scenarios on one CPython 3.12 host; seven exceeded 3× against the nearest measured adapter. These are in-house measurements of full-file reconciliation, not independent certification, general parser rankings, or a promise of future speed.

| Evidence | Method and raw samples |
| --- | --- |
| Six historical CSV file pairs | [Method and pinned datasets](lab/history/) · [Wheel samples](lab/history/v0.7.8-wheel.json) |
| Three Excel pairs, three JSON pairs and two JSON stress tests | [Method](lab/formats/) · [Wheel samples](lab/formats/v0.7.8-wheel.json) |
| Accuracy and fail-closed controls | [32 designed cases and exact-status results](lab/COMPETITIVE.md) |
| Direct Andon comparison | [Same declared tasks and limitations](lab/ANDON.md) |
| Real converter defects | [Microsoft MarkItDown issue reproductions](lab/MARKITDOWN.md) |
| Raw vs strict comparator policy | [Competitor scope](docs/competition.md) |
| Dense JSON, counts vs complete reports (source experiments) | [22-case density sweep](lab/formats/2027-01-01-dense-json.md) |
| Memory-bounded 100M-row prototype (not released) | [Production-scale lab](lab/production-scale/) |

## What is not yet 3×

The following seven release-wheel scenarios remain below 3× against the nearest adapter in their measured runs.

| Scenario | Nearest adapter | Other median / Rowfox median |
| --- | --- | ---: |
| S&P companies CSV | csv-diff | 1.21× |
| S&P companies JSON, all names edited | orjson | 1.52× |
| Earthquakes CSV | Polars | 1.68× |
| Airports CSV | Polars | 1.73× |
| S&P companies JSON, shuffled | orjson | 1.93× |
| S&P companies JSON, historical | orjson | 2.05× |
| WTI CSV | Polars | 2.97× |

The separate repeated historical JSON control is not an additional distinct scenario. Source builds and newer experiments may have different timings. Do not combine measurements from different builds or imply that the above ratios rank raw decoding engines. The published Excel runs use generated single-sheet text workbooks; they do not establish performance on all formula-heavy, typed or multi-sheet workbooks.

## Experimental results are not release claims

The dense-JSON source experiment includes cases where a count-only orjson adapter is faster than Rowfox's full-report path. It also records rejected optimizations and remaining parser work. The separate 100M-row lab is an isolated fixed-schema ASCII C++ prototype: one synthetic 100M-row-per-file run used 4 GB combined input and 4 GB of temporary partition data, with 50.8 seconds elapsed and 38.4 MiB process RSS. It was not a controlled cold-disk run, is not the shipped engine, and has no DuckDB/Polars comparison. See the lab for scope and resource guardrails.

## Reproduction checklist

1. Select the exact release wheel or identify the source commit and compiler flags; do not silently mix them.
2. Use the pinned public inputs and verify their hashes. Keep data preparation outside the timed region where the original harness does.
3. Match declared reconciliation work: reading both inputs, validation, hashing, key indexing, comparison, and the stated result scope. Label counts-only versus full finding/report workloads separately.
4. Record platform, Python and package versions, timing repetitions, cache conditions, raw samples and correctness outcomes. Use the published harness instructions linked above.
5. Include ties, slow cases and failures. A speedup does not justify a semantic difference; preserve exact findings and fingerprints where the comparison promises them.

An independent reproduction is especially valuable. [Report a reproducible discrepancy or result](https://github.com/danielfullsite/rowfox/issues/new) with versions, public/synthetic inputs and commands. Do not include customer data.
