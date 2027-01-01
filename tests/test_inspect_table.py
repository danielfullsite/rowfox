import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from rowfox.core import read_table
from rowfox.inspect_table import inspect_table
class InspectTable(unittest.TestCase):
    def test_suggestions_are_not_assertions(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'source.csv';p.write_text('id,amount,note\n001,1.00,private-value\n002,2,\n')
            result=inspect_table(read_table(p),redact=False)
            self.assertEqual(result['status'],'INSPECTED')
            self.assertTrue(result['columns'][0]['unique_nonempty'])
            self.assertTrue(result['columns'][0]['plain_decimal_candidate'])
            self.assertEqual(result['columns'][2]['missing_or_empty'],1)
            self.assertNotIn('private-value',json.dumps(result))
            proc=subprocess.run([sys.executable,'-m','rowfox','inspect',str(p),'--redact','--json'],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertNotIn('"id"',proc.stdout);self.assertNotIn('private-value',proc.stdout)
