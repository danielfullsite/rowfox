# Financial delivery verification

A report can match its headline totals while individual settlement days or channel summaries are wrong. This lab checks a complete two-file **synthetic financial delivery** against an independently fixed expected reference.

| Check | Expected | Observed |
|---|---:|---:|
| Valid deliveries | 6 | 6 PASS |
| Altered deliveries | 25 | 25 FAIL |
| Invalid deliveries | 6 | 6 INVALID |
| Incorrect deliverables accepted | 0 | 0 |

The deliberately narrow count-and-sum baseline accepted 21 of the 28 non-PASS cases in its applicable subset. A configured strict Pandas comparator matched 34/34 expectations on the same comparable cases. **This is not a claimed win over Pandas.** The remaining three tests exercise Rowfox's source/contract pin and missing-delivery checks, not a comparable Pandas feature.

## Fixture and scope

`fixture.json` is a frozen, entirely invented report with 72 day/channel rows (12 days, six channels) and six channel summaries. An existing, separate financial reconciliation implementation produced the expected results from invented payments, fees, settlement dates, and coverage. Its private implementation and original business schema are not included. Channel labels and field names are generic. The fixture is supplied as a fixed reference; the source implementation itself is **not** independently reproducible from this lab.

The benchmark mutates the frozen reference to exercise exact cents, offsetting errors, missing statement coverage (null is not zero or an empty string), duplicated keys, reordered fields/rows, stale summaries, penalties, delayed deposits and missing deliverables. A reviewed manifest pins the expected files; a separately supplied SHA-256 pins that manifest before candidate generation. Pandas is configured with explicit composite keys, duplicate rejection and literal comparison (null remains distinct); it is not a default-read strawman.

## Reproduce from the repository root

Use Python 3.10+ with Pandas 2.2.3 installed in your own virtual environment. The recorded run used Python 3.12.16 and Pandas 2.2.3.

```sh
python -m pip install pandas==2.2.3
python lab/financial-delivery/run.py > /tmp/rowfox-finance-results.json
cmp lab/financial-delivery/results.json /tmp/rowfox-finance-results.json
```

The runner invokes the actual Rowfox CLI from this source checkout, creates all candidate/contract files in a temporary directory, asserts the expected verdict totals, then removes that temporary directory. It does not modify the checked-in fixture, launch a service, or require credentials. The output is deterministic for the tested versions. Results were repeated using the portable Python modules at base commit `ee9e3e2ee09e232b0dd3dd8abf3c3ae3a1a8b4ca`, independently checked against their repository Git blob hashes; no native wheel or timing claim.

## Limits

These 37 cases are a designed regression suite over a synthetic reference, not a representative prevalence study, proof of source correctness, or deployed customer validation. An independently trusted input/reference and approved rules are prerequisites. It is not a generalized accounting engine and the baseline is intentionally limited, not an evaluation of every competing product. No third-party reproduction or recurrent use is claimed.
