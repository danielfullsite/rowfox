"""Additive typed-key tests. Original controls unchanged."""
import random,struct
import pyarrow as pa
import numpy as np
import _arrow_match

def args(rows):
    s=pa.array(['prefix']+[x[0] for x in rows]+['suffix'],type=pa.string()).slice(1,len(rows))
    n=pa.array([99]+[x[1] for x in rows]+[99],type=pa.int64()).slice(1,len(rows))
    _,off,data=s.buffers();_,ints=n.buffers()
    return off,data,s.offset,len(s),ints,n.offset

def check(a,b):
    r=_arrow_match.match_mixed(*args(a),*args(b))
    if len(set(a))!=len(a) or len(set(b))!=len(b):assert r is False;return
    assert r is not None and r is not False
    m={x:i for i,x in enumerate(b)}
    assert np.frombuffer(r,dtype='<i4').tolist()==[m.get(x,-1) for x in a]
rng=random.Random(9124)
K=[(x,n) for x in ['','a','ab','a\0','é','位置','-'] for n in [-2**63,-1,0,1,2**63-1]]+[(str(i%51),i-1000) for i in range(2500)]
for a,b in [([],[]),([],K[:1]),(K[:1],[]),(K[:2],K[:2]),(K[:2],K[1:3]),(K[:1]*2,K[:3]),(K[:3],K[:1]*2)]:check(a,b)
for _ in range(150):check(rng.sample(K,rng.randrange(1400)),rng.sample(K,rng.randrange(1400)))
try:_arrow_match.match_mixed(struct.pack('<II',0,1),b'a',0,1,b'',0,*args(K[:1]))
except ValueError:pass
else:raise AssertionError('short integer buffer accepted')
print('157 typed mixed exact membership cases and malformed int64 buffer PASS')
