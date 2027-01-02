# Escape parser experiments (not promoted)

These are inert patches and archival local runners, not changes to Rowfox's runtime. Each was applied separately to the same baseline source (fingerprints in the holdout run). Apply from the repository root with `patch -p1`, build the native module using the repository's normal build, and run the paired harnesses from a separate baseline checkout. The original harnesses expect sibling directories `escape-candidate`, `escape2-candidate`, and `rowfox-work/fixtures` (pinned snapshots); adjust paths as needed. Both candidates passed 88 control checks and all 72 paired report cases, but neither met the no-regression gate.

| Candidate | Large airports JSON speedup vs baseline | Ordinary JSON median | Worst ordinary | Ordinary ratios below 0.95 |
|---|---:|---:|---:|---:|
| first | 9.24–14.57× | 1.02× | 0.79× | 15/60 |
| fallback only | 8.80–12.54× | 1.06× | 0.90× | 6/60 |

The second candidate keeps the existing primary route and invokes its separate canonical-escape route only after the existing route declines input. Results are from one warm local paired A/B per candidate, with rotating order and exact report checks. They are a promising diagnostic only: ordinary-case timing regressions require further investigation, including a repeat under controlled hardware. Neither patch is integrated. No assertion about speed versus any comparator is made based on these prototype A/B runs. See raw JSON, patches, and harnesses alongside this file.
