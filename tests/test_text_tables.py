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
        vals = [
            "a & b",
            "a < b",
            "a > b",
            "&lt;",
            "&amp;",
            "Zoë 🦊",
            "County [3]",
            "x]]y",
        ]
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

    @unittest.skipUnless(openpyxl and core._text_table, "native Excel")
    def test_workbook_pair_parity(self):
        rng = random.Random(78)
        target = self.path.with_name("source.xlsx")
        header = ["name", "id", "value"]
        rows = [["A & B", str(i), "value"] for i in range(15)]
        self.workbook([header, *rows])
        target.write_bytes(self.path.read_bytes())

        def check():
            def compare():
                try:
                    return core.compare_files(target, self.path, "id", [])
                except core.InvalidInput as exc:
                    return str(exc)

            actual = compare()
            with patch.object(core, "_text_table", None):
                self.assertEqual(actual, compare())

        self.assertIsNotNone(
            core._xlsx_delta(target.read_bytes(), target.read_bytes(), b"id")
        )
        check()
        for i in range(30):
            other = [r.copy() for r in rows]
            if i % 2:
                rng.shuffle(other)
            other[i % len(rows)][2] = ["á", "Q<3", "A & B", "x]]", "🐈"][i % 5]
            if i % 3 == 0:
                other.pop()
            if i % 4 == 0:
                other.append(["new", "new", "y"])
            self.workbook([header, *other])
            check()

        for value in ["=1+2", "#REF!", None, 0, 1.2]:
            self.workbook([header, ["x", "0", value]])
            check()
        self.workbook([header, *rows], True)
        check()
        with zipfile.ZipFile(target) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        for old, new in (
            (b'r="B2"', b'r="A2"'),
            (b'r="B2"', b'r="B4"'),
            (b'<row r="2">', b'<row r="1">'),
            (b"A &amp; B", b"A &unknown; B"),
            (b"<t>1</t>", b"<t>0</t>"),
            (b"<t>1</t>", "<t>\u2003</t>".encode()),
        ):
            with zipfile.ZipFile(self.path, "w") as z:
                for name, payload in entries.items():
                    if name == "xl/worksheets/sheet1.xml":
                        self.assertIn(old, payload)
                        payload = payload.replace(old, new, 1)
                    z.writestr(name, payload)
            check()

    @unittest.skipUnless(openpyxl and core._text_table, "native Excel")
    def test_non_ascii_xml_numeric_references(self):
        # Some XML writers emit decimal references instead of raw UTF-8.
        # Check direct native parsing and full workbook report parity.
        self.workbook([["id", "name"], ["one", "plain"], ["two", "plain"]])
        with zipfile.ZipFile(self.path) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        sheet = "xl/worksheets/sheet1.xml"
        target = self.path.with_name("source.xlsx")
        target.write_bytes(self.path.read_bytes())
        for encoded, decoded in (
            (b"&#233;", "é"), (b"&#x8211;", "舑"), (b"&#8211;", "–"),
            (b"&#x1f98a;", "🦊"), (b"&amp;#233;", "&#233;"),
        ):
            raw = entries[sheet].replace(b"plain", encoded, 1)
            table = core._inline_rows(raw)
            self.assertIsNotNone(table)
            self.assertEqual(table[0][1][0]["name"], decoded)
            with zipfile.ZipFile(self.path, "w") as z:
                for name, payload in entries.items():
                    z.writestr(name, raw if name == sheet else payload)
            self.parity()
            actual = core.compare_files(target, self.path, "id", [])
            with patch.object(core, "_text_table", None):
                self.assertEqual(actual, core.compare_files(target, self.path, "id", []))
        for invalid in (b"&#;", b"&#x;", b"&#xD800;", b"&#1114112;",
                        b"&#xFFFF;", b"&#0;", b"&#38;", b"&#233", b"&#xzz;"):
            raw = entries[sheet].replace(b"plain", invalid, 1)
            self.assertIsNone(core._inline_rows(raw))

        # Equality and unique-key rules are applied after decoding, including
        # different spellings of the same character.
        self.workbook([["id", "name"], ["alpha", "one"], ["beta", "two"]])
        with zipfile.ZipFile(self.path) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        def variant(path, first, second):
            with zipfile.ZipFile(path, "w") as z:
                for name, payload in entries.items():
                    if name == sheet:
                        payload = payload.replace(b"alpha", first).replace(b"beta", second)
                    z.writestr(name, payload)
        variant(target, b"&#233;", b"beta")
        variant(self.path, b"&#xE9;", b"beta")
        self.assertEqual(core.compare_files(target, self.path, "id", [])["status"], "PASS")
        variant(self.path, b"&#233;", b"&#xE9;")
        with self.assertRaises(core.InvalidInput):
            core.compare_files(target, self.path, "id", [])

    @unittest.skipUnless(openpyxl and core._text_table, "optional native Excel")
    def test_default_layout_preserves_exact_reference_metadata(self):
        self.workbook([["id", "note"], ["one", "é"]])
        _, meta = core._dense_sheet(self.path.read_bytes())
        self.assertTrue(core._default_layout(meta))
        book = "xl/workbook.xml"
        variants = (
            meta[book].replace(b"Main", b"Other"),
            meta[book].replace(b"Main", b"Other&amp;"),
            meta[book].replace(b'state="visible"', b'state="hidden"'),
            meta[book].replace(b'activeTab="0"', b'activeTab="1"'),
        )
        self.assertTrue(core._default_layout(dict(meta, **{book: variants[0]})))
        for value in variants[1:]:
            self.assertFalse(core._default_layout(dict(meta, **{book: value})))
