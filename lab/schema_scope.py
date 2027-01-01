"""Schema-only validators on the same NOAA cases, contrasted with paired source fidelity.

These tools have different goals. This is not an accuracy leaderboard.
"""
import csv,json,tempfile,importlib.metadata as md
from pathlib import Path
from lab.real_world import SOURCE,NUM,KEY,CASES,generate
from rowfox.core import read_table,compare,InvalidInput

def run():
    import pandas as pd
    import pandera.pandas as pa
    from frictionless import Resource,Schema
    fields=[{'name':KEY,'type':'string','constraints':{'required':True,'unique':True}}]
    fields.extend({'name':x,'type':'number','constraints':{'required':True}} for x in NUM)
    fields.append({'name':'weather','type':'string','constraints':{'required':True,'enum':['drizzle','rain','sun','snow','fog']}})
    pandera_schema=pa.DataFrameSchema({KEY:pa.Column(str,checks=pa.Check.str_length(min_value=1),unique=True),
        **{f:pa.Column(str,checks=pa.Check.str_matches(r'^[+-]?[0-9]+(?:\.[0-9]+)?$')) for f in NUM},
        'weather':pa.Column(str,checks=pa.Check.isin(['drizzle','rain','sun','snow','fog']))},strict=True,unique_column_names=True)
    selected=['identical','row_reorder','equal_total_transfer','wrong_category','drop_zero_precipitation','duplicate_identical_key','invalid_decimal','extra_cell','duplicate_header']
    records=[]
    with SOURCE.open(newline='',encoding='utf8') as f:
        reader=csv.DictReader(f);rows=list(reader);cols=reader.fieldnames
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for case in selected:
            p=root/f'{case}.csv';generate(p,rows,cols,case)
            try:
                rw=compare(read_table(SOURCE),read_table(p),KEY,NUM)['status']
            except InvalidInput:rw='INVALID'
            try:
                pandera_schema.validate(pd.read_csv(p,dtype=str,keep_default_na=False),lazy=True);ps='SCHEMA_VALID'
            except Exception as e:
                ps='SCHEMA_INVALID'
            try:
                resource=Resource(p.name,basepath=str(root),schema=Schema.from_descriptor({'fields':fields}))
                report=resource.validate()
                fs='SCHEMA_VALID' if report.valid else 'SCHEMA_INVALID'
            except Exception as e:
                fs='TOOL_ERROR:'+type(e).__name__
            records.append({'case':case,'source_fidelity':rw,'pandera_schema':ps,'frictionless_schema':fs})
    return {'versions':{k:md.version(k) for k in ('pandas','pandera','frictionless')},'scope':'Schema and paired-source policies are different. Valid schema can contain incorrect values for a specific prior source; no ranking or alleged validator bug.', 'cases':records}
if __name__=='__main__':print(json.dumps(run(),indent=2))
