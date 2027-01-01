# Independent comparison: Andon
January 1, 2027. Executed published [Andon source](https://github.com/gulmezeren2-byte/andon/commit/d6615790343e07dc4c5b28163a3d298e9e0c1608) (0.7.0 in pyproject, direct source-tree API) versus Rowfox 0.7.1. Python 3.12.16, pandas 2.2.3, openpyxl 3.1.5. All inputs are public NOAA-derived or synthetic fixtures; no model calls.

## Shared acceptance tasks

| Declared task | Rowfox | Configured Andon |
|---|---:|---:|
| 18 weather-table controls, 1,461 historical rows | 18/18 | 18/18 |
| Export + grouped report, lost/incorrect data and missing delivery | 6/6 | 6/6 |
| Approved edits: independent expected target in Andon | 5/5 | 5/5 |
| Exact precision and literal ID edge cases | 8/8 | 5/8 |

Correct decisions are accept/block, not identical verdict labels. Both blocked every intended failure in the first three tasks with no false alarms. Andon uses explicit count/key equality, four per-date group sums, category key sets and schema rules (17 checks). The approved-edit case gives Andon the independently constructed expected target, so it is not penalized for lacking Rowfox's edit declaration.

On 8 synthetic precision controls, Andon passed three changed inputs under its zero-tolerance numeric and equal-keys configuration: 9007199254740992→9007199254740993, 100000000.000000001→100000000.000000002 and literal identifier 001→1. Its current CSV inference and numeric conversion differ from Rowfox's exact plain-decimal and literal key policy. This is a specific limitation on that declared task, not an estimate of production error rates or a claim about all Andon checks.

## Time to the same table acceptance decision

On the 1,461-row equal-total-transfer case, same machine, one warm-up each and seven alternating measurements including file read/spec creation: Rowfox median 11.877 ms; configured Andon 211.458 ms (17.8x). Output details differ. The measured 17-check specification is needed for this exact table task; it is not Andon's normal aggregate-only workflow or a general engine ranking. No human setup-time or retention claim.

## Complementary workbook scopes

The workbook integrity check is not a literal comparison. Rowfox's selected-sheet value verification rejects a changed numeric cell and refuses formulas; Andon's integrity check surfaces hidden rows, numeric text, typed-over formulas and errors in other sheets. Andon is stronger for those workbook-specific checks; Rowfox intentionally does not claim this coverage. Both source and candidate changed together: Rowfox's pinned contract becomes INVALID and old receipt is rejected; an ordinary Andon equality rule passes because it was not given a pinned baseline. Not an Andon bug.

A real next validation is a blinded own-data delivery with complete coverage and measured human setup effort, not merely more synthetic cases.

## Reproduce
From a new scratch directory, obtain the pinned public source. With Rowfox checkout at /path/to/rowfox and pandas, openpyxl, PyYAML installed:

```sh
git clone https://github.com/gulmezeren2-byte/andon.git source
git -C source checkout --detach d6615790343e07dc4c5b28163a3d298e9e0c1608
export PYTHONPATH="$PWD/source/src:/path/to/rowfox"
PYTHONDONTWRITEBYTECODE=1 python /path/to/rowfox/lab/andon_duel.py
PYTHONDONTWRITEBYTECODE=1 python /path/to/rowfox/lab/andon_edge.py
PYTHONDONTWRITEBYTECODE=1 python /path/to/rowfox/lab/andon_timing.py
```

The runner writes results in the scratch directory. Third-party source is not bundled. [Full case results](andon-results.json) · [Precision](andon-edge-results.json) · [Timing](andon-timing-results.json). Temp directory paths in original missing-file errors are redacted.

## 0.7.3: workbook integrity added

The new independent workbook scan (not a source diff) was run against the
same eight synthetic workbook fixtures: clean and ordinary changed literal
PASS/PASS (source fidelity is a separate check); explicit error FAIL/FAIL;
missing formula cache REVIEW/PASS; hidden row, numeric text and a constant
interrupting a formula column REVIEW/REVIEW; error in another sheet FAIL/FAIL.
The stricter missing-cache review is a deliberate coverage policy, not a claim
to evaluate formulas. The values-only contract option blocks every formula.

[Workbook integrity scope](../docs/xlsx-integrity.md) · [Eight-fixture runner](xlsx_integrity_duel.py) · [Raw results](xlsx_integrity_duel_results.json).
