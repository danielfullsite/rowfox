"""Explicit experimental full-report CSV comparison using pinned local files."""
from __future__ import annotations
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from .core import InvalidInput, key_columns, _report

_OUTPUT_LIMIT=128*1024**2
_HEX=re.compile(r"[0-9a-f]{64}\Z")

def _identity(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)

def _open_regular(path, stack):
    # No waiting on a FIFO or device, and no final-component symlink.
    original=os.lstat(path)
    if not stat.S_ISREG(original.st_mode):raise InvalidInput("Scale inputs must be regular files.")
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW|os.O_CLOEXEC)
    stack.callback(os.close,fd)
    st=os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or _identity(st)!=_identity(original):
        raise InvalidInput("Scale inputs must be regular files.")
    return fd,_identity(st)

def _report_from_worker(raw, keys, code):
    def count(k):
        n=raw.get(k)
        if type(n) is not int or n<0:raise InvalidInput("Invalid scale worker result.")
        return n
    if not isinstance(raw,dict) or code not in (0,1):raise InvalidInput("Scale comparison did not complete.")
    a,b,m,missing,added,changed,total=map(count,("source_rows","candidate_rows","matched_rows","missing_rows","added_rows","changed_rows","findings_total"))
    findings=raw.get("findings")
    if (not 0<a<=100_000_000 or not 0<b<=100_000_000 or m+missing!=a or m+added!=b or changed>m or
        total<missing+added+changed or (total==0)!=(code==0) or raw.get("status")!=("PASS" if code==0 else "FAIL") or
        not isinstance(findings,list) or len(findings)!=min(total,5000)):
        raise InvalidInput("Invalid scale worker result.")
    hashes=[raw.get(k) for k in ("source_sha256","candidate_sha256")]
    if any(not isinstance(x,str) or not _HEX.fullmatch(x) for x in hashes):
        raise InvalidInput("Invalid scale worker hashes.")
    for f in findings:
        if not isinstance(f,dict) or f.get("code") not in ("MISSING_ROW","ADDED_ROW","CHANGED_CELL"):
            raise InvalidInput("Invalid scale worker finding.")
        row=f.get("row")
        if len(keys)==1:
            if not isinstance(row,str) or not row.strip():raise InvalidInput("Invalid scale worker key.")
        elif not isinstance(row,list) or len(row)!=len(keys) or any(not isinstance(v,str) or not v.strip() for v in row):
            raise InvalidInput("Invalid scale worker key.")
        expected={"code","row"} | ({"field","expected","actual"} if f["code"]=="CHANGED_CELL" else set())
        if set(f)!=expected or any(not isinstance(f[k],str) for k in expected-{"row"}):
            raise InvalidInput("Invalid scale worker finding.")
    return _report(*hashes,a,b,[],[],changed,findings,total,[],"0",keys,False,missing_count=missing,added_count=added)

def compare_scaled(source,candidate,key,numeric=(),tolerance="0",redact=False,
                   source_sheet=None,candidate_sheet=None,*,scratch):
    """Experimental explicit path; never silently reduces validation scope."""
    keys=key_columns(key)
    source,candidate=Path(source),Path(candidate)
    if (numeric or tolerance!="0" or redact or source_sheet is not None or candidate_sheet is not None
            or source.suffix.lower()!=".csv" or candidate.suffix.lower()!=".csv"):
        raise InvalidInput("Scale supports exact CSV text only; use ordinary compare for other capabilities.")
    spec=importlib.util.find_spec("rowfox._scale") if sys.platform=="linux" and sys.version_info>=(3,11) else None
    package=Path(__file__).resolve().parent
    if spec is None or spec.origin is None or Path(spec.origin).resolve().parent!=package:
        raise InvalidInput("Optional Linux/Python 3.11+ scale worker is not installed.")
    scratch=Path(scratch).resolve(strict=True)
    if not scratch.is_dir():raise InvalidInput("Scale scratch must be an existing directory.")
    with contextlib.ExitStack() as stack:
        a,ai=_open_regular(source,stack);b,bi=_open_regular(candidate,stack)
        root=stack.enter_context(tempfile.TemporaryDirectory(prefix="rowfox-scale-",dir=scratch))
        out=stack.enter_context(tempfile.TemporaryFile(dir=root))
        # The file descriptors identify the same inode in every worker pass.
        # Launch the installed package only, not a user-supplied executable.
        try:
            subprocess_cmd=[sys.executable,"-I",str(package/"_scale_worker.py"),str(Path(spec.origin).resolve()),f"/proc/self/fd/{a}",f"/proc/self/fd/{b}",root,*keys]
            p=subprocess.run(subprocess_cmd,pass_fds=(a,b),stdout=out,stderr=subprocess.DEVNULL,timeout=1800,check=False)
        except subprocess.TimeoutExpired as exc:
            raise InvalidInput("Scale comparison timed out.") from exc
        if (p.returncode not in (0,1) or _identity(os.fstat(a))!=ai or _identity(os.fstat(b))!=bi
                or _identity(os.lstat(source))!=ai or _identity(os.lstat(candidate))!=bi):
            raise InvalidInput("Scale comparison did not complete or input changed.")
        if out.tell()>_OUTPUT_LIMIT:raise InvalidInput("Scale report exceeds output budget.")
        out.seek(0)
        try:raw=json.load(out)
        except (ValueError,UnicodeError) as exc:raise InvalidInput("Invalid scale worker result.") from exc
        return _report_from_worker(raw,keys,p.returncode)
