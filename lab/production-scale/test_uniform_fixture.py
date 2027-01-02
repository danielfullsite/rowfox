"""Small reproducibility and fail-closed controls for the independent scale oracle."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent


class UniformFixtureTests(unittest.TestCase):
    def test_repeat_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);a=d/"a";b=d/"b";c=d/"c";e=d/"e"
            n="1000";seed="20270102"
            exe=str(ROOT/"make_uniform_fixture");oracle=str(ROOT/"verify_uniform_fixture")
            r1=subprocess.run([exe,n,seed,str(a),str(b)],check=True,capture_output=True)
            r2=subprocess.run([exe,n,seed,str(c),str(e)],check=True,capture_output=True)
            self.assertEqual(r1.stdout,r2.stdout)
            self.assertEqual(a.read_bytes(),c.read_bytes())
            self.assertEqual(b.read_bytes(),e.read_bytes())
            proof=json.loads(subprocess.run([oracle,n,str(a),str(b)],check=True,capture_output=True).stdout)
            self.assertEqual(proof["changed"],1)
            self.assertEqual(proof["candidate_descents"],json.loads(r1.stdout)["adjacent_descents"])
            raw=b.read_bytes()
            for case,mutated in [
                ("duplicate",raw[:37]+raw[17:37]+raw[57:]),
                ("truncated",raw[:-1]),
                ("unexpected",raw[:26]+b",999.99,MX\n"+raw[37:]),
                ("extra",raw+raw[17:37]),
            ]:
                with self.subTest(case=case):
                    e.write_bytes(mutated)
                    self.assertEqual(subprocess.run([oracle,n,str(a),str(e)],capture_output=True).returncode,2)


if __name__=="__main__":
    unittest.main()
