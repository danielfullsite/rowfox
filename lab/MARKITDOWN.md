# MarkItDown: conversion is not verification

We independently reproduced both published Excel fixtures using installed
**Microsoft MarkItDown 0.1.10**, pandas 3.1.2 and openpyxl 3.1.5. No model,
API keys or network conversion.

| Public issue | Actual converter output | ReportRift |
|---|---|---|
| [#2532](https://github.com/microsoft/markitdown/issues/2532) | 123456789.123 → 1.234568e+08 (123456800) | FAIL, one changed numeric cell (+10.877); 0.1 is unchanged |
| [#2498](https://github.com/microsoft/markitdown/issues/2498) | NA, NULL and blank all become NaN | FAIL, three altered cells |

For each exact published workbook fixture we ran the actual converter and read
the original workbook's stored values using openpyxl. The lab extracts only
these simple pipe tables into rectangular CSVs with explicit positional
fixture IDs. It normalizes numeric exponents **exactly**, without rounding.
This is not a general Markdown table parser. Do not use row position as an
implicit key for reordered real exports.

Both hand-authored faithful outputs pass. The precision fixture also has a
numerically equivalent scientific-notation control which passes. The point is
loss of information, not differences in display spelling.

MarkItDown is a useful converter addressing a different problem. ReportRift
can act as an independent verification layer alongside it. No claim of
better conversion or upstream adoption, and no contact with its maintainers.

```sh
python -m pip install 'markitdown[xlsx]==0.1.10' 'pandas==3.1.2' 'openpyxl==3.1.5'
python -m lab.markitdown_cases > observed.json
```

[Complete actual output and comparison results](markitdown_results.json).

## Native verifier (0.4+)

The original fixture-only adapter remains as historical evidence. ReportRift
now verifies the actual Markdown file directly against XLSX, no CSV extraction
step. The two original fixtures have no unique key, so `--ordered` is explicit:

```sh
reportrift verify-markdown source.xlsx converted.md --ordered --numeric money
# Second fixture: normalize blank cells only when the approved policy says so.
reportrift verify-markdown source.xlsx converted.md --ordered --blank-as-empty
python -m lab.markitdown_native
```

[Native CLI results](markitdown_native_results.json): both actual outputs exit
1 (FAIL); both faithful outputs and equivalent scientific spelling exit 0.
Use `--key id` for real data with stable unique IDs. Multiple Markdown tables
require explicit table index. This does not render arbitrary Markdown, HTML,
formulas, PDF, or prose; only simple rectangular pipe tables are within scope.
