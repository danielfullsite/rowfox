"""Run inside an installed llm-cost-ledger checkout. Rowfox is optional."""
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class LedgerExport(unittest.TestCase):
    def test_csv_and_strict(self):
        rates = {"demo": {"input": 2, "output": 4, "cached_input": 1}}
        usage = [
            ("=demo", "demo", 1000, 500, 200),
            ("=demo", "demo", 100, 50, 0),
            ("book", "unknown", 10, 20, 0),
        ]
        expected = [
            ["key", "records", "input_tokens", "output_tokens",
             "cached_input_tokens", "unpriced_records", "known_cost_usd"],
            ["'=demo", "2", "1100", "550", "200", "0", "0.004200"],
            ["book", "1", "10", "20", "0", "1", "0.000000"],
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            prices, records = root / "rates.json", root / "usage.jsonl"
            prices.write_text(json.dumps(rates), encoding="utf8")
            records.write_text("".join(json.dumps(dict(
                date="2026-01-01", project=p, model=m, input_tokens=i,
                output_tokens=o, cached_input_tokens=c)) + "\n"
                for p, m, i, o, c in usage), encoding="utf8")
            cmd = ["llm-cost-ledger", str(records), "--rates", str(prices),
                   "--format", "csv", "--group-by", "project"]
            for flag, code in [([], 0), (["--strict"], 1)]:
                result = subprocess.run(cmd + flag, capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                rows = list(csv.reader(io.StringIO(result.stdout)))
                self.assertEqual(rows[0], expected[0])
                if os.environ.get("ROWFOX_CHECK") == "1":
                    source, export = root / "approved.csv", root / "export.csv"
                    with source.open("w", encoding="utf8", newline="") as stream:
                        csv.writer(stream).writerows(expected)
                    export.write_text(result.stdout, encoding="utf8")
                    subprocess.run([sys.executable, "-m", "rowfox", "gate",
                                    str(source), str(export), "--key", "key"], check=True)
                self.assertCountEqual(rows[1:], expected[1:])


if __name__ == "__main__":
    unittest.main()
