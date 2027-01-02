import csv
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import hashlib

from rowfox.core import InvalidInput, compare, read_table
from rowfox.gate import gate, _scan


class TestGate(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.a = Path(d.name)/"a.csv"
        self.b = Path(d.name)/"b.csv"
        self.a.write_bytes(b"id,x,label\n01,1,NA\n02,+0.0,NULL\n")

    def check_pair(self, a, b, key="id", nums=("x",)):
        try:
            expected = compare(read_table(a), read_table(b), key, list(nums))
        except InvalidInput:
            for mode in ("auto", "python"):
                with self.assertRaises(InvalidInput):
                    gate(a,b,key,nums,engine=mode)
            return "INVALID"
        for mode in ("auto","python"):
            actual = gate(a,b,key,nums,engine=mode)
            for field in ("status","matched_rows","added_rows","missing_rows","changed_rows",
                          "source_rows","candidate_rows","source_sha256","candidate_sha256"):
                self.assertEqual(actual[field],expected[field],field)
        return expected["status"]

    @unittest.skipIf(sys.platform=="win32","competitive lab uses Unix resource API")
    def test_32_controls(self):
        from lab.competitive import suite
        count=0
        for label,status,a,b,key,nums in suite():
            with self.subTest(label=label):
                self.assertEqual(self.check_pair(a,b,key,nums),status)
            count+=1
        self.assertEqual(count,32)

    def test_lexical_boundaries(self):
        for val in ["-0", "+01.0", "000.10", "-0.001", "9"*60+"."+"0"*30,
                    "9"*61,"1."+"0"*31,".",".0","1.","+","NaN","1e2","01 0","-1"]:
            with self.subTest(val=val):
                self.b.write_text("label,x,id\r\nNULL,-0,02\r\nNA,"+val+",01")
                self.check_pair(self.a,self.b)

    def test_invalid_cannot_pass_even_for_identical_bytes(self):
        for raw in (b"",b"id,x\n",b"id,x\n1,x",b"id,x\n1,1,2",b"id,x\n1,1\n1,1",
                    b"id,x\na,1\nz,0\na,1",b"id,x\n ,1",b"id,x\n1,\xff",
                    b'id,x\n"unfinished,1',b"id,x\n1,1\n\n",b"id,x,x\n1,1,1"):
            self.b.write_bytes(raw)
            self.assertEqual(self.check_pair(self.b,self.b),"INVALID")

    def test_quotes_unicode_bom_and_delimiters(self):
        self.b=self.b.with_suffix(".tsv")
        self.b.write_bytes(b"\xef\xbb\xbflabel\tx\tid\r\nNULL\t-0\t02\r\nNA\t1.0\t01\r\n")
        self.assertEqual(self.check_pair(self.a,self.b),"PASS")
        self.b.write_text('id\tx\tlabel\n01\t1\t"café\nau lait"\n02\t0\tNULL\n',encoding="utf8")
        self.assertEqual(self.check_pair(self.a,self.b),"FAIL")
        self.assertEqual(gate(self.a,self.b,"id",["x"])["engine"],"python")

    def test_randomized_equivalence(self):
        rng=random.Random(302)
        for _ in range(100):
            a=[[str(i),str(i%4),str(i*i)] for i in range(40)]
            b=[row.copy() for row in a]
            rng.shuffle(b)
            for _ in range(rng.randrange(6)):
                rng.choice(b)[rng.randrange(3)]=rng.choice(["", "-0.00", "+1.0", "NA","000", "9"*60])
            for path,records in [(self.a,a),(self.b,b)]:
                with path.open("w",newline="") as f:
                    w=csv.writer(f)
                    w.writerow(["id","x","label"])
                    w.writerows(records)
            self.check_pair(self.a,self.b)

    @unittest.skipIf(_scan is None,"C++17 extension unavailable")
    def test_native_large_and_late_invalid(self):
        raw=b"id,x\n"+b"".join(f"{i:06d},1\n".encode() for i in range(100001))
        self.a.write_bytes(raw)
        self.b.write_bytes(raw+b"100002,2\n")
        r=gate(self.a,self.b,"id",["x"],engine="native")
        self.assertEqual((r["added_rows"],r["status"]),(1,"FAIL"))
        with self.b.open("ab") as f:
            f.write(b"000000,3\n")
        with self.assertRaises(InvalidInput):
            gate(self.a,self.b,"id",["x"],engine="native")

    @unittest.skipIf(_scan is None, "C++17 extension unavailable")
    def test_overlapped_hashes_preserve_exact_result(self):
        self.a.write_bytes(b"id,x,label\n01,1,NA\n02,0,NULL\n")
        for payload in (
            self.a.read_bytes(),
            b"id,x,label\n01,2,NA\n03,0,NULL\n",
            b'id,x,label\n01,1,"quoted, value"\n02,0,NULL\n',
        ):
            self.b.write_bytes(payload)
            expected = gate(self.a, self.b, "id", engine="python")
            expected.pop("engine")
            with patch("rowfox.gate._HASH_MIN_FILE", 1), patch("rowfox.gate._HASH_MIN_TOTAL", 1):
                actual = gate(self.a, self.b, "id")
                actual.pop("engine")
                self.assertEqual(actual, expected)
                self.assertEqual(actual["source_sha256"], hashlib.sha256(self.a.read_bytes()).hexdigest())
                self.assertEqual(actual["candidate_sha256"], hashlib.sha256(payload).hexdigest())
                with patch("rowfox.gate.ThreadPoolExecutor.submit", side_effect=RuntimeError("no threads")):
                    fallback = gate(self.a, self.b, "id")
                    fallback.pop("engine")
                    self.assertEqual(fallback, expected)
        self.b.write_bytes(b"id,x,label\n01,1,NA\n01,1,NA\n")
        with patch("rowfox.gate._HASH_MIN_FILE", 1), patch("rowfox.gate._HASH_MIN_TOTAL", 1):
            with self.assertRaises(InvalidInput):
                gate(self.a, self.b, "id")

    def test_cli(self):
        for extra,rc in [(b"",0),(b"03,1,x\n",1),(b"01,1,x\n",2)]:
            self.b.write_bytes(self.a.read_bytes()+extra)
            r=subprocess.run([sys.executable,"-m","rowfox","gate",str(self.a),str(self.b),
                              "--key","id","--numeric","x","--json"],capture_output=True)
            self.assertEqual(r.returncode,rc)
            self.assertEqual(json.loads(r.stdout)["status"],["PASS","FAIL","INVALID"][rc])

    def test_composite_gate(self):
        self.a.write_text("shop,id,x\na:b,c,1\na,b:c,2\na,c,3\n")
        self.b.write_text("id,x,shop\nc,3,a\nb:c,2.0,a\nc,1,a:b\n")
        r=subprocess.run([sys.executable,"-m","rowfox","gate",str(self.a),str(self.b),
                          "--key","shop","--key","id","--numeric","x","--json"],capture_output=True)
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(json.loads(r.stdout)["matched_rows"],3)
        for extra in ("c,4,a\n", "d,5, \n"):
            self.b.write_text("id,x,shop\nc,3,a\n"+extra)
            with self.assertRaises(InvalidInput):
                gate(self.a,self.b,["shop","id"],["x"])

    def test_late_invalid_number(self):
        for val in ("1","2"):
            self.a.write_text("id,x\n01,1\n02,bad\n")
            self.b.write_text(f"id,x\n01,{val}\n02,bad\n")
            self.check_pair(self.a,self.b)
