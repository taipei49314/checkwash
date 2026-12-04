"""Dispatch changed source files to the built-in frontends before IR alignment."""

from __future__ import annotations

from collections.abc import Callable, Container
from dataclasses import dataclass, replace
from enum import Enum
from types import ModuleType
from typing import TYPE_CHECKING

from checkwash.change import FileChange
from checkwash.frontends.go.frontend import comparable_sides, parse_go
from checkwash.frontends.model import ParsedFile
from checkwash.unsupported_language_tests import is_go_test_path

if TYPE_CHECKING:
    from checkwash.engine_ir_resolvers import ConftestChainResolver
    from checkwash.report.context import ReportContext


class PathKind(Enum):
    SOURCE = "source"
    TEST = "test"


Manifest = bytes | None | Callable[[], bytes | None]


@dataclass
class ParseContext:
    role: str
    judged_test: bool
    resolver: ConftestChainResolver
    set_aside_helpers: Container[str]
    manifest: Manifest
    # The existing engine parser hooks remain replaceable by instrumented callers.
    engine: ModuleType
    go_return_types: Callable[[str], dict[str, str]] | None = None


@dataclass
class ParsedChange:
    before: ParsedFile | None
    after: ParsedFile | None
    collect_tests: bool = False
    collect_helpers: bool = False


@dataclass(frozen=True)
class RunnerCollection:
    evidence: Callable[[ModuleType, bytes | None, Manifest], frozenset[str] | None]
    collected: Callable[[ModuleType, str, frozenset[str] | None], bool]


@dataclass(frozen=True)
class Frontend:
    language: str
    classify: Callable[[str, FileChange, ModuleType], PathKind | None]
    parse: Callable[[str, FileChange, ParseContext], ParsedChange]
    promotes_test_role: bool
    coverage: Callable[[ReportContext, str, int, bytes | None, ParsedFile | None], None] | None = None
    runner_collection: RunnerCollection | None = None
    fallback_role_only: bool = False
    ir_language: str | None = None
    # Optional reader for SOURCE paths with the prod role. It supplies only
    # production symbols, outside runner collection and assertion coverage.
    parse_production: Callable[[str, FileChange, ParseContext], ParsedChange] | None = None


def _python_path(path: str, change: FileChange, engine: ModuleType) -> PathKind | None:
    if not path.endswith(".py"):
        return None
    return PathKind.TEST if engine.collectable(path) else PathKind.SOURCE


def _parse_python(path: str, change: FileChange, context: ParseContext) -> ParsedChange:
    is_conftest = context.role == "conftest"
    collect = is_conftest or (context.judged_test and context.engine.collectable(path))
    resolves_imports = change.synthetic not in ("root_helper_importer", "expected_provenance_importer")
    collect_helpers = (
        (context.judged_test or is_conftest) and resolves_imports and path in context.set_aside_helpers
    )
    reaches_chain = collect and not is_conftest and resolves_imports
    reaches_helpers = reaches_chain or collect_helpers

    def parse_side(data: bytes | None, side_path: str, side: int) -> ParsedFile | None:
        if data is None:
            return None
        return context.engine.parse_python(
            data,
            collect_tests=collect,
            conftest=is_conftest,
            chain=context.resolver.conftest_chain(side_path, side, data) if reaches_chain else (),
            imported=context.resolver.imported_helpers(side_path, side) if reaches_helpers else None,
            collect_helpers=collect_helpers,
        )

    old_path = (change.old_path or path).replace("\\", "/")
    return ParsedChange(parse_side(change.before, old_path, 0), parse_side(change.after, path, 1),
                        collect, collect_helpers)


def _javascript_path(path: str, change: FileChange, engine: ModuleType) -> PathKind | None:
    from checkwash.frontends.javascript.production import production_path

    if engine.is_js_test_file(path, change.before, change.after):
        return PathKind.TEST
    return PathKind.SOURCE if production_path(path) else None


def _parse_javascript(path: str, change: FileChange, context: ParseContext) -> ParsedChange:
    def parse_side(data: bytes | None) -> ParsedFile | None:
        if data is None:
            return None
        return context.engine.parse_javascript(data, context.engine._innermost_focus(data, context.manifest))

    return ParsedChange(parse_side(change.before), parse_side(change.after))


def _javascript_coverage(context: ReportContext, path: str, side: int,
                         data: bytes | None, parsed: ParsedFile | None) -> None:
    context.javascript_coverage(path, side, data, parsed)


def _go_path(path: str, change: FileChange, engine: ModuleType) -> PathKind | None:
    return PathKind.TEST if is_go_test_path(path) else None


def _parse_go(path: str, change: FileChange, context: ParseContext) -> ParsedChange:
    old = change.old_path or path
    before = parse_go(change.before, old) if change.before is not None and is_go_test_path(old) else None
    after = parse_go(change.after, path) if change.after is not None else None
    return_types = None
    if context.go_return_types is not None and old == path:
        return_types = lambda: context.go_return_types(path)
    return ParsedChange(*comparable_sides(before, after, return_types=return_types))


def _go_coverage(context: ReportContext, path: str, side: int,
                 data: bytes | None, parsed: ParsedFile | None) -> None:
    context.go_coverage(path, side, data, parsed)


def _parse_javascript_source(path: str, change: FileChange, context: ParseContext) -> ParsedChange:
    from checkwash.frontends.javascript.production import parse_production

    old_path = (change.old_path or path).replace("\\", "/")
    before = (parse_production(change.before) if change.before is not None and old_path == path else None)
    after = parse_production(change.after) if change.after is not None else None
    return ParsedChange(before, after)


PYTHON = Frontend("python", _python_path, _parse_python, promotes_test_role=False)
JAVASCRIPT = Frontend(
    "javascript", _javascript_path, _parse_javascript, promotes_test_role=True,
    coverage=_javascript_coverage,
    runner_collection=RunnerCollection(
        lambda engine, data, manifest: engine.runner_evidence(data, manifest),
        lambda engine, path, evidence: engine.collected(path, evidence),
    ),
    parse_production=_parse_javascript_source,
)
GO = Frontend("go", _go_path, _parse_go, promotes_test_role=True, coverage=_go_coverage,
              fallback_role_only=True, ir_language="go")
FRONTENDS = (PYTHON, JAVASCRIPT, GO)


def destination_source(path: str, change: FileChange) -> FileChange:
    """On a rename between Go and another language, only the head belongs to the destination parser."""
    if change.old_path and change.old_path.endswith(".go") != path.endswith(".go"):
        return replace(change, before=None)
    return change


def select_frontend(path: str, change: FileChange, engine: ModuleType) -> tuple[Frontend | None, PathKind | None]:
    change = destination_source(path, change)
    for frontend in FRONTENDS:
        kind = frontend.classify(path, change, engine)
        if kind is not None:
            return frontend, kind
    return None, None
