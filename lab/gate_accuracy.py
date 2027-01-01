"""Check exact status separately from speed. Requires pandas and Linux."""
import json
import pandas
from lab.competitive import suite, safe, pandas_exact, rowfox
from rowfox.gate import gate


def main():
    results=[]
    for label,expected,*args in suite():
        outcomes={}
        for mode in ("auto","python"):
            def call(*inputs):
                return gate(*inputs,engine=mode)["status"]
            outcomes[mode]=safe(call,*args)[0]
        outcomes["detail"]=safe(rowfox,*args)[0]
        outcomes["pandas"]=safe(pandas_exact,*args)[0]
        if expected!="INVALID" and gate(*args)["engine"]!="native":
            raise RuntimeError("Build the optional extension before running this benchmark")
        results.append(dict(case=label,expected=expected,observed=outcomes))
    print(json.dumps(dict(pandas=pandas.__version__,cases=results),indent=2))
    if len(results)!=32 or any(set(r["observed"].values())!={r["expected"]} for r in results):
        raise SystemExit("Check differences before releasing.")

if __name__=="__main__":
    main()
