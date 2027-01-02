# Check CSV, TSV, JSON and Excel exports on pull requests

[Build and download a workflow](https://danielfullsite.github.io/rowfox/workflow.html) for two tracked files. The builder reads the reviewed file from the pull request base commit and the proposed file from the merge checkout. No files leave your browser while you configure it.

Save this workflow as `.github/workflows/orders.yml` in a project with a reviewed baseline and an export. Adjust both paths and the key. If the export is generated, run the generator before the comparison.

```yaml
name: Check orders
on: pull_request
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - uses: danielfullsite/rowfox@1c169a2ab9c32f1e83c4abb1d464ecf2107b9c69
        with:
          source: approved.csv
          candidate: export.csv
          key: id
```

To check an Excel export against JSON, replace the last step with this one. Omit the sheet name for a single-sheet file. For an Excel baseline use `source-sheet`.

```yaml
      - uses: danielfullsite/rowfox@1c169a2ab9c32f1e83c4abb1d464ecf2107b9c69
        with:
          source: approved.json
          candidate: export.xlsx
          candidate-sheet: Orders
          key: id
```

The [action](../action.yml) runs in a temporary environment on Linux. CSV and TSV pairs use the published 0.7.8 wheel. JSON and Excel use the portable code at the pinned Action commit, with openpyxl and et-xmlfile installed only for Excel. They use the [table limits](../rowfox/core.py) of 16 MiB per file and 50,000 data rows. XLSX formulas and errors block comparison. JSON input must be a nonempty array of flat objects with consistent columns. Cell values are redacted. Rowfox does not upload the files. It emits counts, compares cell text literally, ignores row order and requires one nonblank unique key. A difference or invalid input fails the step. If `10` and `10.00` should match, use the [numeric CLI](gate.md) instead.

Use a trusted, independently reviewed baseline. If a contributor can replace both files, a passing comparison alone cannot authorize deployment. The project owner chooses whether to make this check mandatory.

[See a CLI regression example](../examples/llm-cost-ledger/) · [Inspect the check running in Rowfox](../.github/workflows/rowfox-action.yml)

## Composite keys and exact decimal columns

Pin a reviewed Action commit that contains these inputs, not the earlier
commit in the examples above. Add these inputs to the existing
step's `with:` block:

```yaml
key: store
additional-keys: |
  invoice
  line
numeric: |
  amount
  tax
```

The combination of all key columns must be unique and nonblank. Use up to eight
key columns. Each list contains one exact column name per line. Column names
are passed as separate arguments (not shell expressions). Only named numeric
columns use exact decimal comparison, so `10.00` and `10` match in those columns;
identifiers and all other values retain literal comparison. Blank list entries
and invalid or duplicate columns block the check. Omit both new inputs to keep
the previous behavior. The CSV/TSV gate emits counts; other comparisons redact
keys, values and column names. The existing format and size limits still apply.
