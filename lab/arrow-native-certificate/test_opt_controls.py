from pathlib import Path
import tempfile
import pyarrow as pa
import pyarrow.compute as pc
from direct_arrow_v2 import PYTHON_WHITESPACE,verify,InvalidInput
from rowfox import core
from direct_arrow_v2 import text
assert PYTHON_WHITESPACE=="".join(chr(i) for i in range(0x110000) if chr(i).isspace())
for start in range(0,0x110000,65536):
    values=[chr(i) for i in range(start,min(start+65536,0x110000)) if not 0xd800<=i<=0xdfff]
    assert pc.equal(pc.utf8_trim(pa.array(values),characters=PYTHON_WHITESPACE),"").to_pylist()==[not s.strip() for s in values]
def check(a,b):
    with tempfile.TemporaryDirectory() as scratch:
        r=verify(pa.RecordBatchReader.from_batches(a.schema,a.to_batches(max_chunksize=512)),pa.RecordBatchReader.from_batches(b.schema,b.to_batches(max_chunksize=512)),["region","id"],scratch=scratch,buckets=16)["report"]
        assert not list(Path(scratch).iterdir())
    def t(x,h):return core.Table(x.column_names,[{k:text(v) for k,v in row.items()} for row in x.to_pylist()],h,"arrow")
    expect=core.compare(t(a,r["source_sha256"]),t(b,r["candidate_sha256"]),["region","id"],[],"0")
    assert r==expect
    return r["findings_total"]
n=20000
a=pa.table({"region":["é" if i%2 else "\x00" for i in range(n)],"id":range(n),"v":range(n),"w":[True]*n})
b=pa.table({"region":["é" if i%2 else "\x00" for i in range(6000,n+6000)],"id":range(6000,n+6000),"v":[-1]*n,"w":[False]*n})
print("Full cap with missing/added and changed:",check(a,b))
b=pa.table({"region":a["region"],"id":a["id"],"v":[-1]*n,"w":[False]*n})
print("Full cap with changed-only and tiebreak:",check(a,b))
print("Unicode whitespace and capped ordering PASS")
