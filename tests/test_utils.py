import subprocess
import sys

import pytest

from dotenv import get_cli_string as c


def test_to_cli_string():
    assert c() == "dotenv"
    assert c(path="/etc/.env") == "dotenv -f /etc/.env"
    assert c(path="/etc/.env", action="list") == "dotenv -f /etc/.env list"
    assert c(action="list") == "dotenv list"
    assert c(action="get", key="DEBUG") == "dotenv get DEBUG"
    assert c(action="set", key="DEBUG", value="True") == "dotenv set DEBUG True"
    assert (
        c(action="set", key="SECRET", value="=@asdfasf")
        == "dotenv set SECRET =@asdfasf"
    )
    assert c(action="set", key="SECRET", value="a b") == 'dotenv set SECRET "a b"'
    assert (
        c(action="set", key="SECRET", value="a b", quote="always")
        == 'dotenv -q always set SECRET "a b"'
    )


@pytest.mark.skipif(sys.platform == "win32", reason="requires a POSIX shell")
@pytest.mark.parametrize(
    "value",
    ['a "b"', "$HOME", "a\tb", "it's", "`id`", "a\\b", "x y$(id)"],
)
def test_to_cli_string_value_round_trips_through_shell(value):
    command = c(action="set", key="SECRET", value=value)

    result = subprocess.run(
        ["sh", "-c", f"printf '%s\\0' {command}"],
        capture_output=True,
        check=True,
        text=True,
    )

    assert result.stdout.split("\0")[:-1] == ["dotenv", "set", "SECRET", value]
