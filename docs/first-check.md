# First check: from two files to a decision

Rowfox verifies the output against an independently reviewed source, not an AI's explanation of its work. The data stays local.

## 1. Start with the built-in demo

With [uv](https://docs.astral.sh/uv/) available:

```sh
uvx rowfox==0.7.8 demo
```

Python 3.10+ is supported. Package installation may require internet access; the checks themselves need no account, API key or network. Alternatively install the [published package](https://pypi.org/project/rowfox/0.7.8/) in a virtual environment with `python -m pip install rowfox==0.7.8`.

No Python setup? Open the [local CSV playground](https://danielfullsite.github.io/rowfox/playground.html#workspace) and use its example. Its CSV comparison runs in the browser without uploading your files.

## 2. Check a real delivery

Choose a reviewed baseline and one candidate output. Use files you are authorized to process. Prefer an independent source the same agent cannot silently replace.

For two CSVs with an `id` and `amount` column:

```sh
uvx rowfox==0.7.8 compare approved.csv delivered.csv --key id --numeric amount
```

Replace the paths and column names with the actual files. The key must uniquely identify a row, be nonblank, and preserve identity (including leading zeros). Repeat `--key` for a composite key in the CLI. Only explicitly named numeric columns use decimal comparison; remove `--numeric amount` for literal values. Row order is not a difference. See [supported formats and limits](contract.md), [large CSV limits](gate.md) and [workbook integrity](xlsx-integrity.md) before selecting a different format.

## 3. Use the result, do not guess

| Exit | Verdict | Decision |
| --- | --- | --- |
| 0 | PASS | The declared checks match. Review any criteria outside the declared scope. |
| 1 | FAIL | Investigate the reported missing, extra or changed data; repair and rerun. |
| 2 | INVALID | The input or check could not be validated. Stop; correct it before retrying. |

The report may include actual values unless redaction is enabled. Do not publish private outputs. See [privacy and redaction](../README.md#designed-for-privacy).

## 4. Make the second check automatic

- Define and independently approve a [pinned contract](contract.md) when the same rules will govern repeated deliveries.
- Run the [GitHub Action](action.md) on pull requests, or have your agent invoke the [skill](../README.md#make-it-an-agent-skill) or [local MCP adapter](mcp.md).
- Treat FAIL and INVALID as blockers according to your reviewed policy. Do not allow the same producer to regenerate the trusted baseline or approve its own rules.

If you use Rowfox to accept or reject a real delivery and then run it again on a later delivery, that is the product feedback we want. [Share a sanitized result](https://github.com/danielfullsite/rowfox/issues/new?template=try-rowfox.yml) if useful. No customer files, tokens, personal data or endorsement required.
