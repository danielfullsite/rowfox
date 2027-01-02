# Contributing to Rowfox

A useful first contribution is a synthetic reproduction of a wrong verdict, a test for a currently unsupported case, a translation correction, or a documentation improvement. No customer data or endorsements are needed.

## Get started

From a reviewed checkout with Python 3.10+:

```sh
python -m unittest discover -s tests -v
python -m rowfox demo
python examples/swap/verify.py
```

Browser parity checks require Node 20+:

```sh
node web/test.cjs
node web/ui-test.cjs
node web/cases.cjs
```

XLSX tests skip if openpyxl is missing. Record skips and environment details. See the [contract reference](docs/contract.md) for optional dependencies, and [benchmark methodology](BENCHMARKS.md) for measured workloads.

## Choose a contribution

| Path | Useful evidence |
| --- | --- |
| [Bug report](https://github.com/danielfullsite/rowfox/issues/new?template=bug-report.yml) | Synthetic inputs, exact command and expected/observed verdicts |
| [Benchmark reproduction](https://github.com/danielfullsite/rowfox/issues/new?template=benchmark.yml) | Versions, equivalent work, raw samples and limitations |
| [First-use feedback](https://github.com/danielfullsite/rowfox/issues/new?template=try-rowfox.yml) | Sanitized steps and friction |
| Docs or translation | An example that runs, an accurate correction or a clearer explanation |

For a fix, add a regression test before changing the behavior when practical. Keep core functionality offline, avoid automatic configuration writes, and explain any contract-semantics changes. Malformed or unsupported input must never be counted as PASS.

## Before opening a PR

Keep changes focused. Include the commands and results of relevant checks, including failures and skipped controls. For speed claims, preserve the same correctness criteria and disclose slower cases. For security concerns, see [SECURITY.md](SECURITY.md) rather than posting sensitive details publicly.
