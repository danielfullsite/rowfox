"""Large file stress checks. Only the final status and counters leave the temp directory."""
import json
import tempfile
from pathlib import Path
from lab.scale import generate
from rowfox.gate import gate,InvalidInput


def run(n=2000000):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        spec=generate(d,n,None)
        a,b=d/"source.csv",d/"candidate.csv"
        raw=a.read_bytes()
        offset=raw.rfind(b"\n",0,-1)+1
        last=raw[offset:].split(b",")
        def replace(index,value):
            parts=last.copy()
            parts[index]=value
            return b",".join(parts)
        cases=[
            ("equivalent",None,"PASS",0,0,0),
            ("missing_last",b"","FAIL",1,0,0),
            ("change_last",replace(1,b"9007199254740993"),"FAIL",0,0,1),
            ("extra",raw[offset:]+replace(0,b"z"),"FAIL",0,1,0),
            ("duplicate",raw[offset:]*2,"INVALID",0,0,0),
            ("invalid_added_decimal",raw[offset:]+b"z,NaN,1,1,1,x\n","INVALID",0,0,0),
            ("extra_cell_last",b"z,0,0,0,0,x,extra\n","INVALID",0,0,0)]
        for name,tail,expected,missing,added,changed in cases:
            if tail is not None:
                with b.open("wb") as stream:
                    stream.write(memoryview(raw)[:offset])
                    stream.write(tail)
            try:
                r=gate(a,b,spec["key"],spec["numeric"],engine="native")
                status=r["status"]
                if (r["missing_rows"],r["added_rows"],r["changed_rows"])!=(missing,added,changed):
                    raise ValueError(name)
            except InvalidInput:
                status="INVALID"
            if status!=expected:
                raise RuntimeError((name,status))
            yield dict(source_rows=n,case=name,expected=expected,actual=status)

if __name__=="__main__":
    print(json.dumps(list(run()),indent=2))
