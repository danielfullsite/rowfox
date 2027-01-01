"""Cross-check against the earlier read_csv / Decimal pandas adapter."""
import csv
import json
import statistics
import tempfile
import time
from pathlib import Path

import pandas
from lab import real_world as old
from lab.scale import generate
from rowfox.gate import gate


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"candidate.csv"
        with old.SOURCE.open(newline="") as f:
            reader=csv.DictReader(f)
            rows=list(reader)
            fields=reader.fieldnames
        def duel(n_cases,rounds,prep):
            methods={"native":lambda: gate(old.SOURCE,path,old.KEY,old.NUM,engine="native")["status"],
                     "pandas_read_csv":lambda: old.pandas_exact(path)}
            results={k:[] for k in methods}
            for i in range(rounds+1):
                for label,expected in n_cases.items():
                    prep(label)
                    for k in list(methods)[::1 if i%2==0 else -1]:
                        start=time.perf_counter_ns()
                        try:
                            status=methods[k]()
                        except InvalidInput:
                            status="INVALID"
                        ms=(time.perf_counter_ns()-start)/1e6
                        if status!=expected:
                            raise ValueError((k,label,expected,status))
                        if i:
                            results[k].append(round(ms,4))
            return {k:dict(median_ms=statistics.median(v),samples_ms=v) for k,v in results.items()}
        from rowfox.core import InvalidInput
        small=duel(old.CASES,5,lambda label:old.generate(path,rows,fields,label))
        spec=generate(Path(tmp),2000000,None)
        source=old.SOURCE
        try:
            old.SOURCE=Path(tmp)/"source.csv"
            large=duel({"equivalent":"PASS"},3,lambda label:None)
        finally:
            old.SOURCE=source
        print(json.dumps(dict(pandas=pandas.__version__,weather=small,expanded=large,files=spec),indent=2))

if __name__=="__main__":
    main()
