"""Run actual MarkItDown issue fixtures through the native Markdown verifier.

No CSV extraction step. The fixture lacks a unique key, so order-sensitive
comparison is explicit; blank cells are explicitly equivalent to empty text.
"""
import json,importlib.metadata as md,tempfile,subprocess,sys
from pathlib import Path
from reportrift import __version__

def run():
    from openpyxl import Workbook
    from markitdown import MarkItDown,StreamInfo
    cases=[
        ("https://github.com/microsoft/markitdown/issues/2532",[["money"],[123456789.123],[0.1]],["--numeric","money"],"## Sheet\n| money |\n| --- |\n| 123456789.123 |\n| 0.1 |","## Sheet\n| money |\n| --- |\n| 1.23456789123e+08 |\n| 1e-01 |"),
        ("https://github.com/microsoft/markitdown/issues/2498",[["region","status","empty"],["NA","NULL",None]],["--blank-as-empty"],"## Sheet\n| region | status | empty |\n| --- | --- | --- |\n| NA | NULL |  |",None),
    ]
    observations=[]
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)
        for issue,rows,flags,faithful,equiv in cases:
            workbook=Workbook()
            for row in rows:workbook.active.append(row)
            src=p/"source.xlsx";workbook.save(src)
            dest=p/"result.md"
            with src.open("rb") as f:md_result=MarkItDown().convert_stream(f,stream_info=StreamInfo(extension=".xlsx")).markdown
            def check(markdown):
                dest.write_text(markdown,encoding="utf8")
                command=[sys.executable,"-m","reportrift","verify-markdown",str(src),str(dest),"--ordered",*flags,"--json"]
                proc=subprocess.run(command,check=False,capture_output=True,text=True)
                result=json.loads(proc.stdout)
                return {"exit_code":proc.returncode,"status":result["status"],"findings":result.get("comparison",{}).get("findings",[]),"candidate_sha256":result.get("candidate_sha256")}
            actual=check(md_result);fixed=check(faithful);same=check(equiv) if equiv else None
            assert actual["exit_code"]==1 and fixed["exit_code"]==0
            assert same is None or same["exit_code"]==0
            observations.append({"issue":issue,"converter_output":md_result,"actual":actual,"faithful":fixed,"equivalent_spelling":same})
    return {"engine":__version__,"dependencies":{x:md.version(x) for x in ["markitdown","pandas","openpyxl"]},"scope":"Exact public workbooks; real converter output; native ReportRift CLI with explicit ordered and blank policy. Faithful output controls are authored, not upstream fixes.", "cases":observations}
if __name__=="__main__":print(json.dumps(run(),indent=2))
