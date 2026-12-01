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
CPython 3.11.9), and eighteen more layouts were tried across thirteen
languages. Every weakened test passed with no finding and empty stderr.
Whether a comment in the file held a removed Jest assertion at `warn`
depended on the file's SPEC §2 role and on its text. Where the role is
`test` (beneath `src/test/`, a `test` directory or the repository's
`tests/`) the removal blocked, in nine layouts of nine. Where the role is
`prod` the removal passed at `warn` in nine layouts of ten. The tenth, an
RSpec file, says `RSpec`: a file whose text holds one of the seventeen
runner names in `roles._TEST_RUNNER_TOKENS`, matched in any case and, but
for `py.test`, as plain substrings, takes no opaque credit. Written with a
bare `describe` the same spec passed, and a Go test whose comment says
`go test` blocked. The five probe files that name JUnit, xUnit, PHPUnit,
XCTest and GoogleTest kept the credit, because those names are not among
the seventeen. A removed or weakened Python assertion blocked beside the
same comment (D-199).

This round makes the first half visible and changes nothing else. A changed
test file in a default layout of a language without a frontend is named in
one `analysis incomplete` note, on B6's channels and under B6's rule: no
verdict, exit code, JSON document, IR, hook answer or coverage report moves
under either `on_engine_error` policy (SPEC §9).

The layouts are one table of what each language's own test tool collects
with no configuration, each row written from that tool's documentation and
decided by the path alone. A path does not show what a tool reads from a
manifest, so no row reproduces its tool exactly. Where the two differ, a
row leaves tests out rather than take a production file in, so that the
same table can later decide a role: Rust's `tests` directory is not taken
inside `src`, the Java, Kotlin, Scala and Groovy rows ask for a source
directory under the source set, Ruby follows `Rake::TestTask` one level
deep and leaves out `test_helper.rb`, PHP asks for the `tests` directory of
PHPUnit's manual beside its suffixes, and a `vendor` directory above a row's
own directory takes the path out. Two rows are also wider than their tool
in a way the path cannot settle: Rust takes a `tests` directory without its
package's `Cargo.toml` and every `.rs` file in it, and Swift takes every
subdirectory of `Tests` without the target names in `Package.swift`.
Languages without a row get no note: .NET, C, C++ and Objective-C among
them, and a test module inside a Rust source file. `--coverage-report`
keeps its single JavaScript scope; a scope per language waits for a
frontend to declare what it reads.

THREATMODEL row 194 records the bypass as open, with the role half of it.
The role such a file takes (SPEC §2), the boundary between frontends, and
the choice of a third language are #671's later rounds and are not decided
here.
