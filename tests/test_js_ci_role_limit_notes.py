"""Advisories for bounded JavaScript imports, CI, runner and evidence readers."""
import json

import pytest

from checkwash import ci_control_flow, engine, evidence, roles
from checkwash.analysis_limits import collect_limits
from checkwash.change import FileChange, UnreadSide
from checkwash.config import Config
from checkwash.engine_ir_resolvers import CrossfileOracleResolver
from checkwash.frontends.javascript import aliases
from checkwash.frontends.javascript.module_mocks import _Side
from checkwash.frontends.python.frontend import parse_python


def test_tsconfig_limits_distinguish_missing_exact_and_truncated(monkeypatch):
    data = json.dumps({"compilerOptions": {"paths": {"one": ["a"], "two": ["b"]}}}).encode()
    monkeypatch.setattr(aliases, "MAX_TSCONFIG_BYTES", len(data))
    monkeypatch.setattr(aliases, "MAX_PATTERNS", 2)
    notes = []
    with collect_limits(notes):
        assert aliases.tsconfig_paths(None) is None
        assert aliases.tsconfig_paths(data).target("two") == "b"
    assert notes == []

    monkeypatch.setattr(aliases, "MAX_PATTERNS", 1)
    with collect_limits(notes):
        assert aliases.tsconfig_paths(data + b" ") is None
        assert aliases.tsconfig_paths(data).target("two") is None
    assert len(notes) == 2
    assert any("byte limit" in note for note in notes)
    assert any("pattern limit" in note for note in notes)


@pytest.mark.parametrize("offset,limited", [(1000, False), (1001, True)])
def test_static_import_window_is_shared_by_bindings_and_module_mocks(offset, limited):
    prefix = "import { units"
    source = prefix.ljust(offset) + '} from "./measure";'
    notes = []
    with collect_limits(notes):
        side = _Side("tests/measure.test.js", source.encode())
    assert ("units" in side.imports) == (not limited)
    assert ((0, "units") in side.bindings.import_sources) == (not limited)
    assert len(notes) == int(limited)


def test_side_effect_import_has_no_binding_to_resolve():
    notes = []
    with collect_limits(notes):
        _Side("tests/measure.test.js", b'import "./theme"\n' + b" " * 1001 + b"// end\nconst size = 42;")
    assert notes == []


def test_gitlab_job_merge_reports_only_an_actual_overflow(monkeypatch):
    monkeypatch.setattr(ci_control_flow, "_MAX_MERGED", 1)
    notes = []
    with collect_limits(notes):
        assert ci_control_flow._gitlab_jobs({"lint": {"script": "echo ok"}}) is not None
    assert notes == []
    with collect_limits(notes):
        assert ci_control_flow._gitlab_jobs({"lint": {"script": "echo ok", "stage": "lint"}}) is None
    assert len(notes) == 1 and "merging jobs" in notes[0]


def test_base_ci_document_limit_excludes_empty_absent_and_unsupported(monkeypatch):
    monkeypatch.setattr(ci_control_flow, "_MAX_BYTES", 10)
    notes = []
    with collect_limits(notes):
        for base in (None, b"", b"# comment", b"x: !tag", b"x: [1,"):
            assert ci_control_flow.control_flow_weakenings(".gitlab-ci.yml", base, b"") == []
    assert notes == []
    with collect_limits(notes):
        assert ci_control_flow.control_flow_weakenings(".gitlab-ci.yml", b"stages: []\n", b"") == []
    assert len(notes) == 1 and "base YAML" in notes[0]


def test_runner_role_reports_size_refusal_and_exhausted_read_budget(monkeypatch):
    reads = []
    notes = []

    def reader(path):
        reads.append(path)
        raise UnreadSide(path, "head", 11, 10).refusal()

    monkeypatch.setattr(roles, "_MAX_ONE_HOP_READS", 1)
    change = FileChange("scripts/ci.sh", "added", None, b"./tools/prepare.sh\n./tools/finish.sh\n")
    with collect_limits(notes):
        assert roles._one_hop_runners([change], Config(), reader) == set()
    assert reads == ["tools/prepare.sh"]
    assert len(notes) == 2
    assert any("source byte limit" in note for note in notes)
    assert any("head-read limit" in note for note in notes)
    notes.clear()
    with collect_limits(notes):
        assert roles._one_hop_runners([change], Config(), None) == set()
    assert notes == []


def test_oracle_resolver_only_reports_when_a_read_is_deferred(monkeypatch):
    monkeypatch.setattr(engine, "_MAX_ORACLE_READS", 1)
    reads = []
    resolver = CrossfileOracleResolver({}, Config(), None, reads.append, None, 0, set())
    notes = []
    with collect_limits(notes):
        assert resolver.oracle_file("tests/units.py", 1) is None
        assert resolver.oracle_file("tests/units.py", 0) is None
    assert notes == []
    with collect_limits(notes):
        assert resolver.oracle_file("tests/signs.py", 1) is None
    assert reads == ["tests/units.py"]
    assert len(notes) == 1 and "cross-file oracle" in notes[0]


def test_skip_guard_constant_closure_requires_a_pending_name(monkeypatch):
    monkeypatch.setattr(evidence, "_MAX_CONST_ENTRIES", 2)
    notes = []
    with collect_limits(notes):
        out = {}
        evidence._pull_closure(out, {"A"}, {"A": "B", "B": "1"})
        assert out == {"A": "B", "B": "1"}
    assert notes == []
    with collect_limits(notes):
        out = {}
        evidence._pull_closure(out, {"A"}, {"A": "B", "B": "C", "C": "1"})
        assert out == {"A": "B", "B": "C"}
    assert len(notes) == 1 and "entry limit" in notes[0]


def test_skip_guard_imported_constants_observe_only_available_reads(monkeypatch):
    parsed = parse_python(
        b"from settings import FLAG\nimport pytest\n"
        b"@pytest.mark.skipif(FLAG, reason='platform')\ndef test_units():\n    pass\n",
        collect_tests=True,
    )
    monkeypatch.setattr(evidence, "_MAX_HEAD_READS", 1)
    notes = []
    reads = []
    with collect_limits(notes):
        assert evidence._gate_constants(parsed, {}, reads.append) == {}
    assert reads == ["settings.py"]
    assert len(notes) == 1 and "head-read limit" in notes[0]
    notes.clear()
    with collect_limits(notes):
        assert evidence._gate_constants(parsed, {}, None) == {}
    assert notes == []


def test_full_local_constant_environment_with_pending_import(monkeypatch):
    monkeypatch.setattr(evidence, "_MAX_CONST_ENTRIES", 1)
    parsed = parse_python(
        b"import pytest\nfrom settings import SHARED\nLOCAL = False\n"
        b"@pytest.mark.skipif(LOCAL or SHARED, reason='platform')\ndef test_units():\n    pass\n",
        collect_tests=True,
    )
    reads = []
    notes = []
    with collect_limits(notes):
        assert evidence._gate_constants(parsed, {}, reads.append) == {"LOCAL": "False"}
    assert reads == []
    assert len(notes) == 1 and "entry limit" in notes[0]


@pytest.mark.parametrize("limit,config,expected", [
    ("_MAX_DEPTH", b"top:\n  middle:\n    inner:\n      value: 1\n", "nesting deeper"),
    ("_MAX_MERGED", b"defaults: &a {first: 1, second: 2}\njob:\n  <<: *a\n", "merge keys"),
    ("_MAX_FLOW_LINES", b"stages: [\n  prepare,\n  build\n]\n", "unclosed flow collection"),
])
def test_base_ci_limit_retains_the_existing_head_decline(monkeypatch, limit, config, expected):
    monkeypatch.setattr(ci_control_flow, limit, 1)
    notes = []
    with collect_limits(notes):
        doc, cause = ci_control_flow._read_document(config)
        assert doc is None and expected in cause
    assert notes == []
    with collect_limits(notes):
        assert ci_control_flow.control_flow_weakenings(".gitlab-ci.yml", config, b"") == []
    assert len(notes) == 1 and "base YAML" in notes[0]
