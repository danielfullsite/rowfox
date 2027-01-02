"""Force large quote-free path; compare report or INVALID against Python."""
import csv, random, tempfile
from pathlib import Path
from unittest.mock import patch
from rowfox import core
def result(a,b):
    try:return core.compare_files(a,b,"id",[])
    except core.InvalidInput:return "INVALID"
rng=random.Random(1401)
rows=[[str(i).zfill(7), ["é","中","alpha","a\x00b"][i%4], "q"*20] for i in range(6000)]
def serialize(rows,line="\n",header=("id","v","x"),bom=False,end=True):
    text=line.join(",".join(r) for r in [header,*rows])
    return ("\ufeff"*bom+text+(line if end else "")).encode()
with tempfile.TemporaryDirectory() as temp:
    a,b=Path(temp)/"a.csv",Path(temp)/"b.csv"
    a.write_bytes(serialize(rows))
    shuffled=rows[:];rng.shuffle(shuffled)
    mixed=[r[:] for r in shuffled[7:]]+[["new","é","other"]]
    for r in mixed[::2]:r[-1]="changed"
    tests={
        "same":serialize(rows),"shuffled":serialize(shuffled),
        "mixed":serialize(mixed),"dense":serialize([[r[0],"edit","another"] for r in rows]),
        "crlf":serialize(shuffled,"\r\n"),"cr":serialize(shuffled,"\r"),
        "bom":serialize(shuffled,bom=True),"no-newline":serialize(shuffled,end=False),
        "duplicate":serialize(rows+[rows[0]]),"blank-key":serialize(rows+[["\u2003","v","x"]]),
        "short":serialize(rows+[["new","v"]]),"wide":serialize(rows+[["new","v","x","z"]]),
        "blank-line":serialize(rows)+b"\n","invalid-utf8":serialize(rows)+b"new,\xff,x\n",
        "reordered-header":serialize([[r[1],r[0],r[2]] for r in shuffled],header=("v","id","x")),
        "quoted":serialize(rows)+b'new,"a,b",x\n',
        "mixed-newline":serialize(shuffled).replace(b"\n",b"\r\n",100),
    }
    for name,raw in tests.items():
        b.write_bytes(raw);got=result(a,b)
        with patch.object(core,"_text_table",None):expected=result(a,b)
        assert got==expected,name
        print(name,"PASS")
    old=csv.field_size_limit(10)
    try:
        b.write_bytes(serialize(rows));got=result(a,b)
        with patch.object(core,"_text_table",None):expected=result(a,b)
        assert got==expected=="INVALID"
        print("field-limit PASS")
    finally:csv.field_size_limit(old)
