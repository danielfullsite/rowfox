# Contract format (v1)

`rowfox check path/to/contract.json` reads a user-reviewed manifest, not code. It must contain exactly `version: 1` and a nonempty array `checks` (max 20). Check IDs are unique. All paths are relative to the manifest folder, existing, and constrained below it. Source SHA-256 is required; claim specification SHA-256 is required when applicable. An independent contract digest is optional at invocation, but necessary when you need to establish that the approved contract did not change.

Compare check example:

```json
{"id":"rows","kind":"compare","source":"source.csv","source_sha256":"<reviewed source SHA-256>","candidate":"candidate.json","key":"id","numeric":["amount"],"tolerance":"0"}
```

Claims check example:

```json
{"id":"claims","kind":"claims","source":"source.csv","source_sha256":"<reviewed source SHA-256>","report":"report.md","spec":"claims.json","spec_sha256":"<reviewed spec SHA-256>"}
```

See the working [contract](../examples/contract.json) for real SHA-256 values. Compare supports optional source_sheet and candidate_sheet; claims supports source_sheet. File SHA-256 captures bytes read, not the truth of a source. No automatic approval, signature, or sandbox.

## Format details

CSV and TSV require a header and at least one data row. JSON requires a nonempty array of flat scalar objects with identical columns. Null does not equal empty string. Scalar strings are compared literally; numeric equivalence only applies to columns explicitly named with --numeric (repeat it for another column). Keys are case-sensitive and preserve leading zeros. For a composite key, repeat `--key store --key invoice` (up to eight distinct columns), or use `"key":["store","invoice"]` in a manifest. Components are kept as exact tuples, not concatenated; unique combinations are required even if individual columns repeat. Findings identify the ordered component array; redacted output hides components and column names. A single key keeps its prior string format. The browser playground supports one key. The gate accepts ASCII composite keys in native unquoted or simple-quoted CSV/TSV, including UTF-8 values; complex CSV syntax and Unicode keys use the portable engine. Column and row order do not matter, but duplicate keys and duplicate headers are invalid. A changed column set is a failure. Tolerance is nonnegative, per-cell absolute difference; total equality is displayed separately (not a separate tolerance gate). Use explicit report count/sum checks if the total itself must independently match.

For XLSX, install the optional openpyxl adapter. Only a single worksheet at a time, explicit if several. Formulas, Excel error cells, datetime objects, encrypted/damaged workbooks and oversized inputs are unsupported. Number cells are converted through openpyxl, which may reflect binary floating-point representation; for accounting precision, prefer exported canonical decimal strings. No formula cache is interpreted and no workbook is opened in Excel. Do not pass untrusted files outside your normal sandbox.

Plain decimal values only: 60 integer and 30 fractional digits maximum, no exponent, percentage, locale separators, currency symbol, NaN, or blank. Input limit 16 MiB, 50,000 rows, 1,000 columns; XLSX expanded archive limit 64 MiB.

## Claim spec

Array of 1–100 objects with label and op. op count uses entire source row count; op sum requires column. Optional tolerance is plain decimal string. The report must contain exactly one plain line matching `label: value` starting at column one; missing, duplicated, or invalid labels fail. Other prose is not evaluated. To audit data grouped by segment, use separate authorized extracts and compare each; do not mistake full-table totals for grouped totals.

## Group check

Fields: id, kind=group, source, source_sha256, candidate, by (array of 1–8 unique column names), amount (source numeric column), total (candidate numeric column); optional count (candidate integer count column), source_sheet, candidate_sheet, tolerance. Candidate must contain exactly the group columns and declared metric columns. The source may contain multiple rows per group; candidate may not. Missing groups, extra groups, and incorrect per-group totals/counts fail even if the global sum is identical. Blank groups or invalid counts are INVALID.

## Link delivered detail to delivered summary

An opt-in group link recomputes each summary group directly from the delivered detail, not from a second copy of the original source:

```json
{"id":"detail-to-summary","kind":"group_link","detail":"delivery.csv","summary":"totals.csv","by":["store"],"amount":"amount","total":"amount_total","count":"orders"}
```

Use it alongside a source-pinned compare or edit check on the detail and, where required, a source-pinned group check on the summary. A per-cell tolerance does not automatically constrain aggregate drift. A group link defaults to exact group totals and optional exact counts; explicitly supply a nonnegative `tolerance` only when the group-total policy allows it. It uses the group check's column, numeric, missing/extra/duplicate group, and count semantics. Use optional `detail_sheet` and `summary_sheet` for worksheets; the same workbook must name two different worksheets explicitly.

Both delivered artifact SHA-256 values are recorded in the group result (`source_sha256` is delivered detail; `candidate_sha256` is delivered summary). The result declares their relationship. For opt-in group links, digest observations of the same resolved linked files must agree across contract checks; a final bounded read also checks that each linked artifact still matches its observed digest. A changed file yields INVALID rather than a mixed-byte PASS; receipt replay checks both current digests. Old contracts are unchanged. This is not an atomic filesystem snapshot or lock: run against an isolated immutable delivery, not files being rewritten concurrently. A standalone link proves only declared internal consistency, not that the detail is complete, unique by row identity, or faithful to an approved source.

## Receipts

A receipt is deterministic JSON of the versioned result including hashes. `check --receipt PATH --contract-sha256 SHA` writes a new file only if the independently supplied pin matches. `replay CONTRACT RECEIPT --contract-sha256 SHA` recomputes against present bytes and rejects any difference, including harmless reordering (the candidate bytes changed). A reproduced FAIL remains FAIL; the receipt cannot be treated as signed, externally authenticated, or semantic proof. Keep the approved digest and verifier independent from the candidate-generating agent.

## Draft before the candidate exists

`rowfox draft original.csv future.csv --key id --numeric amount --out contract.json` validates the original source and writes an unapproved draft, without reading or creating future.csv. Source and candidate must be under the manifest folder. It never overwrites a contract. The returned digest should be stored by the reviewer and explicitly approved before the agent produces future.csv. A draft is not approval.

For larger CSV/TSV pairs, [gate](gate.md) has separate limits and semantics.
A gate success cannot substitute for this contract or create a replay receipt.

## Workbook integrity

A candidate-only check `{"id":"workbook","kind":"xlsx_integrity","candidate":"delivery.xlsx","require_no_formulas":true}` inspects all supported declared sheets. The optional boolean requires a values-only workbook; any formula yields REVIEW. REVIEW blocks overall PASS. [Full scope and limits](xlsx-integrity.md).
