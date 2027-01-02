# README benchmark illustration

The airport-codes figure uses **every** adapter in the published release-wheel median record at [lab/history/v0.7.8-wheel.json](../../../lab/history/v0.7.8-wheel.json), rounded only for display. The source pair contains 86,638 and 86,669 rows; the chart labels the rounded size as 86k per file. It uses an unchanged linear time axis from zero, on a single Linux CPython 3.12 host, six samples per adapter. The underlying workload is scoped full-file reconciliation, not general-purpose parsing.

This is the largest of the six historical CSV pairs by row count, rather than the best speedup. The complete [benchmark index](../../../BENCHMARKS.md) retains all 14 measured release scenarios and their limitations. No experimental runtime or future release is represented.
