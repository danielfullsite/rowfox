import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from rowfox.core import InvalidInput, compare, read_table, run_contract, make_receipt, replay_receipt
from rowfox.xlsx_integrity import inspect_xlsx

try:
    import openpyxl
except ImportError:
    openpyxl = None


@unittest.skipIf(openpyxl is None, "optional openpyxl fixture writer not installed")
class WorkbookIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.file = self.root / "candidate.xlsx"

    def workbook(self, mode="clean"):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["id", "amount"])
        for i in range(1, 7):
            ws.append([f"K{i}", i])
        if mode=="numeric_change":ws["B3"]=99
        if mode=="explicit_error":ws["B3"]="#REF!"
        if mode=="uncached_formula":ws["B3"]="=1+1"
        if mode=="hidden_row":ws.row_dimensions[3].hidden=True
        if mode=="hidden_col":ws.column_dimensions["B"].hidden=True
        if mode=="numeric_text":ws["B3"]="2"
        if mode=="localized_text":ws["B3"]="1.234,56"
        if mode=="formula_gap":
            for i in range(2,8):ws[f"B{i}"]=f"=1+{i-2}"
            ws["B3"]=2
        if mode=="outside_error":
            ws2=wb.create_sheet("Other");ws2["A1"]="#REF!"
        if mode=="hidden_sheet_error":
            ws2=wb.create_sheet("Other");ws2["A1"]="#REF!";ws2.sheet_state="veryHidden"
        if mode=="hidden_sheet":
            ws2=wb.create_sheet("Other");ws2["A1"]="note";ws2.sheet_state="hidden"
        if mode=="broken_formula":ws["B3"]="=SUM(A1,#REF!)"
        if mode=="quoted_token":ws["B3"]='=IF(A1="a","#REF!","x")'
        if mode=="external":ws["B3"]="='[Other.xlsx]Sheet1'!A1"
        if mode=="empty":
            wb=openpyxl.Workbook()
        wb.save(self.file)
        wb.close()

    def modify(self, name, conversion, *, extra=None):
        result=io.BytesIO()
        with zipfile.ZipFile(self.file) as a, zipfile.ZipFile(result,"w",zipfile.ZIP_DEFLATED) as b:
            for entry in a.infolist():
                payload=a.read(entry)
                if entry.filename==name:payload=conversion(payload)
                b.writestr(entry,payload)
            if extra:
                b.writestr(extra[0],extra[1])
        self.file.write_bytes(result.getvalue())

    def set_formula_cache(self):
        # openpyxl uses <v></v> with lxml and <v /> without lxml.
        # Modify the actual XML node and assert the fixture was created.
        def set_cache(payload):
            root=ET.fromstring(payload)
            ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            cell=root.find(".//m:c[@r='B3']",ns)
            self.assertIsNotNone(cell)
            self.assertEqual(cell.find("m:f",ns).text,"1+1")
            value=cell.find("m:v",ns)
            self.assertIsNotNone(value)
            value.text="999"
            return ET.tostring(root,encoding="utf-8")
        self.modify("xl/worksheets/sheet1.xml",set_cache)

    def set_shared_formula(self):
        def set_shared(payload):
            root=ET.fromstring(payload)
            ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            formula=root.find(".//m:c[@r='B3']/m:f",ns)
            self.assertIsNotNone(formula)
            self.assertEqual(formula.text,"1+1")
            formula.text=None
            formula.attrib.update({"t":"shared","si":"999"})
            return ET.tostring(root,encoding="utf-8")
        self.modify("xl/worksheets/sheet1.xml",set_shared)

    def test_andon_shared_fixture_results(self):
        expected = {"clean":"PASS","numeric_change":"PASS","explicit_error":"FAIL",
                    "uncached_formula":"REVIEW","hidden_row":"REVIEW","numeric_text":"REVIEW",
                    "formula_gap":"REVIEW","outside_error":"FAIL"}
        for mode,status in expected.items():
            with self.subTest(mode=mode):
                self.workbook(mode)
                before=hashlib.sha256(self.file.read_bytes()).hexdigest()
                r=inspect_xlsx(self.file)
                self.assertEqual(r["status"],status)
                self.assertEqual(before,r["candidate_sha256"])
                self.assertEqual(before,hashlib.sha256(self.file.read_bytes()).hexdigest())
                self.assertEqual(r["coverage"]["worksheets_scanned"],2 if mode=="outside_error" else 1)
        self.workbook("formula_gap")
        self.assertEqual(inspect_xlsx(self.file)["counts"]["FORMULA_RUN_INTERRUPTED"],1)

    def test_extra_integrity_findings_and_redaction(self):
        for mode,code,status in (("hidden_sheet","HIDDEN_SHEET","REVIEW"),
                                 ("hidden_sheet_error","ERROR_CELL","FAIL"),
                                 ("hidden_col","HIDDEN_COLUMN","REVIEW"),
                                 ("localized_text","NUMERIC_TEXT","REVIEW"),
                                 ("broken_formula","BROKEN_REFERENCE","FAIL"),
                                 ("external","EXTERNAL_WORKBOOK_REFERENCE","REVIEW"),
                                 ("quoted_token","MISSING_FORMULA_CACHE","REVIEW")):
            with self.subTest(mode=mode):
                self.workbook(mode)
                r=inspect_xlsx(self.file,redact=True)
                self.assertEqual(r["status"],status)
                self.assertGreater(r["counts"][code],0)
                self.assertNotIn("Summary",json.dumps(r))
                self.assertNotIn("Other",json.dumps(r))
                if mode=="quoted_token":self.assertEqual(r["counts"]["BROKEN_REFERENCE"],0)
                if mode=="hidden_sheet_error":self.assertEqual(r["counts"]["HIDDEN_SHEET"],1)

    def test_cached_formula_coverage_untrusted(self):
        self.workbook("uncached_formula")
        self.set_formula_cache()
        r=inspect_xlsx(self.file)
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["coverage"]["formula_cells_not_recalculated"],1)
        self.assertEqual(r["coverage"]["formula_caches_not_validated"],1)
        strict=inspect_xlsx(self.file,require_no_formulas=True)
        self.assertEqual(strict["status"],"REVIEW")
        self.assertEqual(strict["counts"]["FORMULA_NOT_RECALCULATED"],1)
        self.set_shared_formula()
        self.assertEqual(inspect_xlsx(self.file)["status"],"REVIEW")
        self.assertEqual(inspect_xlsx(self.file)["counts"]["FORMULA_STRUCTURE_UNCHECKED"],1)

    def test_missing_sheet_malformed_and_empty(self):
        self.workbook("empty")
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("xl/_rels/workbook.xml.rels",lambda x:x.replace(b"worksheets/sheet1.xml",b"worksheets/missing.xml"))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("xl/worksheets/sheet1.xml",lambda x:x.replace(b'r="B3"',b'r="B999999"'))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("xl/worksheets/sheet1.xml",lambda x:x.replace(b'<v>2</v>',b'<v>not-a-number</v>'))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)

    def test_duplicate_workbook_inventory_invalid(self):
        self.workbook()
        self.modify("xl/workbook.xml",lambda x:x.replace(b"</sheets>",b"</sheets><sheets/>"))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
    def test_strict_formula_contract_blocks(self):
        self.workbook("uncached_formula")
        self.set_formula_cache()
        c=self.root/"contract.json";c.write_text(json.dumps({"version":1,"checks":[{"id":"workbook","kind":"xlsx_integrity","candidate":"candidate.xlsx","require_no_formulas":True}]}))
        r=run_contract(c);self.assertEqual(r["status"],"FAIL")
        self.assertEqual(r["checks"][0]["result"]["status"],"REVIEW")
        self.assertEqual(r["checks"][0]["result"]["counts"]["FORMULA_NOT_RECALCULATED"],1)
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file,require_no_formulas=1)
    def test_unresolved_external_reference_invalid(self):
        self.workbook()
        self.modify("xl/workbook.xml",lambda x:x.replace(b"</workbook>",b'<externalReferences><externalReference xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="missing"/></externalReferences></workbook>'))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
    def test_unsafe_xml_and_zip(self):
        self.workbook()
        self.modify("xl/worksheets/sheet1.xml",lambda x:b'<!DOCTYPE worksheet [<!ENTITY unsafe "x">]>'+x)
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("xl/worksheets/sheet1.xml",lambda x:x.decode().encode("utf-16"))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("xl/_rels/workbook.xml.rels",lambda x:x.replace(b'/xl/worksheets/sheet1.xml',b'../../outside.xml'))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("[Content_Types].xml",lambda x:x.replace(b"spreadsheetml.sheet.main+xml",b"ms-excel.sheet.macroEnabled.main+xml"))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)
        self.workbook()
        self.modify("xl/workbook.xml",lambda x:x,extra=("xl/workbook.xml",b"bad"))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)

    def test_shared_strings_and_index(self):
        self.workbook()
        self.modify("xl/_rels/workbook.xml.rels",lambda x:x.replace(b'</Relationships>',b'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml" Id="rId999"/></Relationships>'),
            extra=("xl/sharedStrings.xml",b'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><r><t>1.234</t></r><r><t>,56</t></r></si></sst>'))
        self.modify("xl/worksheets/sheet1.xml",lambda x:x.replace(b'<c r="B3" t="n"><v>2</v></c>',b'<c r="B3" t="s"><v>0</v></c>'))
        self.assertEqual(inspect_xlsx(self.file)["counts"]["NUMERIC_TEXT"],1)
        self.modify("xl/worksheets/sheet1.xml",lambda x:x.replace(b't="s"><v>0</v>',b't="s"><v>1</v>'))
        with self.assertRaises(InvalidInput):inspect_xlsx(self.file)

    def test_cli_and_pinned_contract_receipt(self):
        self.workbook()
        cmd=[sys.executable,"-m","rowfox","inspect-xlsx",str(self.file),"--json"]
        p=subprocess.run(cmd,capture_output=True,text=True,check=False)
        self.assertEqual(p.returncode,0)
        self.assertEqual(json.loads(p.stdout)["status"],"PASS")
        cp=self.root/"contract.json"
        cp.write_text(json.dumps({"version":1,"checks":[{"id":"workbook","kind":"xlsx_integrity","candidate":"candidate.xlsx"}]}))
        pin=hashlib.sha256(cp.read_bytes()).hexdigest()
        r=run_contract(cp,pin)
        self.assertEqual(r["status"],"PASS")
        receipt=self.root/"receipt.json";receipt.write_text(json.dumps(make_receipt(r)))
        self.assertTrue(replay_receipt(cp,receipt,pin)["receipt_reproduced"])
        self.workbook("hidden_row")
        p=subprocess.run(cmd,capture_output=True,text=True,check=False)
        self.assertEqual(p.returncode,1)
        self.assertEqual(json.loads(p.stdout)["status"],"REVIEW")
        r=run_contract(cp,pin)
        self.assertEqual(r["status"],"FAIL")
        self.assertEqual(r["checks"][0]["result"]["status"],"REVIEW")
        with self.assertRaises(InvalidInput):replay_receipt(cp,receipt,pin)
        self.workbook("empty")
        p=subprocess.run(cmd,capture_output=True,text=True,check=False)
        self.assertEqual(p.returncode,2)
        self.assertEqual(json.loads(p.stdout)["status"],"INVALID")

    def test_compare_existing_semantics_unchanged(self):
        self.workbook()
        source=self.root/"source.xlsx";source.write_bytes(self.file.read_bytes())
        self.assertEqual(compare(read_table(source,"Summary"),read_table(self.file,"Summary"),"id",["amount"])["status"],"PASS")
        self.workbook("numeric_change")
        self.assertEqual(compare(read_table(source,"Summary"),read_table(self.file,"Summary"),"id",["amount"])["status"],"FAIL")
        self.workbook("uncached_formula")
        with self.assertRaises(InvalidInput):read_table(self.file,"Summary")


if __name__=="__main__":unittest.main()
