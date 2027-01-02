# Allocation-aware dense JSON reporting

Baseline: merged PR #17, main `28106e87ea28e692e994778ff7472efc1348615b`. Linux x86-64, Python 3.12.16, orjson 3.13.0. Same native compiler/build flags, same Python wrapper for both binaries (legacy native return shape for the baseline). Binary and fixture hashes and every sample are in the accompanying JSON. This is a shared host, not an independent cross-platform benchmark.

The private JSON report path stores bounded compact offsets while counting all changes. It materializes only reportable findings, shares row keys and field labels, and constructs the final dictionaries directly for 32 or more visible cell differences. Missing/added key lists are bounded while exact totals are retained. The public report shape, order, cap, and validation are unchanged; unsupported inputs fall back as before. The original native tuple API and XLSX path remain intact.

## Fixed 22-case matrix

Three independently started runs, 24 timed samples per adapter per case, alternating order. Full report parity against the portable engine is checked before timing. Ratios below are medians of per-run median ratios. Full-report orjson is a controlled flat-string adapter, not equivalent general validation; count-only is an explicitly different scope. All cases are shown.

| Case | Prior native / candidate | orjson full report / candidate | orjson count-only / candidate |
| --- | ---: | ---: | ---: |
| s-and-p-500-companies/historical | 0.981 | 3.516 | 3.389 |
| s-and-p-500-companies/edit-0 | 0.974 | 3.455 | 3.268 |
| s-and-p-500-companies/shuffle-edit-0 | 1.000 | 2.551 | 2.474 |
| s-and-p-500-companies/edit-1 | 1.069 | 3.319 | 3.137 |
| s-and-p-500-companies/shuffle-edit-1 | 0.961 | 2.453 | 2.357 |
| s-and-p-500-companies/edit-10 | 1.056 | 3.111 | 2.779 |
| s-and-p-500-companies/shuffle-edit-10 | 1.055 | 2.385 | 2.103 |
| s-and-p-500-companies/edit-50 | 1.148 | 2.276 | 1.707 |
| s-and-p-500-companies/shuffle-edit-50 | 1.200 | 2.116 | 1.606 |
| s-and-p-500-companies/edit-100 | 1.310 | 1.904 | 1.162 |
| s-and-p-500-companies/shuffle-edit-100 | 1.306 | 1.701 | 1.162 |
| finance-vix/historical | 1.000 | 6.340 | 6.351 |
| finance-vix/edit-0 | 1.005 | 6.447 | 6.469 |
| finance-vix/shuffle-edit-0 | 1.002 | 2.781 | 2.500 |
| finance-vix/edit-1 | 1.023 | 6.226 | 6.176 |
| finance-vix/shuffle-edit-1 | 1.015 | 2.864 | 2.649 |
| finance-vix/edit-10 | 1.133 | 5.808 | 5.387 |
| finance-vix/shuffle-edit-10 | 1.065 | 2.779 | 2.423 |
| finance-vix/edit-50 | 1.109 | 4.868 | 4.267 |
| finance-vix/shuffle-edit-50 | 1.123 | 2.849 | 2.311 |
| finance-vix/edit-100 | 1.164 | 4.888 | 4.002 |
| finance-vix/shuffle-edit-100 | 1.119 | 3.090 | 2.324 |

Median per-case improvement: 1.061x; worst median 0.961x (S&P shuffled 1% edited). Some near-zero-edit cases regress slightly. No universal 3x claim. The earlier exploratory offset-only candidate is included in controls, not used for promoted claims.

## Fresh-process memory controls

Five fresh processes per build; 40,000 rows per input, seven columns edited, seeded shuffle. Full report hashes match portable in every sample. Linux peak RSS measures total process peak, not the number of Python allocations.

| Scenario | Exact total findings | Baseline peak KiB | Candidate peak KiB | Baseline / candidate elapsed |
| --- | ---: | ---: | ---: | ---: |
| memory | 280000 | 51896 | 52536 | 1.067 |
| membership-memory | 85000 | 56120 | 51384 | 1.150 |

Peak RSS rises 1.2% in the all-shared dense workload and falls 8.4% in the membership-heavy workload. The latter contains 39,000 missing and 39,000 added keys, plus 7,000 changed cells. The compact offset buffer trades a small bounded native allocation for fewer Python objects; it does not prove universal memory savings. XLSX control ratios: 0.979x S&P and 0.980x VIX, with report parity.

## Reproduction

Build the two native extensions separately with identical flags and run under the candidate Python wrapper, with the fixture directory configured as in the earlier parser benchmark.

```sh
python -m lab.formats.native_ab --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --dense-matrix --trials 24
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 5
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 5 --membership
python -m lab.formats.native_xlsx_control --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 12
```

Local test suites: 182 native passed; portable 182 run, 28 native-only skips, 154 passed. CI and review are separate gates.
