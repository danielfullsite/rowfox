# Generic disk-backed CSV reference — experimental

The 100-million-row native lab in main handles a fixed schema. This separate reference expands the exact comparison contract to arbitrary same-ordered headers, quoted UTF-8 CSV, embedded newlines, and one to eight explicit key columns. SQLite holds unique keys and exact payloads on disk. A sorted merge computes all row/cell counts plus the first 5,000 report findings, retaining byte hashes as evidence only.

**Observed:** 20,000 rows per file matched the existing in-memory reference's full report (composite key, Unicode, multiline/quoted data, membership changes, truncation). Negative controls for database page budget, row/input admission and duplicate key passed and cleaned scratch. One million rows per file completed in 20.045 s of verifier wall time, 64.766 MiB peak whole-process RSS including fixture generation, one changed cell per ten rows, exact first 5,000 findings and both input hashes checked against independent generated expectations. See `million.json`. No third-party validation.

Run from this directory with Python 3.12:
```sh
python run_million.py
# From a checkout with Rowfox installed:
python -m unittest -v test_generic_csv_reference
```

This is not a 100M generic production certification. SQLite's page-count limit is not a hard scratch-directory quota; Python's CSV reader can allocate large physical lines, stable local files are assumed (before/after digests do not prove transactional snapshot isolation), and cancellation/recovery, per-comparison resource ceilings, performance against other disk engines, Windows/macOS, schema changes, numeric tolerances and redaction need further work. Unsupported paths must never be advertised as verified. Do not use this as a production replacement.
