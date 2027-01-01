"""Bounded, read-only workbook-structure inspection; never recalculates formulas."""
from __future__ import annotations

import hashlib
import io
import posixpath
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from .core import InvalidInput, MAX_BYTES, MAX_ZIP_BYTES, MAX_ROWS, MAX_COLS, read_bytes

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
_CT = "http://schemas.openxmlformats.org/package/2006/content-types"
_CELL = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})\Z")
_NUMERIC_TEXT = re.compile(
    r"[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|"
    r"[0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]+)?)(?:[Ee][+-]?[0-9]+)?\Z"
)
_XML_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?\Z")
_EXTERNAL_BOOK = re.compile(r"\[(?:[0-9]+|[^\]\r\n]+\.xls[xmb]?)\][^!]{0,255}!", re.I)
_MAX_SHEETS = 100
_MAX_CELLS = 250_000
_MAX_SHARED = 250_000
_MAX_XML_MEMBER = MAX_BYTES
_MAX_FINDINGS = 100
_MAX_NODES = 2_000_000
_MAX_DEPTH = 64
_FAIL_CODES = {"ERROR_CELL", "BROKEN_REFERENCE"}
_REVIEW_CODES = {
    "MISSING_FORMULA_CACHE", "FORMULA_STRUCTURE_UNCHECKED", "FORMULA_NOT_RECALCULATED", "NUMERIC_TEXT", "FORMULA_RUN_INTERRUPTED",
    "HIDDEN_ROW", "HIDDEN_COLUMN", "HIDDEN_SHEET", "EXTERNAL_WORKBOOK_REFERENCE",
    "EXTERNAL_WORKBOOK_LINK",
}


def _q(name: str) -> str:
    return f"{{{_NS}}}{name}"


def _require(condition: bool, message: str):
    if not condition:
        raise InvalidInput(message)


def _positive(value: str | None, limit: int, message: str) -> int:
    _require(isinstance(value, str) and value.isascii() and value.isdecimal() and
             1 <= len(value) <= 8, message)
    number = int(value)
    _require(1 <= number <= limit, message)
    return number


def _flag(value: str | None) -> bool:
    _require(value in (None, "0", "1", "false", "true"), "Unsupported XLSX Boolean attribute.")
    return value in ("1", "true")


def _coord(value: str | None) -> tuple[int, int]:
    _require(isinstance(value, str), "Missing XLSX cell coordinate.")
    match = _CELL.fullmatch(value)
    _require(match is not None, "Invalid XLSX cell coordinate.")
    col = 0
    for char in match[1]:
        col = col * 26 + ord(char) - ord("A") + 1
    row = int(match[2])
    _require(row <= MAX_ROWS + 1 and col <= MAX_COLS, "XLSX cell coordinate exceeds inspection limits.")
    return row, col


def _target(base: str, target: str) -> str:
    # Internal package paths only. Never dereference an external relationship.
    _require(isinstance(target, str) and bool(target) and
             not any(c in target for c in ("\\", "\x00", ":", "?", "#", "%")),
             "Unsupported internal XLSX relationship target.")
    path = posixpath.normpath(target.lstrip("/") if target.startswith("/") else
                              posixpath.join(posixpath.dirname(base), target))
    _require(path not in (".", "..") and not path.startswith(("../", "/")),
             "XLSX relationship escapes package.")
    return path


def _without_quoted_literals(formula: str, *, preserve_sheet_quotes: bool = False) -> str:
    # Avoid declaring a literal "#REF!" in a formula string a broken reference.
    # Doubled quote characters inside Excel string/sheet-name literals escape a quote.
    # This is a lexical check, not a full parser.
    out = []
    i = 0
    while i < len(formula):
        char = formula[i]
        if char not in ('"', "'") or (char == "'" and preserve_sheet_quotes):
            out.append(char)
            i += 1
            continue
        quote = char
        i += 1
        while i < len(formula):
            if formula[i] == quote:
                if i + 1 < len(formula) and formula[i + 1] == quote:
                    i += 2
                    continue
                i += 1
                break
            i += 1
        out.append(" ")
    return "".join(out)


def _text(container: ET.Element) -> str:
    # Spreadsheet rich strings use direct <t> or <r><t>; don't count phonetics.
    values = []
    for child in container:
        if child.tag == _q("t"):
            values.append(child.text or "")
        elif child.tag == _q("r"):
            values.extend(x.text or "" for x in child if x.tag == _q("t"))
    result = "".join(values)
    _require(len(result) <= 32767, "XLSX string exceeds inspection limits.")
    return result


class _Inspector:
    def __init__(self, z: zipfile.ZipFile, redact: bool, require_no_formulas: bool):
        entries = z.infolist()
        _require(len(entries) <= 5000 and sum(x.file_size for x in entries) <= MAX_ZIP_BYTES,
                 "XLSX decompression exceeds inspection limits.")
        _require(not any(x.flag_bits & 1 for x in entries), "Encrypted XLSX is unsupported.")
        names = [x.filename for x in entries]
        _require(len(set(names)) == len(names), "Duplicate XLSX ZIP entry.")
        self.zip = z
        self.entries = {x.filename: x for x in entries}
        self.redact = redact
        self.require_no_formulas=require_no_formulas
        self.nodes = 0
        self.cells = 0
        self.nonempty = 0
        self.sheets = []
        self.findings = []
        self.counts = Counter()
        self.shared = []

    def emit(self, code: str, sheet: str | None, location: str | None = None):
        self.counts[code] += 1
        if len(self.findings) < _MAX_FINDINGS:
            finding = {"code": code, "status": "FAIL" if code in _FAIL_CODES else "REVIEW"}
            if sheet is not None:
                finding["sheet"] = sheet
            if location is not None:
                finding["location"] = location
            self.findings.append(finding)

    def raw_xml(self, path: str) -> bytes:
        entry = self.entries.get(path)
        _require(entry is not None and not entry.is_dir() and entry.file_size <= _MAX_XML_MEMBER,
                 "Required XLSX XML missing or exceeds inspection limits.")
        with self.zip.open(entry) as f:
            data = f.read(_MAX_XML_MEMBER + 1)
        _require(len(data) <= _MAX_XML_MEMBER and len(data) == entry.file_size,
                 "XLSX XML size does not match bounded ZIP metadata.")
        # Do not allow UTF-16/32, NULs, DTDs or custom entities. The explicit
        # UTF-8 decode prevents an encoded DTD from bypassing the lexical guard.
        try:
            text = data.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError as exc:
            raise InvalidInput("Only UTF-8 XLSX XML is supported by the inspection.") from exc
        _require("\x00" not in text and "<!DOCTYPE" not in text.upper() and
                 "<!ENTITY" not in text.upper(), "XLSX XML DTDs/entities/NUL are unsupported.")
        decl = re.match(r"\s*<\?xml[^?]*encoding\s*=\s*(['\"])([^'\"]+)\1", text, re.I)
        _require(not decl or decl[2].lower() in ("utf-8", "utf8"),
                 "Only UTF-8 XLSX XML is supported by the inspection.")
        return data

    def events(self, path: str):
        # Limit element depth and total node count across all XML read. Callers
        # remove completed row/string subtrees; no dense grid is materialized.
        depth = 0
        for event, elem in ET.iterparse(io.BytesIO(self.raw_xml(path)), events=("start", "end")):
            if event == "start":
                depth += 1
                self.nodes += 1
                _require(depth <= _MAX_DEPTH and self.nodes <= _MAX_NODES,
                         "XLSX XML structure exceeds inspection limits.")
                _require(elem.tag != f"{{{_MC}}}AlternateContent",
                         "XLSX alternate-content branches are not inspected.")
            yield event, elem
            if event == "end":
                depth -= 1

    def tree(self, path: str) -> ET.Element:
        root = None
        for event, elem in self.events(path):
            if root is None:
                root = elem
        _require(root is not None, "Empty XLSX XML.")
        return root

    def relationships(self, path: str):
        root = self.tree(path)
        _require(root.tag == f"{{{_PKG}}}Relationships", "Unsupported XLSX relationship namespace.")
        result = {}
        for child in root:
            _require(child.tag == f"{{{_PKG}}}Relationship", "Unsupported XLSX relationship entry.")
            ident = child.get("Id")
            _require(isinstance(ident, str) and bool(ident) and ident not in result,
                     "Missing or duplicate XLSX relationship ID.")
            result[ident] = child
        return result

    def load_shared(self, path: str):
        root = None
        for event, elem in self.events(path):
            if root is None:
                root = elem
                _require(root.tag == _q("sst"), "Unsupported shared-string table.")
            if event == "end" and elem.tag == _q("si"):
                _require(len(self.shared) < _MAX_SHARED, "XLSX shared strings exceed inspection limits.")
                self.shared.append(_text(elem))
                root.remove(elem)

    def scan(self):
        workbook = "xl/workbook.xml"
        manifest = self.tree("[Content_Types].xml")
        _require(manifest.tag == f"{{{_CT}}}Types", "Unsupported XLSX content-type manifest.")
        workbook_types = [x.get("ContentType") for x in manifest
                          if x.tag == f"{{{_CT}}}Override" and x.get("PartName") == "/" + workbook]
        _require(workbook_types == ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"],
                 "Only non-macro transitional XLSX workbook content is supported.")
        # Validate the package root declares this workbook, so another workbook
        # cannot be silently inspected instead of the one really being opened.
        root_rels = self.relationships("_rels/.rels")
        main = [r for r in root_rels.values() if r.get("Type") == f"{_REL}/officeDocument"]
        _require(len(main) == 1 and main[0].get("TargetMode", "Internal") == "Internal" and
                 _target("_root", main[0].get("Target")) == workbook,
                 "Only the standard transitional XLSX workbook package is supported.")
        book = self.tree(workbook)
        _require(book.tag == _q("workbook"), "Unsupported XLSX workbook namespace.")
        rels = self.relationships("xl/_rels/workbook.xml.rels")
        _require(not any((x.get("Type") or "").lower().endswith(("/vbaproject", "/vbaprojectsignature"))
                         for x in rels.values()), "VBA workbook content is unsupported.")
        shared = [x for x in rels.values() if x.get("Type") == f"{_REL}/sharedStrings"]
        _require(len(shared) <= 1, "Multiple shared-string tables.")
        if shared:
            _require(shared[0].get("TargetMode", "Internal") == "Internal", "External shared-string table.")
            self.load_shared(_target(workbook, shared[0].get("Target")))
        external_ids={ident for ident,rel in rels.items() if rel.get("Type")==f"{_REL}/externalLink"}
        external_inventories=book.findall(_q("externalReferences"))
        _require(len(external_inventories)<=1,"Ambiguous external workbook reference inventory.")
        if external_inventories:
            seen_external=set()
            for ref in external_inventories[0]:
                ref_id=ref.get(f"{{{_REL}}}id")
                _require(ref.tag==_q("externalReference") and ref_id in external_ids and ref_id not in seen_external,
                         "Unresolved or duplicate external workbook reference.")
                seen_external.add(ref_id)
        for rel in rels.values():
            if rel.get("Type") == f"{_REL}/externalLink":
                # The referenced workbook is not followed or opened.
                self.emit("EXTERNAL_WORKBOOK_LINK", None)
        inventories=book.findall(_q("sheets"))
        _require(len(inventories)==1, "Missing or ambiguous XLSX sheet inventory.")
        sheets_container=inventories[0]
        sheets = list(sheets_container)
        _require(1 <= len(sheets) <= _MAX_SHEETS and all(s.tag == _q("sheet") for s in sheets),
                 "Unsupported or excessive XLSX sheet inventory.")
        seen_names = set()
        seen_targets = set()
        seen_ids = set()
        for number, meta in enumerate(sheets, 1):
            name = meta.get("name")
            ident = meta.get(f"{{{_REL}}}id")
            state = meta.get("state", "visible")
            _require(isinstance(name, str) and bool(name) and name.casefold() not in seen_names and
                     state in ("visible", "hidden", "veryHidden") and
                     isinstance(ident, str) and ident in rels and ident not in seen_ids,
                     "Unresolvable or duplicate XLSX sheet inventory entry.")
            seen_names.add(name.casefold())
            seen_ids.add(ident)
            rel = rels[ident]
            _require(rel.get("Type") == f"{_REL}/worksheet" and
                     rel.get("TargetMode", "Internal") == "Internal",
                     "Unsupported or external XLSX sheet type; full worksheet coverage unavailable.")
            target = _target(workbook, rel.get("Target"))
            _require(target not in seen_targets and target != workbook, "Duplicate worksheet target.")
            seen_targets.add(target)
            label = f"sheet-{number}" if self.redact else name
            if state != "visible":
                self.emit("HIDDEN_SHEET", label)
            self.worksheet(target, label, state)
        _require(self.nonempty > 0, "No nonempty cells inspected; workbook coverage is empty.")

    def worksheet(self, path: str, label: str, state: str):
        stack = []
        sheet_data = 0
        last_row = 0
        last_col = 0
        current_row = None
        formulas = set()
        numeric_literals = {}
        local = Counter()
        for event, elem in self.events(path):
            tag = elem.tag
            if event == "start":
                parent = stack[-1] if stack else None
                stack.append(elem)
                if len(stack) == 1:
                    _require(tag == _q("worksheet"), "Unsupported XLSX worksheet namespace.")
                elif tag == _q("sheetData"):
                    _require(len(stack) == 2 and sheet_data == 0, "Ambiguous worksheet sheetData.")
                    sheet_data += 1
                elif tag == _q("row"):
                    _require(parent is not None and parent.tag == _q("sheetData"), "Unsupported worksheet row location.")
                    current_row = _positive(elem.get("r"), MAX_ROWS + 1, "Missing or excessive XLSX row coordinate.")
                    _require(current_row > last_row, "Duplicate or unordered worksheet row.")
                    last_row, last_col = current_row, 0
                    if _flag(elem.get("hidden")):
                        self.emit("HIDDEN_ROW", label, f"row {current_row}")
                elif tag == _q("col"):
                    _require(parent is not None and parent.tag == _q("cols"), "Unsupported worksheet column location.")
                    lo = _positive(elem.get("min"), 16384, "Invalid column-range start.")
                    hi = _positive(elem.get("max"), 16384, "Invalid column-range end.")
                    _require(lo <= hi, "Invalid XLSX column range.")
                    if _flag(elem.get("hidden")):
                        self.emit("HIDDEN_COLUMN", label, f"columns {lo}:{hi}")
                elif tag == _q("c"):
                    _require(parent is not None and parent.tag == _q("row"), "Unsupported worksheet cell location.")
                continue
            parent = stack[-2] if len(stack) >= 2 else None
            if tag == _q("c"):
                self.cells += 1
                local["cell_elements"] += 1
                _require(self.cells <= _MAX_CELLS, "XLSX cells exceed inspection limits.")
                coord = elem.get("r")
                row, col = _coord(coord)
                _require(row == current_row and col > last_col, "Duplicate or unordered worksheet cell.")
                last_col = col
                ctype = elem.get("t", "n")
                _require(ctype in ("n", "s", "b", "str", "inlineStr", "e", "d"),
                         "Unsupported XLSX cell type.")
                ff = elem.findall(_q("f"))
                vv = elem.findall(_q("v"))
                ii = elem.findall(_q("is"))
                _require(len(ff) <= 1 and len(vv) <= 1 and len(ii) <= 1,
                         "Ambiguous worksheet cell representation.")
                formula = ff[0] if ff else None
                value = vv[0].text if vv else None
                inline = ii[0] if ii else None
                nonempty = formula is not None or value is not None or inline is not None
                if nonempty:
                    self.nonempty += 1
                    local["nonempty_cells"] += 1
                # A declared numeric/boolean/shared representation must actually
                # be readable; a malformed cache cannot quietly become a PASS.
                if ctype == "n" and value is not None:
                    _require(len(value) <= 128 and _XML_NUMBER.fullmatch(value) is not None,
                             "Invalid XLSX numeric cell representation.")
                if ctype == "b" and value is not None:
                    _require(value in ("0", "1"), "Invalid XLSX Boolean cell representation.")
                shared_text = None
                if ctype == "s" and formula is None:
                    _require(value is not None, "Missing shared-string index.")
                if ctype == "s" and value is not None:
                    _require(value.isascii() and value.isdecimal() and 1 <= len(value) <= 8,
                             "Invalid shared-string index.")
                    index = int(value)
                    _require(index < len(self.shared), "Unresolvable XLSX shared-string index.")
                    shared_text = self.shared[index]
                if ctype == "inlineStr":
                    _require(value is None and formula is None, "Ambiguous inline string.")
                else:
                    _require(inline is None, "Unexpected inline-string representation.")
                if ctype == "e":
                    self.emit("ERROR_CELL", label, coord)
                if formula is not None:
                    local["formula_cells"] += 1
                    formulas.add((row, col))
                    if self.require_no_formulas:self.emit("FORMULA_NOT_RECALCULATED",label,coord)
                    # A shared-formula follower may have no text; it still has
                    # the <f> element and is counted. No expansion/recalculation.
                    formula_text = formula.text or ""
                    _require(len(formula_text) <= 32767, "XLSX formula exceeds inspection limits.")
                    if not formula_text or formula.get("t","normal")!="normal":
                        self.emit("FORMULA_STRUCTURE_UNCHECKED",label,coord)
                    if "#REF!" in _without_quoted_literals(formula_text).upper() and ctype != "e":
                        self.emit("BROKEN_REFERENCE", label, coord)
                    if _EXTERNAL_BOOK.search(_without_quoted_literals(formula_text, preserve_sheet_quotes=True)):
                        self.emit("EXTERNAL_WORKBOOK_REFERENCE", label, coord)
                    if value is None and ctype != "e":
                        local["formula_without_cache"] += 1
                        self.emit("MISSING_FORMULA_CACHE", label, coord)
                    elif value is not None:
                        local["formula_with_cache"] += 1
                else:
                    text = None
                    if ctype == "s":
                        text = shared_text
                    elif ctype == "inlineStr" and inline is not None:
                        text = _text(inline)
                    elif ctype == "str":
                        text = value
                    if text is not None and _NUMERIC_TEXT.fullmatch(text.strip()):
                        self.emit("NUMERIC_TEXT", label, coord)
                    if ctype == "n" and value is not None:
                        numeric_literals[(row, col)] = coord
                parent.remove(elem)
            elif tag == _q("row"):
                current_row = None
                parent.remove(elem)
            stack.pop()
        _require(not stack and sheet_data == 1, "Worksheet data could not be completely inspected.")
        # Original conservative heuristic: a numeric constant interrupts two
        # immediate formula neighbors in the same column, not proof of overwrite.
        for (row, col), coord in numeric_literals.items():
            if (row - 1, col) in formulas and (row + 1, col) in formulas:
                self.emit("FORMULA_RUN_INTERRUPTED", label, coord)
        self.sheets.append({"sheet": label, "state": state, **{
            key: local[key] for key in ("cell_elements", "nonempty_cells", "formula_cells",
                                        "formula_with_cache", "formula_without_cache")}})


def inspect_xlsx(path: Path, redact: bool = False, require_no_formulas: bool = False) -> dict:
    """Mechanical worksheet inspection, not proof of calculation correctness.

    Invalid input raises InvalidInput. All supported visible and hidden worksheets
    are read from the same bounded bytes. No worksheet selection is offered.
    """
    _require(type(require_no_formulas) is bool,"require_no_formulas must be boolean.")
    path = Path(path)
    _require(path.suffix.lower() == ".xlsx", "Workbook integrity accepts .xlsx only.")
    data = read_bytes(path)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inspector = _Inspector(z, redact, require_no_formulas)
            inspector.scan()
    except InvalidInput:
        raise
    except (zipfile.BadZipFile, ET.ParseError, RuntimeError, ValueError, OSError, KeyError,
            OverflowError, NotImplementedError) as exc:
        raise InvalidInput("XLSX integrity inspection could not safely complete.") from exc
    counts = {k: inspector.counts[k] for k in sorted(_FAIL_CODES | _REVIEW_CODES)}
    failures = sum(counts[k] for k in _FAIL_CODES)
    reviews = sum(counts[k] for k in _REVIEW_CODES)
    total = failures + reviews
    return {
        "schema": "rowfox.xlsx_integrity.v1",
        "status": "FAIL" if failures else "REVIEW" if reviews else "PASS",
        "candidate_sha256": hashlib.sha256(data).hexdigest(),
        "policy":{"require_no_formulas":require_no_formulas},
        "coverage": {
            "worksheets_scanned": len(inspector.sheets),
            "worksheets_declared": len(inspector.sheets),
            "cell_elements": inspector.cells,
            "nonempty_cells": inspector.nonempty,
            "formula_cells_not_recalculated": sum(s["formula_cells"] for s in inspector.sheets),
            "formula_caches_not_validated": sum(s["formula_with_cache"] for s in inspector.sheets),
            "sheets": inspector.sheets,
        },
        "counts": counts,
        "failure_count": failures,
        "review_count": reviews,
        "findings_total": total,
        "findings_truncated": total > len(inspector.findings),
        "findings": inspector.findings,
        "scope": ("Mechanical inspection of every declared supported worksheet, "
                  "including hidden sheets. FAIL: stored error or unquoted broken-reference token; "
                  "REVIEW: uncertain patterns, unsupported formula structures and unavailable formula caches. "
                  "No formula recalculation, cache validation, source comparison, external link access, "
                  "or guarantee of workbook layout, business correctness, or complete Excel compatibility."),
    }
