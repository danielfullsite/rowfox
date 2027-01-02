"""Exercise bounded hash-index fallback using this host's C++ std::hash.

Linux/GCC probe: generate 128 distinct keys whose hash has the same low 8
bits (the rank index allocates 256 slots for 128 source rows). No assumptions
about hash stability across machines. Compare all public reports with the
portable engine, including duplicate and changed-membership cases.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile
from unittest.mock import patch

import rowfox
from rowfox import core
from .native_ab import native

CPP = r'''
#include <functional>
#include <iostream>
#include <string>
#include <string_view>
int main() {
    unsigned found=0;
    for (unsigned i=0; found<128 && i<2000000; ++i) {
        std::string s="collision-probe-"+std::to_string(i);
        if ((std::hash<std::string_view>{}(s)&255)==0) {
            std::cout<<s<<"\n";
            ++found;
        }
    }
    return found==128 ? 0 : 1;
}
'''


def run(extension, compiler):
    module, fingerprint = native("collision_probe", extension)
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        source=d/"keys.cpp"
        source.write_text(CPP, encoding="utf8")
        subprocess.run([compiler,"-std=c++17","-O2",str(source),"-o",str(d/"keys")],
                       check=True)
        keys=subprocess.check_output([str(d/"keys")], text=True).splitlines()
        if len(keys)!=128 or len(set(keys))!=128:
            raise AssertionError("Expected 128 unique colliding keys")
        rows=[{"id":k,"a":"before","b":str(i),"c":"same"} for i,k in enumerate(keys)]
        changed=[dict(r,a="edited",b=r["b"]+"x") for r in rows]
        random.Random(77).shuffle(changed)
        variants={"shuffled":changed,
                  "membership":changed[:-1]+[dict(changed[-1],id="new-key")],
                  "duplicate":changed[:-1]+[dict(changed[0])]}
        a,b=d/"source.json",d/"candidate.json"
        a.write_text(json.dumps(rows),encoding="utf8")
        results={}
        def report():
            try:
                return core.compare_files(a,b,"id",[])
            except core.InvalidInput as e:
                return {"invalid":str(e)}
        for name,variant in variants.items():
            b.write_text(json.dumps(variant),encoding="utf8")
            with patch.object(core,"_text_table",None):
                expected=report()
            with patch.object(rowfox,"_scan",module), patch.object(core,"_text_table",module.text_table):
                actual=report()
                native_delta=module.json_report_changes(a.read_bytes(),b.read_bytes(),b"id")
            if actual!=expected or (native_delta is None)!=(name=="duplicate"):
                raise AssertionError((name,"report or native acceptance mismatch"))
            results[name]={"native_accepted":native_delta is not None,
                           "report_sha256":hashlib.sha256(json.dumps(actual,sort_keys=True).encode()).hexdigest()}
        return {"native_sha256":fingerprint,"source_rows":len(keys),"same_bucket":0,
                "bucket_mask":255,"key_sha256":hashlib.sha256("\n".join(keys).encode()).hexdigest(),
                "compiler":subprocess.check_output([compiler,"--version"],text=True).splitlines()[0],
                "cases":results}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", required=True)
    p.add_argument("--compiler",default="g++")
    args=p.parse_args()
    print(json.dumps(run(args.candidate,args.compiler),indent=2))
