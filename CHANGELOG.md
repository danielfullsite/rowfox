# Changelog

## 0.7.8
- Compare dense inline-text workbooks by key without building dictionaries for every cell. Check complete row and cell coordinates and preserve the regular openpyxl reader for other layouts.
- Compare flat JSON text directly, including reorders and large changes. Reuse only byte-identical validated sections and keep the complete diagnostic counts.
- Exercise native Excel parity and JSON truncation, malformed inputs, and reordered keys in CI.

## 0.7.7
- Compare JSON files with a native paired reader. Reuse matching objects only after full byte equality and schema checks. Retain separate file hashes and independent key validation.
- Read dense inline-text Excel sheets faster. Reject duplicate archive entries and ambiguous cell coordinates. Other layouts use the portable reader.
- Add automatic cross-format CI checks, 200 randomized JSON comparisons and source archive test fixtures.

## 0.7.6
- Accelerate single-key text comparisons across unordered UTF-8 CSV exports, including doubled quotes in single-line value cells. Preserve the portable reader for unsupported layouts.
- Add 150 seeded parity cases and reproducible comparisons across twelve historical CSV files.

## 0.7.5
- Native gate accepts 1–8 exact ASCII key components without concatenation or floating-point coercion, including arbitrarily reordered ordinary and simple-quoted rows with UTF-8 value fields.
- Bounded hash probing and exact tuple sorting fallback; malformed, duplicate or blank keys and incomplete checks cannot pass. Complex quotes, embedded newlines and Unicode keys/headers still delegate to the portable parser.
- Added 1,500 deterministic new differential cases, including composite keys, disordered UTF-8, precision, collisions and malformed data, plus MCP/CLI controls.
- Planned native-wheel publication uses the immutable approved release sdist SHA-256 and includes PyPI publish attestations.

## 0.7.4
- Fix third-party skill discovery: a lowercase bundled skill document conflicted with the canonical `skills/rowfox/SKILL.md`. Package the internal resource under a distinct .txt name.
- Add a verified one-command Git-source demo and explicit project skill installation.

## 0.7.3
- Bounded exact flat-key index for nonmonotone ASCII tables; use full key equality, fall back to deterministic sort on long probe chains, reverse strictly descending keys.
- Large native scans validate both inputs in parallel and compare disordered keys with up to four worker threads. Additional seeded and collision controls.
- Read-only XLSX mechanical integrity across all supported declared worksheets, including hidden sheets. No formula recalculation; REVIEW blocks delivery acceptance. Optional values-only policy refuses unverified formulas. CLI, reviewed contract and redacted MCP support.

## 0.7.2
- Native paired scan for simple quoted/UTF-8 files with aligned strictly ordered ASCII keys; full UTF-8 scalar validation without allocating a decoded copy. Complex syntax falls back to Python.
- Portable paired scan and bounded decimal cache for aligned files, preserving count/status semantics and limits.
- 32 previous comparison controls and 500 additional differential controls preserved; independent DuckDB/Andon comparisons documented.

## 0.7.1
- Scan aligned, ordered CSV pairs without building key indexes. Fall back on reordered inputs.
- Support repeated key columns in gate and gate_files through the Python parser.
- [Reproduce the launch measurements](lab/LAUNCH.md).

## 0.7.0 — private release candidate
- Native composite keys across CLI, checked contracts, drafts, Markdown, approved edits and the MCP table comparator; no concatenation collisions.
- Report requests preflight all destinations; ordinary write failures roll back newly created outputs without overwriting existing reports.
- Composite row findings are ordered arrays and existing single-key findings retain their original shape. Receipts remain engine-version pinned; replay older receipts with the original engine.
- Browser playground and high-scale gate remain single-key CSV.

## 0.6.0 — private release candidate
- Exact CSV/TSV gate, optional C++17 scanner and read-only MCP gate_files.
- Reproducible warm-process scale tests, correctness and pilot scoring.
- Detailed compare and reviewed contract limits remain unchanged. Replay prior receipts with the engine version that created them.

## 0.5.0 — private release candidate
- Streaming decimal totals, bounded numeric cache and 5,000-diagnostic cap with exact total findings and changed-row counts.
- 32/32 whole-result regression against 0.4, separate 12,000-finding stress control.
- Actual comparative benchmark across pandas, DataComPy, daff, DuckDB and csv-diff, including repeated and high-cardinality 45k profiles.
- Local read-only inspect command, schema scope examples and private pilot protocol.
- Ordinary 0.4 receipts replay with the original 0.4 engine; version pin remains strict.

## Unreleased
- ReportRift is now Rowfox. The old commands remain available. Receipt schemas are unchanged.

## 0.4.0 — private release candidate
- Native Markdown pipe-table verification with explicit key or ordered mode,
  exact scientific notation, optional blank equivalence and source-pinned contracts.
- Directly tested actual MarkItDown 0.1.10 outputs: two public defects fail,
  faithful and equivalent formatting controls pass without CSV extraction.
- Strict table boundaries and scoped plain-cell parsing; arbitrary rendered Markdown is not certified.

## 0.3.0 — private release candidate
- Reviewed contracts now cover approved keyed cell edits, typed nested JSON
  pointers and explicit file rules, in addition to equivalent exports, grouped
  totals and numeric report claims.
- JUnit XML for completed contracts; opt-in project skill installer for Codex
  and Claude. No global settings or automatic registration.
- Seven reproducible hypothetical approved-edit cases on 1,461 historical NOAA
  observations. Re-executed the 18-case comparison and external issue
  reproductions unchanged.
- Strict bounds for JSON decimals; native MCP adapter exercises new contract
  check types and its redacted/hidden-path controls.
- Version-specific receipts: replay 0.2 receipts with 0.2; new 0.3 receipts
  require 0.3. No automatic migration or weaker comparison.
- No package registry publication, hosted CI certification or native client
  invocation certification yet.

## 0.2.0 — private release candidate
- Reviewed manifests, exact source pins, grouped comparisons, receipts and
  replay; optional read-only MCP over stdio; local CSV playground.
- Benchmark on real NOAA-derived rows against csv-diff and custom pandas,
  plus independent reproductions of two public parser/diff issues.
