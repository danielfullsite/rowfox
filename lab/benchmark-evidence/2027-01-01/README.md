# January 1 experimental performance evidence

The three fixed 24-case holdout runs compare *equivalent full reports*, not just
modified-row counts. Each case includes seven rotated trials, a discarded warm-up,
raw timing samples, exact reference-report hashes and engine/dependency
fingerprints. All attempts are retained. These are local Linux measurements,
with one Polars thread and CPU affinity, while other pinned local tests were
running. Timing variability is material; do not read a threshold crossing as
a statistically certified performance guarantee.

- `holdout-selected-v4.json`: prior combined experimental CSV + canonical JSON
  escape candidate.
- `holdout-postrank-v4.json`: adds exact rank ordering for unordered large CSV.
- `holdout-jsonrank-v4.json`: also adds partial-overlap rank ordering for large
  unordered numeric/raw-text JSON fast-path records.
- `escape-isolated-ab-confirmation.json`: A/A/B repeat with the portable report
  oracle; ordinary median 1.031x, 9/60 candidate observations below 0.95 and
  8/60 A/A observations below 0.95. Performance non-regression is not established.
- `csv-postrank-ab.json`: exact report check with noisy A/B comparison; 34/60
  ordinary measurements below 0.95. Do not promote on this evidence.
- `jsonrank-ab.json`: exact report A/A/B for the 12 large JSON cases. No production
  recommendation. The local combined candidate passed 187 unit tests, after
  correcting the test invocation working directory so the MCP subprocess
  could import Rowfox and the parent could import lab code.

The patch files are **experimental** only, relative to the candidates identified
by the fingerprints in the results. They do not change runtime code in this PR.
The benchmark harness is based on the prior lab's full-report matched holdout.
No independent external developer reproduction has been confirmed, and this is
not a claim of production or universal performance leadership.

## Results vs Polars
The prior combined candidate recorded 18/24 at least 3x; the post-rank CSV
candidate recorded 20/24; the combined JSON partial-rank candidate recorded
18/24. All three runs matched all 108 tool/case reference reports. The original
VIX/shuffled/mixed JSON case reached 3.557x in the third run, but other cases
remained below the threshold. No candidate meets the 24/24 gate. All remain experimental.
