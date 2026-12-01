
import sys
from fractions import Fraction

import pytest

from gria.tools import (
    error,
    identity,
    info,
    roundup,
    warning,
)


@pytest.mark.parametrize(
    ("value", "digits", "expected"),
    [
        (Fraction(123, 100), 2, Fraction(123, 100)),
        (Fraction(1231, 1000), 2, Fraction(124, 100)),
        (Fraction(1, 3), 2, Fraction(34, 100)),
        (Fraction(1, 3), 3, Fraction(334, 1000)),
        (Fraction(1, 10), 0, Fraction(1)),
        (Fraction(0), 2, Fraction(0)),
        (Fraction(-1231, 1000), 2, Fraction(-124, 100)),
        (Fraction(-1, 3), 2, Fraction(-34, 100)),
        (Fraction(-1, 3), 3, Fraction(-334, 1000)),
        (Fraction(-1, 10), 0, Fraction(-1)),
    ],
)
def test_roundup(value, digits, expected):
    assert roundup(value, digits) == expected


def test_roundup_default_digits():
    assert roundup(Fraction(1231, 1000)) == Fraction(124, 100)


@pytest.mark.parametrize(
    "message",
    [
        "Hello",
        "",
        "Information message",
    ],
)
def test_info(message, capsys):
    info(message)

    captured = capsys.readouterr()

    assert captured.out == f"{message}\n"
    assert captured.err == ""


@pytest.mark.parametrize(
    "message",
    [
        "Something went wrong",
        "",
        "Warning message",
    ],
)
def test_warning(message, capsys):
    warning(message)

    captured = capsys.readouterr()

    assert captured.out == ""
    assert captured.err == f"WARNING: {message}\n"


@pytest.mark.parametrize(
    "message",
    [
        "Something failed",
        "",
        "Error message",
    ],
)
def test_error(message, capsys):
    error(message)

    captured = capsys.readouterr()

    assert captured.out == ""
    assert captured.err == f"ERROR: {message}\n"


@pytest.mark.parametrize(
    "value",
    [
        None,
        0,
        1,
        -1,
        1.5,
        "test",
        [1, 2, 3],
        {"key": "value"},
        (1, 2),
    ],
)
def test_identity(value):
    assert identity(value) is value
