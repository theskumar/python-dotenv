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
        ("${a:-b-c}", [Variable(name="a", default="b-c")]),
        ("${a-b}", [Variable(name="a", default="b", colon=False)]),
        ("${a-b-c}", [Variable(name="a", default="b-c", colon=False)]),
        ("${a-b:-c}", [Variable(name="a", default="b:-c", colon=False)]),
        ("${a-:-b}", [Variable(name="a", default=":-b", colon=False)]),
        ("${a-}", [Variable(name="a", default="", colon=False)]),
        ("${a.b}", [Variable(name="a.b", default=None)]),
        ("${a:-b\nc}", [Variable(name="a", default="b\nc")]),
        ("${a:+b}", [Literal(value="${a:+b}")]),
        ("${a::-b}", [Literal(value="${a::-b}")]),
        (
            "${a:-b}${c-d}",
            [
                Variable(name="a", default="b"),
                Variable(name="c", default="d", colon=False),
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
        ("${", [Literal(value="${")]),
        ("${a:", [Literal(value="${a:")]),
        ("${a:-", [Literal(value="${a:-")]),
        ("${a:-b", [Literal(value="${a:-b")]),
        ("${a-", [Literal(value="${a-")]),
        ("${a-b", [Literal(value="${a-b")]),
        ("${-b}", [Variable(name="", default="b", colon=False)]),
        ("${a-${b}", [Variable(name="a", default="${b", colon=False)]),
        ("${a${b-c}", [Variable(name="a${b", default="c", colon=False)]),
        (
            "${a:${b-c}d",
            [
                Literal(value="${a:"),
                Variable(name="b", default="c", colon=False),
                Literal(value="d"),
            ],
        ),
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
        "${a-" * 50_000,
        "${" * 50_000 + "-",
        "${a:" * 50_000,
    ],
    ids=[
        "unclosed",
        "colon",
        "unclosed default",
        "unclosed default without colon",
        "hyphen",
        "many colons",
    ],
)
def test_parse_variables_long_value(value):
    start = time.process_time()

    result = list(parse_variables(value))

    # Generous, since this normally takes milliseconds.
    assert time.process_time() - start < 5
    assert result == [Literal(value=value)]


@pytest.mark.parametrize(
    "value,env,expected",
    [
        # The table in POSIX.1-2024, XCU 2.6.2 "Parameter Expansion".
        ("${a:-word}", {"a": "value"}, "value"),
        ("${a:-word}", {"a": ""}, "word"),
        ("${a:-word}", {}, "word"),
        ("${a-word}", {"a": "value"}, "value"),
        ("${a-word}", {"a": ""}, ""),
        ("${a-word}", {}, "word"),
        # The default is used literally.
        ("${a:-$b {c :-d=\\n#'\"é}", {"b": "value"}, "$b {c :-d=\\n#'\"é"),
        ("${a-$b {c :-d=\\n#'\"é}", {"b": "value"}, "$b {c :-d=\\n#'\"é"),
        # Spaces are a value.
        ("${a:-word}", {"a": " "}, " "),
        # A variable without a value is unset.
        ("${a:-word}", {"a": None}, "word"),
        ("${a-word}", {"a": None}, "word"),
        # An omitted word is an empty string.
        ("${a-}", {}, ""),
        ("${a-}", {"a": "value"}, "value"),
        # A hyphen always ends the name.
        ("${a-b}", {"a-b": "value"}, "b"),
        ("${a-b:-c}", {"a-b": "value"}, "b:-c"),
    ],
)
def test_resolve_default(value, env, expected):
    (variable,) = parse_variables(value)

    assert variable.resolve(env) == expected


def test_variable_equality_includes_colon():
    with_colon = Variable(name="a", default="b")
    without_colon = Variable(name="a", default="b", colon=False)

    assert with_colon != without_colon
    assert len({with_colon, without_colon}) == 2
    assert repr(with_colon) != repr(without_colon)
