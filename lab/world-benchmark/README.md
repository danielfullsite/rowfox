# The Rowfox Benchmark — v0.1

**An open, reproducible benchmark for AI data verification.** Goal: 100+ scenarios, 3× on comparable workloads, exact report parity and a separately qualified 100M-row engine. This is a first controlled matrix, not an independent certification or a claim that Rowfox beats every tool.

## Measured, including losses

Two local Linux x86-64 runs on the same Intel Xeon Platinum 8573C host, Python 3.12.16, native build from the verified source files at `763f2fccaf191060826c5048ed172d51379e225a`. pandas 2.2.3. One warmup followed by 3 and 7 measured trials respectively, rotating methods within each case; OS cache uncontrolled. All samples are available below. p95 with so few trials is descriptive, not a stable tail estimate.

| Measure | Run 1 | Run 2 |
|---|---:|---:|
| Default vs independent oracle (valid reports + INVALID duplicate-key cases) | 120/120 | 120/120 |
| Portable vs independent oracle | 120/120 | 120/120 |
| Valid full reports, pandas adapter parity | 108/108 | 108/108 |
| Median of per-case pandas-adapter / Rowfox median ratios | 4.40× | 4.29× |
| Valid cases ≥3× vs pandas adapter | 78/108 | 86/108 |
| Valid full reports, stdlib adapter parity | 108/108 | 108/108 |
| Median of per-case stdlib-adapter / Rowfox median ratios | 1.59× | 1.54× |
| Cases ≥3× vs stdlib adapter | 34/108 | 35/108 |
| Cases slower than stdlib adapter | 19/108 | 18/108 |
| Cases slower than portable path | 40/108 | 43/108 |

These comparisons are **adapter pipelines**, not general performance rankings of pandas or Python. In particular CSV uses the same regular comparison path in both Rowfox modes; differences can be noise. Never remove a case because it loses. No result here establishes 3× against orjson, Polars, DuckDB, csv-reconcile, DataComPy, DeepDiff or Great Expectations; these are pending comparable scope and available dependencies. orjson's count-only and full-report comparisons remain distinct in the [existing JSON lab](../formats/). No new memory or cold-cache measurement in v0.1. No claim of external adoption.

Raw observations (each file includes protocol, binary/source SHA-256, versions, all samples, verdicts, input digests and oracle report digest):
- Run 1 (3 trials): [S&P companies](run-1-s-and-p-500-companies.json), [VIX](run-1-finance-vix.json), [airports](run-1-airport-codes.json).
- Run 2 (7 trials): [S&P companies](run-2-s-and-p-500-companies.json), [VIX](run-2-finance-vix.json), [airports](run-2-airport-codes.json).

## Fixed matrix

3 pinned public snapshots × 2 formats (CSV/JSON) × 2 orders (sorted by key, seeded shuffled) × 10 scenarios = 120 named scenarios. For runtime bounds, select up to 1,024 rows per dataset using a fixed seed; S&P contains all 503 rows. Mutations are controlled, synthetic changes to real public data, not actual AI incidents. Scenarios include identity, 1/10/50/100% of rows edited, dense equal-length edits (nonempty fields), missing rows, added rows, mixed membership + cell changes, duplicate keys. 108 valid-input comparisons and 12 invalid duplicate-key controls. The 5,000 finding limit and total truncation semantics are preserved. The oracle uses generated rows, independent exact keyed comparison, full report object and input SHA-256. Both Rowfox modes are validated on all cases and the adapters only on valid controlled inputs. Exceptions and mismatches remain visible, excluded from speedups. An adapter can lose validation or support outside this domain; results do not imply general equivalence.

## Reproduce

From the repository root with a native build, or without one for portable-only results:

1. Obtain `s-and-p-500-companies0.csv`, `finance-vix0.csv`, and `airport-codes0.csv` using the immutable URLs from [the existing fixture manifest](../history/files.json); store them under a local directory. The runner refuses a digest mismatch. No network calls are made by the runner.
2. Build Rowfox with `python setup.py build_ext --inplace` and verify that `python -c "from rowfox import _scan; assert _scan"` succeeds (optional for portable-only). Install optional pandas or orjson separately if desired; the runner does not install dependencies.
3. Execute:

```sh
python -m unittest discover -s tests -p test_world_benchmark.py -v
python -m lab.rowfox_benchmark --fixtures /path/to/fixtures --trials 7 --output results.json
```

The measured operation includes reading the files, parsing, key checks, hashes and generation of the full bounded report object, not JSON serialization. The adapters implement the same report for valid flat-string data, not all of Rowfox's validation. Native-enabled does not imply every file took the native fast path. Run with fixed versions and resource conditions, repeat on dedicated hosts and publish all raw outputs. Results from different CPUs, operating systems or cache modes should not be pooled.

## Next gates

- Add independently reviewed adapter implementations, separated by capability: parsing-only, count-only, identical bounded full report, validation. Add memory profiling in isolated child processes and Linux/macOS/Windows repeats; do not confuse process RSS with total memory.
- Extend beyond sampled snapshots into full historical revisions, decimal/composite keys, invalid/ambiguous inputs, quoted multiline and Unicode, workbook integrity, scale sweeps, and adversarial order distributions.
- [100M production-scale lab](../production-scale/): experimental fixed-width CSV with guardrails, not released; file descriptor fanout, uniform shuffle, general CSV support and resource acceptance remain gates. Large prototype results are not part of these 120 scenarios.
- Require exact report parity and protect ordered performance before merging any optimization. Retain all rejected candidate results; never promote a selective speedup.
