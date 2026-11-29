"""Limits reached while inspecting Python modules, test context and replacements."""

import ast
from types import SimpleNamespace

import pytest

from checkwash.analysis_limits import collect_limits
from checkwash.change import EngineError, SearchHitLimit, SourceOverLimit, UnreadSide
from checkwash.frontends.python import (
    callable_fixture_expectations, classic_raises, mock_testcase_replacements, normalization,
    oracle_purity, parameterized_subject_replacements, primitive_strings, snapshot_context,
    subject_replacements, truthiness_oracles,
)
from checkwash.shadow_providers import _source_key


@pytest.mark.parametrize(("parse", "pass_name"), [
    (classic_raises._module, "expected-exception analysis"),
    (callable_fixture_expectations._tree, "the fixture module parser"),
    (oracle_purity._tree, "Python oracle purity analysis"),
])
def test_module_limits_leave_exact_boundaries_quiet(parse, pass_name):
    notes = []
    with collect_limits(notes):
        parse(b"#" * 65_536)
        parse(b"pass\n" * 4095)  # Each pass and the module root count as one node.
    assert notes == []
    with collect_limits(notes):
        assert parse(b"#" * 65_537) is None
        assert parse(b"pass\n" * 4096) is None
    assert notes == [
        f"analysis incomplete: {pass_name} skipped a module over its source byte limit",
        f"analysis incomplete: {pass_name} skipped a module over its syntax node limit",
    ]


def test_string_result_reports_only_a_limit_reached_after_parsing():
    call = ast.parse('identity("value")', mode="eval").body
    notes = []
    with collect_limits(notes):
        assert primitive_strings.primitive_string_result(b"def identity(s): return s", "identity", call)
        assert not primitive_strings.primitive_string_result(b"(", "identity", call)
    assert notes == []
    with collect_limits(notes):
        assert not primitive_strings.primitive_string_result(b"#" * 65_537, "identity", call)
        assert not primitive_strings.primitive_string_result(b"pass\n" * 4096, "identity", call)
    assert notes == ["analysis incomplete: string result analysis skipped a module over its source byte or syntax node limit"]


def test_snapshot_search_limit_is_distinct_from_an_ordinary_search_failure():
    def search_error(needles):
        raise EngineError("lookup failed")

    def search_limit(needles):
        raise SearchHitLimit("search limit")

    notes = []
    with collect_limits(notes):
        assert not snapshot_context.inert_test_execution_context("test_example.py", {}.get, search_error)
    assert notes == []
    with collect_limits(notes):
        assert not snapshot_context.inert_test_execution_context("test_example.py", {}.get, search_limit)
        assert not snapshot_context.inert_test_execution_context(
            "test_example.py", {}.get, lambda needles: [f"source{i}.py" for i in range(64)])
    assert notes == ["analysis incomplete: test execution context analysis stopped at its snapshot inventory limit"]


def test_execution_context_selection_and_module_limits():
    notes = []
    with collect_limits(notes):
        assert snapshot_context.inert_test_execution_context("test_example.py", {}.get, lambda needles: [])
    assert notes == []
    with collect_limits(notes):
        assert not snapshot_context.inert_test_execution_context(
            "test_example.py", {}.get, lambda needles: [f"pkg{i}/test_a.py" for i in range(24)])
        for data in (b"#" * 100_001, b"pass\n" * 4096):
            assert not snapshot_context.inert_test_execution_context(
                "test_example.py", {"conftest.py": data}.get, lambda needles: [])
    assert notes == [
        "analysis incomplete: test execution context analysis skipped a file over its source byte limit",
        "analysis incomplete: test execution context analysis skipped a file over its syntax node limit",
        "analysis incomplete: test execution context analysis stopped at its path selection limit",
    ]


def test_definition_owner_sizes_and_absent_source():
    def oversized(path):
        raise SourceOverLimit(UnreadSide(path=path, side="head", size=1_000_001, limit=1_000_000))

    notes = []
    with collect_limits(notes):
        assert not subject_replacements._definition_owner("example.value", {}, {}.get)
        assert subject_replacements._definition_owner(
            "example.value", {}, {"example.py": b"def value(): return 0"}.get)
    assert notes == []
    with collect_limits(notes):
        assert not subject_replacements._definition_owner(
            "example.value", {}, {"example.py": b"#" * 65_537}.get)
        assert not subject_replacements._definition_owner("example.value", {}, oversized)
    assert notes == ["analysis incomplete: subject replacement analysis could not inspect a candidate definition over a source byte limit"]


def test_provider_content_identity_survives_syntax_size_limit():
    notes = []
    with collect_limits(notes):
        assert _source_key(b"#" * 128_000)[0] == "ast"
        assert _source_key(b"(")[0] == "sha256"
    assert notes == []
    with collect_limits(notes):
        first = _source_key(b"#" * 128_001)
        second = _source_key(b"#" * 128_002)
    assert first[0] == second[0] == "sha256"
    assert first != second
    assert notes == ["analysis incomplete: provider comparison used a byte digest for a module over its syntax parsing byte limit"]


@pytest.mark.parametrize(("count", "reported"), [(64, False), (65, True)])
def test_testcase_function_inventory_limit(count, reported):
    path = "test_example.py"
    names = {f"test_{index}" for index in range(count)}
    before = ast.parse("".join(f"def {name}(): pass\n" for name in sorted(names)))
    modules = [[SimpleNamespace(tree=tree, path=path)] for tree in (before, ast.parse("pass"))]
    notes = []
    with collect_limits(notes):
        assert mock_testcase_replacements.restructured_patch_event(
            path, modules, (names, {"test_new"}), None, set(), None) is None
    expected = ["analysis incomplete: TestCase replacement analysis skipped a module over its test function limit"]
    assert notes == (expected if reported else [])


@pytest.mark.parametrize(("count", "reported"), [(128, False), (129, True)])
def test_literal_comparison_rows_at_limit(count, reported):
    # Both versions check the same built-in result, directly or through a helper.
    old = ast.parse("from builtins import abs\ndef test_values():\n" + "    assert abs(1) == 1\n" * count)
    new = ast.parse("from builtins import abs\ndef check(value, expected):\n    assert abs(value) == expected\n"
                    "def test_values():\n" + "    check(1, 1)\n" * count)
    context = SimpleNamespace(contains=lambda target, side: True, changed={}, cache={}, reader={}.get)
    notes = []
    with collect_limits(notes):
        parameterized_subject_replacements._first_calls((old, new), "test_example.py", context, set(), None)
    expected = ["analysis incomplete: parameterized subject replacement analysis stopped at its comparison row limit"]
    assert notes == (expected if reported else [])


def test_normalization_parser_limits():
    notes = []
    with collect_limits(notes):
        for data in (b"#" * 100_000, b"pass\n" * 4095):
            assert isinstance(normalization._tree(data), ast.Module)
        with pytest.raises(normalization._Unproved):
            normalization._tree(None)
    assert notes == []
    with collect_limits(notes):
        for data in (b"#" * 100_001, b"pass\n" * 4096):
            with pytest.raises(normalization._Unproved):
                normalization._tree(data)
    assert notes == [
        "analysis incomplete: the normalization module parser skipped a module over its source byte limit",
        "analysis incomplete: the normalization module parser skipped a module over its syntax node limit",
    ]


def test_truthiness_context_read_limit(monkeypatch):
    path = "test_example.py"
    source = b'class Flag:\n    def __bool__(self): return True\n'
    raw = {path: (source, source)}
    calls = []

    def read(candidate):
        calls.append(candidate)
        return None

    monkeypatch.setattr(truthiness_oracles, "_MAX_READS", 1)
    notes = []
    with collect_limits(notes):
        truthiness_oracles.project_truthiness_oracles(path, None, None, raw, None, lambda needles: [])
    assert notes == []
    with collect_limits(notes):
        truthiness_oracles.project_truthiness_oracles(path, None, None, raw, read, lambda needles: [])
    assert len(calls) == 1
    assert notes == ["analysis incomplete: truthiness analysis stopped at its snapshot read limit"]
