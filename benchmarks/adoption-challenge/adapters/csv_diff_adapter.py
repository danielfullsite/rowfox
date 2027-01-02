from csv_diff import compare

def equal(a, b):
    return not any(compare(a, b).values())
