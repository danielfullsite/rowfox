"""Seeded differential checks of compact canonical JSON, full report parity."""
import json,random,tempfile
from pathlib import Path
from unittest.mock import patch
from rowfox import core,_escapescan
rng=random.Random(72931)
def enc(rows):return json.dumps(rows,ensure_ascii=False,separators=(',',':')).encode()
def report(a,b):
    try:return core.compare_files(a,b,'id',[])
    except core.InvalidInput as e:return ('INVALID',str(e))
alphabet=['','plain','é','中国','x\\y','"quoted"','\n\r\t\b\f','😀','{[,:]}','a'*64,'\u2003']
total=0;direct=0
with tempfile.TemporaryDirectory() as d:
    a,b=(Path(d)/x for x in ('a.json','b.json'))
    for trial in range(160):
        rows=[dict(id=f'{i:04}',name=rng.choice(alphabet),v='p'*40+rng.choice(alphabet),amount=str(i%17)) for i in range(220)]
        other=[dict(r) for r in rows]
        mode=trial%10
        if mode==0:rng.shuffle(other)
        elif mode==1:
            for r in other:r['v']=rng.choice(alphabet)+'n'*40
            rng.shuffle(other)
        elif mode==2:other=other[1:]+[dict(id='new',name='x\\y',v='edited',amount='0')];rng.shuffle(other)
        elif mode==3:other.append(dict(other[0]));rng.shuffle(other)
        elif mode==4:rows.insert(50,dict(rows[0]));rng.shuffle(rows)
        elif mode==5:other[-1]['id']='\u2003'
        elif mode==6:other[-1]['id']='key\\escaped'
        elif mode==7:other[-1]['name']='new\t😀'
        elif mode==8:other=[dict(reversed(list(r.items()))) for r in other]
        elif mode==9:other[-1]['amount']=12
        x,y=enc(rows),enc(other)
        # Change bytes in the last candidate row, including after a duplicate,
        # to ensure no earlier valid row or key can suppress malformed input.
        if trial%16==3:y=y[:-1]+b',]'
        elif trial%16==7:y=y.replace(b'"v":"',b'"v":"\xff',1)
        elif trial%16==11:y=y.replace(b'"v":"',b'"v":"\\q',1)
        elif trial%16==15:y=y.replace(b'"v":"',b'"v":"\xc0\xaf',1)
        if trial%17==6:y=y.replace(b'"v":"',b'"v":"\\u0061',1)
        a.write_bytes(x);b.write_bytes(y)
        got=report(a,b)
        with patch.object(core,'_text_table',None):want=report(a,b)
        assert got==want,(trial,got,want)
        direct+=_escapescan.json_canonical_escape_changes(x,y,b'id') is not None
        total+=1
print(f'{total} full-report/exact INVALID parity controls; {direct} direct canonical results')
