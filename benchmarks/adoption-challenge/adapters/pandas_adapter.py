import pandas as pd

def equal(a, b):
    def frame(rows):
        return pd.DataFrame.from_dict(rows, orient="index").sort_index().sort_index(axis=1)
    return frame(a).equals(frame(b))
