# Check a CSV automatically on pull requests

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
      - uses: danielfullsite/rowfox@9706d1bd387c3606a4164cd820d7894a56f6cc56
        with:
          source: approved.csv
          candidate: export.csv
          key: id
```

The [action](../action.yml) runs in a temporary environment, installing the published 0.7.6 wheel from PyPI. No CSVs are uploaded by Rowfox. It emits counts, compares cell text literally, ignores row order and requires one nonblank unique key. A difference or invalid input fails the step. If `10` and `10.00` should match, use the [numeric CLI](gate.md) instead.

Use a trusted, independently reviewed baseline. If a contributor can replace both files, a passing comparison alone cannot authorize deployment. The project owner chooses whether to make this check mandatory.

[See a CLI regression example](../examples/llm-cost-ledger/) · [Inspect the check running in Rowfox](../.github/workflows/rowfox-action.yml)
