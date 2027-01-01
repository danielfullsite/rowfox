import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class OutputTransaction(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        src=self.root/'source.csv';src.write_text('id,amount\nA,5\nB,7\n')
        (self.root/'target.csv').write_bytes(src.read_bytes())
        self.contract=self.root/'contract.json'
        self.contract.write_text(json.dumps({'version':1,'checks':[{'id':'rows','kind':'compare','source':'source.csv','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'candidate':'target.csv','key':'id','numeric':['amount']}]}))
        self.pin=hashlib.sha256(self.contract.read_bytes()).hexdigest()
        self.xml=self.root/'new.xml';self.receipt=self.root/'new.json';self.html=self.root/'new.html'
    def run_check(self,html=None,receipt=None,pin=True):
        args=[sys.executable,'-m','rowfox','check',str(self.contract),'--junit',str(self.xml),'--receipt',str(receipt or self.receipt),'--html',str(html or self.html),'--json']
        if pin:args+=['--contract-sha256',self.pin]
        return subprocess.run(args,capture_output=True,text=True)
    def test_existing_html_no_other_outputs(self):
        self.html.write_text('keep')
        cp=self.run_check()
        self.assertEqual(cp.returncode,2,cp.stdout+cp.stderr)
        self.assertFalse(self.xml.exists());self.assertFalse(self.receipt.exists())
        self.assertEqual(self.html.read_text(),'keep')
    def test_existing_receipt_no_other_outputs(self):
        self.receipt.write_text('keep')
        cp=self.run_check()
        self.assertEqual(cp.returncode,2,cp.stdout+cp.stderr)
        self.assertFalse(self.xml.exists());self.assertFalse(self.html.exists())
        self.assertEqual(self.receipt.read_text(),'keep')
    def test_invalid_suffix_has_no_outputs(self):
        bad=self.root/'wrong.txt'
        cp=self.run_check(html=bad)
        self.assertEqual(cp.returncode,2,cp.stdout+cp.stderr)
        self.assertFalse(bad.exists());self.assertFalse(self.xml.exists());self.assertFalse(self.receipt.exists())
    def test_missing_pin_has_no_outputs(self):
        cp=self.run_check(pin=False)
        self.assertEqual(cp.returncode,2,cp.stdout+cp.stderr)
        self.assertFalse(self.html.exists());self.assertFalse(self.xml.exists());self.assertFalse(self.receipt.exists())
    def test_failed_open_rolls_back_earlier_outputs(self):
        bad=self.root/'missing'/'new.html'
        cp=self.run_check(html=bad)
        self.assertEqual(cp.returncode,2,cp.stdout+cp.stderr)
        self.assertFalse(bad.exists());self.assertFalse(self.xml.exists());self.assertFalse(self.receipt.exists())
    def test_all_outputs_on_pass_and_no_overwrite(self):
        cp=self.run_check()
        self.assertEqual(cp.returncode,0,cp.stdout+cp.stderr)
        self.assertEqual(json.loads(cp.stdout)['status'],'PASS')
        old={p:p.read_bytes() for p in (self.xml,self.receipt,self.html)}
        cp=self.run_check()
        self.assertEqual(cp.returncode,2,cp.stdout+cp.stderr)
        self.assertEqual({p:p.read_bytes() for p in old},old)
    def test_all_outputs_on_comparison_fail(self):
        (self.root/'target.csv').write_text('id,amount\nA,6\nB,6\n')
        cp=self.run_check()
        self.assertEqual(cp.returncode,1,cp.stdout+cp.stderr)
        self.assertEqual(json.loads(cp.stdout)['status'],'FAIL')
        self.assertTrue(all(p.exists() for p in (self.xml,self.receipt,self.html)))
if __name__=='__main__':unittest.main()
