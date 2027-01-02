# Actual Arrow IPC file verification — experimental, not production

Two ZSTD-compressed IPC files of 100,000,000 rows each, shuffled composite
UTF-8/int64 keys, decimal128 exact totals and tolerance, nullable Boolean,
removed/added columns, and controlled missing/added rows. Independent
arithmetic oracle checks report, counts and first 5,000 ordered findings.
Original-container SHA-256 and logical Arrow batch hashes are distinct.
Each job records elapsed time, process lifetime peak RSS in bytes, logical
temporary IPC bytes, compressed input sizes, and cleans scratch on success
or controlled failure. Lifetime RSS includes preparation in self-generated
runs; rivals are fresh processes with preparation excluded. Logical spill
is not filesystem allocated blocks. The inputs are synthetic trusted files;
not a claim of hardening against concurrent hostile writers or all schemas.

Three OS tests and a separate single-CPU Linux full-report comparator
against bounded native Polars/DuckDB/pandas adapters, with shared exact
partition stage. These are equivalent adapters, not proof of a globally
optimal rival implementation. All failures and timings are retained as job
logs/artifacts; no performance pass is inferred from oracle success.
The 100M jobs run once; no statistical speed claim from them.

Locally: install pinned versions in workflow, then
`PYTHONPATH=. python lab/arrow-file/test_file_controls.py` and
`python lab/arrow-file/run_rivals.py --rows 1000000 --buckets 8 --output evidence`.
This is a draft lab; no production integration or merge.
