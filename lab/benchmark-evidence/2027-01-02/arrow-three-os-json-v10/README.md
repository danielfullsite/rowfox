# Follow-up: actual file certification and new JSON/Arrow candidates (2027-01-02)

**No promotion or merge.** Raw samples retained. All JSON runs use the
existing 60 full serialized-report scenarios, 15 paired trials, same seed,
same exact report oracle and unchanged per-case paired bootstrap. Local
experiments ran on pinned separate CPUs but overlapped other local work
(shared disk/host noise); they are not independent hardware reproductions.
V9 ordinal fast path: 59/60 point medians >=5x, 44/60 lower bound >=5x,
6.83x median vs Polars. V10 source-only bulk validation: 60/60 point medians
>=5x in both runs, 56/60 and 53/60 lower bounds, 7.40x and 6.80x median.
Regressions vs V8 retained. Supplemental comparison of V10 against built
public main source 44df44517fe9a7b3ba7b475721002f4dbebb2a91 (0.7.8)
shows one point regression (VIX shuffled/same, 0.992x). Installed public
wheel was not verified; cannot certify zero regression. No simultaneous
confidence bound or external replication.

[Actual Arrow file CI #46](https://github.com/danielfullsite/rowfox/actions/runs/53267896321)
three platforms succeeded on 100M rows per compressed IPC file (200M rows
total), byte-identical input hashes and report hash across all three and
local Linux. Exact arithmetic oracle: 2,219,603 findings, 2,008,802 changed
rows, 100,301 each added and missing; 6,152,096,040 logical temporary bytes.
Linux 224.516s / 619290624 bytes RSS; macOS 314.131s / 661995520 bytes;
Windows 360.015s / 450146304 bytes. These are synthetic trusted flat schema
workloads, not all Arrow types or production certification. The 100M rival
comparison in this CI is not yet complete.

V3 Arrow: explicit Python Unicode whitespace set trimmed by Arrow, exact
cap-aware lexicographic filtering before materialization. All comparisons,
totals and counts still performed. Exhaustive Unicode codepoint and high
finding-count exact parity checks. 1M per file three paired repetitions:
V2 median 3.545s, V3 2.948s, Polars 2.925s, DuckDB 3.180s, pandas 5.786s.
V4 adds portable C++ CRC32 routing, byte parity against zlib and bounded
buffers; fallback remains original CRC32. No CRC used for equality.
Separate three-repetition 1M comparison: V4 3.673s (worse than V3 2.913s,
Polars 2.686s), wins against V2 4.678s and DuckDB 3.892s on those medians.
All reports identical, one input schema. At 10M, V2 40.735s, V3 31.951s,
Polars 24.747s, DuckDB 25.949s, pandas 62.195s; separate same-file V4 26.850s
(1.52x relative V2, still slower than Polars/DuckDB). All hashes match.
Single experimental 10M runs, timing not a statistical victory. Native
helper only compiled locally on Linux; no cross-platform certification
of V4. No production integration. All benchmark versions rejected for
promotion so far. Build native optional module with standard C++17 compiler
and Python headers (Linux command: g++ -O3 -DNDEBUG -std=c++17 -shared -fPIC
$(python3-config --includes) arrow_crc.cpp -o _arrow_crc$(python3-config --extension-suffix)).

V11 candidate adaptive bulk validation: 59/60 point medians >=5x, 46/60
lower bounds >=5x, 6.67x median; one lower bound even missed 3x.
Rejected. Correctness checks passed; no performance promotion.
