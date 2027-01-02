# JSON duplicate-key and columnar/nested verification lab — 2027-01-02

**Experimental evidence only; not merged or promoted to production.** Start
from the candidate documented in the prior lazy-all evidence (not necessarily
current main). Both compact JSON paths require exact grammar and schema;
the duplicate signal is returned only after complete validation of both
inputs. Unsupported grammar still goes through the existing reference
reader. The duplicate result remains the original InvalidInput message.
No digest or approximation is used to infer equality.

## Retain both candidates, including the rejected one

The first candidate added lazy canonical-escaped row views; the paired 21-trial
screen showed ~13–14% regression in four airport dense edits, so it was
rejected. The isolated candidate retains the earlier canonical parser and
only recognizes duplicate keys after complete parsing, with the compact
unescaped duplicate path retained. Do not discard the first candidate's
raw data. The isolated candidate's paired screen also has noisy/negative
controls relative to the earlier build; no non-regression certification.

| ordinary fixed 120-case matrix (7 trials) | prior lazy-all | first duplicate candidate | isolated candidate |
|---|---:|---:|---:|
| Polars wins (>1x) | 114/120 | 120/120 | 120/120 |
| Polars >=3x | 109/120 | 111/120 | 110/120 |
| Polars >=5x | 63/120 | 63/120 | 57/120 |
| Polars median | 5.044x | 5.118x | 4.815x |
| DuckDB >=5x | not re-tabulated | 120/120 | 120/120 |
| orjson >=3x (54 valid JSON cases) | 54/54 | 52/54 | 52/54 |

All applicable full reports matched the fixed expected reference reports;
for duplicate cases the defined comparable output is the INVALID decision.
The direct isolated 21-trial targeted screen reproduced improvements on
all six previously losing duplicate JSON cases (4.438x–8.361x versus Polars,
bootstrap lower 3.144x–7.450x). The airport shuffled case remains below 5x.
Against the earlier Rowfox candidate, the six duplicate scenarios improved
6.827x–22.563x. Retained exact case-level samples and all dense/same controls.

## Fixed 24-case larger holdout, two serial 15-trial runs

Both runs: 23/24 medians >=3x; 23/24 lower bounds >=3x; median across cases
4.355x and 4.525x; 8/24 >=5x each. Same failed case in both:
airport-codes/json/shuffled/mixed, 2.952x and 2.967x medians, 2.817x and
2.831x bootstrap lower. The predeclared gate **FAILS**. No threshold rounding,
no scenario omission; the multi-competitor gate is not replaced. No
production merge or universal performance claim.

## Correctness

Both candidate builds passed the 187-test Linux native suite using an
isolated venv with explicit package path for the MCP subprocess. Earlier
unconfigured attempts failed the sole MCP subprocess test because it could
not import rowfox; it passed after correcting the environment (not a code
change). 51 differential controls passed, comparing exact invalid messages,
full report results and direct native return values, including duplicate
source and candidate, invalid syntax after duplicates, alternate escapes
and malformed UTF-8. No Windows/macOS run in this session.

## Formats prototype (separate, not runtime code)

Six local tests exercised nested JSON with exact Decimal value comparison,
typed paths, unordered objects, ordered arrays, duplicate member rejection,
nonfinite rejection, depth cap, finding truncation; Parquet and Arrow IPC
flat primitive tables, precise decimal/tolerance comparison, CSV reference
cross-check, Polars and DuckDB Arrow interoperability. Finite binary floats,
nested Arrow structs/lists, timestamps and other non-supported types are
explicitly rejected rather than coerced. These file readers are for trusted
local fixtures only: metadata bounds alone do not prove safe handling of
hostile compressed data. Needs hard resource limits, security review and
portable CI before public API/production use. No 100M columnar result or
memory superiority is claimed. No external adoption/reproduction claimed.

## Reproduction

Apply prior lazy-all candidate patches and build its three extensions. Make
a sibling copy named combined-duplicate-isolated-candidate, apply the three
isolated patches inside it, rebuild _scan and _escapescan, keeping _csvscan
unchanged. For the rejected candidate apply rejected-canonical-lazy.patch to
a separate copy named combined-duplicate-candidate. Use the prior documented
native build instructions (GCC -O3 -DNDEBUG -std=c++17, no -march=native;
canonical module uses the separate escape module source from the prior
evidence). Run the existing lab/rowfox_benchmark_v2.py and
lab/rowfox_benchmark_polars_15.py modules from a neutral working directory
with candidate package first in PYTHONPATH, pinned fixtures, CPU affinity
and one Polars/BLAS thread. The targeted scripts in this folder load
explicit isolated packages and assert their core paths; venv paths and
working-directory layout are the same as in prior evidence. Run duplicate_edge.py
via stdin with candidate PYTHONPATH to avoid a same-directory package shadow.
Run test_verification.py alongside verification.py, with locally available
PyArrow, Polars and DuckDB. All scripts/results apply only to that environment
and stated equivalent report contract.
