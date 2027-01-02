"""Controlled relational adapter parity checks; third-party tests optional."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from lab import rowfox_benchmark as v1
from lab import rowfox_benchmark_v2 as v2


class ProjectionTests(unittest.TestCase):
    def test_sorting_and_truncation(self):
        left=[{"id":str(i),"v":"x"} for i in range(5100)]
        right=[{"id":str(i),"v":"y"} for i in range(5100)]
        expected=v1.report(left,right,"id",["id","v"],"a","b")
        diffs=[(r["id"],r["id"],"x","y") for r in reversed(left)]
        self.assertEqual(v2.project(diffs,["v"],5100,5100,"a","b"),expected)
        self.assertEqual(expected["findings_total"],5100)
        self.assertEqual(len(expected["findings"]),5000)

    def test_membership_and_cell_order(self):
        left=[{"id":"z","x":"before","y":"ü"},{"id":"a","x":"","y":"gone"}]
        right=[{"id":"z","x":"after","y":"!"},{"id":"b","x":"new","y":""}]
        rows=[("z","z","before","after","ü","!"),("a",None,"",None,"gone",None),(None,"b",None,"new",None,"")]
        self.assertEqual(v2.project(rows,["x","y"],2,2,"a","b"),v1.report(left,right,"id",["id","x","y"],"a","b"))


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in v2.REQUIRED),"optional competitor dependencies unavailable")
class AdapterTests(unittest.TestCase):
    def test_literal_and_duplicate_key_parity(self):
        import polars as pl
        import duckdb
        import orjson
        left=[{"id":"001","quote":"a, \"quote\"\nline","empty":""},
              {"id":"02","quote":"é","empty":"NA"},{"id":"3","quote":"old","empty":"null"}]
        header=list(left[0]);right=[dict(left[2],quote="new"),left[0],
                                    {"id":"4","quote":"new","empty":""}]
        con=duckdb.connect(":memory:",config={"threads":1})
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for ext in ("csv","json"):
                    a,b=[Path(tmp)/(p+"."+ext) for p in ("a","b")]
                    v1.write(a,left);v1.write(b,right)
                    expected=v1.report(left,right,"id",header,v1.sha(a.read_bytes()),v1.sha(b.read_bytes()))
                    self.assertEqual(v2.polars_report(a,b,"id",header,pl),expected)
                    self.assertEqual(v2.duckdb_report(a,b,"id",header,con),expected)
                    if ext=="json":
                        self.assertEqual(v1.adapter(a,b,"id",header,"orjson",{"orjson":orjson}),expected)
                    v1.write(b,right+[right[0]])
                    self.assertEqual(v2.polars_report(a,b,"id",header,pl),{"status":"INVALID"})
                    self.assertEqual(v2.duckdb_report(a,b,"id",header,con),{"status":"INVALID"})
        finally:con.close()


if __name__=="__main__":
    unittest.main()
