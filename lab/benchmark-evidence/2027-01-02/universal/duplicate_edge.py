"""Differential duplicate and escape controls; both input directions, exact errors."""
from pathlib import Path
import json,tempfile,random
from unittest.mock import patch
from rowfox import core, _scan, _escapescan
def enc(rows,**opts):return json.dumps(rows,ensure_ascii=False,separators=(',',':'),**opts).encode()
def raw_result(a,b):
    try:return core.compare_files(a,b,'id',[])
    except core.InvalidInput as e:return ('INVALID',str(e))
rng=random.Random(1821)
base=[dict(id=f'{i:05}',x=f'v{i:05}',y='z'*32) for i in range(1500)]
count=0
with tempfile.TemporaryDirectory() as d:
    a,b=(Path(d)/s for s in ('a.json','b.json'))
    for escaped in (False,True):
        left=[{**r,'y':r['y']+('é\\\n\t"\b\f\r' if escaped and i%3==0 else '')} for i,r in enumerate(base)]
        raw=enc(left)
        native=_escapescan.json_canonical_escape_changes if escaped else _scan.json_report_changes
        for shuffled in (False,True):
            right=left.copy();right.insert(31,left[17])
            if shuffled:rng.shuffle(right)
            dup=enc(right)
            assert native(raw,dup,b'id') is False
            assert native(dup,raw,b'id') is False
            for x,y in ((raw,dup),(dup,raw),(dup,dup),(raw,dup[:-1]+b',]'),(dup,raw+b'x'),(raw,dup.replace(b'"x":"v00000"',b'"x":"v00000","x":"oops"',1)),(raw,dup.replace(b'"id":"00000"',b'"id":"\\u0030\\u0030\\u0030\\u0030\\u0030"',1)),(raw,dup.replace(b'"id":"00000"',b'"id":" "',1)),(raw,dup.replace(b'"y":"',b'"y":"\\/',1)),(raw,dup.replace(b'"y":"',b'"y":"\\u0022',1)),(raw,dup.replace(b'"y":"',b'"y":"\\q',1)),(raw,dup.replace(b'"y":"',b'"y":"\x01',1))):
                a.write_bytes(x);b.write_bytes(y)
                got=raw_result(a,b)
                with patch.object(core,'_text_table',None):want=raw_result(a,b)
                assert got==want,(escaped,shuffled,got,want)
                count+=1
            assert native(raw,dup[:-1]+b',]',b'id') is None
    # Valid escaped edits must decode exactly; compare findings including truncation.
    left=[dict(id=f'{i:05}',x='old\\\n"é',y='\told') for i in range(4000)]
    right=[dict(id=r['id'],x='new\\\t"中',y='\rnew') for r in left];rng.shuffle(right)
    for variant in (enc(right),json.dumps(right,ensure_ascii=True).encode(),json.dumps(right,indent=2,ensure_ascii=False).encode()):
        a.write_bytes(enc(left));b.write_bytes(variant)
        got=raw_result(a,b)
        with patch.object(core,'_text_table',None):want=raw_result(a,b)
        assert got==want
        count+=1
print(count,'differential controls passed (including exact INVALID messages and direct native sentinel assertions)')
