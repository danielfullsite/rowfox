import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from rowfox.core import InvalidInput, _SheetBounds, read_table


class FormatReaderTests(unittest.TestCase):
    def test_mixed_types_and_reordered_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "input.json"
            p.write_bytes(
                b'[{"id":1,"val":true},{"val":null,"id":"02"},{"id":3,"val":1.20}]'
            )
            t = read_table(p)
            self.assertEqual(t.columns, ["id", "val"])
            self.assertEqual(
                t.rows,
                [
                    {"id": "1", "val": "true"},
                    {"id": "02", "val": None},
                    {"id": "3", "val": "1.20"},
                ],
            )
            for data in [
                rb'[{"id":"a","\u0069d":"b"}]',
                b'[{"id":1},{"other":2}]',
                b'[{"id":1,"val":[1]}]',
            ]:
                p.write_bytes(data)
                with self.assertRaises(InvalidInput):
                    read_table(p)

    def test_worksheet_bounds_with_namespaces(self):
        for fragment in [
            '<row r="50002"/>',
            '<c r="ALM1"/>',
            '<c r="A50002"/>',
            '<c r="!"/>',
        ]:
            parser = ET.XMLParser(target=_SheetBounds())
            with self.assertRaises(InvalidInput):
                parser.feed(f'<worksheet xmlns="urn:fixture">{fragment}</worksheet>')
                parser.close()

    def test_doctype_rejected_even_in_utf16(self):
        parser = ET.XMLParser(target=_SheetBounds())
        with self.assertRaises(InvalidInput):
            parser.feed("<!DOCTYPE worksheet><worksheet/>".encode("utf-16"))
            parser.close()
