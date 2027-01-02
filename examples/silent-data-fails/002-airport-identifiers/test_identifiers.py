"""Standalone regression. Replace load() with your application's reader."""

import csv
import tempfile
import unittest
from pathlib import Path

from rowfox.core import compare_files


def load(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class TestIdentifiers(unittest.TestCase):
    def compare(self, change):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "expected.csv"
            out = Path(folder) / "actual.csv"
            source.write_bytes(b"id,value\nr0,1E2\nr1,1E4\nr2,NA\n")
            rows = load(source)
            if change:
                rows[0]["value"] = "100.0"
            with out.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=["id", "value"])
                writer.writeheader()
                writer.writerows(reversed(rows))
            return compare_files(str(source), str(out), "id", [])

    def test_exact_codes_in_any_order(self):
        report = self.compare(False)
        self.assertEqual(report["status"], "PASS", report["findings"])

    def test_detect_scientific_notation_coercion(self):
        report = self.compare(True)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(len(report["findings"]), 1)
        finding = report["findings"][0]
        self.assertEqual(finding["code"], "CHANGED_CELL")
        self.assertEqual((finding["row"], finding["field"]), ("r0", "value"))


if __name__ == "__main__":
    unittest.main()
