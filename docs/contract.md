# Contract format (v1)

`reportrift check path/to/contract.json` reads a user-reviewed manifest, not code. It must contain exactly `version: 1` and a nonempty array `checks` (max 20). Check IDs are unique. All paths are relative to the manifest folder, existing, and constrained below it. Source SHA-256 is required; claim specification SHA-256 is required when applicable. An independent contract digest is optional at invocation, but necessary when you need to establish that the approved contract did not change.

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

CSV and TSV require a header and at least one data row. JSON requires a nonempty array of flat scalar objects with identical columns. Null does not equal empty string. Scalar strings are compared literally; numeric equivalence only applies to columns explicitly named with --numeric (repeat it for another column). Keys are case-sensitive and preserve leading zeros. Column and row order do not matter, but duplicate keys and duplicate headers are invalid. A changed column set is a failure. Tolerance is nonnegative, per-cell absolute difference; total equality is displayed separately (not a separate tolerance gate). Use explicit report count/sum checks if the total itself must independently match.

For XLSX, install the optional openpyxl adapter. Only a single worksheet at a time, explicit if several. Formulas, Excel error cells, datetime objects, encrypted/damaged workbooks and oversized inputs are unsupported. Number cells are converted through openpyxl, which may reflect binary floating-point representation; for accounting precision, prefer exported canonical decimal strings. No formula cache is interpreted and no workbook is opened in Excel. Do not pass untrusted files outside your normal sandbox.

Plain decimal values only: 60 integer and 30 fractional digits maximum, no exponent, percentage, locale separators, currency symbol, NaN, or blank. Input limit 16 MiB, 50,000 rows, 1,000 columns; XLSX expanded archive limit 64 MiB.

## Claim spec

Array of 1–100 objects with label and op. op count uses entire source row count; op sum requires column. Optional tolerance is plain decimal string. The report must contain exactly one plain line matching `label: value` starting at column one; missing, duplicated, or invalid labels fail. Other prose is not evaluated. To audit data grouped by segment, use separate authorized extracts and compare each; do not mistake full-table totals for grouped totals.
