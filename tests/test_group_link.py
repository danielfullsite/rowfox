import asyncio
import importlib.util
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rowfox import core
from rowfox.core import InvalidInput, make_receipt, replay_receipt, run_contract


class GroupLink(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.put("source.csv", "id,store,amount\nA,N,100\nB,N,200\nC,S,300\n")
        self.detail = self.put("detail.csv", self.src.read_text())
        self.summary = self.put("summary.csv", "store,total,n\nN,300,2\nS,300,1\n")
        self.link = dict(id="link", kind="group_link", detail="detail.csv", summary="summary.csv",
                         by=["store"], amount="amount", total="total", count="n")
        self.compare = dict(id="rows", kind="compare", source="source.csv",
                            source_sha256=self.sha(self.src), candidate="detail.csv", key="id",
                            numeric=["amount"], tolerance="1")
        self.group = dict(id="summary", kind="group", source="source.csv", source_sha256=self.sha(self.src),
                          candidate="summary.csv", by=["store"], amount="amount", total="total", count="n")

    def put(self, name, contents):
        p = self.root / name
        p.write_text(contents, encoding="utf-8")
        return p

    def sha(self, p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def contract(self, *checks):
        return self.put("contract.json", json.dumps({"version": 1, "checks": checks}))

    def runchecks(self, *checks, redact=False):
        p = self.contract(*checks)
        return run_contract(p, self.sha(p), redact=redact)

    def test_clean_and_observed_digests(self):
        r = self.runchecks(self.compare, self.group, self.link)
        self.assertEqual(r["status"], "PASS")
        link = r["checks"][-1]["result"]
        self.assertEqual(link["relationship"], "delivered_detail_to_delivered_summary")
        self.assertEqual(link["source_sha256"], self.sha(self.detail))
        self.assertEqual(link["candidate_sha256"], self.sha(self.summary))

    def test_rounding_drift_accepted_by_old_policy_blocked_by_link(self):
        self.put("detail.csv", "id,store,amount\nA,N,101\nB,N,201\nC,S,301\n")
        self.assertEqual(self.runchecks(self.compare, self.group)["status"], "PASS")
        r = self.runchecks(self.compare, self.group, self.link)
        self.assertEqual([x["result"]["status"] for x in r["checks"]], ["PASS", "PASS", "FAIL"])
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual(r["checks"][-1]["result"]["source_total"], "603")

    def test_balanced_within_group(self):
        self.put("detail.csv", "id,store,amount\nB,N,199.00\nC,S,300\nA,N,101\n")
        self.assertEqual(self.runchecks(self.compare, self.group, self.link)["status"], "PASS")

    def test_cross_group_balanced_global_total(self):
        self.put("detail.csv", "id,store,amount\nA,N,101\nB,N,200\nC,S,299\n")
        r = self.runchecks(self.compare, self.group, self.link)["checks"][-1]["result"]
        self.assertTrue(r["totals_equal"])
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual(len(r["findings"]), 2)

    def test_group_tolerance_explicit(self):
        self.put("detail.csv", "id,store,amount\nA,N,101\nB,N,200\nC,S,300\n")
        self.assertEqual(self.runchecks(dict(self.link,tolerance="1"))["status"], "PASS")
        self.assertEqual(self.runchecks(self.link)["status"], "FAIL")

    def test_counts_missing_extra_groups_and_duplicates(self):
        for content,code in [
            ("store,total,n\nN,300,1\nS,300,1\n","GROUP_COUNT_MISMATCH"),
            ("store,total,n\nN,300,2\n","MISSING_GROUP"),
            ("store,total,n\nN,300,2\nS,300,1\nW,0,0\n","ADDED_GROUP")]:
            with self.subTest(code=code):
                self.put("summary.csv", content)
                self.assertIn(code,[x["code"] for x in self.runchecks(self.link)["checks"][0]["result"]["findings"]])
        self.put("summary.csv", "store,total,n\nN,300,2\nN,300,2\nS,300,1\n")
        with self.assertRaises(InvalidInput): self.runchecks(self.link)

    def test_bad_rules_and_missing_file(self):
        for extra in [dict(detail="missing.csv"),dict(summary="detail.csv"),
                      dict(by=[]),dict(by=["store","store"]),dict(by=[1]),
                      dict(tolerance="-1"),dict(detail_sheet=123),dict(unexpected=True),
                      dict(amount="missing"),dict(total="store")]:
            with self.subTest(extra=extra):
                with self.assertRaises(InvalidInput): self.runchecks(dict(self.link,**extra))

    def test_receipt_rechecks_both_delivered_artifacts(self):
        p=self.contract(self.compare,self.group,self.link);pin=self.sha(p)
        r=make_receipt(run_contract(p,pin))
        saved=self.put("receipt.json",json.dumps(r))
        self.assertTrue(replay_receipt(p,saved,pin)["receipt_reproduced"])
        for target,new in [(self.detail,"id,store,amount\nC,S,300\nA,N,100\nB,N,200\n"),
                           (self.summary,"store,total,n\nS,300,1\nN,300,2\n")]:
            with self.subTest(target=target.name):
                old=target.read_bytes()
                target.write_text(new)
                self.assertEqual(run_contract(p,pin)["status"],"PASS")
                with self.assertRaises(InvalidInput):replay_receipt(p,saved,pin)
                target.write_bytes(old)

    def test_change_between_table_checks_invalid_both_orders(self):
        for checks in [(self.compare,self.link),(self.link,self.compare)]:
            with self.subTest(order=checks[0]["kind"]):
                self.detail.write_bytes(self.src.read_bytes())
                calls=0;real=core.read_table
                def read(p,sheet=None):
                    nonlocal calls
                    result=real(p,sheet)
                    if Path(p).resolve()==self.detail.resolve():
                        calls+=1
                        if calls==1:
                            self.put("detail.csv","id,store,amount\nC,S,300\nA,N,100\nB,N,200\n")
                    return result
                with patch.object(core,"read_table",side_effect=read):
                    with self.assertRaisesRegex(InvalidInput,"bytes differ"):self.runchecks(*checks)

    def test_change_after_processing_invalid(self):
        real=core.group_compare
        def group(*args,**kwargs):
            r=real(*args,**kwargs)
            self.put("summary.csv","store,total,n\nS,300,1\nN,300,2\n")
            return r
        with patch.object(core,"group_compare",side_effect=group):
            with self.assertRaisesRegex(InvalidInput,"bytes changed"):self.runchecks(self.link)

    def test_cross_check_byte_guard_with_artifact_check(self):
        from rowfox import deliverables
        real=deliverables.assert_artifact
        def assertion(*args,**kwargs):
            r=real(*args,**kwargs)
            self.put("detail.csv","id,store,amount\nC,S,300\nA,N,100\nB,N,200\n")
            return r
        artifact=dict(id="artifact",kind="artifact",candidate="detail.csv",rules={"max_bytes":4096})
        with patch.object(deliverables,"assert_artifact",side_effect=assertion):
            with self.assertRaisesRegex(InvalidInput,"bytes differ"):self.runchecks(artifact,self.link)

    def test_redact(self):
        self.put("detail.csv","id,store,amount\nA,CONFIDENTIAL,123456789\n")
        r=self.runchecks(self.link,redact=True)
        dump=json.dumps(r)
        self.assertNotIn("CONFIDENTIAL",dump)
        self.assertNotIn("123456789",dump)
        self.assertEqual(r["checks"][0]["id"],"check-1")

    def test_same_workbook_distinct_worksheets(self):
        try: from openpyxl import Workbook
        except ImportError: self.skipTest("openpyxl unavailable")
        book=Workbook();d=book.active;d.title="Detail"
        for row in [("id","store","amount"),("A","N",100),("B","N",200),("C","S",300)]:d.append(row)
        s=book.create_sheet("Summary")
        for row in [("store","total","n"),("N",300,2),("S",300,1)]:s.append(row)
        book.save(self.root/"bundle.xlsx")
        check=dict(self.link, detail="bundle.xlsx",summary="bundle.xlsx",detail_sheet="Detail",summary_sheet="Summary")
        self.assertEqual(self.runchecks(check)["status"],"PASS")
        with self.assertRaises(InvalidInput): self.runchecks(dict(check,summary_sheet="Detail"))

    @unittest.skipUnless(importlib.util.find_spec("mcp"),"optional MCP SDK absent")
    def test_official_mcp_link_redaction_and_authorized_paths(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        self.put("detail.csv","id,store,amount\nA,INTERNAL-STORE,123456789\n")
        self.put(".hidden.csv",self.summary.read_text())
        files=[]
        for name,link in [("link.json",self.link),("hidden-link.json",dict(self.link,summary=".hidden.csv"))]:
            p=self.put(name,json.dumps({"version":1,"checks":[link]}))
            files.append((name,self.sha(p)))
        async def check():
            params=StdioServerParameters(command=sys.executable,args=["-m","rowfox","mcp","--root",str(self.root)])
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    for (name,pin),want in zip(files,["FAIL","INVALID"]):
                        result=await session.call_tool("check_reviewed_contract",{"contract":name,"approved_sha256":pin})
                        self.assertEqual(result.structuredContent["status"],want)
                        self.assertNotIn("INTERNAL-STORE",json.dumps(result.structuredContent))
                        self.assertNotIn("123456789",json.dumps(result.structuredContent))
        asyncio.run(check())

    def test_real_cli_json_receipt_and_replay(self):
        p=self.contract(self.compare,self.group,self.link);pin=self.sha(p);out=self.root/"receipt.json"
        def cli(*args):
            return subprocess.run([sys.executable,"-m","rowfox",*map(str,args)],capture_output=True,text=True)
        r=cli("check",p,"--contract-sha256",pin,"--receipt",out,"--json")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["checks"][-1]["result"]["relationship"],"delivered_detail_to_delivered_summary")
        r=cli("replay",p,out,"--contract-sha256",pin,"--json")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertTrue(json.loads(r.stdout)["receipt_reproduced"])
        self.put("detail.csv","id,store,amount\nA,N,101\nB,N,201\nC,S,301\n")
        r=cli("check",p,"--contract-sha256",pin,"--json")
        self.assertEqual(r.returncode,1,r.stderr)
        r=cli("replay",p,out,"--contract-sha256",pin,"--json")
        self.assertEqual(r.returncode,2,r.stderr)

if __name__=="__main__": unittest.main()
