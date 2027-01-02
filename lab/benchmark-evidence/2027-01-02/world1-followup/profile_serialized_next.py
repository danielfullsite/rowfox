import hashlib,json,tempfile,time,statistics
from pathlib import Path
from lab import rowfox_benchmark as v
from rowfox import core,_scan,_escapescan
import sys
sys.path.insert(0,str(Path("world-benchmark-work/serialized_lab").resolve()))
from serialized_v4 import serialize_compare
def med(fn):
 a=[]
 for i in range(201):
  t=time.perf_counter_ns();fn();a.append((time.perf_counter_ns()-t)/1e6)
 return round(statistics.median(a),4)
with tempfile.TemporaryDirectory() as d:
 a,b=Path(d)/"a.json",Path(d)/"b.json"
 for name,key,h in v.DATASETS[:2]:
  rows=v.load(Path("rowfox-work/fixtures"),name,key,h);v.write(a,rows)
  for order,scenario in [("ordered","missing"),("ordered","added"),("ordered","mixed"),("shuffled","edit-1"),("shuffled","added")]:
   v.write(b,v.mutate(rows,key,scenario,order));aa,bb=a.read_bytes(),b.read_bytes();k=key.encode()
   f=_escapescan.json_canonical_escape_bytes if (b"\\" in aa or b"\\" in bb) and len(aa)+len(bb)>=131072 else _scan.json_report_bytes
   print(name,order,scenario,len(aa),len(bb),"escaped",b"\\" in aa or b"\\" in bb,"native",med(lambda:f(aa,bb,k)),"read",med(lambda:(core.read_bytes(a),core.read_bytes(b))),"hash",med(lambda:(hashlib.sha256(aa).hexdigest(),hashlib.sha256(bb).hexdigest())),"full",med(lambda:serialize_compare(a,b,key)),flush=True)
