from __future__ import annotations
import argparse
import html
import json
import os
import sys
import tempfile
from pathlib import Path
from . import __version__
from .core import compare, verify_claims, read_table, read_bytes, InvalidInput, run_contract, group_compare, make_receipt, replay_receipt, draft_compare_contract

def printable(s):
    # Escape control codes in terminal output, including ESC/newlines.
    return json.dumps(s,ensure_ascii=True) if isinstance(s,str) else str(s)

def text_report(r):
    lines=[f"Rowfox {r['status']}"]
    if r["schema"].endswith("compare.v1"):
        lines.append(f"Rows: source {r['source_rows']} | candidate {r['candidate_rows']} | matched {r['matched_rows']}")
        lines.append(f"Missing: {r['missing_rows']} | added: {r['added_rows']} | changed: {r['changed_rows']}")
        if r.get("findings_truncated"):
            lines.append(f"Findings: {r['findings_total']} total; first {len(r['findings'])} shown.")
        for t in r["totals"]:
            lines.append(f"Total {printable(t['field'])}: {t['source']} -> {t['candidate']} ({'same' if t['equal'] else 'different'})")
        for f in r["findings"]:
            parts=[f["code"]]+[f"{k}={printable(v)}" for k,v in f.items() if k!="code"]
            lines.append("  "+" ".join(parts))
    elif r["schema"].endswith("group.v1"):
        lines.append(f"Groups: source {r['source_groups']} | candidate {r['candidate_groups']} | rows {r['source_rows']}")
        lines.append(f"Overall total: {r['source_total']} -> {r['candidate_total']} ({'same' if r['totals_equal'] else 'different'})")
        for finding in r["findings"]:
            lines.append("  "+json.dumps(finding,ensure_ascii=True))
    elif r["schema"].endswith("markdown.v1"):
        lines.append(f"Markdown table: {r['table_index']} | ordered: {r['ordered']}")
        lines.append(text_report(r["comparison"]))
    elif r["schema"].endswith("edit.v1"):
        lines.append(f"Approved edits: {r['approved_edits']}")
        lines.append(text_report(r["comparison"]))
    elif r["schema"].endswith("xlsx_integrity.v1"):
        coverage=r["coverage"]
        lines.append(f"Worksheets: {coverage['worksheets_scanned']}/{coverage['worksheets_declared']} | nonempty cells: {coverage['nonempty_cells']}")
        lines.append(f"Formulas not recalculated: {coverage['formula_cells_not_recalculated']} | caches not validated: {coverage['formula_caches_not_validated']}")
        lines.append(f"Failures: {r['failure_count']} | review findings: {r['review_count']}")
        for finding in r["findings"]:
            lines.append("  "+json.dumps(finding,ensure_ascii=True))
        if r["findings_truncated"]:lines.append(f"Showing first {len(r['findings'])} of {r['findings_total']} findings.")
    elif r["schema"].endswith(("json.v1","artifact.v1")):
        for finding in r["findings"]:
            lines.append("  "+json.dumps(finding,ensure_ascii=True))
    elif r["schema"].endswith("replay.v1"):
        lines.append("Receipt reproduced exactly.")
        lines.append(text_report(r["result"]))
    elif r["schema"].endswith("contract.v1"):
        lines.append(f"Contract pin verified: {r['contract_pin_verified']}")
        for check in r["checks"]:
            lines.append(f"\nCHECK {check['id']}\n"+text_report(check["result"]))
    else:
        for c in r["claims"]:
            lines.append(f"  {c['status']} {printable(c['label'])}: source {printable(c['expected'])} / report {printable(c['actual'])}")
    lines.append("Scope: "+r["scope"])
    return "\n".join(lines)

def html_report(r):
    safe=html.escape(text_report(r))
    state=r["status"]
    color="#248a73" if state=="PASS" else "#e26565"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Rowfox | {state}</title>
<style>:root{{color-scheme:dark}}body{{margin:0;background:#121315;color:#e7eaf1;font:16px system-ui}}main{{max-width:850px;margin:48px auto;padding:24px}}small{{letter-spacing:.16em;color:#ff9065}}h1{{font-size:clamp(32px,6vw,66px);margin:.3em 0}}.badge{{background:{color};color:#121315;padding:10px 18px;border-radius:99px;font-weight:800;display:inline-block}}pre{{background:#212122;border:1px solid #454545;border-radius:14px;padding:24px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65}}p{{color:#bec5d7}}</style>
<main><small>ROWFOX / LOCAL EVIDENCE</small><h1>Trust the rows.<br>Not the headline.</h1><span class="badge">{state}</span><p>Deterministic result for the supplied data and declared scope.</p><pre>{safe}</pre><p>No external requests. Check the original sources and review everything outside the declared scope.</p></main></html>"""

def junit_report(r):
    """Minimal JUnit XML for pinned human-reviewed contract status (no sensitive findings)."""
    from xml.etree import ElementTree as ET
    if r.get("schema")!="reportrift.contract.v1":
        raise InvalidInput("JUnit output requires a contract result.")
    checks=r["checks"]
    suite=ET.Element("testsuite",name="Rowfox",tests=str(len(checks)),failures=str(sum(c["result"]["status"]!="PASS" for c in checks)),errors="0")
    for check in checks:
        case=ET.SubElement(suite,"testcase",classname="rowfox",name=check["id"])
        if check["result"]["status"]!="PASS":
            ET.SubElement(case,"failure",message="Declared check failed").text="See the complete local Rowfox result."
    return ET.tostring(suite,encoding="utf-8",xml_declaration=True)+b"\n"

def render(r,args):
    # Validate and serialize every requested output before creating any.
    # The exclusive-create step still protects against a concurrent writer.
    outputs=[]
    for attr,suffix,label in (("junit",".xml","JUnit"),("receipt",".json","Receipt"),("html",".html","HTML")):
        value=getattr(args,attr,None)
        if not value:continue
        path=Path(value)
        if path.suffix.lower()!=suffix:raise InvalidInput(f"{label} output must have a {suffix} suffix.")
        if os.path.lexists(path):raise InvalidInput(f"{label} output already exists; choose a new path.")
        if attr=="junit": data=junit_report(r)
        elif attr=="receipt": data=(json.dumps(make_receipt(r,args.redact),indent=2,ensure_ascii=True)+"\n").encode("utf-8")
        else:data=html_report(r).encode("utf-8")
        outputs.append((path,label,data))

    # Roll back only files exclusively created by this invocation on ordinary
    # write/open failures. Do not remove a file already present or replaced
    # by another process. This is not a crash-atomic filesystem transaction.
    created=[]
    try:
        for path,label,data in outputs:
            try:
                f=path.open("xb")
            except FileExistsError as e:
                raise InvalidInput(f"{label} output already exists; choose a new path.") from e
            with f:
                created.append((path,os.fstat(f.fileno())))
                f.write(data)
    except (InvalidInput,OSError):
        cleanup_failed=False
        for path,identity in reversed(created):
            try:
                if os.path.samestat(path.lstat(),identity):path.unlink()
            except FileNotFoundError:pass
            except OSError:cleanup_failed=True
        if cleanup_failed:raise InvalidInput("Output creation failed and cleanup was incomplete; review the output files before using them.")
        raise
    print(json.dumps(r,indent=2,ensure_ascii=True) if args.json else text_report(r))
    return 0 if r["status"]=="PASS" else 1

def demo():
    with tempfile.TemporaryDirectory(prefix="rowfox-demo-") as d:
        p=Path(d)
        (p/"source.csv").write_text("id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West\n",encoding="utf-8")
        (p/"draft.json").write_text('[{"id":"A","amount":"100.00","region":"North"},{"id":"B","amount":"100.00","region":"South"}]',encoding="utf-8")
        (p/"fixed.json").write_text('[{"id":"A","amount":"100","region":"North"},{"id":"B","amount":"90","region":"South"},{"id":"C","amount":"10","region":"West"}]',encoding="utf-8")
        a=read_table(p/"source.csv")
        bad=compare(a,read_table(p/"draft.json"),"id",["amount"])
        good=compare(a,read_table(p/"fixed.json"),"id",["amount"])
        spec=b'[{"label":"Revenue","op":"sum","column":"amount"},{"label":"Orders","op":"count"}]'
        claims=verify_claims(a,b"Revenue: 200\nOrders: 2\n",spec)
        print("DEMO 1/5 • Same total, different truth\n"+text_report(bad))
        print("\nDEMO 2/5 • Reconcile the corrected file\n"+text_report(good))
        print("\nDEMO 3/5 • Check the report's stated numbers\n"+text_report(claims))
        (p/"group.csv").write_text("region,total,orders\nNorth,110,1\nSouth,80,1\nWest,10,1\n",encoding="utf-8")
        grouped=group_compare(a,read_table(p/"group.csv"),["region"],"amount","total","orders")
        print("\nDEMO 4/5 • The global total matches; the regional totals do not\n"+text_report(grouped))
        draft=p/"contract.json"
        draft_result=draft_compare_contract(p/"source.csv",p/"fixed.json",draft,"id",["amount"])
        pin=draft_result["contract_sha256"] # synthetic demo only, not a real human approval
        current=run_contract(draft,pin)
        rp=p/"receipt.json";rp.write_text(json.dumps(make_receipt(current)),encoding="utf-8")
        replayed=replay_receipt(draft,rp,pin)
        (p/"fixed.json").write_text('[{"id":"C","amount":"10","region":"West"},{"id":"A","amount":"100","region":"North"},{"id":"B","amount":"90","region":"South"}]',encoding="utf-8")
        stale=False
        try:replay_receipt(draft,rp,pin)
        except InvalidInput:stale=True
        print("\nDEMO 5/5 • Reproduce against pinned inputs")
        print(f"Initial receipt reproduced: {replayed['receipt_reproduced']}; changed candidate bytes rejected: {stale}.")
        print("Synthetic digest for demonstration only; a real contract requires independent human review.")
        return 0 if bad["status"]=="FAIL" and good["status"]=="PASS" and claims["status"]=="FAIL" and grouped["status"]=="FAIL" and replayed["receipt_reproduced"] and stale else 2

def parser():
    p=argparse.ArgumentParser(prog="rowfox",description="Catch silent changes in AI-generated tables and report numbers.")
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="cmd",required=True)
    fast = sub.add_parser("gate", help="Exact keyed CSV/TSV check with counts, up to 10M rows per file")
    fast.add_argument("source")
    fast.add_argument("candidate")
    fast.add_argument("--key", required=True, action="append", help="Repeat for up to eight composite key columns")
    fast.add_argument("--numeric", action="append", default=[])
    fast.add_argument("--engine", choices=["auto","native","python"], default="auto")
    fast.add_argument("--json", action="store_true")
    comp=sub.add_parser("compare",help="Compare two tabular datasets by a stable unique key")
    comp.add_argument("source");comp.add_argument("candidate");comp.add_argument("--key",required=True,action="append",help="Key column; repeat for a composite key")
    comp.add_argument("--numeric",action="append",default=[],help="Exact decimal column; repeat as needed")
    comp.add_argument("--tolerance",default="0")
    comp.add_argument("--source-sheet");comp.add_argument("--candidate-sheet")
    comp.add_argument("--scale-scratch",help="Experimental Linux exact CSV comparison using this existing scratch directory")
    markdown=sub.add_parser("verify-markdown",help="Compare a trusted table to an explicit Markdown pipe table")
    markdown.add_argument("source");markdown.add_argument("candidate")
    mode=markdown.add_mutually_exclusive_group(required=True)
    mode.add_argument("--key",action="append",help="Key column; repeat for a composite key");mode.add_argument("--ordered",action="store_true")
    markdown.add_argument("--numeric",action="append",default=[])
    markdown.add_argument("--source-sheet");markdown.add_argument("--table-index",type=int)
    markdown.add_argument("--blank-as-empty",action="store_true")
    claims=sub.add_parser("claims",help="Recompute declared count/sum from source and compare report lines")
    claims.add_argument("source");claims.add_argument("report");claims.add_argument("--spec",required=True);claims.add_argument("--source-sheet")
    group=sub.add_parser("group",help="Recompute source group totals and compare an aggregate export")
    group.add_argument("source");group.add_argument("candidate");group.add_argument("--by",action="append",required=True)
    group.add_argument("--amount",required=True);group.add_argument("--total",required=True);group.add_argument("--count")
    group.add_argument("--tolerance",default="0");group.add_argument("--source-sheet");group.add_argument("--candidate-sheet")
    replay=sub.add_parser("replay",help="Re-run a previous receipt against the current files and independent contract pin")
    replay.add_argument("contract");replay.add_argument("receipt_file");replay.add_argument("--contract-sha256",required=True)
    contract=sub.add_parser("check",help="Run a user-reviewed, source-pinned delivery contract")
    contract.add_argument("contract");contract.add_argument("--contract-sha256",help="SHA-256 obtained independently before delivery")
    draft=sub.add_parser("draft",help="Create a new, unapproved source-pinned compare contract before generating candidate")
    draft.add_argument("source");draft.add_argument("candidate")
    draft.add_argument("--out",required=True);draft.add_argument("--key",required=True,action="append",help="Key column; repeat for a composite key")
    draft.add_argument("--numeric",action="append",default=[]);draft.add_argument("--tolerance",default="0")
    draft.add_argument("--source-sheet");draft.add_argument("--candidate-sheet")
    draft.add_argument("--json",action="store_true")
    contract.add_argument("--receipt",help="Write a new JSON receipt; requires a contract SHA-256 pin")
    contract.add_argument("--junit",help="Write a new minimal JUnit XML result (never overwrites)")
    xlsx=sub.add_parser("inspect-xlsx",help="Inspect every worksheet for mechanical workbook issues; no formula evaluation")
    xlsx.add_argument("candidate")
    xlsx.add_argument("--require-no-formulas",action="store_true",help="Require reviewed value-only workbook; formulas block instead of accepting unverified caches.")
    for c in (comp,claims,contract,group,replay,markdown,xlsx):
        c.add_argument("--json",action="store_true");c.add_argument("--html",help="Write a new local HTML report (never overwrites)")
        if c is not replay: c.add_argument("--redact",action="store_true",help="Redact keys, values and column names in output; hashes and counts remain.")
    mcp=sub.add_parser("mcp",help="Start the optional local read-only MCP server on stdio")
    mcp.add_argument("--root",required=True,help="Explicit authorized project directory")
    sub.add_parser("demo",help="Run five synthetic, offline demonstrations")
    sub.add_parser("doctor",help="Report available file adapters without changing anything")
    inspect_cmd=sub.add_parser("inspect",help="Suggest candidate key/numeric columns without exposing data values")
    inspect_cmd.add_argument("source")
    inspect_cmd.add_argument("--source-sheet")
    inspect_cmd.add_argument("--redact",action="store_true")
    inspect_cmd.add_argument("--json",action="store_true")
    skill=sub.add_parser("install-skill",help="Install the bundled skill in an explicit project; no overwrite")
    skill.add_argument("--client",choices=["codex","claude"],required=True)
    skill.add_argument("--project",required=True)
    skill.add_argument("--json",action="store_true")
    return p

def main(argv=None):
    args=parser().parse_args(argv)
    if isinstance(getattr(args,"key",None),list) and len(args.key)==1:args.key=args.key[0]
    try:
        if args.cmd == "gate":
            from .gate import gate
            r = gate(args.source, args.candidate, args.key, args.numeric, engine=args.engine)
            print(json.dumps(r) if args.json else
                  "Rowfox {status} ({engine}) | matched {matched_rows} | missing {missing_rows} | "
                  "added {added_rows} | changed {changed_rows} | columns changed {columns_changed}".format(**r))
            return 0 if r["status"] == "PASS" else 1
        if args.cmd=="mcp":
            from .mcp_server import main as mcp_main
            mcp_main(["--root",args.root])
            return 0
        if args.cmd=="demo": return demo()
        if args.cmd=="inspect-xlsx":
            from .xlsx_integrity import inspect_xlsx
            return render(inspect_xlsx(Path(args.candidate),args.redact,args.require_no_formulas),args)
        if args.cmd=="inspect":
            from .inspect_table import inspect_table
            r=inspect_table(read_table(Path(args.source),args.source_sheet),args.redact)
            if args.json:print(json.dumps(r,indent=2,ensure_ascii=True))
            else:
                print(f"Rows: {r['rows']} | candidate columns (review before use):")
                for c in r["columns"]:
                    print(f"  {printable(c['name'])}: unique={c['unique_nonempty']} decimal={c['plain_decimal_candidate']} empty={c['missing_or_empty']}")
                print(r["scope"])
            return 0
        if args.cmd=="install-skill":
            from .skill_install import install_skill
            result=install_skill(Path(args.project),args.client)
            print(json.dumps(result,indent=2) if args.json else f"Installed {result['relative_path']}. Reload the client. No global configuration changed.")
            return 0
        if args.cmd=="doctor":
            import importlib.util
            from .gate import _scan
            engine = "native + python" if _scan is not None else "python only"
            print(f"Rowfox {__version__}\nCSV/TSV/JSON: ready\nFile gate: {engine}\nXLSX: {'ready (optional openpyxl)' if importlib.util.find_spec('openpyxl') else 'unavailable; install rowfox[xlsx] or export CSV'}\nNetwork: not used\nNo files changed.")
            return 0
        if args.cmd=="draft":
            r=draft_compare_contract(Path(args.source),Path(args.candidate),Path(args.out),args.key,args.numeric,args.tolerance,args.source_sheet,args.candidate_sheet)
            print(json.dumps(r,indent=2,ensure_ascii=True) if args.json else "DRAFT created. Review criteria and retain this SHA-256 independently:\n"+r["contract_sha256"])
            return 0
        if args.cmd=="replay":
            r=replay_receipt(Path(args.contract),Path(args.receipt_file),args.contract_sha256)
        elif args.cmd=="group":
            r=group_compare(read_table(Path(args.source),args.source_sheet),read_table(Path(args.candidate),args.candidate_sheet),args.by,args.amount,args.total,args.count,args.tolerance,args.redact)
        elif args.cmd=="check":
            r=run_contract(Path(args.contract),args.contract_sha256,args.redact)
        elif args.cmd=="verify-markdown":
            from .markdown_tables import verify_markdown
            r=verify_markdown(read_table(Path(args.source),args.source_sheet),Path(args.candidate),key=args.key,ordered=args.ordered,numeric=args.numeric,table_index=args.table_index,blank_as_empty=args.blank_as_empty,redact=args.redact)
        elif args.cmd=="compare":
            from .core import compare_files
            if args.scale_scratch is not None:
                from .scale import compare_scaled
                r=compare_scaled(args.source,args.candidate,args.key,args.numeric,args.tolerance,
                                 args.redact,args.source_sheet,args.candidate_sheet,scratch=args.scale_scratch)
            else:
                r=compare_files(args.source,args.candidate,args.key,args.numeric,args.tolerance,
                                args.redact,args.source_sheet,args.candidate_sheet)
        else:
            r=verify_claims(read_table(Path(args.source),args.source_sheet),read_bytes(Path(args.report)),read_bytes(Path(args.spec)),args.redact)
        return render(r,args)
    except (InvalidInput,OSError) as e:
        message=str(e) if isinstance(e,InvalidInput) else "File could not be read or written."
        if getattr(args,"json",False): print(json.dumps({"schema":"reportrift.error.v1","status":"INVALID","error":message}))
        else: print("INVALID: "+message,file=sys.stderr)
        return 2
