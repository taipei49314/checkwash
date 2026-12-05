import json
from dataclasses import fields, replace

import pytest

from checkwash.change import FileChange
from checkwash.config import Config
from checkwash.engine import build_ir
from checkwash.frontends.javascript.production import parse_production
from checkwash.ir.model import Assertion, DiffGlobals, FileIR, IR, Unit, UnitSide, to_jsonable
from checkwash.report.jsonout import ir_to_json


SOURCE = b"""export function sum(a: number, b: number): number { return a + b; }
const times = (a: number, b: number) => a * b;
export { times as product };
"""
UPDATED = SOURCE.replace(b"a + b", b"a + b + 1")
SUBJECT = b"""import {sum as total, product} from './src/calc.ts';
test('sum', () => { expect(total(1, 2)).toBe(3); });
test('times', () => { expect(product(1, 2)).toBe(2); });
"""


def _ir(*changes):
    return build_ir(list(changes), Config(), "base", "head")


def test_modified_export_and_matching_calls_are_visible_only_on_their_own_file_and_unit():
    python = b"def sum(a, b):\n    return a + b\n"
    ir = _ir(FileChange("src/calc.ts", "modified", SOURCE, UPDATED),
             FileChange("calc.test.ts", "modified", SUBJECT, SUBJECT + b"\n"),
             FileChange("tests/test_calc.py", "added", None,
                        b"from calc import sum\n\ndef test_sum():\n    assert sum(1, 2) == 3\n"),
             FileChange("src/calc.py", "modified", python, python.replace(b"a + b", b"a + b + 1")))
    by_path = {f.path: f for f in ir.files}
    prod = by_path["src/calc.ts"]
    assert prod.language == "typescript"
    assert prod.js_production_symbols == [
        {"name": "sum", "change": "modified", "exports_before": ["sum"], "exports_after": ["sum"]}]
    total, times = by_path["calc.test.ts"].units
    link = [{"path": "src/calc.ts", "export": "sum"}]
    assert total.before.js_changed_exports == total.after.js_changed_exports == link
    assert times.before.js_changed_exports is times.after.js_changed_exports is None
    assert by_path["src/calc.py"].js_production_symbols is None
    assert by_path["tests/test_calc.py"].units[0].after.js_changed_exports is None
    assert ir.globals.prod_symbols_changed == ["calc::sum"]


def test_js_footprints_preserve_existing_gate_inputs():
    ir = _ir(FileChange("src/calc.ts", "modified", SOURCE, UPDATED))
    assert ir.globals.prod_files_changed == ["src/calc.ts"]
    assert ir.globals.prod_opaque_change
    assert ir.globals.prod_symbols_changed == ir.globals.prod_symbols_deleted == ir.globals.prod_packages == []


@pytest.mark.parametrize("new", [
    SOURCE.replace(b"return a", b"/* sum */ return a"),
    SOURCE.replace(b"a + b", b"a  +  b"),
])
def test_comments_and_spacing_do_not_change_any_symbol(new):
    [file] = _ir(FileChange("src/calc.ts", "modified", SOURCE, new)).files
    assert file.js_production_symbols is None


@pytest.mark.parametrize("body", [
    "{ ++n; return n; }",
    "{ n = 1; --n; return n; }",
    "{ n = ++n; return n; }",
    "{ if (n) ++n; return n; }",
    "{ if (n) { n = 1; } ++n; return n; }",
    "{ if (n) n = 1; else ++n; return n; }",
])
def test_formatting_before_a_prefix_update_does_not_change_the_export_or_its_links(body):
    source = ("export function bump(n) " + body).encode()
    formatted = source.replace(b" ++", b"\n  ++").replace(b" --", b"\n  --")
    test = b"import {bump} from './bump.js'; it('bump', () => expect(bump(2)).toBe(3));"
    prod, tests = _ir(FileChange("bump.js", "modified", source, formatted),
                      FileChange("bump.test.js", "modified", test, test + b"\n")).files
    assert prod.js_production_symbols is None
    [unit] = tests.units
    assert unit.before.js_changed_exports is unit.after.js_changed_exports is None


@pytest.mark.parametrize("body,changed", [
    ("return 'hello world';", "return 'hello  world';"),
    ("return /red blue/;", "return /red  blue/;"),
    ("return `red blue`;", "return `red  blue`;"),
    ("return value;", "return\nvalue;"),
    ("let n = 1; n\n++(value); return n;", "let n = 1; n++\n(value); return n;"),
    ("value.else\n--(value.n);", "value.else--\n(value.n);"),
])
def test_literal_content_and_significant_line_breaks_remain_part_of_the_fingerprint(body, changed):
    template = "export default function label(value) { %s }"
    [file] = _ir(FileChange("label.mjs", "modified", (template % body).encode(), (template % changed).encode())).files
    [symbol] = file.js_production_symbols
    assert symbol == {"name": "label", "change": "modified", "exports_before": ["default"], "exports_after": ["default"]}


def test_private_field_named_in_can_be_a_postfix_update_target():
    template = b"export function run(n) { class Count { #in = 2; calc() { BODY; return [this.#in, n]; } } return new Count().calc(); }"
    before = template.replace(b"BODY", b"this.#in\n++(n)")
    after = template.replace(b"BODY", b"this.#in++\n(n)")
    test = b"import {run} from './calc.mjs'; it('value', () => expect(run(1)).toEqual([2, 2]));"
    prod, tests = _ir(FileChange("calc.mjs", "modified", before, after),
                      FileChange("calc.test.mjs", "modified", test, test + b"\n")).files
    assert prod.js_production_symbols == [
        {"name": "run", "change": "modified", "exports_before": ["run"], "exports_after": ["run"]}]
    [unit] = tests.units
    assert unit.before.js_changed_exports == unit.after.js_changed_exports == [{"path": "calc.mjs", "export": "run"}]


@pytest.mark.parametrize("before,after,status", [
    (None, SOURCE, "added"),
    (SOURCE, None, "deleted"),
])
def test_new_and_deleted_files_record_both_top_level_functions(before, after, status):
    [file] = _ir(FileChange("calc.ts", status, before, after)).files
    assert [(s["name"], s["change"]) for s in file.js_production_symbols] == [("sum", status), ("times", status)]
    key = "exports_before" if status == "deleted" else "exports_after"
    assert file.js_production_symbols[1][key] == ["product"]


def test_alias_only_change_links_only_the_aliases_that_changed():
    src = b"function add(x) {return x+1;} export {add, add as next};"
    new = src.replace(b"as next", b"as increment")
    before = b"import * as m from './calc.mjs'; it('stable', () => m.add(2)); it('alias', () => m.next(2));"
    ir = _ir(FileChange("calc.mjs", "modified", src, new),
             FileChange("calc.test.mjs", "modified", before, before.replace(b"m.next", b"m.increment")))
    stable, renamed = next(f for f in ir.files if f.units).units
    assert stable.before.js_changed_exports is stable.after.js_changed_exports is None
    assert renamed.before.js_changed_exports == [{"path": "calc.mjs", "export": "next"}]
    assert renamed.after.js_changed_exports == [{"path": "calc.mjs", "export": "increment"}]


@pytest.mark.parametrize("source", [
    b"export {sum} from './other.js';",
    b"const service = makeService(); service.init();",
    b"module.exports = makeService();",
    b"export const sum = createAdder();",
    b"export function sum() { return <Total />; }",
    b"export function sum() { return 1;",
    b"export function sum() { return 1; }\nexport function sum() { return 2; }",
])
def test_unknown_module_never_turns_a_recognised_symbol_into_reported_removal(source):
    [file] = _ir(FileChange("calc.ts", "modified", SOURCE, source)).files
    assert file.js_production_symbols is None


@pytest.mark.parametrize("call", [
    b"import {sum} from './src/other.ts'; it('sum', () => sum(1, 2));",
    b"import {sum} from './src/calc'; it('sum', () => sum(1, 2));",
    b"import {sum} from 'src/calc.ts'; it('sum', () => sum(1, 2));",
    b"import {sum} from './src/calc.ts'; it('sum', () => {const sum = other; sum(1, 2);});",
    b"import {sum} from './src/calc.ts'; it('sum', () => { function helper() {sum(1, 2);} });",
    b"import {sum} from './src/calc.ts'; it('sum', () => {if (false) sum(1,2);});",
])
def test_only_an_explicit_direct_call_links_to_the_changed_export(call):
    ir = _ir(FileChange("src/calc.ts", "modified", SOURCE, UPDATED), FileChange("calc.test.ts", "added", None, call))
    [unit] = next(f for f in ir.files if f.units).units
    assert unit.after.js_changed_exports is None


@pytest.mark.parametrize("path", ["jest.config.ts", "src/types.d.ts", "tests/calc.ts", ".github/workflows/calc.ts"])
def test_settings_type_definitions_and_other_roles_supply_no_product_symbols(path):
    [file] = _ir(FileChange(path, "modified", SOURCE, UPDATED)).files
    assert file.js_production_symbols is None


def test_old_and_new_ir_round_trip_the_optional_fields():
    ir = _ir(FileChange("src/calc.ts", "modified", SOURCE, UPDATED),
             FileChange("calc.test.ts", "added", None, SUBJECT))
    for historical in (False, True):
        wire = json.loads(ir_to_json(ir))
        for file in wire["files"]:
            if historical:
                file.pop("js_production_symbols", None)
                for unit in file["units"]:
                    unit["after"].pop("js_changed_exports", None)
        files = []
        for entry in wire["files"]:
            units = []
            for unit in entry["units"]:
                side = unit["after"].copy()
                side["assertions"] = [Assertion(**a) for a in side["assertions"]]
                units.append(Unit(**(unit | {"after": UnitSide(**side)})))
            files.append(FileIR(**(entry | {"units": units})))
        restored = IR(**(wire | {"files": files, "globals": DiffGlobals(**wire["globals"])}))
        assert to_jsonable(restored) == wire
        side = next(f for f in restored.files if f.units).units[0].after
        assert "js_changed_exports" not in {f.name for f in fields(side)}
        assert ("js_changed_exports" in vars(side)) == (not historical)
        assert to_jsonable(replace(side)) == to_jsonable(side)


def test_export_lists_and_anonymous_default_functions_have_deterministic_identities():
    parsed = parse_production(b"export default function(x){return x+1;}\nconst combine = function(a,b){return a*b;}\n"
                              b"export {combine as product};")
    assert parsed.js_exports == {"default": "default", "product": "combine"}
    assert set(parsed.symbols) == {"default", "combine"}
