import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from reportrift.core import read_table,run_contract,InvalidInput,make_receipt,replay_receipt
from reportrift.markdown_tables import verify_markdown,read_markdown

class MarkdownTables(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def file(self,name,content):
        p=self.root/name;p.write_text(content,encoding="utf8");return p
    def test_keyed_reorder_scientific_exact(self):
        a=read_table(self.file("a.csv","id,amount,note\nA,123456789.123,alpha\nB,0.1,beta\n"))
        b=self.file("b.md","## sheet\n| id | amount | note |\n| --- | ---: | --- |\n| B | 1e-1 | beta |\n| A | 1.23456789123e+08 | alpha |\n")
        self.assertEqual(verify_markdown(a,b,key="id",numeric=["amount"])["status"],"PASS")
        self.assertEqual(verify_markdown(a,b,ordered=True,numeric=["amount"])["status"],"FAIL")
        b.write_text(b.read_text().replace('1.23456789123e+08','1.234568e+08'))
        r=verify_markdown(a,b,key="id",numeric=["amount"])
        self.assertEqual(r["status"],"FAIL");self.assertEqual(r["comparison"]["findings"][0]["actual"],"123456800")
    def test_ordered_one_column_and_shape(self):
        a=read_table(self.file("a.csv","money\n123456789.123\n0.1\n"))
        b=self.file("b.md","| money |\n| --- |\n| 1.234568e+08 |\n| 1.000000e-01 |")
        self.assertEqual(verify_markdown(a,b,ordered=True,numeric=["money"])["status"],"FAIL")
        b.write_text("| money |\n| --- |\n| 123456789.123 |\n| 0.1 |")
        self.assertEqual(verify_markdown(a,b,ordered=True,numeric=["money"])["status"],"PASS")
        b.write_text("| money |\n| --- |\n| 0.1 |")
        self.assertEqual(verify_markdown(a,b,ordered=True,numeric=["money"])["status"],"FAIL")
    def test_multiple_table_selection(self):
        a=read_table(self.file("a.csv","id,value\nA,one\n"))
        b=self.file("b.md","| id | value |\n| --- | --- |\n| A | wrong |\n\n## selected\n| id | value |\n| --- | --- |\n| A | one |")
        with self.assertRaises(InvalidInput):verify_markdown(a,b,key="id")
        self.assertEqual(verify_markdown(a,b,key="id",table_index=2)["status"],"PASS")
        for i in [0,3,True]:
            with self.assertRaises(InvalidInput):verify_markdown(a,b,key="id",table_index=i)
    def test_block_ambiguous_markup_and_invalid_table(self):
        a=read_table(self.file("a.csv","id,value\nA,one\n"))
        for content in ["    | id | value |\n    | --- | --- |\n    | A | one |","| id | value |\n| --- | --- |\n| A | *one* |","| id | _value_ |\n| --- | --- |\n| A | one |","```\n| id | value |\n| --- | --- |\n| A | one |\n```","| id | value |\n| -- | --- |\n| A | one |","| id | value |\n| --- | --- |\n| A |","| id | value |\n| --- | --- |\n| A | **one** |","| id | value |\n| --- | --- |\n| A | one","| id | id |\n| --- | --- |\n| A | one |"]:
            with self.subTest(content=content),self.assertRaises(InvalidInput):verify_markdown(a,self.file("b.md",content),key="id")
    def test_markdown_escape_and_null_policy(self):
        from reportrift.core import Table
        a=Table(["id","value"],[{"id":"A","value":"a|b"},{"id":"B","value":None}],"a"*64,"xlsx")
        b=self.file("b.md","| id | value |\n| --- | --- |\n| A | a\\|b |\n| B | |")
        self.assertEqual(verify_markdown(a,b,key="id")["status"],"FAIL")
        self.assertEqual(verify_markdown(a,b,key="id",blank_as_empty=True)["status"],"PASS")
    def test_contract_receipt_and_cli(self):
        a=self.file("a.csv","id,value\nA,1.0\n")
        b=self.file("b.md","| id | value |\n| --- | --- |\n| A | 1e0 |")
        source_sha=hashlib.sha256(a.read_bytes()).hexdigest()
        p=self.file("contract.json",json.dumps({"version":1,"checks":[{"id":"ingest","kind":"markdown","source":a.name,"source_sha256":source_sha,"candidate":b.name,"key":"id","numeric":["value"]}]}))
        pin=hashlib.sha256(p.read_bytes()).hexdigest();r=run_contract(p,pin);self.assertEqual(r["status"],"PASS")
        receipt=self.file("receipt.json",json.dumps(make_receipt(r)))
        self.assertTrue(replay_receipt(p,receipt,pin)["receipt_reproduced"])
        result=subprocess.run([sys.executable,"-m","reportrift","verify-markdown",str(a),str(b),"--key","id","--numeric","value","--json"],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        self.assertEqual(json.loads(result.stdout)["candidate_sha256"],hashlib.sha256(b.read_bytes()).hexdigest())
        b.write_text(b.read_text().replace('1e0','2e0'))
        self.assertEqual(run_contract(p,pin)["status"],"FAIL")
        with self.assertRaises(InvalidInput):replay_receipt(p,receipt,pin)
    def test_required_explicit_mode_and_overflow(self):
        a=read_table(self.file("a.csv","id,value\nA,1\n"))
        b=self.file("b.md","| id | value |\n| --- | --- |\n| A | 1e999 |")
        for kwargs in [{},{"key":"id","ordered":True},{"key":"id","numeric":["value"]},{"key":"id","ordered":"yes"}]:
            with self.assertRaises(InvalidInput):verify_markdown(a,b,**kwargs)

if __name__=="__main__":unittest.main()
