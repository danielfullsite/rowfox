# A head-to-head, reproducible delivery gate

A measurable task: given an original table and an agent's purportedly equivalent
export, **accept an equivalent export, block a changed or invalid export**.
The approved rule uses a unique, nonempty date key, all columns, and exact
decimal equality for precipitation, maximum/minimum temperatures, and wind;
column and row order are irrelevant. A missing required numeric column is invalid.

**Data:** 1,461 public historical NOAA-derived observations, Seattle, 2012–2015.
[Provenance, bytes and license](data/README.md). Eighteen independently named,
deterministic candidate mutations/controls (4 equivalent; 7 changed; 7 invalid).
No claims about spontaneous AI errors, real production traffic, or a random sample.

| Tool & tested version | Correct gate decisions | Unsafe passes | False alarms | Exact three-way status |
|---|---:|---:|---:|---:|
| ReportRift 0.4.0 | 18/18 | 0/14 | 0/4 | 18/18 |
| [csv-diff 1.2](https://github.com/simonw/csv-diff) as a gate (diff empty = allow) | 13/18 | 4/14 | 1/4 | 10/18 |
| [pandas 2.2.3](https://pandas.pydata.org/docs/) + custom exact validator | 18/18 | 0/14 | 0/4 | 18/18 |

`csv-diff` is a legitimate literal diff tool, **not** a policy validator.
Its four silent accepts in this particular gate wrapper are duplicate identical
keys, duplicate conflicting keys (last row wins), an extra cell, and a duplicate
header; decimal spelling is one false alarm. It correctly detects valid row-level
changes. It was used with its documented public Python API and an explicit date
key; no code was modified. pandas is an intentionally strong baseline using
schema/row/key validation, exact Decimal values, sorted index and column alignment.
It ties ReportRift. The difference is ReportRift packages the policy, CLI status,
source-pinned contract and replayable receipt; the benchmark does **not** establish
an accuracy advantage over the custom pandas validator.

Reproduce in a dedicated environment from the source checkout:

```sh
python -m pip install 'csv-diff==1.2' 'pandas==2.2.3'
python -m lab.real_world > observed.json
```

ReportRift core has no third-party runtime dependency; the two packages above
are needed only for the benchmark. Compare `observed.json` with the committed
[case-by-case result](real_world_results.json). Python version may differ.
No timing/speed claims are made because startup, I/O, implementations and output
semantics differ. Full candidate generation and the pandas code are in
[real_world.py](real_world.py); the dataset's Git blob and SHA-256 are pinned.
