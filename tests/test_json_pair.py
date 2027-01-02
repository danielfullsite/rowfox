"""Whole-file parity: the paired reader must preserve every diagnostic."""

import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rowfox.core as core


class PairedJson(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.a, self.b = (Path(d.name) / p for p in ("a.json", "b.json"))

    def check(self, left, right, **options):
        self.a.write_bytes(left)
        self.b.write_bytes(right)

        def result():
            try:
                return core.compare_files(self.a, self.b, **options)
            except core.InvalidInput as e:
                return str(e)

        actual = result()
        with patch.object(core, "_text_table", None):
            self.assertEqual(result(), actual)

    def test_full_reports(self):
        rng = random.Random(77)
        for i in range(200):
            rows = [
                {"id": str(j), "zone": "É", "note": "東京", "price": str(j + 1)}
                for j in range(rng.randrange(2, 30))
            ]
            other = [r.copy() for r in rows]
            pos = rng.randrange(len(other))
            mode = i % 10
            if mode == 0:
                rng.shuffle(other)
            if mode == 1:
                other[pos]["price"] = "1.00"
            if mode == 2:
                other.pop(pos)
            if mode == 3:
                other.append(other[pos])
            if mode == 4:
                other[pos]["id"] = " "
            if mode == 5:
                other[pos]["note"] = 'a"b'
            if mode == 6:
                other[pos]["zone"] = None
            if mode == 7:
                other[pos] = dict(reversed(other[pos].items()))
            if mode == 8:
                other[pos].pop("zone")
            if mode == 9:
                other[pos]["note"] = "changed"
            self.check(
                json.dumps(rows, ensure_ascii=False).encode(),
                json.dumps(
                    other,
                    ensure_ascii=False,
                    separators=(",", ":") if i % 3 == 0 else None,
                ).encode(),
                key=["id", "zone"] if i % 3 == 1 else "id",
                numeric=["price"] if i % 4 else [],
                redact=i % 7 == 0,
            )

    def test_boundaries(self):
        raw = b'[{"id":"1","v":"a"},{"id":"2","v":"b"}]'
        for b in (
            raw + b"x",
            raw[:-1],
            raw[:-1] + b",]",
            raw.replace(b'"b"', b'"b","v":"c"'),
            raw.replace(b'"b"', rb'"b","\u0076":"b"'),
            raw.replace(b"},{", b"}{"),
            raw.replace(b"},{", b'},{"x":"x","v":"a"},' + b"{"),
            raw.replace(b'"v"', b'"z"', 1),
            raw.replace(b'"2"', b'"1"'),
        ):
            self.check(raw, b, key="id", numeric=[])

    @unittest.skipUnless(core._text_table, "native only")
    def test_internal_reuse_requires_same_bytes(self):
        from rowfox import _scan

        a = b'[{"id":"1","v":"x"},{"id":"2","v":"b"},{"id":"3","v":"z"}]'
        b = a.replace(b'"z"', b'"c"')
        left, right = _scan.json_pair(a, b)
        self.assertIs(left[1][1], right[1][1])
        self.assertIsNot(left[1][2], right[1][2])

    def test_exact_shuffle_and_changes(self):
        rng = random.Random(118)
        for _ in range(200):
            keys = [f"{i} 東京" for i in range(rng.randrange(2, 45))]
            left = [{"value": "á", "id": k, "β": str(i)} for i, k in enumerate(keys)]
            right = [dict(row) for row in left if rng.random() > 0.2]
            right.append({"value": "", "id": "new", "β": "two"})
            for row in right:
                if rng.random() < 0.6:
                    row["value"] = "changed"
                    row["β"] = ""
            rng.shuffle(left)
            rng.shuffle(right)
            self.check(
                json.dumps(left, ensure_ascii=False).encode(),
                json.dumps(right, ensure_ascii=False).encode(),
                key="id",
                numeric=[],
            )

    def test_shared_records_mixed_with_edits_and_non_ascii_boundaries(self):
        rows=[{"id":f"{i:03}","name":"東京","value": "é"*i,"note":"plain"}
              for i in range(1,40)]
        rows=rows[::2]+rows[1::2]  # file order differs from sorted key order
        for offset in (1,7,15,16,17,31,32,33):
            other=[dict(r) for r in rows]
            other[offset]["note"]="edited"
            other[offset+1]["value"]="😀"
            for variant in (other,other[::-1],other[1:],other+[dict(other[-1])],
                            other[:offset]+[dict(other[offset],id="\u2003")]+other[offset+1:]):
                a=json.dumps(rows,ensure_ascii=False).encode()
                b=json.dumps(variant,ensure_ascii=False).encode()
                self.check(a,b,key="id",numeric=[])
            # Both raw-control and escape paths must still use the full parser.
            for bad in (b.replace(b"plain",b"raw\x01",1),
                        b.replace(b"plain",b"bad\xff",1),
                        b.replace(b"plain",b"escaped\\n",1)):
                self.check(a,bad,key="id",numeric=[])

    def test_exact_token_boundaries_and_small_candidate(self):
        # Prefix lengths straddle every fixed-width comparison. A changed
        # byte near either end must not be mistaken for a matching schema.
        for width in (1, 2, 3, 4, 5, 7, 8, 9, 12, 15, 16, 17, 31, 32, 33):
            field = "f" * width
            rows = [{"id": str(i), field: "value", "other": "x"}
                    for i in range(20)]
            a = json.dumps(rows, separators=(",", ":")).encode()
            b = json.dumps([dict(r, other="edited") for r in rows],
                           separators=(",", ":")).encode()
            self.check(a, b, key="id", numeric=[])
            for altered in (
                field[:-1] + "z", "z" + field[1:],
            ):
                different = [dict(r) for r in rows]
                different[-1][altered] = different[-1].pop(field)
                self.check(a, json.dumps(different).encode(), key="id", numeric=[])
            self.check(a, json.dumps(rows[:1]).encode(), key="id", numeric=[])
            for n in range(1, min(len(b), 20)):
                self.check(a, b[:-n], key="id", numeric=[])

    def test_report_materialization_cap_and_membership_counts(self):
        # The native report path must count every membership change but
        # materialize only the first 5,000 findings in public report order.
        common = [{"id": f"k{i:05}", "v": "old"} for i in range(40)]
        for missing, added in ((0, 0), (4990, 2), (5001, 6000), (0, 6000)):
            left = common + [{"id": f"m{i:05}", "v": "x"} for i in range(missing)]
            right = [dict(r, v="new") for r in common] + [
                {"id": f"z{i:05}", "v": "x"} for i in range(added)]
            a = json.dumps(left, separators=(",", ":")).encode()
            b = json.dumps(right, separators=(",", ":")).encode()
            self.check(a, b, key="id", numeric=[])
            report = core.compare_files(self.a, self.b, "id", [])
            self.assertEqual(report["missing_rows"], missing)
            self.assertEqual(report["added_rows"], added)
            self.assertEqual(report["matched_rows"], len(common))
            self.assertEqual(report["changed_rows"], len(common))
            self.assertEqual(len(report["findings"]), min(5000, missing+added+len(common)))
        for n in (0, 1, 31, 32, 33):
            a = json.dumps(common).encode()
            b = json.dumps([dict(r, v="new") if i<n else r for i,r in enumerate(common)]).encode()
            self.check(a, b, key="id", numeric=[])

    def test_dense_findings_keep_each_row_key_and_exact_values(self):
        # Thousands of differences, with a finding cap in the middle of a
        # row, Unicode keys, reversed row order, and mixed added/missing rows.
        left = [{"id": f"東京-{i:04}", **{f"c{j}": f"old-{i}-{j}" for j in range(7)}}
                for i in range(900)]
        right = [{"id": r["id"], **{f"c{j}": f"new-{i}-{j}" for j in range(7)}}
                 for i, r in enumerate(left)]
        right = right[1:] + [dict(right[-1], id="new-row")]
        right.reverse()
        a = json.dumps(left, ensure_ascii=False).encode()
        b = json.dumps(right, ensure_ascii=False).encode()
        self.check(a, b, key="id", numeric=[])
        report = core.compare_files(self.a, self.b, "id", [])
        self.assertEqual(report["changed_rows"], 899)
        self.assertEqual(report["findings_total"], 899 * 7 + 2)
        self.assertEqual(len(report["findings"]), 5000)
        self.assertTrue(report["findings_truncated"])
        self.assertEqual(report["findings"][2]["row"], "東京-0001")
        self.assertEqual(report["findings"][3]["row"], "東京-0001")
        self.assertEqual(report["findings"][3]["field"], "c1")
        self.assertEqual(report["findings"][3]["actual"], "new-1-1")

    def test_limit_and_final_invalid_cell(self):
        rows = [{"id": str(i), "x": "a", "y": "b"} for i in range(2600)]
        a = json.dumps(rows).encode()
        b = json.dumps([dict(r, x="b", y="c") for r in rows[1:]]).encode()
        self.check(a, b, key="id", numeric=[])
        self.check(a, b[:-4] + b'\xff"}]', key="id", numeric=[])

    def test_bad_keys_and_partial_records(self):
        a = b'[{"id":"1","v":"x"},{"id":"2","v":"y"}]'
        for key in ("", " ", "\u2003", "1", "3", "3\n"):
            self.check(
                a,
                a.replace(b'"2"', json.dumps(key, ensure_ascii=False).encode()),
                key="id",
                numeric=[],
            )
        for i in range(len(a)):
            self.check(a, a[:i], key="id", numeric=[])

    @unittest.skipUnless(core._text_table, "native only")
    def test_exact_path_does_not_materialize_tables(self):
        a = b'[{"id":"1","v":"x"},{"id":"2","v":"y"}]'
        b = b'[{"id":"2","v":"z"},{"id":"1","v":"x"}]'
        with patch("rowfox._scan.json_pair", side_effect=AssertionError):
            self.check(a, b, key="id", numeric=[])

    def test_simd_boundaries_and_shared_suffix(self):
        for length in range(0, 67):
            rows = [
                {"id": str(i), "label": "a" * length, "v": "東京", "other": "42"}
                for i in range(4)
            ]
            left = json.dumps(rows, ensure_ascii=False).encode()
            rows[2]["label"] += "x"
            rows.reverse()
            right = json.dumps(rows, ensure_ascii=False).encode()
            self.check(left, right, key="id", numeric=[])
            for bad in (b"\x01", b"\xff", b"\\u0000"):
                self.check(
                    left, right.replace(b'x"', bad + b'"', 1), key="id", numeric=[]
                )

    def test_rebased_suffixes_and_distinct_input_offsets(self):
        # Shared suffixes must be read from the exact corresponding bytes,
        # even when an earlier value changes length and rows move position.
        rows = [{"id": str(i), "label": "x" * i, "empty": "",
                 "unicode": "東京😀", "tail": str(i * 7)} for i in range(1, 80)]
        changed = [dict(r, label="longer-" + r["label"]) if i % 3 else dict(r)
                   for i, r in enumerate(rows)]
        for option in (changed, list(reversed(changed)), changed[1:]+changed[:1]):
            a = json.dumps(rows, ensure_ascii=False).encode()
            b = json.dumps(option, ensure_ascii=False).encode()
            self.check(a, b, key="id", numeric=[])
            if core._text_table:
                from rowfox import _scan
                if hasattr(_scan, "json_report_changes"):
                    self.assertIsNotNone(_scan.json_report_changes(a, b, b"id"))
        # A malformed UTF-8 suffix must not be accepted as a reused span.
        prefix, suffix = b.rsplit("東京".encode(), 1)
        self.check(a, prefix+b"\xff"+suffix, key="id", numeric=[])

    def test_multiline_utf8_preflight_and_repeated_values(self):
        # Non-ASCII in a whitespace-separated JSON array must remain fully
        # validated, including cells that never appear in the report.
        rows = [{"id": f"{i:04}", "text": "東京😀" * 8, "other": "é"}
                for i in range(2600)]
        changed = [dict(r, text="漢字😀" * 8, other="ß") for r in rows]
        def lines(data):
            return ("[\n"+",\n".join(json.dumps(r, ensure_ascii=False)
                                     for r in data)+"\n]").encode()
        a, b = lines(rows), lines(changed[::-1])
        self.check(a, b, key="id", numeric=[])
        if core._text_table:
            from rowfox import _scan
            if hasattr(_scan, "json_report_changes"):
                self.assertIsNotNone(_scan.json_report_changes(a, b, b"id"))
        # Reversed candidate order: first record is beyond the finding cap
        # when sorted by key, last record is inside it.
        for prefix, suffix in (b.split("ß".encode(), 1), b.rsplit("ß".encode(), 1)):
            for invalid in (b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\x80"):
                self.check(a, prefix+invalid+suffix, key="id", numeric=[])
        self.check(a, lines([dict(changed[0], id="\u2003")]+changed[1:]),
                   key="id", numeric=[])

    def test_exact_rank_permutation_membership_and_duplicates(self):
        rng = random.Random(193)
        keys = [f"common-prefix-{i:05}-東京" for i in range(2048)]
        rng.shuffle(keys)
        # Key in the middle: comparison cannot assume the first field is ID.
        source = [{"left": "same", "id": k, "right": str(i), "tail": "x"}
                  for i, k in enumerate(keys)]
        edited = [dict(r, left="longer", right=r["right"]+"!", tail="y")
                  for r in source]
        rng.shuffle(edited)
        invalid_duplicate = edited[:-1]+[dict(edited[0])]
        membership = edited[:-1]+[dict(edited[-1], id="new-key")]
        variants = [edited, membership, edited[1:], edited+[dict(edited[0],id="added")],
                    invalid_duplicate, sorted(edited,key=lambda r:r["id"])]
        def raw(rows):
            return json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()
        a = raw(source)
        for variant in variants:
            b = raw(variant)
            self.check(a,b,key="id",numeric=[])
            if core._text_table:
                from rowfox import _scan
                if hasattr(_scan, "json_report_changes"):
                    native = _scan.json_report_changes(a,b,b"id")
                    if variant is invalid_duplicate:
                        self.assertIsNone(native)
                    else:
                        self.assertIsNotNone(native)
        # Also exercise the small schema path (no suffix past the key).
        self.check(raw([{"x":r["left"],"id":r["id"]} for r in source]),
                   raw([{"x":r["left"],"id":r["id"]} for r in edited]),key="id",numeric=[])

    def test_same_order_unsorted_keys_with_edits_and_changed_membership(self):
        # Native sorting optimization must not trust record position if any
        # key changes, any key repeats, or the number of records differs.
        left = [{"id": str(k), "name": "a", "value": "x", "extra": "東京"}
                for k in (9, 2, 7, 1, 8, 3)]
        changed = [dict(row, name="b") for row in left]
        variants = [
            changed,
            changed[:-1],
            [*changed, dict(changed[0], id="10")],
            [dict(changed[0], id="10"), *changed[1:]],
            [*changed[:-1], dict(changed[-1], id=changed[0]["id"])],
            list(reversed(changed)),
        ]
        for right in variants:
            with self.subTest(keys=[r["id"] for r in right]):
                self.check(json.dumps(left, ensure_ascii=False).encode(),
                           json.dumps(right, ensure_ascii=False).encode(),
                           key="id", numeric=[])
