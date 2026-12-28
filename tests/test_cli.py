import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import pytest

import dotenv
from dotenv.cli import cli as dotenv_cli
from dotenv.version import __version__
from tests.test_lib import check_process, run_dotenv


@pytest.mark.parametrize(
    "output_format,content,expected",
    (
        (None, "x='a b c'", """x=a b c\n"""),
        ("simple", "x='a b c'", """x=a b c\n"""),
        ("simple", """x='"a b c"'""", """x="a b c"\n"""),
        ("simple", '''x="'a b c'"''', """x='a b c'\n"""),
        ("json", "x='a b c'", """{\n  "x": "a b c"\n}\n"""),
        ("shell", "x='a b c'", "x='a b c'\n"),
        ("shell", """x='"a b c"'""", """x='"a b c"'\n"""),
        ("shell", '''x="'a b c'"''', """x=''"'"'a b c'"'"''\n"""),
        ("shell", "x='a\nb\nc'", "x='a\nb\nc'\n"),
        ("export", "x='a b c'", """export x='a b c'\n"""),
    ),
)
def test_list(
    cli, dotenv_path, output_format: Optional[str], content: str, expected: str
):
    dotenv_path.write_text(content + "\n")

    args = ["--file", dotenv_path, "list"]
    if format is not None:
        args.extend(["--format", output_format])

    result = cli.invoke(dotenv_cli, args)

    assert (result.exit_code, result.output) == (0, expected)


# The payloads create MARKER if evaluated (GHSA-3f4c-pq79-c39p).
INVALID_SHELL_KEYS = [
    pytest.param("'A\nB=1; touch MARKER; #'", id="newline-poc"),
    pytest.param("'A\n'", id="trailing-newline"),
    pytest.param("'$(touch MARKER)'", id="command-substitution"),
    pytest.param("$(touch${IFS}MARKER)", id="command-substitution-unquoted"),
    pytest.param("'`touch MARKER`'", id="backticks"),
    pytest.param("x;touch${IFS}MARKER;y", id="semicolon"),
    pytest.param("'a|touch MARKER|b'", id="pipe"),
    pytest.param("'my key'", id="space"),
    pytest.param("'a=b'", id="equals"),
    pytest.param("1A", id="leading-digit"),
    pytest.param("A.B", id="dot"),
    pytest.param("my-key", id="dash"),
    pytest.param("ÉTÉ", id="non-ascii"),
]


@pytest.mark.parametrize("output_format", ["shell", "export"])
@pytest.mark.parametrize("key", INVALID_SHELL_KEYS)
def test_list_shell_formats_skip_invalid_keys(tmp_path, output_format, key):
    marker = tmp_path / "pwned"
    dotenv_path = tmp_path / ".env"
    key = key.replace("MARKER", str(marker))
    dotenv_path.write_text(f"{key}=1\nGOOD=ok\n", encoding="utf-8")

    result = run_dotenv(["--file", str(dotenv_path), "list", "--format", output_format])

    prefix = "export " if output_format == "export" else ""
    check_process(result, exit_code=0, stdout=f"{prefix}GOOD=ok\n")
    assert "not a valid shell variable name" in result.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="requires a POSIX shell")
@pytest.mark.parametrize("output_format", ["shell", "export"])
def test_list_shell_formats_are_safe_to_eval(tmp_path, output_format):
    marker = tmp_path / "pwned"
    dotenv_path = tmp_path / ".env"
    invalid = [p.values[0].replace("MARKER", str(marker)) for p in INVALID_SHELL_KEYS]
    valid = [
        "A=1",
        "_b=2",
        "C_3='a b'",
        'lower="it\'s"',
        "export D=4",
        "VALUE_PAYLOAD='$(touch MARKER); `touch MARKER`'".replace(
            "MARKER", str(marker)
        ),
    ]
    dotenv_path.write_text(
        "".join(f"{key}=1\n" for key in invalid) + "\n".join(valid) + "\n",
        encoding="utf-8",
    )
    listed = run_dotenv(["--file", str(dotenv_path), "list", "--format", output_format])
    check_process(listed, exit_code=0)

    result = subprocess.run(
        [
            "sh",
            "-c",
            'eval "$1" && printf "%s|" "$A" "$_b" "$C_3" "$lower" "$D" "$VALUE_PAYLOAD"',
            "sh",
            listed.stdout,
        ],
        capture_output=True,
        text=True,
    )

    assert not marker.exists()
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (f"1|2|a b|it's|4|$(touch {marker}); `touch {marker}`|")


@pytest.mark.parametrize(
    "output_format,expected",
    [
        ("simple", "A.B=1\nmy key=2\n"),
        ("json", '{\n  "A.B": "1",\n  "my key": "2"\n}\n'),
    ],
)
def test_list_other_formats_keep_non_shell_keys(tmp_path, output_format, expected):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("A.B=1\n'my key'=2\n")

    result = run_dotenv(["--file", str(dotenv_path), "list", "--format", output_format])

    check_process(result, exit_code=0, stdout=expected)
    assert result.stderr == ""


def test_list_non_existent_file(cli):
    result = cli.invoke(dotenv_cli, ["--file", "nx_file", "list"])

    assert result.exit_code == 2, result.output
    assert "Error opening env file" in result.output


def test_list_not_a_file(cli):
    result = cli.invoke(dotenv_cli, ["--file", ".", "list"])

    assert result.exit_code == 2, result.output
    assert "Error opening env file" in result.output


def test_list_no_file(cli):
    result = cli.invoke(dotenv.cli.list_values, [])

    assert (result.exit_code, result.output) == (1, "")


def test_get_existing_value(cli, dotenv_path):
    dotenv_path.write_text("a=b")

    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "get", "a"])

    assert (result.exit_code, result.output) == (0, "b\n")


def test_get_empty_string_value(cli, dotenv_path):
    """Empty string values must not be treated as missing (truthiness trap)."""
    dotenv_path.write_text("a=\n")

    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "get", "a"])

    assert (result.exit_code, result.output) == (0, "\n")


def test_get_value_without_equals(cli, dotenv_path):
    dotenv_path.write_text("a")

    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "get", "a"])

    assert (result.exit_code, result.output) == (1, "")


def test_get_non_existent_value(cli, dotenv_path):
    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "get", "a"])

    assert (result.exit_code, result.output) == (1, "")


def test_get_non_existent_file(cli):
    result = cli.invoke(dotenv_cli, ["--file", "nx_file", "get", "a"])

    assert result.exit_code == 2
    assert "Error opening env file" in result.output


def test_get_not_a_file(cli):
    result = cli.invoke(dotenv_cli, ["--file", ".", "get", "a"])

    assert result.exit_code == 2
    assert "Error opening env file" in result.output


def test_unset_existing_value(cli, dotenv_path):
    dotenv_path.write_text("a=b")

    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "unset", "a"])

    assert (result.exit_code, result.output) == (0, "Successfully removed a\n")
    assert dotenv_path.read_text() == ""


def test_unset_non_existent_value(cli, dotenv_path):
    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "unset", "a"])

    assert (result.exit_code, result.output) == (1, "")
    assert dotenv_path.read_text() == ""


@pytest.mark.parametrize(
    "quote_mode,variable,value,expected",
    (
        ("always", "a", "x", "a='x'\n"),
        ("never", "a", "x", "a=x\n"),
        ("auto", "a", "x", "a=x\n"),
        ("auto", "a", "x y", "a='x y'\n"),
        ("auto", "a", "$", "a='$'\n"),
    ),
)
def test_set_quote_options(cli, dotenv_path, quote_mode, variable, value, expected):
    result = cli.invoke(
        dotenv_cli,
        [
            "--file",
            dotenv_path,
            "--export",
            "false",
            "--quote",
            quote_mode,
            "set",
            variable,
            value,
        ],
    )

    assert (result.exit_code, result.output) == (0, "{}={}\n".format(variable, value))
    assert dotenv_path.read_text() == expected


@pytest.mark.parametrize(
    "dotenv_path,export_mode,variable,value,expected",
    (
        (Path(".nx_file"), "true", "a", "x", "export a='x'\n"),
        (Path(".nx_file"), "false", "a", "x", "a='x'\n"),
    ),
)
def test_set_export(cli, dotenv_path, export_mode, variable, value, expected):
    result = cli.invoke(
        dotenv_cli,
        [
            "--file",
            dotenv_path,
            "--quote",
            "always",
            "--export",
            export_mode,
            "set",
            variable,
            value,
        ],
    )

    assert (result.exit_code, result.output) == (0, "{}={}\n".format(variable, value))
    assert dotenv_path.read_text() == expected


def test_set_non_existent_file(cli):
    result = cli.invoke(dotenv.cli.set_value, ["a", "b"])

    assert (result.exit_code, result.output) == (1, "")


def test_set_no_file(cli):
    result = cli.invoke(dotenv_cli, ["--file", "nx_file", "set"])

    assert result.exit_code == 2
    assert "Missing argument" in result.output


def test_set_missing_directory(cli, tmp_path):
    dotenv_path = tmp_path / "nx_dir" / ".env"

    result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "set", "a", "b"])

    assert (result.exit_code, result.output) == (
        2,
        f"Error writing env file: [Errno 2] No such file or directory: {str(dotenv_path)!r}\n",
    )


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0,
    reason="Directory permissions are not enforced on Windows or for root.",
)
def test_unset_read_only_directory(cli, tmp_path):
    directory = tmp_path / "ro"
    directory.mkdir()
    dotenv_path = directory / ".env"
    dotenv_path.write_text("a=b\n")
    directory.chmod(0o555)

    try:
        result = cli.invoke(dotenv_cli, ["--file", dotenv_path, "unset", "a"])
    finally:
        directory.chmod(0o755)

    assert (result.exit_code, result.output) == (
        2,
        f"Error writing env file: [Errno 13] Permission denied: {str(dotenv_path)!r}\n",
    )
    assert dotenv_path.read_text() == "a=b\n"


def test_get_default_path(tmp_path):
    (tmp_path / ".env").write_text("A=x")

    result = run_dotenv(["get", "A"], cwd=tmp_path)

    check_process(result, exit_code=0, stdout="x\n")


def test_run(tmp_path):
    (tmp_path / ".env").write_text("A=x")

    result = run_dotenv(["run", "printenv", "A"], cwd=tmp_path)

    check_process(result, exit_code=0, stdout="x\n")


def test_run_with_existing_variable(tmp_path):
    (tmp_path / ".env").write_text("A=x")
    env = dict(os.environ)
    env.update({"LANG": "en_US.UTF-8", "A": "y"})

    result = run_dotenv(["run", "printenv", "A"], cwd=tmp_path, env=env)

    check_process(result, exit_code=0, stdout="x\n")


def test_run_with_existing_variable_not_overridden(tmp_path):
    (tmp_path / ".env").write_text("A=x")
    env = dict(os.environ)
    env.update({"LANG": "en_US.UTF-8", "A": "C"})

    result = run_dotenv(
        ["run", "--no-override", "printenv", "A"], cwd=tmp_path, env=env
    )

    check_process(result, exit_code=0, stdout="C\n")


@pytest.mark.parametrize(
    "option,existing_value,expected",
    [
        ("--override", "environment", "file\nfile/suffix\n"),
        ("--no-override", "environment", "environment\nenvironment/suffix\n"),
        ("--no-override", "", "\n/suffix\n"),
    ],
)
def test_run_interpolation_respects_override(
    tmp_path, option, existing_value, expected
):
    (tmp_path / ".env").write_text(
        "DOTENV_TEST_BASE=file\nDOTENV_TEST_DERIVED=${DOTENV_TEST_BASE}/suffix\n"
    )
    env = dict(os.environ)
    env.pop("DOTENV_TEST_DERIVED", None)
    env["DOTENV_TEST_BASE"] = existing_value

    result = run_dotenv(
        [
            "run",
            option,
            sys.executable,
            "-c",
            "import os; print(os.environ['DOTENV_TEST_BASE']); "
            "print(os.environ['DOTENV_TEST_DERIVED'])",
        ],
        cwd=tmp_path,
        env=env,
    )

    check_process(result, exit_code=0, stdout=expected)


def test_run_with_none_value(tmp_path):
    (tmp_path / ".env").write_text("A=x\nc")

    result = run_dotenv(["run", "printenv", "A"], cwd=tmp_path)

    check_process(result, exit_code=0, stdout="x\n")


def test_run_with_other_env(dotenv_path, tmp_path):
    dotenv_path.write_text("A=x")

    result = run_dotenv(
        ["--file", str(dotenv_path), "run", "printenv", "A"],
        cwd=tmp_path,
    )

    check_process(result, exit_code=0, stdout="x\n")


@pytest.mark.parametrize(
    "args,expected_stdout,expected_content",
    [
        (["list"], "a=x\n", "a=x\n"),
        (["get", "a"], "x\n", "a=x\n"),
        (["set", "b", "y"], "b=y\n", "a=x\nb='y'\n"),
        (["unset", "a"], "Successfully removed a\n", ""),
        (
            ["run", sys.executable, "-c", "import os; print(os.environ['a'])"],
            "x\n",
            "a=x\n",
        ),
    ],
    ids=["list", "get", "set", "unset", "run"],
)
def test_file_option_expands_user(tmp_path, args, expected_stdout, expected_content):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".env").write_text("a=x\n")
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home)}

    result = run_dotenv(["--file", "~/.env", *args], cwd=tmp_path, env=env)

    check_process(result, exit_code=0, stdout=expected_stdout)
    assert (home / ".env").read_text() == expected_content
    assert sorted(tmp_path.iterdir()) == [home]


def make_command(directory: Path, name: str, output: str) -> None:
    """
    Create a command named `name` in `directory` which prints `output`.
    """

    if sys.platform == "win32":
        (directory / f"{name}.cmd").write_text(f"@echo {output}\n")
    else:
        path = directory / name
        path.write_text(f"#!/bin/sh\necho {output}\n")
        path.chmod(0o755)


def test_run_with_path_from_env_file(tmp_path):
    """
    Check that the command is looked up in the `PATH` set by the .env file.
    """

    # We use two commands (one prints "x", the other "y").
    dotenv_bin_dir = tmp_path / "dotenv-bin"
    dotenv_bin_dir.mkdir()
    make_command(directory=dotenv_bin_dir, name="dotenv-test-command", output="x")
    start_bin_dir = tmp_path / "start-bin"
    start_bin_dir.mkdir()
    make_command(directory=start_bin_dir, name="dotenv-test-command", output="y")
    start_env = {
        **os.environ,
        "PATH": os.pathsep.join([str(start_bin_dir), os.environ["PATH"]]),
    }
    # Unquoted, so that a Windows `PATH` ending with `\` isn't read as an escape.
    (tmp_path / ".env").write_text(f"PATH={dotenv_bin_dir}{os.pathsep}${{PATH}}")

    result = run_dotenv(["run", "dotenv-test-command"], cwd=tmp_path, env=start_env)

    check_process(result, exit_code=0, stdout="x\n")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows environment names")
@pytest.mark.parametrize("path_name", ["PATH", "Path", "path", "pAtH"])
def test_run_with_mixed_case_path(tmp_path, path_name):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shutil.copy2(os.environ["COMSPEC"], bin_dir / "dotenv-case-probe.exe")
    (tmp_path / ".env").write_text(f"{path_name}={bin_dir}\n")
    result = run_dotenv(
        ["run", "dotenv-case-probe", "/c", "echo PATH_CASE_OK"], cwd=tmp_path
    )
    check_process(result, exit_code=0, stdout="PATH_CASE_OK\n")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows environment names")
@pytest.mark.parametrize("names", [("PATH", "Path", "PATH"), ("Path", "PATH", "Path")])
@pytest.mark.parametrize("override", [True, False])
def test_run_repeated_mixed_case_path(tmp_path, names, override):
    directories = [tmp_path / name for name in ("first bin", "middle bin", "last bin")]
    parent_bin = tmp_path / "parent bin"
    for directory in [*directories, parent_bin]:
        directory.mkdir()
    expected_bin = directories[-1] if override else parent_bin
    shutil.copy2(os.environ["COMSPEC"], expected_bin / "dotenv-repeat-probe.exe")
    (tmp_path / ".env").write_text(
        "".join(
            f"{name}={directory}\n"
            for name, directory in zip(names, directories, strict=True)
        )
    )
    env = {**os.environ, "PATH": os.pathsep.join([str(parent_bin), os.environ["PATH"]])}
    result = run_dotenv(
        [
            "run",
            "--override" if override else "--no-override",
            "dotenv-repeat-probe",
            "/d",
            "/c",
            "echo REPEATED_PATH_OK",
        ],
        cwd=tmp_path,
        env=env,
    )
    check_process(result, exit_code=0, stdout="REPEATED_PATH_OK\n")


@pytest.mark.parametrize("last_value", ["last", "${DOTENV_REVIEW_REPEAT}/last", None])
def test_run_repeated_environment_keys(tmp_path, last_value):
    final = "DOTENV_REVIEW_REPEAT"
    if last_value is not None:
        final += f"={last_value}"
    (tmp_path / ".env").write_text(
        "DOTENV_REVIEW_REPEAT=first\nDotenv_Review_Repeat=middle\n" + final + "\n"
    )
    env = dict(os.environ)
    env.pop("DOTENV_REVIEW_REPEAT", None)
    env.pop("Dotenv_Review_Repeat", None)
    result = run_dotenv(
        [
            "run",
            sys.executable,
            "-c",
            "import os; print(os.environ.get('DOTENV_REVIEW_REPEAT', 'absent')); "
            "print(os.environ['Dotenv_Review_Repeat'])",
        ],
        cwd=tmp_path,
        env=env,
    )
    if sys.platform == "win32":
        expected = (
            "middle"
            if last_value is None
            else last_value.replace("${DOTENV_REVIEW_REPEAT}", "first")
        )
        check_process(result, exit_code=0, stdout=f"{expected}\n{expected}\n")
    else:
        expected = (
            "absent"
            if last_value is None
            else last_value.replace("${DOTENV_REVIEW_REPEAT}", "first")
        )
        check_process(result, exit_code=0, stdout=f"{expected}\nmiddle\n")


@pytest.mark.parametrize(
    "key", ["DOTENV_CASE_VALUE", "Dotenv_Case_Value", "dotenv_case_value"]
)
@pytest.mark.parametrize("override", [True, False])
def test_run_environment_key_case(tmp_path, key, override):
    (tmp_path / ".env").write_text(f"{key}=child\n")
    env = {**os.environ, "DOTENV_CASE_VALUE": "parent"}
    result = run_dotenv(
        [
            "run",
            "--override" if override else "--no-override",
            sys.executable,
            "-c",
            "import os; print(os.environ['DOTENV_CASE_VALUE']); "
            f"print(os.environ[{key!r}])",
        ],
        cwd=tmp_path,
        env=env,
    )
    aliases_uppercase = sys.platform == "win32" or key == "DOTENV_CASE_VALUE"
    uppercase_value = "child" if override and aliases_uppercase else "parent"
    exact_value = uppercase_value if aliases_uppercase else "child"
    check_process(result, exit_code=0, stdout=f"{uppercase_value}\n{exact_value}\n")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific lookup")
def test_run_python_uses_path_on_windows(dotenv_path, tmp_path):
    """
    Check that `dotenv run python` runs the first `python` in `PATH`, as with an
    activated virtual environment (#373).

    A fake `python` placed first in `PATH` prints "x", while the real interpreter
    would run the `-c` code and print "y" instead. Without resolving the command
    against `PATH`, Windows picks the real interpreter.
    """

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make_command(directory=bin_dir, name="python", output="x")  # Creates `python.cmd`.
    env = {**os.environ, "PATH": os.pathsep.join([str(bin_dir), os.environ["PATH"]])}

    result = run_dotenv(
        ["--file", str(dotenv_path), "run", "python", "-c", "print('y')"],
        cwd=tmp_path,
        env=env,
    )

    check_process(result, exit_code=0, stdout="x\n")


def test_run_without_cmd(tmp_path):
    result = run_dotenv(["run"], cwd=tmp_path)

    check_process(result, exit_code=2)
    assert "Invalid value for '-f'" in result.stderr


def test_run_with_invalid_cmd(dotenv_path, tmp_path):
    result = run_dotenv(
        ["--file", str(dotenv_path), "run", "i_do_not_exist"],
        cwd=tmp_path,
    )

    check_process(result, exit_code=1)
    assert "Command not found: i_do_not_exist" in result.stderr


def test_run_with_env_missing_and_invalid_cmd(tmp_path):
    """
    Check that an .env file missing takes precedence over a command not found error.
    """

    result = run_dotenv(["run", "i_do_not_exist"], cwd=tmp_path)

    check_process(result, exit_code=2)
    assert "Invalid value for '-f'" in result.stderr


def test_run_with_version(tmp_path):
    result = run_dotenv(["--version"], cwd=tmp_path)

    check_process(result, exit_code=0)
    assert result.stdout.strip().endswith(__version__)


def test_run_with_command_flags(dotenv_path, tmp_path):
    """
    Check that command flags passed after `dotenv run` are not interpreted.

    Here, we want the command to receive `--help`, not `dotenv run --help`.
    `sys.executable` is used instead of a system tool for portability.
    """

    result = run_dotenv(
        [
            "--file",
            str(dotenv_path),
            "run",
            sys.executable,
            "-c",
            "import sys; print(sys.argv[1:])",
            "--help",
        ],
        cwd=tmp_path,
    )

    check_process(result, exit_code=0, stdout="['--help']\n")


def test_run_with_dotenv_and_command_flags(dotenv_path, tmp_path):
    """
    Check that dotenv flags supersede command flags.
    """

    result = run_dotenv(
        ["--version", "--file", str(dotenv_path), "run", "printenv", "--version"],
        cwd=tmp_path,
    )

    check_process(result, exit_code=0)
    assert result.stdout.strip().startswith("dotenv, version")
