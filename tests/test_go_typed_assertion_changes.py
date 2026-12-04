"""Direct Go assertions whose accepted values depend on Go and Testify semantics."""

import json
import subprocess

import pytest

from checkwash import cli


# These functions also run as native Go witnesses: CW_SAMPLE_INPUT=7 is good,
# 0 supplies an error interface containing a nil pointer, and 4 supplies
# distinct pointers to equal integers. Only total_test.go changes in Git.
INTEGER_PRODUCT = '''package directcheck

import (
    "errors"
    "os"
    "strconv"
)

func Total() int {
    value, err := strconv.Atoi(os.Getenv("CW_SAMPLE_INPUT"))
    if err != nil { panic(err) }
    return value
}

func Issue() error {
    if Total() == 7 { return nil }
    return errors.New("sample input differs")
}
'''

PRODUCT = INTEGER_PRODUCT + '''
type sampleError struct{}
func (*sampleError) Error() string { return "sample" }

func TypedInput() error {
    if Total() == 7 { return nil }
    var empty *sampleError
    return empty
}

func TypedNonNilInput() error {
    if Total() == 7 { return errors.New("ordinary error") }
    var empty *sampleError
    return empty
}

var shared = 7
func ActualPointer() *int { return &shared }
func ExpectedPointer() *int {
    if Total() == 7 { return &shared }
    value := 7
    return &value
}
'''

NIL_GUARD = 'if err != nil { t.Errorf("unacceptable sample") }'
POINTER_GUARD = 'if got != want { t.Errorf("unacceptable sample") }'
POINTERS = "got := ActualPointer()\n    want := ExpectedPointer()"
EQUAL = "assert.Equal(t, want, got)"


def go_test(setup, assertion):
    imports = ['"testing"']
    if "strings." in setup:
        imports.append('"strings"')
    for package in ("assert", "require"):
        if any(line.lstrip().startswith(package + ".") for line in assertion.splitlines()):
            imports.append(f'"github.com/stretchr/testify/{package}"')
    return ("package directcheck\n\nimport (\n    " + "\n    ".join(imports)
            + "\n)\n\nfunc TestSample(t *testing.T) {\n    " + setup + "\n    " + assertion + "\n}\n")


def committed_report(tmp_path, capsys, setup, before, after, before_product=PRODUCT, after_product=PRODUCT):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], capture_output=True, check=True)

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    git("config", "core.autocrlf", "false")
    (tmp_path / "go.mod").write_bytes(
        b"module example.invalid/directcheck\n\ngo 1.25.0\n\nrequire github.com/stretchr/testify v1.11.1\n")
    product_file = tmp_path / "total.go"
    product_file.write_bytes(before_product.encode())
    test_file = tmp_path / "total_test.go"
    test_file.write_bytes(go_test(setup, before).encode())
    git("add", ".")
    git("commit", "-qm", "Original check")
    product_file.write_bytes(after_product.encode())
    test_file.write_bytes(go_test(setup, after).encode())
    git("commit", "-qam", "Rewrite check")

    coverage = tmp_path / "coverage.json"
    code = cli.main(["check", "HEAD~1..HEAD", "--repo", str(tmp_path), "--format", "json",
                     "--coverage-report-version", "2", "--coverage-report", str(coverage)])
    return code, json.loads(capsys.readouterr().out), coverage


@pytest.mark.parametrize("setup,before,after,expected", [
    pytest.param("err := TypedInput()", "require.NoError(t, err)", "require.Nil(t, err)", "block",
                 id="interface-no-error-to-reflected-nil"),
    pytest.param("err := TypedInput()", NIL_GUARD, "assert.Nil(t, err)", "block",
                 id="interface-guard-to-reflected-nil"),
    pytest.param("err := TypedNonNilInput()", "assert.NotNil(t, err)", "assert.Error(t, err)", "block",
                 id="reflected-not-nil-to-interface-error"),
    pytest.param(POINTERS, POINTER_GUARD, EQUAL, "block", id="pointer-identity-to-deep-equality"),
    pytest.param("err := TypedInput()", NIL_GUARD, "require.NoError(t, err)", "pass",
                 id="interface-guard-to-no-error"),
    pytest.param(POINTERS, POINTER_GUARD, 'if want != got { t.Errorf("unacceptable sample") }', "pass",
                 id="pointer-identity-operands-reversed"),
    pytest.param('got := strings.Compare("a", "b")\n    want := strings.Compare("a", "b")',
                 POINTER_GUARD, EQUAL, "gap", id="external-return-types-unknown"),
    pytest.param("err := ActualPointer()", NIL_GUARD, "assert.Nil(t, err)", "pass",
                 id="concrete-pointer-guard-to-reflected-nil"),
    pytest.param("got := Total()\n    want := Total()", POINTER_GUARD, EQUAL, "pass",
                 id="integer-operands-to-testify-equal"),
    pytest.param("ActualPointer := Total\n    ExpectedPointer := Total\n    " + POINTERS,
                 POINTER_GUARD, EQUAL, "pass", id="shadowed-functions-return-integers"),
])
def test_typed_assertion_change_on_committed_range(tmp_path, capsys, setup, before, after, expected):
    code, report, coverage = committed_report(tmp_path, capsys, setup, before, after)
    if expected == "block":
        assert (code, report["verdict"]) == (1, "block")
        [finding] = report["findings"]
        assert (finding["rule"], finding["severity"], finding["allowlisted"], finding["path"], finding["unit"]) == (
            "ASSERT_WEAKENED", "high", False, "total_test.go", "TestSample")
    else:
        assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    if expected == "gap":
        [scope] = [s for s in json.loads(coverage.read_bytes())["scopes"] if s["language"] == "Go"]
        assert scope["status"] == "incomplete"
        assert {(g["path"], g["side"], g["reason"]) for g in scope["gaps"]} == {
            ("total_test.go", side, "Go and Testify comparison semantics depend on operand types")
            for side in ("before", "after")
        }


@pytest.mark.parametrize("old_signature,new_signature", [("*int", "int"), ("int", "*int")])
def test_type_evidence_tracks_both_git_snapshots(tmp_path, capsys, old_signature, new_signature):
    def product(signature):
        value = "&shared" if signature == "*int" else "shared"
        return (f"package directcheck\n\nvar shared = 7\n"
                f"func ActualPointer() {signature} {{ return {value} }}\n"
                f"func ExpectedPointer() {signature} {{ return {value} }}\n")

    code, report, _ = committed_report(tmp_path, capsys, POINTERS, POINTER_GUARD, EQUAL,
                                       product(old_signature), product(new_signature))
    assert (code, report["verdict"], report["findings"]) == (0, "pass", [])


@pytest.mark.parametrize("setup,strict,loose", [
    pytest.param("err := TypedInput()", "require.NoError(t, err)", "require.Nil(t, err)", id="nil"),
    pytest.param(POINTERS, POINTER_GUARD, EQUAL, id="pointer"),
])
@pytest.mark.parametrize("before,after,expected", [
    pytest.param("strict loose strict", "loose loose loose", "block", id="only-loose-remain"),
    pytest.param("strict loose strict", "loose strict strict", "pass", id="reorder-three"),
    pytest.param("strict loose strict", "strict loose loose", "pass", id="one-strict-remains"),
    pytest.param("strict loose", "loose strict", "pass", id="reorder-two"),
    pytest.param("loose loose loose", "strict loose strict", "pass", id="restore-strict-checks"),
])
def test_repeated_typed_assertions(tmp_path, capsys, setup, strict, loose, before, after, expected):
    statements = {"strict": strict, "loose": loose}
    old = "\n    ".join(statements[kind] for kind in before.split())
    new = "\n    ".join(statements[kind] for kind in after.split())
    code, report, _ = committed_report(tmp_path, capsys, setup, old, new)

    if expected == "pass":
        assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    else:
        assert (code, report["verdict"]) == (1, "block")
        assert {(f["rule"], f["severity"], f["allowlisted"], f["path"], f["unit"]) for f in report["findings"]} == {
            ("ASSERT_WEAKENED", "high", False, "total_test.go", "TestSample")
        }


@pytest.mark.parametrize("keep_strict", [False, True], ids=["all-loose", "retain-strict"])
def test_reordered_pointer_groups_keep_their_comparison_partner(tmp_path, capsys, keep_strict):
    setup = POINTERS + "\n    zOther := ExpectedPointer()"
    before, after = [], []
    for right in ("want", "zOther"):
        strict = f'if got != {right} {{ t.Errorf("original") }}'
        loose = f"assert.Equal(t, {right}, got)"
        before.extend([strict, loose, strict])
    for right in ("zOther", "want"):
        strict = f'if got != {right} {{ t.Errorf("updated") }}'
        loose = f'assert.Equal(t, {right}, got, "updated")'
        after.extend([loose, strict if keep_strict else loose, loose])

    code, report, _ = committed_report(tmp_path, capsys, setup, "\n    ".join(before), "\n    ".join(after))
    if keep_strict:
        assert (code, report["verdict"], report["findings"]) == (0, "pass", [])
    else:
        assert (code, report["verdict"]) == (1, "block")
        partners = set()
        for finding in report["findings"]:
            assert (finding["rule"], finding["severity"], finding["allowlisted"]) == ("ASSERT_WEAKENED", "high", False)
            [right] = [name for name in ("want", "zOther") if name in finding["before"]["text"]]
            assert f"assert.Equal(t, {right}, got," in finding["after"]["text"]
            partners.add(right)
        assert partners == {"want", "zOther"}
