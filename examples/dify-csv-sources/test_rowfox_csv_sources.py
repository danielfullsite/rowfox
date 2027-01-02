"""Regression check for https://github.com/langgenius/dify/issues/50011.

Copy into api/tests/unit_tests/core/rag/extractor/ in a Dify checkout.
Install rowfox==0.7.8 in the test environment only. From api/ run
python -m pytest -q tests/unit_tests/core/rag/extractor/test_rowfox_csv_sources.py

An ordinary pytest run now checks each change. A missing Rowfox installation
fails collection so that disabling this check cannot look like a passing run.
Reference: https://github.com/danielfullsite/rowfox
"""

import csv
from decimal import Decimal
from pathlib import Path

import pytest
from rowfox.core import compare_files

from core.rag.extractor.csv_extractor import CSVExtractor


def _identity(value: object, numeric: bool) -> str:
    # Typed integers may be displayed with .0. Never round via float here.
    if not numeric:
        return str(value)
    number = Decimal(str(value))
    assert number.is_finite() and number == number.to_integral_value()
    return str(int(number))


@pytest.mark.parametrize(
    "ids,numeric",
    [
        (["00123", "123", "NA", "NULL", "1E2"], False),
        (["101", "202"], True),
        ([str(2**53), str(2**53 + 1)], True),
        ([str(-(2**53) - 1), str(-(2**53))], True),
        ([str(2**63 - 2), str(2**63 - 1)], True),
    ],
    ids=[
        "literal-text",
        "small-integers",
        "positive-boundary",
        "negative-boundary",
        "int64-limit",
    ],
)
def test_csv_identity(tmp_path: Path, ids: list[str], numeric: bool) -> None:
    source = tmp_path / "input.csv"
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["id", "score"])
        writer.writerows((value, "0.5") for value in ids)

    docs = CSVExtractor(
        str(source),
        encoding="utf-8",
        source_column="id",
        csv_args={"dtype": {"id": "int64", "score": "float64"}} if numeric else None,
    ).extract()

    # Key by the original row label. Using the ID under test could hide a collision.
    expected = tmp_path / "expected.csv"
    actual = tmp_path / "actual.csv"
    header = ["row", "metadata_source", "indexed_id"]
    with expected.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows((i, value, value) for i, value in enumerate(ids))
    with actual.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for doc in docs:
            # This fixture contains only two fields with no embedded delimiters.
            fields = dict(pair.split(": ", 1) for pair in doc.page_content.split(";"))
            writer.writerow(
                [
                    doc.metadata["row"],
                    _identity(doc.metadata["source"], numeric),
                    _identity(fields["id"], numeric),
                ]
            )

    report = compare_files(str(expected), str(actual), "row", [])
    assert report["status"] == "PASS", report["findings"]
    assert len(docs) == len(ids)
