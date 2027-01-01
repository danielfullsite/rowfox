# ReportRift → Rowfox

Use a fresh virtual environment and install this checkout with `python -m pip install .`. Avoid installing both distributions together because they share compatibility paths. Optional extras use `.[xlsx]` and `.[mcp]`. No registry installation is required.

| Previous | Preferred |
| --- | --- |
| python -m reportrift demo | python -m rowfox demo |
| reportrift | rowfox |
| reportrift-mcp | rowfox-mcp |
| skills/reportrift | skills/rowfox |

Both CLI names and module entry points are supported. Reinstall the project skill under the new name and remove the previous copy only after checking for local edits. Update MCP client labels and references to the new server name. Recheck any scripts parsing display text or JUnit names.

Existing reportrift.*.v1 schema identifiers and historical lab result keys are intentional. Receipts still require the matching engine version and exact inputs. The historical license notice is unchanged.
