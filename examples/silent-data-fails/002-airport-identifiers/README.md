# 002 · When 1E2 is an airport

A filtered export contains 12 airport identifiers such as `1E2` and `1E4`. Eight of ten reader configurations turned every one into a number. All 12 rows survived. A lookup for `1E2` can now miss its record.

This tests a **text preservation requirement**. Inferring numbers and missing values is intentional in many readers. Results apply to these versions, inputs and settings. This is neither a general ranking nor a list of Rowfox users.

## Try the regression offline

With Rowfox 0.7.8 installed, run `python test_identifiers.py`. The test accepts reordered rows and checks that a single injected change from `1E2` to `100.0` is localized. It needs no network or model.

For recurring checks, copy the test into your suite, replace `load()` with your application's importer and keep the independent row key. Compare before indexing or embedding. Keep the negative control. Only require literal text where the data contract calls for it. The example checks values after string serialization, not original bytes, quoting style or type identity.

## Results

Changed values in the two public-data subsets using each reader's default inference. The last column gives the tested option or control for that project.

| Reader | Airport IDs / 12 | Country codes / 403 | Control |
|---|---:|---:|---|
| pandas 3.1.2 | 12 | 303 | dtype=str, keep_default_na=False |
| Polars 2.2.0 | 12 | 0 | infer_schema=False |
| DuckDB 2.0.1 | 12 | 0 | Declare value VARCHAR |
| PyArrow 27.0.0 | 12 | 0 | Set value to string in ConvertOptions |
| Dask 2026.11.0 | 12 | 303 | dtype=str, keep_default_na=False |
| Tablib 3.10.0 | 0 | 0 | Repeat CSV load as a baseline |
| petl 1.8.3 | 0 | 0 | Repeat fromcsv as a baseline |
| csvkit 2.2.0 | 12 | 303 | csvjson -I --blanks |
| SQLMesh 0.237.0 | 12 | 303 | Seed reader with keep_default_na=False for country codes only |
| geoparquet-io 1.8.0 | 12 | 0 | Separate DuckDB 1.5.6 import with value VARCHAR, bypassing convert |

[All 89 results](results.csv) include five synthetic fixtures for ordinary text, leading zeros, embedded line endings, literal null markers and large numbers. The 70 default comparisons produced 44 matches and 26 differences. All 19 controls matched, including four repeated baselines and two DuckDB bypasses. No SQLMesh control for exponent-shaped IDs is claimed. Multiple readers use common underlying parsers.

The [public snapshot](https://github.com/datasets/airport-codes/blob/6d98b626111c246ee52dc5a1213be63a1ef1954b/data/airport-codes.csv) is deliberately filtered. We select every ident matching `[1-9]+E[0-9]+` by full match and assign independent keys before parsing. For countries we keep the first 100 nonempty codes plus the remaining 303 records with Namibia's code `NA`. These are stress cases. The frequencies do not estimate the rate of data loss across the complete file. GeoParquet receives real coordinates for the airport case and constant coordinates for other fixtures. Coordinates are excluded from comparison.

## Reproduce the matrix

Run from this directory with uv and Python 3.12. The download is pinned and the script verifies its SHA-256. The three isolated environments reflect different dependency versions. Each command emits CSV rows in the order shown in results.csv, without the header.

```sh
curl -fL https://raw.githubusercontent.com/datasets/airport-codes/6d98b626111c246ee52dc5a1213be63a1ef1954b/data/airport-codes.csv -o airport-codes.csv
uv run --no-project --python 3.12 --with rowfox==0.7.8 --with pandas==3.1.2 --with polars==2.2.0 --with duckdb==2.0.1 --with pyarrow==27.0.0 --with 'dask[dataframe]==2026.11.0' --with tablib==3.10.0 --with petl==1.8.3 --with csvkit==2.2.0 python reproduce.py airport-codes.csv pandas polars duckdb pyarrow dask tablib petl csvkit
uv run --no-project --python 3.12 --with rowfox==0.7.8 --with sqlmesh==0.237.0 --with pandas==2.3.3 python reproduce.py airport-codes.csv sqlmesh
uv run --no-project --python 3.12 --with rowfox==0.7.8 --with geoparquet-io==1.8.0 --with duckdb==1.5.6 python reproduce.py airport-codes.csv geoparquet-io
```

The matrix runner reports expected default differences as FAIL rows. It exits with an error for changed keys, mismatched row counts, disagreement with the independent Python comparison or a failed control. Use the standalone regression above for a strict CI assertion. The matrix was run locally with Python 3.12.16 using separate uv virtual environments. No external CI was enabled.
