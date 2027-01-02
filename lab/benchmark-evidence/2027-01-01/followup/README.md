# Follow-up: exact reuse, repeated holdout and promotion gate

All patches are research-only; apply them to the prior experimental combined
JSON-rank candidate in this PR, not to main. They reuse an original row only
when the full raw row is byte identical and the source row was fully validated.
No digest equality or approximate matching is used. For large shuffled JSON/CSV
the row record points to the validated source cells and avoids copying them.
Partial changes still require exact field comparison. A later rank-cache variant
only avoids repeating an already verified lookup; it remains a focused experiment.

The first reuse-only trial was a full 24-case matrix. The intermediate
`holdout-shared-v4.json` and `holdout-shared-json-v4.json` runs overlapped on
the same pinned CPU and are retained as diagnostic correctness evidence, **not**
valid performance promotion runs. The two `serial-*` runs were acquired
sequentially on CPU 3, one Polars thread, seven rotated trials, with other pinned
local work on different CPUs. Remaining scheduling and machine-load noise is
material. All full-report adapter mismatches must fail the gate.

`performance_gate.py` requires all fixed 24 cases, same engine/dependency and
fixture/report fingerprints, same affinity, positive exact-report samples,
at least two distinct run files, each median >=3x and a deterministic 95%
percentile-bootstrap lower screen >=3x. The bootstrap is a screening tool,
not proof of statistical independence, universal leadership, or external
developer reproduction. Run using `python performance_gate.py serial-1.json serial-2.json`.
The A/A/B report is a non-regression *screen*, retaining raw timing data and
showing measurement jitter. Rank-cache A/B is focused on all 12 large CSV cases,
not a full-matrix promotion gate. No runtime change is proposed by these files.

## Observed results

- Serial run 1: 23/24 median >=3x, 18/24 pass conservative bootstrap screen.
- Serial run 2: 22/24 median >=3x, 17/24 pass conservative bootstrap screen.
- All 108 reference reports per serial run matched exactly.
- The four initial shortfalls all crossed median 3x in both serial runs:
  VIX shuffled/mixed JSON 3.418x / 3.209x; airports shuffled/same CSV
  3.270x / 3.689x; airports shuffled/mixed CSV 3.209x / 4.003x;
  airports shuffled/same JSON 3.508x / 3.523x.
- Remaining median shortfalls: VIX shuffled/same CSV 2.867x / 2.818x;
  VIX shuffled/mixed CSV 2.827x in run 2.
- A/A/B: 144 exact report cases (120 ordinary, 24 large). 20/120 ordinary
  candidate ratios below 0.95 versus 19/120 A/A; 3/24 large candidate
  ratios below 0.95 versus 6/24 A/A. Non-regression not established.
- 18 dedicated large parity cases passed for both shared and rank-cache candidates.
  Rank-cache did not establish a sufficient improvement, so there is no
  recommendation to promote it.
- Promotion gate FAIL. No runtime merger is justified by these data.
