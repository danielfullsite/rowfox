"""Optional local MCP adapter using the official Python SDK (read-only)."""
from pathlib import Path
from .core import read_table, read_bytes, load_json, compare, group_compare, run_contract, InvalidInput
import hashlib
from typing import Any

def create_server(root: Path):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations
    root=Path(root).resolve(strict=True)
    if not root.is_dir() or root==Path(root.anchor) or root==Path.home().resolve(): raise InvalidInput("MCP root must be an explicit project directory, not a whole home or filesystem root.")
    server=FastMCP("Rowfox")
    def file(value: str)->Path:
        p=Path(value)
        if p.is_absolute() or ".." in p.parts or not value:
            raise InvalidInput("Provide paths relative to the explicitly configured MCP root.")
        try:
            real=(root/p).resolve(strict=True);rel=real.relative_to(root)
        except (OSError,ValueError,RuntimeError) as exc:
            raise InvalidInput("Path missing or outside MCP root.") from exc
        if any(x.startswith(".") for x in rel.parts):
            raise InvalidInput("Hidden paths are not accepted by this MCP adapter.")
        if not real.is_file(): raise InvalidInput("Path must be a regular file.")
        return real
    def bounded(value):
        # Keep tool results compact; the local CLI can show complete reports.
        if isinstance(value,dict):
            out={k:bounded(v) for k,v in value.items()}
            if isinstance(value.get("findings"),list) and len(value["findings"])>50:
                out["findings_total"]=value.get("findings_total",len(value["findings"]))
                out["findings"]=out["findings"][:50]
                out["findings_truncated"]=True
            return out
        if isinstance(value,list):return [bounded(x) for x in value]
        return value
    def guard(fn):
        try:return bounded(fn())
        except InvalidInput as e:return {"status":"INVALID","error":str(e)}
        except OSError:return {"status":"INVALID","error":"Input could not be safely read."}
    @server.tool(structured_output=True,annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True))
    def gate_files(source: str, candidate: str, key: str | list[str], numeric: list[str] | None = None) -> dict[str, Any]:
        """Count exact CSV/TSV differences within the authorized root. No row values returned."""
        from .gate import gate
        return guard(lambda: gate(file(source), file(candidate), key, numeric or []))
    @server.tool(structured_output=True,annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True))
    def compare_tables(source: str,candidate: str,key: str | list[str],numeric: list[str]|None=None,source_sheet: str|None=None,candidate_sheet: str|None=None)->dict[str, Any]:
        """Compare authorized tables by a stable key or ordered list of key columns. Source/candidate are root-relative; result masks row keys and values."""
        return guard(lambda:compare(read_table(file(source),source_sheet),read_table(file(candidate),candidate_sheet),key,numeric or [],redact=True))
    @server.tool(structured_output=True,annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True))
    def compare_group_totals(source: str,candidate: str,by: list[str],amount: str,total: str,count: str|None=None)->dict[str, Any]:
        """Recompute authorized grouped totals and optional counts. Root-relative inputs; result masks groups and amounts."""
        return guard(lambda:group_compare(read_table(file(source)),read_table(file(candidate)),by,amount,total,count,redact=True))
    @server.tool(structured_output=True,annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True))
    def inspect_xlsx_integrity(candidate: str, require_no_formulas: bool = False) -> dict[str, Any]:
        """Inspect every declared worksheet in authorized workbook; redacted mechanical findings, no formula calculation."""
        from .xlsx_integrity import inspect_xlsx
        return guard(lambda:inspect_xlsx(file(candidate),redact=True,require_no_formulas=require_no_formulas))
    def contract_check(contract, approved_sha256):
        path=file(contract)
        data=read_bytes(path)
        if not isinstance(approved_sha256,str) or hashlib.sha256(data).hexdigest()!=approved_sha256.lower():
            raise InvalidInput("Contract must match the independently approved SHA-256.")
        spec=load_json(data)
        if not isinstance(spec,dict) or not isinstance(spec.get("checks"),list):
            raise InvalidInput("Invalid contract structure.")
        for row in spec["checks"]:
            if not isinstance(row,dict):raise InvalidInput("Invalid check.")
            path_fields=("source","candidate","report","spec")
            if row.get("kind")=="group_link":
                path_fields+=("detail","summary")
            for prop in path_fields:
                if prop in row:
                    value=row[prop]
                    if not isinstance(value,str) or Path(value).is_absolute() or ".." in Path(value).parts:
                        raise InvalidInput("Manifest paths must be relative to the contract folder.")
                    try: relative=(path.parent/value).resolve(strict=True).relative_to(root)
                    except (OSError,ValueError,RuntimeError) as exc:raise InvalidInput("Manifest path is missing or outside the authorized root.") from exc
                    file(relative.as_posix())
        return run_contract(path,approved_sha256,redact=True)
    @server.tool(structured_output=True,annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True))
    def check_reviewed_contract(contract: str,approved_sha256: str)->dict[str, Any]:
        """Run a previously reviewed contract; independent SHA-256 required. Read-only and redacted."""
        return guard(lambda:contract_check(contract,approved_sha256))
    # Deliberately omit draft/write/replay tools. Replay can use a non-redacted receipt,
    # so keep it on the local CLI where the operator explicitly controls disclosure.
    return server

def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(prog="rowfox-mcp")
    p.add_argument("--root",required=True,help="Explicit authorized input directory, never a home directory")
    args=p.parse_args(argv)
    try:
        server=create_server(Path(args.root))
    except ImportError:
        p.error("Install the optional rowfox[mcp] extra first.")
    except (OSError,InvalidInput) as exc:
        p.error(str(exc))
    server.run(transport="stdio")
if __name__=="__main__":main()
