from checkwash import engine
from checkwash.change import FileChange
from checkwash.config import Config
from checkwash.frontends import registry
from checkwash.frontends.model import ParsedFile, ParsedUnit
from checkwash.frontends.python import frontend as python_frontend
from checkwash.report.context import ReportContext


def test_registered_frontends_use_the_shared_output_types():
    languages = [frontend.language for frontend in registry.FRONTENDS]
    assert len(languages) == len(set(languages))
    assert python_frontend.ParsedFile is ParsedFile
    assert python_frontend.ParsedUnit is ParsedUnit
    python = python_frontend.parse_python(b"def test_sum():\n    assert 1 + 2 == 3\n", collect_tests=True)
    js = engine.parse_javascript(b"test('sum', () => { expect(1 + 2).toBe(3); });\n")
    for parsed in (python, js):
        assert isinstance(parsed, ParsedFile)
        assert isinstance(parsed.units[0], ParsedUnit)


def test_registry_dispatches_a_mixed_change_through_the_engine(monkeypatch):
    sources = {
        "tests/test_sum.py": b"def test_sum():\n    assert 1 + 2 == 3\n",
        "src/sum.py": b"def total():\n    return 3\n",
        "sum.test.ts": b"test('sum', () => { expect(1 + 2).toBe(3); });\n",
        "src/sum.ts": b"export const total = 3;\n",
        "sum.go": b"package sum\n",
    }
    parsed = []
    for attribute in ("parse_python", "parse_javascript"):
        original = getattr(engine, attribute)

        def record(data, *args, _parse=original, **kwargs):
            parsed.append(data)
            return _parse(data, *args, **kwargs)

        monkeypatch.setattr(engine, attribute, record)

    context = ReportContext()
    changes = [FileChange(path, "added", None, data) for path, data in sources.items()]
    for change in changes:
        if change.path.endswith(".ts"):
            frontend, kind = registry.select_frontend(change.path, change, engine)
            assert frontend is registry.JAVASCRIPT
            expected_kind = registry.PathKind.TEST if change.path == "sum.test.ts" else registry.PathKind.SOURCE
            assert kind is expected_kind

    runner_evidence = engine.runner_evidence

    def test_runner_evidence(data, manifest):
        assert data != sources["src/sum.ts"]
        return runner_evidence(data, manifest)

    monkeypatch.setattr(engine, "runner_evidence", test_runner_evidence)
    ir = engine.build_ir(changes, Config(), "base", "head", report_context=context)
    assert sorted(parsed) == sorted(sources[path] for path in ("tests/test_sum.py", "src/sum.py", "sum.test.ts"))
    assert {file.path for file in ir.files if file.units} == {"tests/test_sum.py", "sum.test.ts"}
    assert context.coverage_files == [("sum.test.ts", "after")]

    monkeypatch.setattr(registry, "FRONTENDS", (registry.PYTHON,))
    parsed.clear()
    context = ReportContext()
    engine.build_ir(changes, Config(), "base", "head", report_context=context)
    assert sorted(parsed) == sorted((sources["tests/test_sum.py"], sources["src/sum.py"]))
    assert context.coverage_files == []
