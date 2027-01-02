from deepdiff import DeepDiff

def equal(a, b):
    return not DeepDiff(a, b, ignore_private_variables=False, threshold_to_diff_deeper=0)
