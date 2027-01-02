# Packed native JSON spans and bounded value reuse

Baseline: merge of PR #18, main `3aaa288c8ba8a2d9de4b32703b2cd82f8a12453c` (native head `cb147bb06617bbffd1ad6e67565ebfa565e19b19`). Both binaries built with the same setup.py compiler flags and CFLAGS=-g0 CXXFLAGS=-g0. Linux x86-64, Python 3.12.16, orjson 3.13.0, shared host. Same Python wrapper. Full input and binary hashes plus all raw samples accompany these results.

The private native JSON report now retains 8-byte (offset,length) spans instead of 16-byte string views on 64-bit systems. An exactly matched suffix is rebased to its own candidate bytes. Nonplain UTF-8 JSON validates the entire input before scanning strings, avoiding temporary Unicode objects for non-key values; Unicode key whitespace, field uniqueness, exact membership, structure, and fallback rules are retained. A bounded per-column cache reuses only byte-identical immutable values already held by a report dictionary. No cache persists across calls. The public report, finding cap, total counts, ordering, legacy native tuple API and XLSX entrypoint are unchanged.

## Fixed 22-case matrix

Three independent runs, 24 timed samples per adapter per case. All reports are compared in full to the portable oracle; count-only orjson is not full validation, and its report adapter has equivalence only on these pinned string fixtures. Ratio = median of three per-run median ratios.

| Case | PR #18 / candidate | orjson report / candidate | orjson count / candidate |
| --- | ---: | ---: | ---: |
| s-and-p-500-companies/historical | 0.945 | 3.310 | 3.210 |
| s-and-p-500-companies/edit-0 | 1.062 | 3.355 | 3.251 |
| s-and-p-500-companies/shuffle-edit-0 | 1.036 | 2.743 | 2.493 |
| s-and-p-500-companies/edit-1 | 1.037 | 3.518 | 3.388 |
| s-and-p-500-companies/shuffle-edit-1 | 1.061 | 2.460 | 2.345 |
| s-and-p-500-companies/edit-10 | 1.023 | 2.943 | 2.620 |
| s-and-p-500-companies/shuffle-edit-10 | 1.045 | 2.450 | 2.139 |
| s-and-p-500-companies/edit-50 | 0.995 | 2.162 | 1.583 |
| s-and-p-500-companies/shuffle-edit-50 | 0.996 | 1.866 | 1.402 |
| s-and-p-500-companies/edit-100 | 0.997 | 1.772 | 1.158 |
| s-and-p-500-companies/shuffle-edit-100 | 1.047 | 1.702 | 1.031 |
| finance-vix/historical | 1.013 | 6.670 | 6.537 |
| finance-vix/edit-0 | 0.963 | 6.140 | 6.066 |
| finance-vix/shuffle-edit-0 | 0.999 | 2.703 | 2.618 |
| finance-vix/edit-1 | 1.025 | 6.451 | 6.330 |
| finance-vix/shuffle-edit-1 | 1.011 | 2.730 | 2.499 |
| finance-vix/edit-10 | 1.014 | 5.809 | 5.275 |
| finance-vix/shuffle-edit-10 | 1.001 | 2.850 | 2.402 |
| finance-vix/edit-50 | 1.010 | 4.928 | 4.313 |
| finance-vix/shuffle-edit-50 | 1.040 | 2.840 | 2.298 |
| finance-vix/edit-100 | 1.079 | 5.085 | 3.953 |
| finance-vix/shuffle-edit-100 | 1.033 | 3.293 | 2.371 |

Median of 22 case ratios: 1.019x, 16/22 above 1x, worst 0.945x. Small historical S&P is slower; no universal speedup or 3x claim. The earlier pilot variants and raw results (including slower runs) are also retained.

## Fresh-process controls (9 runs per build)

Each workload has 40,000 rows per input and seven non-key columns. Dense cases have 280,000 exact differences; membership-heavy has 39,000 missing, 39,000 added and 7,000 changed cells. Repeated values are groups of 100 in sorted key order. Unicode-lines contains raw UTF-8 with newlines between rows. Each report matches the portable hash in full. Peak RSS in KiB is measured before inspecting the output object identities.

| Scenario | Baseline peak KiB | Candidate peak KiB | RSS reduction | Baseline / candidate time | Distinct retained value objects (base → candidate) |
| --- | ---: | ---: | ---: | ---: | ---: |
| plain | 52,492 | 47,544 | 9.4% | 1.014 | 10,000 → 10,000 |
| repeated | 52,492 | 46,904 | 10.6% | 1.132 | 10,000 → 112 |
| unicode-lines | 59,788 | 54,712 | 8.5% | 1.405 | 10,000 → 10,000 |
| membership | 51,340 | 46,392 | 9.6% | 0.979 | 0 → 0 |

The repeated-value report retains 112 distinct cell value objects instead of 10,000 while preserving all 10,000 value references and report contents. This is a count of distinct live object identities, not a Python allocation profiler or proof of total allocation reduction by the same percentage. The membership-heavy workload is about 2% slower. Peak RSS includes the interpreter and input buffers. XLSX control (12 samples): S&P 1.168x, VIX 0.978x; both exact reports match portable.

## Reproduction

Build separately from the baseline and this PR with identical flags. Use the candidate Python wrapper and pinned CSV fixture setup from the preceding parser benchmark. Run on Linux for RSS:

```sh
python -m lab.formats.native_ab --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --dense-matrix --trials 24
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 9
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 9 --repeated
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 9 --unicode-lines
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 9 --membership
python -m lab.formats.native_xlsx_control --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 12
```

Local suite: 184 native tests passed; portable suite 184 run, 28 native-only skips, 156 passed. New tests cover rebased suffixes with different offsets and row orders, malformed UTF-8 before and after the report cap, Unicode whitespace keys, empty strings and repeated values. CI and independent review are separate gates.
