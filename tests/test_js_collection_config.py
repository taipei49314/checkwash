"""Static JS collection configuration through the normal engine pipeline (#671)."""

import datetime
import json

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
