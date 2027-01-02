# Experimental exact numeric and variable-schema CSV scale

Stacked on the pinned native worker from PR #36. Opt-in Linux/Python 3.11+ only;
no new runtime dependencies or changes to the default comparison path.
The same public v1 report is returned.

## Try locally

```sh
ROWFOX_SCALE_EXPERIMENTAL=1 python setup.py build_ext --inplace
python -m rowfox compare source.csv candidate.csv --key id --numeric amount --tolerance 0.01 --scale-scratch /tmp --json
```

Composite identifiers, reordering, added/dropped columns, missing/added rows,
exact shared text, declared numeric tolerance and exact totals are supported.
Numeric columns must appear on both sides and cannot be keys. Plain decimal
syntax is limited to 60 integer and 30 fractional digits, as in the reference;
no floats, approximation, sampling or silent reduction in validation.
Redaction, XLSX and JSON scale are not supported by this opt-in worker.
The default engine remains unchanged. Existing resource and file-integrity
bounds still apply. Non-default Decimal rounding is rejected rather than
silently returning a different report.

## Reproduce

```sh
python -m unittest discover -s tests -p 'test_scale*.py' -v
g++ -O3 -std=c++17 lab/scale_numeric/fixture.cpp -o /tmp/rowfox-numeric-fixture
ulimit -n 64
PYTHONPATH=. python lab/scale_numeric/verify.py --rows 1000000 --fixture /tmp/rowfox-numeric-fixture --scratch /tmp --output /tmp/numeric-1m.json
PYTHONPATH=. python lab/scale_numeric/verify.py --rows 100000000 --fixture /tmp/rowfox-numeric-fixture --scratch /tmp --output /tmp/numeric-100m.json
```

Large tests need free local scratch space for generated inputs and spills.
The generator and verification program validate the entire fixture, all
unique IDs and raw rows; a separate formula oracle checks report fields,
exact decimal totals, all change counts, first 5,000 diagnostics and hashes.
The fixture and oracle share a deterministic mutation formula; this is
not an independent developer reproduction or evidence of arbitrary workload
performance. A correct result is report FAIL because the fixture deliberately
contains edits and two schema changes. The oracle itself must PASS.

The 1M, 10M and 100M rows-per-side runs passed on a single CPU with a 64-FD limit;
see the machine-specific proofs. The 100M comparison took 308.303 s, with 1,030,928 changed rows and 1,030,930 findings including two schema changes. The child RSS metric includes the fixture generator and is not a measurement of the isolated worker alone. This is an experimental candidate, not
a release or a claim of universal 100M-row support.
