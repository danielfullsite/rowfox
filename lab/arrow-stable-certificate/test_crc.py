import random,zlib
import numpy as np
import pyarrow as pa
import _arrow_crc
from direct_arrow_v2 import route
r=random.Random(1902)
a=pa.array([bytes(r.randrange(256) for _ in range(r.randrange(200))) for i in range(10000)],type=pa.binary())
for x in (a,a.slice(11,8000),a.slice(100,0),pa.array([b"",b"\x00",b"\xff"],type=pa.binary())):
 for b in (1,3,8,31,128):
    _,o,d=x.buffers()
    assert np.frombuffer(_arrow_crc.route(o,d,x.offset,len(x),b),dtype="<i4").tolist()==[zlib.crc32(v)%b for v in x.to_pylist()]
for args in [(b"1234",b"",0,2,8),(b"\x00"*4+b"\xff"*4,b"",0,1,8),(b"\x00"*8,b"",0,1,0)]:
 try:_arrow_crc.route(*args)
 except ValueError:pass
 else:raise AssertionError("Invalid buffers accepted")
print("CRC32 exact routing and bounds PASS")
