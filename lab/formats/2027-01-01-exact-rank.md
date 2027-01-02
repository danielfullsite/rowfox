# Exact row rank lookup and dense cell comparison

Baseline: merged PR #20, main `5005a2ee37743348c9854caba8c8b164a92cba7e`, native head `6e20d1d7f79f028adad0b2fb67c4fba530822280`. Same Python wrapper; Linux x86-64, Python 3.12.16, GCC 14.2.0, orjson 3.13.0, shared host. Candidate compiled with the same native optimization flags (-O3, C++17, -g0, -pthread, -fPIC) as the baseline. Binary and input hashes and every sample are in the JSON files.

For the private JSON report path, source keys are validated and sorted first. A bounded open-address index is built only on the first non-positional lookup (128+ source rows); every candidate hit is verified against the full bytes. If construction exceeds 32 probes, the index is discarded and exact binary search is used. A lookup that exceeds the same probe bound also falls back to exact binary search. A full bijection of verified ranks permits an in-place permutation rather than another sort. Duplicate ranks reject the native path; unmatched keys or unequal row counts use the normal exact sort/merge. The final cell loop compares packed lengths first and uses bounded memcmp for equal-length data. No digest or approximate equality decides any finding. Public report, validation, order, caps, and legacy tuple/XLSX behavior are preserved.

## Two fixed matrices

Three independent process runs, 24 timed samples per adapter per case for each matrix. The first applies the existing suffix edits; the second changes the final character of each selected nonempty cell without changing its UTF-8 width (empty strings unchanged). The same seeded subsets, row order, and both pinned fixtures are used. The historical and zero-edit controls are repeated in both matrices. All full reports match portable exactly; count-only orjson does not perform full report validation, and the report adapter is equivalent only on the controlled flat-string fixtures. Ratios are medians of per-run median ratios.

| Case | Suffix edit PR20 / candidate | Equal-width PR20 / candidate | Suffix full orjson / candidate | Equal-width full orjson / candidate |
| --- | ---: | ---: | ---: | ---: |
| s-and-p-500-companies/historical | 0.958 | 0.969 | 3.274 | 3.224 |
| s-and-p-500-companies/edit-0 | 0.912 | 1.012 | 3.208 | 3.358 |
| s-and-p-500-companies/shuffle-edit-0 | 1.274 | 1.176 | 2.927 | 2.978 |
| s-and-p-500-companies/edit-1 | 0.907 | 0.924 | 3.061 | 2.952 |
| s-and-p-500-companies/shuffle-edit-1 | 1.228 | 1.186 | 2.980 | 2.950 |
| s-and-p-500-companies/edit-10 | 0.988 | 1.066 | 2.998 | 2.998 |
| s-and-p-500-companies/shuffle-edit-10 | 1.165 | 1.126 | 2.867 | 2.683 |
| s-and-p-500-companies/edit-50 | 1.049 | 1.021 | 2.107 | 2.111 |
| s-and-p-500-companies/shuffle-edit-50 | 1.086 | 1.127 | 1.986 | 2.061 |
| s-and-p-500-companies/edit-100 | 1.047 | 1.046 | 1.877 | 1.883 |
| s-and-p-500-companies/shuffle-edit-100 | 1.129 | 1.158 | 1.772 | 1.778 |
| finance-vix/historical | 0.946 | 0.935 | 6.260 | 6.056 |
| finance-vix/edit-0 | 0.986 | 1.041 | 6.289 | 6.362 |
| finance-vix/shuffle-edit-0 | 1.601 | 1.643 | 4.390 | 4.655 |
| finance-vix/edit-1 | 0.997 | 0.995 | 6.119 | 6.297 |
| finance-vix/shuffle-edit-1 | 1.628 | 1.547 | 4.577 | 4.487 |
| finance-vix/edit-10 | 1.021 | 1.039 | 5.641 | 5.709 |
| finance-vix/shuffle-edit-10 | 1.549 | 1.593 | 4.251 | 4.555 |
| finance-vix/edit-50 | 1.034 | 1.025 | 5.141 | 4.964 |
| finance-vix/shuffle-edit-50 | 1.488 | 1.533 | 4.239 | 4.152 |
| finance-vix/edit-100 | 1.036 | 1.017 | 4.912 | 5.131 |
| finance-vix/shuffle-edit-100 | 1.429 | 1.466 | 4.433 | 4.930 |

final: median 1.048x, reordered median 1.351x, non-reordered median 0.992x. Worst 0.907x (s-and-p-500-companies/edit-1).

same: median 1.056x, reordered median 1.326x, non-reordered median 1.019x. Worst 0.924x (s-and-p-500-companies/edit-1).

Not a universal speedup; the worst small ordered sparse case regresses about 9.3% in throughput, while fully shuffled VIX reaches 1.429x (suffix) and 1.466x (equal-width) versus PR #20. Against full-report orjson those cases are 4.433x and 4.930x, but S&P fully shuffled remains around 1.77–1.78x. Count-only ratios are available in raw samples. No universal 3x claim.

## Fresh-process memory and stress controls

40,000 rows per input, seven non-key columns, shuffled; seven fresh processes per build. Full portable report hashes matched.

| Scenario | Baseline peak KiB | Candidate peak KiB | Baseline / candidate time |
| --- | ---: | ---: | ---: |
| plain | 47,628 | 47,640 | 1.115 |
| membership | 46,472 | 46,600 | 0.952 |
| repeated | 46,992 | 47,000 | 1.389 |
| unicode-lines | 54,932 | 54,936 | 0.947 |

RSS is effectively flat within 0.3% on these controls. Membership-heavy and multiline Unicode times regress about 5%; repeated-value timings are noisy on this shared host. XLSX control: S&P 1.083x, VIX 1.002x; exact report parity.

## Deliberate hash collisions

The Linux collision probe compiles a small helper using this host’s C++ std::hash to generate 128 distinct IDs with the same low 8 hash bits (one bucket in the 256-slot index). This forces the bounded construction fallback for this build. Reordered and changed-membership reports exactly match portable; duplicate keys are rejected by native and the public error matches portable. The key-set hash and report hashes are in the control JSON. No hash value is accepted as evidence of equality.

## Reproduction

Build both extensions separately with identical flags; use the candidate wrapper and the earlier pinned fixture setup.

```sh
python -m lab.formats.native_ab --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --dense-matrix --trials 24
python -m lab.formats.native_ab --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --same-length-matrix --trials 24
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 7
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 7 --membership
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 7 --repeated
python -m lab.formats.native_memory --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 7 --unicode-lines
python -m lab.formats.native_xlsx_control --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --trials 12
python -m lab.formats.native_rank_collision --candidate /path/to/candidate/_scan.so
```

Local suite: 185 native tests passed; 157 portable tests passed, 28 native-only skips. The additional rank test covers 2,048 shuffled Unicode keys, a key in the middle of the record, exact full report parity, missing/added keys with equal and unequal row counts, duplicate rejection, and a two-column schema. Compiler resource exhaustion prevented two proposed ordered-fast-path variants from being built; they are not part of this candidate or its performance claims. CI and independent review remain separate gates.
