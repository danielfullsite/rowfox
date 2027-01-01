# Contributing

Please report a minimal, synthetic reproduction, with the command, expected exit code and observed exit code. Never attach client data, tokens, keys or identifying rows. Good first contributions: an edge case with a failing test, a tested format adapter, a translation correction, or a reproducible documentation example.

Run `python -m unittest discover -s tests -v` and `python -m reportrift demo`. XLSX tests skip if openpyxl is not installed. Keep all core functionality offline and don't introduce automatic config writes. Explain any changed contract semantics and do not count malformed input as PASS.
