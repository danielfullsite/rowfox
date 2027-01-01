# Beyond comparing two tables

All new checks go inside the existing reviewed contract format:
`{"version":1,"checks":[...]}`. Only relative files beneath the contract
folder are read; no commands, network, formulas, macros, or executable policy.

## Edit exactly the approved cell(s)

```json
{
  "id":"approved-price",
  "kind":"edit",
  "source":"before.csv",
  "source_sha256":"<independently-reviewed-source-digest>",
  "candidate":"after.csv",
  "key":"id",
  "numeric":["price"],
  "changes":[{"row":"A","field":"price","before":"10.00","after":"12.00"}]
}
```

Before must match original source; after must specify a real change. A missing
approved change fails, as does an unrelated changed value, missing row, added
row or column change. Duplicates are invalid. Key changes, add/delete
authorizations, transformations across arbitrary schemas and SQL transactions
are not implemented. The expected comparison is source-derived, not a second
unreviewed file.

## Nested JSON output

```json
{
  "id":"metadata",
  "kind":"json",
  "candidate":"delivery.json",
  "assertions":[
    {"pointer":"/review/status","op":"equals","value":"completed"},
    {"pointer":"/rows","op":"type","value":"array"},
    {"pointer":"/rows","op":"length","value":3},
    {"pointer":"/debug","op":"absent"}
  ]
}
```

Explicit RFC 6901-style pointers (empty pointer denotes root, ~0 and ~1
escapes, no wildcards). Duplicate fields and malformed JSON are invalid.
Equality is typed (true is not 1); numeric 1 and 1.0 are equivalent. Missing
is not null. JSON pointers and fields can be redacted. No entire JSON Schema
implementation, semantic judgment or arbitrary code.

## Artifact rules

```json
{
  "id":"summary",
  "kind":"artifact",
  "candidate":"report.md",
  "rules":{"min_bytes":30,"max_bytes":100000,"contains":["# Summary"],"not_contains":["TODO"]}
}
```

Rules may include an exact known SHA-256, byte bounds, and literal UTF-8
substrings. A missing file returns INVALID, never PASS. For binary artifacts,
fingerprint/size are supported; report meaning, PDF layout, screenshots or
formula evaluation are not. The declared checks are not a substitute for
human content review.

## CI and receipt

```sh
rowfox check approved.json --contract-sha256 "$APPROVED_PIN" --receipt receipt.json --junit checks.xml
rowfox replay approved.json receipt.json --contract-sha256 "$APPROVED_PIN"
```

New outputs use exclusive creation, never overwrite; JUnit contains IDs and
statuses, and no underlying values (use --redact to mask check IDs).
An INVALID manifest yields exit 2 rather than a fake successful JUnit report.
Versioned receipts must be replayed using the exact engine version that produced
them. A SHA-256 pinned by the agent itself is not independent user approval.

## Verify converted Markdown directly

```json
{
  "id":"converted-table",
  "kind":"markdown",
  "source":"source.xlsx",
  "source_sha256":"<reviewed-digest>",
  "source_sheet":"Sheet",
  "candidate":"converted.md",
  "key":"id",
  "numeric":["amount"],
  "table_index":1
}
```

Use `"ordered":true` **instead** of key only if positional mapping is intentional.
Use `"blank_as_empty":true` only if a source null and empty rendered text
are intentionally equivalent. Exact scientific-notation numeric representations
are normalized in declared columns within the core decimal bounds; no rounding.
Only explicitly delimited simple pipe tables are supported. Surrounding prose
is not checked. Fences, malformed row widths, duplicate headers, multiple
tables without a selection, and unsupported formatting fail closed.

## Composite key deliveries

Use `"key":["store","invoice"]` for compare, Markdown or approved-edit checks. In edits, use `"row":["store-value","invoice-value"]` in the exact declared key order. A key component may not be edited or numeric-normalized.
