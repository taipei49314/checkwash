"""Separate deterministic syntax-coverage report; never a tampering verdict."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, replace
import json

from checkwash import __version__
from checkwash.ir.model import IR, judged_as_test
from checkwash.report.context import ReportContext


def _script_language(path: str) -> str:
    if path.lower().endswith((".ts", ".tsx", ".mts", ".cts")):
        return "TypeScript"
    return "JavaScript"


def _language_scopes(ir: IR, context: ReportContext) -> list[dict]:
    python_files = sorted(
        (file for file in ir.files if file.language == "python" and judged_as_test(file)),
        key=lambda file: file.path,
    )
    unanalysed = defaultdict(set)
    for path in context.unanalysed_test_files:
        language = "Python" if path.lower().endswith(".py") else _script_language(path)
        unanalysed[language].add(path)
    scopes = [{
        "language": "Python",
        "scope": "test_units_in_ir",
        "files": [{"path": file.path, "units": len(file.units), "parse_ok": file.parse_ok} for file in python_files],
        "unanalysed_paths": sorted(unanalysed["Python"]),
    }]
    files = context.coverage_files
    gaps = context.coverage_gaps
    if context.coverage_base_paths:
        def snapshot_path(path, side):
            return context.coverage_base_paths.get(path, path) if side == "before" else path

        files = sorted({(source_path, side) for path, side in files
                        if (source_path := snapshot_path(path, side)) is not None},
                       key=lambda row: (row[0], row[1] != "before"))
        gaps = sorted((replace(gap, path=source_path) for gap in gaps
                       if (source_path := snapshot_path(gap.path, gap.side)) is not None),
                      key=lambda gap: (gap.path, gap.side != "before", gap.line, gap.column, gap.callee))
    for language in ("JavaScript", "TypeScript"):
        language_gaps = [asdict(gap) for gap in gaps if _script_language(gap.path) == language]
        scopes.append({
            "language": language,
            "scope": "javascript_assertion_candidates",
            "status": "incomplete" if language_gaps or unanalysed[language] else "no_known_gaps",
            "files": [{"path": path, "side": side} for path, side in files
                      if _script_language(path) == language],
            "gaps": language_gaps,
            "unanalysed_paths": sorted(unanalysed[language]),
        })
    go_files = sorted(set(context.go_files), key=lambda item: (item[0], item[1] != "before"))
    go_gaps = sorted(set(context.go_gaps), key=lambda item: (item[0], item[1] != "before", item[2]))
    scopes.append({
        "language": "Go",
        "scope": "bounded_test_scan",
        "status": "incomplete" if context.go_gaps else "no_known_gaps",
        "files": [{"path": path, "side": side} for path, side in go_files],
        "gaps": [{"path": path, "side": side, "reason": reason}
                 for path, side, reason in go_gaps],
    })
    candidates = defaultdict(set)
    for path, language in context.unsupported_language_tests:
        candidates[language].add(path.replace("\\", "/"))
    for language, paths in sorted(candidates.items()):
        scopes.append({"language": language, "scope": "paths_without_frontend", "paths": sorted(paths)})
    return scopes


def coverage_to_json(ir: IR, context: ReportContext, *, version: int = 1) -> str:
    run = {"base": ir.base, "head": ir.head, "checkwash_version": __version__}
    if version == 1:
        payload = {
            "checkwash_coverage_version": 1, "run": run, "scope": "javascript_assertion_candidates",
            "status": "incomplete" if context.coverage_gaps else "no_known_gaps",
            "files": [{"path": path, "side": side} for path, side in context.coverage_files],
            "gaps": [asdict(gap) for gap in context.coverage_gaps],
        }
    elif version == 2:
        payload = {"checkwash_coverage_version": 2, "run": run, "scopes": _language_scopes(ir, context)}
    else:
        raise ValueError(f"unsupported coverage report version: {version}")
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
