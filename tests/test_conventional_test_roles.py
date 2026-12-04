"""Normal IR, production evidence and rename handling for #671 round 2."""

import pytest

from checkwash.config import Config
from checkwash.engine import FileChange, build_ir
from checkwash.report.context import ReportContext


@pytest.mark.parametrize("path,role,advised", [
    ("pkg/clock/clock_test.go", "test", False),
    ("spec/clock_spec.rb", "test", True),
    ("spec/models/clock_spec.rb", "test", True),
    ("pkg/clock/clock.go", "prod", False),
    ("pkg/clock/_clock_test.go", "prod", False),
    ("pkg/testdata/clock_test.go", "prod", False),
    ("vendor/clock/clock_test.go", "prod", False),
    ("src/clock_spec.rb", "prod", False),
    ("packages/clock/spec/clock_spec.rb", "prod", True),
    ("spec/.samples/clock_spec.rb", "prod", True),
    ("spec/vendor/clock_spec.rb", "prod", True),
    ("crates/clock/tests/clock.rs", "prod", True),
    ("Tests/ClockTests/ClockTests.swift", "prod", True),
    ("app/src/androidTest/java/ClockTest.java", "prod", True),
    (".github/workflows/clock_test.go", "ci", False),
    ("spec/golden/clock_spec.rb", "snapshot", True),
])
def test_normal_ir_records_role_and_advisory_independently(path, role, advised):
    change = FileChange(path, "modified", b"// version A\n", b"// version B\n")
    context = ReportContext()
    ir = build_ir([change], Config(), "base", "head", report_context=context)
    [file] = ir.files
    assert (file.role, file.units) == (role, [])
    assert bool(context.unsupported_language_tests) is advised
    assert (path in ir.globals.prod_files_changed) is (role == "prod")
    assert ir.globals.prod_opaque_change is (role == "prod")


@pytest.mark.parametrize("role", ["guardrail", "ci", "snapshot", "lockfile", "conftest", "docs"])
def test_configured_role_keeps_priority(role):
    config = Config()
    path = "clock_test.go"
    config.roles[role] = [path]
    ir = build_ir([FileChange(path, "added", None, b"package clock\n")], config, "base", "head")
    assert [file.role for file in ir.files] == [role]


def test_content_classified_ci_keeps_priority_through_rename():
    source = b"#!/bin/sh\ngo test ./...\n"
    change = FileChange("scripts/check.sh", "modified", source, source, old_path="clock_test.go")
    ir = build_ir([change], Config(), "base", "head")
    assert [(file.path, file.role) for file in ir.files] == [("scripts/check.sh", "ci")]
    assert not ir.globals.prod_opaque_change


def test_rename_keeps_custom_role_on_both_sides():
    config = Config()
    config.roles["snapshot"] = ["clock_test.go", "samples/clock.go"]
    change = FileChange("samples/clock.go", "modified", b"v1\n", b"v2\n", old_path="clock_test.go")
    ir = build_ir([change], config, "base", "head")
    assert [(file.path, file.role) for file in ir.files] == [("samples/clock.go", "snapshot")]
    assert not ir.globals.prod_opaque_change


def test_configured_docs_destination_preserves_existing_rename_handling():
    config = Config()
    path = "doc/example_test.go"
    config.roles["docs"] = [path]
    sample = b"package example\n"
    change = FileChange(path, "modified", sample, sample, old_path="test/example.txt")
    ir = build_ir([change], config, "base", "head")
    assert [(file.path, file.role) for file in ir.files] == [(path, "docs")]


def test_copy_of_direct_runner_moved_to_docs_keeps_original_rename():
    script = b"#!/bin/sh\ngo test ./...\n"
    change = FileChange("runner.md", "modified", script, script, old_path="demo_test.go")
    ir = build_ir([change], Config(), "base", "head")
    assert [(file.path, file.role) for file in ir.files] == [("runner.md", "docs")]


def test_indirect_runner_rename_preserves_one_hop_ci_role():
    script = b"#!/bin/sh\n./scripts/run-tests.sh\n"
    helpers = {"scripts/run-tests.sh": b"#!/bin/sh\ngo test ./...\n"}
    change = FileChange("scripts/ci.sh", "modified", script, script, old_path="clock_test.go")
    ir = build_ir([change], Config(), "base", "head", head_reader=helpers.get)
    assert [(file.path, file.role) for file in ir.files] == [("scripts/ci.sh", "ci")]
    assert not ir.globals.prod_opaque_change


def test_preexisting_test_support_path_does_not_change_rename_supervision():
    change = FileChange("clock.go", "modified", b"package clock\n", b"package clock\n", old_path="test/clock_test.go")
    ir = build_ir([change], Config(), "base", "head")
    assert [(file.path, file.role) for file in ir.files] == [("clock.go", "prod")]
    assert not ir.globals.prod_opaque_change


@pytest.mark.parametrize("old,new,roles", [
    ("clock_test.go", "src/clock.go", {"clock_test.go": "test", "src/clock.go": "prod"}),
    ("spec/clock_spec.rb", "lib/clock.rb", {"spec/clock_spec.rb": "test", "lib/clock.rb": "prod"}),
    ("clock.go", "clock_test.go", {"clock_test.go": "test"}),
    ("clock_test.go", "pkg/clock_test.go", {"pkg/clock_test.go": "test"}),
    ("clock_test.go", "test/clock.txt", {"test/clock.txt": "test"}),
    ("tests/clock.txt", "clock_test.go", {"clock_test.go": "test"}),
])
def test_rename_uses_both_paths_without_production_credit(old, new, roles):
    change = FileChange(new, "modified", b"// comment A\n", b"// comment B\n", old_path=old)
    ir = build_ir([change], Config(), "base", "head")
    assert {file.path: file.role for file in ir.files} == roles
    assert not ir.globals.prod_opaque_change


def test_path_only_promotion_preserves_scope_evidence():
    path = "pkg/clock/clock_test.go"
    change = FileChange(path, "modified", b"package clock\n", b"package clock\n// note\n")
    ir = build_ir([change], Config(), "base", "head", scope_allow=["docs/**"])
    assert [file.role for file in ir.files] == ["test"]
    assert ir.globals.scope_drift == [(path, "prod")]
