"""Experimental disk-backed exact CSV reference, not production Rowfox.

Same nonempty header, arbitrary UTF-8 values and up to eight key columns.
No numeric tolerance/redaction. Stable local inputs only. SQLite scratch
page limit is not a total filesystem quota. No changes to input files.
"""
import argparse
import csv
import hashlib
import json
import sqlite3
import shutil
import tempfile
from pathlib import Path


def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


class BoundedLines:
    """Limit physical reads and cumulative logical-record characters."""
    def __init__(self,stream,max_record_chars,max_bytes):
        self.stream=stream;self.record_limit=max_record_chars;self.max_bytes=max_bytes
        self.record_chars=0;self.bytes=0
    def __iter__(self):return self
    def __next__(self):
        remaining=self.record_limit-self.record_chars
        line=self.stream.readline(remaining+1)
        if not line:raise StopIteration
        self.record_chars+=len(line)
        self.bytes+=len(line.encode("utf-8"))
        if self.record_chars>self.record_limit or self.bytes>self.max_bytes:
            raise ValueError("logical CSV record or input read budget exceeded")
        return line
    def reset(self):self.record_chars=0


def report(source,candidate,keys,workdir,max_db_bytes=2**30,max_input_bytes=2**34,
           max_rows=100_000_000,max_record_chars=1024*1024,min_free_bytes=256*1024*1024):
    if not 1<=len(keys)<=8 or len(set(keys))!=len(keys) or any(not k.strip() for k in keys):
        raise ValueError("invalid keys")
    if max_db_bytes<4096 or max_input_bytes<1 or max_rows<1 or max_record_chars<1 or min_free_bytes<0:
        raise ValueError("invalid budgets")
    paths=[Path(source),Path(candidate)]
    if any(not p.is_file() or p.stat().st_size>max_input_bytes for p in paths):
        raise ValueError("input admission exceeded")
    if shutil.disk_usage(workdir).free<min_free_bytes+max_db_bytes:
        raise ValueError("scratch admission budget exceeded")
    pins=[digest(p) for p in paths]
    keycols=["k"+str(i) for i in range(len(keys))]
    pk=",".join(keycols)
    definitions=",".join(k+" TEXT COLLATE BINARY NOT NULL" for k in keycols)
    with tempfile.TemporaryDirectory(prefix="rowfox-reference-",dir=workdir) as tmp:
        con=sqlite3.connect(Path(tmp)/"scratch.sqlite")
        try:
            con.execute("PRAGMA page_size=4096")
            con.execute("PRAGMA journal_mode=OFF")
            con.execute("PRAGMA synchronous=OFF")
            con.execute("PRAGMA temp_store=FILE")
            con.execute("PRAGMA cache_size=-8192")
            limit=max_db_bytes//4096
            actual=con.execute(f"PRAGMA max_page_count={limit}").fetchone()[0]
            if actual>limit:raise ValueError("database page admission exceeded")
            headers=[];counts=[]
            for name,p in zip(("a","b"),paths):
                con.execute(f"CREATE TABLE {name}({definitions},payload TEXT NOT NULL,PRIMARY KEY({pk})) WITHOUT ROWID")
                with p.open(encoding="utf-8-sig",newline="") as f:
                    bounded=BoundedLines(f,max_record_chars,max_input_bytes)
                    rows=csv.reader(bounded,strict=True)
                    header=next(rows,[]);bounded.reset()
                    if not header or len(header)>1000 or len(set(header))!=len(header) or any(not x.strip() for x in header):
                        raise ValueError("invalid header")
                    if any(k not in header for k in keys) or len(header)<=len(keys):
                        raise ValueError("missing key or value columns")
                    if headers and header!=headers[0]:raise ValueError("prototype requires same ordered header")
                    headers.append(header)
                    indices=[header.index(k) for k in keys]
                    count=0
                    sql=f"INSERT INTO {name} VALUES ({','.join('?' for _ in range(len(keys)+1))})"
                    for row in rows:
                        count+=1;bounded.reset()
                        if count%4096==0 and shutil.disk_usage(tmp).free<min_free_bytes:
                            raise ValueError("scratch reserve exhausted")
                        if count>max_rows or len(row)!=len(header):raise ValueError("row budget or width invalid")
                        k=tuple(row[i] for i in indices)
                        if any(not x.strip() for x in k):raise ValueError("blank key")
                        con.execute(sql,(*k,json.dumps(row,ensure_ascii=False,separators=(",",":"))))
                    if not count:raise ValueError("empty dataset")
                    counts.append(count)
                    con.commit()
            # Ordered merge over the disk-backed unique indexes; never use a hash for equality.
            ca=con.execute(f"SELECT {pk},payload FROM a ORDER BY {pk}")
            cb=con.execute(f"SELECT {pk},payload FROM b ORDER BY {pk}")
            x,y=ca.fetchone(),cb.fetchone()
            missing=[];added=[];cells=[];mc=ac=changed=cc=0
            fields=[(i,f) for i,f in enumerate(headers[0]) if f not in keys]
            keylabel=lambda k:k[0] if len(keys)==1 else list(k)
            while x is not None or y is not None:
                if y is None or (x is not None and x[:-1]<y[:-1]):
                    mc+=1
                    if len(missing)<5000:missing.append({"code":"MISSING_ROW","row":keylabel(x[:-1])})
                    x=ca.fetchone();continue
                if x is None or y[:-1]<x[:-1]:
                    ac+=1
                    if len(added)<5000:added.append({"code":"ADDED_ROW","row":keylabel(y[:-1])})
                    y=cb.fetchone();continue
                if x[-1]!=y[-1]:
                    left,right=json.loads(x[-1]),json.loads(y[-1])
                    different=False
                    for i,f in fields:
                        if left[i]!=right[i]:
                            different=True;cc+=1
                            if len(cells)<5000:cells.append({"code":"CHANGED_CELL","row":keylabel(x[:-1]),"field":f,"expected":left[i],"actual":right[i]})
                    changed+=different
                x,y=ca.fetchone(),cb.fetchone()
            if pins!=[digest(p) for p in paths]:raise ValueError("input changed during audit")
            total=mc+ac+cc
            findings=(missing+added+cells)[:5000]
            result={"schema":"reportrift.compare.v1","status":"FAIL" if total else "PASS",
                    "source_sha256":pins[0],"candidate_sha256":pins[1],"source_rows":counts[0],
                    "candidate_rows":counts[1],"matched_rows":counts[0]-mc,"missing_rows":mc,
                    "added_rows":ac,"changed_rows":changed,"findings":findings,"totals":[],"tolerance":"0",
                    "scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."}
            if len(keys)>1:result["key_columns"]=keys
            if total>len(findings):result.update(findings_total=total,findings_truncated=True)
            return result
        finally:con.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("--key",action="append",required=True);p.add_argument("--workdir",type=Path,required=True)
    p.add_argument("--max-db-bytes",type=int,default=2**30)
    p.add_argument("--max-input-bytes",type=int,default=2**34)
    p.add_argument("--max-rows",type=int,default=100_000_000)
    p.add_argument("--max-record-chars",type=int,default=1024*1024)
    p.add_argument("--min-free-bytes",type=int,default=256*1024*1024)
    a=p.parse_args()
    try:r=report(a.source,a.candidate,a.key,a.workdir,a.max_db_bytes,a.max_input_bytes,a.max_rows,a.max_record_chars,a.min_free_bytes)
    except (ValueError,OSError,UnicodeError,csv.Error,sqlite3.Error) as exc:
        print(json.dumps({"status":"INVALID","reason":str(exc)}));raise SystemExit(2)
    print(json.dumps(r,ensure_ascii=False))
    raise SystemExit(r["status"]!="PASS")

if __name__=="__main__":main()
