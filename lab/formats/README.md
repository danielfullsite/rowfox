# Same prices, two formats

Two revisions of the [WTI price series](../history/files.json) contain 10,314 and 10,318 records. We converted the CSVs to arrays of JSON objects and single-sheet XLSX files with text cells. These are generated representations of historical data. No formulas, nested objects, styles or typed dates are measured.

| Read both files, hash, index and compare | JSON median (ms) | XLSX median (ms) |
| --- | ---: | ---: |
| Rowfox 0.7.6 | 49.646 | 952.539 |
| Python json | 18.101 | — |
| orjson | **15.550** | — |
| pandas (openpyxl for Excel) | 100.719 | 736.512 |
| python-calamine | — | **76.453** |

Every method returned the same file digests and four added dates. A separate untimed control swapped two prices without changing the total. Every method reported two changed dates.

The adapters return counts and hashes. Rowfox also builds a detailed report and runs its input checks. This measures the cost of these implementations for one task, including I/O with warm caches. One warmup, rotated order, four JSON samples and three XLSX samples per method on one Linux host, Python 3.12. [All samples and versions](results.json).

From the matching Rowfox checkout in a fresh environment, run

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

## Reader changes after 0.7.6

The checkout reuses decoded JSON dictionaries and checks worksheet coordinates without building an extra XML tree. For a separate paired run we alternated execution order, warmed up once, and measured six times per version on the same generated files. Both readers produced identical full reports. Median time went from 45.172 to 30.201 ms for JSON and from 1,185.055 to 1,096.964 ms for XLSX. Excel samples overlap substantially. Compare only within this run. [Raw samples](paired.json).

Reproduce from the repository root with the dependencies above and the published source commit available locally.

```sh
work=$(mktemp -d)
git show 6676785f0e5f9852c7bf658381f41c45fbc15f59:rowfox/core.py > "$work/oldcore.py"
PYTHONPATH="$work" python -m lab.formats.paired
```
