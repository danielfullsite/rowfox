# Rowfox 0.7.5: the indexed composite and simple-quoted gate

## Why this matters

Before 0.7.5, composite keys and disordered simple-quoted UTF-8 CSVs
fell back to Python. The portable parser intentionally rejects inputs
above eight million cells per file. This means a 2M-row export (six or
eight columns) can be refused even when its CSV is valid.

0.7.5 introduces a native exact tuple index for one to eight ASCII key
components, including unquoted and simple-quoted fields, and UTF-8 value
fields. The engine validates all rows; hashes are only used to locate
candidate keys, never to decide equality. Probe saturation falls back to
a deterministic sort comparing original components.

## Two experiments, the same NOAA-derived source

The fixture repeats the 1,461 published NOAA weather observations,
generates unique stable key combinations, shuffles the candidate with
seed 721, and changes one numeric cell. Each method includes loading both
files, key/decimal preflight, comparison counts and SHA-256 of both
inputs. Every timed method found exactly one changed row with identical
counts and digests. One warm-up followed by three rotated measured runs
on one Linux x86-64 host; Polars 2.2.0, DataComPy 1.3.0, DuckDB 2.0.1,
Python 3.12.16; Polars and DuckDB configured for four threads.

### Composite keys, repeated individual values (8 columns)

| Rows per file | Rowfox native | 0.7.4 portable | DuckDB 4 threads | Polars DECIMAL(38,12) | DataComPy + Polars |
|---:|---:|---:|---:|---:|---:|
| 500,000 | 0.302 s | 7.798 s | 1.203 s | 1.023 s | 1.572 s |
| 2,000,000 | 1.966 s | INVALID (8M cell cap) | 3.560 s | 3.950 s | 7.311 s |

500K composite rows: the initial native candidate was
**25.8× as fast**
as the unchanged portable 0.7.4 path. The final 0.7.5 scanner (after
the Unicode/quote extension) rechecked the exact same 2M fixture digests
in 1.718 s median of three further runs.
The final recheck was separate, not a replacement race against competitors.

### Disordered simple-quoted CSVs with UTF-8 values (6 columns)

| Rows per file | Rowfox native | 0.7.4 portable | DuckDB 4 threads | Polars DECIMAL(38,12) | DataComPy + Polars |
|---:|---:|---:|---:|---:|---:|
| 250,000 | 0.306 s | 3.963 s | 0.824 s | 0.756 s | 0.792 s |
| 2,000,000 | 2.424 s | INVALID (8M cell cap) | 3.108 s | 7.820 s | 8.208 s |

On the 2M quoted file comparison, native Rowfox was
**3.39× as fast**
as the configured DataComPy + Polars adapter, and
**3.23×**
as fast as the configured Polars decimal route. The portable baseline
correctly refuses the input; no infinite speedup is claimed.

## Validation and boundaries

- Local source suite: 149 tests passed, zero failures (native extension and
  optional XLSX/MCP adapters enabled).
- 1,000 new composite differential controls and 500 new indexed-UTF-8
  controls agree with the portable oracle for supported small cases.
- A local same-bucket stress test generated 150 distinct composite tuples
  with the runtime C++ hash. The bounded index/sort fallback preserved
  PASS, one-cell FAIL, and duplicate-key INVALID.
- A native 0.7.5 wheel installed in a clean env reported the C++ engine
  and detected both changes in a synthetic reordered composite + UTF-8
  file; the portable wheel and sdist also passed package metadata checks.
- Direct configured Polars and DataComPy adapters retain exact strings
  and validate key uniqueness. The faster DuckDB/Polars DECIMAL(38,12)
  routes reject larger precision on the timed fixture's numeric domain.
- These are scoped CSV/TSV gate benchmarks, not general SQL/DataFrame
  engine rankings. Complex CSV syntax (escaped quotes, embedded newlines)
  and Unicode headers/keys still fall back to Python. No production error
  rate, absolute universal speed, or native support for every format is
  claimed. Native composite input is bounded by file, row and key-part
  limits and needs sufficient RAM.

## Reproduce

```sh
python -m pip install datacompy==1.3.0 polars==2.2.0 duckdb==2.0.1 'setuptools>=77'
python setup.py build_ext --inplace
python -m unittest discover -s tests -v
POLARS_MAX_THREADS=4 DUCKDB_THREADS=4 python -m lab.composite_duel 500000 2000000
POLARS_MAX_THREADS=4 DUCKDB_THREADS=4 python -m lab.indexed_text_duel 250000 2000000
```

[Composite controls and raw timing](composite-duel-results.json) ·
[Indexed-text controls and raw timing](indexed-text-duel-results.json) ·
[Final native recheck](final-native-recheck.json) ·
[Data provenance](data/README.md).
