# Quote-free CSV experiment — not promoted

On top of the previous shared-exact candidate (PR #34 followup), new bounded
row/field scans for large quote-free CSV with a leading key. Unsupported cases
fall back to the prior grammar. Exact raw equality is required for reuse;
all field and width limits, key uniqueness and UTF-8 validation are retained.

Two serial complete 24-case holdouts on CPU 3, 7 rotated trials per adapter,
same pinned VIX/airport fixtures, same equivalent full report checks. All
Rowfox and applicable competitor reports matched the oracle. 22/24 and 23/24
median ratios against the fastest applicable adapter reached 3x; only 17/24
and 19/24 also passed the bootstrap lower-bound screen. The VIX shuffled/mixed
CSV reached 2.9914x and 2.9998x, not 3x. Its JSON counterpart was 2.9769x on
the first run. The CSV shuffled/same medians were 3.5778x and 3.0779x, but the
second lower bound fell below 3x. No rounding up, cherry-picking or promotion.

Paired A/A/B screen: full report equality on all 144 ordinary and large cases.
18/120 ordinary candidate cases were below 0.95x, compared with 17/120 A/A
controls. Measurements were made in a shared execution environment (other
jobs ran during the session, with separate CPU affinity except the brief local
test overlap during A/A/B); timing noise prevents claiming no regression.
All 18 additional large quote-free edge cases passed portable parity.

## Reproduction

Apply the previous followup shared-exact patches to the appropriate baseline,
then `git apply plaincsv.patch` and rebuild the optional native extensions.
Run `plaincsv_parity.py` using the candidate import path. The A/A/B script
expects the two local builds in sibling folders (see variables at the top).
Repeat the fixed `lab.rowfox_benchmark_holdout_v4` runner with the verified
fixtures folder, one Polars/DuckDB thread and an otherwise idle machine; retain
all runs. Evaluate both raw holdouts using the previous `performance_gate.py`.
Source fingerprints and dependency versions are embedded in the raw files.

This is experimental evidence only. No runtime modifications are proposed
until the 24/24 consistency gate and regression screen pass.
