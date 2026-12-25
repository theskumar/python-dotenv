import pytest

from dotenv.variables import Literal, Variable, parse_variables


@pytest.mark.parametrize(
    "value,expected",
    [
        ("", []),
        ("a", [Literal(value="a")]),
        ("${a}", [Variable(name="a", default=None)]),
        ("${a:-b}", [Variable(name="a", default="b", colon=True)]),
        ("${a-b}", [Variable(name="a", default="b", colon=False)]),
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
    "value,env,expected",
    [
        # no-colon form: default only when the variable is unset
        ("${B-fallback}", {}, "fallback"),
        ("${B-fallback}", {"B": ""}, ""),
        ("${B-fallback}", {"B": "value"}, "value"),
        # colon form: default when the variable is unset or empty
        ("${B:-fallback}", {}, "fallback"),
        ("${B:-fallback}", {"B": ""}, "fallback"),
        ("${B:-fallback}", {"B": "value"}, "value"),
        # no default
        ("${B}", {}, ""),
        ("${B}", {"B": "value"}, "value"),
    ],
)
def test_variable_resolve(value, env, expected):
    atoms = list(parse_variables(value))

    assert "".join(atom.resolve(env) for atom in atoms) == expected
