# Workbook integrity inspection

This is a separate mechanical inspection, not a change to Rowfox's existing
value-only XLSX comparison. The inspector reads standard transitional .xlsx
worksheet XML from one bounded byte snapshot. It needs no runtime package,
does not open Excel, make network requests, calculate formulas or rewrite files.

```sh
rowfox inspect-xlsx candidate.xlsx
rowfox inspect-xlsx candidate.xlsx --json --redact
rowfox inspect-xlsx candidate.xlsx --require-no-formulas --json
```

The optional MCP adapter exposes a read-only redacted `inspect_xlsx_integrity` tool within its configured root.

Use a reviewed delivery manifest with a candidate-only inspection check:

```json
{
  "version": 1,
  "checks": [
    {"id": "workbook", "kind": "xlsx_integrity", "candidate": "candidate.xlsx"}
  ]
}
```

Supply an independently approved contract SHA-256 to `rowfox check` if you
want a replayable receipt. Receipts bind the exact candidate workbook bytes.
The command exits 0 on PASS, 1 on FAIL or REVIEW and 2 on INVALID.
A REVIEW remains visible inside a delivery contract and blocks overall PASS.
Set `require_no_formulas: true` in this check (or CLI `--require-no-formulas`) when the deliverable must contain reviewed values only. Any formula then triggers REVIEW, even if a cached value exists.
Do not weaken or remove a check merely to make a report pass.

| Outcome | Meaning |
|---|---|
| FAIL | A stored error cell or unquoted broken-reference token in a formula. |
| REVIEW | Missing formula cache, unsupported formula structure, numeric-looking literal text, numeric literal between immediate formula neighbors, hidden sheet/row/column or external workbook reference/link. These are observations, not proof a workbook is wrong. |
| INVALID | Malformed, unsupported, incomplete, inaccessible or excessive workbook. |
| PASS | All declared supported worksheets read; no FAIL or REVIEW finding within this check's stated scope. |

Every declared worksheet (including hidden/very-hidden worksheets) is inspected.
Coverage includes worksheet count, cell elements, nonempty cells and formula/cache
counts. Formula caches are read as stored and **not verified**. A cached
formula result can be stale or wrong; a missing cache triggers REVIEW. A
missing-cache review may be raised by an empty formula result, depending on
how the workbook producer serializes it.

Numeric text is a review because leading-zero identifiers and intentional text
are common. A constant between adjacent formulas is only a possible interrupted
formula run, not proof of an overwritten cell. The conservative pattern does
not catch all possible overwritten formulas. External workbook links are not
followed. Sheet names can be redacted; values and formula text are not emitted.
Findings are capped at 100 displayed, with separate complete counts.

Limits: standard transitional UTF-8 .xlsx only, no macros or calculation support;
16 MiB input, 64 MiB uncompressed ZIP, at most 5,000 entries, 100 worksheets,
250,000 cell elements, 50,001 actual rows and 1,000 actual cell columns,
250,000 shared strings, bounded XML depth and node count. Alternate-content
branches, unsupported sheet types, missing relationship targets and empty total
coverage are INVALID rather than partial PASS. This is not a complete OOXML or
Excel validation engine; dimensions, styling, semantic formulas, charts,
worksheet permissions, execution risks and business logic are outside scope.

A standalone mechanical scan cannot tell whether a normal numeric literal was
changed incorrectly. Use existing `rowfox compare` against reviewed source
values (formula/error cells are still refused there). The new scan complements
that gate; neither substitutes for a trustworthy calculation engine.

Benchmark: `python -m lab.xlsx_integrity_duel` after installing the optional
fixture writer and making the independently inspected Andon source available on
PYTHONPATH. Example pinned Andon version:
[d6615790343e07dc4c5b28163a3d298e9e0c1608](https://github.com/gulmezeren2-byte/andon/commit/d6615790343e07dc4c5b28163a3d298e9e0c1608).
Both tools examine the same eight authored fixtures, no source truth asserted.
The intentionally stricter missing-cache policy is scope/acceptance policy, not
proof that either tool can calculate formulas.
