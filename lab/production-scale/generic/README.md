# Generic disk-backed CSV reference — experimental

The 100-million-row native lab in main handles a fixed schema. This separate reference expands the exact comparison contract to arbitrary same-ordered headers, quoted UTF-8 CSV, embedded newlines, and one to eight explicit key columns. SQLite holds unique keys and exact payloads on disk. A sorted merge computes all row/cell counts plus the first 5,000 report findings, retaining byte hashes as evidence only.

**Observed:** 20,000 rows per file matched the existing in-memory reference's full report (composite key, Unicode, multiline/quoted data, membership changes, truncation). Negative controls cover database page budget, row/input admission, bounded logical records, scratch reserve and duplicate keys. Scratch is cleaned on normal exceptions. One million rows per file completed in 20.045 s in the earlier version; see million.json (RSS includes generation).

**New ten-million checkpoint:** separate verifier subprocess completed in 294.703 s, peak verifier RSS 53.055 MiB (Linux resource accounting). 10M rows on each side, fully seeded random permutation of candidate, exact composite keys, quoted UTF-8 multiline values, one million edits. Independently generated oracle checks all counts, exact first 5,000 findings, input hashes and scratch cleanup. Input sizes total 640,000,034 bytes. 4 GiB SQLite database ceiling; bounded record characters and scratch admission/reserve. Generator time and verifier time recorded separately. See ten-million.json and run_scale.py. No third-party execution.

Run from this directory with Python 3.12:
```sh
python run_scale.py --rows 10000000 --workdir .
# From a checkout with Rowfox installed:
python -m unittest -v test_generic_csv_reference
```

This is not a 100M generic production certification. SQLite's page-count limit is not a hard scratch-directory quota; the bounded reader limits physical and logical record characters but not total process RSS; stable local files are assumed (before/after digests do not prove transactional snapshot isolation). Cancellation/recovery, strict per-comparison resource ceilings, performance against disk engines, Windows/macOS, schema changes, numeric tolerances and redaction need further work. Do not use this as a production replacement.
