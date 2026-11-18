import io
import logging
import os
import pathlib
import stat
import subprocess
import sys
import textwrap
import time
from contextlib import AbstractContextManager
from typing import Any
from unittest import mock

import pytest

import dotenv
from dotenv.main import DotEnv, _fsync_directory


def test_set_key_no_file(tmp_path):
    nx_path = tmp_path / "nx"
    logger = logging.getLogger("dotenv.main")

    with mock.patch.object(logger, "warning"):
        result = dotenv.set_key(nx_path, "foo", "bar")

    assert result == (True, "foo", "bar")
    assert nx_path.exists()


@pytest.mark.parametrize(
    "before,key,value,expected,after",
    [
        ("", "a", "", (True, "a", ""), "a=''\n"),
        ("", "a", "b", (True, "a", "b"), "a='b'\n"),
        ("", "a", "'b'", (True, "a", "'b'"), "a='\\'b\\''\n"),
        ("", "a", '"b"', (True, "a", '"b"'), "a='\"b\"'\n"),
        ("", "a", "b'c", (True, "a", "b'c"), "a='b\\'c'\n"),
        ("", "a", 'b"c', (True, "a", 'b"c'), "a='b\"c'\n"),
        ("a=b", "a", "c", (True, "a", "c"), "a='c'\n"),
        ("a=b\n", "a", "c", (True, "a", "c"), "a='c'\n"),
        ("a=b\n\n", "a", "c", (True, "a", "c"), "a='c'\n\n"),
        ("a=b\nc=d", "a", "e", (True, "a", "e"), "a='e'\nc=d"),
        ("a=b\nc=d\ne=f", "c", "g", (True, "c", "g"), "a=b\nc='g'\ne=f"),
        ("a=b\n", "c", "d", (True, "c", "d"), "a=b\nc='d'\n"),
        ("a=b", "c", "d", (True, "c", "d"), "a=b\nc='d'\n"),
        ("", "a", "b\\c", (True, "a", "b\\c"), "a='b\\\\c'\n"),
        ("", "a", "b\\", (True, "a", "b\\"), "a='b\\\\'\n"),
        ("", "a", "b\\'c", (True, "a", "b\\'c"), "a='b\\\\\\'c'\n"),
    ],
)
def test_set_key(dotenv_path, before, key, value, expected, after):
    logger = logging.getLogger("dotenv.main")
    dotenv_path.write_text(before)

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.set_key(dotenv_path, key, value)

    assert result == expected
    assert dotenv_path.read_text() == after
    mock_warning.assert_not_called()


@pytest.mark.parametrize(
    "value",
    [
        "C:\\Users",
        "C:\\Users\\",
        "\\d+",
        "back\\",
        "a\\'b",
        "it's",
        'say "hi"',
        "a\\nb",
        "plain",
        "",
    ],
)
def test_set_key_round_trips(dotenv_path, value):
    dotenv_path.write_text("")

    dotenv.set_key(dotenv_path, "a", value)
    dotenv.set_key(dotenv_path, "b", "sentinel")

    assert dotenv.get_key(dotenv_path, "a") == value
    # A value that is mis-tokenized can swallow the lines that follow it.
    assert dotenv.get_key(dotenv_path, "b") == "sentinel"


def test_set_key_encoding(dotenv_path):
    encoding = "latin-1"

    result = dotenv.set_key(dotenv_path, "a", "é", encoding=encoding)

    assert result == (True, "a", "é")
    assert dotenv_path.read_text(encoding=encoding) == "a='é'\n"


@pytest.mark.skipif(
    sys.platform == "win32", reason="file mode bits behave differently on Windows"
)
def test_set_key_preserves_file_mode(dotenv_path):
    dotenv_path.write_text("a=x\n")
    dotenv_path.chmod(0o640)
    mode_before = stat.S_IMODE(dotenv_path.stat().st_mode)

    dotenv.set_key(dotenv_path, "a", "y")

    mode_after = stat.S_IMODE(dotenv_path.stat().st_mode)
    assert mode_before == mode_after


def test_rewrite_closes_file_handle_on_lstat_failure(tmp_path):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("a=x\n")
    real_open = open
    opened_handles = []

    def tracking_open(*args, **kwargs):
        handle = real_open(*args, **kwargs)
        opened_handles.append(handle)
        return handle

    with mock.patch("dotenv.main.os.lstat", side_effect=FileNotFoundError):
        with mock.patch("dotenv.main.open", side_effect=tracking_open):
            dotenv.set_key(dotenv_path, "a", "x")

    assert opened_handles, "expected at least one file to be opened"
    assert all(handle.closed for handle in opened_handles)


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlinks require elevated privileges on Windows"
)
def test_set_key_symlink_to_existing_file(tmp_path):
    target = tmp_path / "target.env"
    target.write_text("a=x\n")
    symlink = tmp_path / ".env"
    symlink.symlink_to(target)

    dotenv.set_key(symlink, "a", "y")

    assert target.read_text() == "a=x\n"
    assert not symlink.is_symlink()
    assert "a='y'" in symlink.read_text()
    assert stat.S_IMODE(symlink.stat().st_mode) == 0o600


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlinks require elevated privileges on Windows"
)
def test_set_key_symlink_to_missing_file(tmp_path):
    target = tmp_path / "nx"
    symlink = tmp_path / ".env"
    symlink.symlink_to(target)

    dotenv.set_key(symlink, "a", "x")

    assert not target.exists()
    assert not symlink.is_symlink()
    assert symlink.read_text() == "a='x'\n"


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlinks require elevated privileges on Windows"
)
def test_set_key_follow_symlinks(tmp_path):
    target = tmp_path / "target.env"
    target.write_text("a=x\n")
    symlink = tmp_path / ".env"
    symlink.symlink_to(target)

    dotenv.set_key(symlink, "a", "y", follow_symlinks=True)

    assert target.read_text() == "a='y'\n"
    assert symlink.is_symlink()


@pytest.mark.skipif(
    sys.platform != "win32" and os.geteuid() == 0,
    reason="Root user can access files even with 000 permissions.",
)
def test_set_key_permission_error(dotenv_path):
    if sys.platform == "win32":
        # On Windows, make file read-only
        dotenv_path.chmod(stat.S_IREAD)
    else:
        # On Unix, remove all permissions
        dotenv_path.chmod(0o000)

    with pytest.raises(PermissionError):
        dotenv.set_key(dotenv_path, "a", "b")

    # Restore permissions
    if sys.platform == "win32":
        dotenv_path.chmod(stat.S_IWRITE | stat.S_IREAD)
    else:
        dotenv_path.chmod(0o600)
    assert dotenv_path.read_text() == ""


@pytest.mark.skipif(
    sys.platform != "win32" and os.geteuid() == 0,
    reason="Root user can access files even with 000 permissions.",
)
def test_set_key_permission_error_leaves_no_temp_file(dotenv_path):
    if sys.platform == "win32":
        # On Windows, make file read-only
        dotenv_path.chmod(stat.S_IREAD)
    else:
        # On Unix, remove all permissions
        dotenv_path.chmod(0o000)

    try:
        with pytest.raises(PermissionError):
            dotenv.set_key(dotenv_path, "a", "b")

        assert list(dotenv_path.parent.glob(".tmp_*")) == []
    finally:
        # Restore permissions
        if sys.platform == "win32":
            dotenv_path.chmod(stat.S_IWRITE | stat.S_IREAD)
        else:
            dotenv_path.chmod(0o600)


def test_rewrite_reports_original_error_when_cleanup_fails(dotenv_path, caplog):
    replace_error = OSError("replace failed")

    with mock.patch("dotenv.main.os.replace", side_effect=replace_error):
        with mock.patch.object(
            pathlib.Path, "unlink", side_effect=OSError("unlink failed")
        ):
            with pytest.raises(OSError) as excinfo:
                dotenv.set_key(dotenv_path, "a", "b")

    assert excinfo.value is replace_error
    [temp_file] = dotenv_path.parent.glob(".tmp_*")
    assert caplog.messages == [
        f"python-dotenv could not remove the temporary file {temp_file}"
    ]


def test_set_key_missing_directory(tmp_path):
    dotenv_path = tmp_path / "nx_dir" / ".env"

    with pytest.raises(FileNotFoundError) as exc_info:
        dotenv.set_key(dotenv_path, "a", "b")

    assert exc_info.value.filename == str(dotenv_path)
    assert not dotenv_path.parent.exists()


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0,
    reason="Directory permissions are not enforced on Windows or for root.",
)
def test_set_key_read_only_directory(tmp_path):
    directory = tmp_path / "ro"
    directory.mkdir()
    dotenv_path = directory / ".env"
    dotenv_path.write_text("a=x\n")
    directory.chmod(0o555)

    try:
        with pytest.raises(PermissionError) as exc_info:
            dotenv.set_key(dotenv_path, "a", "y")
    finally:
        directory.chmod(0o755)

    assert exc_info.value.filename == str(dotenv_path)
    assert dotenv_path.read_text() == "a=x\n"
    assert list(directory.iterdir()) == [dotenv_path]


def windows_read_only_semantics(path):
    # On Windows, a file without the owner-write bit can't be replaced or deleted.
    return path.exists() and not path.stat().st_mode & stat.S_IWUSR


@pytest.mark.parametrize(
    "rewrite",
    [
        lambda path: dotenv.set_key(path, "a", "y"),
        lambda path: dotenv.unset_key(path, "a"),
    ],
    ids=["set_key", "unset_key"],
)
def test_rewrite_fsyncs_before_replace(tmp_path, rewrite):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("a=x\n")
    calls = []
    real_fsync = os.fsync
    real_replace = os.replace

    def fsync(fd):
        calls.append("fsync")
        return real_fsync(fd)

    def replace(src, dst):
        calls.append("replace")
        return real_replace(src, dst)

    with mock.patch("dotenv.main.os.fsync", side_effect=fsync):
        with mock.patch("dotenv.main.os.replace", side_effect=replace):
            rewrite(dotenv_path)

    assert calls.index("fsync") < calls.index("replace")


@pytest.mark.skipif(os.name != "posix", reason="directory fsync is POSIX-only")
def test_rewrite_ignores_directory_fsync_failure(tmp_path, monkeypatch):
    def failing_open(*args, **kwargs):
        raise OSError("directory fsync not supported")

    monkeypatch.setattr(os, "open", failing_open)
    _fsync_directory(tmp_path / ".env")


@pytest.mark.skipif(os.name != "posix", reason="directory fsync is POSIX-only")
def test_rewrite_ignores_directory_fsync_error(tmp_path):
    calls = []

    def failing_fsync(fd):
        calls.append(fd)
        raise OSError("EINVAL: directory fsync not supported")

    with mock.patch("dotenv.main.os.fsync", side_effect=failing_fsync):
        _fsync_directory(tmp_path / ".env")

    assert len(calls) == 1


@pytest.mark.parametrize(
    "rewrite",
    [
        lambda path: dotenv.set_key(path, "a", "y"),
        lambda path: dotenv.unset_key(path, "a"),
    ],
    ids=["set_key", "unset_key"],
)
@pytest.mark.parametrize("failure", ["flush", "fsync"])
def test_rewrite_flush_or_fsync_failure_leaves_no_temp_file(tmp_path, rewrite, failure):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("a=x\n")

    if failure == "fsync":
        patch: AbstractContextManager[Any] = mock.patch(
            "dotenv.main.os.fsync", side_effect=OSError("EIO")
        )
    else:
        # TextIOWrapper.flush can't be patched (immutable type), so fail
        # the flush by substituting a file whose flush() and close()
        # both raise, as a real persistent flush failure would.
        def failing_factory(*args, **kwargs):
            return _FlushFailingFile(tmp_path / ".tmp_flushfail")

        patch = mock.patch("tempfile.NamedTemporaryFile", failing_factory)

    with patch:
        with pytest.raises(OSError):
            rewrite(dotenv_path)

    assert dotenv_path.read_text() == "a=x\n"
    assert list(tmp_path.iterdir()) == [dotenv_path]


class _FlushFailingFile:
    """Stand-in for NamedTemporaryFile whose flush() fails persistently.

    Like a real TextIOWrapper, close() re-attempts the flush and raises
    again, so the `with` block exit also raises.
    """

    def __init__(self, name):
        self.name = str(name)
        self._buf = io.StringIO()

    def write(self, data):
        return self._buf.write(data)

    def flush(self):
        raise OSError("ENOSPC")

    def close(self):
        raise OSError("ENOSPC")

    def fileno(self):
        raise OSError("ENOSPC")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


@pytest.mark.parametrize(
    "rewrite",
    [
        lambda path: dotenv.set_key(path, "a", "y"),
        lambda path: dotenv.unset_key(path, "a"),
    ],
    ids=["set_key", "unset_key"],
)
def test_rewrite_read_only_file_leaves_no_temp_file(tmp_path, rewrite):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("a=x\n")
    dotenv_path.chmod(stat.S_IREAD)
    real_replace = os.replace
    real_unlink = pathlib.Path.unlink

    def replace(src, dst):
        if windows_read_only_semantics(pathlib.Path(dst)):
            raise PermissionError(
                13, "Access is denied", os.fspath(src), None, os.fspath(dst)
            )
        real_replace(src, dst)

    def unlink(self, missing_ok=False):
        if windows_read_only_semantics(self):
            raise PermissionError(13, "Access is denied", str(self))
        real_unlink(self, missing_ok=missing_ok)

    with mock.patch("dotenv.main.os.replace", side_effect=replace):
        with mock.patch.object(pathlib.Path, "unlink", unlink):
            with pytest.raises(PermissionError) as exc_info:
                rewrite(dotenv_path)

    dotenv_path.chmod(stat.S_IREAD | stat.S_IWRITE)
    assert exc_info.value.filename2 == str(dotenv_path)
    assert dotenv_path.read_text() == "a=x\n"
    assert list(tmp_path.iterdir()) == [dotenv_path]


@pytest.mark.parametrize("path_type", [str, pathlib.Path])
@pytest.mark.parametrize(
    "call,expected_result,expected_content",
    [
        (lambda path: dotenv.dotenv_values(path), {"a": "x"}, "a=x\n"),
        (lambda path: dotenv.get_key(path, "a"), "x", "a=x\n"),
        (lambda path: dotenv.set_key(path, "b", "y"), (True, "b", "y"), "a=x\nb='y'\n"),
        (lambda path: dotenv.unset_key(path, "a"), (True, "a"), ""),
    ],
    ids=["dotenv_values", "get_key", "set_key", "unset_key"],
)
def test_dotenv_path_expands_user(
    tmp_path, monkeypatch, path_type, call, expected_result, expected_content
):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".env").write_text("a=x\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(tmp_path)

    result = call(path_type("~/.env"))

    assert result == expected_result
    assert (home / ".env").read_text() == expected_content
    assert sorted(tmp_path.iterdir()) == [home]


@mock.patch.dict(os.environ, {}, clear=True)
def test_load_dotenv_expands_user(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("a=x\n")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))

    result = dotenv.load_dotenv("~/.env")

    assert result is True
    assert os.environ["a"] == "x"


@pytest.mark.parametrize(
    "path,expected",
    [
        ("~/.env", "{home}/.env"),
        (pathlib.Path("~/.env"), pathlib.Path("{home}/.env")),
        (".env", ".env"),
        (None, None),
    ],
)
def test_dotenv_path_keeps_type(tmp_path, monkeypatch, path, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    if expected is not None:
        expected = type(expected)(str(expected).format(home=tmp_path))

    result = DotEnv(path).dotenv_path

    assert result == expected
    assert type(result) is type(expected)


def test_get_key_no_file(tmp_path):
    nx_path = tmp_path / "nx"
    logger = logging.getLogger("dotenv.main")

    with (
        mock.patch.object(logger, "info") as mock_info,
        mock.patch.object(logger, "warning") as mock_warning,
    ):
        result = dotenv.get_key(nx_path, "foo")

    assert result is None
    mock_info.assert_has_calls(
        calls=[
            mock.call("python-dotenv could not find configuration file %s.", nx_path)
        ],
    )
    mock_warning.assert_has_calls(
        calls=[mock.call("Key %s not found in %s.", "foo", nx_path)],
    )


def test_get_key_not_found(dotenv_path):
    logger = logging.getLogger("dotenv.main")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.get_key(dotenv_path, "foo")

    assert result is None
    mock_warning.assert_called_once_with("Key %s not found in %s.", "foo", dotenv_path)


def test_get_key_ok(dotenv_path):
    logger = logging.getLogger("dotenv.main")
    dotenv_path.write_text("foo=bar")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.get_key(dotenv_path, "foo")

    assert result == "bar"
    mock_warning.assert_not_called()


def test_get_key_encoding(dotenv_path):
    encoding = "latin-1"
    dotenv_path.write_text("é=è", encoding=encoding)

    result = dotenv.get_key(dotenv_path, "é", encoding=encoding)

    assert result == "è"


def test_get_key_none(dotenv_path):
    logger = logging.getLogger("dotenv.main")
    dotenv_path.write_text("foo")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.get_key(dotenv_path, "foo")

    assert result is None
    mock_warning.assert_not_called()


def test_empty_dotenv_dict_is_cached(tmp_path):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_text("")
    dotenv_obj = DotEnv(dotenv_path)

    with mock.patch.object(dotenv_obj, "parse", wraps=dotenv_obj.parse) as mock_parse:
        assert dotenv_obj.dict() == {}
        assert dotenv_obj.dict() == {}

    assert mock_parse.call_count == 1


def test_unset_with_value(dotenv_path):
    logger = logging.getLogger("dotenv.main")
    dotenv_path.write_text("a=b\nc=d")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.unset_key(dotenv_path, "a")

    assert result == (True, "a")
    assert dotenv_path.read_text() == "c=d"
    mock_warning.assert_not_called()


def test_unset_no_value(dotenv_path):
    logger = logging.getLogger("dotenv.main")
    dotenv_path.write_text("foo")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.unset_key(dotenv_path, "foo")

    assert result == (True, "foo")
    assert dotenv_path.read_text() == ""
    mock_warning.assert_not_called()


def test_unset_encoding(dotenv_path):
    encoding = "latin-1"
    dotenv_path.write_text("é=x", encoding=encoding)

    result = dotenv.unset_key(dotenv_path, "é", encoding=encoding)

    assert result == (True, "é")
    assert dotenv_path.read_text(encoding=encoding) == ""


def test_unset_non_existent_file(tmp_path):
    nx_path = tmp_path / "nx"
    logger = logging.getLogger("dotenv.main")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.unset_key(nx_path, "foo")

    assert result == (None, "foo")
    mock_warning.assert_called_once_with(
        "Can't delete from %s - it doesn't exist.",
        nx_path,
    )


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlinks require elevated privileges on Windows"
)
def test_unset_key_symlink_to_existing_file(tmp_path):
    target = tmp_path / "target.env"
    target.write_text("a=x\n")
    symlink = tmp_path / ".env"
    symlink.symlink_to(target)

    dotenv.unset_key(symlink, "a")

    assert target.read_text() == "a=x\n"
    assert not symlink.is_symlink()
    assert symlink.read_text() == ""


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlinks require elevated privileges on Windows"
)
def test_unset_key_symlink_to_missing_file(tmp_path):
    target = tmp_path / "nx"
    symlink = tmp_path / ".env"
    symlink.symlink_to(target)
    logger = logging.getLogger("dotenv.main")

    with mock.patch.object(logger, "warning") as mock_warning:
        result = dotenv.unset_key(symlink, "a")

    assert result == (None, "a")
    assert symlink.is_symlink()
    mock_warning.assert_called_once()


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlinks require elevated privileges on Windows"
)
def test_unset_key_follow_symlinks(tmp_path):
    target = tmp_path / "target.env"
    target.write_text("a=b\n")
    symlink = tmp_path / ".env"
    symlink.symlink_to(target)

    dotenv.unset_key(symlink, "a", follow_symlinks=True)

    assert target.read_text() == ""
    assert symlink.is_symlink()


def prepare_file_hierarchy(path):
    """
    Create a temporary folder structure like the following:

        test_find_dotenv0/
        └── child1
            ├── child2
            │   └── child3
            │       └── child4
            └── .env

    Then try to automatically `find_dotenv` starting in `child4`
    """

    leaf = path / "child1" / "child2" / "child3" / "child4"
    leaf.mkdir(parents=True, exist_ok=True)
    return leaf


def test_find_dotenv_no_file_raise(tmp_path):
    leaf = prepare_file_hierarchy(tmp_path)
    os.chdir(leaf)

    with pytest.raises(IOError):
        dotenv.find_dotenv(raise_error_if_not_found=True, usecwd=True)


def test_find_dotenv_no_file_no_raise(tmp_path):
    leaf = prepare_file_hierarchy(tmp_path)
    os.chdir(leaf)

    result = dotenv.find_dotenv(usecwd=True)

    assert result == ""


def test_find_dotenv_found(tmp_path):
    leaf = prepare_file_hierarchy(tmp_path)
    os.chdir(leaf)
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_bytes(b"TEST=test\n")

    result = dotenv.find_dotenv(usecwd=True)

    assert result == str(dotenv_path)


def test_find_dotenv_expands_user(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".env").write_text("a=x\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(tmp_path)

    result = dotenv.find_dotenv("~/.env", usecwd=True)

    assert result == f"{home}/.env"


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {}, clear=True)
def test_load_dotenv_existing_file(dotenv_path):
    dotenv_path.write_text("a=b")

    result = dotenv.load_dotenv(dotenv_path)

    assert result is True
    assert os.environ == {"a": "b"}


@pytest.mark.parametrize(
    "flag_value",
    [
        "true",
        "yes",
        "1",
        "t",
        "y",
        "True",
        "Yes",
        "TRUE",
        "YES",
        "T",
        "Y",
    ],
)
def test_load_dotenv_disabled(dotenv_path, flag_value):
    expected_environ = {"PYTHON_DOTENV_DISABLED": flag_value}
    with mock.patch.dict(
        os.environ, {"PYTHON_DOTENV_DISABLED": flag_value}, clear=True
    ):
        dotenv_path.write_text("a=b")

        result = dotenv.load_dotenv(dotenv_path)

        assert result is False
        assert os.environ == expected_environ


@pytest.mark.parametrize(
    "flag_value",
    [
        "true",
        "yes",
        "1",
        "t",
        "y",
        "True",
        "Yes",
        "TRUE",
        "YES",
        "T",
        "Y",
    ],
)
def test_load_dotenv_disabled_notification(dotenv_path, flag_value):
    with mock.patch.dict(
        os.environ, {"PYTHON_DOTENV_DISABLED": flag_value}, clear=True
    ):
        dotenv_path.write_text("a=b")

        logger = logging.getLogger("dotenv.main")
        with mock.patch.object(logger, "debug") as mock_debug:
            result = dotenv.load_dotenv(dotenv_path)

        assert result is False
        mock_debug.assert_called_once_with(
            "python-dotenv: .env loading disabled by PYTHON_DOTENV_DISABLED environment variable"
        )


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@pytest.mark.parametrize(
    "flag_value",
    [
        "",
        "false",
        "no",
        "0",
        "f",
        "n",
        "False",
        "No",
        "FALSE",
        "NO",
        "F",
        "N",
    ],
)
def test_load_dotenv_enabled(dotenv_path, flag_value):
    expected_environ = {"PYTHON_DOTENV_DISABLED": flag_value, "a": "b"}
    with mock.patch.dict(
        os.environ, {"PYTHON_DOTENV_DISABLED": flag_value}, clear=True
    ):
        dotenv_path.write_text("a=b")

        result = dotenv.load_dotenv(dotenv_path)

        assert result is True
        assert os.environ == expected_environ


@pytest.mark.parametrize(
    "flag_value",
    [
        "",
        "false",
        "no",
        "0",
        "f",
        "n",
        "False",
        "No",
        "FALSE",
        "NO",
        "F",
        "N",
    ],
)
def test_load_dotenv_enabled_no_notification(dotenv_path, flag_value):
    with mock.patch.dict(
        os.environ, {"PYTHON_DOTENV_DISABLED": flag_value}, clear=True
    ):
        dotenv_path.write_text("a=b")

        logger = logging.getLogger("dotenv.main")
        with mock.patch.object(logger, "debug") as mock_debug:
            result = dotenv.load_dotenv(dotenv_path)

        assert result is True
        mock_debug.assert_not_called()


@mock.patch.dict(os.environ, {}, clear=True)
def test_load_dotenv_doesnt_disable_itself(dotenv_path):
    dotenv_path.write_text("PYTHON_DOTENV_DISABLED=true")

    result = dotenv.load_dotenv(dotenv_path)

    assert result is True
    assert os.environ == {"PYTHON_DOTENV_DISABLED": "true"}


def test_load_dotenv_no_file_verbose():
    logger = logging.getLogger("dotenv.main")

    with mock.patch.object(logger, "info") as mock_info:
        result = dotenv.load_dotenv(".does_not_exist", verbose=True)

    assert result is False
    mock_info.assert_called_once_with(
        "python-dotenv could not find configuration file %s.", ".does_not_exist"
    )


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {"a": "c"}, clear=True)
def test_load_dotenv_existing_variable_no_override(dotenv_path):
    dotenv_path.write_text("a=b")

    result = dotenv.load_dotenv(dotenv_path, override=False)

    assert result is True
    assert os.environ == {"a": "c"}


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {"a": "c"}, clear=True)
def test_load_dotenv_existing_variable_override(dotenv_path):
    dotenv_path.write_text("a=b")

    result = dotenv.load_dotenv(dotenv_path, override=True)

    assert result is True
    assert os.environ == {"a": "b"}


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {"a": "c"}, clear=True)
def test_load_dotenv_redefine_var_used_in_file_no_override(dotenv_path):
    dotenv_path.write_text('a=b\nd="${a}"')

    result = dotenv.load_dotenv(dotenv_path)

    assert result is True
    assert os.environ == {"a": "c", "d": "c"}


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {"a": "c"}, clear=True)
def test_load_dotenv_redefine_var_used_in_file_with_override(dotenv_path):
    dotenv_path.write_text('a=b\nd="${a}"')

    result = dotenv.load_dotenv(dotenv_path, override=True)

    assert result is True
    assert os.environ == {"a": "b", "d": "b"}


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {}, clear=True)
def test_load_dotenv_string_io_utf_8():
    stream = io.StringIO("a=à")

    result = dotenv.load_dotenv(stream=stream)

    assert result is True
    assert os.environ == {"a": "à"}


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@mock.patch.dict(os.environ, {}, clear=True)
def test_load_dotenv_file_stream(dotenv_path):
    dotenv_path.write_text("a=b")

    with dotenv_path.open() as f:
        result = dotenv.load_dotenv(stream=f)

    assert result is True
    assert os.environ == {"a": "b"}


def test_load_dotenv_in_current_dir(tmp_path):
    dotenv_path = tmp_path / ".env"
    dotenv_path.write_bytes(b"a=b")
    code_path = tmp_path / "code.py"
    code_path.write_text(
        textwrap.dedent("""
        import dotenv
        import os

        dotenv.load_dotenv(verbose=True)
        print(os.environ['a'])
    """)
    )
    os.chdir(tmp_path)

    result = subprocess.run(
        [sys.executable, str(code_path)],
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout == "b\n"


def test_dotenv_values_file(dotenv_path):
    dotenv_path.write_text("a=b")

    result = dotenv.dotenv_values(dotenv_path)

    assert result == {"a": "b"}


@pytest.mark.skipif(
    sys.platform == "win32", reason="This test assumes case-sensitive variable names"
)
@pytest.mark.parametrize(
    "env,string,interpolate,expected",
    [
        # Defined in environment, with and without interpolation
        ({"b": "c"}, "a=$b", False, {"a": "$b"}),
        ({"b": "c"}, "a=$b", True, {"a": "$b"}),
        ({"b": "c"}, "a=${b}", False, {"a": "${b}"}),
        ({"b": "c"}, "a=${b}", True, {"a": "c"}),
        ({"b": "c"}, "a=${b:-d}", False, {"a": "${b:-d}"}),
        ({"b": "c"}, "a=${b:-d}", True, {"a": "c"}),
        # Defined in file
        ({}, "b=c\na=${b}", True, {"a": "c", "b": "c"}),
        # Undefined
        ({}, "a=${b}", True, {"a": ""}),
        ({}, "a=${b:-d}", True, {"a": "d"}),
        # With quotes
        ({"b": "c"}, 'a="${b}"', True, {"a": "c"}),
        ({"b": "c"}, "a='${b}'", True, {"a": "c"}),
        # With surrounding text
        ({"b": "c"}, "a=x${b}y", True, {"a": "xcy"}),
        # Self-referential
        ({"a": "b"}, "a=${a}", True, {"a": "b"}),
        ({}, "a=${a}", True, {"a": ""}),
        ({"a": "b"}, "a=${a:-c}", True, {"a": "b"}),
        ({}, "a=${a:-c}", True, {"a": "c"}),
        # Reused
        ({"b": "c"}, "a=${b}${b}", True, {"a": "cc"}),
        # Re-defined and used in file
        ({"b": "c"}, "b=d\na=${b}", True, {"a": "d", "b": "d"}),
        ({}, "a=b\na=c\nd=${a}", True, {"a": "c", "d": "c"}),
        ({}, "a=b\nc=${a}\nd=e\nc=${d}", True, {"a": "b", "c": "e", "d": "e"}),
    ],
)
def test_dotenv_values_string_io(env, string, interpolate, expected):
    with mock.patch.dict(os.environ, env, clear=True):
        stream = io.StringIO(string)
        stream.seek(0)

        result = dotenv.dotenv_values(stream=stream, interpolate=interpolate)

        assert result == expected


def test_dotenv_values_file_stream(dotenv_path):
    dotenv_path.write_text("a=b")

    with dotenv_path.open() as f:
        result = dotenv.dotenv_values(stream=f)

    assert result == {"a": "b"}


@pytest.mark.parametrize(
    "string,expected",
    [
        ("KEY= # comment", {"KEY": ""}),
        ("KEY=  # comment", {"KEY": ""}),
        ("KEY=val # comment", {"KEY": "val"}),
        ("KEY=a#b", {"KEY": "a#b"}),
        ("KEY=#novalue", {"KEY": "#novalue"}),
        ("KEY=# # comment", {"KEY": "#"}),
        ("KEY=\t# comment", {"KEY": ""}),
        ("KEY= # comment\nOTHER=val", {"KEY": "", "OTHER": "val"}),
    ],
)
def test_dotenv_values_empty_value_with_inline_comment(string, expected):
    result = dotenv.dotenv_values(stream=io.StringIO(string))

    assert result == expected


@pytest.mark.parametrize("override", [True, False])
def test_dotenv_interpolation_uses_earlier_values(override):
    stream = io.StringIO("a=1\nb=${a}\na=2\nc=${a}${b}")

    with mock.patch.dict(os.environ, {}, clear=True):
        result = DotEnv(None, stream=stream, override=override).dict()

    assert result == {"a": "2", "b": "1", "c": "21"}


@pytest.mark.parametrize("override,expected", [(True, ""), (False, "env")])
def test_dotenv_interpolation_of_key_without_value(override, expected):
    stream = io.StringIO("A\nB=${A}")

    with mock.patch.dict(os.environ, {"A": "env"}, clear=True):
        result = DotEnv(None, stream=stream, override=override).dict()

    assert result == {"A": None, "B": expected}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_dotenv_values_interpolation_is_case_sensitive_on_windows():
    with mock.patch.dict(os.environ, {"DOTENV_TEST_FOO": "env"}):
        result = dotenv.dotenv_values(stream=io.StringIO("a=${dotenv_test_foo}"))

    assert result == {"a": ""}


@pytest.mark.parametrize(
    "string,copies",
    [("", 0), ("# c", 0), ("a", 0), ("a=b\nc=$d", 0), ("a=${b}\nc=${d}", 1)],
)
def test_resolve_variables_copies_environment_at_most_once(string, copies):
    environ = mock.MagicMock()
    environ.keys.return_value = []

    with mock.patch.object(dotenv.main, "os", mock.Mock(environ=environ)):
        dotenv.dotenv_values(stream=io.StringIO(string))

    assert environ.keys.call_count == copies


@pytest.mark.parametrize("value", ["v", "${a0}"])
def test_dotenv_values_many_variables(value):
    count = 50_000
    string = "".join(f"a{i}={value}\n" for i in range(count))
    start = time.process_time()

    result = dotenv.dotenv_values(stream=io.StringIO(string))

    # Generous, since this normally takes well under a second.
    assert time.process_time() - start < 10
    assert len(result) == count
