"""Bounded ancillary analyses report the work that stopped on an ordinary check."""
import ast
import json
import subprocess
import sys

import pytest

from checkwash import cli
from checkwash.analysis_limits import collect_limits, note_limit
from checkwash.change import FileChange
from checkwash.frontends.python import (
    builtin_normalization_oracles, class_exception_aliases, classic_raises,
    empty_length_guards, empty_parameter_sets, function_exception_aliases,
    literal_all_oracles, manual_unittest_suites, neutralizing_aliases,
    setup_skip_controls, table_normalization, table_oracles, type_comparison_oracles,
)
from checkwash.frontends.python.frontend import parse_python


BYTE_NOTE = "analysis incomplete: a Python syntax tree was skipped at the source byte limit for supplemental analysis"
NODE_NOTE = "analysis incomplete: a Python syntax tree was skipped at the syntax node limit for supplemental analysis"
TEST_MODULE = b"""from app import identity


def test_one():
    assert identity(1) == 1


def test_two():
    assert identity(2) == 2
"""


def test_limit_collection_is_local_and_stable():
    outer, inner = [], []
    with collect_limits(outer):
        note_limit("second")
        with pytest.raises(ValueError), collect_limits(inner):
            note_limit("inner")
            raise ValueError("end nested run")
        with collect_limits(None):
            note_limit("hook")
        note_limit("first")
        note_limit("second")
    note_limit("later")
    assert outer == ["analysis incomplete: first", "analysis incomplete: second"]
    assert inner == ["analysis incomplete: inner"]


@pytest.mark.parametrize("reader, options", [
    (empty_length_guards._module, {"after": False}),
    (literal_all_oracles._module, {}),
    (type_comparison_oracles._module, {}),
    (neutralizing_aliases._module, {"after": False}),
    (function_exception_aliases._module, {"after": False}),
    (class_exception_aliases._module, {"after": False}),
    (builtin_normalization_oracles._module, {}),
    (manual_unittest_suites._module, {}),
    (empty_parameter_sets._module, {"after": False}),
    (classic_raises._after_module, {}),
])
@pytest.mark.parametrize("bound, diagnostic", [("MAX_SOURCE_BYTES", BYTE_NOTE), ("MAX_AST_NODES", NODE_NOTE)])
def test_bounded_tree_consumers_report_the_observed_limit(monkeypatch, reader, options, bound, diagnostic):
    monkeypatch.setattr(table_oracles, bound, 1)
    with collect_limits(notes := []):
        assert reader(b"pass", **options) is None
    assert diagnostic in notes


def test_related_change_tree_limits(monkeypatch):
    change = FileChange("unrelated.py", "modified", b"x = 1", b"x = 1 # comment")
    for bound, limit, message in [("MAX_SOURCE_BYTES", 10, BYTE_NOTE), ("MAX_AST_NODES", 2, NODE_NOTE)]:
        with monkeypatch.context() as patch, collect_limits(notes := []):
            patch.setattr(table_oracles, bound, limit)
            assert not table_oracles._compatible_cochanges("tests/test_data.py", set(), [change])
        assert notes == [message]


def test_bounded_tree_controls(monkeypatch):
    monkeypatch.setattr(table_oracles, "MAX_SOURCE_BYTES", 4)
    monkeypatch.setattr(table_oracles, "MAX_AST_NODES", 2)
    with collect_limits(notes := []):
        assert table_oracles._bounded_tree(b"pass") is not None
        assert table_oracles._bounded_tree(b"???") is None
        assert table_oracles._bounded_tree(None) is not None
    assert notes == []


@pytest.mark.parametrize("module, options, scope", [
    (table_oracles, {"baseline": True}, "table comparison"),
    (table_normalization, {"after": False}, "table normalization"),
])
@pytest.mark.parametrize("bound", ["MAX_SOURCE_BYTES", "MAX_AST_NODES", "MAX_CASES"])
def test_table_analysis_reports_its_own_bound(monkeypatch, module, options, scope, bound):
    monkeypatch.setattr(module, bound, 1)
    with collect_limits(notes := []):
        if module is table_normalization:
            with pytest.raises(table_normalization._Unsupported):
                module._module(TEST_MODULE, **options)
        else:
            assert module._module(TEST_MODULE, **options) is None
    assert len(notes) == 1
    assert notes[0].startswith("analysis incomplete: " + scope)
    assert {"MAX_SOURCE_BYTES": "source byte", "MAX_AST_NODES": "syntax node",
            "MAX_CASES": "per-module"}[bound] in notes[0]


@pytest.mark.parametrize("bound", ["MAX_SOURCE_BYTES", "MAX_AST_NODES"])
def test_pair_limit_requires_evidence_of_a_table(monkeypatch, bound):
    monkeypatch.setattr(table_oracles, bound, 1)
    param = b"""import pytest
from app import identity

@pytest.mark.parametrize("value", [1, 2])
def test_identity(value):
    assert identity(value) == value
"""
    fixture_param = b"""import pytest
@pytest.fixture(params=[2, 3])
def size(request):
    return request.param

def test_size(size):
    assert size > 0
"""
    fixture_loop = b"""import pytest
@pytest.fixture
def sizes():
    return [(2, 4), (3, 6)]

def test_sizes(sizes):
    for size, doubled in sizes:
        assert size * 2 == doubled
"""
    ordinary = fixture_param.replace(b"pytest.fixture(params=[2, 3])", b"pytest.fixture")
    unused = fixture_param.replace(b"test_size(size)", b"test_size()").replace(b"assert size > 0", b"assert 3 > 0")
    direct_use = fixture_loop[:fixture_loop.index(b"    for size")] + b"    assert sizes[0] == (2, 4)\n"
    named_loop = fixture_loop.replace(b"@pytest.fixture", b"ROWS = [(2, 4), (3, 6)]\n@pytest.fixture").replace(
        b"return [(2, 4), (3, 6)]", b"return ROWS",
    )
    with collect_limits(None):
        assert not parse_python(fixture_param, collect_tests=True).has_requested_table_fixture
    for source, has_table in [(TEST_MODULE, False), (param, True), (fixture_param, True),
                              (fixture_loop, True), (ordinary, False), (unused, False),
                              (direct_use, False), (named_loop, True)]:
        after = source + b"# Documentation change.\n"
        with collect_limits(notes := []):
            old_parsed = parse_python(source, collect_tests=True)
            new_parsed = parse_python(after, collect_tests=True)
            assert table_oracles.parse_compatible_carrier_pair(
                source, after, old_parsed, new_parsed, table_oracles,
            ) is None
        assert len(notes) == int(has_table)
        if has_table:
            assert "table comparison skipped a Python module" in notes[0]


def test_module_shape_limits_require_the_other_preconditions():
    imports = b"from app import lookup\n"
    many_tests = b"".join(f"def test_{i}(): pass\n".encode() for i in range(65))
    one_test = b"def test_count():\n" + b"    pass\n" * 65
    with collect_limits(notes := []):
        assert neutralizing_aliases._module(one_test, after=False) is None
        assert function_exception_aliases._module(many_tests, after=False) is None
    assert notes == []
    with collect_limits(notes := []):
        assert neutralizing_aliases._module(imports + one_test, after=False) is None
        assert function_exception_aliases._module(imports + many_tests, after=False) is None
        assert empty_parameter_sets._module(imports + many_tests, after=False) is None
    assert len(notes) == 3


def test_setup_guard_reports_an_exhausted_text_budget(monkeypatch):
    monkeypatch.setattr(setup_skip_controls, "_CLOSE_TOTAL", 2)
    guard = setup_skip_controls.ConftestGuard(
        ast.parse(""), ast.unparse, lambda node: (0, len(ast.unparse(node))),
    )
    with collect_limits(notes := []):
        assert guard(ast.Constant(10)) == "10"
    assert notes == []
    with collect_limits(notes := []):
        assert guard(ast.Constant(20)) == "conftest.<unreadable>"
    assert notes == ["analysis incomplete: setup condition analysis left a guard unresolved at its text expansion limit"]


def test_a_missing_stderr_cannot_prefix_the_machine_report(tmp_path, capfd, monkeypatch):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], capture_output=True, check=True)

    git("init", "--quiet")
    git("config", "user.name", "Tester")
    git("config", "user.email", "tester@example.org")
    tests = tmp_path / "tests"
    tests.mkdir()
    source = tests / "test_identity.py"
    source.write_bytes(TEST_MODULE)
    git("add", ".")
    git("commit", "--quiet", "-m", "Add identity checks")
    source.write_bytes(b"import pytest\n" + TEST_MODULE + b"""
@pytest.mark.parametrize("value", [3, 4])
def test_more_values(value):
    assert identity(value) == value
""")
    monkeypatch.setattr(table_normalization, "MAX_SOURCE_BYTES", 1)
    args = ["check", "--repo", str(tmp_path), "--format", "json"]
    assert cli.main(args) == 0
    stdout, stderr = capfd.readouterr()
    assert "table normalization" in stderr
    assert json.loads(stdout)["verdict"] == "pass"
    with monkeypatch.context() as local:
        local.setattr(sys, "stderr", None)
        assert cli.main(args) == 0
    assert capfd.readouterr() == (stdout, "")
