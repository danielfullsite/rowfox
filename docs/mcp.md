# Local MCP adapter (optional)

Install from the published [PyPI package](https://pypi.org/project/rowfox/0.7.8/) (no keys or Rowfox account):

```sh
uvx --with 'rowfox[mcp]==0.7.8' rowfox==0.7.8 mcp --root /absolute/path/to/authorized/project
```

Alternatively, install `python -m pip install 'rowfox[mcp]==0.7.8'` in an isolated environment and run `rowfox mcp --root /absolute/path/to/authorized/project`. The previous `rowfox-mcp` command remains supported. [Official MCP Registry](https://registry.modelcontextprotocol.io/?q=io.github.danielfullsite%2Frowfox).

It waits for JSON-RPC messages on stdio and exposes five read-only tools: gate_files, compare_tables, compare_group_totals, check_reviewed_contract, inspect_xlsx_integrity. Each path must be under the explicitly configured directory; hidden paths, whole-home/root configurations, absolute paths and path escapes are rejected. Contract checks require a separate approved SHA-256. Tool results are redacted, bounded and may still reveal hashes/counts. These path checks are not an OS-level sandbox, especially on a concurrently modified filesystem. Use a narrowly scoped project directory and your normal isolation. No files are written, no commands inside data are executed, and there is no network access by the server.

Example client configuration (merge manually only in the client you use; no installer changes your settings):

```json
{"mcpServers":{"rowfox":{"command":"uvx","args":["--with","rowfox[mcp]==0.7.8","rowfox==0.7.8","mcp","--root","/absolute/path/to/authorized/project"]}}}
```

Local interoperability was tested with official MCP Python SDK 1.29.0, negotiated spec 2025-11-25 over stdio, including tool listing, structured results, redaction, group checks, rejection of traversal/hidden paths and pinned contract validation. The published 0.7.4 package was also tested over stdio using SDK 1.30.0, including tool discovery and a synthetic source/candidate mismatch ([release test](https://github.com/danielfullsite/rowfox/actions/runs/53205225781)). Newer protocol revisions or native Claude/Codex/Cursor client setup are not independently certified. See https://modelcontextprotocol.io/specification and https://github.com/modelcontextprotocol/python-sdk .

Use `gate_files` for counts-only, exact CSV/TSV checks. It accepts source, candidate, key and numeric. See [limits](gate.md) before giving the server large files.

`inspect_xlsx_integrity(candidate, require_no_formulas=false)` performs read-only redacted mechanical inspection of an authorized XLSX and reports coverage. REVIEW blocks acceptance; no formula recalculation. See [workbook integrity](xlsx-integrity.md).
