# Competitive landscape: what Rowfox must actually win

Rowfox is a source-grounded verifier for agent-generated deliverables, not a
replacement for general-purpose data engineering, database diffing, or model
evaluation. Jan 1, 2027 GitHub snapshot approximate counts; scopes derived from
primary project documentation, counts aren't evidence of capability.

| Category | Reference projects | What they do well | Rowfox's target |
|---|---|---|---|
| Exact tabular diff | [DataComPy](https://github.com/capitalone/datacompy), [daff](https://github.com/paulfitz/daff), [csv-diff](https://github.com/simonw/csv-diff), [Reladiff](https://github.com/erezsh/reladiff) | Established table alignment, numeric tolerances, reports, larger SQL or Spark backends | Exact local source fidelity and fail-closed input policy with one command |
| Data quality and schema | [Pandera](https://github.com/unionai-oss/pandera), [Frictionless](https://github.com/frictionlessdata/frictionless-py), [Great Expectations](https://github.com/great-expectations/great_expectations), [Soda Core](https://github.com/sodadata/soda-core), [dbt](https://github.com/dbt-labs/dbt-core) | Schema, constraints, distribution checks, data-platform workflows | A valid schema can still be a wrong export; compare against a reviewed source |
| Independent data edits | [Aivact](https://github.com/Aivact/Aivact) | Explicitly authorized changes, controlled execution and independent observations across storage systems | Local file-based approved edits together with report/JSON/artifact checks |
| Completion verification | [DoneProof](https://github.com/giugiu-a11y/doneproof), [ProveDone](https://github.com/ChenXuanXX/ProveDone), [agent-output-contract](https://github.com/thecatnamedkuro/agent-output-contract), [agent-acceptance](https://github.com/anvsk/agent-acceptance) | General task proof, artifact rules, agent workflow integration | Concrete numerical and tabular source fidelity, receipts re-executed from pinned inputs |
| AI evaluation | [Promptfoo](https://github.com/promptfoo/promptfoo) | Model/prompt output evaluation, many assertions and providers | Verify post-delivery actual bytes without needing a model call |
| Excel / ingestion | [MarkItDown](https://github.com/microsoft/markitdown), [excel-hygiene](https://github.com/BayramAnnakov/excel-hygiene), [Spreadsheet Compare](https://support.microsoft.com/en-gb/excel/compare-two-versions-of-a-workbook-by-using-spreadsheet-compare) | Conversion, formula analysis or spreadsheet-specific comparisons | Independently verify reviewed value exports across formats |

## What we actually executed

Exact tabular comparison: Rowfox, pandas strict, DataComPy 1.3.0, daff 1.4.2,
DuckDB 2.0.1 and csv-diff 1.2. Schema-scope examples: Pandera 0.37.1 and
Frictionless 5.21.0. Actual converter reproductions: MarkItDown 0.1.10.

No benchmark executed against Aivact, Great Expectations, Soda, dbt, Promptfoo,
Excel proprietary software, Reladiff, DoneProof or ProveDone. These tools have
broader/different capabilities. The table is a research map, not a win claim.

[Full competitive benchmark and limitations](../lab/COMPETITIVE.md).
[Consent-based pilot and blinded human trial protocol](../lab/PILOT.md).

[Direct comparison with csv-reconcile](../lab/DIRECT_COMPETITOR.md): tied 32/32 accept/block decisions on 0.5; native composite keys added in Rowfox 0.7.
