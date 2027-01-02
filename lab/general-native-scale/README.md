# Experimental general-schema partitioned CSV comparison

This is a **standalone Linux lab**, not a replacement for the public Rowfox engine or a production-scale certification. It compares exact UTF-8 text across identical ordered CSV headers using one to eight declared key columns. It supports quoted commas, doubled quotes and LF/CRLF multiline records, missing/added rows and exact changed-cell reports; matching uses complete length-prefixed key values, never digest equality alone.

Limits: 100 million rows per side, 2,048 partitions, 100,000 rows and 32 MiB per partition, 8 GiB total spill budget, 256 MiB minimum free reserve, 1 MiB records, 128 KiB fields. Linux fd limit 64 was exercised. Unsupported schemas, invalid input and exhausted budgets fail closed. No numeric tolerance, decimal totals, redaction, schema changes, JSON, Windows/macOS portability, public report/API equivalence, or production integration is claimed. Input stability is checked, but adversarial concurrent mutation is not certified.

## Reproduce
Linux, C++17, OpenSSL development headers, Python 3.11+, approximately 7 GiB free disk for the large test:
```sh
cd lab/general-native-scale
g++ -O3 -std=c++17 -DROWFOX_BUCKETS=2048 -DROWFOX_SPILL_BUFFER=8192 generic_partition.cpp -o generic_partition -lcrypto
g++ -O3 -std=c++17 fixture.cpp -o fixture
python verify.py 1000000
python verify.py 100000000
PYTHONPATH=../.. python parity.py
```
Fixture source and candidate each contain N rows, with composite region/id keys, non-ASCII text and embedded newlines. The candidate is randomly reordered with a fixed seed and every 97th ID changed. The oracle validates all IDs and values without calling Rowfox; generation and fixture validation share the literal fixture formula. Then the comparison's hashes, counts, exact first 5,000 findings and temporary-file cleanup are checked. Expected FAIL is proof the changes were detected, not an execution failure. The separate reference-parity test verifies the report projection in varied small/medium cases; it does not itself exercise the 100M production API.

## Observed local results (2027-01-01)

| Rows per file | Exact changes | Engine time | Engine peak RSS | Max rows per partition |
| ---: | ---: | ---: | ---: | ---: |
| 1,000,000 | 10,310 | 2.56 s | 23.04 MiB | 534 |
| 100,000,000 | 1,030,928 | 326.06 s | 30.79 MiB | 49,250 |

For the 100M run, two files (200M rows total) were independently checked by the fixture oracle before comparison. All input and output checks passed; temporary spill was 2,919,896,900 bytes. The report status is correctly FAIL because the candidate differs. Engine time excludes generation and separate oracle validation; engine RSS excludes generator and oracle. This is a narrow local scale result, not an independent developer reproduction. See the JSON summaries and regenerate the complete finding arrays using the script. Reference parity passed 21 cases.
