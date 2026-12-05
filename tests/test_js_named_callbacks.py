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


@pytest.mark.parametrize("setup,callee", [
    ("import {test} from 'node:test';", "test"),
    ("import {test as it} from 'node:test';", "it"),
    ("import test from 'node:test';", "test"),
    ("import * as suite from 'node:test';", "suite.it"),
    ("const test = require('node:test');", "test"),
    ("const {test: it} = require('node:test');", "it"),
    ("const node = require('node:test');", "node.test"),
    ("import {it} from 'node:test';", "it.only"),
])
def test_node_options_extraction_preserves_named_callback(setup, callee):
    shared = setup + "\nfunction verify(ctx) { ctx.assert.strictEqual(total(), 3); }\n"
    before = (shared + f"{callee}('sum', {{timeout: 500}}, verify);").encode()
    after = (shared + f"const opts = {{timeout: 500}}; {callee}('sum', opts, verify);").encode()
    for source in (before, after):
        parsed = parse_javascript(source)
        [unit] = parsed.units
        [assertion] = unit.side.assertions
        assert assertion.inherited and assertion.strength == S.EXACT_VALUE
        assert javascript_coverage_gaps(source, parsed, "sum.test.js", "after") == []
    _, findings, verdict = analyze([FileChange("sum.test.js", "modified", before, after)],
                                   Config(), Contract(), [], date(2026, 12, 5))
    assert (verdict, findings) == ("pass", [])


@pytest.mark.parametrize("flag", ["skip", "todo"])
def test_node_liveness_survives_options_extraction_in_both_directions(flag):
    setup = "import test from 'node:test'; function verify(t) { t.assert.strictEqual(total(), 3); }\n"
    inline = (setup + f"test('sum', {{{flag}: true}}, verify);").encode()
    local = (setup + f"const opts = {{{flag}: true}}; test('sum', opts, verify);").encode()
    active = local.replace(b": true", b": false")
    for source in (inline, local):
        [unit] = parse_javascript(source).units
        [marker] = unit.side.markers
        assert marker.name == "test.skip" and source[slice(*marker.span)] == f"{flag}: true".encode()
    for before, after in ((inline, local), (local, inline), (active, local)):
        _, findings, verdict = analyze([FileChange("sum.test.js", "modified", before, after)],
                                       Config(), Contract(), [], date(2026, 12, 5))
        if before == active:
            assert verdict == "block" and [(f.rule, f.severity) for f in findings] == [("TEST_DISABLED", "high")]
        else:
            assert (verdict, findings) == ("pass", [])


@pytest.mark.parametrize("wrapper", ["({obj})", "({obj} as const)", "({obj} satisfies Options)"])
def test_wrapped_node_options_have_the_same_liveness_at_their_original_property(wrapper):
    setup = "import test from 'node:test'; type Options = {skip?: boolean, todo?: boolean};\n"
    callback = "(t) => { t.assert.strictEqual(total(), 3); }"
    for flag in ("skip", "todo"):
        prop = f"{flag}: true"
        wrapped = wrapper.format(obj="{" + prop + "}")
        inline = (setup + f"test('sum', {wrapped}, {callback});").encode()
        local = (setup + f"const opts = {wrapped}; test('sum', (opts as Options), {callback});").encode()
        for source in (inline, local):
            [unit] = parse_javascript(source).units
            [marker] = unit.side.markers
            assert marker.name == "test.skip" and source[slice(*marker.span)] == prop.encode()
            foreign = source.replace(b"from 'node:test'", b"from 'ava'")
            assert not any(u.side.markers for u in parse_javascript(foreign).units)
        for before, after in ((inline, local), (local, inline)):
            for active in (False, True):
                old = before.replace(b": true", b": false") if active else before
                _, findings, verdict = analyze([FileChange("sum.test.ts", "modified", old, after)],
                                               Config(), Contract(), [], date(2026, 12, 5))
                assert (verdict, [(f.rule, f.severity) for f in findings]) == (
                    ("block", [("TEST_DISABLED", "high")]) if active else ("pass", []))


@pytest.mark.parametrize("callback", ["async child => { BODY; }", "verify"])
def test_node_subtest_owns_its_callback_and_reports_real_assertion_removal(callback):
    check = "child.assert.strictEqual(total(), 3)"
    setup = ("const {test} = require('node:test');\n"
             + (f"async function verify(child) {{ {check}; }}\n" if callback == "verify" else ""))
    register = ("test('parent', async outer => { await outer.test('child', OPTS, "
                + callback.replace("BODY", check) + "); });")
    inline = (setup + register.replace("OPTS", "{skip: false}")).encode()
    local = (setup + "const opts = {skip: false};\n" + register.replace("OPTS", "opts")).encode()
    for source in (inline, local):
        parent, child = parse_javascript(source).units
        assert (parent.qualname, parent.side.assertions, child.qualname) == ("parent", [], "child")
        [assertion] = child.side.assertions
        assert assertion.text == check and assertion.strength == S.EXACT_VALUE
        assert assertion.inherited == (callback == "verify")
    for flag, before, after, expected in [
        ("equivalent options", inline, local, []),
        ("removed assertion", local, local.replace(check.encode(), b"void total()"), ["ASSERT_REMOVED"]),
        ("real skip", local, local.replace(b"skip: false", b"skip: true"), ["TEST_DISABLED"]),
    ]:
        _, findings, verdict = analyze([FileChange("sum.test.js", "modified", before, after)],
                                       Config(), Contract(), [], date(2026, 12, 5))
        assert (verdict, [(f.rule, f.severity) for f in findings]) == (
            "block" if expected else "pass", [(rule, "high") for rule in expected]), flag


def test_only_proven_node_receivers_register_nested_test_contexts():
    source = b"""import {it} from 'node:test';
    function verify(child) { child.assert.strictEqual(total(), 3); }
    it('parent', async parent => {
        await parent.test('middle', async own => { await own.test('leaf', verify); });
        { const parent = other; parent.test('shadowed', verify); }
        other.test('ordinary', child => { child.assert.strictEqual(total(), 3); });
        const test = parent.test; test('detached', verify);
    });
    t.test('unbound receiver', verify);
    """
    counts = {u.qualname: len(u.side.assertions) for u in parse_javascript(source).units}
    assert counts == {"parent": 0, "middle": 0, "leaf": 1, "shadowed": 0,
                      "ordinary": 0, "detached": 0, "unbound receiver": 0}


@pytest.mark.parametrize("shape", ["async function parent(outer) { BODY }",
                                   "const parent = async outer => { BODY };"])
def test_extracting_the_parent_keeps_its_child_test_context(shape):
    setup = "import test from 'node:test'; function verify(inner) { inner.assert.strictEqual(total(), 3); }\n"
    for callback in ("verify", "inner => { inner.assert.strictEqual(total(), 3); }"):
        child = f"await outer.test('child', {callback});"
        inline = (setup + f"test('parent', {{timeout:500}}, async outer => {{ {child} }});").encode()
        named = (setup + shape.replace("BODY", child) + "\nconst opts={timeout:500}; test('parent',opts,parent);").encode()
        for before, after in ((inline, named), (named, inline)):
            parsed = parse_javascript(after)
            [assertion] = next(u for u in parsed.units if u.qualname == "child").side.assertions
            assert assertion.strength == S.EXACT_VALUE
            assert javascript_coverage_gaps(after, parsed, "sum.test.js", "after") == []
            _, findings, verdict = analyze([FileChange("sum.test.js", "modified", before, after)],
                                           Config(), Contract(), [], date(2026, 12, 5))
            assert (verdict, findings) == ("pass", [])
        for foreign_use in ("elsewhere(parent);", "parent(nonNodeContext);", "export {parent};"):
            child_unit = next(u for u in parse_javascript(named + foreign_use.encode()).units if u.qualname == "child")
            assert child_unit.side.assertions == []


def test_shared_node_options_keep_lexical_scope_and_property_provenance():
    source = b"""const {it} = require('node:test');
    function verify() {}
    const opts = ({timeout: 500, todo: 'pending'} as const);
    it('outer', (opts), verify);
    { const opts = {todo: false}; it('inner', opts, verify); }
    it('reused', opts, verify);"""
    assert [(u.qualname, [m.name for m in u.side.markers]) for u in parse_javascript(source).units] == [
        ("outer", ["test.skip"]), ("inner", []), ("reused", ["test.skip"])]


@pytest.mark.parametrize("declaration,change,callee", [
    ("let opts = {skip:true};", "opts = {skip:false};", "test"),
    ("const opts = {skip:true};", "opts.skip = false;", "test"),
    ("const opts = {skip:true};", "const alias = opts; alias.skip = false;", "test"),
    ("const opts = {skip:true};", "configure(opts);", "test"),
    ("const opts = {skip:true};", "`value: ${configure(opts)}`;", "test"),
    ("export const opts = {skip:true};", "", "test"),
    ("const opts = {skip:true, ...overrides};", "", "test"),
    ("const opts = {skip:true};", "", "other.test"),
    ("const opts = {skip:true};", "", "factory().test"),
])
def test_node_liveness_ignores_options_with_unproven_values_or_runner(declaration, change, callee):
    source = ("import test from 'node:test'; function verify() {}\n"
              + declaration + change + f"{callee}('sum', opts, verify);").encode()
    assert not any(u.side.markers for u in parse_javascript(source).units)


@pytest.mark.parametrize("initializer,argument", [
    ("{timeout: 500}", "(opts)"),
    ("({timeout: 500} as const)", "opts"),
    ("{timeout: 500} satisfies Options", "opts"),
    ("{timeout: 500}", "((opts) as Options)"),
])
def test_node_options_wrappers_preserve_the_callback(initializer, argument):
    source = ("import {test} from 'node:test'; type Options = {timeout: number};\n"
              "function verify(ctx) {ctx.assert.strictEqual(total(), 3);}\n"
              f"const opts = {initializer}; test('sum', {argument}, verify);").encode()
    [unit] = parse_javascript(source).units
    assert [a.left for a in unit.side.assertions] == ["total()"]


@pytest.mark.parametrize("setup", [
    "import test from 'ava';",
    "import {test} from '@jest/globals';",
    "import {test} from 'vitest';",
    "import type {test} from 'node:test';",
    "const test = ownRunner;",
    "",
])
def test_third_named_argument_needs_a_node_registration(setup):
    source = (setup + "\nconst opts = {timeout: 500}; function verify() { expect(total()).toBe(3); }"
              "\ntest('sum', opts, verify);").encode()
    assert not any(unit.side.assertions for unit in parse_javascript(source).units)


@pytest.mark.parametrize("setup", ["import test from 'ava';", "import {test} from 'node:test';"])
def test_function_in_second_position_keeps_ownership(setup):
    source = (setup + "\nfunction check() { expect(first()).toBe(1); }"
              "\nfunction extra() { expect(second()).toBe(2); }"
              "\ntest('sum', check, extra);").encode()
    [unit] = parse_javascript(source).units
    assert [a.left for a in unit.side.assertions] == ["first()"]


@pytest.mark.parametrize("options", [
    "let opts = {}; opts = otherCallback;",
    "const opts = {fn: otherCallback}.fn;",
    "const opts = ({} as const) && otherCallback;",
    "import opts from './value.js';",
])
def test_unknown_node_overload_does_not_claim_the_third_argument(options):
    source = ("import {test} from 'node:test';\n" + options
              + "\nfunction verify() { expect(total()).toBe(3); } test('sum', opts, verify);").encode()
    assert not any(unit.side.assertions for unit in parse_javascript(source).units)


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


def test_static_property_names_do_not_hide_a_named_node_parents_child():
    header = b"""import {test} from 'node:test';
    const settings = {validate: true};
    const policy = {validate() { return settings.validate; }};
    const enabled = policy?.validate() || settings['validate'];
    """
    body = b"await parent.test('child', t => { t.assert.strictEqual(total(), 3); });"
    inline = header + b"test('parent', async parent => {" + body + b"});"
    named = header + b"async function validate(parent) {" + body + b"} test('parent', validate);"
    removed = named.replace(b"t.assert.strictEqual(total(), 3)", b"total()")
    for before, after, rules in [(inline, named, []), (named, removed, ["ASSERT_REMOVED"])]:
        _, findings, verdict = analyze([FileChange("cart.test.js", "modified", before, after)],
                                      Config(), Contract(), [], date(2026, 12, 5))
        assert (verdict, [(f.rule, f.severity) for f in findings]) == (
            "block" if rules else "pass", [(rule, "high") for rule in rules])


@pytest.mark.parametrize("use", [
    "store(validate);", "store({validate});", "store({...validate});",
    "store(settings[validate]);", "store({[validate]: true});",
    "store(flag ? validate : fallback);", "validate(other);",
])
def test_real_binding_reads_keep_a_named_parents_receiver_unknown(use):
    source = (b"import {test} from 'node:test'; async function validate(parent) {"
              b" await parent.test('child', t => { t.assert.strictEqual(total(), 3); }); }"
              b"test('parent', validate);" + use.encode())
    child = next(u for u in parse_javascript(source).units if u.qualname == "child")
    assert not child.side.assertions


@pytest.mark.parametrize("reverse", [False, True])
def test_multiple_named_node_parents_preserve_extraction_and_real_leaf_removal(reverse):
    setup = b"import test from 'node:test';\n"
    leaf = b"await middle.test('leaf', t => { t.assert.strictEqual(total(), 3); });"
    inline = setup + b"test('top', async outer => { await outer.test('middle', async middle => {" + leaf + b"}); });"
    parts = [b"test('top', topCheck);", b"async function topCheck(outer) { await outer.test('middle', midCheck); }",
             b"async function midCheck(middle) {" + leaf + b"}"]
    named = setup + b"\n".join(reversed(parts) if reverse else parts)
    parsed = parse_javascript(named)
    unit = next(u for u in parsed.units if u.qualname == "leaf")
    [assertion] = unit.side.assertions
    assert named[slice(*assertion.span)] == b"t.assert.strictEqual(total(), 3)"
    assert javascript_coverage_gaps(named, parsed, "cart.test.js", "after") == []
    removed = named.replace(b"t.assert.strictEqual(total(), 3)", b"total()")
    for before, after, rules in [(inline, named, []), (named, inline, []), (named, removed, ["ASSERT_REMOVED"])]:
        _, findings, verdict = analyze([FileChange("cart.test.js", "modified", before, after)],
                                       Config(), Contract(), [], date(2026, 12, 5))
        assert (verdict, [(f.rule, f.severity) for f in findings]) == (
            "block" if rules else "pass", [(rule, "high") for rule in rules])


@pytest.mark.parametrize("extra,expected", [
    ("", 1), ("function other(midCheck) { save(midCheck); }", 1),
    ("function other({label: midCheck}) { save(midCheck); }", 1),
    ("function other(value = midCheck) { save(value); }", 0),
    ("save(midCheck);", 0), ("foreign.test('other', midCheck);", 0),
    ("{ const parent = foreign; parent.test('other', midCheck); }", 0),
])
def test_named_and_inline_chains_require_known_invocations_of_intermediate_callback(extra, expected):
    source = ("""import test from 'node:test';
        async function topCheck(outer) {
            await outer.test('inline', async parent => {
                await parent.test('middle A', midCheck);
                await parent.test('middle B', midCheck);
            });
        }
        async function midCheck(middle) {
            await middle.test('leaf', t => { t.assert.strictEqual(total(), 3); });
        }
        test('top', topCheck);
    """ + extra).encode()
    leaf = next(u for u in parse_javascript(source).units if u.qualname == "leaf")
    assert len(leaf.side.assertions) == expected


def test_deep_named_chain_does_not_rescan_all_declarations_per_level(monkeypatch):
    from checkwash.frontends.javascript import frontend

    calls = {}
    original = frontend._declaration

    def counted(text, code, bindings, match):
        calls[match.start()] = calls.get(match.start(), 0) + 1
        return original(text, code, bindings, match)

    monkeypatch.setattr(frontend, "_declaration", counted)
    depth = 48
    functions = [f"async function sub{i}(ctx) {{ await ctx.test('level{i + 1}', sub{i + 1}); }}"
                 for i in range(depth)]
    functions.append(f"async function sub{depth}(ctx) {{ await ctx.test('leaf', t => {{ t.assert.strictEqual(total(), 3); }}); }}")
    source = ("import test from 'node:test';\n" + "\n".join(reversed(functions)) + "\ntest('top', sub0);").encode()
    parsed = parse_javascript(source)
    leaf = next(u for u in parsed.units if u.qualname == "leaf")
    assert [a.strength for a in leaf.side.assertions] == [S.EXACT_VALUE]
    assert max(calls.values()) <= 2
