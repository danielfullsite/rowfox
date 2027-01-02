import json,random,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from rowfox import core

class ExactEscapeReport(unittest.TestCase):
    def ref(self,a,b):
        with patch.object(core,"_text_table",None):
            try:return core.compare_files(a,b,"id",[])
            except core.InvalidInput:return {"status":"INVALID"}
    def actual(self,a,b):
        try:return core.compare_files(a,b,"id",[])
        except core.InvalidInput:return {"status":"INVALID"}
    def test_randomized_escape_and_fallback(self):
        rng=random.Random(1337)
        chars=['a','b','"','\\','\n','\r','\t','\b','\f','é','中','😀']
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.json",Path(d)/"b.json"
            for n in (1,5,30,100):
                for j in range(40):
                    rows=[{"id":str(i),"value":"".join(rng.choices(chars,k=48)),"other":"".join(rng.choices(chars,k=20))} for i in range(n)]
                    right=[dict(r) for r in rows]
                    for r in right[::2]:r["value"]+="\n\"\\"
                    rng.shuffle(right)
                    for p,rr in ((a,rows),(b,right)):p.write_bytes(json.dumps(rr,ensure_ascii=False,separators=(",",":")).encode())
                    self.assertEqual(self.ref(a,b),self.actual(a,b))
            cases=[b'[{"id":"1","v":"a\\u0022b"}]',b'[{"id":"1","v":"a\\/b"}]',b'[{"id":"\\u0031","v":"a"}]',b'[{"id":"1","\\u0076":"a"}]',b'[{"id":"1","v":"a\\q"}]',b'[{"id":"1","v":"a\\\\\\u0022b"}]',b'[{"id":"1","v":"a","\\u0076":"b"}]',b'[{"id":"1","v":"a\n"}]',b'[{"id":"1","v":"\\uD800"}]',b'[{"id":"1","v":"\\u0000"}]',b'[{"id":"1","v":"\\n"},{"id":"\\u0031","v":"x"}]',b'[{"id":"1","v":"\\n"}]x',b'[{"id":"1","v":"\\n\xff"}]']
            for raw in cases:
                a.write_bytes(raw);b.write_bytes(raw)
                self.assertEqual(self.ref(a,b),self.actual(a,b),raw)
    def test_mutated_bytes(self):
        rng=random.Random(867)
        raw=json.dumps([{"id":"1","v":"escape\nquote\"slash\\é"},{"id":"2","v":"ok"}],ensure_ascii=False,separators=(",",":")).encode()
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.json",Path(d)/"b.json";a.write_bytes(raw)
            for i in range(600):
                candidate=bytearray(raw)
                j=rng.randrange(len(candidate))
                if i%3==0:del candidate[j]
                elif i%3==1:candidate[j]=rng.randrange(256)
                else:candidate.insert(j,rng.randrange(256))
                b.write_bytes(candidate)
                self.assertEqual(self.ref(a,b),self.actual(a,b),(i,j))
    def test_native_specific_path(self):
        try:from rowfox import _escapescan
        except ImportError:self.skipTest("optional extension not built")
        if core._text_table is None:self.skipTest("portable mode")
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.json",Path(d)/"b.json"
            a.write_bytes(b'[{"id":"1","v":"x\\n"}]')
            b.write_bytes(b'[{"id":"1","v":"y\\n"}]')
            expected=self.ref(a,b)
            self.assertIsNotNone(_escapescan.json_canonical_escape_changes(a.read_bytes(),b.read_bytes(),b"id"))
            with patch.object(core,"_read_data",side_effect=AssertionError("unexpected reference fallback")):
                self.assertEqual(expected,self.actual(a,b))
if __name__=="__main__":unittest.main()
