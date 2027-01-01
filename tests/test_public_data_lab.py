import csv
from pathlib import Path
import tempfile
import unittest
from lab.real_world import SOURCE, CASES, generate, rr
from lab.delivery import run

class PublicDataTests(unittest.TestCase):
    def test_all_18_noaa_controls(self):
        with SOURCE.open(newline='',encoding='utf8') as f:
            data=csv.DictReader(f);rows=list(data);fields=data.fieldnames
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'candidate.csv'
            for name,expected in CASES.items():
                with self.subTest(case=name):
                    generate(path,rows,fields,name)
                    self.assertEqual(rr(path),expected)
    def test_three_artifact_contract_and_replay(self):
        result=run()
        self.assertEqual(result['before']['status'],'FAIL')
        self.assertEqual(result['after']['status'],'PASS')
        self.assertTrue(result['failed_receipt_reproduced_exactly'])
        self.assertTrue(result['old_receipt_rejected_after_repair'])

if __name__=='__main__':unittest.main()
