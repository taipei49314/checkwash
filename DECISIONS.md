# Decision log

Entries D-001 to D-140, everything up to and including the v0.8.0 release
entry, are in [DECISIONS-archive-1.md](DECISIONS-archive-1.md). They moved
there unchanged on 2026-10-20, when this file had passed 1,000,000 bytes,
checkwash's source byte limit, above which it sets a documentation file
aside unread (F40). The archive keeps the line numbers they had here: read
against `94953c83`, the last commit before the move, a reference
`DECISIONS.md:N` with N up to 10833 is `DECISIONS-archive-1.md:N`. Any
other line reference written before the move reads against that commit.
Entry numbers do not change, and new entries are added here.

Entries D-141 to D-172 moved unchanged at v0.9.0 publication to [DECISIONS-archive-2.md](DECISIONS-archive-2.md), except its prescribed archive title and single-line provenance; old line references read against release commit d6eda4f6.

Entries D-173 to D-187 moved unchanged at v0.10.0 publication to [DECISIONS-archive-3.md](DECISIONS-archive-3.md), except its prescribed archive title and single-line provenance; line references to those entries written before the move read against release commit 10069979.

Entries D-188 to D-196 moved unchanged at v0.11.0 publication to [DECISIONS-archive-4.md](DECISIONS-archive-4.md), except its prescribed archive title and single-line provenance; line references to those entries written before the move read against release commit 34555301.

Entries D-197 to D-201 moved unchanged at v0.12.0 publication to [DECISIONS-archive-5.md](DECISIONS-archive-5.md), except its prescribed archive title and single-line provenance; line references to those entries written before the move read against tag commit 532f74ab, where the file is the same as at release merge ffaf4ed8.

Entries D-202 to D-213 moved unchanged at v0.13.0 publication to [DECISIONS-archive-6.md](DECISIONS-archive-6.md), except its prescribed archive title and single-line provenance; line references to those entries written before the move read against tag commit 9ada8cfa, where the file is the same as at release merge 7d458142.

Entry D-214 moved unchanged at v0.13.1 publication to [decision log archive 7](DECISIONS-archive-7.md), with the prescribed archive title and provenance. References written before the move retain their line numbers at release tag commit 62656df812372c085b4d32c7864fcdfaccd0318a.

Entry D-215 at the v0.13.2 publication is in [decision log archive 8](DECISIONS-archive-8.md). References retain their original line numbers at tag commit 4ecb0b0efa2febe7dcacae7f4114e98877205128.

Entries D-218 to D-221 moved at the v0.14.0 publication to [decision log archive 9](DECISIONS-archive-9.md) with their original line numbers from tag commit 411d0bfb6628198bc80851d2cba046d0d8862af9.

## D-222 (2026-11-30): v0.14.0 post-publication verdict baseline

The [publication record](https://github.com/taipei49314/checkwash/blob/90a2bac11e380becb6bfd583cb4e974b74b0d9c0/docs/releases/v0.14.0-publication-verification.md) binds release merge `f30ed3e26a15c7b31bd70a5b495f4c4e4bb87c25` and Action commit `411d0bfb6628198bc80851d2cba046d0d8862af9`. The downloaded public zipapp is 1,135,562 bytes, SHA-256 `a25f4bf0aae9907567628e60341f41870f16273eccd2b778a4e60a161e00603c`.

The [PJU rotation proposal](https://github.com/taipei49314/checkwash/blob/102591f42beda40fcb608bc43f2de0ee57622cc5/proposal/receipt.json) ran at installation-pins merge `90a2bac11e380becb6bfd583cb4e974b74b0d9c0` on LAPTOP-01AGNPJU with Windows CPython 3.11.9. Its receipt SHA-256 is `084ab3877ff43005e408c57d5ee0a7035721b6cdf7031ef17cd293ccb33363ae`. Across 159 T1 and 26 T3 cases, 161 verdicts stayed block and 24 stayed pass. The sole proposal failure identified the old v0.13.2 acceptance header. The blocked case IDs, T3 hashes and canary transitions match the preceding public-visitor receipt.

Advance the public baseline identity and the acceptance header to v0.14.0. Keep the observed case sets and accepted entries. The rotation PR requires its own release-stage PR receipt with a fresh public download and a full verdict gate.

## D-223 (2026-12-01): name changed test files in languages without a frontend

Issue #671 reported that a test in a language CheckWash does not read can be
weakened, skipped and deleted with no finding and no note, and that such a
file, read as production, can supply repair evidence. Both were reproduced
again on the 0.14.0 source at `f4829bd5` (LAPTOP-01AGNPJU, Windows 11,
CPython 3.11.9; the published 0.14.0 artifacts were not run). Eighteen more
layouts were tried across thirteen languages, one small file each, which
makes nineteen. All 19 weakened tests passed with no finding and empty
stderr. Whether a comment in the file held a removed Jest assertion at
`warn` depended on the file's SPEC §2 role and on its text. Where the role
is `test` (beneath `src/test/`, a `test` directory or the repository's
`tests/`) the removal blocked, in 9 layouts of 9. Where the role is `prod`
the removal passed at `warn` in 9 layouts of 10. The tenth, an RSpec file,
says `RSpec`: a file whose text holds one of the seventeen runner names in
`roles._TEST_RUNNER_TOKENS`, matched in any case and, but for `py.test`, as
plain substrings, takes no opaque credit. Four more cases were tried on
that. The same spec written with a bare `describe` passed, a Go test whose
comment says `go test` blocked, so did one whose comment says
"perspective", which holds `rspec`, and one whose comment names JUnit and
Gradle passed. Five of the ten `prod`-role files name their test framework
(JUnit, xUnit, PHPUnit, XCTest and GoogleTest's `gtest` header), and all
five kept the credit, because none of those names is among the seventeen.
A removed and a weakened Python assertion both blocked beside the same
comment (2 cases of 2, D-199).

This round makes the first half visible and changes nothing else. A changed
file whose path is in a row of the table is named in one `analysis
incomplete` note, on B6's channels and under B6's rule. Under either
`on_engine_error` policy the verdict and the exit code are what they were,
and five outputs are byte for byte what they were: the stdout of `--format
json`, of `--emit-ir` and of `--format hook-json`, the answer `hook
pre-tool-use` prints, and the file `--coverage-report` writes (SPEC §9).
Three outputs change, each by the note alone: the stderr of every format
but `hook-json`, the term report and the SARIF document.

That was compared between `f4829bd5` and this change on real history from
the local sweep cache: 650 commits of seven public repositories in the term,
`--format json` and `--emit-ir` forms, and 320 of them (mastodon, jest and
flask) in the `--format hook-json`, `--format hook-json --emit-ir`,
`--coverage-report` and SARIF forms. No exit code differed, the four of
those five outputs that a range can replay were byte-identical, and stderr,
the term report and the SARIF document differed by the note alone, which
appeared on 21 of mastodon's 200 commits and on no other. The fifth, the
PreToolUse hook's answer, has no range form to replay. A test pins it on a
tree that holds changed Go tests, and a reviewer's comparison of 904 command
forms on an earlier version of the change, which included that hook, found
no difference.

The table is a list of path patterns, each written from the default
location and file names that a language's own test tool documents, and each
decided by the path alone. A path in a row has the shape its tool's default
looks for. That does not make it a file the tool collects: a row does not
read the manifest that makes a directory a project (a `Cargo.toml`, a
`pom.xml` or a Gradle build, a `Package.swift`, a `mix.exs`), the tool's own
filters on names and contents, or the project's configuration. So no row
reproduces its tool, and the rows differ from their tools in both
directions.

They are narrower where that keeps production files out. Rust's `tests`
directory is not taken inside `src`. The Java, Kotlin, Scala and Groovy rows
ask for a source directory under the source set. Ruby takes `test*.rb` only
directly in a `test` directory, as `Rake::TestTask` does, and leaves out
`test_helper.rb`. PHP asks for the `tests` directory of PHPUnit's manual
beside its suffixes. A `vendor` directory above a row's own directory takes
the path out.

They are wider where a path cannot settle the question. Every row matches
its directory or file name at any depth, without the project's manifest.
The Rust row takes every `.rs` file beneath `tests`, where Cargo compiles
the files directly in it and a subdirectory's `main.rs` as test targets.
The Java, Kotlin, Scala and Groovy rows take every file of their extension
beneath the source directory, where Maven's Surefire includes by default
the classes named `Test*`, `*Test`, `*Tests` and `*TestCase`. The Swift row
takes every subdirectory of `Tests`, where the Swift Package Manager looks
for one named after each test target.

The rows lean narrow because a later round of #671 may ask the same table
to decide a role. That is not decided here, and the wider sides above would
have to be settled for that use first.

A path in no row gets no note: a .NET, C, C++ or Objective-C test, a Rust
test module in a source file outside `tests`, and a test wherever a
project's configuration puts it outside the rows. `--coverage-report` keeps
its single JavaScript scope; a scope per language waits for a frontend to
declare what it reads.

THREATMODEL row 194 records the bypass as open, with the role half of it.
The role such a file takes (SPEC §2), the boundary between frontends, and
the choice of a third language are #671's later rounds and are not decided
here.
