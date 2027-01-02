# Experimental scale API — original text-only milestone

For the expanded exact numeric and variable-schema scope on this integration branch, see [scale_numeric](../scale_numeric/README.md) and [distribution evidence](../scale_distributions/README.md). The historical first-stage scope below describes PR #36, not the current expanded worker.

No existing comparison, gate, CLI option, MCP API or default wheel is replaced.
The new explicit `compare --scale-scratch DIR` route is scoped to exact UTF-8
CSV text, identical ordered headers, one to eight key columns, up to 100M rows
per side subject to partition/disk/field/record limits. It returns the existing
`reportrift.compare.v1` report, including exact counts, SHA256, findings ordered
as in the reference, and the standard 5,000 finding cap. Unsupported numeric,
tolerance, redaction, sheet, schema, format and resource cases fail closed.
Use ordinary compare for existing capabilities; large unsupported cases remain
unsupported, not silently evaluated against a weaker contract.

The Linux C++ worker is compiled only when explicitly requested and needs
OpenSSL development headers. The default build is unaffected. The worker runs
under Python isolated mode, uses pinned regular-file descriptors instead of
reopening user paths, checks file identity and timestamps, and runs in an
invocation-private scratch directory. The parent removes the temporary directory
on ordinary errors and timeout. Worker address space is limited to 512 MiB,
file size to 128 MiB, findings payload to 16 MiB, and execution to 30 minutes.
Native limits: 8 GiB aggregate spill, 256 MiB reserve, 2,048 partitions,
32 MiB and 100,000 rows per partition, 1 MiB records, 128 KiB fields, no bare CR
record separators. Large/skewed inputs may be rejected. No universal or
adversarial concurrent-mutation guarantee is claimed. Linux only.

## Reproduce without a network or paid service

From the repository root, with C++17, OpenSSL headers and Python 3.11+:

```sh
ROWFOX_SCALE_EXPERIMENTAL=1 python setup.py build_ext --inplace
g++ -O3 -std=c++17 lab/scale_api/fixture.cpp -o /tmp/rowfox-scale-fixture
python -m unittest discover -s tests -p test_scale.py -v
PYTHONPATH=. python lab/scale_api/verify.py --rows 1000000 --fixture /tmp/rowfox-scale-fixture --scratch /tmp --output /tmp/rowfox-scale-1m.json
PYTHONPATH=. python lab/scale_api/verify.py --rows 100000000 --fixture /tmp/rowfox-scale-fixture --scratch /tmp --output /tmp/rowfox-scale-100m.json
```

Use a scratch location with at least 7 GiB free for the 100M fixture.
The fixture validates all IDs and text independently of the comparison engine;
its generator and oracle share the same fixture formula. Exact first 5,000
findings and full counts/hashes are verified. Compare wall time excludes fixture
generation, independent oracle and surrounding hashing. The result status FAIL
is expected: the candidate contains known differences. This is local technical
evidence, not an independent developer reproduction or a production release.

## Local observed evidence

- 1,000,000 rows/file: 10,310 exact changes; standard report and all oracle checks passed.
- 100,000,000 rows/file (200,000,000 total): 1,030,928 exact changes;
  252.6555 s API comparison wall time, no missing/added keys, exact first 5,000
  findings and SHA256 hashes matched the prior fixture; no temporary-directory residue.
- The full local suite (191 total tests in the local suite, including four
  scale tests) passed. A pure Python wheel was built and contains no native
  binary. The platform/optional-worker gate was explicitly restricted to Linux
  with Python 3.11+ after the run started; the tested Python 3.12 behavior is unchanged.
- No cross-platform CI, security review, numeric or different-header scale
  parity, or external reproduction is certified. This is a draft opt-in integration.
