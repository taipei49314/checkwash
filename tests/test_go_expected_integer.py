import datetime

from checkwash.change import FileChange
from checkwash.config import Config
from checkwash.contract import Contract
from checkwash.engine import analyze
from checkwash.frontends.go.tokens import small_integer


def test_go_integer_bases_separators_and_exact_range():
    for source, expected in (
        ("00", 0), ("+10", 10), ("-0", 0), ("0_10", 8), ("0O_10", 8),
        ("-0X_1_f", -31), ("0b0_1", 1), ("16_777_216", 2**24),
        ("-0x1000000", -(2**24)),
    ):
        assert small_integer(source) == expected, source
    for source in (
        None, "", "08", "0b_2", "0b__0", "0x", "0x1_", "0_x10", "0o09",
        "1__2", "_7", "٧", "7.0", "7i", "'a'", "int(7)", "1 << 3", "7e0",
        "0x7p0", "16777217", "-16777217", "1" * 4096,
    ):
        assert small_integer(source) is None, source


def change(before, after):
    def test_source(statement):
        imports = 'import "testing"\n'
        if "require." in statement:
            imports += 'import "github.com/stretchr/testify/require"\n'
        return ('package clock\n' + imports + 'func TestClock(t *testing.T) {\n'
                'const want = 7\ngot := len("weekday")\n' + statement + '\n}\n').encode()

    _, findings, verdict = analyze([FileChange("clock_test.go", "modified", test_source(before), test_source(after))],
                                   Config(), Contract(), [], datetime.date(2026, 12, 2))
    return [(f.rule, f.severity) for f in findings], verdict


def test_go_expected_integer_rewrites_in_both_directions():
    for template in (
        'require.Equal(t, {}, got)', 'if got >= {} {{ t.Fatal("bound") }}',
        'if {} <= got {{ t.Fatal("bound") }}', 'require.Less(t, got, {})',
        'require.True(t, got != {})',
    ):
        for old, new in (("7", "0x_8"), ("0x_8", "7")):
            assert change(template.format(old), template.format(new)) == (
                [("EXPECTED_VALUE_CHANGED", "high")], "block"), (template, old, new)


def test_go_expected_integer_requires_two_known_values():
    for template in ('require.Equal(t, {}, got)', 'if got >= {} {{ t.Fatal("bound") }}'):
        for old, new in (("7", "0b_111"), ("0_10", "8"), ("-0xF", "-15"),
                         ("7.0", "7"), ("int(7)", "7"), ("(7)", "7"), ("want", "7"),
                         ("16_777_217", "16_777_216")):
            assert change(template.format(old), template.format(new)) == ([], "pass"), (template, old, new)
            assert change(template.format(new), template.format(old)) == ([], "pass"), (template, new, old)

    # Testify's default int and a typed integer are different interface values.
    # The numeric rewrite rule does not interpret that conversion as a plain literal.
    assert change("require.Equal(t, int8(7), got)", "require.Equal(t, 7, got)") == ([], "pass")
