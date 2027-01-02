"""Run both worker thresholds on exact data, including propagated invalid input."""
import argparse, json, random, time
from pathlib import Path
import sys
def main():
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);p.add_argument("--package",type=Path);a=p.parse_args()
    if a.package:sys.path.insert(0,str(a.package.resolve()))
    from rowfox import _scan
    n=220000
    order=list(range(n));random.Random(1234).shuffle(order)
    extra="v"*80
    def file(composite,indices,changed=False,invalid=False):
        header="store,invoice,amount,note\n" if composite else "id,amount,note\n"
        lines=[]
        for i in indices:
            key=f"s{i//1000:03},i{i:07}" if composite else f"i{i:07}"
            value="NaN" if invalid and i==n-3 else str(i+(1 if changed and i==n-2 else 0))
            lines.append(f"{key},{value},{extra}\n")
        return (header+"".join(lines)).encode()
    results=[]
    for multi in (False,True):
        l=file(multi,order);r=file(multi,range(n),True)
        assert len(l)+len(r)>16*1024*1024 and n>=200000
        def scan(a,b):
            return _scan.run_multi(a,b,44,44,("store","invoice"),("amount",)) if multi else _scan.run(a,b,44,44,"id",("amount",))
        t=time.perf_counter();actual=scan(l,r);elapsed=time.perf_counter()-t
        assert actual==(n,n,n,1,0),actual
        results.append(dict(multi=multi,bytes=len(l)+len(r),rows=n,actual=actual,seconds=elapsed))
        # The left worker must propagate validation failures rather than lose
        # the result or allow invalid values through.
        for invalid_left in (True,False):
            try:
                if invalid_left:scan(file(multi,order,invalid=True),r)
                else:scan(l,file(multi,range(n),invalid=True))
            except ValueError:results.append(dict(multi=multi,invalid_left=invalid_left,invalid=True))
            else:raise AssertionError("invalid worker input accepted")
    a.output.write_text(json.dumps(results,indent=2)+"\n")
    print(json.dumps(results))
if __name__=="__main__":main()
