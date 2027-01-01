"""Independent, synthetic workbook-integrity scope comparison.

Requires the optional openpyxl fixture writer and inspected Andon source on
PYTHONPATH, pinned to commit d6615790343e07dc4c5b28163a3d298e9e0c1608.
Writes no persistent workbook and performs no external access.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import platform
import openpyxl
import andon
from andon.spec import Spec
from rowfox import __version__
from rowfox.xlsx_integrity import inspect_xlsx

def workbook(path,mode):
    wb=openpyxl.Workbook();ws=wb.active;ws.title="Summary"
    ws.append(["id","amount"])
    for i in range(1,7):ws.append([f"K{i}",i])
    if mode=="numeric_change":ws["B3"]=99
    if mode=="explicit_error":ws["B3"]="#REF!"
    if mode=="uncached_formula":ws["B3"]="=1+1"
    if mode=="hidden_row":ws.row_dimensions[3].hidden=True
    if mode=="numeric_text":ws["B3"]="2"
    if mode=="typed_over_formula":
        for i in range(2,8):ws[f"B{i}"]=f"=1+{i-2}"
        ws["B3"]=2
    if mode=="unchecked_sheet_error":
        ws2=wb.create_sheet("Other")
        ws2["A1"]="#REF!"
    wb.save(path);wb.close()

cases=[]
with TemporaryDirectory() as tmp:
    root=Path(tmp)
    path=root/"candidate.xlsx"
    for name in ("correct","numeric_change","explicit_error","uncached_formula","hidden_row",
                 "numeric_text","typed_over_formula","unchecked_sheet_error"):
        workbook(path,name)
        spec=Spec.from_dict({"version":1,"sources":{"book":"candidate.xlsx"},
                            "checks":[{"excel.integrity":{"source":"book"}}]},root)
        a=andon.run(spec)
        r=inspect_xlsx(path)
        cases.append({"case":name,"rowfox_candidate":r["status"],"rowfox_findings":r["findings"],
                      "rowfox_counts":r["counts"],"coverage":r["coverage"],"andon":a.verdict,
                      "andon_exit":a.exit_code(),"andon_strict_exit":a.exit_code(strict=True),
                      "andon_check":a.results[0].to_dict()})
print(json.dumps({"rowfox_base_version":__version__,"addon":"unpublished integrity candidate",
   "andon_source_commit":"d6615790343e07dc4c5b28163a3d298e9e0c1608",
   "python":platform.python_version(),"openpyxl_fixture_version":openpyxl.__version__,
   "scope":"Crafted mechanical workbook fixtures, no source equivalence or formula recalculation. REVIEW is non-acceptance in candidate Rowfox; Andon strict review is also non-acceptance. A changed literal alone is outside both independent scans.","cases":cases},indent=2))
