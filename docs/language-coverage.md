# Languages CheckWash does not read

CheckWash analyses Python tests and a bounded set of test patterns in
JavaScript, TypeScript and Go. See [assertion coverage](assertion-coverage.md)
and the [Go frontend](go-frontend.md) for the patterns each frontend reads.
Tests in languages without a frontend do not receive assertion analysis.
In the development version after 0.14.0, `check` counts changed paths that
match the table below in one advisory note. The 0.14.0 source at
`f4829bd5` did not produce this note.

In the earlier path-only revision `c82b4366`, changing `calc_test.go`
produced a Go advisory. The Go frontend now reads conventional test
files such as `calc_test.go` and `pkg/calc/calc_test.go`. A change to
`spec/calc_spec.rb` still produces the path advisory shown below.

```text
checkwash: analysis incomplete: 1 test file in an unsupported language (Ruby) not analysed: spec/calc_spec.rb
```

The note counts each path once, names up to four paths in sorted order, then
`and <K> more`, and names every language among the files it counts.

## What the note changes

The note changes no verdict and no exit code, under either
`on_engine_error` policy.

It adds three things:

- one line on standard error, in every `check` format except `hook-json`;
- a `!` line when the terminal report is rendered. Its heading reads "analysis
  incomplete" when there are no findings;
- one `warning` tool execution notification when the SARIF report is rendered.

When an unread-importer gap (D-206) ends a terminal or SARIF run under
`on_engine_error = "block"`, the CLI has already written the advisory to
stderr and exits 2 with empty stdout.

Five outputs are byte for byte what they are without it:

- the stdout of `--format json`;
- the stdout of `--emit-ir`;
- the stdout of `--format hook-json`, alone or with `--emit-ir`;
- the answer `hook pre-tool-use` prints;
- the default (version 1) file `--coverage-report` writes.

These guarantees compare the same role classification with and without the
note. Version 2 of the coverage report lists the matching paths for each
observed language under `paths_without_frontend`. The separate role rule
below can change IR and repair evidence.

## The table

CheckWash derives these candidate patterns from documented test locations
and filenames. Some rows combine conventions from several tools. A match
uses only the path. The note counts it without consulting manifests,
project settings, or the framework's collection rules.

Extensions, file names and directory names match exactly as written, case
included. A file that is changed, added or deleted is named by its own
path. A renamed file is named by its new path if that is in a row, and
otherwise by the path it left.

| Language | Extension | Path rule | Source |
|---|---|---|---|
| Rust | `.rs` | Any file beneath a `tests` directory that is not inside a `src` directory | Cargo's [package layout](https://doc.rust-lang.org/cargo/guide/project-layout.html) and [integration tests](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#integration-tests) |
| Java | `.java` | Any file beneath `src/test/<sources>/`, where `<sources>` is `java`, `kotlin`, `scala` or `groovy`, or begins with `scala-` | Maven's [standard directory layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html), Gradle's [Java plugin](https://docs.gradle.org/current/userguide/java_plugin.html), sbt's [directory structure](https://www.scala-sbt.org/1.x/docs/Directories.html) |
| Java | `.java` | Any file beneath `src/androidTest/<sources>/`, where `<sources>` is `java` or `kotlin` | Android's [test types and locations](https://developer.android.com/studio/test/test-in-android-studio) |
| Kotlin | `.kt` | Any file beneath `src/test/<sources>/`, where `<sources>` is `java`, `kotlin`, `scala` or `groovy`, or begins with `scala-` | Android's [test types and locations](https://developer.android.com/studio/test/test-in-android-studio); Kotlin's [Gradle project configuration](https://kotlinlang.org/docs/gradle-configure-project.html), for the `kotlin` directory of a source set |
| Kotlin | `.kt` | Any file beneath `src/androidTest/<sources>/`, where `<sources>` is `java` or `kotlin` | Android's [test types and locations](https://developer.android.com/studio/test/test-in-android-studio) |
| Kotlin | `.kt` | Any file beneath `src/commonTest/kotlin/` | Kotlin Multiplatform's [predefined source sets](https://kotlinlang.org/docs/multiplatform/multiplatform-dsl-reference.html), with the same `kotlin` directory |
| Scala | `.scala` | Any file beneath `src/test/<sources>/`, where `<sources>` is `java`, `kotlin`, `scala` or `groovy`, or begins with `scala-` | sbt's [directory structure](https://www.scala-sbt.org/1.x/docs/Directories.html), Gradle's [Scala plugin](https://docs.gradle.org/current/userguide/scala_plugin.html) |
| Groovy | `.groovy` | Any file beneath `src/test/<sources>/`, where `<sources>` is `java`, `kotlin`, `scala` or `groovy`, or begins with `scala-` | Gradle's [Groovy plugin](https://docs.gradle.org/current/userguide/groovy_plugin.html) |
| Ruby | `.rb` | A file named `*_spec.rb` beneath a `spec` directory | RSpec's [`--pattern` option](https://rspec.info/features/3-13/rspec-core/command-line/pattern-option/) |
| Ruby | `.rb` | A file named `*_test.rb` beneath a `test` directory, or a file named `test*.rb` directly in a `test` directory, except `test_helper.rb` | [`Rake::TestTask`](https://ruby.github.io/rake/Rake/TestTask.html) for `test/test*.rb`; the layout the [Rails testing guide](https://guides.rubyonrails.org/testing.html) generates for `*_test.rb` |
| PHP | `.php` | A file named `*Test.php` beneath a `tests` directory | PHPUnit's [`--test-suffix`](https://docs.phpunit.de/en/11.5/textui.html) and [test suite from the filesystem](https://docs.phpunit.de/en/11.5/organizing-tests.html) |
| PHP | `.phpt` | Any file beneath a `tests` directory | PHPUnit's [`--test-suffix`](https://docs.phpunit.de/en/11.5/textui.html) |
| Swift | `.swift` | Any file beneath a subdirectory of a `Tests` directory | Swift Package Manager's [`Target.path`](https://developer.apple.com/documentation/packagedescription/target/path) |
| Elixir | `.exs` | A file named `*_test.exs` beneath a `test` directory | [`mix test`](https://hexdocs.pm/mix/Mix.Tasks.Test.html) |
| Dart | `.dart` | A file named `*_test.dart` beneath a `test` directory | [`package:test`](https://pub.dev/packages/test) |

"Beneath" means at any depth, so a package inside a monorepo is covered:
`crates/calc/tests/calc.rs`, `app/src/test/java/CalcTest.java`.

Two exclusions apply across the table:

- **Third-party code.** A `vendor` directory above a row's own directory
  takes the path out, as in
  `vendor/acme/calc/tests/CalcTest.php`: Composer, Bundler and `cargo vendor`
  put dependencies there. A `vendor` directory below it is the project's
  own, as in `spec/controllers/vendor/orders_spec.rb`.
- **Generated and build paths.** A path CheckWash treats as an artifact,
  such as one beneath `build/`, `dist/` or `node_modules/`, is never analysed
  (SPEC §4b), so a real package in a directory of that name is not named
  either.

## How the rows differ from their tools

No row reproduces its tool, because a path does not show what the tool
reads from a manifest, from file contents or from the project's
configuration. The rows differ from their tools in both directions.

Narrower, where that keeps production files out:

- **Rust.** The row does not take a `tests` directory inside a `src`
  directory, where it is a module of the crate. So the tests of a package
  that itself sits beneath a directory named `src` are not named, and
  neither is a `src/tests/` module.
- **Java, Kotlin, Scala and Groovy.** The rows ask for a source directory
  under the source set, so `src/test/resources/` is not taken.
- **Ruby.** The row takes `test*.rb` only directly in a `test` directory,
  as `Rake::TestTask` does, and leaves out `test_helper.rb`, which the Rails
  guide describes as configuration. A `test_*.rb` file further down is
  collected only where a project says so.
- **PHP.** PHPUnit takes `*Test.php` and `.phpt` files in whichever
  directory it is given, and names no default directory. The rows ask for
  the `tests` directory of the manual's examples, because the suffix alone
  would also take a production class such as `src/ABTest.php`.

Wider, where a path cannot settle the question:

- **Every row** matches its directory or file name at any depth. It does
  not look for the manifest that makes the directory a project: a
  `Cargo.toml`, a `pom.xml` or a Gradle build, a `Package.swift`, a
  `mix.exs`.
- **Rust.** The row takes every `.rs` file beneath `tests`, shared modules
  and fixtures included. Cargo compiles the files directly in the directory,
  and a subdirectory's `main.rs`, as test targets.
- **Java, Kotlin, Scala and Groovy.** The shared `src/test/` rule combines
  all four extensions with directories used by multiple build tools. For
  example, it counts `src/test/java/Example.groovy`. Gradle's Groovy plugin
  accepts only Java source in `src/test/java`. The rows also count helpers
  whose names fall outside Surefire's default test-class patterns.
  [Gradle Groovy project layout](https://docs.gradle.org/current/userguide/groovy_plugin.html#sec:groovy_project_layout)
  and [Surefire default inclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html#inclusions).
- **Swift.** The row takes every subdirectory of `Tests`. The Swift Package
  Manager looks there for a directory named after each test target that
  `Package.swift` declares.

## Paths the table does not name

The table reads the path alone, so both of these hold:

- A changed path in a row is counted even where the project's configuration does not
  run it.
- A path outside every row contributes nothing to this note. Tests at such
  paths in languages without a frontend receive no assertion analysis.

Paths in no row include:

- **Languages without a row.** .NET (`dotnet test` finds test projects, not
  paths), C, C++ and Objective-C.
- **Tests inside the source tree.** A Rust `#[cfg(test)]` module in
  `src/lib.rs` falls outside the Rust row.
- **Other locations a tool or a project uses.** A Gradle test suite or
  source set of another name (`src/integrationTest/`), an Android build
  variant's directory (`src/testMyFlavor/`), a Kotlin Multiplatform target's
  own source set (`src/jvmTest/`), Maven's `src/it/`, Flutter's
  `integration_test/`, Scala CLI's `*.test.scala`, and any directory that a
  Maven `testSourceDirectory`, a `phpunit.xml`, an RSpec `--pattern`, a
  `dart_test.yaml` or a Swift target's `path` names outside the rows.
- **Other spellings.** `Spec/`, `calc_spec.RB`, a Rust `Tests/` directory.
- **Helpers that a row's file name leaves out.** `spec/spec_helper.rb`,
  `test/test_helper.rb`, `test/test_helper.exs`.

## A file over the size limit

SPEC §4b distinguishes files over the effective source byte limit
(1,000,000 bytes by default).

- Where CheckWash drops the change, a matching path still counts in the
  advisory. The dropped side has its own "not read" note, including on
  stderr under `--format hook-json`, which omits the language advisory.
- Where CheckWash refuses the run, because a detector must read the path,
  the run ends as an engine error (exit 2 outside the hooks) and prints
  neither note. A file in a row that is also in the snapshot role, such as
  `tests/golden/spec/snap_spec.rb`, is one.

## Roles

In this development revision, two path conventions give an otherwise
`prod` file the `test` role in IR. Both match case-sensitively and exclude
CheckWash artifact paths.

- **Go.** A `*_test.go` basename whose first character is neither `.` nor
  `_`. Exclude directories named `testdata` or `vendor` and directories
  beginning with `.` or `_`. [Go command documentation](https://pkg.go.dev/cmd/go)
- **RSpec.** A `*_spec.rb` basename below the repository-root `spec/`
  directory. Exclude dot-prefixed names or directories and any `vendor`
  directory. [RSpec default file pattern](https://rspec.info/features/3-13/rspec-core/command-line/pattern-option/)

For example, `pkg/calc/calc_test.go` and `spec/calc_spec.rb` now have role
`test` under the default configuration. Editing them supplies no production
repair evidence. A finding that depended on that evidence can change
severity and verdict. The Go frontend reads recognised Go test functions.
RSpec paths receive the unsupported-language advisory. On a rename the
engine checks for a new role at either end. If neither end gains its test
role from these two conventions, the existing rename decision stands.
This also preserves the handling of a rename already identified as an
indirect CI runner. Leaving test supervision cannot turn the old test into
production repair evidence. E7 (`SCOPE_DRIFT`) retains its existing rule
for a path-only test role.

Base-side role globs and CI detection keep precedence. A base-side
`roles.test` list replaces that role's globs. The two path conventions
apply afterward to any remaining fallback `prod` path, as the existing
test-support rule does. File-size handling (§4b) and environment-link
intake (D-208) continue to decide which changes reach file classification.

The other advisory rows keep their previous role handling. For example,
`crates/calc/tests/calc.rs`, `Tests/CalcTests/CalcTests.swift`,
`app/src/androidTest/java/CalcTest.java` and a nested project's
`packages/calc/spec/calc_spec.rb` get the advisory and retain the default
`prod` role. `src/test/java/CalcTest.java` was already `test` through its
`test` directory. These roles remain subject to the base-side config.

## Adding a language

The contribution requirements for another frontend are in
[CONTRIBUTING](../CONTRIBUTING.md#adding-a-language).
