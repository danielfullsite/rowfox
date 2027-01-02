from pathlib import Path
import tempfile,json
from unittest.mock import patch
import pyarrow as pa
from file_workload import prepare,verify_files,check,readers
from direct_arrow_v2 import InvalidInput

def write(path,table):
    with pa.OSFile(str(path),"wb") as sink,pa.ipc.new_file(sink,table.schema) as w:w.write_table(table)

def rejected(a,b,scratch):
    try:verify_files(a,b,scratch,8)
    except InvalidInput as e:
        assert not list(scratch.iterdir())
        return str(e)
    raise AssertionError("Invalid file returned a report")

with tempfile.TemporaryDirectory() as d:
    root=Path(d);scratch=root/"scratch";scratch.mkdir()
    a,b,_=prepare(1000,root)
    r,m=verify_files(a,b,scratch,8);assert check(1000,r)["oracle"]=="PASS";assert m["peak_rss_bytes"]>0
    broken=root/"truncated.arrow";broken.write_bytes(b.read_bytes()[:-40])
    failures={"truncated":rejected(a,broken,scratch)}
    with readers(a,b) as rd:t=rd[1].read_all()
    duplicate=root/"duplicate.arrow";write(duplicate,pa.concat_tables([t,t.slice(0,1)]))
    failures["duplicate_key"]=rejected(a,duplicate,scratch)
    wrong=root/"type.arrow";write(wrong,t.set_column(t.schema.get_field_index("id"),"id",pa.array(t["id"].to_pylist(),type=pa.int32())))
    failures["type_mismatch"]=rejected(a,wrong,scratch)
    with patch("direct_arrow_v2.MAX_PARTITION_ROWS",1):failures["partition_budget"]=rejected(a,b,scratch)
    assert not list(scratch.iterdir())
    print(json.dumps({"oracle":"PASS","peak_rss_bytes":m["peak_rss_bytes"],"controlled_rejections":failures}))
