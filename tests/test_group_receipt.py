import hashlib,json,tempfile,unittest,subprocess,sys
from pathlib import Path
from reportrift.core import group_compare,read_table,InvalidInput,run_contract,make_receipt,replay_receipt
class GroupReceipt(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name)
        self.s=self.put("source.csv","id,region,amount\nA,N,100\nB,S,90\nC,W,10\n")
        self.c=self.put("candidate.csv","region,total,n\nN,100,1\nS,90,1\nW,10,1\n")
    def tearDown(self):self.t.cleanup()
    def put(self,n,s):
        p=self.p/n;p.write_text(s,encoding="utf-8");return p
    def sha(self,p):return hashlib.sha256(p.read_bytes()).hexdigest()
    def g(self,txt,**kwargs):
        self.c.write_text(txt,encoding="utf-8")
        return group_compare(read_table(self.s),read_table(self.c),["region"],"amount","total","n",**kwargs)
    def contract(self):
        return self.put("contract.json",json.dumps({"version":1,"checks":[{"id":"group","kind":"group","source":"source.csv","source_sha256":self.sha(self.s),"candidate":"candidate.csv","by":["region"],"amount":"amount","total":"total","count":"n"}]}))
    def test_equal_total_group_drift(self):
        r=self.g("region,total,n\nN,110,1\nS,80,1\nW,10,1\n")
        self.assertTrue(r["totals_equal"]);self.assertEqual(r["status"],"FAIL");self.assertEqual(len(r["findings"]),2)
    def test_counts_mismatch(self):
        r=self.g("region,total,n\nN,100,2\nS,90,1\nW,10,1\n")
        self.assertEqual(r["findings"][0]["code"],"GROUP_COUNT_MISMATCH")
    def test_missing_group(self):
        r=self.g("region,total,n\nN,100,1\nS,90,1\n")
        self.assertEqual(r["findings"][0]["code"],"MISSING_GROUP")
    def test_extra_group(self):
        r=self.g("region,total,n\nN,100,1\nS,90,1\nW,10,1\nE,0,0\n")
        self.assertEqual(r["findings"][0]["code"],"ADDED_GROUP")
    def test_group_duplicate_rejected(self):
        with self.assertRaises(InvalidInput):self.g("region,total,n\nN,50,1\nN,50,1\n")
    def test_noninteger_count_rejected(self):
        with self.assertRaises(InvalidInput):self.g("region,total,n\nN,100,1.5\n")
    def test_group_exact_decimal_and_multirow(self):
        self.s.write_text("id,region,amount\nA,N,0.1\nB,N,0.2\nC,W,10\n")
        r=self.g("region,total,n\nN,0.3,2\nW,10,1\n")
        self.assertEqual(r["status"],"PASS")
    def test_group_redaction(self):
        r=self.g("region,total,n\nN,999,1\nS,90,1\nW,10,1\n",redact=True)
        self.assertNotIn('999',json.dumps(r));self.assertEqual(r["findings"][0]["group"],"group-1")
    def test_receipt_requires_independent_pin(self):
        with self.assertRaises(InvalidInput):make_receipt(run_contract(self.contract()))
    def test_receipt_replay_true(self):
        c=self.contract();pin=self.sha(c)
        receipt=self.put("receipt.json",json.dumps(make_receipt(run_contract(c,pin))))
        self.assertTrue(replay_receipt(c,receipt,pin)["receipt_reproduced"])
    def test_stale_candidate_different_bytes_same_semantics(self):
        c=self.contract();pin=self.sha(c)
        receipt=self.put("receipt.json",json.dumps(make_receipt(run_contract(c,pin))))
        self.c.write_text("region,total,n\nS,90,1\nN,100,1\nW,10,1\n")
        self.assertEqual(run_contract(c,pin)["status"],"PASS")
        with self.assertRaises(InvalidInput):replay_receipt(c,receipt,pin)
    def test_edited_receipt_rejected(self):
        c=self.contract();pin=self.sha(c)
        r=make_receipt(run_contract(c,pin));r["result"]["checks"][0]["result"]["source_groups"]=19
        with self.assertRaises(InvalidInput):replay_receipt(c,self.put("receipt.json",json.dumps(r)),pin)
    def test_failed_receipt_reproduces_fail(self):
        c=self.contract();pin=self.sha(c)
        self.c.write_text("region,total,n\nN,110,1\nS,80,1\nW,10,1\n")
        receipt=self.put("receipt.json",json.dumps(make_receipt(run_contract(c,pin))))
        r=replay_receipt(c,receipt,pin);self.assertTrue(r["receipt_reproduced"]);self.assertEqual(r["status"],"FAIL")
    def test_cli_receipt_and_replay(self):
        c=self.contract();pin=self.sha(c);out=self.p/"receipt.json"
        r=subprocess.run([sys.executable,"-m","reportrift","check",str(c),"--contract-sha256",pin,"--receipt",str(out),"--json"],capture_output=True,text=True)
        self.assertEqual(r.returncode,0);self.assertTrue(out.exists())
        r=subprocess.run([sys.executable,"-m","reportrift","replay",str(c),str(out),"--contract-sha256",pin,"--json"],capture_output=True,text=True)
        self.assertEqual(r.returncode,0);self.assertTrue(json.loads(r.stdout)["receipt_reproduced"])
if __name__=="__main__": unittest.main()
