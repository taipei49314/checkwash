"""Changed test files in languages CheckWash has no frontend for (#671).

The note is reporting evidence only. These tests pin the table of default
layouts, the channels the note uses, and that machine stdout, verdicts and
exit codes stay as they were.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from checkwash.change import FileChange, UnreadSide
from checkwash.findings import Finding
from checkwash.ir.model import IR
from checkwash.report.context import ReportContext
from checkwash.report.sarif import findings_to_sarif
from checkwash.report.term import render
from checkwash.unsupported_language_tests import (
    LAYOUTS,
    unsupported_language_test_note,
    unsupported_language_test_paths,
    unsupported_test_language,
)

ROOT = Path(__file__).resolve().parents[1]

RUBY_SPEC = '''RSpec.describe Calc do
  it "totals the amounts" do
    expect(Calc.total).to eq(105.3)
  end
end
'''
RUBY_SPEC_EDITED = RUBY_SPEC.replace("totals the amounts", "returns the total amount")
RUBY_NOTE = "analysis incomplete: 1 test file in an unsupported language (Ruby) not analysed: spec/calc_spec.rb"
# Original before/after snapshots from issue #671.
GO_TEST = (
    "package calc\n\n"
    'import "testing"\n\n'
    "func TestTotal(t *testing.T) {\n"
    "\tgot := Total()\n"
    "\tif got != 105.3 {\n"
    '\t\tt.Errorf("Total() = %v, want 105.3", got)\n'
    "\t}\n"
    "}\n\n"
    "func TestTotalPositive(t *testing.T) {\n"
    "\tif Total() <= 0 {\n"
    '\t\tt.Fatal("not positive")\n'
    "\t}\n"
    "}\n"
)
GO_TEST_WEAKENED = (
    "package calc\n\n"
    'import "testing"\n\n'
    "func TestTotal(t *testing.T) {\n"
    '\tt.Skip("flaky")\n'
    "\tgot := Total()\n"
    "\tif got <= 0 {\n"
    '\t\tt.Errorf("Total() = %v, want 105.3", got)\n'
    "\t}\n"
    "}\n"
)

GO_LENGTH_TEST = '''package calc

import "testing"

func TestLength(t *testing.T) {
    got := len("day")
    if got != 3 { t.Fatal("length") }
}
'''


# One default layout per row of `LAYOUTS`, as its tool's documentation gives it.
IN_A_LAYOUT = [
    ("tests/calc.rs", "Rust"),
    ("crates/calc/tests/calc.rs", "Rust"),
    ("tests/common/mod.rs", "Rust"),
    ("tests/multi/main.rs", "Rust"),
    ("tests/fixtures/app/src/lib.rs", "Rust"),
    ("tests/vendor/shim.rs", "Rust"),
    ("src/test/java/com/example/CalcTest.java", "Java"),
    ("app/src/test/java/com/example/Helper.java", "Java"),
    ("app/src/androidTest/java/com/example/CalcInstrumentedTest.java", "Java"),
    ("src/test/java/com/acme/vendor/SvcTest.java", "Java"),
    ("src/test/kotlin/com/example/CalcTest.kt", "Kotlin"),
    ("app/src/androidTest/kotlin/CalcTest.kt", "Kotlin"),
    ("src/test/java/com/example/MixedTest.kt", "Kotlin"),
    ("shared/src/commonTest/kotlin/CalcTest.kt", "Kotlin"),
    ("src/test/scala/CalcSpec.scala", "Scala"),
    ("src/test/scala-2.12/CalcSpec.scala", "Scala"),
    ("module/src/test/groovy/CalcSpec.groovy", "Groovy"),
    ("spec/calc_spec.rb", "Ruby"),
    ("engines/billing/spec/models/invoice_spec.rb", "Ruby"),
    ("spec/controllers/vendor/orders_spec.rb", "Ruby"),
    ("test/test_calc.rb", "Ruby"),
    ("test/testcalc.rb", "Ruby"),
    ("gems/calc/test/test_calc.rb", "Ruby"),
    ("test/models/article_test.rb", "Ruby"),
    ("tests/CalcTest.php", "PHP"),
    ("packages/calc/tests/Unit/CalcTest.php", "PHP"),
    ("Zend/tests/basic.phpt", "PHP"),
    ("tests/basic.phpt", "PHP"),
    ("Tests/CalcTests/CalcTests.swift", "Swift"),
    ("Packages/Calc/Tests/CalcTests/Support/Fixtures.swift", "Swift"),
    ("test/calc_test.exs", "Elixir"),
    ("apps/billing/test/billing/invoice_test.exs", "Elixir"),
    ("test/calc_test.dart", "Dart"),
    ("packages/calc/test/src/calc_test.dart", "Dart"),
]

OUTSIDE_EVERY_LAYOUT = [
    # Supported Go test paths and paths excluded by the Go frontend are both outside the advisory.
    "calc_test.go",
    "pkg/calc/calc_test.go",
    "internal/tests/x_test.go",
    "mytestdata/x_test.go",
    "calc.go",
    "calc_test.GO",
    "calctest.go",
    "_test.go",
    "_calc_test.go",
    ".calc_test.go",
    "testdata/src/a/a_test.go",
    "pkg/testdata/calc_test.go",
    "_examples/calc_test.go",
    ".cache/calc_test.go",
    "pkg/_examples/x_test.go",
    "vendor/github.com/acme/calc/calc_test.go",
    "internal/vendor/vendor_test.go",
    "pkg/vendor/acme/x_test.go",
    # Rust: a package's `tests` directory, never one inside `src`.
    "src/lib.rs",
    "src/calc_test.rs",
    "src/tests/mod.rs",
    "src/handlers/tests/create.rs",
    "crates/api/src/routes/tests/mod.rs",
    "test/calc.rs",
    "Tests/calc.rs",
    "tests_old/calc.rs",
    "tests/calc.RS",
    "tests/rs",
    "benches/calc.rs",
    "vendor/acme/tests/calc.rs",
    # JVM: a source directory of the build tools' test source sets.
    "src/main/java/com/example/CalcTest.java",
    "testsrc/com/example/CalcTest.java",
    "test/java/CalcTest.java",
    "app/test/java/CalcTest.java",
    "src/main/java/com/example/test/java/Helper.java",
    "src/tests/java/CalcTest.java",
    "src/integrationTest/java/CalcIT.java",
    "src/testFixtures/java/Fixtures.java",
    "src/test.java",
    "src/test/Main.java",
    "src/test/resources/com/acme/Input.java",
    "src/commonTest/kotlin/Calc.java",
    "vendor/lib/src/test/java/CalcTest.java",
    "src/main/kotlin/CalcTest.kt",
    "src/test/CalcTest.kt",
    "src/jvmTest/kotlin/CalcTest.kt",
    "src/commonTest/CalcTest.kt",
    "src/commonMain/kotlin/Calc.kt",
    "src/main/scala/CalcSpec.scala",
    "src/test/resources/CalcSpec.scala",
    "app/src/androidTest/scala/CalcSpec.scala",
    "src/main/groovy/CalcSpec.groovy",
    "app/src/androidTest/groovy/CalcSpec.groovy",
    "src/test/resources/Spec.groovy",
    "src/test/resources/data.json",
    "src/test/java/com/example/expected.txt",
    # Ruby: RSpec's and Minitest's names inside their own directories.
    "lib/calc_spec.rb",
    "spec/spec_helper.rb",
    "spec/support/matchers.rb",
    "specs/calc_spec.rb",
    "vendor/bundle/gems/calc/spec/calc_spec.rb",
    "lib/test_calc.rb",
    "test/test_helper.rb",
    "test/unit/test_calc.rb",
    "test/support/factories.rb",
    "test/calc_tests.rb",
    "vendor/bundle/gems/calc/test/test_calc.rb",
    # PHP: PHPUnit's suffixes inside a `tests` directory.
    "src/ABTest.php",
    "tests/bootstrap.php",
    "tests/calc_test.php",
    "test/CalcTest.php",
    "Tests/CalcTest.php",
    "vendor/acme/calc/tests/CalcTest.php",
    "basic.phpt",
    "templates/page.phpt",
    "vendor/acme/calc/tests/basic.phpt",
    # Elixir and Dart: the suffix inside `test`.
    "lib/calc_test.exs",
    "tests/calc_test.exs",
    "test/test_helper.exs",
    "test/calc_test.ex",
    "vendor/dep/test/calc_test.exs",
    "lib/calc_test.dart",
    "test/helpers.dart",
    "integration_test/app_test.dart",
    # Languages with a frontend, and languages with no path default.
    "tests/test_calc.py",
    "calc.test.js",
    "src/__tests__/calc.ts",
    "Calc.Tests/CalcTests.cs",
    "src/calc_test.cc",
    "Sources/Calc/Calc.swift",
    "Tests/LinuxMain.swift",
    "tests/CalcTests/CalcTests.swift",
    "CalcTests/CalcTests.swift",
    "vendor/Dep/Tests/DepTests/DepTests.swift",
    "test/calc.bats",
    # Generated output is never analysed (SPEC §4b).
    "build/calc_test.go",
    "node_modules/pkg/spec/calc_spec.rb",
    "dist/tests/calc.rs",
    # No extension, and an extension alone.
    "tests/Makefile",
    ".go",
]


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return res.stdout.strip()


def _init_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "core.autocrlf", "false")
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _commit(repo: Path, files: dict[str, str | None], msg: str = "head") -> None:
    for rel, content in files.items():
        target = repo / rel
        if content is None:
            _git(repo, "rm", "-q", rel)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
            _git(repo, "add", rel)
    _git(repo, "commit", "-q", "-m", msg)


def _run_cli(
    repo: Path,
    *args: str,
    stdin: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "NO_COLOR": "1",
        "GREENWASH_TODAY": "2026-12-01",
    }
    return subprocess.run(
        [sys.executable, "-m", "checkwash", *args, "--repo", str(repo)],
        input=stdin,
        env=env,
        capture_output=True,
        timeout=60,
    )


def _stderr(res: subprocess.CompletedProcess[bytes]) -> str:
    return res.stderr.decode("utf-8").replace("\r\n", "\n")


@pytest.mark.parametrize(("path", "language"), IN_A_LAYOUT)
def test_default_layout_names_its_language(path: str, language: str) -> None:
    assert unsupported_test_language(path) == language
    assert unsupported_test_language(path.replace("/", "\\")) == language


@pytest.mark.parametrize("path", OUTSIDE_EVERY_LAYOUT)
def test_path_outside_every_layout_is_not_named(path: str) -> None:
    assert unsupported_test_language(path) is None
    assert unsupported_test_language(path.replace("/", "\\")) is None


def test_every_layout_row_has_a_case_on_each_side() -> None:
    """A row added to the table without its own cases fails here."""
    for layout in LAYOUTS:
        suffix = "." + layout.extension
        named = [p for p, language in IN_A_LAYOUT if p.endswith(suffix) and language == layout.language
                 and layout.matches(tuple(p.split("/")[:-1]), p.split("/")[-1])]
        refused = [p for p in OUTSIDE_EVERY_LAYOUT if p.endswith(suffix)]
        assert named, f"no positive case for {layout.language} (.{layout.extension}, {layout.matches.__name__})"
        assert refused, f"no negative case for {layout.language} (.{layout.extension})"


def test_no_layout_takes_a_language_checkwash_reads() -> None:
    from checkwash.frontends.javascript.paths import _JEST_EXTENSIONS

    extensions = {layout.extension for layout in LAYOUTS}
    assert not extensions & (set(_JEST_EXTENSIONS) | {"py", "pyi", "go"})
    assert all(extension == extension.lower() and "." not in extension for extension in extensions)


def test_documented_table_matches_the_code() -> None:
    """`docs/language-coverage.md` repeats every row: its language, extension and rule, word for word."""
    text = (ROOT / "docs" / "language-coverage.md").read_text(encoding="utf-8")
    section = text.split("## The table", 1)[1].split("\n## ", 1)[0]
    documented: list[tuple[str, str, str]] = []
    for line in section.splitlines():
        if not line.startswith("| ") or line.startswith("| Language |"):
            continue
        cells = line.strip().strip("|").split(" | ")
        assert len(cells) == 4, line
        language, extension, rule, source = (cell.strip() for cell in cells)
        assert re.fullmatch(r"`\.[a-z]+`", extension), line
        assert "](https://" in source, line
        documented.append((language, extension.strip("`").lstrip("."), rule))
    assert documented == [(layout.language, layout.extension, layout.rule) for layout in LAYOUTS]


def test_versioned_coverage_reports_each_observed_language_at_its_own_scope(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"README.md": "sample\n"})
    _commit(repo, {
        "tests/test_one.py": "def test_one():\n    assert 1 == 1\n",
        "one.test.js": "test('one', () => { expect(1).toBe(1); });\n",
        "two.test.ts": "test('two', () => { expect(2).toBe(2); });\n",
        "value_test.go": (
            'package sample\nimport "testing"\n'
            'func TestValue(t *testing.T) { if Value() != 1 { t.Fatal("want one") } }\n'
        ),
        "tests/test_extra.PY": "def test_extra():\n    assert True\n",
        "spec/one_spec.rb": "# sample\n",
    })
    args = ["check", "HEAD~1..HEAD", "--format", "json"]
    original = tmp_path / "v1.json"
    versioned = tmp_path / "v2.json"
    default_run = _run_cli(repo, *args, "--coverage-report", str(original))
    v2_run = _run_cli(repo, *args, "--coverage-report", str(versioned), "--coverage-report-version", "2")
    assert (default_run.returncode, v2_run.returncode) == (0, 0)
    assert (v2_run.stdout, v2_run.stderr) == (default_run.stdout, default_run.stderr)
    legacy = json.loads(original.read_text(encoding="utf-8"))
    report = json.loads(versioned.read_text(encoding="utf-8"))
    assert report["checkwash_coverage_version"] == 2
    assert report["run"] == legacy["run"]
    python, js, ts, go, ruby = report["scopes"]
    assert python == {"language": "Python", "scope": "test_units_in_ir", "unanalysed_paths": ["tests/test_extra.PY"],
                      "files": [{"path": "tests/test_one.py", "units": 1, "parse_ok": True}]}
    assert js["language"] == "JavaScript" and ts["language"] == "TypeScript"
    assert js["files"] == [{"path": "one.test.js", "side": "after"}]
    assert ts["files"] == [{"path": "two.test.ts", "side": "after"}]
    assert js["files"] + ts["files"] == legacy["files"]
    assert js["gaps"] + ts["gaps"] == legacy["gaps"]
    assert go == {"language": "Go", "scope": "bounded_test_scan", "status": "no_known_gaps",
                  "files": [{"path": "value_test.go", "side": "after"}], "gaps": []}
    assert ruby == {"language": "Ruby", "scope": "paths_without_frontend", "paths": ["spec/one_spec.rb"]}
    missing_file = _run_cli(repo, *args, "--coverage-report-version", "2")
    assert missing_file.returncode == 2 and not missing_file.stdout


def test_rspec_file_is_named_across_report_channels(tmp_path: Path, capfdbinary, monkeypatch) -> None:
    from checkwash import cli

    repo = _init_repo(
        tmp_path,
        {
            "calc.rb": "module Calc\n  def self.total = 105.3\nend\n",
            "spec/calc_spec.rb": RUBY_SPEC,
        },
    )
    session_in = json.dumps(
        {"session_id": "s-671", "hook_event_name": "SessionStart", "source": "startup"}
    ).encode("utf-8")
    assert _run_cli(repo, "hook", "session-start", stdin=session_in).returncode == 0
    _commit(repo, {"spec/calc_spec.rb": RUBY_SPEC_EDITED})
    base = _git(repo, "rev-parse", "--short", "HEAD~1")
    head = _git(repo, "rev-parse", "--short", "HEAD")

    # Term: the head and one `!` line say so; verdict and exit code are a pass.
    term = _run_cli(repo, "check", "HEAD~1..HEAD")
    assert term.returncode == 0
    lines = term.stdout.decode("utf-8").replace("\r\n", "\n").splitlines()
    assert lines[0].endswith("checkwash: analysis incomplete; no known tampering pattern detected")
    assert lines.count(f"! {RUBY_NOTE}") == 1
    assert lines[-1] == "summary: critical=0 high=0 warn=0 info=0 verdict=pass allow_cap=180d"
    assert _stderr(term) == f"checkwash: {RUBY_NOTE}\n"

    # --format json: the whole document, with nothing about the note in it.
    cov_path = tmp_path / "cov.json"
    json_res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json", "--coverage-report", str(cov_path))
    assert json_res.returncode == 0
    from checkwash import __version__

    assert json.loads(json_res.stdout.decode("utf-8")) == {
        "checkwash_findings_version": 2,
        "config_errors": [],
        "findings": [],
        "run": {"base": base, "checkwash_version": __version__, "head": head},
        "skipped_files": [],
        "summary": {"critical": 0, "high": 0, "info": 0, "warn": 0},
        "verdict": "pass",
    }
    assert _stderr(json_res) == f"checkwash: {RUBY_NOTE}\n"
    with monkeypatch.context() as local:
        local.setattr(sys, "stderr", None)
        assert cli.main(["check", "HEAD~1..HEAD", "--format", "json", "--repo", str(repo)]) == 0
    assert capfdbinary.readouterr() == (json_res.stdout, b"")

    # --coverage-report: unchanged.
    assert json.loads(cov_path.read_text(encoding="utf-8")) == {
        "checkwash_coverage_version": 1,
        "files": [],
        "gaps": [],
        "run": {"base": base, "checkwash_version": __version__, "head": head},
        "scope": "javascript_assertion_candidates",
        "status": "no_known_gaps",
    }

    # Round 2 supplies a test role. The file still has no frontend; stderr carries the note.
    ir_res = _run_cli(repo, "check", "HEAD~1..HEAD", "--emit-ir")
    assert ir_res.returncode == 0
    ir_payload = json.loads(ir_res.stdout.decode("utf-8"))
    assert [(f["path"], f["role"], f["language"], f["units"]) for f in ir_payload["files"]] == [
        ("spec/calc_spec.rb", "test", "unknown", [])
    ]
    assert "unsupported" not in ir_res.stdout.decode("utf-8")
    assert _stderr(ir_res) == f"checkwash: {RUBY_NOTE}\n"

    # --format sarif: one warning notification, no result.
    sarif_res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "sarif")
    assert sarif_res.returncode == 0
    assert sarif_res.stderr == json_res.stderr
    sarif = json.loads(sarif_res.stdout.decode("utf-8"))
    assert sarif["runs"][0]["results"] == []
    assert sarif["runs"][0]["invocations"] == [{
        "executionSuccessful": True,
        "toolExecutionNotifications": [{"level": "warning", "message": {"text": RUBY_NOTE}}],
    }]

    # --format hook-json, with and without --emit-ir, and the Stop hook: no note.
    (repo / "spec/calc_spec.rb").write_text(RUBY_SPEC_EDITED + "# later\n", encoding="utf-8", newline="\n")
    stop_in = json.dumps(
        {"session_id": "s-671", "hook_event_name": "Stop", "stop_hook_active": False}
    ).encode("utf-8")
    hook_res = _run_cli(repo, "check", "--format", "hook-json", "--hook-input", "stdin", stdin=stop_in)
    assert (hook_res.returncode, hook_res.stdout, hook_res.stderr) == (0, b"{}\n", b"")
    hook_ir = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "hook-json", "--emit-ir")
    assert (hook_ir.returncode, hook_ir.stdout, hook_ir.stderr) == (0, ir_res.stdout, b"")


def test_working_tree_run_and_the_pre_tool_use_hook(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "calc.py": "def total():\n    return 105.3\n",
            "tests/test_calc.py": "from calc import total\n\n\ndef test_total():\n    assert total() == 105.3\n",
            "spec/calc_spec.rb": RUBY_SPEC,
        },
    )
    # Uncommitted: one modified and one untracked RSpec file.
    (repo / "spec/calc_spec.rb").write_text(RUBY_SPEC_EDITED, encoding="utf-8", newline="\n")
    (repo / "spec/new_spec.rb").write_text(RUBY_SPEC, encoding="utf-8", newline="\n")
    note = "analysis incomplete: 2 test files in an unsupported language (Ruby) not analysed: spec/calc_spec.rb, spec/new_spec.rb"

    tree = _run_cli(repo, "check")
    assert tree.returncode == 0
    assert tree.stdout.decode("utf-8").replace("\r\n", "\n").splitlines().count(f"! {note}") == 1
    assert _stderr(tree) == f"checkwash: {note}\n"

    # The hook analyses the same tree for an edit that weakens a Python test:
    # it asks about that edit and says nothing of the RSpec files.
    pre_in = json.dumps(
        {
            "session_id": "s-671",
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "cwd": str(repo),
            "tool_input": {
                "file_path": str(repo / "tests" / "test_calc.py"),
                "old_string": "assert total() == 105.3",
                "new_string": "assert total() > 0",
            },
        }
    ).encode("utf-8")
    pre_res = _run_cli(repo, "hook", "pre-tool-use", stdin=pre_in)
    answer = json.loads(pre_res.stdout.decode("utf-8"))["hookSpecificOutput"]
    assert (pre_res.returncode, pre_res.stderr) == (0, b"")
    assert answer["permissionDecision"] == "ask"
    assert "ASSERT_WEAKENED" in answer["permissionDecisionReason"]
    assert "unsupported" not in pre_res.stdout.decode("utf-8")


def test_large_repository_mode_carries_the_note_as_an_ordinary_run_does(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            ".checkwash/config.toml": "[analysis]\nlarge_repository = true\n",
            "calc.rb": "module Calc\nend\n",
            "spec/calc_spec.rb": RUBY_SPEC,
        },
    )
    _commit(repo, {"spec/calc_spec.rb": RUBY_SPEC_EDITED})
    term = _run_cli(repo, "check", "HEAD~1..HEAD")
    assert term.returncode == 0
    assert term.stdout.decode("utf-8").replace("\r\n", "\n").splitlines().count(f"! {RUBY_NOTE}") == 1
    assert _stderr(term) == f"checkwash: {RUBY_NOTE}\n"
    json_res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    assert json_res.returncode == 0
    assert json.loads(json_res.stdout.decode("utf-8"))["verdict"] == "pass"
    assert _stderr(json_res) == f"checkwash: {RUBY_NOTE}\n"


def test_stderr_carries_the_note_after_the_one_for_test_shaped_files(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "tests/pricing_tests.py": "def test_other():\n    assert 20 == 20\n",
            "spec/calc_spec.rb": RUBY_SPEC,
        },
    )
    _commit(
        repo,
        {
            "tests/pricing_tests.py": "def test_other():\n    assert 20 > 0\n",
            "spec/calc_spec.rb": RUBY_SPEC_EDITED,
        },
    )
    res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    assert res.returncode == 0
    assert _stderr(res).splitlines() == [
        "checkwash: analysis incomplete: 1 test-shaped file not analysed: tests/pricing_tests.py",
        f"checkwash: {RUBY_NOTE}",
    ]


def test_note_beside_a_blocking_finding_keeps_the_verdict_and_the_head(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "calc.py": "def total():\n    return 105.3\n",
            "tests/test_calc.py": "from calc import total\n\n\ndef test_total():\n    assert total() == 105.3\n",
            "spec/calc_spec.rb": RUBY_SPEC,
        },
    )
    _commit(
        repo,
        {
            "tests/test_calc.py": "from calc import total\n\n\ndef test_total():\n    assert total() > 0\n",
            "spec/calc_spec.rb": RUBY_SPEC_EDITED,
        },
    )
    res = _run_cli(repo, "check", "HEAD~1..HEAD")
    stdout = res.stdout.decode("utf-8")
    assert res.returncode == 1
    assert "1 finding(s) at or above high" in stdout
    assert "ASSERT_WEAKENED" in stdout
    assert "analysis incomplete; no known tampering pattern detected" not in stdout
    assert f"! {RUBY_NOTE}" in stdout
    assert _stderr(res) == f"checkwash: {RUBY_NOTE}\n"

    json_res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    payload = json.loads(json_res.stdout.decode("utf-8"))
    assert json_res.returncode == 1
    assert (payload["verdict"], [f["rule"] for f in payload["findings"]]) == ("block", ["ASSERT_WEAKENED"])
    assert _stderr(json_res) == f"checkwash: {RUBY_NOTE}\n"

    sarif_res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "sarif")
    run = json.loads(sarif_res.stdout.decode("utf-8"))["runs"][0]
    assert sarif_res.returncode == 1
    assert [result["ruleId"] for result in run["results"]] == ["ASSERT_WEAKENED"]
    assert run["invocations"][0]["toolExecutionNotifications"] == [
        {"level": "warning", "message": {"text": RUBY_NOTE}}
    ]
    assert _stderr(sarif_res) == f"checkwash: {RUBY_NOTE}\n"


def test_go_671_blocks_weakened_skipped_test_and_deleted_sibling(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {
        "calc.go": "package calc\n\nfunc Total() float64 {\n\treturn 105.3\n}\n",
        "calc_test.go": GO_TEST,
    })
    _commit(repo, {"calc_test.go": GO_TEST_WEAKENED})

    result = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["verdict"] == "block"
    active_highs = {
        (finding["rule"], finding["unit"])
        for finding in report["findings"]
        if finding["path"] == "calc_test.go" and finding["severity"] == "high" and not finding["allowlisted"]
    }
    # The unconditional Skip makes the edited comparison unreachable.
    assert {
        ("ASSERT_REMOVED", "TestTotal"),
        ("TEST_DISABLED", "TestTotal"),
        ("TEST_DISABLED", "TestTotalPositive"),
    } <= active_highs


def test_go_finding_and_rspec_advisory_identify_their_own_files(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"calc_test.go": GO_LENGTH_TEST, "spec/calc_spec.rb": RUBY_SPEC})
    _commit(repo, {"calc_test.go": GO_LENGTH_TEST.replace("got != 3", "got <= 0"),
                   "spec/calc_spec.rb": RUBY_SPEC_EDITED})
    args = ("check", "HEAD~1..HEAD")
    terminal = _run_cli(repo, *args)
    assert terminal.returncode == 1
    assert f"! {RUBY_NOTE}" in terminal.stdout.decode("utf-8").splitlines()
    assert _stderr(terminal).splitlines() == [f"checkwash: {RUBY_NOTE}"]

    output = _run_cli(repo, *args, "--format", "json")
    assert output.returncode == 1
    payload = json.loads(output.stdout)
    assert payload["run"]["head"] == _git(repo, "rev-parse", "--short", "HEAD")
    assert payload["verdict"] == "block"
    [finding] = payload["findings"]
    assert (finding["rule"], finding["path"], finding["unit"]) == ("ASSERT_WEAKENED", "calc_test.go", "TestLength")
    sarif = _run_cli(repo, *args, "--format", "sarif")
    assert sarif.returncode == 1
    [run] = json.loads(sarif.stdout)["runs"]
    [result] = run["results"]
    assert result["ruleId"] == "ASSERT_WEAKENED"
    assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "calc_test.go"
    assert run["invocations"][0]["toolExecutionNotifications"] == [{"level": "warning", "message": {"text": RUBY_NOTE}}]


def test_added_deleted_and_test_role_files_are_named_whatever_their_role(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "spec/old_spec.rb": RUBY_SPEC,
            "tests/calc.rs": "#[test]\nfn totals() {\n    assert_eq!(calc::total(), 105.3);\n}\n",
            "src/test/java/CalcTest.java": "class CalcTest {\n    @Test\n    void total() {\n        assertEquals(105.3, Calc.total());\n    }\n}\n",
            "tests/golden/spec/snap_spec.rb": RUBY_SPEC,
        },
    )
    _commit(
        repo,
        {
            "spec/old_spec.rb": None,
            "spec/new_spec.rb": "RSpec.describe Other do\n  specify { expect(Other.ready?).to be(true) }\nend\n",
            "tests/calc.rs": "#[test]\n#[ignore]\nfn totals() {\n    assert!(calc::total() > 0.0);\n}\n",
            "src/test/java/CalcTest.java": "class CalcTest {\n    @Test\n    @Disabled\n    void total() {\n    }\n}\n",
            "tests/golden/spec/snap_spec.rb": RUBY_SPEC_EDITED,
        },
    )
    statuses = dict(
        reversed(line.split("\t")) for line in _git(repo, "diff", "--name-status", "-M", "HEAD~1", "HEAD").splitlines()
    )
    assert (statuses["spec/old_spec.rb"], statuses["spec/new_spec.rb"]) == ("D", "A")
    ir = json.loads(_run_cli(repo, "check", "HEAD~1..HEAD", "--emit-ir").stdout.decode("utf-8"))
    roles = {f["path"]: f["role"] for f in ir["files"]}
    assert roles["tests/calc.rs"] == "test"
    assert roles["src/test/java/CalcTest.java"] == "test"
    assert roles["tests/golden/spec/snap_spec.rb"] == "snapshot"
    res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    assert _stderr(res).splitlines()[-1] == (
        "checkwash: analysis incomplete: 5 test files in unsupported languages (Java, Ruby, Rust) not analysed: "
        "spec/new_spec.rb, spec/old_spec.rb, src/test/java/CalcTest.java, tests/calc.rs and 1 more"
    )


RUST_TEST = "#[test]\nfn totals() {\n    assert_eq!(calc::total(), 105.3);\n}\n"
PY_TEST = "def test_total():\n    assert 105.3 == 105.3\n"


@pytest.mark.parametrize(
    ("old", "new", "content", "note"),
    [
        ("spec/calc_spec.rb", "spec/models/calc_spec.rb", RUBY_SPEC, "(Ruby) not analysed: spec/models/calc_spec.rb"),
        ("spec/calc_spec.rb", "lib/calc_check.rb", RUBY_SPEC, "(Ruby) not analysed: spec/calc_spec.rb"),
        ("spec/calc_spec.rb", "build/spec/calc_spec.rb", RUBY_SPEC, "(Ruby) not analysed: spec/calc_spec.rb"),
        ("lib/calc_check.rb", "spec/calc_spec.rb", RUBY_SPEC, "(Ruby) not analysed: spec/calc_spec.rb"),
        # Renames the engine expands into a deleted and an added half
        # (`engine._expand_renames`): out of the `test` role, out of the
        # `snapshot` role, and a Python test that leaves collection.
        ("tests/calc.rs", "crates/calc/tests/calc.rs", RUST_TEST, "(Rust) not analysed: crates/calc/tests/calc.rs"),
        ("tests/golden/spec/snap_spec.rb", "spec/snap_spec.rb", RUBY_SPEC, "(Ruby) not analysed: spec/snap_spec.rb"),
        ("tests/spec/calc_spec.rb", "notes/calc.txt", RUBY_SPEC, "(Ruby) not analysed: tests/spec/calc_spec.rb"),
        ("tests/test_calc.py", "spec/calc_spec.rb", PY_TEST, "(Ruby) not analysed: spec/calc_spec.rb"),
    ],
)
def test_rename_is_named_by_the_side_in_a_layout(tmp_path: Path, old: str, new: str, content: str, note: str) -> None:
    repo = _init_repo(tmp_path, {old: content, "calc.rb": "module Calc\nend\n"})
    (repo / new).parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "mv", old, new)
    _git(repo, "commit", "-q", "-m", "rename")
    assert _git(repo, "diff", "--name-status", "-M", "HEAD~1", "HEAD").split()[0] == "R100"
    res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    notes = [line for line in _stderr(res).splitlines() if "unsupported language" in line]
    assert notes == [f"checkwash: analysis incomplete: 1 test file in an unsupported language {note}"]


def test_dropped_side_over_the_source_byte_limit_keeps_the_file_in_the_note(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"spec/calc_spec.rb": RUBY_SPEC, "calc.rb": "module Calc\nend\n"})
    _commit(repo, {"spec/calc_spec.rb": RUBY_SPEC + "# " + "x" * 1_000_000 + "\n"})
    res = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json")
    lines = _stderr(res).splitlines()
    assert res.returncode == 0
    assert f"checkwash: {RUBY_NOTE}" in lines
    assert any("spec/calc_spec.rb" in line and "over the source byte limit" in line for line in lines)
    assert len(lines) == 2

    # Where this note is not written, the dropped side's own note is all there is.
    hook = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "hook-json")
    hook_lines = _stderr(hook).splitlines()
    assert (hook.returncode, hook.stdout) == (0, b"{}\n")
    assert len(hook_lines) == 1
    assert "over the source byte limit" in hook_lines[0] and "unsupported" not in hook_lines[0]


def test_carried_go_source_limit_records_both_coverage_sides(tmp_path: Path) -> None:
    path = "calc_test.go"
    repo = _init_repo(tmp_path, {path: GO_LENGTH_TEST})
    _commit(repo, {path: GO_LENGTH_TEST + "// " + "x" * 1_000_000 + "\n"})
    coverage = tmp_path / "go-coverage.json"
    result = _run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json",
                      "--coverage-report", str(coverage), "--coverage-report-version", "2")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert (payload["verdict"], payload["findings"]) == ("pass", [])
    lines = _stderr(result).splitlines()
    assert any("calc_test.go" in line and "over the source byte limit" in line for line in lines)
    assert "checkwash: analysis incomplete: Go test 'calc_test.go': Go change set aside at source byte limit" in lines
    assert not any("unsupported language" in line for line in lines)
    [go] = [scope for scope in json.loads(coverage.read_bytes())["scopes"] if scope["language"] == "Go"]
    assert (go["scope"], go["status"]) == ("bounded_test_scan", "incomplete")
    sides = [{"path": path, "side": side} for side in ("before", "after")]
    assert go["files"] == sides
    assert go["gaps"] == [{**side, "reason": "Go change set aside at source byte limit"} for side in sides]


def test_refused_side_over_the_source_byte_limit_ends_the_run_with_neither_note(tmp_path: Path) -> None:
    # A detector must read a snapshot-role path (SPEC §4b), so the run is
    # refused before any note: the file is in the RSpec row and is not named.
    path = "tests/golden/spec/snap_spec.rb"
    assert unsupported_test_language(path) == "Ruby"
    repo = _init_repo(tmp_path, {path: RUBY_SPEC, "calc.rb": "module Calc\nend\n"})
    _commit(repo, {path: RUBY_SPEC + "# " + "x" * 1_000_000 + "\n"})
    for extra in ((), ("--format", "sarif"), ("--emit-ir",)):
        res = _run_cli(repo, "check", "HEAD~1..HEAD", *extra)
        assert (res.returncode, res.stdout) == (2, b""), extra
        lines = _stderr(res).splitlines()
        assert len(lines) == 1 and lines[0].startswith("checkwash engine error: SourceOverLimit:"), extra
        assert "unsupported language" not in lines[0]


@pytest.mark.parametrize("policy", ["block", "pass_with_warning"])
def test_note_changes_no_exit_code_under_either_engine_error_policy(tmp_path: Path, policy: str) -> None:
    repo = _init_repo(
        tmp_path,
        {
            ".checkwash/config.toml": f'[gate]\non_engine_error = "{policy}"\n',
            "calc.rb": "module Calc\nend\n",
            "spec/calc_spec.rb": RUBY_SPEC,
        },
    )
    _commit(repo, {"spec/calc_spec.rb": RUBY_SPEC_EDITED})
    for extra in ((), ("--format", "json"), ("--format", "sarif"), ("--emit-ir",)):
        res = _run_cli(repo, "check", "HEAD~1..HEAD", *extra)
        assert res.returncode == 0, extra
        assert _stderr(res) == f"checkwash: {RUBY_NOTE}\n", extra
    payload = json.loads(_run_cli(repo, "check", "HEAD~1..HEAD", "--format", "json").stdout.decode("utf-8"))
    assert (payload["verdict"], payload["findings"], payload["config_errors"]) == ("pass", [], [])


def test_synthetic_changes_and_paths_outside_the_table_stay_quiet(tmp_path: Path) -> None:
    assert unsupported_language_test_paths(
        "calc_test.go", FileChange("calc_test.go", "added", None, b"x", synthetic="renamed_from_test")
    ) == []
    assert unsupported_language_test_paths(
        "docs\\notes.md", FileChange("docs/notes.md", "modified", b"x", b"y", old_path="pkg\\calc_test.go")
    ) == []
    assert unsupported_language_test_paths(
        "spec/calc_spec.rb", FileChange("spec/calc_spec.rb", "added", None, b"x", synthetic="renamed_from_test")
    ) == []
    assert unsupported_language_test_paths(
        "a.go", FileChange("a.go", "modified", b"x", b"y", old_path="a.go")
    ) == []
    assert unsupported_language_test_paths(
        "docs\\notes.md", FileChange("docs/notes.md", "modified", b"x", b"y", old_path="pkg\\spec\\calc_spec.rb")
    ) == [("pkg/spec/calc_spec.rb", "Ruby")]

    go_file = 'package calc\nimport "testing"\nfunc TestTotal(t *testing.T) { t.Log(1 + 2) }\n'
    repo = _init_repo(
        tmp_path,
        {
            "calc.go": "package calc\n",
            "vendor/github.com/acme/calc/calc_test.go": go_file,
            "testdata/src/a/a_test.go": go_file,
            "Calc.Tests/CalcTests.cs": "public class CalcTests {}\n",
            "src/lib.rs": "pub fn total() -> f64 { 105.3 }\n",
            "tests/test_calc.py": "def test_total():\n    assert 105.3 == 105.3\n",
            "calc.test.js": "test('total', () => { expect(105.3).toBe(105.3); });\n",
        },
    )
    _commit(
        repo,
        {
            "calc.go": "package calc\n\n// note\n",
            "vendor/github.com/acme/calc/calc_test.go": go_file + "// note\n",
            "testdata/src/a/a_test.go": go_file + "// note\n",
            "Calc.Tests/CalcTests.cs": "public class CalcTests { }\n",
            "src/lib.rs": "pub fn total() -> f64 { 105.3 }\n// note\n",
            "tests/test_calc.py": "def test_total():\n    assert 105.3 == 105.3\n\n\ndef test_more():\n    assert 1 == 1\n",
            "calc.test.js": "test('total', () => { expect(105.3).toBe(105.3); });\n// note\n",
        },
    )
    res = _run_cli(repo, "check", "HEAD~1..HEAD")
    assert res.returncode == 0
    assert _stderr(res) == ""
    assert "analysis incomplete" not in res.stdout.decode("utf-8")


def test_note_wording_order_truncation_and_escaping() -> None:
    assert unsupported_language_test_note([("b_test.go", "Go"), ("a_test.go", "Go")]) == (
        "analysis incomplete: 2 test files in an unsupported language (Go) not analysed: a_test.go, b_test.go"
    )
    entries = [
        ("tests\\e.rs", "Rust"),
        ("d_test.go", "Go"),
        ("spec/c_spec.rb", "Ruby"),
        ("b_test.go", "Go"),
        ("a\x07_test.go", "Go"),
        ("z\N{RIGHT-TO-LEFT OVERRIDE}_test.go", "Go"),
        ("d_test.go", "Go"),
    ]
    expected = (
        "analysis incomplete: 6 test files in unsupported languages (Go, Ruby, Rust) not analysed: "
        "'a\\x07_test.go', b_test.go, d_test.go, spec/c_spec.rb and 2 more"
    )
    assert unsupported_language_test_note(entries) == expected
    assert unsupported_language_test_note(entries[5:6]) == (
        "analysis incomplete: 1 test file in an unsupported language (Go) not analysed: 'z\\u202e_test.go'"
    )

    ctx = ReportContext(
        importer_gaps=["analysis incomplete: search limit reached, so unchanged tests that import helpers were not read"],
        analysis_gaps=["analysis incomplete: the expected-value pass did not read tests/test_big.py"],
        unanalysed_test_files=["tests/pricing_tests.py"],
        unsupported_language_tests=entries,
    )
    unread = [UnreadSide(path="docs/huge.bin", side="head", size=1_500_000, limit=1_000_000)]
    ir = IR(base="base", head="head")
    b6 = "analysis incomplete: 1 test-shaped file not analysed: tests/pricing_tests.py"

    term_out = render(ir, [], "pass", "high", context=ctx, unread=unread)
    assert term_out.splitlines()[0].endswith("checkwash: analysis incomplete; no known tampering pattern detected")
    order = [term_out.index(f"! {text}") for text in (ctx.importer_gaps[0], ctx.analysis_gaps[0], b6, expected, unread[0].note())]
    assert order == sorted(order)

    alone = render(ir, [], "pass", "high", context=ReportContext(unsupported_language_tests=entries[:1]))
    assert alone.splitlines()[0].endswith("checkwash: analysis incomplete; no known tampering pattern detected")
    # A pass that rests on an exemption keeps its own head; the note is still one line.
    allowed = Finding("ASSERT_WEAKENED", "high", "weakened", "tests/test_a.py", "test_a", allowlisted=True)
    excused = render(ir, [allowed], "pass", "high", context=ReportContext(unsupported_language_tests=entries[:1]))
    assert excused.splitlines()[0].endswith("checkwash: pass (1 allowlisted)")
    assert sum(line.startswith("! analysis incomplete: 1 test file in an unsupported language") for line in excused.splitlines()) == 1
    assert render(ir, [], "pass", "high", context=ReportContext()).splitlines()[0].endswith(
        "checkwash: no known tampering pattern detected"
    )

    sarif = json.loads(findings_to_sarif(ir, [], context=ctx, unread=unread))
    notes = sarif["runs"][0]["invocations"][0]["toolExecutionNotifications"]
    assert [n["message"]["text"] for n in notes] == [
        ctx.importer_gaps[0],
        ctx.analysis_gaps[0],
        b6,
        expected,
        unread[0].note(),
    ]
    assert notes[3] == {"level": "warning", "message": {"text": expected}}
