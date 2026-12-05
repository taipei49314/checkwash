"""Source provenance and bounded coverage evidence; never serialized in IR.

Only the bytes actually parsed by the engine may supply a line number.
Inherited assertions retain their source file, including when their text was
specialized at a call site. Ambiguous origins deliberately stay file-level.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import cached_property

from checkwash.change import EngineError
from checkwash.findings import Evidence
from checkwash.frontends.javascript.coverage import CoverageGap, javascript_coverage_gaps
from checkwash.frontends.model import normalize_source


@dataclass
class ImportSnapshot:
    """Resolve a diagnostic's import candidates using one snapshot's names, without reading source."""

    list_paths: Callable[[], Iterable[str]]
    # A working tree may resolve a differently cased or Unicode-equivalent path.
    # Ask its own metadata API for the candidate names without opening their files.
    file_modes: Callable[[list[str]], dict[str, bytes | None]] | None = None
    _modes: dict[str, bytes | None] = field(default_factory=dict, init=False, repr=False)

    @cached_property
    def paths(self) -> frozenset[str] | None:
        try:
            return frozenset(self.list_paths())
        except EngineError:
            return None

    def unique(self, candidates):
        paths = self.paths
        if paths is None:
            return None
        present = paths.intersection(candidates)
        if len(present) != 1:
            return None
        # An opaque directory hides its children. A file at a parent path can also
        # be a committed link. Neither proves that an alternative below it is absent.
        for candidate in candidates:
            if candidate + "/" in paths:
                return None
            parent = candidate
            while "/" in parent:
                parent = parent.rpartition("/")[0]
                if parent in paths or parent + "/" in paths:
                    return None
        target = next(iter(present))
        if self.file_modes is not None:
            missing = [p for p in candidates if p not in self._modes]
            if missing:
                try:
                    self._modes.update(self.file_modes(missing))
                except EngineError:
                    return None
            if self._modes.get(target) not in (b"100644", b"100755"):
                return None
            if any(p != target and (p not in self._modes or self._modes[p] is not None) for p in candidates):
                return None
        return target


@dataclass
class ReportContext:
    collect_locations: bool = True
    coverage_gaps: list[CoverageGap] = field(default_factory=list)
    # Changed test helpers whose unchanged importers the expected-value pass
    # did not read, one message per run (D-206).
    importer_gaps: list[str] = field(default_factory=list)
    # Changed test-shaped files outside the Python and JS/TS test parse gates (0.13, B6).
    unanalysed_test_files: list[str] = field(default_factory=list)
    # Changed test files in languages with no frontend, as `(path, language)` (#671).
    unsupported_language_tests: list[tuple[str, str]] = field(default_factory=list)
    coverage_files: list[tuple[str, str]] = field(default_factory=list)
    _sources: dict[tuple[str, int], str] = field(default_factory=dict)
    _origins: dict[tuple[str, int, tuple[int, int], str], set[str]] = field(
        default_factory=dict
    )
    # For a proved same-name definition, identify the local and imported callables.
    local_definitions: dict[tuple[str, str, tuple[int, int]], tuple[str, str]] = field(default_factory=dict)
    # D-218 is collected only for check's ordinary reports. Both inventories stay lazy.
    analysis_gaps: list[str] = field(default_factory=list)
    gap_snapshots: tuple[ImportSnapshot, ImportSnapshot] | None = None
    gap_base_paths: dict[str, str] = field(default_factory=dict)
    go_files: list[tuple[str, str]] = field(default_factory=list)
    go_gaps: list[tuple[str, str, str]] = field(default_factory=list)
    _go_notes: set[tuple[str, str]] = field(default_factory=set, init=False, repr=False)
    # V1 uses the destination on both sides. V2 omits a base outside the JS/TS test frontend.
    coverage_base_paths: dict[str, str | None] = field(default_factory=dict)

    def snapshot(self, path: str, side: int, data: bytes | None) -> None:
        if self.collect_locations and data is not None:
            self._sources[(path, side)] = normalize_source(data)

    def bind(self, path: str, side: int, item, source_path: str) -> None:
        if not self.collect_locations:
            return
        key = (path, side, item.span, item.text)
        self._origins.setdefault(key, set()).add(source_path)

    def parsed(self, path: str, side: int, parsed) -> None:
        if not self.collect_locations or parsed is None:
            return
        # A setup marker whose outcome lies in a conftest fixture keeps that
        # file's text and span, so it is located there (#223).
        origins = getattr(parsed, "marker_origins", {})
        for unit in parsed.units:
            for item in (*unit.side.assertions, *unit.side.handlers):
                self.bind(path, side, item, path)
            for marker in unit.side.markers:
                self.bind(path, side, marker, origins.get((marker.name, marker.span, marker.text), path))

    def javascript_coverage(self, path: str, side: int, data: bytes | None, parsed) -> None:
        if data is not None and parsed is not None:
            side_name = "before" if side == 0 else "after"
            if parsed.unresolved_table_titles:
                self.analysis_gaps.append(
                    f"analysis incomplete: {path} ({side_name}) has "
                    f"{parsed.unresolved_table_titles} JS/TS table title(s) with an unresolved value"
                )
            if (path, side_name) not in self.coverage_files:
                self.coverage_files.append((path, side_name))
                self.coverage_files.sort(key=lambda item: (item[0], item[1] != "before"))
            self.coverage_gaps.extend(
                javascript_coverage_gaps(data, parsed, path, side_name)
            )
            self.coverage_gaps.sort(key=lambda gap: (
                gap.path, gap.side != "before", gap.line, gap.column, gap.callee,
            ))

    def go_coverage(self, path: str, side: int, data: bytes | None, parsed) -> None:
        if data is None or parsed is None:
            return
        self.go_file_side(path, "before" if side == 0 else "after", parsed.frontend_gaps)

    def go_file_side(self, path: str, side: str, reasons: Iterable[str]) -> None:
        self.go_files.append((path, side))
        for reason in reasons:
            self.go_gaps.append((path, side, reason))
            if (path, reason) not in self._go_notes:
                self._go_notes.add((path, reason))
                self.analysis_gaps.append(f"analysis incomplete: Go test {path!r}: {reason}")

    def location(self, path: str, evidence: Evidence) -> tuple[str, int] | None:
        # Primary locations point to head. Base-only evidence is not a span
        # in that file and must not be projected onto the new contents.
        origins = self._origins.get((path, 1, evidence.span, evidence.text), set())
        if len(origins) != 1:
            return None
        origin = next(iter(origins))
        source = self._sources.get((origin, 1))
        start, end = evidence.span
        if source is None or not 0 <= start < end <= len(source):
            return None
        return origin, source.count("\n", 0, start) + 1
