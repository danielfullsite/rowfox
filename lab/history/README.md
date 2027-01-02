# Historical CSV comparisons

How long does it take to identify changed records across two genuine revisions of a public dataset? We used twelve unmodified CSVs from six dataset repositories. Updates may be legitimate. This measures change detection, not errors in the upstream projects.

## 0.7.8 Linux wheel

| Pair | Rowfox (ms) | Nearest adapter (ms) | Other / Rowfox |
| --- | ---: | ---: | ---: |
| Airports | 77.860 | Polars · 134.738 | 1.73× |
| Earthquakes | 20.084 | Polars · 33.699 | 1.68× |
| VIX | 4.865 | Polars · 15.988 | 3.29× |
| WTI oil | 3.837 | Polars · 11.396 | 2.97× |
| S&P history | 2.803 | Polars · 16.921 | 6.04× |
| S&P companies | 2.656 | csv-diff · 3.201 | 1.21× |

[All samples and versions](v0.7.8-wheel.json) · [Pinned snapshots](files.json) · [Method](#method)

We used the published CPython 3.12 Linux x86-64 wheel. Install `rowfox==0.7.8` instead of compiling the checkout in the instructions below and run the harness from the temporary directory without setting PYTHONPATH. The older checkout measurements follow.

## Previous checkout

![Rowfox versus the next fastest adapter, by dataset](results.svg)

## Median milliseconds per file pair

| Dataset | Rowfox | Polars | DuckDB | pandas | DataComPy | csv-diff |
|---|---:|---:|---:|---:|---:|---:|
| Airports | 99.863 | 141.482 | 238.849 | 649.255 | 233.364 | 1059.066 |
| Earthquakes | 20.756 | 30.389 | 67.713 | 96.714 | 42.146 | 124.263 |
| VIX | 5.573 | 14.521 | 35.148 | 28.987 | 25.641 | 32.246 |
| WTI oil | 3.209 | 13.067 | 25.524 | 18.767 | 23.160 | 18.845 |
| S&amp;P 500 history | 2.746 | 12.242 | 28.075 | 21.860 | 21.524 | 78.571 |
| S&amp;P constituents | 1.190 | 8.238 | 13.479 | 9.601 | 16.940 | 4.124 |

[All samples for the native checkout](checkout.json) · [Initial 0.7.4 wheel run](released.json) · [Immutable source URLs and file hashes](files.json) · [Harness](run.py)

The first run with the published 0.7.4 wheel won three of six pairs. Its Python fallback took 1373.502 ms on airports. This checkout, based on 0.7.5 with an additional native text path, took 99.863 ms there. These are separate runs, not an isolated measurement of a single code change. The installed wheel and GitHub Action do not include the new path.

## What actually changed

| Project | Older rows | Newer rows | Removed | Added | Changed |
|---|---:|---:|---:|---:|---:|
| [airport-codes](https://github.com/datasets/airport-codes) | 86638 | 86669 | 0 | 31 | 23 |
| [earthquakes](https://github.com/datasets/earthquakes) | 15158 | 15158 | 0 | 0 | 2 |
| [finance-vix](https://github.com/datasets/finance-vix) | 9348 | 9349 | 0 | 1 | 0 |
| [oil-prices](https://github.com/datasets/oil-prices) | 10314 | 10318 | 0 | 4 | 0 |
| [s-and-p-500](https://github.com/datasets/s-and-p-500) | 1871 | 1872 | 0 | 1 | 1871 |
| [s-and-p-500-companies](https://github.com/datasets/s-and-p-500-companies) | 503 | 503 | 0 | 0 | 2 |

The S&P history file illustrates the difference between a revision and a defect. Text in 1,871 matched rows changed. The benchmark makes no claim about the correctness of either revision.

## Method

- The older snapshot is suffix 1, the newer suffix 0. No data generation, replication or injected differences. Files are downloaded directly from the pinned upstream revisions. Their respective licenses apply.
- Independent Python CSV parsing first checks identical headers, row widths and unique nonblank first-column keys. It computes expected counts outside timing. Each implementation must agree on missing, new and changed rows and file digests on every run. Values are compared as text. Numeric formatting differences count. All six approaches agreed.
- One warm-up followed by six measurements, rotating start position. Timing includes parsing, comparison and SHA-256 of both files. Imports, connection setup, network and independent validation are excluded. Polars and DuckDB use four threads. pandas aligns by index, Polars joins, DuckDB runs a full outer join, DataComPy uses PolarsCompare and csv-diff builds its detailed diff. These APIs do different amounts of extra work. Only Rowfox also has to enforce its full gate policy in the timed path. No claim about fastest possible implementations or malformed CSV behavior.
- One Linux x86-64 host, Python 3.12.16. Times depend on cache, hardware and runtime load, particularly for small files. The published result is an in-house comparison. See the JSON for individual samples and versions.

## Reproduce from this checkout

Use a fresh Linux environment with Python 3.12 and a C++17 compiler. Run from the repository root. The temporary directory keeps the twelve downloads and results outside the repository.

```sh
ROOT="$PWD"
WORK="$(mktemp -d)"
python3.12 -m venv "$WORK/env"
. "$WORK/env/bin/activate"
python -m pip install setuptools pandas==3.1.2 polars==2.2.0 duckdb==2.0.1 datacompy==1.3.0 csv-diff==1.2
python setup.py build_ext --inplace
cd "$WORK"
PYTHONPATH="$ROOT" python -c 'from rowfox import _scan'
PYTHONPATH="$ROOT" python "$ROOT/lab/history/run.py"
```

For the initial wheel comparison, install `rowfox==0.7.4` in the virtual environment and run the same harness without setting PYTHONPATH. Output is written to `results.json`. Use separate working directories to keep both results.
