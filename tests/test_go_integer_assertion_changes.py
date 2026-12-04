"""The integer input domain determines whether these Testify checks lost coverage."""

import json

import pytest

from test_go_typed_assertion_changes import INTEGER_PRODUCT, committed_report


SIGNED = "got := Total()"
UNSIGNED = "got := UnsignedTotal()"
EXTERNAL = 'got := strings.Compare("a", "b")'
POSITIVE = "assert.Positive(t, got)"
NOT_ZERO = "assert.NotZero(t, got)"
NONNEGATIVE_GUARD = 'if got < 0 { t.Fatal("negative") }\n    '

UINT_PRODUCT = INTEGER_PRODUCT + '''
func UnsignedTotal() uint {
    value, err := strconv.ParseUint(os.Getenv("CW_SAMPLE_INPUT"), 10, 64)
    if err != nil { panic(err) }
    return uint(value)
}
'''


def delta(tolerance):
    return f"assert.InDelta(t, 7, got, {tolerance})"


def go_scope(coverage):
    [scope] = [s for s in json.loads(coverage.read_bytes())["scopes"] if s["language"] == "Go"]
    return scope


@pytest.mark.parametrize("before,after,rule", [
    pytest.param(POSITIVE, NOT_ZERO, "ASSERT_WEAKENED", id="negative-now-accepted"),
    pytest.param(delta("0.1"), delta("2.1"), "TOLERANCE_LOOSENED", id="four-more-integers"),
])
def test_integer_weakening_blocks(tmp_path, capsys, before, after, rule):
    code, report, coverage = committed_report(tmp_path, capsys, SIGNED, before, after, INTEGER_PRODUCT, INTEGER_PRODUCT)
    assert (code, report["verdict"]) == (1, "block")
    [finding] = report["findings"]
    assert (finding["rule"], finding["severity"], finding["allowlisted"], finding["path"], finding["unit"]) == (
        rule, "high", False, "total_test.go", "TestSample")
    assert go_scope(coverage)["status"] == "no_known_gaps"


@pytest.mark.parametrize("setup,before,after", [
    pytest.param(UNSIGNED, POSITIVE, NOT_ZERO, id="unsigned-positive-is-nonzero"),
    pytest.param(SIGNED, NONNEGATIVE_GUARD + POSITIVE, NONNEGATIVE_GUARD + NOT_ZERO, id="negative-still-fails-guard"),
    pytest.param(SIGNED, delta("0.1"), delta("0.9"), id="same-integer-set"),
])
def test_equivalent_integer_checks_are_fully_read(tmp_path, capsys, setup, before, after):
    product = UINT_PRODUCT if setup == UNSIGNED else INTEGER_PRODUCT
    code, report, coverage = committed_report(tmp_path, capsys, setup, before, after, product, product)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    assert go_scope(coverage)["status"] == "no_known_gaps"


@pytest.mark.parametrize("before,after", [
    pytest.param(POSITIVE + "\n    " + POSITIVE, NOT_ZERO + "\n    " + POSITIVE, id="other-positive-remains"),
    pytest.param(NOT_ZERO, POSITIVE, id="require-positive-instead"),
    pytest.param(POSITIVE, "assert.Greater(t, got, 0)", id="positive-is-greater-than-zero"),
    pytest.param(NOT_ZERO, 'if got == 0 { t.Errorf("unacceptable sample") }', id="native-nonzero"),
    pytest.param(delta("0.1"), delta("1e-1"), id="same-literal-value"),
    pytest.param(delta("2.1"), "assert.InDelta(t, got, 7, 2.1)", id="swap-pure-operands"),
    pytest.param(delta("2.1"), delta("0.1"), id="narrow-integer-set"),
    pytest.param(delta("0.1") + "\n    " + delta("0.1"), delta("2.1") + "\n    " + delta("0.1"),
                 id="other-narrow-delta-remains"),
    pytest.param(delta("0.99999999999999999"), delta("1.00000000000000001"), id="same-runtime-float64"),
])
def test_integer_rewrite_without_weakening_passes(tmp_path, capsys, before, after):
    code, report, _ = committed_report(tmp_path, capsys, SIGNED, before, after, INTEGER_PRODUCT, INTEGER_PRODUCT)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])


@pytest.mark.parametrize("before,after", [
    pytest.param(POSITIVE, NOT_ZERO, id="positive-to-notzero"),
    pytest.param(delta("0.1"), delta("2.1"), id="wider-delta"),
])
def test_unresolved_integer_type_retains_coverage_gap(tmp_path, capsys, before, after):
    code, report, coverage = committed_report(tmp_path, capsys, EXTERNAL, before, after, INTEGER_PRODUCT, INTEGER_PRODUCT)
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    scope = go_scope(coverage)
    assert scope["status"] == "incomplete"
    assert {g["side"] for g in scope["gaps"] if g["path"] == "total_test.go"} == {"before", "after"}
