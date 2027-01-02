# Silent Data Fail 001 — CSV newline normalization

![All three rows arrive, but two cells change under newline normalization; the proposed fix passes. Synthetic control.](proof.png)

Independent local synthetic control of the code change proposed in LlamaIndex
PR #25268 (open at the time of writing):
https://github.com/run-llama/llama_index/pull/25268

The upstream PR reports a failure on csv-spectrum 2.0.0 and a proposed fix.
Our separate minimal Python reproduction exercises the same newline handling
with three synthetic rows containing LF, CRLF, and CR within quoted cells.
It does not run the complete LlamaIndex package or its public dataset.

- Both reader paths return 3/3 data rows.
- Default newline translation: 2 CHANGED_CELL findings, exit 1.
- Proposed newline="" handling: 0 findings, exit 0.

Run from the pinned Rowfox source checkout
28106e87ea28e692e994778ff7472efc1348615b (portable Python 0.7.8; not a published
wheel verification):
    PYTHONPATH=. python examples/silent-data-fails/001-csv-newline/reproduce.py

All 11 retrieved Python source blobs matched the Git tree. The synthetic
fixture is generated at runtime. No network calls, installed LlamaIndex
integration, actual AI failure, or adoption are claimed by this control.
[Raw results](results.json).
