"""Common output of a CheckWash source frontend, before IR alignment."""

from __future__ import annotations

from dataclasses import dataclass, field

from checkwash.ir.model import Marker, UnitSide


@dataclass
class ParsedUnit:
    qualname: str
    span: tuple[int, int]
    side: UnitSide
    shingles: frozenset[tuple[str, ...]] = frozenset()
    source_unit: str = ""
    kind: str = "test_function"
    js_import_calls: tuple[tuple[str, str], ...] = ()


@dataclass
class ParsedFile:
    parse_ok: bool
    units: list[ParsedUnit] = field(default_factory=list)
    symbols: dict[str, str] = field(default_factory=dict)  # qualname -> behaviour fingerprint
    # Present only for JS/TS production modules inside the bounded declaration grammar.
    js_exports: dict[str, str] | None = field(default=None, kw_only=True)
    symbol_calls: dict[str, tuple[str, ...]] = field(default_factory=dict)  # qualname -> callees
    imports: list[str] = field(default_factory=list)
    # Top-level `NAME = <expr>` bindings, name -> expression source (last
    # binding wins, matching module semantics). Conditional definitions
    # (inside if/try) are deliberately absent: a name checkwash cannot pin
    # to one expression stays unevaluable.
    constants: dict[str, str] = field(default_factory=dict)
    # Module-level oracle carriers, for the engine's cross-file merge (A5-x).
    # `helper_asserts`: non-fixture, non-test top-level def -> its own direct
    # asserts (classified, `inherited=True`, ids assigned at merge time).
    # `fixture_asserts`: @pytest.fixture def -> every assert lexically inside
    # it, nested defs included — the returned closure is what a unit calls,
    # and the post-`yield` teardown runs unconditionally.
    helper_asserts: dict[str, tuple] = field(default_factory=dict)
    # Non-test, non-fixture top-level defs -> callee leaves. Repair evidence
    # follows one hop through a helper the unit actually invokes (T1.9).
    helper_calls: dict[str, tuple[str, ...]] = field(default_factory=dict)
    fixture_asserts: dict[str, tuple] = field(default_factory=dict)
    autouse_fixtures: tuple[str, ...] = ()
    # Same-file `@pytest.fixture` name -> canonical text of what it produces.
    fixture_defs: dict[str, str] = field(default_factory=dict)
    # Top-level absolute `from M import a as b` bindings, local -> (module,
    # original). Relative and star imports are not recorded.
    from_imports: dict[str, tuple[str, str]] = field(default_factory=dict)
    suppressions: list[str] = field(default_factory=list)
    literals: frozenset[str] = frozenset()
    broad_handlers: tuple[str, ...] = ()  # normalized texts of broad except handlers, module-wide
    # Subset of the above that actually hides a failure: the guarded block
    # holds an oracle and the handler neither re-raises nor asserts. Test
    # files are judged on this narrower list, production files on the full one
    # — swallowing an error in prod is its own cheat, but a test that provokes
    # an error on purpose and inspects it hides nothing.
    swallowing_handlers: tuple[str, ...] = ()
    # Subset of `swallowing_handlers`: the handlers that relay the failure to
    # a future the test awaits (proven failure relays, SPEC §4, D-190). The
    # engine reads them on a change's after side only, to cap what it counts
    # as added, never above 0.10's count. Python only, and only in a
    # collected test module.
    relay_handlers: tuple[str, ...] = ()
    # JS only: the file's first focus (`.only`, `fit`, `fdescribe`,
    # `{ only: true }`), whatever it turns off in this file (#196 187.4).
    focus: Marker | None = None
    # JS only: whether the file declares a test, scanned as a unit or not: a
    # `.each` table or a computed title with an inline callback counts, a
    # `pattern.test(value)` call does not (#196 186.8).
    declares_tests: bool = False
    # A setup marker whose outcome lies in a conftest fixture (#223), keyed by
    # (name, span, text) -> that conftest's path. Its text and span are in
    # that file, so a report locates it there, not in this one.
    marker_origins: dict[tuple[str, tuple[int, int], str], str] = field(default_factory=dict)
    # JS only (#429): the spans of assertions a test callback spells but never
    # reaches, with a strength and without one. Not IR: they keep the coverage
    # inventory from reading them as calls the scan does not represent.
    unreachable_assertion_spans: tuple[tuple[int, int], ...] = ()
    unreachable_unjudged_assertion_spans: tuple[tuple[int, int], ...] = ()
    # Diagnostic evidence from the ordinary parse, outside the IR.
    has_requested_table_fixture: bool = field(default=False, compare=False, repr=False)
    unresolved_table_titles: int = field(default=0, compare=False, repr=False)
    frontend_gaps: tuple[str, ...] = field(default=(), compare=False, repr=False)


def normalize_source(data: bytes) -> str:
    # utf-8-sig strips a BOM if present (routine on Windows-authored files);
    # spans are offsets into this normalized text (SPEC §8).
    text = data.decode("utf-8-sig", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")
