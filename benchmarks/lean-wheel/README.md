# Lean native wheel experiment

Reduces the existing Linux x86_64 CPython 3.12 Rowfox 0.7.8 wheel without editing comparison logic or changing its package version. Local experimental output only; **do not upload or overwrite the existing release**. A public release would require a new version, normal trusted build, full test matrix and review. Keep original symbol-bearing artifacts for debugging.

| Measurement | Original | Experimental |
|---|---:|---:|
| Wheel bytes | 841,463 | 143,248 |
| Native engine detected | yes | yes |
| Correct JSON verdicts and exit codes | 22/22 | 22/22 |
| Median compare from ten alternating pairs | 77.88 ms | 79.42 ms |
| Cold uvx demo, median of three offline trials | 0.442 s | 0.397 s |
| Cached uvx comparison, median of three trials | 0.172 s | 0.121 s |

The wheel is 82.98% smaller (5.87x). Every JSON report was identical byte-for-byte. The original and candidate also passed doctor and the five-part synthetic demo. Only the native extension and regenerated RECORD differ among ZIP file entries.
No significant performance improvement is claimed: sample size is small, file inputs are tiny, and the candidate's paired comparison median is slightly slower. The new wheel is still larger than DeepDiff's measured wheel set (98,180 bytes); standard Python needs no additional wheel. The offline uvx test has a preinstalled Python and uv and predownloaded wheels; it is not a measurement of installation from the public internet or human adoption. Neither macOS, Windows, optional Excel packages, release provenance nor large-file performance are certified here.

## Reproduce

Install wheel and uv on Linux. Fetch the pinned published wheel, generate the adjacent Adoption Challenge fixtures, and run:

```sh
python -m pip download --only-binary=:all: --no-deps --dest original rowfox==0.7.8
python -c "import sys; from pathlib import Path; sys.path.insert(0,'../adoption-challenge'); from fixtures import create; create(Path('fixtures'))"
python lean_wheel.py original/*.whl candidate
python verify.py original/*.whl candidate/*.whl fixtures new-results.json
python measure_uvx.py original candidate fixtures new-uvx-results.json
```

Use the same wheel platform and verify the original SHA-256 against results.json before comparing. The strip helper refuses to overwrite files or change wheel names; wheel pack regenerates RECORD. The fixed observation files include all trials.

## Self-service adoption

The **published** 0.7.8 wheel (not the experimental candidate) already supports the following:

1. Try without project changes: `uvx rowfox==0.7.8 demo`. With uv installed this is one command, and the local offline trial median was 0.442 seconds.
2. Inspect your own approved file: `uvx rowfox==0.7.8 inspect approved.csv`. Review unique-key suggestions. Then `uvx rowfox==0.7.8 compare approved.csv delivered.csv --key id --numeric amount`. Select actual columns yourself; do not assume numeric identifiers should use decimal comparison.
3. Use the [workflow builder](https://danielfullsite.github.io/rowfox/workflow.html) to generate a CI check, with a reviewed baseline from a trusted ref. The [Action documentation](../../docs/action.md) describes the configuration. Enable the check as required only after project-owner review.

Next independently measure time from finding Rowfox to a correct first failure, own data check, and a passing/failing CI workflow; report failures and repeat use, not just stars.
