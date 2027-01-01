# Independent issue reproductions

Two publicly reported problems, with actual released dependencies and the
ReportRift core. These are reproducer fixtures, not production data.

1. [csv-diff #31](https://github.com/simonw/csv-diff/issues/31) — duplicate
   key and a short row. The public fixture reproduced its misleading
   removed-column result on csv-diff 1.2. ReportRift rejects the malformed
   table. An independent identical-duplicate candidate gives an empty
   diff in csv-diff 1.2, but ReportRift returns INVALID. A clean unique-key
   candidate passes. The inspected upstream main commit
   [26903b7](https://github.com/simonw/csv-diff/blob/26903b74eefcd65be761810f51b0e55c033bde66/csv_diff/__init__.py)
   still uses a mapping by key; the executed comparator was version 1.2.
2. [pandas #33037](https://github.com/pandas-dev/pandas/issues/33037) — an
   overlong first CSV row. pandas 2.2.3 drops the extra value with
   `index_col=False` **and emits a ParserWarning** (not silent in this version).
   ReportRift treats this malformed file as INVALID; corrected input passes.

The original issues concern parsing/diff behavior, not AI benchmarks.
They matter to agent workflows because automated exports can appear valid
after ingestion and key-based comparison can mask duplicate records.
A gate must refuse to certify malformed input before the agent says done.

Run `python -m lab.upstream_cases` with the dependencies in [REAL_WORLD.md](REAL_WORLD.md).
[Observed outputs](upstream_cases_results.json).
We did not contact upstream, modify their code, or claim they adopted ReportRift.
