import csv
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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

    def test_cli(self):
        for extra,rc in [(b"",0),(b"03,1,x\n",1),(b"01,1,x\n",2)]:
            self.b.write_bytes(self.a.read_bytes()+extra)
            r=subprocess.run([sys.executable,"-m","rowfox","gate",str(self.a),str(self.b),
                              "--key","id","--numeric","x","--json"],capture_output=True)
            self.assertEqual(r.returncode,rc)
            self.assertEqual(json.loads(r.stdout)["status"],["PASS","FAIL","INVALID"][rc])
