import pytest

from dotenv.variables import Literal, Variable, parse_variables


@pytest.mark.parametrize(
    "value,expected",
    [
        ("", []),
        ("a", [Literal(value="a")]),
        ("${a}", [Variable(name="a", default=None)]),
        ("${a:-b}", [Variable(name="a", default="b")]),
        ("${a-b}", [Variable(name="a", default="b")]),
        ("${a-b-c}", [Variable(name="a", default="b-c")]),
        ("${a-}", [Variable(name="a", default="")]),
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
    ],
)
def test_parse_variables(value, expected):
    result = parse_variables(value)

    assert list(result) == expected


@pytest.mark.parametrize(
    "env,expected",
    [
        ({}, "fallback"),
        ({"a": "value"}, "value"),
        # POSIX no-colon form: set-but-empty keeps the empty value.
        ({"a": ""}, ""),
    ],
)
def test_no_colon_default_resolve(env, expected):
    (variable,) = parse_variables("${a-fallback}")
    assert variable.resolve(env) == expected
