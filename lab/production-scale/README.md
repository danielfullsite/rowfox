# Experimental production-scale verification lab

**EXPERIMENTAL / NOT THE RELEASED ENGINE.** This isolated lab investigates memory-bounded exact reconciliation of large AI-generated exports. It is not a replacement for a general SQL engine, nor a claim of competitor superiority.

## Existing product and experiment boundaries

| Capability | Verified today / exact scope | Next gate |
|---|---|---|
| Key identity | Composite keys up to eight; duplicate tuple returns INVALID. Leading zero IDs and invisible changes preserved. | Explicit approved composite key; if no unique key, multiset count comparison or a reviewed matching policy. Never guess row identity. |
| Normalization | Explicit numeric columns and exact decimal normalization; compare supports a single absolute tolerance. Gate exact only. Dates and whitespace remain literal; Latin-1 and UTF-16 rejected instead of guessed. | Per-column locale/date/trim policy, retain raw values, reject ambiguity and normalization collisions. Separate tolerance per column with zero tolerance for IDs. Test both positive equivalence and false-PASS traps. |
| Reporting | Existing JSON/HTML/JUnit, findings are capped. Actual 50,000-row synthetic invoice audit produced 44 changes; Excel prototype shows every emitted changed cell in red with 44 notes. | Official `report` needs explicit findings coverage, exact IDs, summaries by observed patterns, output separate from source, typed literal values safe from spreadsheet formula coercion. No inference of causal error; no formula calculation by default. |
| Workbook integrity | Existing inspector detects stored errors and broken references; uncertain formula structures or missing caches trigger review. Formula calculation/cached values not validated. Existing integrity suite 11/11 passed on checkpoint. | Add fixture corpus for merged cells, volatile functions, UTF16 import adapters, formula recalculation scope and parser parity. Never treat stale cache as verified calculation. |
| Agent and CI | MCP read-only calls, approved contracts, receipts, Action, workflow builder, Delivery Passport example. | Structured failure payload with stable key/field, expected/actual only when explicitly allowed, bounded coverage, idempotent remediation suggestion; write only candidate under explicit permission, rerun original independently pinned contract. No automatic change to source or policy. |
| Scale | Current `gate` max 10M rows, 512 MiB per file; portable fallback 8M cells. Compare max 50k rows/16 MiB; rejects 50,001. On 6,001 changed cells emits 5,000 findings and marks truncated. | Route validated small/medium cases to existing native fast path; select bounded streaming path for trusted ordered input, adaptive disk partition path for unordered data. Exact bytes/hashes, duplicate validation, no silent truncation. |

## Observed evidence

All tests used synthetic fixtures, not customer data or generated AI mistakes in production. Current Rowfox checkout: `7b45cf15389d400f70cb384cc03fd5a051e9cd1f`; native built locally, version string 0.7.8. It is not an installed wheel. Exact source files retrieved from GitHub were checked against their Git blob hashes.

- 22/22 dirty-data controls matched current fail-closed policy. Some correctly reject unsupported formats; this is not 22 fully supported dirty formats.
- 11/11 existing workbook-integrity tests passed, including cache and formula controls. The workbook still does not calculate formulas.
- 50,000 invoice rows, 44 altered cells: 42 tax values changed to zero, two amount changes cancel in their global sum. Summary and full emitted findings in JSON; workbook contains 44 highlighted actual-value cells and 44 Excel notes. The saved workbook was read back and all row IDs, values, notes, formulas and summary numbers verified. No Excel application execution performed, no source data overwritten.
- On 1M sorted rows per file the existing native gate correctly detects one changed row in 0.315 s, process RSS 54.9 MiB; Python sorted-stream exemplar required 1.21 s, 15.8 MiB. On 11M sorted rows per file existing native gate INVALID; prototype 14.84 s with 16.1 MiB. These two smaller scale runs were on tmpfs; process RSS is not total host memory.
- On 11M stride-7 reordered rows per file (440,000,034 bytes combined), Python disk-partition exemplar 54.30 s, 35.5 MiB RSS, 440,000,000 bytes spill. C++ prototype using same byte fingerprints median 6.28 s across 3 runs (5.38–6.53); median RSS 20.64 MiB and 440,000,000 bytes spill, 12/12 fail-closed controls. Approx. 8.6x vs the earlier Python run, not paired and not a competitor result. Exact counts and both hashes checked on every run. Input/partitions on ext4; OS cache not controlled; RSS excludes page cache. The 256 partition build has 100,000 rows and 16 MiB spill-byte cap per bucket; fixed 9-digit ASCII key and literal unquoted 3-column CSV only. Skew or unsupported syntax blocks rather than returning PASS.
- A larger independent test completed on **100,000,000 rows per file**, one synthetic stride-7 reordered candidate, exact source/candidate fingerprints; 2,000,000,017 bytes each, 4,000,000,000 bytes temporary partition data, 2,048 buckets, max 48,829 rows/bucket. Exactly one changed row, zero missing/added, 50.7972 s and 38.3711 MiB process RSS, one run on ext4. Both hashes verified independently. This is 4 GB combined, not a 10+ GB file, not a controlled cold-disk benchmark and not released Rowfox.
- DuckDB/Polars installation was attempted in an isolated environment; the requested versions were not available from the package source. No benchmark comparison or superiority claim was made.


### Resource guardrails (experimental Linux prototype)

The **original** 2,048-bucket build opened all bucket output streams concurrently and rejected a 1,024 soft descriptor limit before fixture generation. The prior 2,080-descriptor requirement and its observed evidence remain historically valid.

### Bounded-fanout update: 100M under 1,024 descriptors

The experimental writer now keeps bounded per-bucket buffers and opens one spill output at a time. Rows exceeding the buffer are written directly without increasing the per-bucket buffer. Admission budgets, exact literal comparison, duplicate rejection, hashing, cancellation and owned-scratch cleanup remain in place. The massive harness requires a conservative minimum of 64 soft file descriptors; lower limits fail before large fixture generation.

A [new 100M run](observed/low-fd-100m-results.json) completed at a process soft descriptor limit of **1,024**, without increasing the host limit: 100,000,000 rows per input and all keys matched, exactly one changed row, zero missing/added, independent input hashes matched, 4 GB spill, **67.409 s and 38.2734 MiB peak process RSS**. The inputs were the same fixed stride-7 workload, not a uniform shuffle. The two earlier historical timings (50.7972 s and 55.0074 s) were faster; these are unpaired measurements, not a quantified writer-overhead benchmark. One recorded run is not a production certificate or a competitor speed result. The 13 updated [guardrail controls](observed/bounded-fanout-guardrails-results.json) and five [64-descriptor fanout controls](observed/bounded-fanout-controls.json) passed, including large rows, multiple flushes, membership changes, duplicates and cleanup. General quoted CSV, uniform shuffle, independent platform tests, full report parity and production resource management are still open.

The lab binary accepts `--max-spill-bytes N`, `--min-free-bytes N`, and `--max-partition-bytes N`. Defaults: 8 GiB spill, 256 MiB free-space reserve, 16 MiB per partition plus the existing 100,000-row cap. It rejects impossible admission budgets before generation of spill and monitors actual emitted bytes and free space during partitioning. These are process-level checks, not a race-proof disk quota. Cancellation by SIGINT/SIGTERM is cooperative; the handler sets a flag and normal unwinding removes the experiment's uniquely created scratch directory. SIGKILL, host crashes and permission failures cannot guarantee cleanup. Production requires supervisor-owned restricted scratch, real disk quota, durable ownership marker/lease and explicit stale-run cleanup. Do not recursively clean unrelated paths.

[Guardrail tests](guardrails_test.py) produced [13/13 expected outcomes](observed/guardrails-results.json), including two real signals delivered only to owned child processes after spill began, no leftover scratch or source/candidate changes, and an 11M disordered run with a 256 MiB child virtual address space limit (6.35s, 20.71 MiB RSS). A virtual address space limit and a per-bucket byte budget are not a public `--max-memory` implementation or a process-RSS guarantee.

A second [100M stride-7 run with all guardrails](observed/guarded-massive-results.json) used the same exact input hashes and detected one changed row (55.0074 s, 38.3711 MiB process RSS, 4 GB spill). This is one new run, not a matched overhead benchmark. Prior 50.7972 s measurement remains historical. No global page-cache drop or host setting changes; repeat cold/warm comparisons only on authorized isolated benchmark infrastructure.

## Fully shuffled 100M proof under 64 descriptors

A new [seeded Fisher–Yates workload](observed/uniform-100m.json) at 100,000,000 rows per input measured **49,996,888 adjacent descents** (not the earlier six-descent stride-7 order). A separate fixed-fixture oracle read both entire files, validated source identity, candidate key range, exact uniqueness using a bitmap, literal field values and single changed key; it independently counted all rows/descents/changed records. Independent hashes matched before and after reconciliation, and scratch spill was removed. The prototype ran under a **64 soft FD limit**, with 69.7787 s elapsed, 38.4844 MiB peak verifier process RSS and 4,000,000,000 bytes spill, detecting exactly one changed row and no missing/added. This is one narrow synthetic workload, not production Rowfox, not generic CSV validation, not a full bounded report benchmark or a competitor speed claim. Generator (permutation array) and oracle memory are separate from verifier RSS; OS cache is uncontrolled. Earlier historical stride-7 times are retained and not directly comparable.

Reproduce on authorized scratch storage (at least 10 GB free) after building the 2048-bucket verifier above:

```sh
g++ -O3 -std=c++17 make_uniform_fixture.cpp -o make_uniform_fixture
g++ -O3 -std=c++17 verify_uniform_fixture.cpp -o verify_uniform_fixture
python -m unittest test_uniform_fixture -v
(ulimit -n 64; python uniform_massive_audit.py --rows 10000 --workdir /path/to/scratch --output smoke.json)
(ulimit -n 64; python uniform_massive_audit.py --workdir /path/to/scratch --output uniform-100m.json)
```

The small seeded repeat and tamper controls (duplicate, truncation, value change, extra record) pass. [10,000-row smoke result](observed/uniform-smoke.json). The general quoted-CSV parser, skew-safe partition recursion, stable snapshots, exact diagnostic reporting, Windows/macOS scale support and real process/disk quotas remain production gates. The standard-runner Linux CI verifies only small controls, not the 100M run.

## Order-distribution limitation and independent benchmark protocol

Both the 11M and 100M paired fixtures use candidate ID `(7*i) mod N + 1` against an ascending source. This is a complete permutation, but it has only **six adjacent descents** among N−1 adjacent pairs for either tested N (seven long ascending runs). It is not a uniformly shuffled file. The reported wall times, exact verdicts and hashes remain valid for this fixed-width ASCII, stride-7 workload only; neither the effect of order on performance nor superiority over another engine has been measured.

Before any 3× claim, repeat both order arms at 11M and 100M on dedicated equivalent hardware; the first stride-7 and uniform-shuffle 100M controls are now recorded:
- Retain the original stride-7 fixture and its hash. Generate a second candidate with a documented seeded Fisher–Yates permutation outside the timed section, same rows and single altered key/value. Save generator revision, PRNG algorithm/seed, SHA-256 of both files, sizes and measured adjacent descent count. For a uniform permutation of 100M rows the expected count is 49,999,999.5; do not substitute that expectation for measurement.
- Use identical input bytes and required results for every engine. Verify exact changed key/field and value, all 100M matched keys, zero missing/added; also test missing/added and duplicate rejection. Compare diff-only and full verification (including both file digests and validity checks) separately. If a baseline cannot do equivalent work, mark that arm unsupported rather than claiming a speedup.
- Record pinned engine versions, physical execution plan, thread cap, memory/resource envelope, measured peak process RSS, separate cgroup memory.peak where available, peak spill, disk type and filesystem. A streaming option alone is not proof of out-of-core execution; inspect actual plan and resource measurements.
- Run repeated warm and demonstrably cold or explicitly uncontrolled-cache trials in randomized engine order, on a dedicated authorized machine; no host-wide cache changes. Report per-run results and medians, including losses. Record valid and invalid outcomes separately. Test complex quoted UTF-8/multiline workloads as a distinct parser-support arm, not as proof extrapolated from ASCII.

## Proposed acceptance gates (not implemented)

1. Preserve all existing native and portable correctness tests and performance. Production out-of-core routing must handle complete quoted UTF-8 CSV, exact composite keys, strict decimal and literal semantics; use stable snapshots, bounded line length, bytes/row/memory budget, bounded merge runs, adaptive split of skewed partitions, corrupt spill detection, cancellation/cleanup, and explicit FAILED/INVALID outcomes when memory/disk budget insufficient. Never trust hash equality alone: compare exact key and value bytes. Test Windows/Linux/macOS independently.
2. Benchmark apples-to-apples against current DuckDB, Polars, daff if scope supports full input. Datasets: public historical export pairs, generated TPC-H fixture only when source/license verified, adversarial synthetic cases, 1M/5M/11M/100M plus 10+ GB only when disk reservation allows. Measure full decoding, key uniqueness, full-row-equivalence counts, both hashes, wall time, RSS, peak spill, bytes read/written, cold/warm cache and same threads. Separate sorted vs shuffled, uniform vs skew, ASCII vs complex quoted and Unicode. Include correct cases, single change, all rows altered, missing and added, duplicate/invalid, and output-change assertions. Publish all results, including losses. Require repeated medians and no unsafe passes before claiming performance leadership.
3. For users: make the first independent delivery review useful within 60 seconds on existing files; the report must show if output is incomplete or findings were truncated. Offer the optional CI gate only to developers who consent and compare their second ordinary delivery. Count 10 recurring external adopters only when two ordinary voluntary executions and a real decision are observed. Stars are a separate outcome.

## Reproduction (Linux scratch directory with sufficient local disk)

The original measurements used an isolated checkout at the exact Git revision above. To reproduce in this checkout use Python 3.12 and run `CC=gcc CXX=g++ python setup.py build_ext --inplace` from the repository root; then `cd lab/production-scale`. The versioned [observed results](observed/) are snapshots; scripts generate new results under `artifacts/`. The C++ prototypes require OpenSSL development libraries and C++17 on Linux. The existing workbook integrity tests need openpyxl for their synthetic fixture writer. No API keys. Do not run the massive fixture on a production volume.

- `python dirty_audit.py`
- `python scale_audit.py`
- `ROWFOX_BENCH_WORKDIR=/path/to/disk-backed/scratch python partition_audit.py`
- `g++ -O3 -DNDEBUG -std=c++17 native_partition_prototype.cpp -lcrypto -o native_partition_prototype`
- `ROWFOX_BENCH_WORKDIR=/path/to/disk-backed/scratch python native_partition_audit.py`
- Guardrail suite (generates 11M × two, sends signals only to its own test subprocess): `ROWFOX_BENCH_WORKDIR=/path/to/disk-backed/scratch python guardrails_test.py` after compiling both native builds and `make_massive_fixture` as described below.
- Optional massive demo: `g++ -O3 -DNDEBUG -std=c++17 -DROWFOX_BUCKETS=2048 -DROWFOX_SPILL_BUFFER=16384 native_partition_prototype.cpp -lcrypto -o native_partition_2048`; `g++ -O3 -std=c++17 make_massive_fixture.cpp -o make_massive_fixture`; `ROWFOX_BENCH_WORKDIR=/path/to/disk-backed/scratch python massive_audit.py`. Requires at least 64 soft file descriptors and 10 GB free for 100M × two inputs + partitions. Temporary fixture paths are created under the explicit work directory and cleaned upon exit.

To exercise constrained fanout on Linux, run `python bounded_fanout_test.py` after building the 2,048-partition prototype, or `(ulimit -n 1024; ROWFOX_BENCH_WORKDIR=/path/to/disk-backed/scratch python massive_audit.py)` for the large run. The shell limit is local to that subshell; do not change the host limit.

The lab does not change the released engine, dependencies, package, or workflows. No model API or user data is required. The generated corpus and reports are synthetic controls rather than an independent adoption signal.
