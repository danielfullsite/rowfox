from rowfox import core
import json,random,tempfile
from pathlib import Path
from unittest.mock import patch
rng=random.Random(819)
rows=[{"id":f"{i:08}","name":["é","中","{x}","[x],:","", "plain"][i%6],"v":"p"*25,"amount":str(i%7)} for i in range(6000)]
def encode(rows,**kw):return json.dumps(rows,ensure_ascii=False,separators=(",",":"),**kw).encode()
def result(a,b):
    try:return core.compare_files(a,b,"id",[])
    except core.InvalidInput:return "INVALID"
with tempfile.TemporaryDirectory() as d:
    a,b=Path(d)/"a.json",Path(d)/"b.json"
    shuffled=rows[:];rng.shuffle(shuffled);mixed=[r.copy() for r in shuffled[7:]]+[{"id":"new","name":"é","v":"x","amount":"3"}]
    for r in mixed[::3]:r["v"]="edited"
    tests={
        "same":encode(rows),"shuffled":encode(shuffled),"mixed":encode(mixed),
        "dense":encode([{**r,"v":"dense","amount":"changed"} for r in shuffled]),
        "duplicate":encode(rows+[rows[0]]),"blank-key":encode(rows+[{"id":"\u2003","name":"x","v":"y","amount":"0"}]),
        "changed-schema":encode([{**r,"extra":"x"} for r in shuffled]),
        "reordered-fields":encode([dict(reversed(list(r.items()))) for r in shuffled]),
        "missing-field":encode(rows[:-1]+[{"id":"new","name":"x","v":"y"}]),
        "escaped-value":encode(rows[:-1]+{"id":"new","name":"\"\\\n","v":"y","amount":"3"}.items()) if False else encode(rows[:-1]+[{"id":"new","name":"\"\\\n","v":"y","amount":"3"}]),
        "number":encode(rows[:-1]+[{"id":"new","name":"x","v":"y","amount":2}]),
        "pretty":json.dumps(shuffled,indent=1,ensure_ascii=False).encode(),
        "trailing-garbage":encode(rows)+b"x",
        "trailing-comma":encode(rows)[:-1]+b",]",
        "duplicate-field":encode(rows).replace(b'"amount":"0"',b'"amount":"0","amount":"0"',1),
        "invalid-utf8":encode(rows).replace("é".encode(),b"\xff",1),
        "truncated":encode(rows)[:-1],"bom":b"\xef\xbb\xbf"+encode(rows),
    }
    for name,data in tests.items():
        a.write_bytes(encode(rows));b.write_bytes(data)
        got=result(a,b)
        with patch.object(core,"_text_table",None):want=result(a,b)
        assert got==want,name
        print(name,"PASS",flush=True)
    a.write_bytes(encode(shuffled));b.write_bytes(encode(mixed))
    got=result(a,b)
    with patch.object(core,"_text_table",None):want=result(a,b)
    assert got==want
    print("both shuffled PASS")
