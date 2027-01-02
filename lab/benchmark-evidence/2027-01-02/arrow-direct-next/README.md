# Direct Arrow and serialized JSON follow-up — 2027-01-02

Experimental, no production change. Public draft [#44](https://github.com/danielfullsite/rowfox/pull/44) at exact head a122a07bf5a77b16108b396fed98ba3c2e18c018; base 44df44517fe9a7b3ba7b475721002f4dbebb2a91.
No independent external use or external adoption is established.

## Direct Arrow (no CSV intermediate)

Trusted local Arrow RecordBatchReaders, single signed int64 key, shared int64,
UTF-8 string and boolean fields, integer numeric tolerances and exact totals.
No null, float, nested, string key, composite key, decimal input, or redaction
support; rejected, not coerced. Hashes identify framed Arrow IPC schemas and
original batches, not original container bytes. Bounded Arrow IPC partition
spill, so not a spill-free in-memory comparison. Scratch cleanup verified.
No production API or general untrusted-provider certification.

Linux pinned CPU 5; PyArrow 25.0.1, NumPy 2.3.5. Two synthetic 100M-per-side
distributions, each with a separate closed-form arithmetic oracle. Both
oracles checked all counts, two or one exact totals, and all first 5000
public findings in exact lexical order. A correct FAIL is a PASS of the
oracle. Results are not comparisons to the former CSV bridge, whose
input key type and schema differ.

| Case | rows per side | changed rows | findings total | seconds | IPC spill bytes | peak process RSS KiB |
|---|---:|---:|---:|---:|---:|---:|
| Schema evolution / reordered keys | 100000000 | 1029893 | 1230497 | 97.143 | 4233953288 | 362212 |
| Signed keys / two totals | 100000000 | 1122462 | 2446742 | 101.079 | 4832582688 | 404648 |

Each also passed 1M-per-side smoke. Test suite includes reordered columns,
Unicode, membership, signed int64 extremes, integer numeric tolerance,
bounded public report and rejection controls. See source and logs.
The two 100M-per-side jobs are also scheduled on standard public hosted
GitHub runners Linux/macOS/Windows in the draft PR, without paid runners.
See [scale workflow](https://github.com/danielfullsite/rowfox/actions/runs/53264988956)
and [standard tests](https://github.com/danielfullsite/rowfox/actions/runs/53264988853).
Do not treat a started job as completed; no merge or security review claim.

Reproduce using the PR source with Python 3.12 and pinned dependencies:
```sh
python -m pip install numpy==2.3.5 pyarrow==25.0.1
python lab/arrow-direct/test_direct_arrow.py
mkdir arrow-scratch
python lab/arrow-direct/arrow_oracle.py --rows 100000000 --scratch arrow-scratch --output proof-1.json
python lab/arrow-direct/arrow_oracle_second.py --rows 100000000 --scratch arrow-scratch --output proof-2.json
```
Allow at least 9 GiB of free local scratch and sufficient descriptors.
The optional CPU pinning is Linux-specific and not needed for correctness.

## Full serialized JSON report optimization

Independent protocol from object-report gate. V3 uses bounded C JSON
encoder for small membership arrays. V4 adds verified redundant-scan
removal and short token comparison in plain scanner, plus exact equal-buffer
hash reuse. All output objects matched the full reference on each timed
call, including duplicate/invalid convention. 60 fixed cases, 15 rotated
trials per variant, no count-only comparison. Each candidate tested with
the immediately prior candidate in the same run. Median speedups:

| Run | Polars >=5x | Polars min | Polars median | DuckDB median | orjson full-report adapter median |
|---|---:|---:|---:|---:|---:|
| V3 |54/60|4.619x|5.749x|13.875x|9.402x|
| V4 |55/60|4.535x|5.816x|13.943x|9.260x|

V4: Polars 60/60 wins, 60/60 >=3x; 45/60 bootstrap lower >=5x.
DuckDB 60/60 and orjson 54/54 lower >=5x. V3 Polars 41/60 lower >=5x.
Bootstrap is a descriptive paired-within-trial percentile screen (10k
resamples). Not independent multi-run confirmation, no multiple-comparison
adjustment. The original object multi-competitor gate remains FAIL.
V4 relative to V3 wins 40/60, median 1.013x, minimum 0.895x; V3 relative
to V2 wins 35/60, median 1.012x, minimum 0.894x. Neither is promoted.
The remaining five median V4 defeats against the target are S&P ordered
missing, added, mixed; S&P shuffled edit-1; VIX shuffled added.
All raw timings, including regressions, retained. Reproduce from the
serialized-direct candidate documented in ../arrow100m-dense (V2).
Apply serialized-plainfast.patch to a separate copy and rebuild _scan,
keeping the original _escapescan. Same fixed public fixture and lab paths
as prior evidence; wrapper files belong in serialized_lab. Use pinned
Polars 1.31.0, DuckDB 1.3.2, orjson 3.10.18; set one CPU/thread and run
benchmark scripts via stdin from a neutral directory to avoid package
shadowing. Statistical script accepts raw benchmark JSON paths.

## Fresh-process memory (Linux)

20,000 public airport fixture rows, shuffled same/mixed/edit-100 cases;
three separate processes per method/case, deterministic randomized order.
All 63 full serialized reports decoded to the exact reference hash.
Peak RSS includes imports, Python and dependencies; peak-growth metric is
also retained, neither is engine-only allocation measurement. Timing was
not isolated from the separate Arrow scale job; not a performance claim.
Median dense edit peak RSS MiB: Rowfox V3 32.5, V2 32.5, object+orjson 44.2,
orjson adapter 98.5, DuckDB 133.1, pandas adapter 179.6, Polars 180.9.
All three V3 cases have lower process RSS than the four external adapters.
No V3 RSS improvement versus V2 demonstrated; no Arrow competitor
memory result implied. Exact input creation in prepare_memory_input.py,
using the documented fixture hash and fixed 20k sample, and manifest here.
