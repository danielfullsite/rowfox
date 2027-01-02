# Rowfox Universal Verification Engine — local experimental evidence (2027-01-02)

**No production release or merge.** The work has three distinct scopes:
(1) a compact canonical-escaped JSON candidate, (2) a trusted in-memory
typed Arrow interchange prototype, and (3) a trusted flat Arrow batch
bridge to the existing experimental Linux scale engine. Do not present
any of these as a generally certified production API.

## Exact JSON performance

The prior isolated duplicate candidate failed the same shuffled/mixed
large airport JSON case twice (2.952x / 2.967x versus Polars). This session
considered lazy, indexed, fused, and compact variants. Early lazy/index
routes re-parsed or allocated too much on dense edits; their raw evidence
is retained, not discarded. The selected compact route:

- packs validated source cell offsets and lengths into 8-byte records;
- compares exact source/candidate values while validating changed rows,
  counts all differences and reparses only rows contributing to the
  5,000-finding public cap;
- skips candidate row parsing only on complete exact byte equality against
  an already validated source row; validates UTF-8 for non-shared candidate
  rows (including added rows); exact prefixes/delimiters are mandatory;
- preserves the portable fallback for unsupported grammar or escapes,
  exact duplicate-key detection, public report semantics and bounds.

The added plain-JSON fused variant improved some dense cases but regressed
other paired controls (including S&P shuffled dense-same-length ~0.879x
and VIX ordered same ~0.872x against the compact-escape baseline). It is
retained as a rejected experiment, not applied to the selected candidate.

### Fixed ordinary full-report matrix

120 cases; seven rotated trials, fixed public fixtures and declared
flat-string scope. All applicable reports matched. Median speedup vs
Polars 4.973x (120/120 wins, 111/120 >=3x, 60/120 >=5x); vs DuckDB
14.121x (120/120 wins, 120/120 >=3x, 119/120 >=5x); vs orjson full-report
adapter 8.316x (54/54 wins, 51/54 >=3x, 41/54 >=5x).
The ordinary matrix includes losses against the requested 3x/5x target.
No count-only performance claims.

### Fixed 24-case direct Polars holdout (15 trials each)

| Run | medians >=3x | bootstrap lower >=3x | median across cases | min | >=5x |
|---|---:|---:|---:|---:|---:|
| 1 | 24/24 | 24/24 | 4.408x | 3.594x | 8/24 |
| 2 | 24/24 | 24/24 | 4.339x | 3.778x | 9/24 |

**Predeclared direct Polars screen PASS.** The formerly failing airport
shuffled/mixed JSON case is 4.452x (lower 4.002x) and 4.287x (lower 3.779x).
Runs were serial on a fixed CPU; shared host activity is possible. This
does not establish external developer reproduction, universal 5x/10x
speed, or production readiness.

### Fixed 24-case multi-competitor holdout (two serial seven-trial runs)

| Comparator | Comparable cases | median >=3x run 1 / run 2 | median >=5x run 1 / run 2 | median speedup run 1 / run 2 |
|---|---:|---:|---:|---:|
| Polars | 24 | 24/24 / 24/24 | 9/24 / 9/24 | 4.587x / 4.460x |
| DuckDB | 24 | 24/24 / 24/24 | 24/24 / 23/24 | 8.819x / 8.802x |
| pandas | 24 | 24/24 / 24/24 | 24/24 / 24/24 | 15.918x / 15.543x |
| orjson full-report adapter | 12 | 12/12 / 12/12 | 12/12 / 12/12 | 14.792x / 15.054x |

The original predeclared multi-competitor gate **FAILS** (Polars lower
bounds 24/24 and 23/24). Run 2 VIX CSV shuffled/same has median 4.134x
but lower 2.056x; the CSV implementation was not changed from the
isolated baseline. Do not discard the result or infer a gate pass from
the separate successful direct Polars protocol. No promotion.

### Process peak RSS (three fresh processes per variant/case)

On the fixed large airport shuffled JSON fixtures, median process peak
RSS including imports, read, full report and adapter overhead:

| Scenario | earlier isolated Rowfox | compact Rowfox | Polars adapter |
|---|---:|---:|---:|
| same | 30.77 MiB | 30.64 MiB | 140.52 MiB |
| mixed | 30.77 MiB | 30.64 MiB | 140.51 MiB |
| edit-100 | 34.96 MiB | 32.94 MiB | 182.95 MiB |

Exact report hashes match, 27 independent processes total. This is whole
process high-water RSS on this Linux environment, including library import
cost; not engine-only memory or universal memory superiority. The compact
candidate uses ~4.59x/~5.55x less peak process memory than the Polars
adapter on mixed/dense cases, respectively. See raw JSONL and input
manifest; no timing claims from the RSS experiment.

## Correctness

Linux native test suite: 187/187 (isolated environment for MCP subprocess).
51 direct duplicate/escape controls with exact INVALID message and report
comparison; 160 seeded differential JSON controls (68 use canonical native
direct result; remaining cases fall back). All pass. The candidate is
an experimental branch from earlier evidence, not validated against the
latest production main or across macOS and Windows. No blanket
non-regression certification.

## Universal in-memory typed contract

The separate local prototype accepts trusted materialized Arrow tables or
record batches and Polars DataFrames, explicitly adapts pandas with a
declared Arrow schema and checked scalar conversion, and accepts materialized
DuckDB Arrow results. It does not execute arbitrary database/lazy queries.
Numeric equality and explicit decimal path tolerances use exact rational
arithmetic, including the actual stored IEEE binary float value. Decimal
0.1 and binary64 0.1 are not silently equated. Nonfinite values, unsupported
types and lossy pandas conversion are invalid. Logical schema, membership,
nested structs, ordered lists, nulls and scalar types are checked;
findings use deterministic typed paths and are capped without capping totals.
9 tests pass. This is a new explicit typed contract, not the existing
flat report and not a proof that the source itself is truthful.

Example (lab source, not an installed release):

    from universal import compare, from_pandas
    source = from_pandas(source_df, explicit_arrow_schema)
    candidate = duckdb_materialized_arrow_table
    result = compare(source, candidate, "invoice_id",
                     tolerances={("amount",): "0.01"})

Only trusted in-memory snapshots are in scope. Unsupported Arrow maps,
timestamps, binary types, extension types and other unimplemented types
are explicitly rejected. No hostile IPC/Parquet decoder certification.

## Arrow batch bridge to the existing exact scale engine

The separate prototype consumes explicit trusted RecordBatchReaders in
bounded batches, materializes scratch-only canonical CSV snapshots with
exact flat text/boolean/integer/decimal values, and invokes the existing
experimental Linux scale worker. It rejects null (not empty text), floats,
nonmatching shared logical kinds, unsupported columns and byte/row bounds.
Temporary snapshots are removed on both success and failure. Report hashes
identify the exact generated CSV bytes, NOT original Arrow/Parquet
containers or database provenance. Typed nested/float comparison above is
separate from this flat scale contract.

1,000,000 rows per side (2M total), generated in 8,192-row batches, with
reordered candidate, schema change, Unicode, quotes, multiline text, exact
decimal totals and an independent integer-cent oracle over all rows:
10,299 changed, 1,004 missing and 1,004 added, full report findings/totals
match; 14.795 s end-to-end (includes synthetic batch generation, conversion,
scratch writes and verification). Three additional bridge tests pass (including trusted Parquet row-group batches).
No 100M Arrow bridge certification; earlier 100M CSV scale evidence remains
separate.

## Reproduction

Start with the exact earlier isolated candidate documented in
../duplicates/README.md and prior lazy-all evidence. In a fresh package
apply ONLY canonical-compact.patch and rebuild the separate canonical
extension (_escapescan) with the documented source/compiler settings.
The other variant patches are alternatives relative to the isolated
candidate, not cumulative. plain-fused-rejected.patch is relative to the
compact candidate and intentionally not selected. Use raw fingerprints
and hashes to verify equivalence. The candidate canonical scan comment
describing a whole-input UTF-8 check refers to source input; candidate
non-shared spans are checked individually, with full exact-row equality
for shared spans.

Run the ordinary and fixed holdout modules in a neutral directory with the
candidate first in PYTHONPATH, CPU affinity and single Polars/BLAS threads.
Use the saved targeted screen with explicit distinct package paths,
duplicate_edge.py and universal_json_property.py via stdin to avoid package
shadowing. Run test_universal.py with Arrow/pandas/Polars/DuckDB installed.
For stream_oracle.py and test_stream_bridge.py use the earlier
scale-schema-candidate exact Linux engine, with an empty local scratch.
No funding, outreach, stars or adoption/reproduction claims.
