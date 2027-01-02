# JSON density sweep: full reports and count-only baselines

Base: Rowfox main at f2ebb71b5a96da257f8d9719a6908091a43b0243. Linux x86-64, Intel Xeon Platinum 8573C shared runner (9 reported CPUs), Python 3.12, GCC 14.2.0. Both final A/B builds were compiled with CFLAGS=-g0 CXXFLAGS=-g0 and the same setup.py flags. The first attempted build was killed; its stale result was discarded and is not in the evidence.

The fixed matrix covers 22 cases: two pinned historical CSV datasets converted to JSON, historical pairs and 0/1/10/50/100% of rows with all non-key fields edited, both ordered and seeded shuffled. Every iteration compares the complete reports to the portable oracle (including hashes, findings, counts, truncation and order). The count-only orjson adapter is checked for counts and hashes, and the full-report orjson adapter against the entire portable report. Neither adapter claims the full general validation of Rowfox (notably duplicate JSON object names). No external adoption is implied.

Reproduce with separate clean checkouts/builds and the existing pinned fixtures:

    CFLAGS=-g0 CXXFLAGS=-g0 python setup.py build_ext --inplace --force
    # Verify that a new native binary was successfully built in each checkout.
    python -m lab.formats.native_ab --baseline /path/to/base/_scan.so --candidate /path/to/candidate/_scan.so --dense-matrix --trials 24

Run in three independent processes. The runner rotates and reverses order, excludes one warmup, retains all elapsed samples, reports medians and p95. Identical native binaries are rejected.

## Results

- Source delimiter fusion and combined source/candidate fusion were exploratory failures: no reliable dense improvement; not applied to the engine. Their patches and exploratory measurements are retained.
- Inline tuple construction produced modest dense gains but regressed some sparse/unchanged workloads; rejected as a production candidate. Two matched-build runs are in dense-json-repeat-1/2; the earlier mixed-build pilot is exploratory only.
- Out-of-line tuple construction reuses a Python row key across findings and removes allocation logic from the hot loop. Three matched-build repeats are in dense-helper-repeat-1/2/3. Across the per-case medians of three repeats, the worst regression is about 3%; all 50% and 100% edit cases improve (0.8–12%). Individual runs are noisy and include larger regressions, so this is not a guarantee on other systems.
- S&P all-edited: median speedup over stable Rowfox 1.093x ordered and 1.086x shuffled. Full-report orjson adapter ratios 1.399x and 1.345x; count-only adapter 0.899x and 0.874x (Rowfox is slower when the competitor does less work).
- Finance VIX all-edited: 1.073x ordered, 1.028x shuffled over stable Rowfox. Full-report adapter ratios 4.039x and 2.727x. Count-only ratios 3.034x and 2.008x.
- No universal 3x claim. Source parse acceleration remains unresolved. These are warm-file, same-process local measurements, not an independent third-party benchmark or a memory test.

All four candidate patches are preserved under experiments; only the out-of-line helper is proposed for production. Report limits and validation are unchanged. CI on other OSes tests correctness, not these timing claims.
