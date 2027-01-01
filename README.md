<div align="center">

<img src="assets/logo.svg" width="88" alt="ReportRift logo"/>

# ReportRift

### Give your AI agent unit tests for its work.

**Same total. Different truth.** Catch missing rows, changed values and wrong report numbers before an AI agent says “done”.

Local • Open source • Python 3.10+ • No API keys • No runtime dependencies for CSV/TSV/JSON

[English](README.md) · [Español](docs/README.es.md) · [中文](docs/README.zh-CN.md) · [Agent skill](skills/reportrift/SKILL.md) · [Examples](examples/)

<img src="assets/demo.svg" width="840" alt="Actual synthetic demo: both totals are 200, but ReportRift flags a missing row and changed cell."/>

</div>

## Why?

An AI turns a sales CSV into a JSON file for another tool. It quietly drops an order worth 10 and increases another by 10. The reported total is still 200. A totals-only check is green.

ReportRift compares the records themselves, recomputes explicit report claims from the original table, and reports exactly which mechanical checks pass or fail. It works regardless of whether Claude Code, Codex, Cursor, a spreadsheet, or a human wrote the candidate file.

> **The idea:** a deliverable is not done until it meets a human-reviewed, executable contract. The AI can produce the deliverable; it does not get to silently redefine what counts as success.

## Try it in seconds

From this source checkout (Python 3.10+):

```sh
python -m reportrift demo
```

You will see the equal-total failure above, a corrected PASS, and a report with the correct revenue but the wrong order count. The demo runs entirely locally on invented data.

## Your data, your rules

| Input or check | What it can do today |
|---|---|
| CSV / TSV / flat JSON | Compare rows by explicit unique ID across formats, check column sets and values |
| XLSX (optional) | Compare values in a named worksheet; reject formulas/error cells rather than trust a cached calculation |
| Text / Markdown | Recompute declared `Label: decimal` lines from source counts and sums |
| Delivery contract | Run multiple checks against pinned source bytes; report contract and input hashes |
| JSON / terminal / HTML output | Machine-readable results and a local, human-readable report |

### 1 · Compare an export

```sh
python -m reportrift compare examples/source.csv examples/draft.json --key id --numeric amount
```

The exit code is **1**, even when revenue matches. Fix the lost row and changed amount:

```sh
python -m reportrift compare examples/source.csv examples/fixed.json --key id --numeric amount
```

The exit code is **0**. Row order doesn't matter; IDs do. Numeric fields opt into exact decimal comparison; by default all other values compare literally after scalar conversion.

### 2 · Check what your report claims

```sh
python -m reportrift claims examples/source.csv examples/report.md --spec examples/claims.json --json
```

The spec declares the exact labels and operations, e.g. `{"label":"Revenue","op":"sum","column":"amount"}`. In the report use one unambiguous line `Revenue: 200`. ReportRift does not infer claims from prose; it checks only what you explicitly declare.

### 3 · Make the contract portable

```sh
python -m reportrift check examples/contract.json --json
```

A contract pins the source data and the claim-spec SHA-256, then defines multiple checks. The contract itself can also be pinned using a digest obtained before delivery:

```sh
python -m reportrift check examples/contract.json --contract-sha256 <reviewed-64-character-digest> --json
```

The placeholder above is not a usable digest. Use a separately approved value. Do not let the same agent quietly regenerate the digest to excuse a changed source. See [the contract reference](docs/contract.md).

## Make it an agent skill

1. Install this local checkout with `python -m pip install .` in a dedicated environment, or use `python -m reportrift` from the checkout.
2. For Excel value-only support: `python -m pip install ".[xlsx]"`.
3. Copy the supplied [`skills/reportrift/`](skills/reportrift/) folder into a skills location your client documents (for example the project skills directory in Claude Code or a compatible client). It never modifies your agent's config or home directory automatically.
4. Example prompt: **“Make a delivery contract for this source file; show me the criteria for approval. Transform the data, run ReportRift against the approved contract, and report any discrepancies before saying done.”**

This skill is plain Markdown plus a CLI. It works in agents capable of executing local Python commands. Native registration in each named product was not tested. No model calls are made by ReportRift.

## Designed for privacy

The source and output are yours. We only read paths you explicitly pass, never scan your machine, execute code in files, follow embedded links, install anything automatically, or send results anywhere. Optional `--html <new-file.html>` writes a report (no overwrite), `--json` writes to stdout, `--redact` hides row keys, values and column names in results. Hashes and counts remain; they may still be sensitive. Review sharing separately.

`python -m reportrift doctor` reports adapter availability without writing files.

## What PASS means (and doesn't)

- **0 PASS**: the specific comparisons or declared claims matched under the stated tolerance.
- **1 FAIL**: a declared comparison/claim failed.
- **2 INVALID**: malformed, unsupported, inaccessible, ambiguous, or changed pinned input. Do not treat this as pass.

This is not a correctness proof for the AI, a secure execution environment, a financial audit, an OCR tool, or formula calculator. Wrong source data can produce a matching report. XLSX formulas are deliberately rejected (export reviewed values first). Locale-specific/grouped/currency numbers require explicit conversion to plain decimals. Artifacts outside the declared checks still need human review.

## Reproduce / contribute

```sh
python -m unittest discover -s tests -v
python -m reportrift demo
```

[XLSX setup and limitations](docs/contract.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Roadmap](docs/roadmap.md)

Thanks to the open-source ecosystem. Agent Reach inspired the distribution pattern (one CLI, one skill, immediate demo); data reconciliation and deterministic testing are well-established ideas. ReportRift is an independent implementation, not a fork or a claim to invent them.

MIT license.
