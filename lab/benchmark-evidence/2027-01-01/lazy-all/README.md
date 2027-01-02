# Lazy-row exact comparison (experimental, not promoted)

Starting from the earlier quote-free candidate, retain validated raw CSV and
compact JSON record views and exact keys. Resolve candidate rows by full key,
skip a row only on full-byte equality, and defer field materialization to
changed matched records. Quoted CSV and non-matching grammar still use the
prior exact fallback; escaped large JSON first tries the existing canonical
escape reader rather than parsing a prefix twice. No approximation or digest
is used to establish row equality; all report hashes/counts remain intact.

## Fixed full-report comparisons
Same 24 unchanged larger holdout cases, 7 rotated trials, single CPU/Polars
thread, serial processes. All applicable full reports matched the independent
expected report; this is not count-only speed, generic query performance,
external developer reproduction, or production release performance.

| Candidate | median ≥3x run 1 / 2 | bootstrap lower ≥3x run 1 / 2 |
|---|---:|---:|
| lazy quote-free CSV | 23/24 / 24/24 | 21/24 / 20/24 |
| lazy CSV + JSON + quoted CSV + escaped dispatch | **24/24 / 24/24** | 22/24 / 24/24 |

Final candidate Polars median across cases 4.604x / 4.662x; individual
minimum 3.592x / 3.459x. DuckDB 24/24 and pandas 24/24 ≥3x both runs;
orjson 12/12 comparable JSON scenarios both runs. The original gate fails:
first-run VIX ordered/same JSON lower 2.904 and shuffled/mixed JSON 2.758.
No rounding or omission. Other tests ran on separate CPUs of the shared
host during the session, so timing noise is not eliminated.

Ordinary 120-case comparisons: all reports matched; 109/120 Polars ≥3x
(114/120 >1), DuckDB 118/120 ≥3x (118/120 >1), orjson 54/54 ≥3x.
These include unfavorable cases; the candidate is not universal fastest.

## Regression screen
All 144 paired cases matched the reference; 22/120 ordinary cases below .95x
versus 25/120 A/A controls. Several duplicate/other cases remain slower,
so no no-regression certificate. 187 native suite tests and 54 additional
CSV/JSON differential edge controls passed. The older A/A/B scripts loaded
the local lab package's older core, which did not dispatch the candidate
CSV modules. That invalidates those scripts' CSV speed comparisons, not
the separately fingerprinted full holdouts. The corrected 144-case script
uses two isolated package/core imports and hashes both. The earlier corrected
12-case preflight screen used the preflight candidate build before recompiling.
No metrics from the invalid screen are used as evidence.

## Reproduction
Apply previous shared-exact/plaincsv patches, then either lazyrows-csv.patch
or all three lazyall-{csv,json,dispatch}.patch, rebuild native modules.
Run the fixed v4 holdout runner with the pinned fixtures folder, one CPU,
POLARS_MAX_THREADS=1 and OPENBLAS_NUM_THREADS=1. Use performance_gate.py from
the prior followup with both raw 24-case files. Run lazyall_ab.py from a
folder with the two named sibling candidate builds and the public fixtures;
the import paths are asserted. Use the three parity scripts with the final
candidate import path. See raw JSON for exact build/environment fingerprints.

The separate 15-trial Polars-only protocol was predeclared to diagnose jitter,
not replace or discard the 7-trial multi-competitor gate. Both use the same
fixed 24 cases and complete report parity.
