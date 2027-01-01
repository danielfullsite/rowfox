import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from rowfox.core import compare,read_table,InvalidInput,run_contract,make_receipt,replay_receipt,draft_compare_contract
from rowfox.deliverables import verify_edits
from rowfox.markdown_tables import verify_markdown

class CompositeKeys(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name);self.keys=['site','invoice']
        self.source=self.put('source.csv','site,invoice,amount\nA,001,5\nB,001,7\n')
        self.target=self.put('target.csv','site,invoice,amount\nB,001,7\nA,001,5\n')
    def put(self,name,text):
        p=self.p/name;p.write_text(text);return p
    def compare(self,redact=False,key=None,num=None):
        return compare(read_table(self.source),read_table(self.target),self.keys if key is None else key,['amount'] if num is None else num,redact=redact)
    def test_competitor_control(self):
        self.assertEqual(self.compare()['status'],'PASS')
        with self.assertRaises(InvalidInput):self.compare(key='invoice')
    def test_equal_total_changed(self):
        self.target.write_text('site,invoice,amount\nA,001,6\nB,001,6\n')
        r=self.compare();self.assertEqual(r['status'],'FAIL');self.assertEqual(r['findings'][0]['row'],['A','001']);self.assertTrue(r['totals'][0]['equal'])
    def test_separator_collision(self):
        self.source.write_text('site,invoice,amount\nA|B,C,1\nA,B|C,2\n')
        self.target.write_text('site,invoice,amount\nA,B|C,2\nA|B,C,1\n')
        self.assertEqual(self.compare()['status'],'PASS')
    def test_blank_duplicate_missing_numeric_key(self):
        for text in ('site,invoice,amount\nA,001,5\nA,001,7\n','site,invoice,amount\nA, ,5\nB,001,7\n','site,amount\nA,5\nB,7\n'):
            self.target.write_text(text)
            with self.assertRaises(InvalidInput):self.compare()
        for key in ([],['site','site'],['site',7],['site','missing'],{'site':'invoice'}):
            with self.assertRaises(InvalidInput):self.compare(key=key)
        with self.assertRaises(InvalidInput):self.compare(num=['invoice'])
    def test_redaction(self):
        self.target.write_text('site,invoice,amount\nA,001,6\nB,001,6\n')
        r=self.compare(redact=True);s=json.dumps(r);self.assertNotIn('001',s);self.assertNotIn('"site"',s);self.assertNotIn('"invoice"',s);self.assertEqual(r['findings'][0]['row'],'row-1')
    def test_json_cross_format(self):
        self.target=self.put('target.json','[{"site":"A","invoice":"001","amount":5},{"site":"B","invoice":"001","amount":7}]')
        self.assertEqual(self.compare()['status'],'PASS')
    def test_markdown(self):
        md=self.put('target.md','|site|invoice|amount|\n|---|---|---|\n|B|001|7|\n|A|001|5|\n')
        self.assertEqual(verify_markdown(read_table(self.source),md,key=self.keys,numeric=['amount'])['status'],'PASS')
    def test_approved_edits(self):
        self.target.write_text('site,invoice,amount\nA,001,6\nB,001,7\n')
        edits=[{'row':['A','001'],'field':'amount','before':'5','after':'6'}]
        self.assertEqual(verify_edits(read_table(self.source),read_table(self.target),self.keys,['amount'],edits)['status'],'PASS')
        self.target.write_text('site,invoice,amount\nA,001,6\nB,001,6\n')
        self.assertEqual(verify_edits(read_table(self.source),read_table(self.target),self.keys,['amount'],edits)['status'],'FAIL')
        with self.assertRaises(InvalidInput):verify_edits(read_table(self.source),read_table(self.target),self.keys,['amount'],[{**edits[0],'field':'site'}])
    def test_cli_draft_check_and_replay(self):
        out=self.p/'contract.json';receipt=self.p/'receipt.json'
        cmd=[sys.executable,'-m','rowfox','draft',str(self.source),str(self.target),'--key','site','--key','invoice','--numeric','amount','--out',str(out),'--json']
        r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        pin=json.loads(r.stdout)['contract_sha256'];self.assertEqual(json.loads(out.read_text())['checks'][0]['key'],self.keys)
        self.target.write_text('site,invoice,amount\nA,001,6\nB,001,6\n')
        r=subprocess.run([sys.executable,'-m','rowfox','check',str(out),'--contract-sha256',pin,'--receipt',str(receipt),'--json'],capture_output=True,text=True)
        self.assertEqual(r.returncode,1,r.stdout+r.stderr)
        self.assertTrue(replay_receipt(out,receipt,pin)['receipt_reproduced'])
    def test_single_key_shape_unchanged(self):
        self.source.write_text('id,amount\n001,5\n');self.target.write_text('id,amount\n001,6\n')
        a,b=read_table(self.source),read_table(self.target)
        self.assertEqual(compare(a,b,'id',['amount']),compare(a,b,['id'],['amount']))
        self.assertEqual(compare(a,b,'id',['amount'])['findings'][0]['row'],'001')
if __name__=='__main__':unittest.main()
