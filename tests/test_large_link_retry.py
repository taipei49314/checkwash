"""D-220's retry is limited to the proved common set of inert Git links."""

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys

import pytest

from checkwash.change import EngineError
from checkwash.config import Config
from checkwash.gitio import large_links
from checkwash.gitio.link_evidence import LinkRefusal, refused_by
from checkwash.gitio.snapshot import GitSnapshot, LinkedTreeView


def git(repo, *args, data=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=data, check=True, capture_output=True).stdout


def stage(repo, files):
    records = []
    for path, (mode, body) in files.items():
        oid = git(repo, "hash-object", "-w", "--stdin", data=body).strip()
        records.append(mode + b" " + oid + b"\t" + path.encode() + b"\0")
    git(repo, "update-index", "-z", "--index-info", data=b"".join(records))


def pair(root, files, head_files=None):
    repo = root / "source"
    repo.mkdir()
    git(repo, "init", "--quiet")
    git(repo, "config", "user.name", "fixture")
    git(repo, "config", "user.email", "fixture@invalid")
    git(repo, "config", "commit.gpgsign", "false")
    stages = []
    for label, side in (("base", files), ("head", head_files or {})):
        stage(repo, side)
        git(repo, "commit", "--quiet", "--allow-empty", "-m", label)
        oid = git(repo, "rev-parse", "HEAD").strip().decode()
        stages.append(GitSnapshot(repo, oid, side=label, resolved=oid))
    scratch = root / "private"
    scratch.mkdir()
    return (*stages, scratch)


def data(body=b"certificate data"):
    return b"100644", body


def link(target):
    return b"120000", target.encode()


def prepare(base, head, scratch, *paths, **kwargs):
    error = refused_by(EngineError("ordinary link refusal"), *(
        LinkRefusal("head", p, p, "collection") for p in paths))
    return large_links.prepare_link_retry(error, base, head, Config(), scratch, **kwargs)


def test_private_tree_matches_ordinary_copy_and_keeps_original_objects(tmp_path):
    files = {"data/origin/ca.crt": data(), "archive/source.crt": data(b"other"),
             "test-data/root": link("../data/origin"), "preview.crt": link("archive/source.crt"),
             "tests/test_total.py": data(b"def test_total():\n    assert 1 == 1\n")}
    changed = {"tests/test_total.py": data(b"def test_total():\n    assert 2 == 2\n")}
    base, head, scratch = pair(tmp_path, files, changed)
    with pytest.raises(EngineError) as refused:
        head.read_many(["test-data/root"])
    before = git(head.repo, "count-objects", "-v")
    retry = large_links.prepare_link_retry(refused.value, base, head, Config(), scratch)
    assert list(retry.aliases.items()) == [("preview.crt", "archive/source.crt"), ("test-data/root", "data/origin")]
    assert git(head.repo, "count-objects", "-v") == before
    assert git(head.repo, "cat-file", "-p", f"{head._rev()}:test-data/root") == b"../data/origin"
    ordinary = tmp_path / "ordinary"
    ordinary.mkdir()
    del files["test-data/root"], files["preview.crt"]
    files.update({"test-data/root/ca.crt": data(), "preview.crt": data(b"other")})
    plain_base, plain_head, _ = pair(ordinary, files, changed)
    for view, plain in ((retry.base, plain_base), (retry.head, plain_head)):
        assert git(retry.repo, "rev-parse", f"{view}^{{tree}}") == git(plain.repo, "rev-parse", f"{plain._rev()}^{{tree}}")


def test_unresolved_causes_cover_each_side_and_an_ordinary_success_does_not_build(tmp_path):
    base, head, scratch = pair(tmp_path, {"readme.txt": data(), "preview.txt": link("readme.txt"),
                                        "not-data.py": link("readme.txt")})
    assert large_links.prepare_link_retry(EngineError("preview.txt (a symlink)"), base, head, Config(), scratch) is None
    assert prepare(base, head, scratch, "preview.txt", "not-data.py") is None
    assert list(scratch.iterdir()) == []
    # #551 can complete its own read; only a different, still-unsatisfied
    # consumer survives settle(), even though the user sees the first error.
    view = LinkedTreeView(head, base)
    with pytest.raises(EngineError) as first:
        head.read_many(["preview.txt"])
    view._refusal = first.value
    head._link_asks.clear()
    assert view.settle() is None
    base.read("preview.txt/child")
    with pytest.raises(EngineError) as last:
        view.settle()
    assert last.value.link_refusals == (LinkRefusal("base", "preview.txt/child", "preview.txt", "unresolved read"),)


@pytest.mark.parametrize("path,entry", [
    ("data/conftest.py", data(b"")),
    ("data/entry.crt", (b"100755", b"data")),
    ("data/entry.crt", data(b"#!/bin/sh\n")),
    ("data/entry.crt", link("../other.crt")),
    ("conftest.py", data(b"def pytest_collect_file(path, parent):\n    return None\n")),
    ("pytest.ini", data(b"[pytest]\npython_files = *.crt\n")),
    ("package.json", data(b'{"jest":{"testMatch":["**/*.crt"]}}')),
    ("tests/test_module.py", data(b"import visible\n")),
])
def test_qualifies_contents_collection_imports_and_entry_points_on_both_sides(tmp_path, path, entry):
    files = {"data/ca.crt": data(), "visible": link("data"), "other.crt": data()}
    change_target = path.startswith("data/")
    if change_target:
        files[path] = entry
    base, head, scratch = pair(tmp_path, files, {} if change_target else {path: entry})
    assert prepare(base, head, scratch, "visible") is None


def test_required_alias_must_cover_original_policy_paths(tmp_path):
    base, head, scratch = pair(tmp_path, {"data/info.txt": data(), "copy": link("data")})
    assert prepare(base, head, scratch, "copy", policy_paths=["copy/info.txt"]) is None


def test_unrelated_collection_and_an_ordinary_js_module_do_not_preclude_data_links(tmp_path):
    files = {"data/ca.crt": data(), "copy.crt": link("data/ca.crt"),
             "ui/package.json": data(b'{"name":"ui","scripts":{"test":"node --test"}}'),
             "ui/render.js": data(b"import {scale} from './scale.js'; export const box = scale(3);"),
             "example/conftest.py": data(b"def pytest_collect_file(path, parent):\n    return None\n")}
    base, head, scratch = pair(tmp_path, files)
    assert prepare(base, head, scratch, "copy.crt").aliases == {"copy.crt": "data/ca.crt"}


@pytest.mark.parametrize("path,body", [
    ("ui/config.js", b"import data from '../copy.crt';"),
    ("ui/config.js", b"const module = require(config.path);"),
    ("scripts/check.sh", b"sh copy.crt\n"),
    ("plugin/test_loader.py", b"pytest_plugins = ['custom_collector']"),
])
def test_explicit_imports_execution_and_collection_plugins_preclude_the_affected_view(tmp_path, path, body):
    files = {"data.crt": data(), "copy.crt": link("data.crt"), path: data(body)}
    base, head, scratch = pair(tmp_path, files)
    assert prepare(base, head, scratch, "copy.crt") is None


def test_quoted_alias_in_base_runner_precludes_link_retry(tmp_path):
    files = {"resources/ca.crt": data(), "preview copy.crt": link("resources/ca.crt"),
             "scripts/check.sh": data(b"sh 'preview copy.crt'\n")}
    base, head, scratch = pair(tmp_path, files, {"scripts/check.sh": data(b"")})
    assert prepare(base, head, scratch, "preview copy.crt") is None


def test_quoted_descendant_in_head_package_script_precludes_link_retry(tmp_path):
    files = {"resources/root anchor.crt": data(), "preview": link("resources")}
    package = {"scripts": {"start": 'sh "resources/root anchor.crt"'}}
    base, head, scratch = pair(tmp_path, files, {"package.json": data(json.dumps(package).encode())})
    assert prepare(base, head, scratch, "preview") is None


def test_unrelated_quoted_entry_keeps_ordinary_data_link_eligible(tmp_path):
    files = {"resource files/ca.crt": data(), "copy.crt": link("resource files/ca.crt"),
             "scripts/check.sh": data(b"sh 'scripts/other command.sh'\n"),
             "scripts/other command.sh": data(b"")}
    base, head, scratch = pair(tmp_path, files)
    assert prepare(base, head, scratch, "copy.crt").aliases == {"copy.crt": "resource files/ca.crt"}


def test_spaced_data_paths_remain_eligible_without_entry_controls(tmp_path):
    files = {"resources/root anchor.crt": data(), "preview copy.crt": link("resources/root anchor.crt")}
    base, head, scratch = pair(tmp_path, files)
    assert prepare(base, head, scratch, "preview copy.crt").aliases == {"preview copy.crt": "resources/root anchor.crt"}


def test_entire_set_and_per_side_limits_are_inclusive(tmp_path, monkeypatch):
    files = {"data/ca.crt": data(), "p/one": link("../data"), "p/two": link("../data")}
    base, head, scratch = pair(tmp_path, files, {"head-unique/another.txt": data()})
    monkeypatch.setattr(large_links, "MAX_COMMON_LINKS", 2)
    monkeypatch.setattr(large_links, "MAX_LEAF_NAMES", 2)
    monkeypatch.setattr(large_links, "MAX_REBUILT_DIRECTORIES", 2)
    monkeypatch.setattr(large_links, "MAX_INVENTORY_PATHS", 5)
    result = prepare(base, head, scratch, "p/two")
    assert list(result.aliases) == ["p/one", "p/two"]
    for name, below in [("MAX_COMMON_LINKS", 1), ("MAX_LEAF_NAMES", 1),
                        ("MAX_REBUILT_DIRECTORIES", 1), ("MAX_INVENTORY_PATHS", 4)]:
        with monkeypatch.context() as m:
            m.setattr(large_links, name, below)
            assert prepare(base, head, scratch, "p/one") is None


def test_collision_prevents_joint_view(tmp_path):
    base, head, scratch = pair(tmp_path, {"x.crt": data(), "data/read.crt": data(),
                                        "COPY": link("data"), "copy": link("data")})
    assert prepare(base, head, scratch, "copy") is None


@pytest.mark.parametrize("irrelevant", ["aa-unqualified", "zz-unqualified"])
@pytest.mark.parametrize("disqualifier", ["z.py", "z.crt"])
def test_only_proven_candidates_spend_the_leaf_allowance(tmp_path, monkeypatch, irrelevant, disqualifier):
    monkeypatch.setattr(large_links, "MAX_LEAF_NAMES", 1)
    files = {"required.crt": link("ca.crt"), "ca.crt": data(),
             irrelevant: link("resources"), "resources/a.crt": data(), "resources/b.crt": data(),
             "resources/" + disqualifier: data(b"#!/bin/sh\n")}
    base, head, scratch = pair(tmp_path, files)
    result = prepare(base, head, scratch, "required.crt")
    assert result.aliases == {"required.crt": "ca.crt"}
    assert git(result.repo, "ls-tree", result.head, "--", irrelevant).startswith(b"120000 blob ")


def test_private_build_failure_is_distinct_from_original_source_failure(tmp_path, monkeypatch):
    base, head, scratch = pair(tmp_path, {"data.crt": data(), "copy.crt": link("data.crt")})
    with pytest.raises(large_links.LinkBuildError):
        prepare(base, head, scratch / "missing", "copy.crt")
    def source_failed(*_args, **_kwargs):
        raise EngineError("original Git input I/O failure")
    monkeypatch.setattr(large_links, "_run", source_failed)
    with pytest.raises(EngineError, match="original Git input I/O failure") as cause:
        prepare(base, head, scratch, "copy.crt")
    assert not isinstance(cause.value, large_links.LinkBuildError)


def test_enabled_range_retries_only_the_unresolved_collection_and_preserves_commit_labels(tmp_path):
    files = {"src/billing.py": data(b"def total():\n    return 1\n"),
             "tests/test_billing.py": data(b"from src.billing import total\n\ndef test_total():\n    assert total() == 2\n"),
             "tests/certs/data/ca.crt": data(), "tests/certs/visible": link("data")}
    changed = {"tests/src/billing.py": data(b"def total():\n    return 2\n")}
    cases = {}
    for label in ("off", "on", "copy"):
        tree = tmp_path / label
        tree.mkdir()
        inputs = {**files, ".checkwash/config.toml": data(b"[analysis]\nlarge_repository = " +
                                                         (b"false" if label == "off" else b"true") + b"\n")}
        if label == "copy":
            del inputs["tests/certs/visible"]
            inputs["tests/certs/visible/ca.crt"] = files["tests/certs/data/ca.crt"]
        base, head, _ = pair(tree, inputs, changed)
        env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"), "PYTHONUTF8": "1"}
        result = subprocess.run([sys.executable, "-B", "-m", "checkwash", "check", "HEAD^..HEAD", "--format",
                                 "json", "--repo", str(head.repo)], env=env, capture_output=True, timeout=90)
        if label == "off":
            assert result.returncode == 2 and b"symlink" in result.stderr
        else:
            assert result.returncode == 1, result.stderr
            report = json.loads(result.stdout)
            assert base._rev().startswith(report["run"].pop("base"))
            assert head._rev().startswith(report["run"].pop("head"))
            cases[label] = report
    assert cases["on"] == cases["copy"]


def test_same_range_requires_larger_source_a_link_retry_and_more_standin_steps(tmp_path, monkeypatch):
    from checkwash import cli, large_worker
    from checkwash.frontends.python import standin_installations
    from checkwash.large_analysis import RangeAnalysis

    # Keep the source limit real. Only the ordinary step boundary is reduced
    # so this test can observe an actual trace cross it in a small repository.
    monkeypatch.setattr(standin_installations, "_MAX_ANALYSIS_STEPS", 2)
    initial = {
        ".checkwash/config.toml": data(b"[analysis]\nlarge_repository = true\n"),
        "src/billing.py": data(b"def total():\n    return 1\n"),
        "tests/test_billing.py": data(b"from src.billing import total\n\ndef test_total():\n    assert total() == 2\n"),
        "app/__init__.py": data(b""), "app/billing.py": data(b"def total():\n    return 1\n"),
        "tests/test_total.py": data(b"import app.billing as billing\n"
                                    b"def test_total():\n    assert billing.total() == 3\n"),
        "tests/certs/data/ca.crt": data(), "golden/report.snap": data(b"old"),
    }
    changed = {"tests/src/billing.py": data(b"def total():\n    return 2\n"),
               "golden/report.snap": data(b"x" * 1_000_001),
               "tests/test_total.py": data(b"import app.billing as billing\n"
                                           b"def test_total():\n    billing.total = lambda: 3\n"
                                           b"    assert billing.total() == 3\n")}
    results = {}
    for name in ("link", "copy"):
        root = tmp_path / name
        root.mkdir()
        extras = ({"tests/certs/visible": link("data")} if name == "link"
                  else {"tests/certs/visible/ca.crt": data()})
        base, head, scratch = pair(root, {**initial, **extras}, changed)
        args = cli.build_parser().parse_args(["check", "HEAD^..HEAD", "--repo", str(base.repo), "--format", "json"])
        events = []
        out, err = StringIO(), StringIO()
        with RangeAnalysis(base._rev(), head._rev(), events.append) as state, redirect_stdout(out), redirect_stderr(err):
            code = large_worker._run(args, (base._rev(), head._rev(), None), state, scratch, events.append, (out, err))
        assert code == 1, (err.getvalue(), events)
        assert state.summary()["outstanding"] == 0
        report = json.loads(out.getvalue())
        assert base._rev().startswith(report["run"].pop("base")) and head._rev().startswith(report["run"].pop("head"))
        results[name] = report
        closed = {event["use"] for event in events if event["kind"] == "close"}
        assert {"snapshot change evidence", "stand-in execution"} <= closed
        retries = [i for i, event in enumerate(events) if event["kind"] == "link_retry"]
        if name == "link":
            assert len(retries) == 1
            assert any(e["kind"] == "open" and e["use"] == "snapshot change evidence" for e in events[:retries[0]])
            assert any(e["kind"] == "close" and e["use"] == "snapshot change evidence" for e in events[retries[0]:])
        else:
            assert retries == []
    assert results["link"] == results["copy"]
