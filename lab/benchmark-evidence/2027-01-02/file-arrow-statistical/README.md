# V8 JSON and Arrow actual-file qualification (2027-01-02)

**No promotion, no merge.** The original 60-case full serialized JSON
matrix remains intact; 15 paired trials, same seed, all report objects
checked. 60/60 point medians >=5x Polars, lower 95% paired percentile
bootstrap >=5x in 53/60 only, median 6.403x, min median 5.159x.
Lower bounds are per-case, not simultaneous. V8 regresses vs V7; not a
zero-regression result. All raw samples and unfavorable cases retained.
Validation fusion checks UTF-8, escapes and controls; reused identical
source bytes inherit validation. Patch relative to V7 candidate, not main.
Separate supplemental 60-case full-report control includes exact public
main source 44df44517fe9a7b3ba7b475721002f4dbebb2a91 (pyproject 0.7.8),
locally built native extension, not a verified installed PyPI wheel.
One median regression vs main source (S&P ordered missing, 0.986x).
Public wheel non-regression remains unverified.

[Prior 100M per side generated Arrow batch CI](https://github.com/danielfullsite/rowfox/actions/runs/53266268101)
success on Linux/macOS/Windows, same report SHA and 2,219,601 findings.
Peak RSS recorded Linux and macOS only; all three spill 6,125,747,112
logical bytes. Not actual original IPC file input.

[Actual Arrow file draft PR #46](https://github.com/danielfullsite/rowfox/pull/46)
and [workflow](https://github.com/danielfullsite/rowfox/actions/runs/53267896321):
actual ZSTD Arrow IPC, portable RSS, original file hashes, schema evolution,
controlled failures, equivalent bounded native rival adapters. Local 1M
per file exact same report for all four methods, single trials exploratory
(not proof of advantage); Rowfox 3.315s, Polars 2.780s, DuckDB 2.633s,
pandas 5.357s. Rowfox lower RSS in this one run. Truncation, duplicate key,
type mismatch, partition budget all fail closed; scratch cleaned. Earlier
reader binding failure preserved. 100M real-file cross-platform and rival
runs not yet complete at this snapshot. No independent external reproduction.
