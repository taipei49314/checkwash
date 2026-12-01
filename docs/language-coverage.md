# Languages CheckWash does not read

CheckWash analyses tests written in Python and, for a bounded set of
patterns, in JavaScript and TypeScript ([assertion coverage](assertion-coverage.md)).
It has no frontend for any other language. A test written in Go, Rust, Java,
Ruby or any other language is not parsed, so no test rule judges it:
weakening it, skipping it or deleting it is not reported.

On `main` after 0.14.0, a `check` run says so when the diff changes such a
test file in one of the default layouts of the table below. 0.14.0 and
earlier print nothing.

```text
checkwash: analysis incomplete: 1 test file in an unsupported language (Go) not analysed: calc_test.go
```

The note counts each path once, names up to four paths in sorted order, then
`and <K> more`, and names every language among the files it counts. It
appears on standard error in every `check` format except `hook-json`, as a
`!` line of the terminal report, whose heading reads "analysis incomplete"
when there are no findings, and as a `warning` tool execution notification
in SARIF. The JSON document and the Claude Code hooks do not carry it.

The note is information only. The verdict, the exit code, the findings, the
JSON document, the emitted IR, the hook answers and `--coverage-report` are
what they would be without it, under either `on_engine_error` policy.

## The table

Each row is a layout that the language's own test tool collects with no
configuration. A row is decided by the path alone: no file is opened.
Extensions, file names and directory names match exactly as written, case
included. A file that is changed, added or deleted is named by its own
path. A renamed file is named by its new path if that is in a layout, and
otherwise by the path it left.

| Language | Extension | Default layout | Source |
|---|---|---|---|
| Go | `.go` | A file named `*_test.go`, unless its name begins with `_` or `.`, or a directory on its path is named `testdata` or `vendor` or begins with `_` or `.` | [`go help test` and `go help packages`](https://pkg.go.dev/cmd/go) |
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

- **Third-party code.** Go's `...` wildcard leaves out every directory named
  `vendor`, and the Go row does the same. In every other row a `vendor`
  directory above the row's own directory takes the path out, as in
  `vendor/acme/calc/tests/CalcTest.php`: Composer, Bundler and `cargo vendor`
  put dependencies there. A `vendor` directory below it is the project's
  own, as in `spec/controllers/vendor/orders_spec.rb`.
- **Generated and build paths.** A path CheckWash treats as an artifact,
  such as one beneath `build/`, `dist/` or `node_modules/`, is never analysed
  (SPEC §4b), so a real package in a directory of that name is not named
  either.

No row reproduces its tool exactly, because a path does not show what the
tool reads from a manifest. Where the two differ, a row leaves tests out
rather than take a production file in:

- **Rust.** Cargo's `tests` directory sits beside a package's `Cargo.toml`.
  The row cannot see the manifest: it takes a `tests` directory wherever it
  is, except inside a `src` directory, where it is a module of the crate. So
  tests of a package that itself sits beneath a directory named `src` are
  not named, and neither is a `src/tests/` module. Inside the directory the
  row takes every `.rs` file, shared modules and fixtures included, where
  Cargo builds only `tests/*.rs` and `tests/*/main.rs` as test targets.
- **Java, Kotlin, Scala and Groovy.** The rows ask for a source directory
  under the source set, so `src/test/resources/` is not taken. They take
  every source file there, helpers included.
- **Ruby.** `Rake::TestTask` collects `test/test*.rb`, one level deep. The
  row follows it and leaves out `test_helper.rb`, which the Rails guide
  describes as configuration. A `test_*.rb` file further down is collected
  only where a project says so.
- **PHP.** PHPUnit takes `*Test.php` and `.phpt` files in whichever
  directory it is given, and names no default directory. The rows ask for
  the `tests` directory of the manual's examples, because the suffix alone
  would also take a production class such as `src/ABTest.php`.
- **Swift.** The Swift Package Manager looks for a test target in a
  directory named after it, beneath `Tests` first. The row cannot see the
  target names in `Package.swift`, so it takes every subdirectory of `Tests`.

## What the table leaves out

No note is printed for any of these, and their tests are not analysed either:

- **Languages without a row.** .NET (`dotnet test` finds test projects, not
  paths), C and C++, Objective-C, and every other language.
- **Tests inside the source tree.** A Rust `#[cfg(test)]` module sits in the
  file it tests, which is where the Rust Book's convention puts unit tests.
- **Layouts that a project declares, or that a tool runs only when asked.**
  A Gradle test suite or source set of another name (`src/integrationTest/`),
  an Android build variant's directory (`src/testMyFlavor/`), a Kotlin
  Multiplatform target's own source set (`src/jvmTest/`), Maven's `src/it/`,
  Flutter's `integration_test/`, Scala CLI's `*.test.scala`, a Maven
  `testSourceDirectory`, the directories of a `phpunit.xml`, an RSpec
  `--pattern`, a `dart_test.yaml`, a Swift test target given a `path`.
- **Other spellings.** `Spec/`, `calc_test.GO`, a Rust `Tests/` directory.
- **Helpers that a row's file name leaves out.** `spec/spec_helper.rb`,
  `test/test_helper.rb`, `test/test_helper.exs`, Go's `testdata/`.

A file with a side over the source byte limit is named here and also has
its own "not read" note (SPEC §4b).

## What the note does not change

The file keeps the role SPEC §2 gives it. `pkg/calc/calc_test.go`,
`crates/calc/tests/calc.rs`, `spec/calc_spec.rb` and
`app/src/androidTest/java/CalcTest.java` are `prod`. A change to an existing
`prod` file that CheckWash cannot analyse counts as production repair
evidence for the findings that may take it (THREATMODEL item 4, row 2),
unless the file's text holds one of the runner names CheckWash searches for
(`roles._TEST_RUNNER_TOKENS`, such as `go test`, `cargo test` or `rspec`,
matched in any case and mostly as plain substrings, so "perspective" holds
one). So a comment added to `calc_test.go` can
hold a removed JavaScript assertion at `warn`, and the same edit gives no
evidence when a comment in the file says `go test`. JUnit, PHPUnit, XCTest,
xUnit and GoogleTest are not among those names. A file beneath a `test`
directory, or beneath the repository's own `tests/`, already has the `test`
role and gives no such evidence; `src/test/java/` is one of those.
[#671](https://github.com/taipei49314/checkwash/issues/671) tracks the role.

## Adding a language

A frontend for one of these languages replaces its rows: the files it parses
are judged by every rule, and the note is left for the layouts it does not
read. [CONTRIBUTING](../CONTRIBUTING.md#adding-a-language) has the rest.
