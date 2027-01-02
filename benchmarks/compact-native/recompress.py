"""Build-time ZIP DEFLATE recompression; verify each original member exactly."""
import argparse, zipfile
from pathlib import Path
from unittest.mock import patch
import zopfli.zlib

class Compressor:
    def __init__(self):self.data=bytearray()
    def compress(self, data):
        self.data.extend(data)
        return b""
    def flush(self):
        # zlib framing = 2-byte header and 4-byte Adler32 trailer; ZIP stores raw DEFLATE.
        return zopfli.zlib.compress(bytes(self.data),numiterations=15)[2:-4]

def recompress(original,output):
    if output.exists():raise FileExistsError(output)
    original_get=zipfile._get_compressor
    def get(method,level=None):
        return Compressor() if method==zipfile.ZIP_DEFLATED else original_get(method,level)
    with zipfile.ZipFile(original) as a, patch.object(zipfile,"_get_compressor",get),zipfile.ZipFile(output,"x") as b:
        for i in a.infolist():
            b.writestr(i,a.read(i),compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(original) as a,zipfile.ZipFile(output) as b:
        assert a.namelist()==b.namelist() and b.testzip() is None
        assert all(a.read(n)==b.read(n) for n in a.namelist())

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("original",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    recompress(a.original,a.output)
    print(a.original.stat().st_size,"->",a.output.stat().st_size)
