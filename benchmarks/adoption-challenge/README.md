# Rowfox Adoption Challenge (v1)

**Question:** How much integration work turns two CSV deliveries into a reliable automated decision? This is a deliberately narrow, synthetic, reproducible contract — not a claim that Rowfox is universally faster or that these libraries lack broader features.

## Five dimensions

1. Installation footprint: downloaded wheel bytes and installed package count (includes the target package, excludes pip/setuptools/wheel).
2. Custom integration code: nonblank, non-comment lines of the tested adapter, including shared validation and CLI; zero for Rowfox's shipped CLI (the invocation itself is not counted).
3. Time to first correct failure: one fresh venv + offline wheel install + first decision; median of three separately launched decision processes also shown. This excludes download, coding, documentation and human time.
4. Correctness: 22 independently specified synthetic cases; a constructed oracle, not Rowfox output.
5. Automation: JSON verdict and corresponding process exit code (PASS=0, FAIL=1, INVALID=2). An unexpected exception is ERROR, not INVALID.

## Observed Linux x86_64 / Python 3.12.16 result

| Method | Packages | Wheel MiB | Adapter LOC | Fresh venv to first failure (s) | Median decision (ms) | Cases | Exit codes match |
|---|---:|---:|---:|---:|---:|---:|---|
| rowfox | 1 | 0.80 | 0 | 3.86 | 115.0 | 22/22 | yes |
| datacompy | 11 | 122.27 | 77 | 20.66 | 884.6 | 22/22 | yes |
| deepdiff | 2 | 0.09 | 71 | 3.53 | 102.3 | 22/22 | yes |
| polars | 1 | 33.43 | 74 | 5.04 | 307.9 | 22/22 | yes |
| pandas | 5 | 28.81 | 73 | 12.51 | 521.2 | 22/22 | yes |
| duckdb | 1 | 20.15 | 81 | 8.19 | 110.6 | 22/22 | yes |
| csv-diff | 3 | 0.15 | 71 | 7.36 | 50.1 | 22/22 | yes |
| stdlib | 0 | 0.00 | 70 | 2.98 | 48.5 | 22/22 | yes |

All methods satisfied 22/22 verdicts and corresponding exit codes. Rowfox required no custom adapter, but standard Python and DeepDiff reached the first decision faster in this run. DeepDiff and csv-diff also had smaller wheels. No composite score or winner is assigned. See observations.json for every case and its expected/actual verdict, exit code, time, wheel file hashes and package versions.

## Reproduce

From this directory with Python 3.12 and internet access to the package index:

```sh
python fetch_wheels.py
python run.py
python summarize.py
```

The wheel fetch uses the observed full distribution versions in requirements-lock.json; platform-dependent wheel files can differ. Compare hashes to the observed ledger for exact wheel identity. The runner deliberately refuses to reuse environments. Move the generated envs directory aside for new trials. Generated fixtures, environments, wheelhouses and raw results are not committed. Results are written after each method, and the summary includes output hashes. A mismatch must not be discarded: retain raw results and investigate.

## First Rowfox decision (two commands and no adapter)

After creating fixtures with `python -c "from fixtures import create; from pathlib import Path; create(Path('fixtures'))"`:

```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare fixtures/approved.csv fixtures/same-total-swap.csv --key store --key invoice --numeric amount --json
```

Expected: FAIL / exit code 1. Both files have equal totals but two invoices have swapped amounts. A CI step can use precisely this CLI with project-owned input files; do not suppress a nonzero exit in a delivery gate.

## Scope and fairness

- Composite exact text keys, exact selected decimal comparison, UTF-8 CSV, reordered rows/columns, duplicate and malformed rows.
- Each competing adapter uses the same strict parser and canonicalization to enforce the contract; valid same-schema comparisons use the named library. Schema mismatches and invalid input are resolved by shared policy. DuckDB compares serialized canonical rows with SQL EXCEPT ALL; DataComPy compares canonical strings. These are implementations of a specific policy, not judgments of the libraries' built-in CSV interfaces.
- LOC counts are specific to our implementations, not proven minimums. Other integrations may be shorter. Tests compare verdicts, not full diagnostic payload equivalence.
- Small synthetic fixtures, one platform, one environment setup each, three decision runs, fixed tool order; timing is illustrative and not a human usability study. No independent adoption is claimed.
- Next milestone: let five external developers run the challenge with their own files without assistance. Record discovery-to-decision time, integration completion and voluntary repeat use. Do not count stars as actual integrations.
