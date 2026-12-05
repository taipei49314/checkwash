"""Static JS collection configuration through the normal engine pipeline (#671)."""

import datetime
import json

import pytest

from checkwash.change import FileChange
from checkwash.config import Config
from checkwash.contract import Contract
from checkwash.engine import analyze
from checkwash.report.jsonout import ir_to_json


def test_runner_selector_changes_use_only_diff_bytes_and_tracked_path_names():
    all_tests = "**/*.test.{js,ts}"
    some_tests = "**/billing/*.test.{js,ts}"
    paths = ["web/cart.test.js", "web/billing/value.test.ts", "elsewhere/other.test.ts"]
    formats = {
        "jest.config.json": '{"testMatch":["PATTERN"]}',
        "jest.config.cjs": "module.exports = {testMatch: ['PATTERN'],};",
        "vitest.config.ts": ("import { defineConfig } from 'vitest/config'; "
                             "export default defineConfig({test: {include: ['PATTERN']}});"),
        ".mocharc.yaml": "spec:\n  - 'PATTERN'\n",
        ".mocharc.jsonc": '{/* options */"spec": ["PATTERN"]}',
        "package.json": '{"jest":{"testMatch":["PATTERN"]}}',
    }
    for filename, source in formats.items():
        path = "web/" + filename
        before = source.replace("PATTERN", all_tests).encode()
        after = source.replace("PATTERN", some_tests).encode()
        hit, ir = _judge(FileChange(path, "modified", before, after), paths)
        assert hit.severity == "warn" and hit.path == path
        assert "no longer match 1 tracked JS/TS path(s), web/cart.test.js" in hit.message
        assert not ir.globals.ci_weakening_lines and not ir.globals.prod_opaque_change
        assert json.loads(ir_to_json(ir))["files"][0]["js_collection_note"] in hit.message

    dynamic = FileChange("jest.config.js", "modified", b"export default {}", b"export default makeConfig();")
    hit, _ = _judge(dynamic, paths)
    assert hit.severity == "warn" and "could not be compared statically" in hit.message
    unrelated = FileChange("package.json", "modified",
                           b'{"name":"before","jest":{}}', b'{"name":"after","jest":{}}')
    assert _judge(unrelated, paths)[0] is None


def _judge(change, paths):
    ir, findings, _ = analyze(
        [change], Config(), Contract(), [], datetime.date(2026, 12, 2),
        root_path_lister=lambda: paths, root_batch_reader=lambda names: {p: b"" for p in names},
    )
    return next((f for f in findings if f.rule == "CI_WORKFLOW_TOUCHED"), None), ir


@pytest.mark.parametrize("old_path,new_path,selector,expected", [
    ("settings.json", "web/jest.config.json", "**/billing/*.test.js", "1 tracked JS/TS path(s), web/cart.test.js"),
    ("web/jest.config.json", "settings.json", "**/custom.js", "1 tracked JS/TS path(s), web/custom.js"),
    ("web/jest.config.json", "app/jest.config.json", "**/billing/*.test.js", "could not be compared statically"),
    ("web/settings.json", "web/renamed.json", "**/billing/*.test.js", None),
])
def test_renamed_config_uses_the_selector_from_its_active_path(old_path, new_path, selector, expected):
    data = json.dumps({"testMatch": [selector]}).encode()
    paths = ["web/billing/price.test.js", "web/cart.test.js", "web/custom.js", "other/cart.test.js"]
    hit, _ = _judge(FileChange(new_path, "modified", data, data, old_path=old_path), paths)
    if expected is None:
        assert hit is None
    else:
        assert hit is not None and hit.severity == "warn" and expected in hit.message


def test_same_directory_runner_rename_compares_equivalent_settings():
    before = b'{"testMatch":["**/billing/*.test.js"]}'
    after = b"module.exports = {testMatch: ['**/billing/*.test.js']};"
    hit, _ = _judge(FileChange("web/jest.config.cjs", "modified", before, after, old_path="web/jest.config.json"),
                    ["web/cart.test.js", "web/billing/price.test.js"])
    assert hit is None


@pytest.mark.parametrize("before,after", [
    (b'{"testMatch":["**/*.test.js"]}', b'{}'),
    (b'{}', b'{"testMatch":["**/*.test.js"]}'),
    (b'{}', b'{}'),
])
def test_relocated_jest_config_keeps_both_roots_when_a_side_uses_defaults(before, after):
    change = FileChange("packages/cart/jest.config.json", "modified", before, after, old_path="jest.config.json")
    hit, ir = _judge(change, ["cart.test.js", "packages/cart/cart-local.test.js"])
    assert hit is not None and hit.severity == "warn"
    assert "jest collection could not be compared statically" in hit.message
    assert not ir.globals.ci_weakening_lines
