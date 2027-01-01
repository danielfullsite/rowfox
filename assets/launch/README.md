# Rowfox launch kit

**0.7.3** · Two million shuffled rows, one changed value. [Landscape](wide/rowfox-073.png) · [Portrait](feed/rowfox-073.png) · [Protocol and limitations](../../lab/DUCKDB.md)

Pick [landscape](wide/) for social links, [portrait](feed/) for a carousel or [vertical](stories/) for stories. Each image includes the repository address. Keep the methods and version labels visible when sharing.

| Topic | 1600 × 800 | 1080 × 1350 | 1080 × 1920 | Evidence |
|---|---|---|---|---|
| Same total, wrong rows | [Wide](wide/1-intro.png) | [Feed](feed/1-intro.png) | [Story](stories/1-intro.png) | [Demo](../../README.md#try-it-in-seconds) |
| Two million rows per file | [Wide](wide/2-timing.png) | [Feed](feed/2-timing.png) | [Story](stories/2-timing.png) | [0.7.1 protocol](../../lab/LAUNCH.md) |
| Missing order | [Wide](wide/3-orders.png) | [Feed](feed/3-orders.png) | [Story](stories/3-orders.png) | [Source](../../examples/source.csv) and [export](../../examples/missing.csv) |
| Acceptance decisions | [Wide](wide/4-accuracy.png) | [Feed](feed/4-accuracy.png) | [Story](stories/4-accuracy.png) | [32 designed cases](../../lab/gate-accuracy.json) |
| Five implementations | [Wide](wide/5-comparison.png) | [Feed](feed/5-comparison.png) | [Story](stories/5-comparison.png) | [0.5 protocol](../../lab/COMPETITIVE.md) |

![Rowfox native gate took 0.638 seconds vs 20.31 seconds for a custom pandas validator](wide/2-timing.png)

The native gate reads two ordered files and computes counts and hashes. This run repeats 1,461 weather records with generated IDs. Our custom pandas validator includes a separate structural scan, read_csv, decimal conversion and sorting. Each time is a median of three warm calls on one machine. Both accepted the pair.

![8 controls accepted and 24 blocked as expected](wide/4-accuracy.png)

The strict pandas adapter also got all 32 decisions right. These examples do not estimate a detection rate on unknown files.

![Historical 45,000-row comparison with repeated weather values](wide/5-comparison.png)

The 0.5 chart covers the detailed comparison, five warm runs and different adapters. Do not combine its numbers with the native gate timing.
