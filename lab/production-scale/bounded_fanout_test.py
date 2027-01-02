"""Exercise bounded spill fanout without touching host resource limits."""
import hashlib
import json
import resource
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def limit():
    soft,hard=resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard!=resource.RLIM_INFINITY and hard<64:
        raise ValueError("Cannot test 64 descriptors")
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,hard))


def main():
    cases=[]
    with tempfile.TemporaryDirectory(prefix="rowfox-fanout-") as tmp:
        root=Path(tmp);spill=root/"spill";spill.mkdir();a=root/"a.csv";b=root/"b.csv"
        # Keys land in one bucket in the 2048 build; cross many buffer boundaries.
        rows=[f"{i*2048:09d},value-{i},MX\n" for i in range(1,2001)]
        long=f"{1:09d},"+"Q"*20000+",MX\n"  # larger than the 16 KiB buffer
        rows.insert(500,long)
        header="id,amount,region\n"
        a.write_text(header+"".join(rows),encoding="ascii")
        valid=list(reversed(rows))
        changed=valid.copy();changed[0]=changed[0].replace("value-2000","changed")
        for name,right,expected,counts in [
            ("ordered_vs_reverse_multi_flush",valid,0,(0,0,0)),
            ("changed_after_flush",changed,1,(0,0,1)),
            ("missing_and_added",valid[1:]+["999999999,other,MX\n"],1,(1,1,0)),
            ("duplicate_overflow_row",valid+[long],2,None),
            ("long_line_changed", [r.replace("Q"*20000,"Z"*20000) if r==long else r for r in valid],1,(0,0,1)),
        ]:
            b.write_text(header+"".join(right),encoding="ascii")
            hashes=[sha(a),sha(b)]
            p=subprocess.run([str(ROOT/"native_partition_2048"),str(a),str(b),str(spill)],
                             capture_output=True,text=True,timeout=30,preexec_fn=limit)
            result=json.loads(p.stdout)
            assert p.returncode==expected and not list(spill.iterdir()) and [sha(a),sha(b)]==hashes,(name,p.stderr,result)
            if counts is not None:
                assert tuple(result[k] for k in ("missing_rows","added_rows","changed_rows"))==counts
                assert [result["source_sha256"],result["candidate_sha256"]]==hashes
                assert result["source_rows"]==len(rows) and result["candidate_rows"]==len(right)
            else:
                assert result["status"]=="INVALID"
            cases.append({"case":name,"expected_exit":expected,"observed_exit":p.returncode,
                          "soft_fd_limit":64,"result":result,"scratch_clean":True,"inputs_unchanged":True})
    print(json.dumps(cases,indent=2))


if __name__=="__main__":
    main()
