"""Deterministic differential tests for ordered, reordered and malformed CSV pairs."""
import argparse, json, random, sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);p.add_argument("--package",type=Path);a=p.parse_args()
    if a.package:sys.path.insert(0,str(a.package.resolve()))
    from rowfox import _scan
    rng=random.Random(20270102)
    results=[]
    for trial in range(600):
        multi=bool(trial%2);n=rng.randint(9,196)
        base=[(f"s{i//7:03}",f"i{i:06}",str(i)+".00",f"note{i%17}") if multi else (f"i{i:06}",str(i)+".00",f"note{i%17}") for i in range(n)]
        l=list(base);r=list(base);mode=(trial//2)%12
        if mode==1:r.reverse()
        if mode==2:rng.shuffle(l)
        if mode==3:rng.shuffle(r)
        if mode==4:rng.shuffle(l);rng.shuffle(r)
        if mode==5:r=r[1:];r.append(r[-1][:-1]+("changed",))
        if mode==6:l.append(l[0])
        if mode==7:r.append(r[0])
        if mode==8:r=r[:-1]
        if mode==9:l=l[:-1]
        if mode==10:r[0]=r[0][:-2]+("NaN",r[0][-1])
        if mode==11:r[0]=r[0][:-1]+("México",)
        if mode<5:
            j=rng.randrange(len(r));r[j]=r[j][:-1]+("changed",)
        sep="\t" if trial%7==0 else ","
        nl="\r\n" if trial%11==0 else "\n"
        cols=("store","invoice","amount","note") if multi else ("id","amount","note")
        def encode(rows):
            text=nl.join([sep.join(cols)]+[sep.join(x) for x in rows])+nl
            if trial%13==0:text="\ufeff"+text
            return text.encode()
        try:
            if multi:z=_scan.run_multi(encode(l),encode(r),ord(sep),ord(sep),("store","invoice"),("amount",))
            else:z=_scan.run(encode(l),encode(r),ord(sep),ord(sep),"id",("amount",))
            results.append(["return",z])
        except (ValueError,MemoryError) as e:
            results.append(["error",type(e).__name__])
    a.output.write_text(json.dumps(results,separators=(",",":")),encoding="utf-8")
    print("Native CSV differential cases:",len(results))
if __name__=="__main__":main()
