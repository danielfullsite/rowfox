# Reproduce the 0.7.1 gate timing

From the repository root with Linux, Python 3.12, headers and a C++17 compiler:

```sh
python -m pip install 'pandas==2.2.3' 'setuptools>=77'
python setup.py build_ext --inplace
python -m lab.warm_duel
python -m lab.gate_accuracy
python -m lab.scale_stress
```

Compare the [recorded times in milliseconds and SHA-256 values](launch-duel.json).
The [runner](warm_duel.py) alternates method order after a warm-up, checks expected statuses, and reports wall time. Both methods read both files each time. Imports and fixture preparation are excluded. No cache flush or CPU isolation.

- Weather runs cover 18 designed cases five times each on [Seattle data](data/README.md).
- Expanded runs time one equivalent pair three times. Generated ordered IDs distinguish repetitions of 1,461 rows. Every hundredth row has a different decimal spelling. Both files are about 80 MB. This favorable layout lets the native gate scan aligned rows without an index. It also calculates two digests and counts.
- [The custom pandas validator](real_world.py) prechecks structure with csv.reader, reads strings with pandas, validates keys, converts four columns to Decimal and sorts before equality. This includes a second read and Python overhead. It is neither a bare read_csv benchmark nor a best possible pandas implementation.

Correctness is a separate test. The [32 controls](gate-accuracy.json) tie the strict adapter. [Seven large mutations and controls](stress-results.json) exercise late changes and invalid inputs. The [0.6 measurements](SCALE.md) include independent EGM96 data and a different strict adapter. No timing here applies to reviewed contracts, full findings or multi-column keys.

For transparency, the [pre-merge development run](premerge-duel.json) on the same expanded pair measured 535 ms vs 18.82 s. The README uses the later integrated build. Run-to-run variability matters.
