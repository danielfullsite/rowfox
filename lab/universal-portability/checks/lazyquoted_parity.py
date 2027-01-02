import csv,io,random,tempfile
from pathlib import Path
from unittest.mock import patch
from rowfox import core
rng=random.Random(1401)
rows=[[f"{i:08}",['a,b','\"doubled\"','é','', 'no quote','ordinary'][i%6],"x"*24] for i in range(7000)]
def encode(rows,header=("id","v","x"),quote=csv.QUOTE_MINIMAL,line="\r\n"):
    s=io.StringIO(newline="");w=csv.writer(s,quoting=quote,lineterminator=line);w.writerow(header);w.writerows(rows);return s.getvalue().encode()
def result(a,b):
    try:return core.compare_files(a,b,"id",[])
    except core.InvalidInput:return "INVALID"
with tempfile.TemporaryDirectory() as d:
    a,b=Path(d)/"a.csv",Path(d)/"b.csv";shuffled=rows[:];rng.shuffle(shuffled)
    mixed=[r.copy() for r in shuffled[9:]]+[["new","a,b","new"]]
    for r in mixed[::2]:r[1]='quoted "change",'
    tests={"same":encode(rows),"shuffled":encode(shuffled),"mixed":encode(mixed),
        "dense":encode([[r[0],'changed, "quote"','other'] for r in rows]),
        "quote-all":encode(shuffled,quote=csv.QUOTE_ALL),
        "multiline":encode(rows+[["new","line\nmore","other"]]),
        "bare-cr":encode(shuffled,line="\r"),"lf":encode(shuffled,line="\n"),
        "duplicate":encode(rows+[rows[0]]),"blank":encode(rows+[["\u2003","quoted,","other"]]),
        "short":encode(rows+[["new","a,b"]]),"wide":encode(rows+[["new","a,b","z","q"]]),
        "malformed":encode(rows)+b'new,"unterminated,x\n',
        "invalidutf8":encode(rows)+b"new,\xff,x\n","trailing":encode(rows).rstrip(b"\r\n"),
        "bom":b"\xef\xbb\xbf"+encode(rows),
        "nul":encode(rows+ [["new","ROWFOX_NUL_MARKER","other"]]).replace(b"ROWFOX_NUL_MARKER",b"x\x00y"),
        "reordered":encode([[r[2],r[0],r[1]] for r in rows],header=("x","id","v"))}
    for name,data in tests.items():
        a.write_bytes(encode(shuffled));b.write_bytes(data);got=result(a,b)
        with patch.object(core,"_text_table",None):want=result(a,b)
        assert got==want,name
        print(name,"PASS",flush=True)
    # Test the NUL fixture as source too; never use the runtime csv writer
    # to manufacture NUL bytes (Python 3.10 rejects those before comparison).
    a.write_bytes(tests["nul"]);b.write_bytes(encode(rows))
    got=result(a,b)
    with patch.object(core,"_text_table",None):want=result(a,b)
    assert got==want,"nul source"
    print("nul source PASS",flush=True)
