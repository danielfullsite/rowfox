import random,struct
import pyarrow as pa
import _arrow_match
import numpy as np

def args(a):
 _,o,d=a.buffers();return o,d,a.offset,len(a)
def check(a,b):
 arr_a=pa.array(['prefix']+a+['suffix'],type=pa.string()).slice(1,len(a));arr_b=pa.array(['prefix']+b+['suffix'],type=pa.string()).slice(1,len(b));result=_arrow_match.match(*args(arr_a),*args(arr_b))
 if len(set(a))!=len(a) or len(set(b))!=len(b):assert result is False;return
 assert result is not None and result is not False
 m={x:i for i,x in enumerate(b)}
 assert np.frombuffer(result,dtype='<i4').tolist()==[m.get(x,-1) for x in a]
rng=random.Random(1812)
for a,b in [([],[]),([],['a']),(['a'],[]),(['a'],['a']),(['a'],['b']),(['a','a'],[]),(['a','a'],['a']),(['c'],['a','a']),(['','a\x00','é'],['é','a\x00',''])]:check(a,b)
keys=['x\x00'+str(i)+'é' for i in range(4000)]
for _ in range(100):check(rng.sample(keys,rng.randrange(2000)),rng.sample(keys,rng.randrange(2000)))
for offsets in [struct.pack('<II',0,6),struct.pack('<II',2,1)]:
 try:_arrow_match.match(offsets,b'a',0,1,struct.pack('<II',0,1),b'a',0,1)
 except ValueError:pass
 else:raise AssertionError('Accepted invalid offsets')
print('Native exact membership: 109 edge/randomized cases + 2 malformed-buffer controls PASS')
