# Rowfox local MCP export verification pilot for HOL Guard

Status: **Rowfox MCP tested locally; combined Guard integration pending maintainers' confirmation.** This is a proposed interoperability exercise, not an official HOL integration, Guard catalog entry, production certification or proof that an external team ran Rowfox.

## Reproduce offline after installing the packages

Use a fresh virtual environment with Python 3.12 and the published packages:

```sh
python -m pip install 'rowfox[mcp]==0.7.8' 'mcp==1.29.0'
python demo.py
```

The fixture creates two disposable synthetic batches. It launches the official Rowfox stdio MCP server, discovers its read-only `compare_tables` tool, and performs eight real MCP calls: reordered faithful export, two values swapped with an unchanged total, missing row, duplicate key, across both batches. It asserts the expected status and process exit code. No Guard runtime, hosted service, account, API key, production files, or credentials required. `demo_results.json` records the observed local results. The two batches are distinct synthetic inputs on one host, not independent users.

## Proposed HOL Guard evaluation (operator-controlled)

See [HOL Guard get started](https://hol.org/guard/docs/guard/get-started) and [MCP server contributions](https://github.com/hashgraph-online/hol-guard/blob/main/docs/guard/mcp-server-contributions.md). Use the team's already-approved local Guard installation, with its current policy unchanged. The Guard maintainer has offered setup instructions; wait for their advice on the supported client/adapter and review procedure before claiming end-to-end operation. Do not disable Guard controls, create allow rules, enroll in Cloud, or modify another team's environment. The pilot has no paid components.

Rowfox is a local stdio MCP server. In a disposable MCP client that the operator has authorized and that the selected Guard adapter covers, use the following launch example (replace both placeholders with actual local paths in a sandbox/project you own):

```json
{
  "mcpServers": {
    "rowfox": {
      "command": "/absolute/path/to/isolated/venv/bin/python",
      "args": ["-m", "rowfox", "mcp", "--root", "/absolute/path/to/authorized/project"]
    }
  }
}
```

On Windows use the corresponding venv `Scripts/python.exe`. For the Guard-connected test, approve or reject calls through the ordinary Guard interaction and follow their documentation; confirm normal receipts and expected tool behavior, not just a successful MCP call. No unauthorized root or hidden path access is requested. No catalog submission or automatic trust is included. `verify.py` is a separate standalone evidence runner, **not** a Guard client or proof of Guard enforcement.

## Ordinary recurring use

First agree on a business workflow, independent authoritative reference and approved schema, stable unique key(s), numeric columns, and criteria. Check disposable copies before production. On each subsequent authorized export, invoke the standalone local runner:

```sh
python verify.py --root /absolute/path/to/authorized/project \
  --source approved.csv --candidate export.csv --key order_id --numeric amount_minor
```

Both files are relative to the dedicated root. Set the source to an independently approved projection, not the same generated artifact. Repeat `--key` for a composite key and `--numeric` per numeric field. This runner exits 0 **only** for PASS, 1 for FAIL, 2 for INVALID, and 3 if validation cannot complete. It prints only the status, tool name and fixed Rowfox version; use the local Rowfox CLI for an operator-reviewed full report when needed. The acceptance gate must not publish the export unless the status is PASS; it does not certify business rules beyond the specified table comparison. The system never approves a Guard action on behalf of a user.

For HOL, a successful integration requires the same known-faithful and intentionally modified export controls under the supported Guard adapter with ordinary operator approval and receipts. For a real recurring pilot, ask the team to run two different normal batches voluntarily, make a documented acceptance decision and report only status/outcome and whether they ran it again. Do not ask anyone to share private files or identifying cell values. No team has accepted or executed this pilot yet.

## GekkGo independent evidence

[GekkGo/gekkzero #148](https://github.com/GekkGo/gekkzero/pull/148) is merged; the optional Rowfox test lives in its own repository. On a disposable environment configured according to its contribution guide and from `python/`, the already requested synthetic-only focused check is:

```sh
python -m pip install rowfox==0.7.8
python -m pytest -q tests/test_export_files.py::test_position_cells_match_replay
```

The maintainer reported 169 ordinary tests passed and the optional Rowfox check skipped. Our focused run was synthetic. Independent execution and recurring use remain pending. Do not request real recordings or alter their CI; the upstream issue is synthetic-only.
