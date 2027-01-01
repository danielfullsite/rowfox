"""Local, read-only suggestions for choosing an explicit comparison policy."""
from .core import Table,InvalidInput,decimal

def inspect_table(table:Table,redact=False):
    columns=[]
    for i,name in enumerate(table.columns,1):
        values=[r[name] for r in table.rows]
        nonempty=[v for v in values if v is not None and v!=""]
        unique=len(set(nonempty))==len(table.rows) and len(nonempty)==len(table.rows)
        numeric=len(nonempty)==len(table.rows)
        if numeric:
            for value in nonempty:
                try:decimal(value)
                except InvalidInput:numeric=False;break
        columns.append({"name":f"column-{i}" if redact else name,"missing_or_empty":len(table.rows)-len(nonempty),"unique_nonempty":unique,"plain_decimal_candidate":numeric})
    return {"schema":"rowfox.inspect.v1","status":"INSPECTED","source_sha256":table.sha256,"rows":len(table.rows),"columns":columns,
            "scope":"Read-only suggestions, not approved criteria. A unique column may be unstable across exports; numeric-looking identifiers should stay literal. No values exposed."}
