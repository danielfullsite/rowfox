"""Full report parity on aligned tails, shifted rows and disorder."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rowfox import core
from rowfox.gate import gate, _scan


@unittest.skipUnless(_scan, "native scanner")
class IncrementalScans(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def csv_check(self, left, right, numeric=()):
        a, b = self.root / "a.csv", self.root / "b.csv"
        for path, rows in [(a, left), (b, right)]:
            path.write_bytes(b"id,value\n" + rows)
        for src, dst in [(a, b), (b, a)]:
            def outcome(engine):
                try:
                    report = gate(src, dst, "id", numeric, engine=engine)
                except core.InvalidInput:
                    return "INVALID"
                del report["engine"]
                return report

            self.assertEqual(outcome("native"), outcome("python"))

    def test_tail_order_width_duplicates_and_decimal(self):
        start = b"a,1\nc,2\n"
        for tail in [b"d,3\ne,4", b"b,9", b"c,5", b"d,1\nd,2", b"d,1,2", b",1", b"d,bad"]:
            self.csv_check(start, start + tail)
            self.csv_check(start, start + tail, ["value"])
        self.csv_check(start + b"d,1,2", start + b"d,1,2")

    def test_cursor_after_reordering_or_repeated_key(self):
        left = b'a,"1"\nb,"2"\nc,"3"\n'
        for right in [b'b,"2"\na,"1"\nb,"2"\n', b'b,2\nc,"3"\na,4\n',
                      b'd,4\ne,5\na,"1"\nb,"2"\nc,"3"\nd,6\n',
                      b'a,"1"\nx,4\nb,"2"\nc,5\n']:
            self.csv_check(left, right)

    def test_utf8_at_block_boundaries(self):
        for n in range(33):
            prefix = b'a,"' + b"x" * n
            self.csv_check(prefix + b'ok"\n', prefix + 'é"\n'.encode())
            self.csv_check(prefix + b'ok"\n', prefix + b'\xed\xa0\x80"\n')

    def test_plain_prefix_and_final_quotes_across_vector_boundaries(self):
        a, b = self.root / "a.csv", self.root / "b.csv"
        for width in (2, 3, 8, 13, 16, 17, 31, 32, 33, 63, 64, 65):
            header = b"id," + b",".join(str(i).encode() for i in range(width-1)) + b"\n"
            for pad in (0, 1, 15, 16, 17, 31, 32, 33):
                prefix = b"," + b",".join([b"x"*pad]*(width-2)) + b"," if width>2 else b","
                rows = [
                    b"a" + prefix + b'"one,two"\n',
                    b"b" + prefix + b'""\n',
                    b"c" + prefix + "東京".encode() + b"\n",
                    b"d" + prefix + b'"a""b"\n',
                ]
                a.write_bytes(header + b"".join(rows))
                b.write_bytes(header + rows[2] + rows[0] + rows[3] + b"e"+prefix+b'"new,x"\n')
                want=gate(a,b,"id",engine="python")
                actual=gate(a,b,"id",engine="native")
                want.pop("engine");actual.pop("engine")
                self.assertEqual(actual,want,(width,pad))
        header=b"id,x,y\n"
        for raw in (
            b'a,z,"one,two"\na,z,"same"\n',
            b'a,z,z,"extra"\n',
            b'a,"missing"\n',
            b'a,z,"not closed\n',
            b'a,z,"closed"extra\n',
            b'a,z,"\xff"\n',
            b' ,z,"empty key"\n',
        ):
            a.write_bytes(header+raw);b.write_bytes(header+raw)
            for engine in ("auto","python"):
                with self.assertRaises(core.InvalidInput):
                    gate(a,b,"id",engine=engine)

    def test_unsorted_json_edits_and_reordering(self):
        a, b = self.root / "a.json", self.root / "b.json"
        rows = [dict(name="test", id=k, label=k, note="é") for k in "zxay"]
        a.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
        edits = [dict(r, label="edited") for r in rows]
        for right in [edits, edits[::-1], edits[1:], edits + [dict(rows[0], id="q")]]:
            b.write_text(json.dumps(right, ensure_ascii=False), encoding="utf8")
            with patch.object(core, "_text_table", None):
                expected = core.compare_files(a, b, "id", [])
            self.assertEqual(core.compare_files(a, b, "id", []), expected)
