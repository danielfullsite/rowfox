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
