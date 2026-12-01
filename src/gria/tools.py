import sys
import pandas as pd
from math import ceil
from fractions import Fraction


Dataset = dict[str, pd.DataFrame]


def roundup(x: Fraction, digits: int = 2) -> Fraction:
    k = 10 ** digits
    r = Fraction(ceil(abs(x) * k), k)
    return -r if x < 0 else r


def info(msg: str):
    print(msg, file=sys.stdout)


def warning(msg: str):
    print(f"WARNING: {msg}", file=sys.stderr)


def error(msg: str):
    print(f"ERROR: {msg}", file=sys.stderr)


def identity(value):
    return value


def excel_row(i):
    return i + 2
