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
          ref: ${{ github.event.pull_request.base.sha }}
          path: reviewed
          persist-credentials: false
      - uses: actions/checkout@v4
        with:
          path: proposed
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - uses: danielfullsite/rowfox@9f77b6982fb6c3403a877a0b29c056169890a2c5
        with:
          source: reviewed/approved.csv
          candidate: proposed/export.csv
          key: id
```

To check an Excel export against JSON, replace the last step with this one. Omit the sheet name for a single-sheet file. For an Excel baseline use `source-sheet`.

```yaml
      - uses: danielfullsite/rowfox@9f77b6982fb6c3403a877a0b29c056169890a2c5
        with:
          source: reviewed/approved.json
          candidate: proposed/export.xlsx
          candidate-sheet: Orders
          key: id
```

The [action](../action.yml) runs in a temporary environment on Linux. CSV and TSV pairs use the published 0.7.8 wheel. JSON and Excel use the portable code at the pinned Action commit, with openpyxl and et-xmlfile installed only for Excel. They use the [table limits](../rowfox/core.py) of 16 MiB per file and 50,000 data rows. XLSX formulas and errors block comparison. JSON input must be a nonempty array of flat objects with consistent columns. Cell values are redacted. Rowfox does not upload the files. It emits counts, ignores row order and requires a nonblank unique key (or combination of keys). Values are literal unless their columns are explicitly selected for exact decimal comparison. A difference or invalid input fails the step.

Use a trusted, independently reviewed baseline. If a contributor can replace both files, a passing comparison alone cannot authorize deployment. The project owner chooses whether to make this check mandatory.

[See a CLI regression example](../examples/llm-cost-ledger/) · [Inspect the check running in Rowfox](../.github/workflows/rowfox-action.yml)

## Composite keys and exact decimal columns

Use the reviewed Action commit in the examples above. Configure these fields in
the workflow builder, or add these inputs to the existing step's `with:` block:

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
