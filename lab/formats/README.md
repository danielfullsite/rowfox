# Same prices, two formats

Two revisions of the [WTI price series](../history/files.json) contain 10,314 and 10,318 records. We converted the CSVs to arrays of JSON objects and single-sheet XLSX files with text cells. These are generated representations of historical data. No formulas, nested objects, styles or typed dates are measured.

## Native checkout · 12 runs per method

| Read both files, hash, index and compare | JSON median (ms) | XLSX median (ms) |
| --- | ---: | ---: |
| Rowfox native checkout | **11.515** | **40.243** |
| Python json | 15.888 | — |
| orjson | 13.258 | — |
| pandas (openpyxl for Excel) | 78.790 | 897.191 |
| python-calamine | — | 87.774 |

[All 84 measured timings](native.json) · [Control outcomes](native-controls.json) · [Exact code](https://github.com/danielfullsite/rowfox/tree/2499ba071bb3855dda1d430bce8b62e4208c10de)

On this pair the native checkout recorded the lowest median in both formats. One warmup per method, then 12 samples in rotating order on Linux with CPython 3.12. The JSON margin is small. These numbers include keyed reconciliation and hashing, exclude process startup and measure warm filesystem caches. They do not rank general-purpose parsers. The adapters compute counts and hashes, while Rowfox also builds a diagnostic report.

The fast readers cover flat JSON strings in consistent key order and dense worksheets with simple inline text. Escapes, numeric JSON, formulas, styled cells, sparse workbooks and other unsupported layouts go through the full readers. The workbook still goes through openpyxl for metadata and sheet selection. This code is newer than the PyPI 0.7.6 binaries.

To reproduce, use a fresh Python 3.12 environment with a C++17 compiler at the pinned checkout.

```sh
python -m pip install setuptools pandas==3.1.2 openpyxl==3.1.5 python-calamine==0.12.0 orjson==3.13.0
python setup.py build_ext --inplace
python -c "from rowfox._scan import text_table"
python -m lab.formats.run
python -m lab.formats.controls
```

### Two values in one Excel cell

A synthetic worksheet contains two cells addressed B2. The first says 99 and the second says 10, the expected price. Both the Calamine and pandas adapters reported equal. The checkout rejects the ambiguous coordinate before a value can be overwritten. The [generator](controls.py) also checks two duplicate JSON field cases, a second worksheet, formulas, errors, key uniqueness and row order. Other tools can be configured with additional validation.

## Earlier 0.7.6 run

| Read both files, hash, index and compare | JSON median (ms) | XLSX median (ms) |
| --- | ---: | ---: |
| Rowfox 0.7.6 | 49.646 | 952.539 |
| Python json | 18.101 | — |
| orjson | **15.550** | — |
| pandas (openpyxl for Excel) | 100.719 | 736.512 |
| python-calamine | — | **76.453** |

Every method returned the same file digests and four added dates. A separate untimed control swapped two prices without changing the total. Every method reported two changed dates.

The adapters return counts and hashes. Rowfox also builds a detailed report and runs its input checks. This measures the cost of these implementations for one task, including I/O with warm caches. One warmup, rotated order, four JSON samples and three XLSX samples per method on one Linux host, Python 3.12. [All samples and versions](results.json).

For the original run, use [the earlier checkout](https://github.com/danielfullsite/rowfox/tree/acf0542c70853bcb0283f779b16d81a8a8c8ff8f) in a fresh environment and run

```sh
python -m pip install pandas==3.1.2 openpyxl==3.1.5 python-calamine==0.12.0 orjson==3.13.0
python -m lab.formats.run
```

The script downloads the pinned public CSVs, checks SHA-256 and writes format-results.json. For offline use set ROWFOX_CSV_DIR to a directory with oil-prices0.csv and oil-prices1.csv. Keep Python assertions enabled.

## What counts as equal?

Run `python -m lab.formats.controls` to write [the control results](controls.json). These test the exact adapters above. They do not measure what the other libraries could do with additional validation.

| Input | Rowfox | Other adapters tested for that format |
| --- | --- | --- |
| Reordered rows | Equal | Equal |
| One price changed | Different | Different |
| Duplicate date | Rejected | Rejected |
| JSON with two Price fields, 99 followed by the expected 10 | Rejected | Equal |
| Same collision with a Unicode escape in the first name | Rejected | Equal |
| XLSX with an extra sheet and no selection | Rejected | Equal |
| XLSX with a formula or error in a price cell | Rejected | Different |

The JSON readers in these adapters keep the last value. The other workbook adapters select the first sheet. Both behaviors can be useful when intended. Rowfox requires an unambiguous input or an explicit worksheet selection.

## Earlier Python reader changes after 0.7.6

The checkout reuses decoded JSON dictionaries and checks worksheet coordinates without building an extra XML tree. For a separate paired run we alternated execution order, warmed up once, and measured six times per version on the same generated files. Both readers produced identical full reports. Median time went from 45.172 to 30.201 ms for JSON and from 1,185.055 to 1,096.964 ms for XLSX. Excel samples overlap substantially. Compare only within this run. [Raw samples](paired.json).

Reproduce at [the Python-only optimization commit](https://github.com/danielfullsite/rowfox/tree/a93b51c20be3820ea81e7184cc55e0c1ee1233d5) with the dependencies above and the published source commit available locally.

```sh
work=$(mktemp -d)
git show 6676785f0e5f9852c7bf658381f41c45fbc15f59:rowfox/core.py > "$work/oldcore.py"
PYTHONPATH="$work" python -m lab.formats.paired
```
