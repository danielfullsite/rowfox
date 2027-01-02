# Rowfox generalized Arrow lab (not production)
Experimental extension of the direct IPC prototype. No CSV conversion.
Exact UTF-8 and int64 single/composite identifiers (up to eight components),
decimal128 precision <=24 and scale <=12, nullable nonnumeric flat scalar
values, int64 and boolean columns, and exact numeric tolerances/totals.
Shared fields and keys require matching physical types. Null numeric values,
null/blank keys, floats, nested structures, unsupported decimal types and
excess resources do not pass. The current scope is trusted flat local Arrow
batch readers; resource admission and nested validation are not production
certified. CRC32 routes partitions only; full exact encoded keys determine
membership, including duplicates and collisions. Length-prefixed composite
keys are injective; report findings are sorted by individual textual key
components, not hash or concatenated rank.

## Try the integration decisions locally

Python 3.12 in a local checkout of the draft:
```sh
python -m pip install numpy==2.3.5 pyarrow==25.0.1 pandas==2.2.3 polars==1.31.0 duckdb==1.3.2
python lab/arrow-general/integration_example.py
```

This demonstrates actual Polars, DuckDB and pandas results, explicitly
adapted to a developer-approved Arrow schema, producing PASS for reordered
equivalent data and FAIL for a one-cent edit with the changed cell reported.
This is an internal demonstration, not external adoption or production
availability. It does not contact third-party repositories.

Reference tests and closed-form synthetic 100M-per-side oracle (at least 9
GiB free scratch recommended) run in standard public hosted CI on Linux,
Windows and macOS. Scope and hashes are attached to each result. No merge,
release, or security/production certification claim.
