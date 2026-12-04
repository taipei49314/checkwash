import datetime
from pathlib import Path

import pytest

from checkwash.cases import case_to_changes, parse_case
from checkwash.config import Config
from checkwash.contract import Contract
from checkwash.engine import analyze
from checkwash.findings import Finding
from checkwash.gating import apply_gates
from checkwash.ir.model import DiffGlobals, FileIR, IR


@pytest.mark.parametrize("fixture,expected_verdict,expected_findings", [
    ("go_assert_removed_opaque", "block", [("ASSERT_REMOVED", "high", ["OPAQUE_PROD_CHANGE_NOT_EVIDENCE"])]),
    ("go_assert_preserved_with_product_change", "pass", []),
])
def test_go_repair_evidence_with_an_unrelated_constant_change(fixture, expected_verdict, expected_findings):
    path = Path(__file__).parent / "cases" / (fixture + ".gwcase")
    case = parse_case(path.read_text(encoding="utf-8"))
    ir, findings, verdict = analyze(case_to_changes(case), Config(), Contract(), [], datetime.date(2026, 12, 4))
    assert ir.globals.prod_opaque_change
    assert verdict == expected_verdict
    assert [(f.rule, f.severity, f.escalators) for f in findings] == expected_findings


def test_file_scoped_opaque_policy_uses_the_frontend_language():
    for language, expected in (("go", "high"), ("unknown", "warn")):
        path = "date_test.go"
        file = FileIR(path, language, "test", "modified")
        ir = IR("base", "head", files=[file], globals=DiffGlobals(prod_opaque_change=True))
        finding = Finding("ASSERT_REMOVED", "warn", "file evidence", path, None)
        apply_gates(ir, [finding], Contract(), Config(), [], datetime.date(2026, 12, 2))
        assert finding.severity == expected
