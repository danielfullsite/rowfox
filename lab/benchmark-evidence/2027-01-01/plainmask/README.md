# Delimiter mask follow-up — rejected as neutral

Experimental SSE2 delimiter scan over quote-free rows, on top of plaincsv.patch.
All 18 additional CSV parity controls passed. The paired 12-case large CSV
screen was exact in every returned report. The VIX shuffled/mixed ratio
against the prior plain CSV candidate was 0.985x (A/A 0.978x): no clear gain.
Full holdout was not repeated because this targeted screen did not show a
meaningful improvement. No runtime promotion. The zero ordinary-case count
in the script output does not imply ordinary regression certification: the
screen intentionally contains 12 large CSV cases only.
