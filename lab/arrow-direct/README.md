# Experimental direct Arrow verification
Not a production API or speed claim against a competitor. Single int64 key;
shared int64/string/bool columns, integer numeric tolerances, exact comparison
and complete bounded findings contract. No CSV files; bounded Arrow IPC
partition spill. Hashes identify framed Arrow schema and batch bytes, not
original containers. Flat trusted local RecordBatchReaders only. No floats,
nulls, nested data, composite/string keys, decimal input, or redaction in
this candidate. No silent fallback. The exact reference and rejection tests
and two arithmetic synthetic scale oracles are runnable independently.
Standard public hosted CI tests 100M rows on each side in two separate
distributions, on Linux, macOS and Windows. Successful CI is not security
review or a production release. Runtime bounds and disk usage are explicitly
part of the design; the lab is not hardened for arbitrary untrusted Arrow
providers. See public benchmark evidence for actual outcomes.
