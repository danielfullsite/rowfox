# Direct competitor: csv-reconcile

Tested 2027-01-01 against the exact [upstream commit](https://github.com/Quasarier/csv-reconcile/commit/da3654740c2c97c515d9caba1d9df9783c11062a), script Git blob `474a09fcdbd6a20c7442085a81f2d2395ed1ca99`. Rowfox 0.5 baseline commit `4249bdb99b0c889e09b8d11ef3d69c03ffdac475`. Both are local and work without runtime dependencies for CSV.

## The honest result

| Same 32 authored cases | Rowfox 0.5 | csv-reconcile |
|---|---:|---:|
| Correct accept/block | 32/32 | 32/32 |
| Unsafe passes | 0 | 0 |
| False alarms | 0 | 0 |
| Exact Rowfox-policy status | 32/32 | 30/32 |

The last two status differences are policy differences, not defects: extra header is INVALID upstream versus FAIL in Rowfox, and exponent syntax is permitted by upstream but excluded from Rowfox's plain-decimal CSV policy. Duplicate/blank key reports were mapped to INVALID for the comparison; normal upstream CLI exit 0 means completed, not a match.

Actual timings, same machine, Python 3.12.16, 45,000 rows and one changed numeric cell; one warm-up and five measured trials per tool/profile. Parsing + comparison with full reports, no process startup. Separate processes; source-derived synthetic scale.

| Profile | Rowfox median | csv-reconcile median | Ratio |
|---|---:|---:|---:|
| Repeated numeric values | 401.411 ms | 773.850 ms | 1.93x |
| High cardinality | 648.507 ms | 1,046.830 ms | 1.61x |

One-machine descriptive measurements, within Rowfox's explicit 50,000-row/16 MiB limit. Not a general speed guarantee.

## Where the competitor won at the tested 0.5 baseline

- Native composite keys: the same invoice ID in two stores is valid when keyed by store and invoice. The competitor passes the reordered two-row fixture; Rowfox 0.5 rejects single-key duplicates. Do not hide this with invented concatenated identifiers. A proper composite key was a concrete product gap. Rowfox 0.7 closes it through native ordered component keys; see the composite-key tests.
- The README documents skills.sh distribution and reports native demos in Codex, Copilot CLI and OpenCode. Rowfox has local Claude/Codex skill installation and MCP protocol evidence, not independently verified agent invocation.
- Broader decimal syntax and no comparable stated 50k-row cap are scope differences. Do not assume performance beyond tested scale.
- The upstream row comparison correctly detects offsetting cell changes. This example is category parity, not a moat.

## Where Rowfox is a different product

Rowfox's current independently scoped capability is a reviewed delivery contract: pin source bytes and rules before delivery, check CSV/TSV/JSON/XLSX and declared Markdown tables/claims, verify grouped totals, explicit authorized edits, metadata and other declared artifacts, then produce a replayable receipt. No claim of arbitrary prose or source truth.

Re-ran the existing NOAA-derived delivery test: 3/3 checks fail on wrong export, breakdown and report despite correct total; all 3 pass after repair, stale receipt is INVALID. Re-ran the authorized-change test: all 7/7 expected outcomes, including unchanged candidate rejected when an edit was required. A native CSV-only comparator cannot perform those additional checks directly; competent custom scripts can compose equivalent checks and must be a serious baseline.

**Launch positioning to validate:** Verify the AI's deliverable against its source and approved rules, not just its spreadsheet totals.

**Decision:** no claim of worldwide superiority. Keep the equal-total demonstration as an entry point, not the differentiator. Prioritize composite keys, documented native agent invocation, and blinded full-deliverable trials: 30 unseen cases across 5 teams, at least 30% faster median time-to-decision than manual/custom workflows, no additional unsafe passes/false alarms, and independent repeat use. No new external pilot or public release implied.

## Reproduce

Obtain and inspect the upstream script from the pinned commit above. Verify its Git blob before executing; the local harness checks the exact digest. No upstream code is bundled.

```sh
python -m lab.direct_competitor /path/to/reconcile.py
python -m lab.direct_competitor /path/to/reconcile.py rowfox repeated
python -m lab.direct_competitor /path/to/reconcile.py csv_reconcile repeated
python -m lab.direct_competitor /path/to/reconcile.py rowfox unique
python -m lab.direct_competitor /path/to/reconcile.py csv_reconcile unique
python -m lab.authorized_changes
python -m lab.delivery
```

[Machine-readable results](direct_competitor_results.json) · [Original competitive lab](COMPETITIVE.md).
