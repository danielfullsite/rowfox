<!-- mcp-name: io.github.danielfullsite/rowfox -->

<p align="center">
  <a href="https://danielfullsite.github.io/rowfox/playground.html#workspace"><img src="assets/brand/wordmark-light.png" alt="Rowfox" width="320"></a>
</p>

<div align="center">

**Catch wrong rows, even when totals match.**

Deterministic verification for AI-generated CSV, JSON, Excel and Markdown. Local-first.

[![PyPI](https://img.shields.io/pypi/v/rowfox?color=ff4b0b)](https://pypi.org/project/rowfox/) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](pyproject.toml) [![License](https://img.shields.io/github/license/danielfullsite/rowfox)](LICENSE) [![Tests](https://github.com/danielfullsite/rowfox/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/danielfullsite/rowfox/actions/workflows/tests.yml)

[**Try in your browser**](https://danielfullsite.github.io/rowfox/playground.html#workspace) · [Quickstart](#quickstart) · [Benchmark evidence](https://danielfullsite.github.io/rowfox/performance.html)

[Your files](docs/first-check.md) · [GitHub Action](https://danielfullsite.github.io/rowfox/workflow.html) · [MCP](docs/mcp.md)

[Español](docs/README.es.md) · [中文](docs/README.zh-CN.md)

</div>

## Quickstart

**See a wrong export fail in one command.** With [uv](https://docs.astral.sh/uv/) installed:

```sh
uvx rowfox==0.7.8 demo
```

Python 3.10+ · No API keys · Zero runtime dependencies for CSV, TSV and JSON.

## Same total. Wrong rows.

| ID | Approved | Delivered |
| :--- | ---: | ---: |
| A | 100 | 100 |
| B | 90 | **10** |
| C | 10 | **90** |
| Total | 200 | 200 |

**FAIL — two changed rows.** Matching totals do not prove matching data. Rowfox checks the actual IDs and values; [reproduce the example](#reproduce-the-swap).

## Check your own files

[Use your CSVs in the browser](https://danielfullsite.github.io/rowfox/playground.html#workspace) or replace the paths and column names with yours:

```sh
uvx rowfox==0.7.8 compare approved.csv delivered.csv --key id --numeric amount
```

The independently reviewed file is the baseline. Numeric comparison is opt-in for the named columns; other values are compared literally. A changed value, missing or extra row fails the check; malformed or unsupported input is INVALID.

| I want to… | Start here |
| --- | --- |
| Verify two local files | [First-check guide](docs/first-check.md) · [CSV playground](https://danielfullsite.github.io/rowfox/playground.html#workspace) |
| Review an agent's finished deliverable | [Pinned contract](docs/contract.md) · [Agent skill](#make-it-an-agent-skill) · [MCP](docs/mcp.md) |
| Prevent a wrong export from merging | [GitHub Action](docs/action.md) · [Workflow builder](https://danielfullsite.github.io/rowfox/workflow.html) |
| Audit speed and correctness | [Benchmark index and remaining gaps](BENCHMARKS.md) · [Competitor scope](docs/competition.md) |

## Performance

[**Explore all benchmarks interactively →**](https://danielfullsite.github.io/rowfox/performance.html) · [Methodology and raw samples](BENCHMARKS.md)

From a checkout, verify the published summaries against the committed raw samples (no downloads or new timing runs):

```sh
python web/verify-release-evidence.py
```

[Reproduce the actual timed historical CSV benchmark](lab/history/#reproduce-from-this-checkout) with its pinned dependencies and data. [Repository experience audit and measurement protocol](docs/repository-experience.md).

<p align="center">
  <a href="lab/history/v0.7.8-wheel.json">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/brand/benchmarks/airport-csv-dark.png">
      <img src="assets/brand/benchmarks/airport-csv-light.png" alt="Airport CSV reconciliation medians: Rowfox 77.9 ms, Polars 134.7 ms, DataComPy 206.1 ms, DuckDB 247.1 ms, pandas 674.3 ms, csv-diff 898.4 ms. Six runs per adapter." width="760">
    </picture>
  </a>
</p>

Three facts about the [published 0.7.8 wheel benchmark](BENCHMARKS.md): **14/14 lowest medians**, **7/14 above 3×**, and seven still below 3×. One Linux host; scoped full-file reconciliation, not a universal data-engine ranking. [All 14 results and limitations](BENCHMARKS.md) · [120-case benchmark and raw samples](lab/world-benchmark/).

## Reproduce the swap

The total, number of rows and set of values all match. The export is still wrong. This is a reproducible, synthetic example — [try it with your own CSVs](https://danielfullsite.github.io/rowfox/playground.html#workspace), locally in your browser.

[**Take the 10-second challenge**](https://danielfullsite.github.io/rowfox/swap/) · [**AI Spreadsheet Olympics**](https://danielfullsite.github.io/rowfox/olympics/) — three local models, 24 cases; [all 72 answers](docs/olympics/).

<details>
<summary><strong>Reveal the two errors and reproduce the check</strong></summary>

The files have the same IDs, row count, amounts and total. B lost 80 and C gained 80. Sorting the amounts hides the swap. Matching on ID exposes it.

From the [repository root](./) with Python 3.10+ installed, run the following command. Exit code 1 means Rowfox found differences.

```sh
python -m rowfox compare examples/swap/source.csv examples/swap/export.csv --key id --numeric amount
```

```text
Rowfox FAIL
Rows: source 3 | candidate 3 | matched 3
Missing: 0 | added: 0 | changed: 2
Total "amount": 200 -> 200 (same)
  CHANGED_CELL row="B" field="amount" expected="90" actual="10"
  CHANGED_CELL row="C" field="amount" expected="10" actual="90"
```

Now try the [corrected export](examples/swap/fixed.csv). The rows are still out of order. This time the amounts belong to the right IDs and the command exits with 0.

```sh
python -m rowfox compare examples/swap/source.csv examples/swap/fixed.csv --key id --numeric amount
```

**Run all 36 combinations.** Six assignments of the amounts × six row orders. The six exports that preserve the ID mapping pass. The other 30 fail.

```sh
python examples/swap/verify.py
```

[Source](examples/swap/source.csv) · [Swapped export](examples/swap/export.csv) · [Corrected export](examples/swap/fixed.csv)

</details>

![Abridged swap check. The export has two changes and fails. The corrected file passes.](assets/terminal.svg)

### Real reported failures

Two [public MarkItDown conversion issues](lab/MARKITDOWN.md) were independently reproduced using the actual converter: numeric precision loss and collapsed NA/NULL/blank values. Rowfox rejected both changed outputs and accepted faithful controls. This is reproduction evidence, not upstream adoption.

### See it in action

[Open the live CSV playground](https://danielfullsite.github.io/rowfox/playground.html#workspace) · [Try the workflow builder](https://danielfullsite.github.io/rowfox/workflow.html) · [Take the 10-second challenge](https://danielfullsite.github.io/rowfox/swap/).

The demo below checks the same three rows with identical totals. The swapped export fails; the corrected export passes. Captures adapt to browser width and color scheme.

<p align="center">
  <a href="https://danielfullsite.github.io/rowfox/playground.html#workspace">
    <picture>
      <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/brand/launch/demo-mobile-dark.gif">
      <source media="(max-width: 600px)" srcset="assets/brand/launch/demo-mobile-light.gif">
      <source media="(prefers-color-scheme: dark)" srcset="assets/brand/launch/demo-fail-pass.gif">
      <img src="assets/brand/launch/demo-desktop-light.gif" alt="Actual Rowfox playground: FAIL on swapped amounts, PASS after correction" width="760">
    </picture>
  </a>
</p>

<details>
<summary>Static desktop captures (FAIL and PASS)</summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/screenshots/playground-desktop-dark-fail.png">
    <img src="assets/brand/screenshots/playground-desktop-light-fail.png" alt="Actual Rowfox playground: FAIL, two changed rows despite identical totals" width="760">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/screenshots/playground-desktop-dark-pass.png">
    <img src="assets/brand/screenshots/playground-desktop-light-pass.png" alt="Actual Rowfox playground: PASS, no changed rows after correction" width="760">
  </picture>
</p>

</details>

<details>
<summary>Mobile captures (390 px viewport)</summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/screenshots/playground-mobile-dark-fail.png">
    <img src="assets/brand/screenshots/playground-mobile-light-fail.png" alt="Actual mobile playground result: FAIL" width="340">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/screenshots/playground-mobile-dark-pass.png">
    <img src="assets/brand/screenshots/playground-mobile-light-pass.png" alt="Actual mobile playground result: PASS" width="340">
  </picture>
</p>

</details>

[Capture provenance and reproduction](assets/brand/screenshots/README.md).

<details>
<summary>Local CLI output capture (historical v0.7.3)</summary>

![Actual local CLI output capture from Rowfox 0.7.3: a wrong file fails and its corrected file passes.](assets/rowfox-cli-0.7.3.png)

The capture is from an earlier release; the current pinned quickstart above uses 0.7.8.

</details>

<details>
<summary>More ways to run Rowfox</summary>

Install in a dedicated Python environment with `python -m pip install rowfox==0.7.8`. The portable pure-Python fallback remains available; choose a native platform wheel when available. Check your installation with `uvx rowfox==0.7.8 doctor`; `File gate: native + python` confirms the compiled engine. The benchmark uses the native extension.

For a reviewed Git commit, use `uvx --from git+https://github.com/danielfullsite/rowfox@<reviewed-commit-SHA> rowfox demo`.

From this source checkout (Python 3.10+):

```sh
git clone https://github.com/danielfullsite/rowfox.git
cd rowfox
python -m rowfox demo
```

**No Python yet?** [Try the demo in your browser](https://danielfullsite.github.io/rowfox/). Load the corrected example to see FAIL turn into PASS. For offline use, download [playground.html](docs/playground.html) and open it locally in a modern browser. The CSV-only playground runs in your browser with no uploads or network requests. The Python CLI adds contracts, grouped sums, JSON/XLSX and replay.

</details>

## Check an export on every pull request

[Build your workflow](https://danielfullsite.github.io/rowfox/workflow.html) · [Action documentation](docs/action.md) · [See a real CLI regression test](examples/llm-cost-ledger/)

Compare a reviewed file with a generated export. Reordered rows pass. A changed amount, missing record or invalid key fails the check. Check CSV, TSV, JSON or Excel by ID, including JSON against a spreadsheet. The Action compares cell text literally.

**Two prices in cell B2. Which one ships?** In a controlled XLSX test, the first price was 99 and the second was the expected 10. Both comparison adapters accepted the file. Rowfox blocked it. [See six historical comparisons and two stress tests with shuffled or edited rows](lab/formats/).

[10 reproducible export and import checks](examples/field-checks/) · [JSON and Excel timings](lab/formats/)

## On real exports

**14/14 lowest medians · 7/14 above 3× · up to 9.76× on the measured Excel pairs.**

Published Rowfox 0.7.8 wheel, one Linux host, scoped full-file reconciliation. These are not general-purpose parser or data-engine rankings. **Seven scenarios are still below 3×.** [See all measurements, reproducibility instructions and gaps](BENCHMARKS.md).

<details>
<summary>Chart: all fourteen published comparisons</summary>

[![All 14 scoped Rowfox 0.7.8 release comparisons on Linux, with ratios from 1.21x to 9.76x and nearest measured adapters.](assets/brand/launch/release-benchmarks.png)](lab/formats/)

We compared [twelve public CSV files](lab/history/), [six converted JSON and Excel pairs and two JSON stress tests](lab/formats/). Rowfox had the lowest median on this Linux host in all 14 cases. Seven exceeded 3×. These tests include reading, hashing and comparing two files. The Excel inputs are single-sheet text exports. [Download the wheel](https://pypi.org/project/rowfox/0.7.8/#files) · [Inspect the initial CSV run](lab/history/released.json)

</details>

<details>
<summary>Earlier native checkout: eight matched scenarios (for historical context)</summary>

[![Eight scoped JSON and Excel reconciliation timings, 1.19x–4.45x versus the named adapters.](assets/readme-benchmark.svg)](lab/formats/#earlier-native-checkout-after-077)

On checkout `59797e9`, all eight measured scenarios were faster. These earlier full-reconciliation timings used configured orjson and calamine adapters on one Linux CPython 3.12 host. They are not the 0.7.8 wheel results above. [Reproduction and raw samples](lab/formats/#earlier-native-checkout-after-077).

</details>

## Your data, your rules

Three ways to use Rowfox:

- **Developers:** compare actual files and block a wrong export in CI.
- **AI agents:** verify a delivered artifact with a reviewed contract and return the exact differences.
- **Data teams:** reconcile IDs, totals and approved edits without uploading sensitive files.

Not sure which column should be the key? Inspect your own file locally:
```sh
python -m rowfox inspect examples/source.csv
```
It suggests nonempty unique columns and plain decimal candidates without exposing
cell values. Review them before choosing a key or numeric field; numeric-looking
identifiers should stay literal. No policy is approved automatically.


| Input or check | What it can do today |
|---|---|
| CSV / TSV / flat JSON | Compare rows by explicit unique ID across formats, check column sets and values |
| XLSX (optional) | Compare values in a named worksheet; reject formulas/error cells rather than trust a cached calculation |
| Workbook integrity | Inspect all supported declared worksheets for mechanical errors and review findings; optional values-only policy |
| XLSX/CSV to Markdown table | Native verifier for plain rectangular pipe tables, exact numeric normalization |
| Text / Markdown | Recompute declared `Label: decimal` lines from source counts and sums |
| Grouped report | Recompute sums and optional counts by segment, even when the overall total matches |
| Delivery contract | Run multiple checks against pinned source bytes; report contract and input hashes |
| Approved changes | Verify exactly which keyed cells may change; unchanged required edits fail |
| Nested JSON | Explicit typed pointer equality, presence, absence, type and length |
| File artifacts | Fingerprint, byte bounds and literal UTF-8 assertions |
| Replayable receipt | Re-run a pinned contract, reject changed candidate bytes or modified results |
| JSON / terminal / HTML / JUnit output | Machine-readable results and a local, human-readable report |

### 1 · Compare an export

```sh
python -m rowfox compare examples/source.csv examples/draft.json --key id --numeric amount
```

The exit code is **1**, even when revenue matches. Fix the lost row and changed amount:

```sh
python -m rowfox compare examples/source.csv examples/fixed.json --key id --numeric amount
```

The exit code is **0**. Row order doesn't matter; IDs do. IDs repeated across stores? Use `--key store --key invoice`; Rowfox checks exact combinations without concatenation collisions (CLI/contract/MCP; native gate supports ASCII composite keys, including simple quotes and UTF-8 values; complex CSV syntax may use Python, browser playground supports one key). Numeric fields opt into exact decimal comparison; by default all other values compare literally after scalar conversion.

### Check workbook integrity

```sh
python -m rowfox inspect-xlsx candidate.xlsx --json --redact
```

This checks every supported declared worksheet, including hidden sheets; REVIEW
blocks acceptance. Formula calculation and cached result verification remain
outside scope. Use `--require-no-formulas` for a values-only acceptance gate.
[Coverage and contract options](docs/xlsx-integrity.md).

### 2 · Check what your report claims

```sh
python -m rowfox claims examples/source.csv examples/report.md --spec examples/claims.json --json
```

The spec declares the exact labels and operations, e.g. `{"label":"Revenue","op":"sum","column":"amount"}`. In the report use one unambiguous line `Revenue: 200`. Rowfox does not infer claims from prose; it checks only what you explicitly declare.

### 3 · Make the contract portable

```sh
python -m rowfox check examples/contract.json --json
```

A contract pins the source data and the claim-spec SHA-256, then defines multiple checks. Draft one before the candidate exists: `python -m rowfox draft original.csv future.csv --key id --numeric amount --out contract.json`. A human reviews the draft and retains the digest independently. The contract itself can also be pinned using a digest obtained before delivery:

```sh
python -m rowfox check examples/contract.json --contract-sha256 <reviewed-64-character-digest> --json
```

The placeholder above is not a usable digest. Use a separately approved value. Do not let the same agent quietly regenerate the digest to excuse a changed source. See [the contract reference](docs/contract.md).

### 4 · Check a grouped export
Even with the same global revenue, an AI can shift money between regions. Recompute each group from original rows:

```sh
python -m rowfox group examples/source.csv examples/group-draft.csv --by region --amount amount --total total --count orders
```

The result identifies two mismatched groups despite the same 200 total. Replace `group-draft.csv` with `group-fixed.csv` and the declared checks pass.

### 5 · Replay the receipt
A local receipt is not an attestation. It records exact input hashes and results so a different operator can reproduce the same check. Supply the already-reviewed contract hash separately:

```sh
python -m rowfox check examples/contract.json --contract-sha256 <approved-digest> --receipt result.json
python -m rowfox replay examples/contract.json result.json --contract-sha256 <approved-digest>
```

A reproduced FAIL still returns 1. A stale or modified receipt returns INVALID (2), even if edits only reordered candidate rows. A malicious executor controlling both the verifier and trusted inputs is outside the trust model.

## From an AI promise to reproducible work

![The independent reviewed source and agent output feed Rowfox checks. The gate returns PASS, FAIL or INVALID, with a replayable receipt.](assets/brand/launch/delivery-control.png)

<details>
<summary>Text-based workflow diagram</summary>

```mermaid
flowchart LR
    A[Reviewed source] --> B[Human-reviewed contract]
    B --> C[Agent delivers output]
    C --> D[Deterministic checks]
    D --> E{PASS / FAIL / INVALID}
    E --> F[Receipt + replay]
```

</details>

The engine is model-agnostic: it checks submitted bytes, not the model's confidence. The approved source and contract are separate from the candidate.

## More than a diff: approve what may change

![Seven designed controls on public weather data: one approved change passes; unchanged, extra edits, missing rows, duplicates, bad metadata and incomplete report are blocked.](./assets/approved-change.png)

A file diff cannot know which edit was authorized. A reviewed `edit` check
requires exact changes while protecting every other keyed cell; `json` verifies
nested delivery metadata; `artifact` checks actual delivered files. One contract
binds the checks and can produce a receipt and JUnit XML for CI.

On the NOAA-derived 1,461-row table, a hypothetical approved edit passes.
An unchanged output, unauthorized second edit, missing row, duplicate row,
bad metadata and incomplete report are blocked. **7/7 expected outcomes**;
a raw equivalence diff cannot distinguish an approved edit from a harmful one.

[New check types and CI](docs/deliverables.md) · [Reproduce seven controls](lab/authorized_changes.py) · [Observed results](lab/authorized_changes_results.json).

## Make it an agent skill

If you use the [skills](https://github.com/vercel-labs/skills) installer, install the canonical project skill explicitly (Node/npm required):

```sh
npx --yes skills@1.12.2 add danielfullsite/rowfox --skill rowfox --agent codex claude-code --copy -y
```

This copies the skill, not the CLI. Review its contents and install Rowfox separately, or use the bundled installer below. Actual model invocation in both clients is not yet certified.

1. Install `python -m pip install rowfox==0.7.8` in a dedicated environment, or `python -m pip install .` from a reviewed checkout.
2. For Excel value-only support: `python -m pip install "rowfox[xlsx]==0.7.8"`.
3. Install the bundled skill into a specific existing project (no global changes, never overwrites):
   ```sh
   rowfox install-skill --client codex --project .
   # or
   rowfox install-skill --client claude --project .
   ```
   Reload the client. You can also manually copy [`skills/rowfox/`](skills/rowfox/). Project paths are based on the [OpenAI](https://developers.openai.com/api/reference/cli) and [Claude Code](https://code.claude.com/docs/en/skills) documentation.
4. Example prompt: **“Make a delivery contract for this source file; show me the criteria for approval. Transform the data, run Rowfox against the approved contract, and report any discrepancies before saying done.”**

This skill is plain Markdown plus a CLI. It works in agents capable of executing local Python commands. Native registration in each named product was not tested. No model calls are made by Rowfox. Native client invocation is not yet certified.

## Connect with MCP (optional)

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-danielfullsite-rowfox-604c1178/badge.svg)](https://www.tensorblock.co/mcp/servers/github-danielfullsite-rowfox-604c1178)

An official-SDK stdio adapter exposes five read-only tools for local clients, with a required explicit project root and redacted results. [Official registry entry](https://registry.modelcontextprotocol.io/?q=io.github.danielfullsite%2Frowfox) · [MCP configuration and tested protocol](docs/mcp.md).

```sh
uvx --with 'rowfox[mcp]==0.7.8' rowfox==0.7.8 mcp --root /absolute/path/to/authorized/project
```

## Designed for privacy

The source and output are yours. We only read paths you explicitly pass, never scan your machine, execute code in files, follow embedded links, install anything automatically, or send results anywhere. Optional `--html <new-file.html>` writes a report (no overwrite), `--json` writes to stdout, `--redact` hides row keys, values and column names in results. Hashes and counts remain; they may still be sensitive. Review sharing separately.

`python -m rowfox doctor` reports adapter availability without writing files.

## What PASS means (and doesn't)

- **0 PASS**: the specific comparisons or declared claims matched under the stated tolerance.
- **1 FAIL**: a declared comparison/claim failed.
- **2 INVALID**: malformed, unsupported, inaccessible, ambiguous, or changed pinned input. Do not treat this as pass.

This is not a correctness proof for the AI, a secure execution environment, a financial audit, an OCR tool, or formula calculator. Wrong source data can produce a matching report. XLSX formulas are deliberately rejected (export reviewed values first). Locale-specific/grouped/currency numbers require explicit conversion to plain decimals. Artifacts outside the declared checks still need human review.

## Check a large CSV locally

```sh
python -m rowfox gate examples/source.csv examples/equivalent.csv --key id --numeric amount --json
```

The **gate** returns exact counts by key. The **compare** command gives
detailed findings and totals on smaller files. Only **check** verifies a
reviewed contract. [Build the optional C++17 engine](docs/gate.md) for
large ASCII inputs and aligned simple quoted/UTF-8 files. Complex CSV syntax or Unicode keys use Python.

### Two million shuffled rows

**One changed value. All three implementations found it.** The native Rowfox 0.7.3 gate took **1.552 s**, down from **3.014 s** with 0.7.2. A DuckDB 2.0.1 adapter with four threads took **2.557 s**.

![Median time checking two shuffled CSVs with two million rows each. Rowfox 0.7.3 took 1.552 s, DuckDB took 2.557 s, Rowfox 0.7.2 took 3.014 s.](assets/launch/wide/rowfox-073.png)

Three warm runs per method in rotating order on one Linux host. Each CSV repeats 1,461 NOAA observations with generated IDs. All methods read both files, validate keys and numbers, compare counts and hash both inputs. The DuckDB adapter uses a narrower decimal range appropriate for this fixture. Other files and machines can change the ranking.

[Reproduce this test](lab/DUCKDB.md#073-disordered-native-gate) · [Every sample](lab/random-results.json) · [Tested wheels and checksums](https://github.com/danielfullsite/rowfox/releases/tag/v0.7.3)

### New: 0.7.4 vs Polars and DataComPy

![Two million rows per file, one changed cell. Native Rowfox 1.708 s, DuckDB 2.034 s, Polars decimal38 3.584 s, Polars exact strings 4.636 s, DataComPy with Polars 5.134 s.](assets/benchmark-polars.svg)

All five configured comparisons found exactly one changed cell with the same row counts and input digests; on this host Rowfox was **3.00× as fast as DataComPy + Polars** and **2.10× as fast as the validated Polars DECIMAL(38,12) route**. All three strict correctness adapters also passed 32/32 controls. These are scoped, independent adapters on one valid NOAA-derived CSV workload, not general engine rankings. [Methodology and raw results](lab/POLARS.md).

### 0.7.5: composite keys and disordered UTF-8

![Rowfox composite benchmark 0.302 s versus 7.798 s portable, followed by a separate 2M-row quoted UTF-8 comparison.](assets/benchmark-native-indexed.svg)

The earlier gate used Python for composite keys and disordered quoted CSVs, with an eight-million-cell portable limit. Native 0.7.5 accepts exact tuple keys and indexed simple-quoted UTF-8 values, while falling back for complex CSV syntax or Unicode keys. 149 local tests passed, including 1,500 additional deterministic differential controls; [both measured workloads, code, raw results and limitations](lab/NATIVE_INDEXED.md).

### Earlier ordered-file benchmark (0.7.1)

**0.638 s vs 20.31 s** on one Linux machine. Our pandas 2.2.3 validator took **31.9× as long** on this ordered pair. It checks CSV structure in Python before calling read_csv, mapping Decimal and sorting. Both accepted the files.

![Native gate 0.638 seconds versus a custom pandas validator 20.31 seconds](./assets/launch/wide/2-timing.png)

Median of three alternating warm runs, including file reads. We repeated 1,461 weather observations with generated IDs and changed decimal formatting. This measures one validation task. Different ordering, quoting, hardware or a different pandas implementation can change the result.

[Reproduce the run](lab/LAUNCH.md) · [Raw samples and hashes](lab/launch-duel.json) · [Earlier scale tests](lab/SCALE.md) · [Excel → Markdown example](lab/MARKITDOWN.md)

[Additional DuckDB and quoted/Unicode benchmark](lab/DUCKDB.md) · [Andon delivery-control comparison](lab/ANDON.md).

## Earlier detailed comparison (0.5)

![Median times for the 45,000-row repeated weather fixture](./assets/launch/wide/5-comparison.png)

**32/32 designed acceptance decisions**, zero unsafe passes, with a strict
policy. Competent custom pandas, DataComPy, daff and DuckDB adapters also
score 32/32. We measured file-to-decision time on 45,000 rows, five warm
runs, one machine.

| Exact-policy implementation | Repeated values | High-cardinality values |
|---|---:|---:|
| Rowfox 0.5 | **316 ms** | **535 ms** |
| pandas | 644 ms | 635 ms |
| DataComPy | 1,086 ms | 1,114 ms |
| daff | 1,599 ms | 1,919 ms |
| DuckDB | 867 ms | 877 ms |

Same declared exact policy and source/candidate; custom adapters, not
unmodified competitor CLI claims. Rowfox returns findings and totals,
baselines return a gate decision. These are one-machine descriptive outputs,
not a universal speed or quality claim. Raw tool outcomes, all samples, source
data, high-cardinality caveat and reproduction commands:
[benchmark](lab/COMPETITIVE.md) · [competitor scope](docs/competition.md).

## Weather data controls

![18 gate decisions over 1,461 real NOAA-derived observations. Rowfox 18/18, csv-diff 1.2 13/18, pandas 2.2.3 with custom validator 18/18.](./assets/real-benchmark.png)

**18/18 correct acceptance decisions.** Same historical weather data, same designed mutations and controls; three actual tool implementations. csv-diff is a literal diff tool, not a policy validator. A capable custom pandas validator ties Rowfox. No performance or generalized accuracy claims.

[Reproduce the benchmark](lab/REAL_WORLD.md) · [Per-case results](lab/real_world_results.json) · [Dataset provenance](lab/data/README.md).

### Real, externally reported problems

- [csv-diff #31](https://github.com/simonw/csv-diff/issues/31): reproduced the misleading removed-column result on 1.2. Rowfox rejects malformed input; an additional identical-duplicate control produces an empty csv-diff but INVALID in Rowfox.
- [pandas #33037](https://github.com/pandas-dev/pandas/issues/33037): reproduced dropped extra values with a warning on pandas 2.2.3. Rowfox returns INVALID before conditionally approving a deliverable.

[Reproductions and clean controls](lab/UPSTREAM.md). No upstream adoption implied.

### Verify AI ingestion, not just exports

![Actual Microsoft MarkItDown 0.1.10 output loses precision and literal Excel values in two public issue fixtures; Rowfox flags both, faithful controls pass.](./assets/markitdown-proof.png)

We ran the actual Microsoft MarkItDown 0.1.10 converter on two public XLSX
issue fixtures. [#2532](https://github.com/microsoft/markitdown/issues/2532)
changes 123456789.123 to 123456800. [#2498](https://github.com/microsoft/markitdown/issues/2498)
collapses NA, NULL and blank. Rowfox detects both directly with the native Markdown verifier; faithful controls and equivalent
numeric spelling pass. [Reproduce](lab/MARKITDOWN.md).

```sh
# Try included no-dependency example:
python -m rowfox verify-markdown examples/conversion-source.csv examples/conversion-draft.md --key id --numeric amount
# Same values, including equivalent scientific notation:
python -m rowfox verify-markdown examples/conversion-source.csv examples/conversion-fixed.md --key id --numeric amount
# Your own Excel file (requires optional XLSX adapter):
rowfox verify-markdown original.xlsx converted.md --key id --numeric amount
```

The first command exits 1; the second exits 0. Choose `--ordered` only for intentionally positional comparisons. This is a complementary
verification workflow, not a claim to outperform MarkItDown as a converter.

### The full delivery, not just a table diff

One pinned contract checks a 1,461-row CSV export, a grouped weather summary and
a Markdown report against the *same* historical source. The authored faulty
delivery has correct aggregate rainfall but wrong individual rows, group totals
and day count. Result: **3/3 checks FAIL → 3/3 PASS after repair**. The failed
receipt replays exactly; attempting to reuse it after repair is INVALID.

```sh
python -m lab.delivery
```

[Machine-readable evidence](lab/delivery_results.json). This demo uses an
independent lab-generated digest, not a human-approved production contract.

## Fault lab

Run `node web/cases.cjs` from the repository root with Python 3.10+ and Node 20+. Both the Python and browser engines check the same 1,100 generated CSV exports against explicit expected outcomes.

| Expected | Scenarios | Exports |
| --- | --- | ---: |
| PASS | Reordered rows | 100 |
| FAIL | Missing or extra rows, swapped amounts, compensating edits, tiny numeric changes, changed labels or keys | 700 |
| INVALID | Duplicate or blank IDs, malformed amounts | 300 |

[Generator](web/cases.py) · [Browser checks](web/cases.cjs) · [CI setup](docs/swap-ci.md)

These are 100 synthetic variants per scenario, including the valid control. They measure these specific cases only.


The [synthetic lab](lab/results.json) ran 14 declared controls/mutations against 5,000 invented rows, including equal-total corruption and grouped drift. All 14 produced their expected status. Reproduce with `python -m lab.run`. [Grand-total baseline](lab/benchmark.json). This is a designed test set, not a real-world detection-rate claim.

## Try it on your own data

**New to Rowfox?** [Volunteer for our independent first-use study](https://github.com/danielfullsite/rowfox/issues/53). Compare three tools without assistance; critical feedback is welcome. No private data, payment, star, or endorsement required. The study uses frozen README revisions.

Run a first check on two local files you control. If Rowfox helped you make
a decision, or something blocked your first run, [share a sanitized trial result](https://github.com/danielfullsite/rowfox/issues/new?template=try-rowfox.yml).
No data upload, star, account with Rowfox, or endorsement required.

If Rowfox caught a mistake in your export, **star this repo** so you can find it next time. [Report a missed case](https://github.com/danielfullsite/rowfox/issues/new) with synthetic data.

## Reproduce / contribute

[**Contributor quickstart**](CONTRIBUTING.md) · [Report a reproducible bug](https://github.com/danielfullsite/rowfox/issues/new?template=bug-report.yml) · [Submit benchmark evidence](https://github.com/danielfullsite/rowfox/issues/new?template=benchmark.yml)


```sh
python -m unittest discover -s tests -v
node web/test.cjs
node web/ui-test.cjs
node web/cases.cjs
python examples/swap/verify.py
python -m rowfox demo
```

[XLSX setup and limitations](docs/contract.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Roadmap](docs/roadmap.md)

Thanks to the open-source ecosystem. Agent Reach inspired the distribution pattern (one CLI, one skill, immediate demo); data reconciliation and deterministic testing are well-established ideas. Rowfox is an independent implementation, not a fork or a claim to invent them.

[Browse the launch graphics](assets/launch/) · [Try your own files offline](lab/PILOT.md).

MIT license.

## Migration from ReportRift

Use `python -m rowfox demo` in this checkout. Reinstall locally for the new commands. The previous CLI and MCP entry points remain aliases. Existing v1 JSON schema identifiers and historical benchmark keys stay stable for replay. [Migration details](docs/migration.md).


[Rowfox launch artwork, original logos and evidence graphics](assets/brand/README.md).

## Star history

[See actual repository star history](https://star-history.com/#danielfullsite/rowfox&Date).
