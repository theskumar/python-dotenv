import pytest

from dotenv.variables import Literal, Variable, parse_variables


@pytest.mark.parametrize(
    "value,expected",
    [
        ("", []),
        ("a", [Literal(value="a")]),
        ("${a}", [Variable(name="a", default=None)]),
        ("${a:-b}", [Variable(name="a", default="b")]),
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


def test_literal_equality():
    assert Literal("a") == Literal("a")
    assert Literal("a") != Literal("b")
    assert (Literal("a") == Literal("b")) is False
    assert Literal("a") != "a"
    assert Literal("a").__eq__(object()) is NotImplemented
    assert len({Literal("a"), Literal("a"), Literal("b")}) == 2
