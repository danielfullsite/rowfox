# Scale distributions — pinned public snapshots, expanded synthetic workloads

Executed against the exact experimental scale worker from
danielfullsite/rowfox#38, head `222192af92f69d83b4ec998e7eba73e8569b621c`.
No new runtime capability is silently claimed, and this evidence does not
change the review SHA.

The verifier uses the previously pinned VIX (9,349 rows) and airports (86,669
rows) public fixtures, retaining their data distribution but repeating them
under synthetic unique IDs. The expanded rows are **not** independent market
or airport observations. The candidate is reordered deterministically; columns
are reordered, one schema field is removed and another added, and rows are
missing/added. Finance OPEN changes by 0.02; CLOSE changes by 0.005 (inside a
0.01 tolerance) while both totals are computed exactly. Airport text changes
include the original Unicode/quoted fields. Entire generated files are
re-read by Python's CSV reader, and the formula oracle computes exact totals
in integer micro-units, membership, changed-row counts, capped findings,
SHA-256s and expected v1 report independently of the native worker.

| Fixture | Rows per side | Oracle | Time | Changed | Missing + added |
|---|---:|---|---:|---:|---:|
| VIX | 2,000,000 | PASS | 9.014 s | 20,598 | 4,014 |
| airports | 1,000,000 | PASS | 9.177 s | 10,299 | 2,008 |
| VIX | 10,000,000 | PASS | 48.196 s | 102,989 | 20,062 |

All compare reports are FAIL by design because the workloads contain
deliberate changes. The oracle is PASS. Single local CPU, FD limit 64,
Linux experimental worker; not an independent developer reproduction, not
a comparator speed claim, and not a certificate for arbitrary 100M workloads.

## Reproduce

From a checkout of the exact #38 head with C++17/OpenSSL headers and
Python 3.11+:
```sh
ROWFOX_SCALE_EXPERIMENTAL=1 python setup.py build_ext --inplace
ulimit -n 64
PYTHONPATH=. python /path/to/verify.py --dataset finance-vix --fixtures /path/to/pinned-fixtures --rows 10000000 --scratch /tmp --output /tmp/vix.json
PYTHONPATH=. python /path/to/verify.py --dataset airport-codes --fixtures /path/to/pinned-fixtures --rows 1000000 --scratch /tmp --output /tmp/airports.json
```
The verifier checks the exact public fixture SHA-256s before reading.
