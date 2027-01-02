# Arrow 100M and dense JSON experimental evidence — 2027-01-02

No production merge or release. All tests are internal, not external adoption.
The preceding fixed 24-case multi-competitor gate remains FAIL: 24/24
Polars bootstrap lower bounds >=3x in run 1, 23/24 in run 2. The direct
15-trial Polars-only holdout passed 24/24 in both runs. See ../universal.
Neither a universal 5x minimum nor a 10x median is established.

## Arrow batches: 100,000,000 rows per side

Linux, Arrow 25.0.1, one pinned CPU, synthetic trusted flat typed inputs.
Native Arrow CSV encoding in bounded 65,536-row batches feeds the existing
experimental exact Linux scale worker. Integer/string source, reordered
candidate, added/dropped columns, missing/added keys, changed values and
exact integer totals. No approximation. Closed-form arithmetic oracle
checked counts, totals and first 5,000 ordered public findings. Remaining
findings are counted with the existing public truncation contract.
End-to-end 258.443 seconds, snapshot 31.842s, verification 225.980s.
100M on each side (200M total); 1,029,893 changed, 100,301 missing and
100,301 added rows; 1,230,497 total findings. The comparison correctly
reports FAIL; the oracle verifying that decision reports PASS.
The report and snapshot hashes and raw RSS fields are in arrow-fast-100m.json;
RSS is process high-water evidence, not a bound on engine-only memory.
The bridge is not a native production Arrow reader, and its hashes identify
canonical CSV snapshots rather than original Arrow containers. Nulls, floats,
nested values and unsupported decimal contracts are rejected, not silently
coerced. Scratch files were cleaned. No 100M test on Windows/macOS yet.
The edge test includes trusted Parquet batches, quoting/newline/Unicode,
reordered columns, invalid types/nulls, duplicate keys and byte limits.

Reproduce using the exact scale-schema-candidate package described in
../universal (the existing Linux schema-aware scale worker) and pyarrow
25.0.1 plus numpy. Use an empty disposable scratch directory with at least
9 GiB free. From this evidence directory:
```sh
PYTHONPATH=/path/to/scale-schema-candidate python test_fast_bridge.py
PYTHONPATH=/path/to/scale-schema-candidate taskset -c 5 python oracle.py --rows 10000 --scratch /path/to/empty-scratch --output smoke.json
PYTHONPATH=/path/to/scale-schema-candidate taskset -c 5 python oracle.py --rows 100000000 --scratch /path/to/empty-scratch --output proof.json
```
Choose an available CPU instead of 5 if needed. No timing guarantees across hardware.

## Dense JSON findings materialization

The diagnostic-only build removes the findings list construction; it is
**not** a valid verification engine, benchmark entry, or production patch.
VIX dense native 1.06–1.15ms vs diagnostic 0.23–0.29ms; S&P 1.17–1.31ms
vs 0.25–0.28ms. All six attempted object-materialization variants were
rejected for insufficient gain or regressions. Raw timings and changes
retained (dense-profile, dense-variants, dense-longcache).

The second experiment uses an explicitly separate **full serialized JSON
report** API. It validates identical decoded objects against the reference
on each invocation, including the explicit invalid decision convention.
All competing adapters serialize reports via orjson; no count-only or
discarded findings comparison. Native exact-size pre-count then allocation
of one PyBytes improves dense S&P/VIX versus Rowfox object+orjson:
S&P ordered 1.94x, shuffled 2.01x; VIX ordered 2.09x, shuffled 2.05x.
Across all 60 cases, the direct serialized variant versus Rowfox object+
orjson wins 35/60, median 1.040x, minimum 0.789x. Keep experimental.

Nine rotated measured trials, one warmup, 60 JSON cases, one CPU.
Ratio of per-case medians; no new independent replication or bootstrap
certificate. Full-report serialized protocol, not the prior object gate:

| Competitor + orjson serializer | wins | >=3x | >=5x | median | minimum |
|---|---:|---:|---:|---:|---:|
| Polars |60/60|60/60|51/60|5.750x|4.020x|
| DuckDB |60/60|60/60|60/60|13.329x|9.817x|
| orjson full-report adapter |54/54|54/54|54/54|9.320x|5.959x|

Reproduce from the compact candidate established in ../universal:
each patch here is an alternative relative to that candidate, not cumulative.
Rebuild the native _scan and _escapescan extensions for each variant (same
compiler flags as preceding compact candidate). The benchmark scripts use
the historical neutral workspace names and public fixed fixtures from the
earlier benchmark lab; restore those paths or explicitly adjust them.
Use the serialized_lab directory for the wrapper/test files. The checks
require polars 1.31.0, duckdb 1.3.2, orjson 3.10.18. No production change.

## Portability separate draft

PR #43 exact head e325c7cf51bd6080c7b6af1af182bcec83160b3e.
Initial lab workflow https://github.com/danielfullsite/rowfox/actions/runs/53262067888
passed 3.12 on all three OSs but failed 3.10 because the fixture generator
used csv.writer with NUL; fixed fixture generation, not native code.
Corrected https://github.com/danielfullsite/rowfox/actions/runs/53262372718
all six isolated native jobs passed (Windows/macOS/Linux x Python 3.10/3.12).
Standard tests https://github.com/danielfullsite/rowfox/actions/runs/53262372742
all seven jobs passed. This is portability for compact JSON/CSV candidate,
not 100M Arrow or serialized experimental engine certification or security
review. No merge. No external adoption claimed.
