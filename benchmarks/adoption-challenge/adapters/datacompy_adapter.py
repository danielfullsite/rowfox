import datacompy
import pandas as pd

def equal(a, b):
    def frame(rows):
        return pd.DataFrame.from_records([dict(row, __key=key) for key, row in rows.items()])
    return datacompy.Compare(
        frame(a), frame(b), join_columns="__key", abs_tol=0, rel_tol=0,
        ignore_spaces=False, ignore_case=False, cast_column_names_lower=False,
    ).matches()
