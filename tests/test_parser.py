import io
import time

import pytest

from dotenv.parser import Binding, Original, parse_stream


@pytest.mark.parametrize(
    "test_input,expected",
    [
        ("", []),
        (
            "a=b",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "'a'=b",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="'a'=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "[=b",
            [
                Binding(
                    key="[",
                    value="b",
                    original=Original(string="[=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            " a = b ",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string=" a = b ", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export a=b",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="export a=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            " export 'a'=b",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string=" export 'a'=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "# a=b",
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="# a=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b#c",
            [
                Binding(
                    key="a",
                    value="b#c",
                    original=Original(string="a=b#c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b #c",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b #c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b\t#c",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\t#c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a= #b",
            [
                Binding(
                    key="a",
                    value="",
                    original=Original(string="a= #b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=  # b",
            [
                Binding(
                    key="a",
                    value="",
                    original=Original(string="a=  # b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=#b",
            [
                Binding(
                    key="a",
                    value="#b",
                    original=Original(string="a=#b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=# # comment",
            [
                Binding(
                    key="a",
                    value="#",
                    original=Original(string="a=# # comment", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=\t#c",
            [
                Binding(
                    key="a",
                    value="",
                    original=Original(string="a=\t#c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a= #c\nd=e",
            [
                Binding(
                    key="a",
                    value="",
                    original=Original(string="a= #c\n", line=1),
                    error=False,
                ),
                Binding(
                    key="d",
                    value="e",
                    original=Original(string="d=e", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a=b c",
            [
                Binding(
                    key="a",
                    value="b c",
                    original=Original(string="a=b c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b\tc",
            [
                Binding(
                    key="a",
                    value="b\tc",
                    original=Original(string="a=b\tc", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b  c",
            [
                Binding(
                    key="a",
                    value="b  c",
                    original=Original(string="a=b  c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b\u00a0 c",
            [
                Binding(
                    key="a",
                    value="b\u00a0 c",
                    original=Original(string="a=b\u00a0 c", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=b c ",
            [
                Binding(
                    key="a",
                    value="b c",
                    original=Original(string="a=b c ", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a='b c '",
            [
                Binding(
                    key="a",
                    value="b c ",
                    original=Original(string="a='b c '", line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="b c "',
            [
                Binding(
                    key="a",
                    value="b c ",
                    original=Original(string='a="b c "', line=1),
                    error=False,
                )
            ],
        ),
        (
            "export export_a=1",
            [
                Binding(
                    key="export_a",
                    value="1",
                    original=Original(string="export export_a=1", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export port=8000",
            [
                Binding(
                    key="port",
                    value="8000",
                    original=Original(string="export port=8000", line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="b\nc"',
            [
                Binding(
                    key="a",
                    value="b\nc",
                    original=Original(string='a="b\nc"', line=1),
                    error=False,
                )
            ],
        ),
        (
            "a='b\nc'",
            [
                Binding(
                    key="a",
                    value="b\nc",
                    original=Original(string="a='b\nc'", line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="b\nc"',
            [
                Binding(
                    key="a",
                    value="b\nc",
                    original=Original(string='a="b\nc"', line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="b\\nc"',
            [
                Binding(
                    key="a",
                    value="b\nc",
                    original=Original(string='a="b\\nc"', line=1),
                    error=False,
                )
            ],
        ),
        (
            "a='b\\nc'",
            [
                Binding(
                    key="a",
                    value="b\\nc",
                    original=Original(string="a='b\\nc'", line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="b\\"c"',
            [
                Binding(
                    key="a",
                    value='b"c',
                    original=Original(string='a="b\\"c"', line=1),
                    error=False,
                )
            ],
        ),
        (
            "a='b\\'c'",
            [
                Binding(
                    key="a",
                    value="b'c",
                    original=Original(string="a='b\\'c'", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a='b\\\\c'",
            [
                Binding(
                    key="a",
                    value="b\\c",
                    original=Original(string="a='b\\\\c'", line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="b\\\\c"',
            [
                Binding(
                    key="a",
                    value="b\\c",
                    original=Original(string='a="b\\\\c"', line=1),
                    error=False,
                )
            ],
        ),
        # An escaped backslash at the end of the value must not be read as the
        # start of an escaped quote, which would swallow the following lines.
        (
            "a='b\\\\'\nc='d'",
            [
                Binding(
                    key="a",
                    value="b\\",
                    original=Original(string="a='b\\\\'\n", line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c='d'", line=2),
                    error=False,
                ),
            ],
        ),
        (
            'a="b\\\\"\nc="d"',
            [
                Binding(
                    key="a",
                    value="b\\",
                    original=Original(string='a="b\\\\"\n', line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string='c="d"', line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a='b\\\\\\'c'",
            [
                Binding(
                    key="a",
                    value="b\\'c",
                    original=Original(string="a='b\\\\\\'c'", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a=à",
            [
                Binding(
                    key="a",
                    value="à",
                    original=Original(string="a=à", line=1),
                    error=False,
                )
            ],
        ),
        (
            'a="à"',
            [
                Binding(
                    key="a",
                    value="à",
                    original=Original(string='a="à"', line=1),
                    error=False,
                )
            ],
        ),
        (
            "no_value_var",
            [
                Binding(
                    key="no_value_var",
                    value=None,
                    original=Original(string="no_value_var", line=1),
                    error=False,
                )
            ],
        ),
        (
            "a: b",
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="a: b", line=1),
                    error=True,
                )
            ],
        ),
        (
            "a: b\r\nc=d",
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="a: b\r\n", line=1),
                    error=True,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c=d", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a: b\r\nc=d\r\ne: f",
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="a: b\r\n", line=1),
                    error=True,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c=d\r\n", line=2),
                    error=False,
                ),
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="e: f", line=3),
                    error=True,
                ),
            ],
        ),
        (
            "a=b\nc=d",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\n", line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c=d", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a=b\rc=d",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\r", line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c=d", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a=b\r\nc=d",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\r\n", line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c=d", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a=\nb=c",
            [
                Binding(
                    key="a",
                    value="",
                    original=Original(string="a=\n", line=1),
                    error=False,
                ),
                Binding(
                    key="b",
                    value="c",
                    original=Original(string="b=c", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "\n\n",
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="\n\n", line=1),
                    error=False,
                ),
            ],
        ),
        (
            "a=b\n\n",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\n", line=1),
                    error=False,
                ),
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="\n", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "a=b\n\nc=d",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\n", line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="\nc=d", line=2),
                    error=False,
                ),
            ],
        ),
        (
            'a="\nb=c',
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string='a="\n', line=1),
                    error=True,
                ),
                Binding(
                    key="b",
                    value="c",
                    original=Original(string="b=c", line=2),
                    error=False,
                ),
            ],
        ),
        (
            '# comment\na="b\nc"\nd=e\n',
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="# comment\n", line=1),
                    error=False,
                ),
                Binding(
                    key="a",
                    value="b\nc",
                    original=Original(string='a="b\nc"\n', line=2),
                    error=False,
                ),
                Binding(
                    key="d",
                    value="e",
                    original=Original(string="d=e\n", line=4),
                    error=False,
                ),
            ],
        ),
        (
            "a=b\n# comment 1",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\n", line=1),
                    error=False,
                ),
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="# comment 1", line=2),
                    error=False,
                ),
            ],
        ),
        (
            "# comment 1\n# comment 2",
            [
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="# comment 1\n", line=1),
                    error=False,
                ),
                Binding(
                    key=None,
                    value=None,
                    original=Original(string="# comment 2", line=2),
                    error=False,
                ),
            ],
        ),
        (
            'uglyKey[%$="S3cr3t_P4ssw#rD" #\na=b',
            [
                Binding(
                    key="uglyKey[%$",
                    value="S3cr3t_P4ssw#rD",
                    original=Original(
                        string='uglyKey[%$="S3cr3t_P4ssw#rD" #\n', line=1
                    ),
                    error=False,
                ),
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b", line=2),
                    error=False,
                ),
            ],
        ),
        # UTF-8 BOM at the start of the file should be stripped
        (
            "\ufeffa=b",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b", line=1),
                    error=False,
                )
            ],
        ),
        (
            "\ufeffa=b\nc=d",
            [
                Binding(
                    key="a",
                    value="b",
                    original=Original(string="a=b\n", line=1),
                    error=False,
                ),
                Binding(
                    key="c",
                    value="d",
                    original=Original(string="c=d", line=2),
                    error=False,
                ),
            ],
        ),
    ],
)
def test_parse_stream(test_input, expected):
    result = parse_stream(io.StringIO(test_input))

    assert list(result) == expected


@pytest.mark.parametrize(
    "test_input,expected",
    [
        ("a=b\u00a0#c", "b"),
        ("a=b \t #c #d", "b"),
        ("a=b#c  d", "b#c  d"),
        ("a=b  c#d", "b  c#d"),
    ],
)
def test_parse_stream_inline_comment(test_input, expected):
    (binding,) = parse_stream(io.StringIO(test_input))

    assert binding.value == expected


def test_parse_stream_line_number_after_mixed_newlines():
    result = list(parse_stream(io.StringIO('a="1\r\n2\n3\n4\r5"\nb=c')))

    assert [binding.original.line for binding in result] == [1, 6]


@pytest.mark.parametrize("end", ["", "#"])
def test_parse_stream_long_whitespace(end):
    value = "x" + " " * 200_000 + "y" + end
    start = time.process_time()

    (binding,) = parse_stream(io.StringIO(f"a={value}"))

    # Generous, since this normally takes milliseconds.
    assert time.process_time() - start < 5
    assert binding.value == value


@pytest.mark.parametrize("quote", ["'", '"'])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_recover_before_quoted_binding(quote, newline):
    broken = f"{newline}a={quote}unfinished{newline}"
    valid = f"b={quote}ok{quote}{newline}"
    stream = io.StringIO(broken + valid + "c=end")

    assert list(parse_stream(stream)) == [
        Binding(None, None, Original(broken, 1), error=True),
        Binding("b", "ok", Original(valid, 3), error=False),
        Binding("c", "end", Original("c=end", 4), error=False),
    ]


@pytest.mark.parametrize("quote", ["'", '"'])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("last", ["last", "last=", "last=literal"])
def test_invalid_multiline_suffix_keeps_inner_lines_in_binding(quote, newline, last):
    broken = f"a={quote}first{newline}ADMIN=true{newline}{last}{quote} garbage{newline}"
    stream = io.StringIO(broken + "b=ok")

    assert list(parse_stream(stream)) == [
        Binding(None, None, Original(broken, 1), error=True),
        Binding("b", "ok", Original("b=ok", 4), error=False),
    ]


@pytest.mark.parametrize("quote", ["'", '"'])
def test_valid_multiline_value_keeps_assignment_as_text(quote):
    value = "first\nADMIN=true\nlast"
    valid = f"a={quote}{value}{quote} # comment\n"

    assert list(parse_stream(io.StringIO(valid))) == [
        Binding("a", value, Original(valid, 1), error=False),
    ]


def test_recover_only_the_binding_starting_at_the_consumed_quote():
    broken = 'a="unfinished\nADMIN=true\n'
    valid = '  export b = "ok" # comment\n'
    stream = io.StringIO(broken + valid)

    assert list(parse_stream(stream)) == [
        Binding(None, None, Original(broken, 1), error=True),
        Binding("b", "ok", Original(valid, 3), error=False),
    ]


def test_recovery_does_not_look_for_closing_quotes_on_later_lines():
    broken = 'a="first\nADMIN=true\nlast=" garbage\n'
    stream = io.StringIO(broken + 'b=ok\n#"\n')

    assert list(parse_stream(stream)) == [
        Binding(None, None, Original(broken, 1), error=True),
        Binding("b", "ok", Original("b=ok\n", 4), error=False),
        Binding(None, None, Original('#"\n', 5), error=False),
    ]
