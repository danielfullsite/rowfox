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
