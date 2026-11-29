"""The range budget comes from the effective base. The finding judges the diff."""
import json
import subprocess

import pytest

from checkwash.cli import main
from checkwash.config import load_config


ON = "[analysis]\nlarge_repository = true\n"
OFF = "[analysis]\nlarge_repository = false\n"
WRONG = '[analysis]\nlarge_repository = "true"\n'


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args]).decode().strip()


def commit(repo, policies):
    for dirname, contents in policies.items():
        path = repo / dirname / "config.toml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=D-220", "-c", "user.email=review@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "policy")
    return git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize("before,after,level,enabled", [
    ({}, {".checkwash": ON}, "critical", False),
    ({}, {".greenwash": ON}, "critical", False),
    ({}, {".checkwash": WRONG}, "warn", False),
    ({".greenwash": OFF}, {".checkwash": ON}, "critical", False),
    ({".greenwash": ON}, {".checkwash": ON}, "warn", True),
    ({".greenwash": ON}, {".checkwash": OFF}, "warn", True),
    ({".greenwash": ON}, {".checkwash": WRONG}, "critical", True),
    ({".checkwash": OFF}, {".greenwash": ON}, "warn", False),
    ({".checkwash": ON}, {".checkwash": OFF}, "critical", True),
])
def test_transition(tmp_path, capsys, monkeypatch, before, after, level, enabled):
    from checkwash import large_supervisor

    observed = []
    original = large_supervisor.supervise
    def capture(*args, **kwargs):
        observed.append(True)
        return original(*args, **kwargs)
    monkeypatch.setattr(large_supervisor, "supervise", capture)
    git(tmp_path, "init", "-q")
    left = commit(tmp_path, before)
    right = commit(tmp_path, after)
    code = main(["check", "--repo", str(tmp_path), f"{left}..{right}", "--format=json"])
    out, err = capsys.readouterr()
    assert code == (1 if level == "critical" else 0), err
    finding, = [f for f in json.loads(out)["findings"] if f["rule"] == "GUARDRAIL_TOUCHED"]
    assert finding["severity"] == level
    assert bool(observed) == enabled
    assert "must be a boolean" not in err


def test_wrong_type_in_selected_base_is_diagnostic(tmp_path, capsys):
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, {".checkwash": WRONG})
    head = commit(tmp_path, {})
    assert main(["check", f"{base}..{head}", "--repo", str(tmp_path), "--format=json"]) == 0
    out, err = capsys.readouterr()
    assert "analysis.large_repository" in err
    assert "analysis.large_repository" in str(json.loads(out)["config_errors"])
    assert load_config(WRONG.encode())[0].large_repository is False


def test_merge_base_controls_activation(tmp_path, monkeypatch, capsys):
    from checkwash import large_supervisor

    def unexpected(*args, **kwargs):
        pytest.fail("branch tip must not enable the merge-base range")
    monkeypatch.setattr(large_supervisor, "supervise", unexpected)
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, {})
    tip = commit(tmp_path, {".checkwash": ON})
    git(tmp_path, "checkout", "--detach", "-q", base)
    (tmp_path / "README.md").write_text("document\n", encoding="utf-8")
    head = commit(tmp_path, {})
    assert main(["check", f"{tip}...{head}", "--repo", str(tmp_path), "--format=json"]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "pass"
