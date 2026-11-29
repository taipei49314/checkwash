"""The supervisor must confirm group exit before publishing staged results."""
import errno
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from checkwash import large_process, large_supervisor


@pytest.fixture
def group(monkeypatch):
    tree = object.__new__(large_process.ProcessTree)
    tree.job = tree.lifetime = None
    tree.closed = False
    tree.process = Mock(pid=123)
    signals = SimpleNamespace(SIGTERM=15, SIGKILL=9)
    killpg = Mock()
    monkeypatch.setattr(large_process, "os", SimpleNamespace(killpg=killpg))
    monkeypatch.setattr(large_process, "signal", signals)
    monkeypatch.setattr(large_process, "sys", SimpleNamespace(platform="darwin"))
    return tree, killpg


def test_darwin_cleanup_waits_for_group_disappearance(group, tmp_path):
    tree, killpg = group
    denied = PermissionError(errno.EPERM, "process group is exiting")
    killpg.side_effect = [denied, denied, ProcessLookupError()]
    scratch = tmp_path / "worker"
    scratch.mkdir()
    large_supervisor._cleanup(tree, scratch, large_supervisor.time.monotonic(), False)
    assert [call.args for call in killpg.call_args_list] == [(123, 15), (123, 0), (123, 0)]
    assert tree.closed and not scratch.exists()


def test_darwin_persistent_denial_withholds_completion(group, tmp_path, monkeypatch):
    tree, killpg = group
    killpg.side_effect = PermissionError(errno.EPERM, "group still exists")
    monkeypatch.setattr(large_supervisor, "FORCE_SECONDS", 0)
    monkeypatch.setattr(large_supervisor, "CLEANUP_SECONDS", 0)
    with pytest.raises(OSError, match="descendants did not exit"):
        large_supervisor._cleanup(tree, tmp_path, large_supervisor.time.monotonic(), True)
    assert [call.args for call in killpg.call_args_list] == [(123, 0), (123, 9), (123, 9)]
    assert tree.closed and tmp_path.exists()


@pytest.mark.parametrize(("platform", "error"), [("linux", errno.EPERM), ("darwin", errno.EACCES)])
def test_unrelated_group_query_error_is_reported(group, monkeypatch, platform, error):
    tree, killpg = group
    monkeypatch.setattr(large_process.sys, "platform", platform)
    killpg.side_effect = PermissionError(error, "group query denied")
    with pytest.raises(PermissionError) as raised:
        tree.alive()
    assert raised.value.errno == error
