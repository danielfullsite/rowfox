# Compact native Linux wheel research — not for distribution

Compared against the same published Rowfox 0.7.8 wheel and the DeepDiff 8.5.0 + orderly-set 5.5.0 wheel set from the Adoption Challenge. This local experiment recompiles the published source using GCC size optimization, LTO, section GC and hidden symbols. It excludes bundled C++ sources from the binary wheel and replaces the long metadata description with a short project link. Runtime features and dependency metadata are retained. The local Linux tag is intentional: it is **not manylinux certified**.

| Metric | Released Rowfox | Compact local candidate | DeepDiff adapter |
|---|---:|---:|---:|
| Wheel set bytes | 841463 | 90635 | 98180 |
| First failure median, 15 shuffled process trials (ms) | 80.38 | 77.77 | 98.50 |
| Small CSV verdicts | 22/22 | 22/22 byte-identical Rowfox JSON | 22/22 (Adoption Challenge) |
| Native gate at 100k rows per file, six paired trials (ms) | 130.60 | 133.74 | not measured |

The candidate is 7.68% smaller than the measured DeepDiff dependency set and 1.27x faster on this tiny integration-policy workload. It was 2.4% slower at the native 100k-row test, and has not passed the full release suite. Never overwrite or publish a same-version experimental wheel. No universal size or performance claim: DeepDiff is a general-purpose library, unlike the file-delivery CLI, and output content is not equivalent. The size advantage partly comes from the shorter distribution description and removal of source files, not solely compiler optimization.

To reproduce: on matching Linux x86_64 CPython 3.12 with wheel and GCC available, download the trusted native Rowfox 0.7.8 wheel, then run `python build_compact.py original.whl candidate-dir`. Install in a new venv and check native doctor and demo. Use the Adoption Challenge fixtures and adapters; raw local timing samples are included. Compiler versions and host ABI can change results. The candidate is intentionally isolated from the previously tested cross-platform strip-only optimization.

`measure.py ORIGINAL_VENV_PY COMPACT_VENV_PY DEEPDIFF_VENV_PY FIXTURE_DIR ADAPTER_CHECK_PY OUTPUT_DIR` reproduces both timing exercises using the adjacent Adoption Challenge adapter and materialized fixtures. On this host GCC was 14.2.0, Python 3.12.16. The new output directory must not exist.
