import csv,json,random,tempfile
from pathlib import Path
from unittest.mock import patch
from rowfox import core
rng=random.Random(1401)
header=["id","value","text","other"]
n=6000
rows=[dict(zip(header,[f"{i:06d}",str(i%7),["x","a,b","é","a\nb",'quote"here',""][i%6],str(i%13)])) for i in range(n)]
def write(p,data,ext):
    if ext=="csv":
        with p.open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,header,lineterminator="\r\n");w.writeheader();w.writerows(data)
    else:p.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
def report(a,b,portable):
    try:
        if portable:
            with patch.object(core,"_text_table",None):return core.compare_files(a,b,"id",[])
        return core.compare_files(a,b,"id",[])
    except core.InvalidInput:return {"status":"INVALID"}
count=0
with tempfile.TemporaryDirectory() as d:
    for ext in ("csv","json"):
        a,b=[Path(d)/(x+"."+ext) for x in ("a","b")]
        for scenario in ("same","shuffled","dense","mixed","duplicate","added","missing","final-line","changed-prefix"):
            right=[dict(r) for r in rows]
            if scenario!="same":rng.shuffle(right)
            if scenario=="dense":
                for r in right:r["text"]="changed";r["value"]="x"
            if scenario=="mixed":
                right=right[15:]+[dict(zip(header,["new","v","t","o"]))]
                for r in right[::19]:r["text"]="new"
            if scenario=="duplicate":right.append(right[5].copy())
            if scenario=="added":right.append(dict(zip(header,["new","v","t","o"])))
            if scenario=="missing":right=right[15:]
            if scenario=="changed-prefix":right[200]["text"]="changed"
            write(a,rows,ext);write(b,right,ext)
            if ext=="csv" and scenario=="final-line":b.write_bytes(b.read_bytes().rstrip(b"\r\n"))
            assert report(a,b,False)==report(a,b,True),(ext,scenario)
            count+=1
print("large exact reference cases",count)
