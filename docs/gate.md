# Large CSV and TSV checks

Use `gate` when the rule is **preserve every row and value by key**.
This command returns counts and the two file digests. It does not approve
edits, evaluate a contract, compute totals, emit every difference, tolerate
numeric drift or certify semantic accuracy. For those other tasks use
`compare`, `check`, or the corresponding verifier with its own documented limits.

## Run it

Install the local checkout in a clean environment with Python 3.10+,
Python headers and a C++17 compiler. Run outside the source directory after
a regular install so the package in the checkout does not shadow the wheel.
For development, build in place with `python setup.py build_ext --inplace`.
On Linux, set `CC=gcc CXX=g++` if the configured compiler is unavailable.

```sh
python -m pip install .
rowfox doctor
rowfox gate source.csv export.csv --key order_id --numeric amount --json
```

From the checkout, try an exact small example with intentionally reordered
keys, columns and different decimal spellings:

```sh
python -m rowfox gate examples/source.csv examples/equivalent.csv --key id --numeric amount --json
python -m rowfox gate examples/source.csv examples/missing.csv --key id --numeric amount --json
```

Expect PASS (exit 0), then FAIL (exit 1, one missing and one changed row).
INVALID exits 2. Treat any other nonzero exit as an execution failure.
In CI allow only 0. Repeat `--numeric` for each numeric field. Preserve
leading zeros in IDs. A header-only file, missing declared numeric column,
duplicate or blank key, malformed row or invalid number anywhere blocks
acceptance. Added/missing ordinary columns are differences. Files with
no common value column cannot pass. Fields outside the numerical policy
are exact decoded strings. Negative zero equals zero. Exponents are invalid.

## Engine and boundaries

Repeat `--key store --key invoice` for up to eight key columns. MCP gate_files accepts a string or a list. Composite keys use exact component tuples in native unquoted or simple-quoted CSV/TSV (ASCII headers and key components; UTF-8 values supported). Escaped quotes, embedded newlines, or Unicode headers/keys fall back to the portable engine and its cell limit.


- Auto selects optional C++17 for unquoted ASCII CSV/TSV. It also accepts
  aligned and disordered simple-quoted/UTF-8 files with ASCII headers
  and keys, validating the full UTF-8 byte stream. Embedded newlines,
  Unicode keys or headers, and most escaped quotes fall back to Python's
  strict CSV reader. Ask for
  `--engine native` to require native execution or `--engine python` to
  force the portable implementation. Use `ROWFOX_PURE=1` at installation
  to opt out of native compilation. Check the result's engine field.
- Each file has a 512 MiB and 10 million record ceiling. Header limit 1,000
  fields. Default field limit 131,072 characters. The native composite scanner also caps key components at 40 million per file. The portable implementation has an additional 8 million cells per file limit; an aligned simple-quoted scan may fall through to the indexed native path when it reaches this threshold. These are rejection
  thresholds, not tested capacities or guarantees that a machine has enough RAM.
- For matching layouts with aligned, strictly increasing keys the native scanner validates both inputs in one paired scan after checking their encoding. Otherwise it indexes byte offsets and lengths,
  reverses strictly descending keys, and uses a bounded exact flat index for
  nonmonotone keys (full key bytes checked after hashing). Excessive probe
  chains and oversized indexes fall back to deterministic sorting. Large inputs
  may parse both files in parallel; disordered matching uses up to four workers.
  The native composite scanner indexes original key component offsets, mixes hashes only to locate candidates, and compares every component exactly; bounded probes fall back to sorted tuple comparison. Equal validated rows use a byte comparison when layouts agree. Different
  rows are compared field by field, stripping redundant decimal zeros without
  converting through floating point. Digests are computed for reporting only.
- Both files and any indices live in memory. Budget at least their combined
  size plus space for both growing index vectors (16 bytes per entry before
  spare capacity), plus bounded flat-key indexes (up to 32 MiB per index). Composite keys need an additional 8 bytes per key component before vector spare capacity, plus row records and optional sort order.
  Python fallback can use substantially more RAM. Use a
  resource-limited process and stable, immutable inputs. No snapshot across
  concurrent file writes is guaranteed. The native call holds the GIL.
  The portable engine uses a paired streaming CSV-reader scan on aligned files,
  with a bounded decimal cache; otherwise it uses an indexed comparison.
- The CLI, Python API and MCP tool never include raw cell values in a gate
  result. Counts and digests may still be sensitive. Keep the original
  root and file permissions narrow. Existing contract limits are unchanged.

### Single-key text files in this checkout

With no numeric columns, the native gate also handles doubled quotes in single-line value cells when both headers have the same field order and the headers and keys are ASCII without embedded quotes. It indexes records, sorts keys only when necessary and validates duplicates even among unmatched rows. Unsupported layouts use the other gate paths. See the [historical CSV benchmark](../lab/history/).
