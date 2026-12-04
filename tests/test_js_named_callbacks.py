from datetime import date

import pytest

from checkwash.config import Config
from checkwash.contract import Contract
from checkwash.engine import FileChange, analyze
from checkwash.frontends.javascript.coverage import javascript_coverage_gaps
from checkwash.frontends.javascript.frontend import parse_javascript
from checkwash.ir import strength as S


@pytest.mark.parametrize("setup,registration", [
    ("function verify() { expect(total()).toBe(3); }", "test('sum', verify);"),
    ("import {test, expect} from 'vitest'; const verify = () => expect(total()).toBe(3);",
     "test('sum', verify);"),
    ("import {test} from 'node:test'; async function verify(ctx) { ctx.assert.strictEqual(total(), 3); }",
     "test('sum', {timeout: 1000}, verify);"),
    ("import {it} from 'mocha'; const verify = function () { expect(total()).toEqual(3); };",
     "it('sum', verify);"),
    ("import * as mocha from 'mocha'; const verify = () => expect(total()).toEqual(3);",
     "mocha.it('sum', verify);"),
    ("import test from 'ava'; const verify = async (ctx, expected) => { ctx.is(total(), expected); };",
     "test.serial('sum', verify, 3);"),
])
def test_same_file_callback_owns_its_assertion(setup, registration):
    source = (setup + "\n" + registration).encode()
    parsed = parse_javascript(source)
    [unit] = parsed.units
    [assertion] = unit.side.assertions
    assert unit.qualname == "sum"
    assert assertion.inherited and assertion.strength == S.EXACT_VALUE
    assert source[slice(*assertion.span)].decode() == assertion.text
    assert javascript_coverage_gaps(source, parsed, "sum.test.js", "after") == []


def test_hoisted_callback_has_a_separate_assertion_in_each_unit():
    parsed = parse_javascript(b"it('sum A', verify); it('sum B', verify);\n"
                              b"function verify() { expect(total()).toEqual(3); }")
    a, b = parsed.units
    assert (a.qualname, b.qualname) == ("sum A", "sum B")
    assert a.side.assertions == b.side.assertions
    assert a.side.assertions[0].inherited and a.side.assertions[0] is not b.side.assertions[0]


def test_nested_callback_name_binds_to_its_own_scope():
    source = b"""function verify() { expect(total()).toBe(3); }
    describe('nested', () => {
        const verify = () => { expect(product()).toBe(6); };
        it('product', verify);
    });
    it('sum', verify);
    """
    units = parse_javascript(source).units
    assert [(u.qualname, u.side.assertions[0].left) for u in units] == [("product", "product()"), ("sum", "total()")]


@pytest.mark.parametrize("source", [
    "import verify from './checks'; test('sum', verify);",
    "let verify = () => expect(total()).toBe(3); test('sum', verify);",
    "function verify() { expect(total()).toBe(3); } test('sum', verify); verify = other;",
    "function verify() { expect(total()).toBe(3); } function verify() {} test('sum', verify);",
    "test('sum', verify); const verify = () => expect(total()).toBe(3);",
    "function verify() { expect(total()).toBe(3); } function register(verify) { test('sum', verify); }",
    "function verify() { expect(total()).toBe(3); } const test = ownApi; test('sum', verify);",
    "function verify() { expect(total()).toBe(3); } matcher.test('sum', verify);",
    "function verify() { expect(total()).toBe(3); } matcherFor(3).test('sum', verify);",
    "const x = condition && function verify() { expect(total()).toBe(3); }; test('sum', verify);",
])
def test_unresolved_names_do_not_supply_callback_assertions(source):
    assert not any(unit.side.assertions for unit in parse_javascript(source.encode()).units)


def test_macro_extraction_preserves_a_passing_test():
    before = b"import test from 'ava'; test('sum', t => { t.is(total(), 3); });"
    after = (b"import test from 'ava'; const verify = (t, expected) => { t.is(total(), expected); };"
             b" test('sum', verify, 3);")
    _ir, findings, verdict = analyze([FileChange("test/sum.js", "modified", before, after)],
                                     Config(), Contract(), [], date(2026, 12, 2))
    assert (verdict, findings) == ("pass", [])


def test_coverage_reports_unjudged_calls_at_the_definition_once():
    source = (b"import test from 'ava'; const verify = ctx => { ctx.snapshot(total()); };\n"
              b"test('first', verify); test('second', verify);")
    parsed = parse_javascript(source)
    [gap] = javascript_coverage_gaps(source, parsed, "test/sum.js", "after")
    assert (gap.line, gap.callee) == (1, "ctx.snapshot")
    assert "recorded with no strength" in gap.reason


def test_ava_macro_argument_function_is_data():
    source = (b"import test from 'ava'; const verify = (t, value) => { t.is(value(), 3); };\n"
              b"test('sum', verify, () => 1 + 2);")
    [unit] = parse_javascript(source).units
    [assertion] = unit.side.assertions
    assert assertion.inherited and assertion.text == "t.is(value(), 3)"


def test_structural_change_to_an_unrelated_scope_keeps_the_binding():
    source = (b"function verify() {expect(total()).toBe(3);}\n"
              b"function install(verify) { verify = another; }\n"
              b"test('sum', verify);")
    [unit] = parse_javascript(source).units
    [assertion] = unit.side.assertions
    assert assertion.inherited and assertion.left == "total()"
