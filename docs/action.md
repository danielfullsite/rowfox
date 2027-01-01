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
      - uses: danielfullsite/rowfox@e87de09501b4f28dccf2d94f8a85e9c9c91a47df
        with:
          source: approved.csv
          candidate: export.csv
          key: id
```

The [action](../action.yml) runs in a temporary environment, installing the published 0.7.4 wheel from PyPI. It does not include the later checkout optimization. No CSVs are uploaded by Rowfox. It emits counts, compares cell text literally, ignores row order and requires one nonblank unique key. A difference or invalid input fails the step. If `10` and `10.00` should match, use the [numeric CLI](gate.md) instead.

Use a trusted, independently reviewed baseline. If a contributor can replace both files, a passing comparison alone cannot authorize deployment. The project owner chooses whether to make this check mandatory.

[See a CLI regression example](../examples/llm-cost-ledger/) · [Inspect the check running in Rowfox](../.github/workflows/rowfox-action.yml)
