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
            "export=1",
            [
                Binding(
                    key="export",
                    value="1",
                    original=Original(string="export=1", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export = 1",
            [
                Binding(
                    key="export",
                    value="1",
                    original=Original(string="export = 1", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export   =   1",
            [
                Binding(
                    key="export",
                    value="1",
                    original=Original(string="export   =   1", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export\t=\t1",
            [
                Binding(
                    key="export",
                    value="1",
                    original=Original(string="export\t=\t1", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export = 'a b'",
            [
                Binding(
                    key="export",
                    value="a b",
                    original=Original(string="export = 'a b'", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export = # comment",
            [
                Binding(
                    key="export",
                    value="",
                    original=Original(string="export = # comment", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export   \n",
            [
                Binding(
                    key="export",
                    value=None,
                    original=Original(string="export   \n", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export # comment",
            [
                Binding(
                    key="export",
                    value=None,
                    original=Original(string="export # comment", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export export = 1",
            [
                Binding(
                    key="export",
                    value="1",
                    original=Original(string="export export = 1", line=1),
                    error=False,
                )
            ],
        ),
        (
            "export = 1\na=2",
            [
                Binding(
                    key="export",
                    value="1",
                    original=Original(string="export = 1\n", line=1),
                    error=False,
                ),
                Binding(
                    key="a",
                    value="2",
                    original=Original(string="a=2", line=2),
                    error=False,
                ),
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
