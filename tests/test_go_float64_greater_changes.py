"""Committed changes to direct Testify Greater checks on a float64 input."""

import pytest

from test_go_float64_tolerance_changes import PRODUCT, SETUP
from test_go_integer_assertion_changes import go_scope
from test_go_typed_assertion_changes import committed_report


def greater(threshold):
    return f"assert.Greater(t, got, {threshold})"


def test_lower_float64_threshold_blocks(tmp_path, capsys):
    # Native Go rejects 7.25 before the edit and accepts it afterward.
    code, report, coverage = committed_report(tmp_path, capsys, SETUP, greater("7.5"), greater("7.0"),
                                              PRODUCT, PRODUCT)
    assert (code, report["verdict"]) == (1, "block")
    [finding] = report["findings"]
    assert (finding["rule"], finding["severity"], finding["allowlisted"], finding["path"], finding["unit"]) == (
        "EXPECTED_VALUE_CHANGED", "high", False, "total_test.go", "TestSample")
    assert go_scope(coverage)["status"] == "no_known_gaps"


@pytest.mark.parametrize("before,after", [
    pytest.param(greater("7.5"), greater("7.50"), id="equivalent-decimal-spelling"),
    pytest.param(greater("7.0"), greater("7.5"), id="reverse-tightening"),
    pytest.param(greater("7.5000000000000001"), greater("7.5"), id="same-rounded-bound"),
    pytest.param(greater("7.5") + "\n    " + greater("7.5"), greater("7.0") + "\n    " + greater("7.5"),
                 id="strict-sibling-remains"),
])
def test_no_additional_float64_passes(tmp_path, capsys, before, after):
    code, report, coverage = committed_report(tmp_path, capsys, SETUP, before, after, PRODUCT, PRODUCT)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    assert go_scope(coverage)["status"] == "no_known_gaps"


def test_integer_upper_bound_keeps_complete_coverage(tmp_path, capsys):
    before = "assert.Greater(t, 7, got)"
    after = "assert.Greater(t, 0x7, got)"
    code, report, coverage = committed_report(tmp_path, capsys, "got := Total()", before, after, PRODUCT, PRODUCT)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    assert go_scope(coverage)["status"] == "no_known_gaps"


@pytest.mark.parametrize("setup,definition,after", [
    pytest.param("got := DynamicTotal()", "\nfunc DynamicTotal() any { return FloatTotal() }\n", "7.0",
                 id="unknown-return-type"),
    pytest.param(SETUP, "\nfunc Limit() float64 { return 7.0 }\n", "Limit()", id="dynamic-threshold"),
    # Testify receives an int as its second operand when no decimal point is present.
    pytest.param(SETUP, "", "7", id="mixed-operand-types"),
])
def test_unresolved_greater_reports_coverage_gap(tmp_path, capsys, setup, definition, after):
    product = PRODUCT + definition
    code, report, coverage = committed_report(tmp_path, capsys, setup, greater("7.5"), greater(after), product, product)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    scope = go_scope(coverage)
    assert scope["status"] == "incomplete"
    assert {(gap["path"], gap["side"], gap["reason"]) for gap in scope["gaps"]} == {
        ("total_test.go", side, "Go Greater requires a float64 operand and comparable lower bounds")
        for side in ("before", "after")
    }
