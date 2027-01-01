"""Reproduce public MarkItDown Excel ingestion issues, then verify simple fixture tables.

This is a fixture-only Markdown extraction, not a general Markdown parser.
No model/API calls. Install exact external dependencies in a disposable env.
"""
import csv,io,json,tempfile,importlib.metadata as md
from decimal import Decimal,InvalidOperation
from pathlib import Path
from reportrift.core import compare,read_table

def write_csv(path, header, rows, numeric):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['fixture_row',*header])
        for i,row in enumerate(rows,1):
            assert len(row)==len(header)
            cells=[]
            for name,cell in zip(header,row):
                value='' if cell is None else str(cell)
                # The tiny public fixture includes exponent spelling. Normalize exactly,
                # without rounding, so a formatting change alone isn't a failure.
                if name in numeric: value=format(Decimal(value),'f')
                cells.append(value)
            w.writerow([str(i),*cells])

def fixture_table(markdown, expected_header):
    rows=[]
    for line in markdown.splitlines():
        text=line.strip()
        if not text.startswith('|'):continue
        if not text.endswith('|'):raise AssertionError('Not a simple pipe row')
        row=[v.strip() for v in text[1:-1].split('|')]
        if len(row)!=len(expected_header):raise AssertionError('Unexpected table shape')
        rows.append(row)
    assert len(rows)>=3 and rows[0]==expected_header and all(x=='---' for x in rows[1])
    return rows[2:]

def run():
    from openpyxl import Workbook,load_workbook
    from markitdown import MarkItDown,StreamInfo
    import pandas as pd
    results=[]
    issues=[
        {'url':'https://github.com/microsoft/markitdown/issues/2532','rows':[['money'],[123456789.123],[0.1]],'numeric':['money'],'faithful':'## Sheet\n| money |\n| --- |\n| 123456789.123 |\n| 0.1 |','equiv':'## Sheet\n| money |\n| --- |\n| 1.23456789123e+08 |\n| 1e-01 |'},
        {'url':'https://github.com/microsoft/markitdown/issues/2498','rows':[['region','status','empty'],['NA','NULL',None]],'numeric':[],'faithful':'## Sheet\n| region | status | empty |\n| --- | --- | --- |\n| NA | NULL |  |','equiv':None},
    ]
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        for issue in issues:
            w=Workbook()
            for row in issue['rows']:w.active.append(row)
            xlsx=root/'source.xlsx';w.save(xlsx)
            with xlsx.open('rb') as f:
                markdown=MarkItDown().convert_stream(f,stream_info=StreamInfo(extension='.xlsx')).markdown
            input_sheet=load_workbook(xlsx,read_only=True,data_only=True)
            vals=list(input_sheet.active.values);input_sheet.close()
            headers=list(vals[0])
            src=root/'source.csv';candidate=root/'candidate.csv'
            write_csv(src,headers,vals[1:],issue['numeric'])
            def verify(md):
                write_csv(candidate,headers,fixture_table(md,headers),issue['numeric'])
                return compare(read_table(src),read_table(candidate),'fixture_row',issue['numeric'])
            actual=verify(markdown);faithful=verify(issue['faithful'])
            equivalent=verify(issue['equiv']) if issue['equiv'] else None
            assert actual['status']=='FAIL' and faithful['status']=='PASS'
            assert equivalent is None or equivalent['status']=='PASS'
            results.append({'issue':issue['url'],'actual_markitdown_markdown':markdown,'actual':actual,'faithful_control':faithful,'equivalent_numeric_spelling_control':equivalent})
    return {'versions':{x:md.version(x) for x in ['markitdown','pandas','openpyxl']},'scope':'Two public issue fixtures, actual installed converter. Ordinal fixture keys and fixture-only table extraction; numeric exponent values normalized exactly. Not a general Markdown conversion benchmark. Faithful controls are hand-authored, not upstream fixes.','cases':results}
if __name__=='__main__':print(json.dumps(run(),indent=2,ensure_ascii=True))
