"""Exact native text reader parity fixtures with entity ownership and row digits."""
import argparse, json, random, sys
from xml.sax.saxutils import escape
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--package",type=Path)
    a=p.parse_args()
    if a.package:sys.path.insert(0,str(a.package.resolve()))
    from rowfox import _scan
    records=[dict(id=f"item-{i:05d}",name=f'México & <tag> "quote" apostrophe\' {i}',value=str(i)) for i in range(1001)]
    # Keep JSON native inputs plain (the narrow reader deliberately falls back on escapes).
    plain=[dict(id=x["id"],name="México "+str(i),value=x["value"]) for i,x in enumerate(records)]
    changed=[dict(x) for x in plain];changed[100]["name"]="changed";changed[999]["value"]="999.1"
    xml_changed=[dict(x) for x in records];xml_changed[100]["name"]="Changed & <again>";xml_changed[999]["value"]="999.1"
    def j(rows):return json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()
    def x(rows):
        out=[]
        for n,row in enumerate([["id","name","value"]]+[list(r.values()) for r in rows],1):
            cells=[f'<c r="{col}{n}" t="inlineStr"><is><t>{escape(v, {chr(34):"&quot;",chr(39):"&apos;"})}</t></is></c>' for col,v in zip("ABC",row)]
            out.append(f'<row r="{n}">'+ "".join(cells)+"</row>")
        return "".join(out).encode()
    j1,j2=j(plain),j(changed)
    x1,x2=x(records),x(xml_changed)
    jobs=[
        ("json_table",lambda:_scan.text_table(j1,False),True),
        ("xml_table_entities",lambda:_scan.text_table(x1,True),True),
        ("json_pair",lambda:_scan.json_pair(j1,j2),True),
        ("json_changes",lambda:_scan.json_changes(j1,j2,b"id"),True),
        ("xml_changes",lambda:_scan.inline_changes(x1,x2,b"id"),True),
        ("xml_equal",lambda:_scan.inline_changes(x1,x1,b"id"),True),
        ("xml_unknown_entity",lambda:_scan.text_table(x1.replace(b"&amp;",b"&unknown;",1),True),False),
        ("xml_bad_row",lambda:_scan.text_table(x1.replace(b'<row r="1000">',b'<row r="1001">',1),True),False),
        ("xml_bad_utf8",lambda:_scan.text_table(x1.replace("México".encode(),b"\xff",1),True),False),
        ("json_escape",lambda:_scan.text_table(b'[{"id":"a","name":"\\u0061"}]',False),False),
    ]
    results={}
    for name,fn,native in jobs:
        result=fn()
        if native:assert result is not None,name
        else:assert result is None,name
        results[name]=result
    a.output.write_text(json.dumps(results,ensure_ascii=False,sort_keys=True),encoding="utf-8")
    print("Text parity fixtures:",len(results))
if __name__=="__main__":main()
