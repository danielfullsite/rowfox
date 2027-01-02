# Experimental isolated native CSV report

Not merged or a published performance claim. The prototype uses a separate optional extension and exact byte comparisons over fully UTF-8-validated CSV/TSV fields. Quoted commas, embedded newlines and doubled quotes are handled; unsupported inputs fall back to the same portable reader. No changes to numeric tolerance, redaction, composite keys, column changes, report caps or hashes.

Local controlled results: all 72 CSV A/B cases matched the full reference report. Median 5.74x vs the prior engine across those cases (2.64x minimum); 60 regular cases median 5.38x. The earlier local A/B preceded the final guard ensuring that portable mode skips the CSV extension. The final guard is present in the larger holdout and unit tests. A 72-case JSON comparison using the same existing native binary and final Python source matched the reports, but had 10 timing ratios below 0.95 (worst 0.887); median 1.006. These variations are not yet resolved. DO NOT promote or claim a zero-regression release. The separate JSON escape experiment also failed its pinned-affinity regression check: 13 of 60 ordinary JSON cases below 0.95.

## Final candidate: larger full-report holdout

Linux, 1 relational thread, 3 rotating measured trials, pinned public input snapshots, 12 CSV and 12 JSON cases. In the CSV arm, DuckDB 6.26x median (11/12 >=3x), Polars 3.03x (6/12 >=3x), pandas 11.13x (12/12 >=3x); no CSV losses in this run. JSON losses remain (DuckDB 5, Polars 6, pandas 3, orjson 5), all retained in raw results. pandas uses typed CSV parsing or standard JSON parsing to DataFrame, native outer merge, validates key uniqueness, then shared exact bounded full-report projection. These are controlled adapters, not general tool rankings.

Run with the verified pinned fixtures, Python 3.12, orjson==3.10.18 duckdb==1.3.2 polars==1.31.0 pandas==2.2.3, native extension built. From repository root:
```sh
POLARS_MAX_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m lab.rowfox_benchmark_holdout_v3 --fixtures /path/to/verified-fixtures --output result.json
```
All 24 applicable competitor/Rowfox report results agreed with the generated oracle. The raw files contain every trial; this is a local run, not independent reproduction. The A/B archive harnesses expect the original sibling checkouts and fixture directory as recorded there. Independent maintainers are welcome to reproduce using their own hardware, preserve raw times and report mismatches/losses rather than only wins. Provide SHA, platform, versions, CPU/thread settings and report digests. No star or adoption requests.

The old and conditionalized `_scan.cpp` were also rebuilt using identical g++ flags; the executable `.text` section SHA256 was identical (`0755d8d4af59d5a40e3fd6c6a7746903b2d059e350f709cf33bf54b893175374`). The overall shared-object hashes differ. This supports isolating the old native code, but is not enough to declare timing equivalence.
