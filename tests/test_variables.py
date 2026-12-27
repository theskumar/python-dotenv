import time

import pytest

from dotenv.variables import Literal, Variable, parse_variables


@pytest.mark.parametrize(
    "value,expected",
    [
        ("", []),
        ("a", [Literal(value="a")]),
        ("${a}", [Variable(name="a", default=None)]),
        ("${a:-b}", [Variable(name="a", default="b")]),
        (r"\${a}", [Literal(value="${a}")]),
        (
            r"x\${a}y${b}",
            [
                Literal(value="x"),
                Literal(value="${a}"),
                Literal(value="y"),
                Variable(name="b", default=None),
            ],
        ),
        (
            "${a}${b}",
            [
                Variable(name="a", default=None),
                Variable(name="b", default=None),
            ],
        ),
        (
            "a${b}c${d}e",
            [
                Literal(value="a"),
                Variable(name="b", default=None),
                Literal(value="c"),
                Variable(name="d", default=None),
                Literal(value="e"),
            ],
        ),
        ("${}", [Variable(name="", default=None)]),
        ("${a:-}", [Variable(name="a", default="")]),
        ("${a:-b:-${c}", [Variable(name="a", default="b:-${c")]),
        ("${a${b}", [Variable(name="a${b", default=None)]),
        ("${a", [Literal(value="${a")]),
        ("${a:-b", [Literal(value="${a:-b")]),
        ("${a:b}", [Literal(value="${a:b}")]),
        (
            "${a:${b}c",
            [
                Literal(value="${a:"),
                Variable(name="b", default=None),
                Literal(value="c"),
            ],
        ),
    ],
)
def test_parse_variables(value, expected):
    result = parse_variables(value)

    assert list(result) == expected


@pytest.mark.parametrize(
    "value",
    [
        "${" * 50_000,
        "${" * 50_000 + ":}",
        "${a:-" * 50_000,
        "${a:" * 50_000,
    ],
    ids=["unclosed", "colon", "unclosed default", "many colons"],
)
def test_parse_variables_long_value(value):
    start = time.process_time()

    result = list(parse_variables(value))

    # Generous, since this normally takes milliseconds.
    assert time.process_time() - start < 5
    assert result == [Literal(value=value)]
