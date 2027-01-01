import io
import json
import random
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import rowfox.core as core

try:
    import openpyxl
except ImportError:
    openpyxl = None


class TextTables(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "input.json"

    def parity(self):
        with patch.object(core, "_text_table", None):
            expected = core.read_table(self.path)
        self.assertEqual(core.read_table(self.path), expected)

    @unittest.skipUnless(core._text_table, "optional native reader")
    def test_json(self):
        rng = random.Random(71)
        for i in range(150):
            rows = [
                {str(c): str(rng.randrange(100)) for c in range(1 + i % 8)}
                for _ in range(5)
            ]
            data = json.dumps(rows, separators=(",", ":") if i % 2 else None).encode()
            self.assertIsNotNone(core._text_table(data, False))
            self.path.write_bytes(data)
            self.parity()
            for j in (0, len(data) // 2, len(data) - 1):
                self.assertIsNone(core._text_table(data[:j], False))
        for raw in [
            b'[{"a":"x","a":"y"}]',
            rb'[{"a":"x","\u0061":"y"}]',
            b'[{"a":"x"}]x',
            b'[{"a":"v\x01"}]',
            b'[{"a":"v"},]',
            b'[{"a":"x"},{"b":"y"}]',
        ]:
            self.assertIsNone(core._text_table(raw, False))
            self.path.write_bytes(raw)
            with self.assertRaises(core.InvalidInput):
                core.read_table(self.path)

    def test_mixed_json_fallback(self):
        self.path.write_text(
            json.dumps([{"id": "a", "note": "héllo"}, {"note": 'a"b', "id": 2}]),
            encoding="utf8",
        )
        self.parity()

    def workbook(self, rows, extra=False):
        self.path = self.path.with_suffix(".xlsx")
        wb = openpyxl.Workbook(write_only=True)
        ws = wb.create_sheet("Main")
        for row in rows:
            ws.append(row)
        if extra:
            wb.create_sheet("Second").append(["test"])
        wb.save(self.path)
        wb.close()

    @unittest.skipUnless(openpyxl, "optional Excel")
    def test_dense_and_fallback(self):
        self.workbook([[str(i) for i in range(50)], ["foo"] * 50])
        if core._text_table:
            with zipfile.ZipFile(self.path) as z:
                self.assertIsNotNone(
                    core._inline_rows(z.read("xl/worksheets/sheet1.xml"))
                )
        self.parity()
        for val in ["A & B", "á", "a\nb", None, "  space", 10, "foo]]"]:
            self.workbook([["id", "note"], ["x", val]])
            self.parity()
        self.workbook([["id", "note"], ["x", "a"]], True)
        with self.assertRaises(core.InvalidInput):
            core.read_table(self.path)
        self.assertEqual(
            core.read_table(self.path, "Main").rows, [{"id": "x", "note": "a"}]
        )

    @unittest.skipUnless(openpyxl, "optional Excel")
    def test_silent_overwrite(self):
        self.workbook([["id", "note"], ["x", "ok"]])
        with zipfile.ZipFile(self.path) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        name = "xl/worksheets/sheet1.xml"
        for bad in (
            b'<c r="B2" t="inlineStr"><is><t>lost</t></is></c><c r="B2"',
            b'<c r="B1"',
        ):
            with zipfile.ZipFile(self.path, "w") as z:
                for n, data in entries.items():
                    z.writestr(
                        n, data.replace(b'<c r="B2"', bad) if n == name else data
                    )
            with self.assertRaisesRegex(core.InvalidInput, "Ambiguous"):
                core.read_table(self.path)

    @unittest.skipUnless(core._text_table, "optional native reader")
    def test_utf8_and_malformed_input(self):
        raw = '[{"É":"Zoë 🦊"},{"É":"東京"}]'.encode()
        self.assertEqual(core._text_table(raw, False)[1], json.loads(raw))
        self.assertIsNone(core._text_table(raw.replace(b"Zo", b"\xff"), False))
        self.path.write_bytes(raw.replace(b"Zo", b"\xff"))
        with self.assertRaises(core.InvalidInput):
            core.read_table(self.path)

    @unittest.skipUnless(openpyxl and core._text_table, "optional native Excel")
    def test_xml_entities_decoded_once(self):
        vals = ["a & b", "a < b", "a > b", "&lt;", "&amp;", "Zoë 🦊", "County [3]", "x]]y"]
        self.workbook([["key", "name"]] + [[str(i), v] for i, v in enumerate(vals)])
        self.parity()
        actual = core.read_table(self.path)
        self.assertEqual([r["name"] for r in actual.rows], vals)
        with zipfile.ZipFile(self.path) as z:
            raw = z.read("xl/worksheets/sheet1.xml")
        self.assertIsNone(
            core._inline_rows(raw.replace(b"a &amp; b", b"a &unknown; b"))
        )
        self.assertIsNone(core._inline_rows(raw.replace(b"a &amp; b", b"a &#38; b")))
