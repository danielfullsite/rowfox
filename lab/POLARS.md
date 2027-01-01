# Rowfox 0.7.4 vs Polars and DataComPy

**One changed cell in two files, each containing 2 million rows.** All five
implementations returned FAIL with one changed row, the same input digests,
and the same matched/missing/added counts.

| Rows per file | Rowfox native | DuckDB (4 threads) | Polars DECIMAL(38,12) | Polars exact strings | DataComPy + Polars |
|---:|---:|---:|---:|---:|---:|
| 500,000 | 0.272 s | 0.626 s | 0.647 s | 0.889 s | 1.063 s |
| 2,000,000 | 1.708 s | 2.034 s | 3.584 s | 4.636 s | 5.134 s |

At 2M rows, the native Rowfox build was **3.01x as fast** as the configured DataComPy adapter,
**2.10x** the narrower native Polars decimal route, **2.71x** the full-range Polars normalized-string route,
and **1.19x** the four-thread DuckDB baseline on this host.
Results are not a claim about arbitrary Polars/DataComPy/SQL workloads.

## What was actually compared

- Rowfox, built from its published PyPI 0.7.4 source
  (SHA-256 recorded in the raw results), with the optional native extension.
- Polars 2.2.0, DataComPy 1.3.0 and DuckDB 2.0.1; Python 3.12.16, one Linux x86_64 host; four threads configured for Polars and DuckDB.
- Same fixed seed (721), repeated 1,461 NOAA-derived weather observations,
  generated unique IDs and one injected numerical change. This is real
  source data with synthetic faults, not a production error-rate study.
- One warm-up and three measured runs per method, rotated order. All methods
  include loading both CSVs, key and declared-decimal validation, exact
  keyed row counts, and SHA-256 of both files.
- The two Polars routes are independently implemented adapters, not a
  built-in Polars verification product. DataComPy uses its actual
  PolarsCompare API with the same full-range string preflight.
- The full-range string route preserves up to 60 integer and 30 fractional
  digits. The faster DECIMAL(38,12) routes deliberately reject values outside
  the narrower validated domain. This timed fixture fits that domain.
- In the separate 32-case correctness set, all three (Rowfox, the strict
  Polars adapter, and the strict DataComPy adapter) matched 32/32 expected
  decisions. There is no correctness advantage claimed for that test.
  The independent stdlib parser performs strict preflight for the configured
  adapters on malformed controls; the native Polars CSV timing uses a valid
  rectangular ASCII dataset and is not a general malformed-CSV benchmark.

## Reproduce

Use a fresh environment and the published package source. Copy the lab
folder into a separate temporary working directory to avoid importing a
checkout instead of the installed wheel. A compiler is needed when forcing
the source build.

```sh
python -m venv /tmp/rowfox-duel
/tmp/rowfox-duel/bin/pip install --no-binary rowfox rowfox==0.7.4 \
  datacompy==1.3.0 polars==2.2.0 duckdb==2.0.1
mkdir -p /tmp/rowfox-lab
cp -R lab /tmp/rowfox-lab/
cd /tmp/rowfox-lab
POLARS_MAX_THREADS=4 DUCKDB_THREADS=4 /tmp/rowfox-duel/bin/python -m lab.polars_duel 500000 2000000
```

[Raw timings and expected decisions](polars-duel-results.json) ·
[Benchmark harness](polars_duel.py) · [Data provenance](data/README.md).

See [DataComPy](https://github.com/capitalone/datacompy),
[Polars](https://github.com/pola-rs/polars) and [DuckDB](https://github.com/duckdb/duckdb)
for their distinct intended scopes.
