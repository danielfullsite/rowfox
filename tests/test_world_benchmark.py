"""Independent checks of the controlled benchmark's oracle and fixture mutation."""
import tempfile
import unittest
from pathlib import Path

from lab import rowfox_benchmark as bench


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{"id": "a", "amount": "01", "note": "a, \"quote\"\nline"},
                     {"id": "b", "amount": "02", "note": "é"}]
        self.header = list(self.rows[0])

    def test_matrix_cardinality(self):
        self.assertEqual(len(bench.DATASETS)*2*2*len(bench.SCENARIOS), 120)
        self.assertEqual(len(set(bench.SCENARIOS)), 10)

    def test_membership_and_cell_report(self):
        right = [{"id": "b", "amount": "03", "note": "é"},
                 {"id": "z", "amount": "01", "note": ""}]
        result = bench.report(self.rows, right, "id", self.header, "a", "b")
        self.assertEqual((result["missing_rows"],result["added_rows"],result["changed_rows"]), (1,1,1))
        self.assertEqual(result["findings"], [
            {"code": "MISSING_ROW", "row": "a"},
            {"code": "ADDED_ROW", "row": "z"},
            {"code": "CHANGED_CELL", "row": "b", "field": "amount", "expected": "02", "actual": "03"}])

    def test_truncation_count(self):
        a = [{"id": str(i), "value": "a"} for i in range(5100)]
        b = [{"id": str(i), "value": "b"} for i in range(5100)]
        r = bench.report(a,b,"id",["id","value"],"a","b")
        self.assertEqual(len(r["findings"]), 5000)
        self.assertEqual(r["findings_total"], 5100)
        self.assertTrue(r["findings_truncated"])

    def test_duplicate_invalid(self):
        with self.assertRaises(ValueError):
            bench.report(self.rows, self.rows + [self.rows[0]], "id", self.header, "a", "b")

    def test_roundtrip_and_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ("csv","json"):
                a,b = [Path(tmp)/(name+"."+ext) for name in ("a","b")]
                for scenario in bench.SCENARIOS:
                    for order in ("ordered","shuffled"):
                        right = bench.mutate(self.rows, "id", scenario, order)
                        bench.write(a,self.rows)
                        bench.write(b,right)
                        if scenario == "duplicate-key":
                            expected = {"status":"INVALID"}
                        else:
                            expected = bench.report(self.rows,right,"id",self.header,
                                                    bench.sha(a.read_bytes()),bench.sha(b.read_bytes()))
                            self.assertEqual(bench.adapter(a,b,"id",self.header,"stdlib",{}),expected)
                        self.assertEqual(bench.rowfox(a,b,"id",True),expected)
                        self.assertEqual(bench.rowfox(a,b,"id"),expected)


if __name__ == "__main__":
    unittest.main()
