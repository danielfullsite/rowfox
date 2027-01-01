from __future__ import annotations
import argparse
import html
import json
import sys
import tempfile
from pathlib import Path
from . import __version__
from .core import compare, verify_claims, read_table, read_bytes, InvalidInput, run_contract

def printable(s):
    # Escape control codes in terminal output, including ESC/newlines.
    return json.dumps(s,ensure_ascii=True) if isinstance(s,str) else str(s)

def text_report(r):
    lines=[f"ReportRift {r['status']}"]
    if r["schema"].endswith("compare.v1"):
        lines.append(f"Rows: source {r['source_rows']} | candidate {r['candidate_rows']} | matched {r['matched_rows']}")
        lines.append(f"Missing: {r['missing_rows']} | added: {r['added_rows']} | changed: {r['changed_rows']}")
        for t in r["totals"]:
            lines.append(f"Total {printable(t['field'])}: {t['source']} -> {t['candidate']} ({'same' if t['equal'] else 'different'})")
        for f in r["findings"]:
            parts=[f["code"]]+[f"{k}={printable(v)}" for k,v in f.items() if k!="code"]
            lines.append("  "+" ".join(parts))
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
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ReportRift | {state}</title>
<style>:root{{color-scheme:dark}}body{{margin:0;background:#0c1020;color:#e7eaf1;font:16px system-ui}}main{{max-width:850px;margin:48px auto;padding:24px}}small{{letter-spacing:.16em;color:#b8becd}}h1{{font-size:clamp(32px,6vw,66px);margin:.3em 0}}.badge{{background:{color};color:#0c1020;padding:10px 18px;border-radius:99px;font-weight:800;display:inline-block}}pre{{background:#181e32;border:1px solid #333b55;border-radius:14px;padding:24px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65}}p{{color:#bec5d7}}</style>
<main><small>REPORTRIFT / LOCAL EVIDENCE</small><h1>Trust the rows.<br>Not the headline.</h1><span class="badge">{state}</span><p>Deterministic result for the supplied data and declared scope.</p><pre>{safe}</pre><p>No external requests. Check the original sources and review everything outside the declared scope.</p></main></html>"""

def render(r,args):
    if args.html:
        path=Path(args.html)
        if path.suffix.lower()!=".html": raise InvalidInput("HTML output must have .html suffix.")
        # No accidental overwrite of source or previous report.
        try:
            with path.open("x",encoding="utf-8") as f: f.write(html_report(r))
        except FileExistsError as e: raise InvalidInput("HTML output already exists; choose a new path.") from e
    print(json.dumps(r,indent=2,ensure_ascii=True) if args.json else text_report(r))
    return 0 if r["status"]=="PASS" else 1

def demo():
    with tempfile.TemporaryDirectory(prefix="reportrift-demo-") as d:
        p=Path(d)
        (p/"source.csv").write_text("id,amount,region\nA,100.00,North\nB,90.00,South\nC,10.00,West\n",encoding="utf-8")
        (p/"draft.json").write_text('[{"id":"A","amount":"100.00","region":"North"},{"id":"B","amount":"100.00","region":"South"}]',encoding="utf-8")
        (p/"fixed.json").write_text('[{"id":"A","amount":"100","region":"North"},{"id":"B","amount":"90","region":"South"},{"id":"C","amount":"10","region":"West"}]',encoding="utf-8")
        a=read_table(p/"source.csv")
        bad=compare(a,read_table(p/"draft.json"),"id",["amount"])
        good=compare(a,read_table(p/"fixed.json"),"id",["amount"])
        spec=b'[{"label":"Revenue","op":"sum","column":"amount"},{"label":"Orders","op":"count"}]'
        claims=verify_claims(a,b"Revenue: 200\nOrders: 2\n",spec)
        print("DEMO 1/3 • Same total, different truth\n"+text_report(bad))
        print("\nDEMO 2/3 • Reconcile the corrected file\n"+text_report(good))
        print("\nDEMO 3/3 • Check the report's stated numbers\n"+text_report(claims))
        return 0 if bad["status"]=="FAIL" and good["status"]=="PASS" and claims["status"]=="FAIL" else 2

def parser():
    p=argparse.ArgumentParser(prog="reportrift",description="Catch silent changes in AI-generated tables and report numbers.")
    p.add_argument("--version",action="version",version=__version__)
    sub=p.add_subparsers(dest="cmd",required=True)
    comp=sub.add_parser("compare",help="Compare two tabular datasets by a stable unique key")
    comp.add_argument("source");comp.add_argument("candidate");comp.add_argument("--key",required=True)
    comp.add_argument("--numeric",action="append",default=[],help="Exact decimal column; repeat as needed")
    comp.add_argument("--tolerance",default="0")
    comp.add_argument("--source-sheet");comp.add_argument("--candidate-sheet")
    claims=sub.add_parser("claims",help="Recompute declared count/sum from source and compare report lines")
    claims.add_argument("source");claims.add_argument("report");claims.add_argument("--spec",required=True);claims.add_argument("--source-sheet")
    contract=sub.add_parser("check",help="Run a user-reviewed, source-pinned delivery contract")
    contract.add_argument("contract");contract.add_argument("--contract-sha256",help="SHA-256 obtained independently before delivery")
    for c in (comp,claims,contract):
        c.add_argument("--json",action="store_true");c.add_argument("--html",help="Write a new local HTML report (never overwrites)")
        c.add_argument("--redact",action="store_true",help="Redact keys, values and column names in output; hashes and counts remain.")
    sub.add_parser("demo",help="Run three synthetic, offline demonstrations")
    sub.add_parser("doctor",help="Report available file adapters without changing anything")
    return p

def main(argv=None):
    args=parser().parse_args(argv)
    try:
        if args.cmd=="demo": return demo()
        if args.cmd=="doctor":
            import importlib.util
            print(f"ReportRift {__version__}\nCSV/TSV/JSON: ready\nXLSX: {'ready (optional openpyxl)' if importlib.util.find_spec('openpyxl') else 'unavailable; install reportrift[xlsx] or export CSV'}\nNetwork: not used\nNo files changed.")
            return 0
        if args.cmd=="check":
            r=run_contract(Path(args.contract),args.contract_sha256,args.redact)
        elif args.cmd=="compare":
            a=read_table(Path(args.source),args.source_sheet); b=read_table(Path(args.candidate),args.candidate_sheet)
            r=compare(a,b,args.key,args.numeric,args.tolerance,args.redact)
        else:
            r=verify_claims(read_table(Path(args.source),args.source_sheet),read_bytes(Path(args.report)),read_bytes(Path(args.spec)),args.redact)
        return render(r,args)
    except (InvalidInput,OSError) as e:
        message=str(e) if isinstance(e,InvalidInput) else "File could not be read or written."
        if getattr(args,"json",False): print(json.dumps({"schema":"reportrift.error.v1","status":"INVALID","error":message}))
        else: print("INVALID: "+message,file=sys.stderr)
        return 2
