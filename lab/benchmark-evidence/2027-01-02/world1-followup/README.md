# Rowfox world-target follow-up — 2027-01-02
Experimental only; no claim of universal world leadership or external adoption.

## Full serialized-report JSON protocol

60 fixed public fixture cases, 15 measured trials and 2 warm-ups; all
outputs matched the reference decoded reports including invalid decisions.
Ratios are per-scenario median competitor time divided by Rowfox time.
Competitors produce full equivalent JSON reports through the existing
adapters; not count-only workloads. All unfavorable timings retained.
Earlier object-report gate is not replaced. One pinned CPU for JSON
benchmarks, one Polars/BLAS thread; a separate Arrow experiment ran on a
different pinned CPU on the same host, so shared-host contention is possible.
No independent external reruns.

| Variant/run | Polars >=5x median | minimum | median | 95% bootstrap lower >=5x |
|---|---:|---:|---:|---:|
| V5 |56/60|4.617x|6.027x|44/60|
| V6 |57/60|4.788x|6.284x|52/60|
| V7 first |60/60|5.113x|6.172x|51/60|
| V7 confirmation |60/60|5.128x|6.299x|50/60|

V7 second run used a different fixed randomized measurement order; same
candidate fingerprints, fixtures and protocol. DuckDB full report adapter
medians 15.269x and 15.567x; orjson full report adapter medians 10.271x and
10.329x, all applicable 60/60 DuckDB and 54/54 orjson >=5x by medians.
Two successful per-case **median** target runs, not a fully satisfied
statistical gate: descriptive paired within-trial bootstrap 10k resamples,
2.5th percentile lower bound. No multiple comparison correction.
V7 against V6: 38/60 and 34/60 wins, medians 1.007x/1.009x, worst ratios
0.925x/0.880x respectively. Thus absence of individual regressions is not
established; do not promote. V5 and V6 raw timings also retained.
Object controls: existing lazy JSON parity and 160 randomized full-report
or exact INVALID controls passed. Serialized tests passed.

Reproduction: start with the V4 experimental plainfast package from
../arrow-direct-next, apply quote-simd.patch, rebuild _scan with the same
compiler flags, then in a separate copy apply adjacent-hint.patch and
rebuild _scan. V6 wrapper fixes the single-key serialized metadata envelope
with decoded-object parity. V5 uses V4 wrapper plus quote-simd; V6 uses
quote-simd and the V6 wrapper; V7 adds adjacent-hint. Retain all prior
extension code, including _escapescan. Benchmark scripts retain the
historical folder naming convention, neutral workspace import paths,
and exact earlier fixed public dataset. Wrappers belong to serialized_lab.
See benchmark raw environment/version/source fingerprints. Statistical
screen script accepts raw JSON paths.

## Generalized direct Arrow
Public draft PR #45 exact head 62df4208cde4e928a861b3ac38b80dc1a910bb70,
base 44df44517fe9a7b3ba7b475721002f4dbebb2a91. New laboratory support:
single/composite up to eight UTF-8/int64 keys, decimal128 precision <=24
scale <=12, nullable nonnumeric flat values, integer and boolean values.
Numeric nulls, nested types, floats, type mismatch, blank/null keys,
and unsupported decimal precision fail closed. CRC32 only routes shards;
exact original keys decide matches/duplicates. Explicit Arrow IPC spill,
not spill-free. Hashes are framed original batch and schema hashes, not
original container file hashes. No production API/security certificate.

Reference tests: four groups, including randomized composite and Unicode
keys, decimal extremes, totals beyond default Decimal precision, NULL
distinct from empty string, exact tolerance and rejection. Internal Polars,
DuckDB, pandas test each confirms equivalent PASS and one-cent edited FAIL,
with exact change finding. This is a local integration demonstration and
does not count as external adoption. Source and raw result included.
The 1M-per-side composite/decimal/nullable synthetic oracle passed in
3.623s. The 100M-per-side proof is separately tracked below, with raw hashes.
[PR #45](https://github.com/danielfullsite/rowfox/pull/45),
[generalized CI](https://github.com/danielfullsite/rowfox/actions/runs/53266268101),
[standard tests](https://github.com/danielfullsite/rowfox/actions/runs/53266268083).
Do not count a pending CI job as a successful run. Use the PR quickstart
and exact pinned packages; no paid runners. No merge/release.

### 100M-per-side local generalized proof (completed)
Linux pinned CPU 5, PyArrow 25.0.1, NumPy 2.3.5. Independent arithmetic
oracle PASS for 200M total rows: 2,008,802 changed rows, 100,301 missing,
100,301 added, 2,219,601 total findings; exact decimal totals
450000000.00 / 452059786.00; first 5,000 findings checked in public order.
382.409 seconds total (169.635 partitioning, 211.955 verification).
6,125,747,112 bytes IPC spill, 484,308 KiB process peak RSS (includes
imports and oracle, not engine-only). Scratch cleaned. This workload is
different from the prior 97-second integer-key proof, not a speed
regression or acceleration claim against that different schema.
