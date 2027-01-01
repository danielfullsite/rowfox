import json,hashlib,tempfile,unittest,subprocess,sys
from pathlib import Path
from reportrift.core import run_contract, InvalidInput
class Contract(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name)
        self.s=self.put("source.csv","id,amount\nA,10\nB,20\n")
        self.c=self.put("candidate.csv","id,amount\nA,10\nB,20\n")
        self.spec=self.put("spec.json",'[{"label":"Total","op":"sum","column":"amount"}]')
        self.r=self.put("report.md","Total: 30\n")
        self.data={"version":1,"checks":[{"id":"rows","kind":"compare","source":"source.csv","source_sha256":self.sha(self.s),"candidate":"candidate.csv","key":"id","numeric":["amount"]},{"id":"claims","kind":"claims","source":"source.csv","source_sha256":self.sha(self.s),"report":"report.md","spec":"spec.json","spec_sha256":self.sha(self.spec)}]}
    def tearDown(self):self.t.cleanup()
    def put(self,name,s):p=self.p/name;p.write_text(s,encoding="utf-8");return p
    def sha(self,p):return hashlib.sha256(p.read_bytes()).hexdigest()
    def manifest(self):return self.put("contract.json",json.dumps(self.data))
    def test_good_contract(self):
        p=self.manifest();r=run_contract(p,self.sha(p))
        self.assertEqual(r["status"],"PASS");self.assertTrue(r["contract_pin_verified"]);self.assertEqual(len(r["checks"]),2)
    def test_mismatch_no_certification(self):
        self.r.write_text("Total: 33\n")
        r=run_contract(self.manifest());self.assertEqual(r["status"],"FAIL");self.assertFalse(r["contract_pin_verified"])
    def test_source_pin_changed(self):
        self.s.write_text("id,amount\nA,99\nB,20\n")
        with self.assertRaises(InvalidInput):run_contract(self.manifest())
    def test_spec_pin_changed(self):
        self.spec.write_text('[{"label":"Total","op":"count"}]')
        with self.assertRaises(InvalidInput):run_contract(self.manifest())
    def test_contract_pin_changed(self):
        with self.assertRaises(InvalidInput):run_contract(self.manifest(),"0"*64)
    def test_traversal(self):
        self.data["checks"][0]["source"]="../other.csv"
        with self.assertRaises(InvalidInput):run_contract(self.manifest())
    def test_duplicate_id(self):
        self.data["checks"][1]["id"]="rows"
        with self.assertRaises(InvalidInput):run_contract(self.manifest())
    def test_unknown_kind(self):
        self.data["checks"][0]["kind"]="exec"
        with self.assertRaises(InvalidInput):run_contract(self.manifest())
    def test_boolean_version(self):
        self.data["version"]=True
        with self.assertRaises(InvalidInput):run_contract(self.manifest())
    def test_cli_contract(self):
        p=self.manifest();r=subprocess.run([sys.executable,"-m","reportrift","check",str(p),"--json","--contract-sha256",self.sha(p)],capture_output=True,text=True)
        self.assertEqual(r.returncode,0);self.assertEqual(json.loads(r.stdout)["schema"],"reportrift.contract.v1")
if __name__=="__main__":unittest.main()
