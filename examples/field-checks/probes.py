"""Isolated regression probes against reviewed upstream files. See README before running."""

import ast
import codecs
import csv
import hashlib
import io
import json
from collections import OrderedDict
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS

from rowfox.core import compare, read_table

here = Path(__file__).parent
manifest = json.loads((here / "fixtures.json").read_text())


def source(path):
    raw = (root / path).read_bytes()
    normalized = raw.replace(b"\r\n", b"\n").rstrip() + b"\n"
    if hashlib.sha256(normalized).hexdigest() != manifest[case]["files"][path]:
        raise ValueError(f"Unexpected source at {path}. Use the reviewed revision.")
    return normalized.decode()


def select(path, names, namespace):
    """Run only the reviewed functions and constants, with local stand-ins for application services."""
    mod = ast.parse(source(path))
    selected = []
    for node in mod.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in names:
            selected.append(node)
        if isinstance(node, ast.FunctionDef) and node.name in names:
            node.decorator_list = []
            node.args.defaults = []
            selected.append(node)
        if isinstance(node, ast.ClassDef) and node.name in names:
            selected.append(node)
    mod.body = selected
    namespace.update(csv=csv, io=io, json=json, Path=Path, OrderedDict=OrderedDict)
    exec(
        compile(
            "from __future__ import annotations\n" + ast.unparse(mod), path, "exec"
        ),
        namespace,
    )


def verify(expected, actual, key, missing=None):
    a, b = tmp / "expected.csv", tmp / "actual.csv"
    with a.open("w", encoding="utf8", newline="") as f:
        csv.writer(f).writerows(expected)
    b.write_bytes(actual)
    r = compare(read_table(a), read_table(b), key, [])
    if missing:
        assert r["status"] == "FAIL"
        assert {
            i["field"] for i in r["findings"] if i["code"] == "MISSING_COLUMN"
        } == set(missing)
    else:
        assert r["status"] == "PASS", r["findings"]
        assert (
            list(csv.reader(io.StringIO(actual.decode("utf-8-sig"), newline="")))
            == expected
        )
    print(case, r["status"], r["matched_rows"], "matched", r["findings"][:3])


def encode(rows):
    buf = io.StringIO(newline="")
    csv.writer(buf).writerows(rows)
    return buf.getvalue().encode()


def applyflow():
    g = {}
    select(
        "backend/app/services/exports.py",
        [
            "TRACKER_HEADERS",
            "DISCOVERY_AUDIT_HEADERS",
            "export_applications_csv",
            "export_discovery_csv",
        ],
        g,
    )
    for name, cols in [
        ("export_applications_csv", "TRACKER_HEADERS"),
        ("export_discovery_csv", "DISCOVERY_AUDIT_HEADERS"),
    ]:
        header = g[cols]
        row = [f"col{i}" for i in range(len(header))]
        row[-2:] = ["neighbor", 'مرحبا, "عالم"\nثان']
        data = g[name]([row])
        assert data.startswith(codecs.BOM_UTF8)
        verify([header, row], data, header[0])


def radar():
    path = "src/radar/api/endpoints.py"
    method = next(
        n
        for n in ast.walk(ast.parse(source(path)))
        if isinstance(n, ast.FunctionDef) and n.name == "generate_repos_csv"
    )
    g = dict(csv=csv, io=io)
    exec(ast.unparse(method), g)
    desc = 'Hello, "世界"\n' + "x" * 210
    db = NS(
        get_all_repos=lambda: [
            dict(
                full_name="a/b",
                stars=42,
                description=desc,
                radar_score=94,
                category="test",
            )
        ]
    )
    assert g["generate_repos_csv"](NS(db=db, out=tmp)) == 1
    data = (tmp / "repos.csv").read_bytes()
    head = "full_name url description language license stars forks open_issues created_at pushed_at".split()
    row = ["a/b", "", desc[:200], "", "", "42", "0", "0", "", ""]
    verify([head, row], data, "full_name")
    verify(
        [head + ["radar_score", "category"], row + ["94", "test"]],
        data,
        "full_name",
        ["radar_score", "category"],
    )


def incite():
    g = {}
    select(
        "src/incite/export/csv_export.py", ["_COLUMNS", "_paper_to_row", "CSVFormat"], g
    )
    select("src/incite/export/json_export.py", ["_paper_to_dict", "JSONFormat"], g)
    papers = [
        NS(title='A, "B"', authors=["Zoë", "李"], year=2025, journal=None, doi="a"),
        NS(title="Second", authors=[], year=None, journal="J", doi="b"),
    ]
    opts = dict(confidences=[0.0, 0.8], matched_paragraphs=["a\nb", None])
    data = g["CSVFormat"]().export_items(papers, **opts).encode()
    raw = g["JSONFormat"]().export_items(papers, **opts)
    obj = json.loads(raw)
    assert obj[0]["authors"] == ["Zoë", "李"] and obj[0]["confidence"] == 0.0
    assert "matched_paragraph" not in obj[1] and obj[1]["year"] is None
    header = "title authors year journal doi confidence matched_paragraph".split()
    rows = [
        [
            r["title"],
            "; ".join(r["authors"]),
            str(r["year"] or ""),
            r["journal"] or "",
            r["doi"],
            str(r["confidence"]),
            r.get("matched_paragraph", ""),
        ]
        for r in obj
    ]
    verify([header] + rows, data, "doi")


def luna():
    g = {}
    select("backend/app/schemas.py", ["csv_safe"], g)
    select("backend/app/services/business.py", ["export_csv"], g)
    names = "Transaction Debt Customer Sale Supplier InventoryItem".split()
    g.update({n: n for n in names}, Response=NS)
    select("backend/app/routers/business.py", ["export_business_csv"], g)

    def call(records):
        return g["export_business_csv"](
            NS(query=lambda name: NS(all=lambda: records.get(name, [])))
        )

    header = "type name amount status details".split()
    empty = call({})
    assert empty.content == "\ufeff" + ",".join(header) + "\r\n"
    assert (
        empty.media_type == "text/csv"
        and "luna-business.csv" in empty.headers["Content-Disposition"]
    )
    sales = [
        NS(
            item_name=c + 'a,"b"\nc',
            total=1.5,
            currency=curr,
            quantity=1,
            unit_price=1.5,
        )
        for c, curr in zip("=+-@", ["USD", "XCD"] * 2)
    ]
    r = call({"Sale": sales})
    rows = [
        ["sale", "'" + s.item_name, "1.50", s.currency, "qty=1;price=1.5"]
        for s in sales
    ]
    verify([header] + rows, r.content.encode(), "name")

    def txn(currency):
        return call(
            {
                "Transaction": [
                    NS(
                        kind="income",
                        category="Demo",
                        description="test",
                        amount=1.5,
                        currency=currency,
                    )
                ]
            }
        ).content

    assert txn("USD") == txn("XCD")
    print("Same Transaction CSV after currency change")


def mv():
    g = {}
    select(
        "mapping_violence/resources.py",
        ["CANONICAL_HEADER_ALIASES", "normalize_crime_dataset", "_is_blankish"],
        g,
    )

    class Dataset(list):
        def wipe(self):
            self.clear()

    for rev in (False, True):
        header = ["Number", "Description_of_Location", "Description of Location"]
        row = ["1", "stone square", "event description"]
        if rev:
            header.reverse()
            row.reverse()
        dataset = Dataset([row])
        dataset.headers = header.copy()
        g["normalize_crime_dataset"](dataset)
        assert (
            dataset[0][dataset.headers.index("Description of Location")]
            == "event description"
        )
        verify(
            [header, row],
            encode([dataset.headers] + dataset),
            "Number",
            ["Description_of_Location"],
        )


def javascript():
    for path in manifest[case]["files"]:
        (tmp / Path(path).name).write_bytes(source(path).encode())
    out = subprocess.check_output(["node", here / "probes.mjs", case, tmp])
    r = json.loads(out)
    verify(r["expected"], r["actual"].encode(), r["key"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    case = sys.argv[1]
    root = Path(sys.argv[2]).resolve()
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        {
            "applyflow": applyflow,
            "radar": radar,
            "incite": incite,
            "luna": luna,
            "mv": mv,
        }.get(case, javascript)()
