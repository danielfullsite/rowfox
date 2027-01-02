# Historical export comparisons

## Rowfox 0.7.8 from PyPI

The [published Linux wheel](https://pypi.org/project/rowfox/0.7.8/) had the lowest median in eight distinct scenarios. Five exceeded 3× against the fastest other adapter. All three Excel comparisons cleared that threshold. **The S&P JSON comparisons did not.** Building the same release from source changed the margins.

| Input | Wheel (ms) | Fastest alternative (ms) | Wheel ratio | Source build ratio |
| --- | ---: | ---: | ---: | ---: |
| WTI XLSX | 9.831 | calamine · 95.984 | 9.76× | 10.12× |
| VIX XLSX | 22.191 | calamine · 194.043 | 8.74× | 8.62× |
| S&P companies XLSX | 3.381 | calamine · 14.612 | 4.32× | 4.80× |
| WTI JSON | 3.856 | stdlib · 16.376 | 4.25× | 5.07× |
| VIX JSON | 6.710 | orjson · 34.988 | 5.21× | 4.46× |
| S&P companies JSON | 0.940 | orjson · 1.926 | 2.05× | 3.46× |
| Companies JSON · historical | 0.686 | orjson · 1.602 | 2.34× | 3.44× |
| Companies JSON · shuffled | 0.814 | orjson · 1.569 | 1.93× | 2.89× |
| Companies JSON · edited | 1.154 | orjson · 1.758 | 1.52× | 1.77× |

The historical company JSON row appears twice. The second measurement is the control for the two stress tests, so it does not count as a ninth scenario. A ratio is the best competing median divided by the Rowfox median within that run. The source column uses its own baseline. Machine load and build flags may affect results. The two runs cannot isolate a compiler effect.

[Wheel samples and checks](v0.7.8-wheel.json) · [Source build samples and checks](v0.7.8-source.json) · [Release code](https://github.com/danielfullsite/rowfox/tree/a50970ac5a3f369d4487fada34749541278858bf)

### What was timed

One Linux x86-64 host with CPython 3.12. Both local files were read, hashed, indexed by key and compared on every call. The [WTI](run.py) and [VIX and company](holdout.py) scripts checked both hashes and difference counts after each call. They rotate method order for 12 timed repetitions following one warmup. The [company stress test](sensitivity.py) alternated order for 100 repetitions per method after warmup. All 503 company names changed in the last scenario. The shuffle used seed 77.

These inputs are historical CSV revisions converted into single-sheet inline text workbooks and flat JSON strings. We tuned the code using these datasets. This measures complete comparisons, including Python code around the other readers. Results do not predict raw parsing speed, typed workbooks, formulas, nested data, redacted reports, numeric tolerances or other systems.

The workbook path checks inline cell coordinates and compares complete validated sections. Only a locally generated, empty workbook layout is cached. Other workbook layouts still use openpyxl for metadata. The [controls](controls.py) include a duplicated Excel coordinate and repeated JSON fields. A duplicate coordinate was rejected even when its final value matched.

### Reproduce the wheel run

From a checkout of the release commit, with a clean Linux CPython 3.12 environment, run the following. The temporary working directory keeps the source checkout from shadowing the package. The scripts verify [pinned CSV hashes](../history/files.json). Set ROWFOX_CSV_DIR to an absolute path for offline inputs.

```sh
python -m pip install --only-binary=:all: rowfox==0.7.8 openpyxl==3.1.5 orjson==3.13.0 pandas==3.1.2 python-calamine==0.12.0
repo="$PWD"
cd "$(mktemp -d)"
python -c 'from rowfox._scan import inline_changes'
for test in controls run holdout sensitivity
do
  python -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("lab.formats." + sys.argv[2], run_name="__main__")' "$repo" "$test"
done
```

For the source run, install the same dependencies and use `python -m pip install --no-cache-dir --force-reinstall --no-binary=rowfox rowfox==0.7.8` with a C++17 compiler. Verify the extension again.

## Earlier native checkout after 0.7.7

The [measured GitHub build](https://github.com/danielfullsite/rowfox/tree/59797e92719c9b9a27d25e0dff70d5645252e37e) compares flat JSON strings by key and materializes only the differences needed for reporting. These results belong to the checkout. The 0.7.7 wheel measurements appear below.

| Pair | Format | Rowfox median (ms) | Fastest other adapter (ms) | Other time / Rowfox |
| --- | --- | ---: | ---: | ---: |
| WTI | JSON | 3.725 | orjson · 16.592 | 4.45× |
| VIX | JSON | 9.226 | orjson · 27.273 | 2.96× |
| S&P 500 companies | JSON | 0.996 | orjson · 1.853 | 1.86× |
| WTI | XLSX | 46.907 | calamine · 101.756 | 2.17× |
| VIX | XLSX | 95.615 | calamine · 193.774 | 2.03× |
| S&P 500 companies | XLSX | 17.131 | calamine · 20.447 | 1.19× |

Each method reads two local files, hashes them, indexes rows and compares values. Rowfox also returns a diagnostic report. The benchmark verifies both file hashes and all three difference counts. One warmup and 12 timed runs per method in rotating order on one Linux CPython 3.12 host. These are converted historical CSV revisions with string values. We used these inputs during development. Excel runs use the existing reader. Compare within a row only.

[WTI samples](keyed-wti.json) · [VIX and company samples](keyed-companies-vix.json) · [Control outcomes unchanged from 0.7.7](v0.7.7-controls.json)

### Reordered and heavily edited exports

The 0.7.7 wheel lost the last two scenarios. We repeated the same test with the new build, alternating method order for 100 timed runs per method after warmup. The first row repeats the historical case in a separate run.

| Company JSON | Changed rows | Rowfox median (ms) | orjson adapter median (ms) | Other time / Rowfox |
| --- | ---: | ---: | ---: | ---: |
| Historical revision | 2 | 1.047 | 2.154 | 2.06× |
| Shuffled with seed 77 | 2 | 1.018 | 1.751 | 1.72× |
| Every company name changed | 503 | 1.202 | 1.746 | 1.45× |

[All 600 samples](keyed-sensitivity.json) · [Parity tests](../../tests/test_json_pair.py)

This measures full reconciliation. A decoder-only benchmark would answer a different question. The optimized path requires an exact, unredacted single string key, consistent field order, and simple unescaped text. Other inputs still go through the general readers. For strict CSV accuracy, see the [32-case tie](../COMPETITIVE.md).

To reproduce, use a clean checkout at the measured commit with CPython 3.12 and a C++17 compiler. The version field in the raw outputs still reads 0.7.7. Verify the native extension before measuring.

```sh
python -m pip install setuptools orjson==3.13.0 pandas==3.1.2 openpyxl==3.1.5 python-calamine==0.12.0
python setup.py build_ext --inplace
python -c 'from rowfox._scan import json_changes'
python -m lab.formats.controls
python -m lab.formats.run
python -m lab.formats.holdout
python -m lab.formats.sensitivity
```

## Comparing historical exports with Rowfox 0.7.7

On three historical pairs converted from CSV, native Rowfox had the lowest median in all six full comparisons. **Row order matters for speed.** On the company JSON pair, the orjson adapter won when we shuffled the rows or changed every company name.

| Historical pair | Format | Rowfox (ms) | Fastest other adapter (ms) | pandas (ms) |
| --- | --- | ---: | ---: | ---: |
| S&P 500 companies | JSON | 1.264 | orjson · 1.633 | 21.478 |
| VIX | JSON | 11.817 | orjson · 21.345 | 175.577 |
| WTI | JSON | 7.415 | orjson · 12.762 | 80.007 |
| S&P 500 companies | XLSX | 14.027 | calamine · 16.701 | 195.409 |
| VIX | XLSX | 72.570 | calamine · 189.915 | 1702.093 |
| WTI | XLSX | 43.313 | calamine · 122.029 | 866.787 |

Each timed call reads both files, hashes them, indexes rows and checks for differences. We verified counts and hashes. Rowfox also produces a diagnostic report. These timings measure the entire task, including Python code around the other readers. They cannot rank raw JSON decoders. All inputs use string values. We tuned on these datasets. The historical changes are small, with two edited companies, one new VIX date and four new WTI dates.

One Linux host, CPython 3.12, one warmup and 12 measured runs per adapter in rotating order. Compare within each row. [WTI samples](v0.7.7-wti.json) · [Companies and VIX samples](v0.7.7-companies-vix.json) · [Validation controls](v0.7.7-controls.json) · [Measured source](https://github.com/danielfullsite/rowfox/tree/d9a1e15c49815faa8f9d589d2bc1e5cd76143b2d)

## When does the JSON advantage disappear?

The paired reader can reuse a validated object when the candidate has identical bytes at the same row position. We installed the [published Linux wheel](https://pypi.org/project/rowfox/0.7.7/) and repeated the 503-company comparison with orjson 3.13.0, alternating order for 100 timed runs per method after warmup.

| Candidate | Changed rows | Rowfox median (ms) | orjson adapter median (ms) |
| --- | ---: | ---: | ---: |
| Historical revision | 2 | 1.226 | 1.802 |
| Same revision shuffled with seed 77 | 2 | 2.164 | 1.841 |
| Every company name edited | 503 | 2.550 | 1.729 |

[All 600 measurements](v0.7.7-sensitivity.json) · [Experiment](sensitivity.py)

To reproduce with the wheel, use a clean CPython 3.12 Linux environment. From this repository, run outside the checkout so Python imports the installed package first. Set ROWFOX_CSV_DIR to a local copy of the [pinned CSV inputs](../history/files.json) or let the scripts download them.

```sh
python -m pip install rowfox==0.7.7 orjson==3.13.0 pandas==3.1.2 openpyxl==3.1.5 python-calamine==0.12.0
repo="$PWD"
work=$(mktemp -d)
cd "$work"
python -m rowfox doctor
for experiment in run holdout controls sensitivity
do
  python -c 'import sys, runpy; sys.path.append(sys.argv[1]); runpy.run_module("lab.formats." + sys.argv[2], run_name="__main__")' "$repo" "$experiment"
done
```

## Previous measurements


Two revisions of the [WTI price series](../history/files.json) contain 10,314 and 10,318 records. We converted the CSVs to arrays of JSON objects and single-sheet XLSX files with text cells. These are generated representations of historical data. No formulas, nested objects, styles or typed dates are measured.

## Three datasets · native build

| Dataset | Format | Rowfox (ms) | Fastest other adapter (ms) | pandas (ms) |
| --- | --- | ---: | ---: | ---: |
| WTI | JSON | 12.399 | orjson · 15.246 | 89.067 |
| WTI | XLSX | 43.387 | calamine · 85.424 | 873.240 |
| VIX | JSON | 18.796 | orjson · 22.120 | 193.839 |
| VIX | XLSX | 70.528 | calamine · 163.314 | 1627.183 |
| S&P 500 companies | JSON | 2.220 | orjson · 2.018 | 20.700 |
| S&P 500 companies | XLSX | 12.831 | calamine · 15.289 | 168.587 |

[WTI timings](final-wti.json) · [VIX and S&P timings](final-holdout.json) · [Code measured](https://github.com/danielfullsite/rowfox/tree/b230dd60c0f07d76550d2808ffcf32f0000bc6c0) · [CI](https://github.com/danielfullsite/rowfox/actions/runs/53213194566)

Rowfox had the lowest median in five of six comparisons. The orjson adapter won the smaller company JSON case. We used the three historical pairs in the CSV lab with no empty fields and within the table row limit. Native CPython 3.12 on one Linux host, 12 timed samples per method, one warmup, rotating order. Output counts and hashes had to agree. Each adapter reads both local files, indexes by the first column and compares the remaining values. Rowfox also builds a diagnostic report. The extra pairs use whole-row dictionary comparison. The original WTI comparison checks the price directly.

The sources are CSV revisions converted to text cells and JSON strings. These results describe this reconciliation task. PyPI 0.7.6 predates the new readers. The portable GitHub Action does not use this native reader for JSON or XLSX.

Use the build steps below at the measured commit and also run `python -m lab.formats.holdout`. It reads the [pinned inputs](../history/files.json) and checks SHA-256 before conversion. The VIX revisions added one date and the company records changed under two symbols. For offline runs set ROWFOX_CSV_DIR to the folder containing the required CSV pairs.

### What changed after the first measurement

The [first extra runs](initial-holdout.json) exposed a slow path for company names and addresses. We added UTF-8 and XML entity handling, then measured [these two pairs](utf8-holdout.json) and [WTI](utf8-wti.json) again. Literal square brackets in addresses still triggered a full worksheet read. The final version accepts literal brackets and leaves the forbidden XML sequence to the validating parser. Both extra pairs informed the optimizations. They are no longer blind tests.

## Earlier WTI native checkout · 12 runs per method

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
