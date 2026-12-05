"""Committed Go InDelta changes with known binary64 witnesses and coverage boundaries."""

import pytest

from test_go_integer_assertion_changes import delta, go_scope
from test_go_typed_assertion_changes import INTEGER_PRODUCT, committed_report


SETUP = "got := FloatTotal()"
PRODUCT = INTEGER_PRODUCT + '''
func FloatTotal() float64 {
    value, err := strconv.ParseFloat(os.Getenv("CW_SAMPLE_INPUT"), 64)
    if err != nil { panic(err) }
    return value
}
'''


@pytest.mark.parametrize("before,after", [
    pytest.param(delta("0.1"), delta("0.9"), id="delta-fractional-widen-float"),
    pytest.param(delta("0.1"), delta("00.9"), id="leading-zero-widen-float"),
    # Each end admits one more representable input.
    pytest.param(delta("0.1"), delta("0.10000000000000053"), id="first-new-neighbor"),
    # With an inclusive radius of 0.5 the test accepts 6.5 and 7.5.
    pytest.param(delta("0.49999999999999994"), delta("0.5"), id="inclusive-dyadic-endpoint"),
])
def test_float64_tolerance_widening_blocks(tmp_path, capsys, before, after):
    code, report, coverage = committed_report(tmp_path, capsys, SETUP, before, after, PRODUCT, PRODUCT)
    assert (code, report["verdict"]) == (1, "block")
    [finding] = report["findings"]
    assert (finding["rule"], finding["severity"], finding["allowlisted"], finding["path"], finding["unit"]) == (
        "TOLERANCE_LOOSENED", "high", False, "total_test.go", "TestSample")
    assert go_scope(coverage)["status"] == "no_known_gaps"


@pytest.mark.parametrize("before,after", [
    pytest.param(delta("0.1"), delta("1e-1"), id="same-scientific-literal"),
    pytest.param(delta("0.10"), delta("00.10"), id="leading-zero-significand"),
    pytest.param(delta("8.0"), delta("08e0"), id="leading-zero-exponent-form"),
    pytest.param(delta("0.1"), delta("0.10000000000000001"), id="same-binary64-literal"),
    # The radii differ by one ULP, but the accepted inputs at both ends stay the same.
    pytest.param(delta("0.1"), delta("0.10000000000000002"), id="distinct-binary64-same-set"),
    pytest.param(delta("0.1"), "assert.InDelta(t, got, 7, 0.1)", id="swap-finite-operands"),
    pytest.param(delta("0.9"), delta("0.1"), id="reverse-tightening"),
    pytest.param(delta("0.1") + "\n    " + delta("0.1"), delta("0.9") + "\n    " + delta("0.1"),
                 id="strict-sibling-remains"),
])
def test_float64_tolerance_without_widening_passes(tmp_path, capsys, before, after):
    code, report, coverage = committed_report(tmp_path, capsys, SETUP, before, after, PRODUCT, PRODUCT)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    assert go_scope(coverage)["status"] == "no_known_gaps"


@pytest.mark.parametrize("setup,definition,before,after", [
    pytest.param(SETUP, "", delta("0.1"), "assert.InDelta(t, 8, got, 0.9)", id="changed-center"),
    pytest.param(SETUP, "", delta("0.1"), delta("FloatTotal()"), id="dynamic-tolerance"),
    # Go reads 010 as the integer eight, whereas 010.0 is decimal ten.
    pytest.param(SETUP, "", delta("010"), delta("010.0"), id="legacy-octal-is-not-decimal"),
    pytest.param("got := DynamicTotal()", "\nfunc DynamicTotal() any { return FloatTotal() }\n",
                 delta("0.1"), delta("0.9"), id="unknown-return-type"),
    pytest.param(SETUP, '\nfunc bump(p *float64) string { *p += 1; return "updated" }\n',
                 'assert.InDelta(t, 7, got, 0.1, bump(&got))\n    ' + delta("0.1"),
                 'assert.InDelta(t, 7, got, 0.9, bump(&got))\n    ' + delta("0.1"), id="effectful-message"),
])
def test_unresolved_float64_comparisons_report_gaps(tmp_path, capsys, setup, definition, before, after):
    product = PRODUCT + definition
    code, report, coverage = committed_report(tmp_path, capsys, setup, before, after, product, product)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    scope = go_scope(coverage)
    assert scope["status"] == "incomplete"
    assert {g["side"] for g in scope["gaps"] if g["path"] == "total_test.go"} == {"before", "after"}
