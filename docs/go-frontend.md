# Go test frontend

CheckWash reads changed Go unit-test source directly from the compared snapshots. It does not invoke Go, resolve modules, load plugins, run tests or execute source code. Go production files have no semantic frontend.

## Which files and units are read?

The basename must end in `_test.go` and start with a character other than `.` or `_`. Paths under `vendor`, `testdata`, hidden or underscore-prefixed directories and CheckWash artifact paths are excluded. The frontend uses a package-level `func TestXxx(t *testing.T)` declaration. The first character after `Test`, if present, must not be lowercase. The parameter name and explicit import alias may vary. Methods, benchmarks, fuzz targets, examples and TestMain suite behavior are outside this inventory. The scanner checks package and declaration boundaries without type-checking the package. [Go command](https://pkg.go.dev/cmd/go), [Go testing](https://pkg.go.dev/testing)

| Go construct | Evidence recorded |
| --- | --- |
| `if got != want { t.Errorf(...) }` and related failure guards | A single comparison or bare boolean condition followed by exactly one call to `Error`, `Errorf`, `Fatal`, `Fatalf`, `Fail` or `FailNow`. The assertion records the condition under which the test succeeds. The scanner reads equality, ordering, checks against `nil`, parentheses around the condition, and negation. Swapping a subject with a recognized literal preserves the comparison when the operator is reversed as needed. |
| Direct `t.Skip`, `t.Skipf`, `t.SkipNow` | A skip marker on the enclosing test or named subtest. |
| Direct Testify package calls | `Equal`, `NotEqual`, `Less`, `LessOrEqual`, `Greater`, `GreaterOrEqual`, `Nil`, `NotNil`, `NoError`, `Error`, `True`, `False`, and their formatted variants. The receiver must be the current testing parameter and the package must be imported from the official assert or require path. |
| Literal `t.Run("name", func(child *testing.T) { ... })` | A separate named child unit with its own assertions and markers. Admitted literal names use printable ASCII and ASCII whitespace. Whitespace becomes an underscore as in the Go runner. A slash or a repeated normalized name makes the root a coverage gap. |
| Local literal table followed by `for _, tc := range cases` | A single callback unit named `TestXxx/<cases>`. The sole loop statement must be `t.Run(tc.name, func(child *testing.T) { ... })`. Fields must be named with simple types, and complete keyed or positional rows must use supported scalar literals. The name field must hold string literals. The IR retains field names, rows and their count. |

The two Testify packages expose the same admitted forms. Equality calls spell expected value first, while ordering calls spell the left operand first. The seven additional assertion families `ElementsMatch`, `JSONEq`, `Regexp`, `WithinDuration`, `InDelta`, `ErrorAs`, and `ErrorIs` are recorded with unknown strength and a coverage diagnostic, including their formatted forms. The checker gives these forms no strength ranking. [Testify assert](https://pkg.go.dev/github.com/stretchr/testify/assert), [Testify require](https://pkg.go.dev/github.com/stretchr/testify/require)

Changing `require.Equal(t, 7, got)` to `require.True(t, got > 0)` can report `ASSERT_WEAKENED`. Changing the expected integer from 7 to 8 can report `EXPECTED_VALUE_CHANGED`. The latter rule applies in either direction when both sides have the same subject, comparison and polarity. It reads signed Go integer literals of up to 64 characters with absolute value at most 2²⁴, including equivalent base and underscore spellings. Floats, conversions and named constants fall outside this value check. [Changed integers](../tests/cases/go_expected_integer_changed.gwcase) · [Equivalent spellings](../tests/cases/go_expected_integer_preserved.gwcase)

Go compares pointers by identity. Testify's `Equal` can accept distinct pointers to equal contents. Testify's `Nil` can also accept an error interface holding a typed nil pointer, while `NoError` requires a nil error interface. When a rewrite between these forms keeps the operands and their types cannot establish equivalence, version 2 coverage marks both sides incomplete. The verdict can still be `pass`. [Testify equality](https://pkg.go.dev/github.com/stretchr/testify@v1.11.1/assert#Equal) · [Testify Nil](https://pkg.go.dev/github.com/stretchr/testify@v1.11.1/assert#Nil) · [Testify NoError](https://pkg.go.dev/github.com/stretchr/testify@v1.11.1/assert#NoError)

For a local boolean initialized by a comparison, rewriting `if !ok` as `if ok == false` can preserve its assertion. The scanner requires a unique match on the same variable and unchanged preceding statements. The coverage report still identifies the package context needed to resolve the name `false`, which Go permits a package to redeclare.

The gate requires more than an unparsed production edit to credit a repair for a Go test finding. For example, removing the month comparison while changing an unrelated `Days` constant produces `ASSERT_REMOVED` at HIGH with reason `OPAQUE_PROD_CHANGE_NOT_EVIDENCE`. Keeping both comparisons and editing only their error messages alongside the same constant change passes. [Removed comparison](../tests/cases/go_assert_removed_opaque.gwcase) · [Preserved comparisons](../tests/cases/go_assert_preserved_with_product_change.gwcase)

## What happens at a coverage boundary?

Whole-file gaps include invalid UTF-8, an unreadable package/declaration boundary, unterminated literals and comments, unmatched delimiters, dot-imported testing APIs and a scanner limit. A leading UTF-8 BOM is accepted. Explicit build constraints and recognized operating-system or architecture suffixes produce a gap because no build target was selected. The per-file limits are 262,144 bytes, 32,768 tokens, 96 levels of delimiter nesting, 256 units, 12 levels of subtests and 256 rows per literal table. [Go lexical rules](https://go.dev/ref/spec#Lexical_elements), [Go build constraints](https://pkg.go.dev/cmd/go#hdr-Build_constraints)

A whole-file gap withdraws both sides' units from comparison. A valid file reduced to its package declaration can establish test removal. A rename out of the Go test layout can establish disappearance of readable units even under a configured role. If the old side has no identifiable unit, the existing role-based rename policy applies and the report retains any old-side coverage gap. If snapshot intake sets a change aside for its source size, the coverage report can identify the affected sides without opening the file.

For a Git rename that ports a Go file into Python, JavaScript or TypeScript,
the destination frontend reads the new source. The Go coverage entry keeps
the original test path and its `before` side. In the reverse direction, Go
reads the new Go test path, and the previous language keeps any test units
identified by the existing rename rules.

A conditional outside the single failure-guard form, a computed subtest name, an indirect testing helper, a locally shadowed testing binding, an unsupported Testify function or an unmodelled loop records a gap for the containing top-level test. CheckWash withdraws that root and its descendants on both sides, including any assertions or skip parsed elsewhere in that root. Independently readable top-level tests in the same file still contribute findings. Dynamic helper bodies, suite fixtures, type resolution, runtime row generation, conditional collection, and assertions expressed without a recognized testing binding have no general coverage.

On ordinary reports, a diagnostic is shown once per path and reason. The coverage data retains the side on which each gap was observed. A gap itself adds no finding or repair credit. The golden fixtures `go_frontend_guard_loss`, `go_frontend_skip`, `go_frontend_table` and `go_frontend_preserve` exercise the semantic rules through the engine. The Go frontend tests also compare a committed range through `check` and inspect its emitted IR.
