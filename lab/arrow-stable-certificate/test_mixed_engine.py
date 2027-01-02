"""Additive verification of mixed key order and forced exact fallback."""
from pathlib import Path
import random,tempfile
from unittest.mock import patch
import pyarrow as pa
import direct_arrow_v2 as engine
from rowfox import core
r=random.Random(7311)
def read(t):return pa.RecordBatchReader.from_batches(t.schema,t.to_batches(max_chunksize=31))
def table_report(a,b,key):
    with tempfile.TemporaryDirectory() as d:
        out=engine.verify(read(a),read(b),key,[],scratch=d,buckets=16)['report']
        assert not list(Path(d).iterdir())
    def conv(t,h):return core.Table(t.column_names,[{k:engine.text(v) for k,v in x.items()} for x in t.to_pylist()],h,'arrow')
    expected=core.compare(conv(a,out['source_sha256']),conv(b,out['candidate_sha256']),key,[],'0')
    assert out==expected
    return out
rows=[dict(s=['é','\x00','abc','世界','a:'][i%5],i=[-2**63,2**63-1][i] if i<2 else i-1000,v=i) for i in range(1000)]
left=pa.Table.from_pylist(rows)
other=[dict(x,v=x['v']+1) for x in rows if x['i']%7];other.append({'s':'new','i':-10,'v':0})
# Avoid accidental duplicate when the new tuple is present.
r.shuffle(other);right=pa.Table.from_pylist(other)
for key in (['s','i'],['i','s']):
    a=table_report(left,right,key)
    with patch.object(engine._arrow_match,'match_mixed',return_value=None):
        assert table_report(left,right,key)==a
    duplicate=pa.concat_tables([right,right.slice(0,1)])
    with tempfile.TemporaryDirectory() as d:
        try:engine.verify(read(left),read(duplicate),key,[],scratch=d,buckets=16)
        except engine.InvalidInput:assert not list(Path(d).iterdir())
        else:raise AssertionError('duplicate passed')
print('Mixed key order, forced fallback, int extremes and duplicate controls PASS')
