import polars as pl

def equal(a, b):
    def frame(rows):
        return pl.DataFrame([dict(row, __key=key) for key, row in rows.items()]).sort("__key")
    left, right = frame(a), frame(b)
    return left.select(sorted(left.columns)).equals(right.select(sorted(right.columns)))
