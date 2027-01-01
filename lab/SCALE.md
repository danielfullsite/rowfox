# Rowfox file gate • release candidate 0.6

**Question.** With Python libraries loaded, how long does a local keyed
file acceptance decision take when both inputs are reread every time?
The new gate counts changed, matched, added and missing rows, checks
columns, and hashes both inputs. The pandas adapters return status only.
This is not an in-memory DataFrame microbenchmark. Do not transfer these
numbers to the detailed `compare` command, receipts, quoted inputs or other hardware.

## Primary comparison

| Input | Decision | Gate ms | Strict pandas ms | Ratio | Peak MiB gate / pandas |
|---|---|---:|---:|---:|---:|
| 45,000 NOAA-derived | FAIL | 19.91 | 684.28 | 34.4× | 46 / 117 |
| 2,000,000 NOAA-derived | PASS | 880.42 | 41332.86 | 46.9× | 249 / 1858 |
| 1,038,240 EGM96 | FAIL | 320.90 | 12490.54 | 38.9× | 123 / 634 |

All times include parsing and validation. One new Linux x86_64 process per
tool and size, one untimed warm-up and three measured calls in that same
process. Wall clock via perf_counter_ns. RSS is the entire worker high-water
mark including imports and warm-up, not the parent generating the data.
No cache clearing, process pinning or controlled hardware isolation.
Single-threaded native code, GCC 14.2, Python 3.12.16, pandas 2.2.3.
The median ratio is pandas time divided by Rowfox time. Short runs are
descriptive. Re-run on your data. [All samples, hashes, file sizes and peak
RSS](scale-results.jsonl).

- 45,000: the same repeated NOAA fixture as the 0.5 lab with a single changed
  precipitation value. Current timings are independent of its published runs.
- 2,000,000: cycles of the [1,461 Seattle rows](data/README.md) with composite
  synthetic keys. Every hundredth precipitation value gains two trailing
  zeros. Expect PASS despite different bytes. These are stress rows, not
  two million distinct observations. [Seven further checks](stress-results.json)
  cover late changes, missing and extra rows, duplicates and malformed cells.
- 1,038,240: all 721 × 1,440 model cells in PROJ's egm96_15.gtx, exported
  at nine fractional places with a generated cell ID and latitude band.
  The candidate reverses the order and changes one height to 999.0.
  Expect FAIL with exactly one changed row. This is a geophysical model,
  not a set of individual sensor readings. The source file is not bundled.
  [Generator and pinned checksum](scale.py).

The pandas implementation is [0.5's strict adapter](competitive.py). It
parses CSV and normalizes exact decimals in Python before comparing sorted
DataFrames. Much of the cost comes from that adapter. This does not establish
an advantage over all possible pandas implementations. The C++ path validates
before skipping identical rows and avoids sorting keys already in order.
The decision policy is the same for these files, not necessarily all inputs.

## Second baseline and small files

[Alternate run](warm-duel.json) uses the original [read_csv + Decimal
validator](real_world.py), with independent width and duplicate checks.
It accepts a wider numeric syntax and is compared on the common fixtures.
The original 18 weather cases ran five times after warm-up with alternating
order. Median across 90 calls per tool was **0.720 ms vs 13.071 ms**.
For the 2M equivalent pair (same hashes), a warm-up and three interleaved
samples gave **1.040 s vs 20.670 s**. No conversion to float, process
startup, or candidate construction in the timed calls. The 32-case accuracy
run instead uses the stricter adapter above.

[32 designed cases](gate-accuracy.json) match all expected three-way
statuses for the native-enabled gate, forced Python gate, detailed Rowfox
and strict pandas adapter. This is a tie. It does not measure false accepts
in deployment. The 0.5 DataComPy, daff, DuckDB, Pandera and csv-diff
comparisons remain [historical](COMPETITIVE.md). No million-row results
for these tools are implied.

## Reproduction from the checkout

Use Linux, a C++17 compiler, setuptools 77+ and Python development headers.
The measured environment had roughly 10 GiB of RAM. Avoid concurrent benchmarks.

```sh
python -m pip install 'pandas==2.2.3' 'setuptools>=77'
python setup.py build_ext --inplace
python -m rowfox doctor
python -m lab.gate_accuracy
python -m lab.scale --grid /usr/share/proj/egm96_15.gtx
python -m lab.scale_stress
python -m lab.warm_duel
```

Omit --grid for the two NOAA-based pairs alone. The grid input used here
comes from the installed PROJ data directory. The runner verifies its bytes.
No files are uploaded. Only aggregates and synthetic controls belong in Git.
