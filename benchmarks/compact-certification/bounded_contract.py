"""Boundary checks against the installed wheel; separate from the 18-control matrix."""
import importlib, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
gate=importlib.import_module("rowfox.gate")

class ReadBounds(unittest.TestCase):
    def test_limits_and_growth(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(gate,"MAX_FILE",64):
            p=Path(tmp)/"test.csv"
            for size in (0,1,63,64):
                raw=b"x"*size;p.write_bytes(raw)
                self.assertEqual(gate._read(p),(raw,","))
            p.write_bytes(b"x"*65)
            with self.assertRaises(gate.InvalidInput):gate._read(p)
            p.write_bytes(b"x"*64)
            realstat=Path.stat
            def observed(self,*a,**kw):
                st=realstat(self,*a,**kw)
                if self==p:return SimpleNamespace(st_mode=st.st_mode,st_size=3)
                return st
            with patch.object(Path,"stat",observed):
                self.assertEqual(gate._read(p),(b"x"*64,","))
            p.write_bytes(b"x"*65)
            with patch.object(Path,"stat",observed):
                with self.assertRaises(gate.InvalidInput):gate._read(p)
            q=Path(tmp)/"test.tsv";q.write_bytes(b"a\tb\n")
            self.assertEqual(gate._read(q),(b"a\tb\n","\t"))
            with self.assertRaises(gate.InvalidInput):gate._read(Path(tmp)/"missing.csv")
            q=Path(tmp)/"test.txt";q.write_bytes(b"x")
            with self.assertRaises(gate.InvalidInput):gate._read(q)
if __name__=="__main__":unittest.main()
