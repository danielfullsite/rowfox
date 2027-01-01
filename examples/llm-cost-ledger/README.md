# Test a real CLI with synthetic usage

Tested against [LLM Cost Ledger at 55f8567](https://github.com/havocxdd/llm-cost-ledger/tree/55f8567b150de304fe6c2ef0bb1f199836f77461) for [issue #1](https://github.com/havocxdd/llm-cost-ledger/issues/1). This is an independent example. Upstream has not adopted Rowfox.

Copy [test_csv.py](test_csv.py) into an installed Ledger checkout. With the Ledger CLI on PATH, run:

```sh
python test_csv.py
```

The test uses unittest and temporary synthetic data. Two priced calls with a cached input discount total USD 0.004200. One unpriced record changes the strict exit code from 0 to 1. Both runs check all CSV columns, amounts, and escaping of a formula-like project label. The expected CSV is independent of the CLI.

For an optional second comparison in an isolated Python environment:

```sh
python -m pip install rowfox==0.7.4
ROWFOX_CHECK=1 python test_csv.py
```

In a Linux CI job after installing Ledger, these commands also work as a run step. Keep the first test even when using Rowfox. The gate compares records by key and returns counts. The unittest checks header order and strict process behavior. No changes to Ledger's runtime dependencies are needed.
