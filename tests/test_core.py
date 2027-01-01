import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from reportrift.core import compare, read_table, verify_claims, InvalidInput, decimal, load_json
from reportrift.cli import html_report

class Cases(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory()
        self.root=Path(self.d.name)
        self.a=self.put("a.csv","id,amount,zone\nA,100.00,N\nB,90.00,S\nC,10.00,W\n")
    def tearDown(self): self.d.cleanup()
    def put(self,name,text):
        p=self.root/name;p.write_text(text,encoding="utf-8");return p
    def result(self,contents,filename="b.csv",**kw):
        b=self.put(filename,contents)
        return compare(read_table(self.a),read_table(b),"id",["amount"],**kw)
    def test_equal_total_can_hide_loss(self):
        r=self.result("id,amount,zone\nA,100,N\nB,100,S\n")
        self.assertEqual(r["status"],"FAIL");self.assertEqual(r["missing_rows"],1)
        self.assertEqual(r["changed_rows"],1);self.assertTrue(r["totals"][0]["equal"])
    def test_reorder_and_decimal_equivalence(self):
        r=self.result("zone,id,amount\nW,C,10\nS,B,90\nN,A,100\n")
        self.assertEqual(r["status"],"PASS")
    def test_json_cross_format(self):
        r=self.result('[{"id":"A","amount":100,"zone":"N"},{"id":"B","amount":90.0,"zone":"S"},{"id":"C","amount":10,"zone":"W"}]',"b.json")
        self.assertEqual(r["status"],"PASS")
    def test_missing_column(self):
        r=self.result("id,amount\nA,100\nB,90\nC,10\n")
        self.assertEqual(r["findings"][0]["code"],"MISSING_COLUMN")
    def test_added_column(self):
        r=self.result("id,amount,zone,extra\nA,100,N,X\nB,90,S,X\nC,10,W,X\n")
        self.assertEqual(r["findings"][0]["code"],"ADDED_COLUMN")
    def test_extra_row(self):
        r=self.result("id,amount,zone\nA,100,N\nB,90,S\nC,10,W\nD,1,W\n")
        self.assertEqual(r["added_rows"],1)
    def test_duplicate_key(self):
        with self.assertRaises(InvalidInput): self.result("id,amount,zone\nA,100,N\nA,90,S\n")
    def test_blank_key(self):
        with self.assertRaises(InvalidInput): self.result("id,amount,zone\n,100,N\n")
    def test_missing_key(self):
        with self.assertRaises(InvalidInput): self.result("x,amount,zone\nA,100,N\n")
    def test_bad_number_in_missing_row(self):
        with self.assertRaises(InvalidInput): self.result("id,amount,zone\nD,NaN,N\n")
    def test_extra_decimal_precision(self):
        self.assertEqual(decimal("0.000000000000000000000000000001").as_tuple().exponent,-30)
    def test_tolerance_is_explicit(self):
        self.assertEqual(self.result("id,amount,zone\nA,100.01,N\nB,90,S\nC,10,W\n",tolerance="0.01")["status"],"PASS")
        self.assertEqual(self.result("id,amount,zone\nA,100.01,N\nB,90,S\nC,10,W\n")["status"],"FAIL")
    def test_negative_tolerance_rejected(self):
        with self.assertRaises(InvalidInput): self.result(self.a.read_text(),tolerance="-1")
    def test_csv_bad_width(self):
        with self.assertRaises(InvalidInput): read_table(self.put("b.csv","id,amount\nA,1,2\n"))
    def test_duplicate_csv_header(self):
        with self.assertRaises(InvalidInput): read_table(self.put("b.csv","id,id\nA,B\n"))
    def test_duplicate_json_field(self):
        with self.assertRaises(InvalidInput): load_json(b'[{"id":"A","id":"B"}]')
    def test_nonfinite_json(self):
        with self.assertRaises(InvalidInput): load_json(b'[{"x":NaN}]')
    def test_json_missing_column(self):
        with self.assertRaises(InvalidInput): read_table(self.put("b.json",'[{"id":"A","amount":1},{"id":"B"}]'))
    def test_no_rows(self):
        with self.assertRaises(InvalidInput): read_table(self.put("b.csv","id,amount\n"))
    def test_redacted_values(self):
        r=self.result("id,amount,zone\nA,999,N\nB,90,S\nC,10,W\n",redact=True)
        self.assertNotIn("999",json.dumps(r));self.assertEqual(r["findings"][0]["row"],"row-1")
    def test_precision_sum_no_binary_float(self):
        self.a=self.put("a.csv","id,amount\nA,0.1\nB,0.2\n")
        r=compare(read_table(self.a),read_table(self.put("b.csv","id,amount\nB,0.20\nA,0.10\n")),"id",["amount"])
        self.assertEqual(r["totals"][0]["source"],"0.3")
        self.assertEqual(r["status"],"PASS")
    def test_preserve_leading_zero_id(self):
        self.a=self.put("a.csv","id,amount\n01,10\n")
        r=compare(read_table(self.a),read_table(self.put("b.json",'[{"id":"1","amount":10}]')),"id",["amount"])
        self.assertEqual(r["missing_rows"],1);self.assertEqual(r["added_rows"],1)
    def test_null_not_empty_string(self):
        r=self.result('[{"id":"A","amount":100,"zone":null},{"id":"B","amount":90,"zone":"S"},{"id":"C","amount":10,"zone":"W"}]',"b.json")
        self.assertEqual(r["changed_rows"],1)
    def test_claims_mismatch(self):
        r=verify_claims(read_table(self.a),b"Revenue: 200\nOrders: 2\n",b'[{"label":"Revenue","op":"sum","column":"amount"},{"label":"Orders","op":"count"}]')
        self.assertEqual([c["status"] for c in r["claims"]],["PASS","MISMATCH"])
    def test_claims_duplicate_and_missing(self):
        r=verify_claims(read_table(self.a),b"Revenue: 200\nRevenue: 200\n",b'[{"label":"Revenue","op":"sum","column":"amount"},{"label":"Orders","op":"count"}]')
        self.assertEqual([c["status"] for c in r["claims"]],["DUPLICATE_CLAIM","MISSING_CLAIM"])
    def test_claims_invalid(self):
        r=verify_claims(read_table(self.a),b"Revenue: $200\n",b'[{"label":"Revenue","op":"sum","column":"amount"}]')
        self.assertEqual(r["claims"][0]["status"],"INVALID_CLAIM")
    def test_claims_valid(self):
        r=verify_claims(read_table(self.a),b"Revenue: 200.0\nOrders: 3\n",b'[{"label":"Revenue","op":"sum","column":"amount"},{"label":"Orders","op":"count"}]')
        self.assertEqual(r["status"],"PASS")
    def test_claims_empty_spec(self):
        with self.assertRaises(InvalidInput): verify_claims(read_table(self.a),b"",b"[]")
    def test_html_escapes_data(self):
        self.a=self.put("a.csv","id,amount,zone\nA,100,N\n")
        r=self.result("id,amount,zone\nA,100,<script>alert(1)</script>\n")
        self.assertIn("&lt;script&gt;",html_report(r));self.assertNotIn("<script>alert",html_report(r))
    def test_read_hash_matches_input(self):
        before=self.a.read_bytes();r=read_table(self.a)
        self.assertEqual(r.sha256,hashlib.sha256(before).hexdigest());self.assertEqual(self.a.read_bytes(),before)
    def test_tsv(self):
        r=self.result("id\tamount\tzone\nA\t100\tN\nB\t90\tS\nC\t10\tW\n","b.tsv")
        self.assertEqual(r["status"],"PASS")
    @unittest.skipUnless(importlib.util.find_spec("openpyxl"),"optional xlsx not installed")
    def test_xlsx_values_and_formula_reject(self):
        import openpyxl
        f=self.root/"b.xlsx";w=openpyxl.Workbook();s=w.active
        s.append(["id","amount","zone"]);s.append(["A",100,"N"]);s.append(["B",90,"S"]);s.append(["C",10,"W"]);w.save(f)
        self.assertEqual(compare(read_table(self.a),read_table(f),"id",["amount"])["status"],"PASS")
        s["B2"]="=SUM(1,2)";w.save(f)
        with self.assertRaises(InvalidInput): read_table(f)
    @unittest.skipUnless(importlib.util.find_spec("openpyxl"),"optional xlsx not installed")
    def test_xlsx_multiple_sheet_requires_explicit(self):
        import openpyxl
        f=self.root/"b.xlsx";w=openpyxl.Workbook();s=w.active;s.title="Data";s.append(["id","amount"]);s.append(["A",10]);w.create_sheet("Other");w.save(f)
        with self.assertRaises(InvalidInput): read_table(f)
        self.assertEqual(read_table(f,"Data").rows[0]["id"],"A")
    def test_cli_exit_codes_and_input_not_changed(self):
        b=self.put("b.csv","id,amount,zone\nA,100,N\n")
        raw=b.read_bytes()
        cmd=[sys.executable,"-m","reportrift","compare",str(self.a),str(b),"--key","id","--numeric","amount","--json"]
        p=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(p.returncode,1);self.assertEqual(json.loads(p.stdout)["status"],"FAIL");self.assertEqual(b.read_bytes(),raw)
        b.write_bytes(self.a.read_bytes())
        p=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(p.returncode,0)
        b.write_text("broken",encoding="utf-8")
        p=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(p.returncode,2)
    def test_cli_refuses_existing_html(self):
        f=self.put("result.html","existing")
        p=subprocess.run([sys.executable,"-m","reportrift","compare",str(self.a),str(self.a),"--key","id","--numeric","amount","--html",str(f)],capture_output=True)
        self.assertEqual(p.returncode,2);self.assertEqual(f.read_text(),"existing")
    def test_arbitrary_json_integer_error(self):
        with self.assertRaises(InvalidInput): load_json(b'{"a":'+b'9'*5000+b'}')
if __name__=="__main__": unittest.main()
