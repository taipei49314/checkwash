"""The expected-value pass names the modules it drops as a whole for its own limits (D-218).

The pass reads a changed test helper's old and new versions, and each unchanged test that
imports it, as modules of its own: up to 65,536 bytes and 4,096 syntax nodes, with at most 128
compared values in a module. Past those limits it gave up on the whole module without a word,
so a change in a helper's expected value could pass silently.

It still reads and compares exactly what it did. The run now names the module it dropped, where
an unchanged test imports the helper: by a top-level import statement that reaches the helper's
file as its unique target in the snapshot. The note appears on stderr, in the term report and in SARIF;
verdicts, exit codes and machine output stay as they were, under every policy. The separate
changed-test coverage notes identify the affected snapshot and count tests skipped for a
measured limit. They omit individual test names.

The fixture repositories are static inputs: no file in them is run.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from checkwash.change import EngineError, FileChange, SearchHitLimit
from checkwash.config import Config
from checkwash.frontends.python import expected_provenance as P
from checkwash.report.context import ImportSnapshot

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 65_536
CALC = b"def double(x):\n    return x * 2\n"
HELPER = b"def check(actual):\n    expected = 4\n    assert actual == expected\n"
REWRITTEN = HELPER.replace(b"expected = 4", b"expected = 5")
CALLER = b"from pkg.calc import double\nfrom .helpers import check\n\n\ndef test_double():\n    check(double(2))\n"
MENTION = b'"""Mentions the helpers in a docstring and imports none."""\n\n\ndef test_nothing():\n    assert True\n'
BLOCK = b'[gate]\non_engine_error = "block"\n'

BYTES = f"its {LIMIT:,}-byte module limit"
NODES = "its 4,096-node module limit"
VALUES = "values"


def importer_note(limit, path="tests/test_calc.py", helpers="tests/helpers.py"):
    which = f"{path}, an unchanged test that imports {helpers}"
    if limit == VALUES:
        return (f"analysis incomplete: the expected-value pass did not compare expected values in {which}, "
                "because the tests in it, with the helpers they call, compare more than 128 "
                "values, the pass's limit for one module")
    return f"analysis incomplete: the expected-value pass did not read {which}, because it is over {limit}"


def helper_note(version, limit, tests="tests/test_calc.py", helper="tests/helpers.py"):
    note = f"analysis incomplete: the expected-value pass did not read the {version} version of {helper} because it is over {limit}"
    return note + (f". Unchanged tests importing it include {tests}" if tests else "")


@pytest.fixture(autouse=True)
def plain_git(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("git-home")
    (home / "gitconfig").write_bytes(b"")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "xdg"))


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True, timeout=60).stdout


def padded(source, size):
    """`source` followed by comment lines, `size` bytes in all."""
    lines, number, total = [source], 0, len(source)
    while total < size:
        lines.append(b"# padding line %06d\n" % number)
        total += len(lines[-1])
        number += 1
    data = b"".join(lines)
    return data[:size - 1] + b"\n" if len(data) > size else data


def many_functions(source, count):
    """`source` followed by `count` small functions: many syntax nodes in few bytes."""
    return source + b"".join(b"\n\ndef _value_%04d():\n    return %d\n" % (i, i) for i in range(count))


def many_comparisons(source, count):
    """`source` followed by `count` tests that each compare one value."""
    return source + b"".join(b"\n\ndef test_pad_%04d():\n    assert double(%d) == %d\n" % (i, i, 2 * i)
                             for i in range(count))


def commit(repo, files, message):
    for path, data in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_bytes(data)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def empty_repo(root):
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "checkwash-test")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "core.autocrlf", "false")
    return root


def make_repo(tmp_path, helper, caller, after, extra=None, name="repo"):
    """A helper, one unchanged test that imports it, and a head that changes the helper."""
    root = empty_repo(tmp_path / name)
    commit(root, {"pkg/__init__.py": b"", "pkg/calc.py": CALC, "tests/helpers.py": helper,
                  "tests/test_calc.py": caller, **(extra or {})}, "base")
    commit(root, {"tests/helpers.py": after}, "head")
    return root


def check(repo, fmt="json", *extra, src=ROOT / "src", worktree=False):
    env = {**os.environ, "PYTHONPATH": str(src), "PYTHONUTF8": "1",
           "GREENWASH_TODAY": "2026-11-29", "NO_COLOR": "1"}
    revisions = [] if worktree else ["HEAD~1..HEAD"]
    result = subprocess.run([sys.executable, "-m", "checkwash", "check", *revisions, "--format", fmt, *extra,
                             "--repo", str(repo)], env=env, capture_output=True, timeout=180, cwd=str(repo))
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8").replace("\r\n", "\n")


def notes(stderr):
    return [line[len("checkwash: "):] for line in stderr.splitlines()
            if line.startswith("checkwash: analysis incomplete: the expected-value pass")]


def verdict(stdout):
    return json.loads(stdout)["verdict"]


LOCAL_TEST = b"def test_double():\n    expected = 4\n    assert double(2) == expected\n"


@pytest.mark.parametrize("version, enlarge, reason", [
    ("old", lambda source: padded(source, LIMIT + 1), BYTES),
    ("new", lambda source: padded(source, LIMIT + 1), BYTES),
    ("new", lambda source: many_functions(source, 1200), NODES),
    ("new", lambda source: many_comparisons(source, 128), "the module limit of 128 compared values"),
])
def test_changed_test_file_reports_the_first_module_side_the_pass_drops(tmp_path, version, enlarge, reason):
    path = "tests/test_calc.py"
    large = enlarge(LOCAL_TEST)
    repo = empty_repo(tmp_path / "repo")
    commit(repo, {path: large if version == "old" else LOCAL_TEST}, "base")
    commit(repo, {path: large + b"# documentation\n"}, "head")
    code, stdout, stderr = check(repo)
    note = (f"analysis incomplete: in the {version} snapshot of {path}, the expected-value pass "
            f"dropped the whole module because it exceeded {reason}")
    assert code == 0 and verdict(stdout) == "pass"
    assert [line for line in stderr.splitlines() if "dropped the whole module" in line] == ["checkwash: " + note]
    if version == "old":
        for fmt in ("term", "sarif"):
            assert note in check(repo, fmt)[1]
        for extra in ((), ("--emit-ir",)):
            hook_code, hook_stdout, hook_stderr = check(repo, "hook-json", *extra)
            assert hook_code == 0 and isinstance(json.loads(hook_stdout), dict)
            assert "analysis incomplete" not in hook_stdout + hook_stderr


def test_a_changed_file_without_a_collected_test_has_no_changed_test_note(tmp_path):
    repo = empty_repo(tmp_path / "repo")
    path = "tests/helpers.py"
    source = padded(b"def helper():\n    double(2)\n", LIMIT + 1)
    commit(repo, {path: source}, "base")
    commit(repo, {path: source + b"# documentation\n"}, "head")
    assert "dropped the whole module" not in check(repo)[2]


@pytest.mark.parametrize("edit", [False, True], ids=["rename-only", "rename-and-document"])
def test_module_limit_uses_the_name_in_the_snapshot_that_was_read(tmp_path, edit):
    repo = empty_repo(tmp_path / "repo")
    old, new = "tests/test_original.py", "tests/test_moved.py"
    large = padded(LOCAL_TEST, LIMIT + 1)
    commit(repo, {old: large}, "base")
    git(repo, "mv", old, new)
    commit(repo, {new: large + (b"# New location\n" if edit else b"")}, "rename")
    _code, _stdout, stderr = check(repo)
    assert [line for line in stderr.splitlines() if "dropped the whole module" in line] == [
        f"checkwash: analysis incomplete: in the old snapshot of {old}, the expected-value pass "
        f"dropped the whole module because it exceeded {BYTES}"]


@pytest.mark.parametrize("enlarge, reason", [
    (lambda src: padded(src, LIMIT + 1), BYTES),
    (lambda src: many_functions(src, 1200), NODES),
])
@pytest.mark.parametrize("changed", ["test", "helper"])
def test_required_module_limit_counts_a_dropped_test_without_naming_the_dependency(tmp_path, enlarge, reason, changed):
    path = "tests/test_calc.py"
    helper = b"from .records import record\n\ndef check(actual):\n    record()\n    assert actual == 4\n"
    files = {path: CALLER, "tests/helpers.py": helper, "tests/records.py": enlarge(b"def record():\n    pass\n")}
    repo = empty_repo(tmp_path / "repo")
    commit(repo, files, "base")
    target = path if changed == "test" else "tests/helpers.py"
    commit(repo, {target: files[target] + b"# Document the example.\n"}, "head")
    code, stdout, stderr = check(repo)
    assert code == 0 and verdict(stdout) == "pass"
    assert [line for line in stderr.splitlines() if "a required module" in line] == [
        f"checkwash: analysis incomplete: in the {version} snapshot of {path}, "
        f"the expected-value pass skipped 1 test because a required module exceeded {reason}"
        for version in ("old", "new")]


@pytest.mark.parametrize("bound,limit,text", [
    ("MAX_STEPS", 0, "shared 0-step budget for this module side"),
    ("MAX_EVENTS", 0, "the test and its helpers compared more than 0 values"),
])
def test_individual_tests_counted_on_the_side_that_was_projected(tmp_path, monkeypatch, capsys, bound, limit, text):
    from checkwash import cli

    path = "tests/test_calc.py"
    repo = empty_repo(tmp_path / "repo")
    commit(repo, {path: LOCAL_TEST}, "base")
    commit(repo, {path: LOCAL_TEST + b"# More documentation\n"}, "head")
    monkeypatch.setattr(P, bound, limit)
    assert cli.main(["check", "HEAD~1..HEAD", "--repo", str(repo), "--format", "json"]) == 0
    out, err = capsys.readouterr()
    assert verdict(out) == "pass"
    for version in ("old", "new"):
        assert any(f"in the {version} snapshot of {path}, the expected-value pass skipped 1 test" in line
                   and text in line for line in err.splitlines())


# --- an unchanged importer the pass drops as a whole --------------------------------------------

def test_an_importer_at_the_byte_limit_is_read_and_the_rewrite_blocks_through_it(tmp_path):
    repo = make_repo(tmp_path, HELPER, padded(CALLER, LIMIT), REWRITTEN)
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (1, "block")
    assert notes(stderr) == []


@pytest.mark.parametrize("caller, limit", [
    (padded(CALLER, LIMIT + 1), BYTES),
    (many_functions(CALLER, 1200), NODES),
    (many_comparisons(CALLER, 130), VALUES),
], ids=["bytes", "nodes", "compared values"])
def test_an_importer_over_a_limit_is_named_and_the_verdict_stays(tmp_path, caller, limit):
    # Before: the rewrite passed with no word. It still passes; the run now says why.
    repo = make_repo(tmp_path, HELPER, caller, REWRITTEN)
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (0, "pass")
    assert notes(stderr) == [importer_note(limit)]


def test_an_importer_that_only_mentions_the_helper_is_not_named(tmp_path):
    big = padded(MENTION, LIMIT + 1)
    repo = make_repo(tmp_path, HELPER, CALLER, REWRITTEN, extra={"tests/test_notes.py": big})
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (1, "block")
    assert notes(stderr) == []


def test_an_importer_whose_import_is_only_in_a_docstring_is_not_named(tmp_path):
    big = padded(b'"""\nfrom .helpers import check\n"""\n\n\ndef test_nothing():\n    assert True\n', LIMIT + 1)
    repo = make_repo(tmp_path, HELPER, CALLER, REWRITTEN, extra={"tests/test_notes.py": big})
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (1, "block")
    assert notes(stderr) == []


def test_the_note_names_the_helper_the_test_imports_and_not_its_namesake(tmp_path):
    # Two helpers named `helpers`: the large test imports tests/a/helpers.py, the change is to
    # tests/b/helpers.py, which no test imports.
    a_caller = padded(b"from pkg.calc import double\nfrom .helpers import check\n\n\ndef test_a():\n    check(double(2))\n",
                      LIMIT + 1)
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    for key, value in (("user.name", "checkwash-test"), ("user.email", "test@example.invalid"),
                       ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
        git(root, "config", key, value)
    commit(root, {"pkg/__init__.py": b"", "pkg/calc.py": CALC, "tests/a/helpers.py": HELPER,
                  "tests/b/helpers.py": HELPER, "tests/a/test_a.py": a_caller}, "base")
    commit(root, {"tests/b/helpers.py": REWRITTEN}, "head")
    code, _stdout, stderr = check(root)
    assert notes(stderr) == []


# --- a changed helper the pass does not read ----------------------------------------------------

@pytest.mark.parametrize("statement, function, competitor", [
    (b"from helpers import check", b"check", "helpers.py"),
    (b"from .helpers import check", b"check", "tests/helpers/__init__.py"),
    (b"from tests import helpers", b"helpers.check", "tests/__init__.py"),
], ids=["root-and-sibling", "module-and-package", "package-and-imported-submodule"])
def test_the_note_requires_one_file_for_the_imported_item(tmp_path, statement, function, competitor):
    caller = CALLER.replace(b"from .helpers import check", statement).replace(b"check(double", function + b"(double")
    repo = make_repo(tmp_path, HELPER, padded(caller, LIMIT + 1), HELPER + b"# Document the expected result.\n",
                     extra={competitor: b'"""An independent module."""\n'})
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (0, "pass")
    assert notes(stderr) == []


@pytest.mark.parametrize("base_has_competitor", [False, True], ids=["rename-into-head", "delete-in-head"])
@pytest.mark.parametrize("limit_on", ["old", "new", "importer-bytes", "importer-nodes", "importer-values"])
def test_the_note_checks_import_identity_on_the_affected_snapshot(tmp_path, base_has_competitor, limit_on):
    repo = empty_repo(tmp_path / "repo")
    before = padded(HELPER, LIMIT + 1) if limit_on == "old" else HELPER
    after = HELPER + b"# Document the expected result.\n"
    if limit_on == "new":
        after = padded(after, LIMIT + 1)
    caller = CALLER.replace(b"from .helpers import", b"from helpers import")
    if limit_on == "importer-bytes":
        caller = padded(caller, LIMIT + 1)
    elif limit_on == "importer-nodes":
        caller = many_functions(caller, 1200)
    elif limit_on == "importer-values":
        caller = many_comparisons(caller, 130)
    competitor = "helpers.py" if base_has_competitor else "old_name.py"
    commit(repo, {"pkg/__init__.py": b"", "pkg/calc.py": CALC, "tests/helpers.py": before,
                  "tests/test_calc.py": caller, competitor: b'"""An independent module."""\n'}, "base")
    if base_has_competitor:
        (repo / competitor).unlink()
    else:
        git(repo, "mv", competitor, "helpers.py")
    (repo / "tests/helpers.py").write_bytes(after)
    # Old/new helper notes use the respective side. An unchanged importer must resolve to
    # the same helper on both sides, even if only a different module was renamed or deleted.
    expected = []
    if (limit_on == "old" and not base_has_competitor) or (limit_on == "new" and base_has_competitor):
        expected = [helper_note(limit_on, BYTES)]
    for worktree in (True, False):
        if not worktree:
            commit(repo, {}, "head")
        code, stdout, stderr = check(repo, worktree=worktree)
        assert (code, verdict(stdout)) == (0, "pass")
        assert notes(stderr) == expected

@pytest.mark.parametrize("version", ["old", "new"])
@pytest.mark.parametrize("pad, limit", [
    (lambda source: padded(source, LIMIT + 1), BYTES),
    (lambda source: many_functions(source, 1200), NODES),
], ids=["bytes", "nodes"])
def test_a_helper_over_a_limit_is_named_with_the_tests_that_import_it(tmp_path, version, pad, limit):
    # The pass cannot trace the helper on that side, so the rewrite passes, as before.
    before, after = (pad(HELPER), pad(REWRITTEN)) if version == "old" else (HELPER, pad(REWRITTEN))
    repo = make_repo(tmp_path, before, CALLER, after)
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (0, "pass")
    assert notes(stderr) == [helper_note(version, limit)]


def test_a_helper_over_a_limit_that_no_test_imports_is_not_named(tmp_path):
    repo = make_repo(tmp_path, padded(HELPER, LIMIT + 1), MENTION, padded(REWRITTEN, LIMIT + 1))
    _code, _stdout, stderr = check(repo)
    assert notes(stderr) == []


# --- notes only ---------------------------------------------------------------------------------

def test_the_block_policy_keeps_the_exit_code(tmp_path):
    repo = make_repo(tmp_path, HELPER, padded(CALLER, LIMIT + 1), REWRITTEN, extra={".checkwash/config.toml": BLOCK})
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (0, "pass")
    assert notes(stderr) == [importer_note(BYTES)]


@pytest.mark.parametrize("fmt", ["term", "sarif"])
def test_the_note_is_in_the_term_and_sarif_reports(tmp_path, fmt):
    repo = make_repo(tmp_path, HELPER, padded(CALLER, LIMIT + 1), REWRITTEN)
    code, stdout, stderr = check(repo, fmt)
    assert code == 0
    assert notes(stderr) == [importer_note(BYTES)]
    if fmt == "sarif":
        texts = [n["message"]["text"] for run in json.loads(stdout)["runs"]
                 for invocation in run.get("invocations", []) for n in invocation.get("toolExecutionNotifications", [])]
        assert importer_note(BYTES) in texts
    else:
        assert "analysis incomplete; no known tampering pattern detected" in stdout
        assert importer_note(BYTES) in stdout


def test_json_and_hook_json_output_carry_no_note(tmp_path):
    repo = make_repo(tmp_path, HELPER, padded(CALLER, LIMIT + 1), REWRITTEN)
    _code, stdout, _stderr = check(repo)
    assert "analysis incomplete" not in stdout
    # Not on the stderr of a run under --format hook-json, with --emit-ir or without (SPEC §9).
    _code, stdout, stderr = check(repo, "hook-json")
    assert stdout.strip() == "{}"
    assert notes(stderr) == []
    _code, stdout, stderr = check(repo, "hook-json", "--emit-ir")
    assert "analysis incomplete" not in stdout
    assert notes(stderr) == []


def test_the_pre_tool_use_hook_does_no_work_for_the_notes(tmp_path, monkeypatch, capsys):
    # The hook never shows these notes and has a deadline: it looks for no importer for them.
    import io
    from checkwash import cli

    reworded = HELPER + b"# reworded" + bytes([10])
    repo = make_repo(tmp_path, padded(HELPER, LIMIT + 1), CALLER, padded(reworded, LIMIT + 1))
    looked = []
    monkeypatch.setattr(P, "_note_unreadable_old_helpers", lambda *args, **kwargs: looked.append(args))
    payload = {"session_id": "s-1", "hook_event_name": "PreToolUse", "tool_name": "Write",
               "tool_input": {"file_path": str(repo / "tests" / "helpers.py"),
                              "content": padded(REWRITTEN, LIMIT + 1).decode("utf-8")}}
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode("utf-8")), encoding="utf-8"))
    assert cli.main(["hook", "pre-tool-use", "--repo", str(repo)]) == 0
    capsys.readouterr()
    assert looked == []
    # `check` itself does the work and gives the note.
    assert cli.main(["check", "HEAD~1..HEAD", "--format", "json", "--repo", str(repo)]) in (0, 1)
    capsys.readouterr()
    assert len(looked) == 1


# --- what is still not named (THREATMODEL row 193) ----------------------------------------------

@pytest.mark.parametrize("after, extra", [
    (REWRITTEN + b"".join(b"    assert actual == expected\n" for _ in range(128)), None),
    (b"from .big import pad\n\n\ndef check(actual):\n    pad()\n    expected = 5\n    assert actual == expected\n",
     {"tests/big.py": padded(b"def pad():\n    return None\n", LIMIT + 1)}),
], ids=["128 more assertions", "a call into a large module"])
def test_a_test_the_pass_drops_on_its_own_is_not_named(tmp_path, after, extra):
    # The rewrite puts each calling test, not the module, past a bound: the pass drops the test,
    # as on main, and D-218 names only a module dropped as a whole.
    repo = make_repo(tmp_path, HELPER, CALLER, after, extra=extra)
    code, stdout, stderr = check(repo)
    assert (code, verdict(stdout)) == (0, "pass")
    assert notes(stderr) == []


# --- the import scan ----------------------------------------------------------------------------

@pytest.mark.parametrize("source", [
    b"from .helpers import check\n",
    b"from . import helpers\n",
    b"from tests.helpers import check\n",
    b"from tests import helpers\n",
    b"import tests.helpers\n",
    b"import os, tests.helpers as h\n",
    b"import helpers\n",
    b"from helpers import check\n",
    b"from.helpers import check\n",
    b"from .helpers import(check)\n",
    b"from tests .helpers import check\n",
    b"from .helpers import (\n    check,\n    other,\n)\n",
    b"from .helpers \\\n    import check\n",
    b"x = 1; from .helpers import check\n",
    b"options = (\n    1,\n); from .helpers import check\n",
    b"from .helpers import *\n",
    b'"""Tests (issue #12)."""\nfrom .helpers import check\n',
    b"COLOURS = ('#fff', '#000')\nfrom .helpers import check\n",
    b"\xef\xbb\xbffrom .helpers import check\r\n",
])
def test_the_scan_finds_a_top_level_import_of_the_helper(source):
    assert "tests/helpers.py" in P._import_paths("tests/test_calc.py", source)


@pytest.mark.parametrize("source", [
    b'"""\nfrom .helpers import check\n"""\n',
    b"x = '''\nimport tests.helpers\n'''\n",
    b"# from .helpers import check\n",
    b"def test_x():\n    from .helpers import check\n",
    b"if True:\n    import tests.helpers\n",
    b"if TYPE_CHECKING: import typing; import tests.helpers\n",
    b"if (\n    TYPE_CHECKING\n): import typing; import tests.helpers\n",
    b"def collect():\n    value = (\n        1,\n); import tests.helpers\n",
    b"import tests\n",
    b"from a import helpers\n",
    b"from ... import helpers\n",
    b"from tests.helpers_x import check\n",
    b"fromage = 1\nimportant = 2\n",
])
def test_the_scan_does_not_find_what_the_pass_would_not_bind(source):
    assert "tests/helpers.py" not in P._import_paths("tests/test_calc.py", source)


def test_the_scan_resolves_modules_as_the_pass_does():
    # `from a import b` binds `a.b`: the pass looks for `a` beside the test too, never `a.b`.
    assert sorted(P._import_paths("tests/test_calc.py", b"from a import b\n")) == [
        "a.py", "a/__init__.py", "a/b.py", "a/b/__init__.py", "tests/a.py", "tests/a/__init__.py"]
    assert "tests/helpers.py" in P._import_paths("tests/sub/test_x.py", b"from ..helpers import x\n")


def test_the_scan_uses_python_identifier_spelling_and_the_readers_path_rules():
    source = "from \u212aelvin import \u212aind\n".encode("utf-8")
    assert P._import_paths("test_x.py", source) == P._import_paths("test_x.py", b"from Kelvin import Kind\n")
    assert not P._import_paths("tests/my-project/test_x.py", b"from .helpers import check\n")
    assert "tests/my-project/helpers.py" in P._import_paths("tests/my-project/test_x.py", b"import helpers\n")


def test_the_scan_selects_candidates_for_each_imported_item():
    groups = []

    def select(paths):
        groups.append(set(paths))
        return {"tools.py"} & set(paths)

    source = b"from pkg import x, y as item\nfrom data import *\nimport tools, other\n"
    assert P._import_paths("test_x.py", source, select=select) == {"tools.py"}
    assert groups == [
        {"pkg.py", "pkg/__init__.py", "pkg/x.py", "pkg/x/__init__.py"},
        {"pkg.py", "pkg/__init__.py", "pkg/y.py", "pkg/y/__init__.py"},
        {"data.py", "data/__init__.py"},
        {"tools.py", "tools/__init__.py"},
        {"other.py", "other/__init__.py"},
    ]


@pytest.mark.parametrize("data", [
    b'"""\nfrom ' + b"." * 1_000_000 + b'\n"""\n',
    b"from " + b"." * 1_000_000 + b"\n",
    b'"' + b'\\"' * 500_000 + b"\\",
    b"x" + b"; x" * 333_333 + b"\n",
], ids=["dots in a docstring", "dots", "escaped quotes", "semicolons"])
def test_the_scan_is_linear(data):
    # A run of dots after `from` took D-218's fourth version about 17 s at 64,000 dots.
    start = time.perf_counter()
    P._import_paths("tests/test_calc.py", data)
    assert time.perf_counter() - start < 10


# --- the bounds of the note's own work ----------------------------------------------------------

class Searcher:
    """A stand-in for a snapshot search that, like the real ones, can leave paths out."""

    def __init__(self, hits, error=None):
        self.hits, self.error, self.calls = hits, error, []

    def __call__(self, needles, exclude=frozenset()):
        self.calls.append(tuple(needles))
        if self.error is not None:
            raise self.error
        paths = [path for needle in needles for path in self.hits.get(needle, ()) if path not in exclude]
        if len(paths) >= 64:
            raise SearchHitLimit("strict snapshot importer search exceeds the hit limit")
        return paths


def over(path):
    return FileChange(path=path, status="modified", before=padded(HELPER, LIMIT + 1),
                      after=padded(REWRITTEN, LIMIT + 1))


def notes_of(changes, reader, searcher):
    gaps = []
    snapshot = ImportSnapshot(lambda: [change.path for change in changes])
    assert P.importer_changes(changes, Config(), reader, searcher, skipped=[], gaps=gaps,
                              snapshots=(snapshot, snapshot)) == []
    return gaps


def test_worktree_metadata_must_agree_with_the_inventory_spelling():
    target = "tests/taxrates.py"
    alternatives = ("taxrates.py", target)
    files = {"TaxRates.py", target}
    calls = []

    def modes(paths):
        calls.append(tuple(paths))
        folded = {name.casefold() for name in files}
        return {name: b"100644" if name.casefold() in folded else None for name in paths}

    assert ImportSnapshot(lambda: files).unique(alternatives) == target
    worktree = ImportSnapshot(lambda: files, modes)
    assert worktree.unique(alternatives) is None
    assert worktree.unique(alternatives) is None
    assert calls == [alternatives]


def test_a_partly_opaque_or_unavailable_inventory_cannot_confirm_an_import():
    name = "tests/helpers.py"
    alternatives = ("helpers.py", "helpers/__init__.py", name, "tests/helpers/__init__.py")
    assert ImportSnapshot(lambda: [name]).unique(alternatives) == name
    for opaque in ("helpers/", "helpers.py/", "helpers"):
        assert ImportSnapshot(lambda: [name, opaque]).unique(alternatives) is None

    attempts = []

    def unavailable():
        attempts.append(1)
        raise EngineError("inventory unavailable")

    snapshot = ImportSnapshot(unavailable)
    assert snapshot.unique(alternatives) is None
    assert snapshot.unique(alternatives) is None
    assert len(attempts) == 1


def test_more_tests_mentioning_an_unreadable_helper_than_it_reads_are_named_as_mentions(tmp_path):
    mentions = {f"tests/test_m{i:02}.py": b"# helpers\n\n\ndef test_m():\n    assert True\n" for i in range(49)}
    repo = make_repo(tmp_path, padded(HELPER, LIMIT + 1), CALLER, padded(REWRITTEN, LIMIT + 1), extra=mentions)
    _code, _stdout, stderr = check(repo)
    assert notes(stderr) == [helper_note("old", BYTES, tests="") + ". 50 unchanged tests mention `helpers`, more "
                             "than the 48 allowed for one helper, so the run did not check their imports"]


def test_an_unreadable_helper_whose_name_reaches_the_hit_limit_is_named_as_a_mention():
    hits = {"helpers": [f"tests/test_{i:02}.py" for i in range(64)]}
    assert notes_of([over("tests/helpers.py")], {}.get, Searcher(hits)) == [
        helper_note("old", BYTES, tests="") + ". At least 64 unchanged Python files mention `helpers`, so the run "
        "did not check their imports"]


def test_a_failed_search_for_an_unreadable_helpers_tests_is_named():
    assert notes_of([over("tests/helpers.py")], {}.get, Searcher({}, error=EngineError("search failed"))) == [
        helper_note("old", BYTES, tests="") + ". The search for unchanged tests mentioning `helpers` failed"]


def test_the_reads_for_unreadable_helpers_tests_are_bounded_for_the_run():
    changes = [over(f"tests/h{i}.py") for i in range(5)]
    hits = {f"h{i}": [f"tests/test_{i}_{j:02}.py" for j in range(40)] for i in range(5)}
    read = []
    reader = lambda path: read.append(path) or b"import os\n"  # noqa: E731
    assert notes_of(changes, reader, Searcher(hits)) == [
        helper_note("old", BYTES, tests="", helper="tests/h4.py") + ". Reading the 40 unchanged tests that mention "
        "`h4` would take the run past 192 such reads, so it did not verify imports for this helper"]
    assert len(read) == 160


def test_past_16_unreadable_helpers_the_rest_are_named_and_not_searched_for():
    searcher = Searcher({})
    assert notes_of([over(f"tests/h{i:02}.py") for i in range(17)], {}.get, searcher) == [
        "analysis incomplete: the expected-value pass did not read the old version of tests/h16.py because it is "
        "over its module limits. The change touches more than 16 such helpers, so the run stopped looking for "
        "unchanged importers"]
    assert len(searcher.calls) == 16


def test_an_importer_over_the_byte_limit_names_every_changed_helper_it_imports_in_one_note():
    changes = [FileChange(path=path, status="modified", before=HELPER, after=REWRITTEN)
               for path in ("tests/helpers.py", "tests/tools.py")]
    big = padded(b"from .helpers import check\nfrom .tools import check as verify\n\n\ndef test_x():\n    check(1)\n",
                 LIMIT + 1)
    hits = {"helpers": ["tests/test_big.py"], "tools": ["tests/test_big.py"]}
    assert notes_of(changes, {"tests/test_big.py": big}.get, Searcher(hits)) == [
        importer_note(BYTES, path="tests/test_big.py", helpers="tests/helpers.py, tests/tools.py")]


def test_an_unreadable_helpers_cached_importers_cost_no_more_reads():
    changes = [over(f"tests/h{i}.py") for i in range(6)]
    hits = {f"h{i}": [f"tests/test_{i}_{j:02}.py" for j in range(48)] for i in range(4)}
    cached = hits["h0"][0]
    hits["h4"] = [cached]
    hits["h5"] = [cached, "tests/test_new.py"]
    read = []

    def reader(path):
        read.append(path)
        return b"from .h4 import check\nfrom .h5 import check as other\n" if path == cached else b"import os\n"

    assert notes_of(changes, reader, Searcher(hits)) == [
        helper_note("old", BYTES, tests=cached, helper="tests/h4.py"),
        helper_note("old", BYTES, tests="", helper="tests/h5.py") + ". Reading the remaining 1 unchanged test that "
        "mentions `h5` would take the run past 192 such reads, so it did not verify imports for this helper",
    ]
    assert len(read) == len(set(read)) == 192
    assert "tests/test_new.py" not in read
