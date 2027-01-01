import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from decimal import Decimal
from rowfox.core import read_table, InvalidInput, run_contract, make_receipt, replay_receipt
from rowfox.deliverables import assert_json, assert_artifact, verify_edits

class Deliverables(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def file(self,name,text):
        p=self.root/name;p.write_bytes(text.encode() if isinstance(text,str) else text);return p
    def test_json_pointer_escape_types(self):
        p=self.file("x.json",'{"a/b":{"~x":[true,1.00,null]},"secret":{"token":"abc"}}')
        a=[{"pointer":"/a~1b/~0x/0","op":"equals","value":True},{"pointer":"/a~1b/~0x/1","op":"equals","value":Decimal("1")},{"pointer":"/a~1b/~0x/2","op":"type","value":"null"},{"pointer":"/missing","op":"absent"},{"pointer":"/a~1b/~0x","op":"length","value":3},{"pointer":"","op":"type","value":"object"}]
        self.assertEqual(assert_json(p,a)["status"],"PASS")
        self.assertEqual(assert_json(p,[{"pointer":"/a~1b/~0x/0","op":"equals","value":1}])["status"],"FAIL")
        self.assertEqual(assert_json(p,[{"pointer":"/a~1b/~0x/01","op":"exists"}])["status"],"FAIL")
        r=assert_json(p,[{"pointer":"/secret/token","op":"equals","value":"abc"}],True)
        self.assertNotIn("secret",json.dumps(r));self.assertNotIn("abc",json.dumps(r))
    def test_json_missing_null_different(self):
        p=self.file("x.json",'{"n":null,"obj":{"v":true}}')
        self.assertEqual(assert_json(p,[{"pointer":"/n","op":"exists"}])["status"],"PASS")
        self.assertEqual(assert_json(p,[{"pointer":"/x","op":"equals","value":None}])["status"],"FAIL")
        self.assertEqual(assert_json(p,[{"pointer":"/obj","op":"equals","value":{"v":1}}])["status"],"FAIL")
    def test_json_invalid_policy(self):
        p=self.file("x.json","{}")
        for a in [[{"pointer":"x","op":"exists"}],[{"pointer":"/~2","op":"exists"}],[{"pointer":"","op":"length","value":True}],[{"pointer":"","op":"type","value":"integer"}],[{"pointer":"","op":"exec"}],[{"pointer":"","op":"exists","value":1}]]:
            with self.subTest(a=a),self.assertRaises(InvalidInput):assert_json(p,a)
        p=self.file("x.json",'{"id":1,"id":2}')
        with self.assertRaises(InvalidInput):assert_json(p,[{"pointer":"","op":"exists"}])
        p=self.file("x.json",'{"id":1e999999999999999999999999999}')
        with self.assertRaises(InvalidInput):assert_json(p,[{"pointer":"","op":"exists"}])
    def test_artifact_fingerprint_and_text(self):
        p=self.file("r.md","Summary\nApproved\n")
        sha=hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(assert_artifact(p,{"sha256":sha,"min_bytes":5,"max_bytes":50,"contains":["Summary"],"not_contains":["TODO"]})["status"],"PASS")
        self.assertEqual(assert_artifact(p,{"sha256":"0"*64})["status"],"FAIL")
        self.assertEqual(assert_artifact(p,{"not_contains":["Approved"]})["status"],"FAIL")
        for r in [{},{"max_bytes":True},{"min_bytes":6,"max_bytes":5},{"contains":[""]},{"sha256":"x"},{"exec":"x"}]:
            with self.subTest(r=r),self.assertRaises(InvalidInput):assert_artifact(p,r)
        p=self.file("binary",b'\xff')
        self.assertEqual(assert_artifact(p,{"min_bytes":1})["status"],"PASS")
        with self.assertRaises(InvalidInput):assert_artifact(p,{"contains":["x"]})
    def test_approved_edits_and_everything_else(self):
        a=read_table(self.file("s.csv","id,price,name\na,10,A\nb,20,B\n"))
        e=[{"row":"a","field":"price","before":10,"after":12}]
        for candidate,status in [("id,price,name\na,12.0,A\nb,20,B\n","PASS"),("id,price,name\na,10,A\nb,20,B\n","FAIL"),("id,price,name\na,12,A\nb,18,B\n","FAIL"),("id,price,name\na,12,A\n","FAIL"),("id,price,name\na,12,C\nb,20,B\n","FAIL")]:
            result=verify_edits(a,read_table(self.file("c.csv",candidate)),"id",["price"],e)
            self.assertEqual(result["status"],status)
        b=read_table(self.file("c.csv","id,price,name\na,12,A\nb,20,B\n"))
        for wrong in [[{**e[0],"before":11}],[{**e[0],"after":10}],[{**e[0],"field":"id"}],e+e,[{**e[0],"row":"c"}]]:
            with self.subTest(wrong=wrong),self.assertRaises(InvalidInput):verify_edits(a,b,"id",["price"],wrong)
    def test_mixed_contract_cli_junit_receipt_replay(self):
        a=self.file("source.csv","id,price\na,10\nb,20\n")
        c=self.file("target.csv","id,price\na,12\nb,20\n")
        j=self.file("result.json",'{"status":"done","count":2}')
        m=self.file("result.md","Summary\n")
        checks=[{"id":"edits","kind":"edit","source":a.name,"source_sha256":hashlib.sha256(a.read_bytes()).hexdigest(),"candidate":c.name,"key":"id","numeric":["price"],"changes":[{"row":"a","field":"price","before":10,"after":12}]},{"id":"json","kind":"json","candidate":j.name,"assertions":[{"pointer":"/count","op":"equals","value":2}]},{"id":"artifact","kind":"artifact","candidate":m.name,"rules":{"contains":["Summary"],"not_contains":["TODO"]}}]
        p=self.file("contract.json",json.dumps({"version":1,"checks":checks}))
        sha=hashlib.sha256(p.read_bytes()).hexdigest()
        receipt=self.root/"receipt.json";xml=self.root/"junit.xml"
        result=subprocess.run([sys.executable,"-m","rowfox","check",str(p),"--contract-sha256",sha,"--receipt",str(receipt),"--junit",str(xml),"--json"],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"],"PASS")
        self.assertEqual(ET.parse(xml).getroot().attrib["failures"],"0")
        self.assertTrue(replay_receipt(p,receipt,sha)["receipt_reproduced"])
        j.write_text('{"count":3}')
        m.write_text("TODO")
        result=run_contract(p,sha)
        self.assertEqual([x["result"]["status"] for x in result["checks"]],["PASS","FAIL","FAIL"])
        with self.assertRaises(InvalidInput):replay_receipt(p,receipt,sha)
        failxml=self.root/"failed.xml"
        proc=subprocess.run([sys.executable,"-m","rowfox","check",str(p),"--contract-sha256",sha,"--junit",str(failxml)],capture_output=True,text=True)
        self.assertEqual(proc.returncode,1,proc.stdout+proc.stderr)
        self.assertEqual(ET.parse(failxml).getroot().attrib["failures"],"2")
        proc=subprocess.run([sys.executable,"-m","rowfox","check",str(p),"--contract-sha256",sha,"--junit",str(failxml)],capture_output=True,text=True)
        self.assertEqual(proc.returncode,2)
    def test_manifest_rejects_paths_and_unknown(self):
        p=self.file("contract.json",json.dumps({"version":1,"checks":[{"id":"x","kind":"artifact","candidate":"../private","rules":{"min_bytes":1}}]}))
        with self.assertRaises(InvalidInput):run_contract(p)
        f=self.file("result.txt","x")
        p.write_text(json.dumps({"version":1,"checks":[{"id":"x","kind":"artifact","candidate":f.name,"rules":{"min_bytes":1},"extra":True}]}))
        with self.assertRaises(InvalidInput):run_contract(p)


class SkillInstallation(unittest.TestCase):
    def test_single_canonical_skill_manifest(self):
        from importlib.resources import files
        root=Path(__file__).parents[1]
        self.assertFalse((root/"rowfox"/"skill.md").exists())
        self.assertEqual(files("rowfox").joinpath("bundled_skill.txt").read_bytes(),(root/"skills/rowfox/SKILL.md").read_bytes())

    def test_project_clients_and_no_overwrite(self):
        from rowfox.skill_install import install_skill
        with tempfile.TemporaryDirectory() as temp:
            project=Path(temp)
            for client,dest in [("codex",".agents/skills/rowfox/SKILL.md"),("claude",".claude/skills/rowfox/SKILL.md")]:
                r=install_skill(project,client)
                self.assertEqual(r["relative_path"],dest)
                self.assertEqual((project/dest).read_text(),(Path(__file__).parents[1]/"skills/rowfox/SKILL.md").read_text())
                with self.assertRaises(InvalidInput):install_skill(project,client)
    def test_destination_symlink_rejected(self):
        import os
        from rowfox.skill_install import install_skill
        with tempfile.TemporaryDirectory() as temp,tempfile.TemporaryDirectory() as elsewhere:
            project=Path(temp)
            try:(project/".agents").symlink_to(elsewhere,target_is_directory=True)
            except OSError:self.skipTest("Symlinks unavailable")
            with self.assertRaises(InvalidInput):install_skill(project,"codex")
            self.assertEqual(list(Path(elsewhere).iterdir()),[])

if __name__=="__main__":unittest.main()
