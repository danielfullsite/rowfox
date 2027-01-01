import hashlib,json,tempfile,unittest
from pathlib import Path
from reportrift.core import draft_compare_contract,run_contract,InvalidInput
class Draft(unittest.TestCase):
 def setUp(self):
    self.d=tempfile.TemporaryDirectory();self.p=Path(self.d.name)
    self.s=self.p/"source.csv";self.s.write_text("id,amount\nA,10\n")
    self.c=self.p/"future.csv";self.o=self.p/"contract.json"
 def tearDown(self):self.d.cleanup()
 def test_candidate_need_not_exist(self):
    r=draft_compare_contract(self.s,self.c,self.o,"id",["amount"])
    self.assertEqual(r["status"],"DRAFT");self.assertFalse(self.c.exists());self.assertFalse(r["candidate_read"])
    self.assertEqual(r["contract_sha256"],hashlib.sha256(self.o.read_bytes()).hexdigest())
    self.c.write_text("id,amount\nA,10\n")
    self.assertEqual(run_contract(self.o,r["contract_sha256"])["status"],"PASS")
 def test_no_overwrite(self):
    self.o.write_text("keep")
    with self.assertRaises(InvalidInput):draft_compare_contract(self.s,self.c,self.o,"id",["amount"])
    self.assertEqual(self.o.read_text(),"keep")
 def test_same_paths_rejected(self):
    with self.assertRaises(InvalidInput):draft_compare_contract(self.s,self.s,self.o,"id",["amount"])
 def test_unknown_key_rejected(self):
    with self.assertRaises(InvalidInput):draft_compare_contract(self.s,self.c,self.o,"bad",["amount"])
 def test_outside_candidate_rejected(self):
    with self.assertRaises(InvalidInput):draft_compare_contract(self.s,self.p.parent/"outside.csv",self.o,"id",["amount"])
if __name__=="__main__":unittest.main()
