"""Public output, controlled deadline races and real process-tree cleanup (D-220)."""
from argparse import Namespace
import io
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from checkwash import cli, large_supervisor as sup
from checkwash.large_process import ProcessTree


@pytest.fixture
def history(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args]).decode().strip()
    git("init", "-q")
    config = tmp_path / ".checkwash" / "config.toml"
    config.parent.mkdir()
    config.write_text("[analysis]\nlarge_repository = true\n", encoding="utf-8")
    git("add", ".")
    commit = ("-c", "user.name=CheckWash", "-c", "user.email=test@example.invalid",
              "-c", "commit.gpgsign=false", "commit", "-qm", "input")
    git(*commit)
    base = git("rev-parse", "HEAD")
    (tmp_path / "README.md").write_text("example\n", encoding="utf-8")
    git("add", ".")
    git(*commit)
    return ["check", "--repo", str(tmp_path), base + "..HEAD"]


@pytest.mark.parametrize("timestamp,cancel,expected", [
    (299.999, False, 0), (300, False, 2), (301, False, 2),
    (299.999, True, 2), (300, True, 2),
])
def test_result_deadline_and_cancellation(history, tmp_path, monkeypatch, capsys, timestamp, cancel, expected):
    report = tmp_path / "coverage.json"
    report.write_bytes(b"previous contents")
    cancelled = threading.Event()
    clock = [0.0]
    monkeypatch.setattr(sup, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=time.sleep))
    def observe(event):
        if event["kind"] == "result":
            clock[0] = timestamp
            if cancel:
                cancelled.set()
        if event["kind"] == "timing":
            cancelled.set()  # a cancellation after acceptance leaves that decision in force
    def controlled(args, frozen, *, started):
        return sup._supervise(args, frozen, 0, observe, cancelled)
    monkeypatch.setattr(sup, "supervise", controlled)
    assert cli.main(history + ["--format", "json", "--coverage-report", str(report)]) == expected
    out, err = capsys.readouterr()
    if expected == 2:
        assert out == "" and report.read_bytes() == b"previous contents"
        assert ("deadline" if timestamp >= 300 else "cancelled") in err
    else:
        assert json.loads(out)["verdict"] == "pass"
        assert json.loads(report.read_bytes()) is not None


@pytest.mark.parametrize("kind", ["json", "sarif", "term", "hook-json", "ir"])
def test_failure_before_publication(history, tmp_path, monkeypatch, capsys, kind):
    report = tmp_path / "missing-report.json"
    def fail(source, target):
        assert Path(source).parent == report.parent
        raise PermissionError("destination unavailable")
    monkeypatch.setattr(sup.os, "replace", fail)
    flags = ["--format", "hook-json", "--emit-ir"] if kind == "ir" else ["--format", kind]
    expected = 0 if kind == "hook-json" else 2
    assert cli.main(history + flags + ["--coverage-report", str(report)]) == expected
    out, err = capsys.readouterr()
    assert "publication failed" in err and not report.exists()
    assert not list(tmp_path.glob(".checkwash-*"))
    if kind == "hook-json":
        assert list(json.loads(out)) == ["systemMessage"]
    else:
        assert out == ""


def test_stdout_failure_preserves_published_file(history, tmp_path, monkeypatch, capsys):
    report = tmp_path / "coverage.json"
    def fail(args, text):
        assert json.loads(report.read_text(encoding="utf-8")) is not None
        raise BrokenPipeError()
    monkeypatch.setattr(sup, "_publish_stdout", fail)
    assert cli.main(history + ["--format=json", "--coverage-report", str(report)]) == 2
    assert "transport failed" in capsys.readouterr().err
    assert json.loads(report.read_bytes()) is not None


def test_d206_alone_can_publish_complete_coverage(tmp_path, capsys):
    from test_importer_search_skip import ADDED, NOTE, commit, make_repo

    policy = b'[analysis]\nlarge_repository=true\n[gate]\non_engine_error="block"\n'
    repo, base = make_repo(tmp_path, 70, {".checkwash/config.toml": policy})
    commit(repo, {"tests/helpers.py": ADDED}, "update helper")
    report = tmp_path / "coverage.json"
    report.write_bytes(b"old")
    args = ["check", "--repo", str(repo), f"{base}..HEAD", "--format=hook-json", "--emit-ir",
            "--coverage-report", str(report)]
    assert cli.main(args) == 2
    stdout, stderr = capsys.readouterr()
    assert stdout == "" and NOTE in stderr
    assert json.loads(report.read_bytes()) is not None


def test_known_base_manifest_refusal_remains_a_hook_warning(tmp_path, capsys):
    from test_importer_search_skip import commit, make_repo

    manifest = b"#" * 1_000_001
    repo, base = make_repo(tmp_path, 0, {
        ".checkwash/config.toml": b"[analysis]\nlarge_repository=true\n",
        "pyproject.toml": manifest,
    })
    commit(repo, {"README.md": b"new documentation\n"}, "update notes")
    assert cli.main(["check", f"{base}..HEAD", "--repo", str(repo), "--format=hook-json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "decision" not in payload and "pyproject.toml" in payload["systemMessage"]


def test_required_failure_retains_earlier_optional_read_diagnostic(tmp_path, capsys):
    from test_importer_search_skip import commit, make_repo

    repo, base = make_repo(tmp_path, 0, {
        ".checkwash/config.toml": b"[analysis]\nlarge_repository=true\n",
        "uv.lock": b"#" * 1_000_001,
    })
    commit(repo, {"tests/test_large.py": b"#" * 1_000_001}, "add a large test source")
    assert cli.main(["check", f"{base}..HEAD", "--repo", str(repo), "--format=json"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and "skipped uv.lock" in err and "tests/test_large.py" in err


@pytest.mark.parametrize("outcome,staged,claimed", [
    ("complete", False, False), ("d206", False, True), ("refusal", True, True),
    ("complete", True, False), ("refusal", False, True),
])
def test_worker_must_supply_exact_requested_artifacts(tmp_path, outcome, staged, claimed):
    empty = hashlib.sha256(b"").hexdigest()
    for name in ("stdout", "stderr"):
        (tmp_path / name).write_bytes(b"")
    outputs = sup._StagedOutput(tmp_path, str(tmp_path / "destination"))
    try:
        if staged:
            outputs.prepare()
        with pytest.raises(sup.Incomplete, match="required output set"):
            outputs.validate({"outcome": outcome, "code": 0 if outcome == "complete" else 2,
                              "verdict": outcome == "complete", "stdout": empty, "stderr": empty,
                              "coverage": empty if claimed else None})
    finally:
        outputs.withdraw()


@pytest.mark.parametrize("size", [1_000_001, 2_000_001])
def test_unfinished_changed_head_and_true_size_refusal(history, tmp_path, capsys, size):
    path = tmp_path / "tests" / "test_large.py"
    path.parent.mkdir()
    path.write_bytes(b"#" * (size - 1) + b"\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "tests"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=CheckWash",
                    "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                    "commit", "-qm", "test source"], check=True)
    report = tmp_path / "report"
    report.write_bytes(b"keep")
    assert cli.main(history + ["--format=json", "--coverage-report", str(report)]) == 2
    out, _ = capsys.readouterr()
    if size > 2_000_000:
        unread = json.loads(out)["unread"]
        assert unread[0]["limit"] == 2_000_000 and unread[0]["size"] == size
    else:
        assert out == ""
    assert cli.main(history + ["--format", "hook-json"]) == 0
    hook = json.loads(capsys.readouterr().out)
    assert hook["decision"] == "block" and "tests/test_large.py" in hook["reason"]
    assert cli.main(history + ["--format=hook-json", "--emit-ir"]) == 2
    assert capsys.readouterr().out == "" and report.read_bytes() == b"keep"


@pytest.mark.parametrize("paths,classified,field", [
    ({"b", "a"}, False, "reason"), (set(), False, "reason"), (set(), True, "systemMessage"),
])
@pytest.mark.parametrize("stderr", ["missing", "closed"])
def test_hook_classification_and_diagnostic_channel(monkeypatch, capsys, paths, classified, field, stderr):
    closed = io.StringIO()
    closed.close()
    args = Namespace(command="check", format="hook-json", emit_ir=False)
    evidence = sup._Evidence()
    evidence.record({"kind": "heads", "paths": list(paths), "classified": classified})
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stderr", None if stderr == "missing" else closed)
        assert sup._publish_failure(args, evidence, "deadline") == 0
    payload = json.loads(capsys.readouterr().out)
    assert field in payload
    if paths:
        assert "'a'" in payload[field] and "1 additional" in payload[field]
    elif not classified:
        assert "classifying" in payload[field]


@pytest.mark.parametrize("channel", ["missing", "closed"])
def test_public_cli_can_publish_json_with_unavailable_stderr(tmp_path, channel):
    from test_importer_search_skip import commit, make_repo

    config = b'[analysis]\nlarge_repository=true\n[gate]\non_engine_error="unknown"\n'
    repo, base = make_repo(tmp_path, 0, {".checkwash/config.toml": config})
    commit(repo, {"README.md": b"notes"}, "update notes")
    setup = "sys.stderr=None" if channel == "missing" else "sys.stderr.close()"
    code = "import sys;from checkwash.cli import main;" + setup + ";sys.exit(main(sys.argv[1:]))"
    result = subprocess.run([sys.executable, "-B", "-c", code, "check", f"{base}..HEAD",
                             "--repo", str(repo), "--format=json"], capture_output=True, timeout=30,
                            env={**os.environ, "PYTHONPATH": str(Path(cli.__file__).resolve().parents[1])})
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["verdict"] == "pass" and "on_engine_error" in str(payload["config_errors"])


def test_real_worker_and_git_descendant_cleanup(tmp_path, monkeypatch):
    worker = ("import subprocess,sys,time; sys.stdin.readline(); "
              "p=subprocess.Popen(['git','hash-object','--stdin'],stdin=subprocess.PIPE,"
              "stdout=subprocess.DEVNULL); print(p.pid,flush=True); time.sleep(90)")
    tree = ProcessTree([sys.executable, "-I", "-c", worker])
    scratch = tmp_path / "private"
    scratch.mkdir()
    try:
        tree.process.stdin.write(b"go\n")
        tree.process.stdin.flush()
        assert int(tree.process.stdout.readline()) > 0
        assert tree.alive()
        monkeypatch.setattr(sup, "FORCE_SECONDS", 0.15)
        sup._cleanup(tree, scratch, time.monotonic(), False)
        assert tree.process.poll() is not None and not scratch.exists()
    finally:
        if tree.process.poll() is None:
            tree.stop(True)
            tree.process.wait(timeout=5)
            tree.close()


def test_cleanup_query_failure_withholds_coverage_and_attempts_forced_cleanup(history, tmp_path, monkeypatch, capsys):
    scratch = tmp_path / "private-analysis"
    scratch.mkdir()
    monkeypatch.setattr(sup, "_scratch_dir", lambda repo: scratch)
    def unavailable(tree):
        raise OSError("membership query unavailable")
    monkeypatch.setattr(ProcessTree, "alive", unavailable)
    attempts = []
    original = ProcessTree.abandon
    def abandon(tree):
        attempts.append(tree.process.pid)
        original(tree)
    monkeypatch.setattr(ProcessTree, "abandon", abandon)
    report = tmp_path / "coverage"
    report.write_bytes(b"prior report")
    assert cli.main(history + ["--format=json", "--coverage-report", str(report)]) == 2
    out, err = capsys.readouterr()
    assert out == "" and "cleanup failed" in err and str(scratch) in err
    assert attempts and report.read_bytes() == b"prior report"


def test_scratch_skips_repository_temp_directory(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(sup.tempfile, "tempdir", str(repo))
    monkeypatch.setenv("TMPDIR", str(repo))
    monkeypatch.setenv("TEMP", str(tmp_path))
    scratch = sup._scratch_dir(repo)
    try:
        assert scratch.parent == tmp_path and not list(repo.iterdir())
    finally:
        scratch.rmdir()


def test_cleanup_wait_stops_at_each_configured_boundary(monkeypatch):
    clock = [4.999]
    stops = []
    def advance(seconds):
        clock[0] += seconds
    monkeypatch.setattr(sup, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=advance))
    tree = SimpleNamespace(alive=lambda: True, stop=lambda force: stops.append((force, clock[0])),
                           abandon=lambda: stops.append(("end", clock[0])))
    with pytest.raises(OSError, match="did not exit"):
        sup._cleanup(tree, None, 0, False)
    assert stops == [(False, 4.999), (True, 5.0), ("end", 15.0)]


def test_range_date_survives_retry_across_midnight(monkeypatch):
    dates = iter(["day-one", "day-two"])
    monkeypatch.setattr(cli, "_today", lambda: next(dates))
    args = Namespace(_large_analysis=object())
    assert cli._analysis_date(args) == cli._analysis_date(args) == "day-one"
    assert cli._analysis_date(Namespace()) == "day-two"


def test_short_machine_write_is_completed_or_fails(monkeypatch):
    class Sink(io.StringIO):
        remaining = 3
        def write(self, data):
            size = min(len(data), self.remaining, 1)
            self.remaining -= size
            return super().write(data[:size])
    sink = Sink()
    args = Namespace(format="json", emit_ir=False)
    monkeypatch.setattr(sys, "stdout", sink)
    sup._publish_stdout(args, "ab")
    assert sink.getvalue() == "ab"
    with pytest.raises(OSError, match="progress"):
        sup._publish_stdout(args, "cd")
    assert sink.getvalue() == "abc"


def test_abrupt_supervisor_exit_also_stops_worker_and_git(tmp_path):
    source = str(Path(cli.__file__).resolve().parents[1])
    worker = """import json,os,subprocess,sys,time
from checkwash.large_process import guard_worker
guard = guard_worker(json.loads(sys.stdin.readline()))
git = subprocess.Popen(['git','hash-object','--stdin'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
print(os.getpid(),git.pid,flush=True)
time.sleep(30)
"""
    owner = """import json,os,sys
from checkwash.large_process import ProcessTree
tree=ProcessTree([sys.executable,'-B','-c',sys.argv[1]])
tree.process.stdin.write((json.dumps(tree.guard_fd)+'\\n').encode())
tree.process.stdin.flush()
print(tree.process.stdout.readline().decode().strip(),flush=True)
os._exit(0)
"""
    result = subprocess.run([sys.executable, "-B", "-c", owner, worker], capture_output=True,
                            env={**os.environ, "PYTHONPATH": source}, cwd=tmp_path, timeout=15, check=True)
    pids = list(map(int, result.stdout.split()))
    assert len(pids) == 2
    if os.name == "nt":
        import ctypes as c
        from ctypes import wintypes as w
        api = c.WinDLL("kernel32", use_last_error=True)
        api.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        api.OpenProcess.restype = w.HANDLE
        api.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
        api.CloseHandle.argtypes = [w.HANDLE]
        for pid in pids:
            handle = api.OpenProcess(0x100000, False, pid)
            if handle:
                try:
                    assert api.WaitForSingleObject(handle, 5000) == 0
                finally:
                    api.CloseHandle(handle)
            else:
                assert c.get_last_error() == 87  # process already reaped
    else:
        end = time.monotonic() + 5
        for pid in pids:
            while True:
                state = subprocess.run(["ps", "-p", str(pid), "-o", "stat="],
                                       capture_output=True, check=False).stdout.strip()
                if not state or state.startswith(b"Z"):
                    break
                assert time.monotonic() < end, f"process {pid} still running as {state!r}"
                time.sleep(0.05)
