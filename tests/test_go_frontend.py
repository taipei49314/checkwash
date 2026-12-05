import datetime
import json
import subprocess

import pytest

from checkwash.change import FileChange, UnreadSide
from checkwash import cli
from checkwash.config import Config
from checkwash.contract import Contract
from checkwash.engine import analyze
from checkwash.frontends.go.frontend import parse_go
from checkwash.frontends.go.tokens import MAX_BYTES
from checkwash.report.context import ReportContext
from checkwash.report.coverage import coverage_to_json


HEADER = '''package clock
import (
    unit "testing"
    verify "github.com/stretchr/testify/assert"
    "github.com/stretchr/testify/require"
)
'''


def module(body, name="TestClock"):
    return (HEADER + f"func {name}(check *unit.T) {{\n{body}\n}}\n").encode()


def test_top_level_test_names_follow_go_unicode_letter_categories():
    # Go excludes a lowercase letter (Ll) after Test. ª and ʰ are letters
    # that Python also treats as lowercase, and ͺ is not a Python identifier.
    collected = ["Test", "Testª", "Testʰ", "Testͺ", "Testʕ", "TestÉ", "Test_2", "Test2nd"]
    names = collected + ["Testalpha", "Testé", "Testaͺ"]
    source = HEADER + "".join(f"func {name}(t *unit.T) {{ t.Helper() }}\n" for name in names)
    parsed = parse_go(source.encode())
    assert not parsed.frontend_gaps
    assert [unit.qualname for unit in parsed.units] == collected


def check(before, after, path="clock_test.go", old=None):
    status = "added" if before is None else "deleted" if after is None else "modified"
    context = ReportContext()
    ir, findings, verdict = analyze([FileChange(path, status, before, after, old_path=old)], Config(),
                                    Contract(), [], datetime.date(2026, 12, 2), report_context=context)
    return ir, findings, verdict, context


@pytest.mark.parametrize("operator,predicate,positive", [
    ("!=", "eq_strict", True), ("==", "eq_strict", False), ("<=", "le", False),
    (">=", "ge", False), ("<", "lt", False), (">", "gt", False),
])
def test_failure_guard_states_inverse_of_failure_condition(operator, predicate, positive):
    source = module(f'if got {operator} 7 {{ check.Errorf("got %d", got) }}')
    parsed = parse_go(source)
    [unit] = parsed.units
    [assertion] = unit.side.assertions
    assert (assertion.predicate, assertion.positive, assertion.left, assertion.right_literal) == (
        predicate, positive, "got", "7")
    assert source.decode()[slice(*assertion.span)] == assertion.text
    assert not parsed.frontend_gaps


def failure_guard_source(condition):
    return module(f'if {condition} {{ check.Fatal("unexpected value") }}')


def test_failure_guard_aligns_equivalent_forms_and_keeps_the_source_spelling():
    for before, after, predicate, positive, subject in (
        ("got != 7", "!(7 == got)", "eq_strict", True, "got"),
        ("got >= 7", "((7 <= got))", "ge", False, "got"),
        ("err != nil", "nil != err", "is_null", True, "err"),
        ('s == "ok"', '"ok" == s', "eq_strict", False, "s"),
        ("!ready", "!(!(!ready))", "truthy", True, "ready"),
    ):
        source = failure_guard_source(after)
        ir, findings, verdict, context = check(failure_guard_source(before), source)
        assert (verdict, findings, context.go_gaps) == ("pass", [], []), after
        [unit] = ir.files[0].units
        [fact] = unit.after.assertions
        assert (fact.predicate, fact.positive, fact.left) == (predicate, positive, subject)
        assert source.decode()[slice(*fact.span)] == fact.text == "if " + after


def test_failure_guard_detects_direct_weakening_through_signed_or_reversed_predicates():
    for before, after in (
        ("!(7 == got)", "(got <= 0)"),
        ("got >= 7", "7 < got"),
        ("!(got != 7)", "(got != 7)"),
        ("!ready", "!!ready"),
    ):
        old, new = failure_guard_source(before), failure_guard_source(after)
        _, findings, verdict, context = check(old, new)
        assert verdict == "block" and not context.go_gaps, (before, after)
        assert any(f.rule == "ASSERT_WEAKENED" and f.severity == "high" for f in findings)


def test_failure_guard_keeps_unordered_floats_and_compound_conditions_distinct():
    # Both comparisons are false for NaN. Only the first guard fails on it.
    ir, findings, verdict, context = check(failure_guard_source("!(got < 7)"), failure_guard_source("got >= 7"))
    assert verdict == "block" and not context.go_gaps
    unit, = ir.files[0].units
    before, = unit.before.assertions
    after, = unit.after.assertions
    assert (before.predicate, before.positive, after.predicate, after.positive) == ("lt", True, "ge", False)
    assert any(f.rule == "ASSERT_WEAKENED" for f in findings)

    _, findings, _, context = check(failure_guard_source("ready && ok"), failure_guard_source("!(ready || ok)"))
    assert not findings
    assert {side for _, side, _ in context.go_gaps} == {"before", "after"}


def test_import_binding_testify_operand_order_and_unknown_strength():
    source = module('verify.Equal(check, 7, got)\nrequire.Greater(check, got, 3)\nverify.JSONEq(check, expected, actual)')
    parsed = parse_go(source)
    facts = parsed.units[0].side.assertions
    assert [(a.form, a.left, a.right_literal) for a in facts] == [
        ("compare_eq", "got", "7"), ("compare_ord", "got", "3"), ("unknown", "", None)]
    assert facts[-1].strength is None
    assert parsed.frontend_gaps == ("Testify method outside the strength inventory",)


@pytest.mark.parametrize("before,after", [
    ("verify.Greater(check, got, 2)", "require.Less(check, 2, got)"),
    ("verify.Equal(check, 7, got)", "require.True(check, got == 7)"),
    ("verify.False(check, got != 7)", "require.True(check, 7 == got)"),
    ("verify.True(check, ready)", "require.False(check, !ready)"),
])
def test_equivalent_testify_spellings_keep_evidence(before, after):
    setup = "got := 7\nready := got > 0\n"
    ir, findings, verdict, ctx = check(module(setup + before), module(setup + after))
    unit = ir.files[0].units[0]
    assert verdict == "pass" and not findings and not ctx.go_gaps
    old, new = unit.before.assertions[0], unit.after.assertions[0]
    assert (old.predicate, old.positive, old.left) == (new.predicate, new.positive, new.left)


def test_testify_boolean_weakening_reaches_gate_and_unordered_negation_is_preserved():
    setup = "got := 7\n"
    _, findings, verdict, _ = check(module(setup + "require.True(check, got == 7)"),
                                    module(setup + "require.True(check, got >= 7)"))
    assert verdict == "block" and {f.rule for f in findings} == {"ASSERT_WEAKENED"}
    parsed = parse_go(module("verify.False(check, got < 7.0)"))
    [assertion] = parsed.units[0].side.assertions
    assert (assertion.predicate, assertion.positive, assertion.left, assertion.right_literal) == ("lt", False, "got", "7.0")


def test_testify_compound_boolean_reports_partial_evidence_and_long_negations_are_bounded():
    parsed = parse_go(module("verify.True(check, a && b)\nrequire.False(check, " + "!" * 12001 + "ready)"))
    compound, direct = parsed.units[0].side.assertions
    assert compound.strength is None and parsed.frontend_gaps
    assert (direct.predicate, direct.positive, direct.left) == ("truthy", True, "ready")


@pytest.mark.parametrize("before,after", [
    ("verify.NoError(check, err)", "require.Nil(check, err)"),
    ("if err != nil { check.Fail() }", "require.Nil(check, err)"),
    ("verify.NotNil(check, err)", "require.Error(check, err)"),
    ("if got != want { check.Fail() }", "require.Equal(check, want, got)"),
    ("if got != 7 { check.Fail() }", "require.Equal(check, 7, got)"),
])
def test_cross_api_comparisons_with_unresolved_types_report_both_sides(before, after):
    _, _, _, ctx = check(module(before), module(after))
    assert [(side, reason) for _, side, reason in ctx.go_gaps] == [
        (side, "Go and Testify comparison semantics depend on operand types") for side in ("before", "after")]


def test_unresolved_comparison_preserves_independent_weakening_in_same_file():
    before = module("require.NoError(check, err)\nverify.Equal(check, 7, got)")
    after = module("require.Nil(check, err)\nverify.Greater(check, got, 2)")
    _, findings, verdict, ctx = check(before, after)
    assert verdict == "block" and {f.rule for f in findings} == {"ASSERT_WEAKENED"} and ctx.go_gaps


@pytest.mark.parametrize("direct,comparison", [
    ("if !ok { check.Fail() }", "if ok == false { check.Fail() }"),
    ("if ok { check.Fail() }", "if ok != false { check.Fail() }"),
    ("verify.True(check, ok)", "require.Equal(check, true, ok)"),
    ("verify.False(check, ok)", "require.Equal(check, false, ok)"),
])
def test_unique_proven_bool_rewrites_keep_polarity_and_disclose_unresolved_binding(direct, comparison):
    setup = "ok := input() == 7\n"
    for old, new in ((direct, comparison), (comparison, direct)):
        ir, findings, verdict, ctx = check(module(setup + old), module(setup + new))
        unit = ir.files[0].units[0]
        a, b = unit.before.assertions[0], unit.after.assertions[0]
        assert (a.predicate, a.positive, a.left) == (b.predicate, b.positive, b.left)
        assert verdict == "pass" and not findings
        assert [(side, reason) for _, side, reason in ctx.go_gaps] == [
            (side, "Go true or false binding in a boolean rewrite requires package context") for side in ("before", "after")]


def test_boolean_rewrite_requires_same_proven_subject_and_preserves_other_assertions():
    setup = "ok := input() == 7\n"
    direct, equality = "if !ok { check.Fail() }", "if ok == false { check.Fail() }"
    for prefix in ("false := 1 == 1\n", "const false = 1 == 1\n"):
        ir, findings, verdict, ctx = check(module(prefix + setup + direct), module(prefix + setup + equality))
        assert ir.files[0].units[0].after.assertions[0].predicate == "eq_strict"
        assert findings and verdict == "block" and ctx.go_gaps
    for before, after in ((direct, equality), (setup + direct, setup + equality.replace("ok", "other")),
                          (setup + direct, setup.replace("== 7", ">= 1") + equality),
                          (setup + direct, setup + "ok = other()\n" + equality),
                          (setup + direct + "\n" + direct, setup + equality)):
        ir, _, _, _ = check(module(before), module(after))
        assert ir.files[0].units[0].after.assertions[0].predicate == "eq_strict"
    ir, findings, verdict, ctx = check(module(setup + direct + "\nverify.Equal(check, 7, got)"),
                                       module(setup + equality + "\nverify.Greater(check, got, 2)"))
    assert ir.files[0].units[0].after.assertions[0].predicate == "truthy" and ctx.go_gaps
    assert verdict == "block" and {f.rule for f in findings} == {"ASSERT_WEAKENED"}


def test_report_context_tracks_both_sides_deduplicating_gap_notice():
    source = module('if enabled { check.Skip("optional") }')
    ir, findings, verdict, ctx = check(source, source + b"// trailing comment\n")
    assert (ir.files[0].language, ir.files[0].role, findings, verdict) == ("go", "test", [], "pass")
    assert ctx.go_files == [("clock_test.go", "before"), ("clock_test.go", "after")]
    assert [(p, s) for p, s, reason in ctx.go_gaps] == ctx.go_files
    assert len(ctx.analysis_gaps) == 1
    assert not ctx.unsupported_language_tests


def test_literal_subtest_is_distinct_and_skip_has_a_source_span():
    source = module('check.Run("afternoon", func(child *unit.T) { child.Skip("later") })')
    parsed = parse_go(source)
    assert [unit.qualname for unit in parsed.units] == ["TestClock", "TestClock/afternoon"]
    [marker] = parsed.units[1].side.markers
    assert source.decode()[slice(*marker.span)] == 'child.Skip("later")'
    assert not parsed.units[0].side.markers


def test_literal_subtest_spaces_have_the_same_name_as_the_runner_uses():
    src = module('check.Run("after noon", func(child *unit.T) { child.Helper() })')
    ir, findings, _, ctx = check(src, src.replace(b"after noon", b"after_noon"))
    assert not ctx.go_gaps and not findings
    assert [unit.qualname for unit in ir.files[0].units] == ["TestClock", "TestClock/after_noon"]


def subtest_file(body):
    return ('package clock\nimport unit "testing"\nfunc TestClock(check *unit.T) {\n' + body + '\n}\n').encode()


def test_go_literal_spellings_align_the_same_subtest_and_keep_evidence_offsets():
    for spelling, name in (
        (r'"\x64ay"', "day"), (r'"\144ay"', "day"), (r'"\U00000064ay"', "day"),
        (r'"morning\vlight"', "morning_light"), ('`da\ry`', "day"),
        ('"morning\rlight"', "morning_light"), ('`morning\r\nlight`', "morning_light"),
    ):
        body = 'check.Run(TITLE, func(child *unit.T) { child.Skip("later") })'
        before = subtest_file(body.replace("TITLE", f'"{name}"'))
        after = b"\xef\xbb\xbf" + subtest_file(body.replace("TITLE", spelling)).replace(b"package clock\n", b"package clock\r\n")
        ir, findings, _, ctx = check(before, after)
        assert not ctx.go_gaps and not findings, spelling
        _, unit = ir.files[0].units
        assert unit.qualname == f"TestClock/{name}"
        [marker] = unit.after.markers
        normalized = after.decode("utf-8-sig").replace("\r\n", "\n")
        assert normalized[slice(*marker.span)] == marker.text == 'child.Skip("later")'


def test_go_literal_reader_rejects_illegal_escapes_and_keeps_non_ascii_names_out_of_scope():
    for spelling in (r'"bad\/name"', r'"\400"', r'"\uD83D\uDE00"', r'"\U00110000"', r'"\x7"', r'"\xff"', '"café"'):
        src = subtest_file(f'check.Run({spelling}, func(child *unit.T) {{ child.Helper() }})')
        ir, findings, _, ctx = check(subtest_file("check.Helper()"), src)
        assert ctx.go_gaps and not ir.files[0].units and not findings, spelling
    invalid_message = subtest_file(r'if true { check.Error("bad\/message") }')
    _, findings, _, ctx = check(subtest_file('if true { check.Error("earlier") }'), invalid_message)
    assert ctx.go_gaps and not findings


def test_lone_cr_keeps_go_comments_and_statements_on_the_same_physical_line():
    source = subtest_file('check.Run("day", func(child *unit.T) { child.Helper() })\n// note\rcheck.Skip("later")')
    ir, findings, _, ctx = check(source, source.replace(b"later", b"tomorrow"))
    assert not ctx.go_gaps and not findings
    assert not ir.files[0].units[0].after.markers
    mixed = subtest_file('check.Run("day", func(child *unit.T) { child.Helper() })\r\n// note\r'
                         'check.Skip("later")\ncheck.Log("done")')
    assert not parse_go(mixed).units[0].side.markers


TABLE = '''cases := []struct { name string; expected int }{
    {"noon", 12},
    {name: "midnight", expected: 0},
}
for _, tc := range cases {
    check.Run(tc.name, func(child *unit.T) {
        if got != tc.expected { child.Fatal("hour") }
    })
}'''


def test_table_subtest_binds_callback_and_records_literal_rows():
    parsed = parse_go(module(TABLE))
    assert not parsed.frontend_gaps
    _, child = parsed.units
    assert child.side.param_cases == 2
    assert child.side.param_rows[0].rows == (('"noon"', "12"), ('"midnight"', "0"))
    assert child.side.assertions[0].operand_source == "tc.expected"
    after = module(TABLE.replace('    {name: "midnight", expected: 0},\n', ""))
    ir, findings, verdict, ctx = check(module(TABLE), after)
    [table] = [u for u in ir.files[0].units if u.qualname.endswith("/<cases>")]
    assert table.delta.param_cases_removed == 1
    assert findings and verdict == "block"


def test_standard_and_testify_semantics_reach_normal_rules():
    ir, findings, verdict, ctx = check(module('if got != 7 { check.Fatal("hour") }'),
                                       module('if got <= 0 { check.Fatal("hour") }'))
    assert [f.rule for f in findings] == ["ASSERT_WEAKENED"]
    assert verdict == "block" and ir.files[0].language == "go"
    ir, findings, verdict, ctx = check(module('verify.Equal(check, 7, got)'), module('check.Skip("optional")'))
    assert "TEST_DISABLED" in {f.rule for f in findings} and verdict == "block"


def test_unread_side_cannot_manufacture_unit_loss():
    valid = module('verify.Equal(check, 7, got)')
    for unread in (valid[:-3], b" " * (MAX_BYTES + 1), b"\xff", b"", b"// comment", b"random input",
                   b"package clock\nrandom input", b"package\n", b"package clock\nfunc TestClock",
                   b"package clock\nimport", b"package clock\nvar x ="):
        ir, findings, verdict, ctx = check(valid, unread)
        assert not ir.files[0].parse_ok and not ir.files[0].units
        assert ctx.go_gaps and findings == []


def test_comments_strings_unrelated_packages_and_non_tests_do_not_supply_assertions():
    source = module('value := `verify.Equal(check, 3, x)`\n// check.Skip("ignored")\nother.Equal(check, 4, x)')
    parsed = parse_go(source)
    assert len(parsed.units) == 1
    assert not parsed.units[0].side.assertions and not parsed.units[0].side.markers
    assert parse_go(module('check.Skip("ignore")', name="Testhelper")).units == []
    renamed_import = source.replace(b'"github.com/stretchr/testify/assert"', b'"example.org/other/assert"')
    assert not parse_go(renamed_import).units[0].side.assertions


def test_role_and_collection_continuity_for_a_go_rename():
    source = module("verify.True(check, enabled)")
    ir, findings, verdict, ctx = check(source, source, "clock.go", "clock_test.go")
    assert {f.path: f.role for f in ir.files} == {"clock_test.go": "test", "clock.go": "prod"}
    assert not ir.globals.prod_opaque_change
    assert "TEST_DISABLED" in {f.rule for f in findings}


def test_go_rename_only_splits_identified_units_under_the_same_special_role():
    config = Config()
    old, new = "notes/clock_test.go", "notes/clock.go"
    config.roles["docs"] = ["notes/**"]
    for source, proves_test in ((b"// draft\n", False), (module("check.Helper()"), True)):
        change = FileChange(new, "modified", source, source, old_path=old)
        ctx = ReportContext()
        ir, findings, _ = analyze([change], config, Contract(), [], datetime.date(2026, 12, 2), report_context=ctx)
        assert ctx.go_files == [(old, "before")]
        assert all(file.role == "docs" for file in ir.files)
        if proves_test:
            assert {file.path for file in ir.files} == {old, new}
            assert "TEST_DISABLED" in {f.rule for f in findings} and not ctx.go_gaps
        else:
            assert [file.path for file in ir.files] == [new]
            assert ctx.go_gaps and not findings


def test_valid_package_only_really_removes_a_unit_and_bom_offsets_match():
    source = module("if !enabled { check.Fail() }")
    parsed = parse_go(b"\xef\xbb\xbf" + source.replace(b"\n", b"\r\n"))
    [assertion] = parsed.units[0].side.assertions
    assert (assertion.predicate, assertion.positive) == ("truthy", True)
    assert source.decode()[slice(*assertion.span)] == assertion.text
    assert parse_go(module("if broken { check.FailNow() }")).units[0].side.assertions[0].positive is False
    ir, findings, verdict, ctx = check(source, b"package clock\n")
    assert ir.files[0].parse_ok and not ctx.go_gaps
    assert {f.rule for f in findings} == {"TEST_DISABLED"}


@pytest.mark.parametrize("prefix,path", [
    ("//go:build integration\n\n", "clock_test.go"),
    ("// +build linux\n\n", "clock_test.go"),
    ("", "clock_windows_test.go"),
    ("", "clock_linux_amd64_test.go"),
])
def test_target_dependent_sources_report_a_coverage_gap(prefix, path):
    valid = module("if !enabled { check.Fail() }")
    ir, findings, verdict, ctx = check(valid, prefix.encode() + valid, path)
    assert not ir.files[0].parse_ok and not findings
    assert ctx.go_gaps and all("require a target" in reason for _, _, reason in ctx.go_gaps)


def test_build_text_inside_a_block_comment_is_ordinary_documentation():
    parsed = parse_go(b"/*\n//go:build windows\n*/\n" + module("check.Helper()"))
    assert parsed.parse_ok and not parsed.frontend_gaps


def test_partial_root_is_withdrawn_from_both_sides_and_other_roots_still_compare():
    first = module('verify.Equal(check, 7, got)')
    other = b'func TestOther(check *unit.T) { verify.Equal(check, 7, got) }\n'
    old = first + other
    new = module('if enabled { check.Log("active") }\ncheck.Skip("setup")') + other.replace(
        b"verify.Equal(check, 7, got)", b"verify.Greater(check, got, 0)")
    ir, findings, verdict, ctx = check(old, new)
    assert [unit.qualname for unit in ir.files[0].units] == ["TestOther"]
    assert [(f.unit, f.rule) for f in findings] == [("TestOther", "ASSERT_WEAKENED")]
    assert len(ctx.go_gaps) == 1
    added_ir, _, _, _ = check(None, new)
    assert [unit.qualname for unit in added_ir.files[0].units] == ["TestOther"]


@pytest.mark.parametrize("line", [
    'v := verify.New(check)\nv.Equal(7, got)', 'helper(check)', 'check = other',
    'var verify = other', 'verify, n := other, 1',
])
def test_indirect_or_rebound_testing_apis_are_visible_unknowns(line):
    ir, findings, verdict, ctx = check(module("verify.Equal(check, 7, got)"), module(line))
    assert ctx.go_gaps and not ir.files[0].units and not findings


def test_carried_unread_change_records_affected_go_sides_without_ir():
    ctx = ReportContext()
    path = "clock_test.go"
    unread = UnreadSide(path, "head", 2_000_000, 1_000_000)
    changed = FileChange(path, "modified", module("check.Helper()"), None, unread=(unread,))
    ir, findings, _ = analyze([changed], Config(), Contract(), [], datetime.date(2026, 12, 2), report_context=ctx)
    assert not ir.files and not findings
    assert [side for _, side, reason in ctx.go_gaps] == ["before", "after"]
    assert len(ctx.analysis_gaps) == 1


def test_go_coverage_orders_scanned_and_set_aside_files_together():
    changes = []
    for path in ("z_test.go", "m_test.go"):
        unread = UnreadSide(path, "head", 2_000_000, 1_000_000)
        changes.append(FileChange(path, "modified", module("check.Helper()"), None, unread=(unread,)))
    source = module('if enabled { check.Log("active") }\nverify.JSONEq(check, expected, actual)')
    changes.append(FileChange("a_test.go", "added", None, source))
    for inputs in (changes, list(reversed(changes))):
        ctx = ReportContext()
        ir, _, _ = analyze(inputs, Config(), Contract(), [], datetime.date(2026, 12, 2), report_context=ctx)
        # A report consumer may request coverage for a side more than once.
        ctx.go_coverage("a_test.go", 1, source, parse_go(source))
        scopes = json.loads(coverage_to_json(ir, ctx, version=2))["scopes"]
        [go] = [scope for scope in scopes if scope["language"] == "Go"]
        affected = [{"path": path, "side": side} for path in ("m_test.go", "z_test.go") for side in ("before", "after")]
        assert go["files"] == [{"path": "a_test.go", "side": "after"}, *affected]
        scanned = [{"path": "a_test.go", "side": "after", "reason": reason}
                   for reason in ("Go conditional outside the supported failure guard",
                                  "Testify method outside the strength inventory")]
        assert go["gaps"] == scanned + [{**side, "reason": "Go change set aside at source byte limit"} for side in affected]


@pytest.mark.parametrize("body,reason", [
    ("x := " + "(" * 97 + "1" + ")" * 97, "Go delimiter nesting limit reached"),
    ("x := 0\n" + "x++\n" * 11_000, "Go token limit reached"),
    ("\n".join(f'check.Run("hour{i}", func(child *unit.T) {{}})' for i in range(256)),
     "Go test unit or subtest depth limit reached"),
    ('cases := []struct { name string }{' + '{"noon"},' * 257 + '}', "Go literal table row limit reached"),
], ids=["nesting", "tokens", "units", "rows"])
def test_each_scanner_budget_withdraws_whole_file(body, reason):
    ir, findings, _, ctx = check(module("check.Helper()"), module(body))
    assert not ir.files[0].parse_ok and not ir.files[0].units and not findings
    assert ctx.go_gaps == [("clock_test.go", "after", reason)]


def test_check_git_range_and_ir_through_cli(tmp_path, capsys):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    source = tmp_path / "clock_test.go"
    source.write_bytes(module('if got != 7 { check.Fatal("hour") }'))
    git("add", source.name)
    git("commit", "-qm", "base")
    source.write_bytes(module('if got <= 0 { check.Fatal("hour") }'))
    git("commit", "-qam", "head")
    args = ["check", "HEAD~1..HEAD", "--repo", str(tmp_path)]
    assert cli.main([*args, "--format", "json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert (report["verdict"], [f["rule"] for f in report["findings"]]) == ("block", ["ASSERT_WEAKENED"])
    cli.main([*args, "--emit-ir"])
    [file] = json.loads(capsys.readouterr().out)["files"]
    assert (file["language"], file["role"], file["units"][0]["qualname"]) == ("go", "test", "TestClock")


@pytest.mark.parametrize(("extension", "target", "unit_name"), [
    ("ts", "test/clock.test.ts", "clock"),
    ("py", "test/test_clock.py", "test_clock"),
])
def test_git_conversion_keeps_the_go_gap_and_reads_only_the_destination_side(tmp_path, capsys, extension, target, unit_name):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path).decode().strip()

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    git("config", "core.autocrlf", "false")
    old = "test/clock_windows_test.go"
    # Shared human-readable data makes this an actual Git rename across languages.
    rows = "".join(f"A clock sample for hour {hour:02d}.\n" for hour in range(24))
    before = ('package clock\nimport "testing"\nvar legend = `\n' + rows
              + '`\nfunc TestClock(t *testing.T) { t.Log(legend) }\n')
    after = ('const legend = `\n' + rows + '`;\ntest("clock", () => { expect(3).toBe(3); });\n'
             if extension == "ts" else
             'legend = """\n' + rows + '"""\ndef test_clock():\n    assert len(legend) > 0\n')
    (tmp_path / "test").mkdir()
    (tmp_path / old).write_bytes(before.encode())
    git("add", old)
    git("commit", "-qm", "Go clock samples")
    git("mv", old, target)
    (tmp_path / target).write_bytes(after.encode())
    git("add", target)
    git("commit", "-qm", "Port the clock samples")
    status, old_path, new_path = git("diff", "-M", "--name-status", "HEAD~1", "HEAD").split()
    assert status.startswith("R") and (old_path, new_path) == (old, target)
    coverage = tmp_path / "coverage.json"
    args = ["check", "HEAD~1..HEAD", "--repo", str(tmp_path), "--emit-ir",
            "--coverage-report", str(coverage), "--coverage-report-version", "2"]
    assert cli.main(args) == 0
    ir = json.loads(capsys.readouterr().out)
    [file] = ir["files"]
    assert file["path"] == target and file["parse_ok"] and ir["skipped_files"] == []
    [unit] = file["units"]
    assert unit["qualname"] == unit_name and unit["before"] is None and unit["after"]["assertions"]
    scopes = {s["language"]: s for s in json.loads(coverage.read_text(encoding="utf-8"))["scopes"]}
    assert scopes["Go"]["files"] == [{"path": old, "side": "before"}]
    assert [(g["path"], g["side"]) for g in scopes["Go"]["gaps"]] == [(old, "before")]
    if extension == "ts":
        assert scopes["TypeScript"]["files"] == [{"path": target, "side": "after"}]
    else:
        assert scopes["Python"]["files"] == [{"path": target, "parse_ok": True, "units": 1}]

    # Both runners can now identify their corresponding side of the reverse conversion.
    go_target = "test/clock_test.go"
    git("mv", target, go_target)
    (tmp_path / go_target).write_bytes(before.encode())
    git("add", go_target)
    git("commit", "-qm", "Return the clock samples to Go")
    status, old_path, new_path = git("diff", "-M", "--name-status", "HEAD~1", "HEAD").split()
    assert status.startswith("R") and (old_path, new_path) == (target, go_target)
    cli.main(args)
    files = {f["path"]: f for f in json.loads(capsys.readouterr().out)["files"]}
    assert files[target]["units"][0]["before"]["assertions"] and files[target]["units"][0]["after"] is None
    [go_unit] = files[go_target]["units"]
    assert go_unit["qualname"] == "TestClock" and go_unit["before"] is None and go_unit["after"] is not None
    scopes = {s["language"]: s for s in json.loads(coverage.read_text(encoding="utf-8"))["scopes"]}
    assert scopes["Go"]["files"] == [{"path": go_target, "side": "after"}] and not scopes["Go"]["gaps"]


@pytest.mark.parametrize(("old", "before"), [
    ("clock.py", b"def hour():\n    return 3\n"),
    ("clock.js", b"export function hour() { return 3; }\n"),
])
def test_foreign_source_converted_to_go_has_only_head_go_units(old, before):
    ir, findings, verdict, ctx = check(before, module("check.Log(3)"), "clock_test.go", old=old)
    [file] = ir.files
    [unit] = file.units
    assert file.parse_ok and unit.before is None and unit.after is not None
    assert verdict == "pass" and findings == []
    assert ctx.go_files == [("clock_test.go", "after")] and ctx.go_gaps == [] and ctx.coverage_files == []


def test_js_to_ts_rename_preserves_both_sides_of_the_same_frontend():
    source = b'test("clock", () => { expect(3).toBe(3); });'
    ir, findings, verdict, ctx = check(source, source + b"\n", "clock.test.ts", old="clock.test.js")
    [file] = ir.files
    [unit] = file.units
    assert unit.before.assertions == unit.after.assertions and unit.before.assertions
    assert verdict == "pass" and not findings and not ctx.go_files
