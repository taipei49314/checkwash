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

Issue #671 reported two gaps. A change that reduced testing in a language
CheckWash does not read could pass without a finding or a note. A file
read as production could also supply repair evidence. Both observations
were reproduced on the 0.14.0 source at `f4829bd5` (LAPTOP-01AGNPJU,
Windows 11, CPython 3.11.9). The published artifacts were outside that
run. The initial Go layout and eighteen further layouts covered thirteen
languages, one small file per layout. All 19 standalone changes passed
with no finding and empty stderr. On the candidate at `19eaea55` all 19
still passed, and the new note identified 14 of these single-file changes.

In the paired Jest cases the removal blocked in all nine `test`-role
layouts. In nine of ten `prod`-role layouts the engine recorded an opaque
production change and the finding stayed at `warn`. The remaining case
blocked. Four additional comparisons checked the existing runner-text
condition. Its seventeen tokens are case-insensitive, with a name boundary
for the dotted token. Five of the ten `prod`-role probe files referenced
JUnit, xUnit, PHPUnit, XCTest or GoogleTest. All five retained the credit
in those probes. Two later path probes, Android's Java test source set and
Kotlin Multiplatform's common test source set, also stayed at `warn`. A
removed and a weakened Python assertion both blocked in the two controls
(D-199). The counts describe these cases. No rate on real changes was
measured for the role or repair-evidence effect.

This round makes the first gap visible. A matching changed file counts
towards one `analysis incomplete` note on B6's channels (SPEC §9). Under
either `on_engine_error` policy the verdict, exit code, machine outputs
specified in §9, findings and roles are preserved. The note can add an
advisory on stderr, a `!` line and a changed clean-pass heading in a term
report, and a warning notification with its enclosing invocation in a SARIF
report. The term and SARIF changes apply when that report is rendered.

The real-history comparison used `f4829bd5` and `19eaea55` on 650 commits
from seven public repositories in the local sweep cache. In the term,
`--format json` and `--emit-ir` runs, exit codes matched, JSON and IR
stdout were byte-identical, and stderr matched after removing the advisory.
The term comparison removed the new `!` line and restored the previously
clean heading where it had changed. The reports then matched. The note
appeared on 21 of mastodon's 200 commits and on none of the other 450.

On a subset of 320 commits (mastodon 200, jest 60, flask 60), the two
`--format hook-json` forms, with and without `--emit-ir`, had identical exit codes,
stdout and stderr. The coverage comparison matched exit codes and the
presence and bytes of the report file. SARIF exit codes matched and the
parsed documents matched after removing the new notification and its
otherwise empty invocation wrapper. SARIF carried the notification on 21
commits. The `hook pre-tool-use` answer has no range form to replay. A
working-tree test pins its answer with a changed Go test present. A
separate review of an earlier implementation included that hook among
904 command forms compared once per engine. PR #672 records the scope of
that earlier check and the rename correction that followed it.

The table draws on test tools' documented path conventions. Each row uses
the path alone. Manifests, tool-specific filters and project configuration
can change what the tool actually collects. For PHP the row uses the
`tests` directory of the PHPUnit manual's examples. PHPUnit supplies the
suffixes and accepts a directory selected by the caller. The JVM rows
combine source-directory shapes across tools and languages. In particular,
a file whose extension belongs to one JVM language may match a source
directory associated with another.

The rows are narrower in some places. Rust's `tests` directory is not
taken inside `src`. The Java, Kotlin, Scala and Groovy rows require a
source directory under the source set. The Ruby row for `test*.rb` looks
directly in a `test` directory, as `Rake::TestTask` does, and leaves out
`test_helper.rb`. Vendor and artifact exclusions further limit the rows
(SPEC §9).

In other places the rows are wider. They can match in nested directories
without a project manifest. The Rust row takes every `.rs` file beneath
the matched `tests` directory, including shared modules. Cargo's default
integration test targets are the files directly in `tests` and the
`main.rs` of its immediate subdirectories. The JVM rows can include source
helpers and combinations outside a given tool's defaults. Maven Surefire,
for example, also applies class-name patterns. The Swift row takes every
subdirectory of `Tests`, while Swift Package Manager looks for a directory
named for a declared test target.

A path outside every row contributes nothing to this notification,
regardless of its contents or the project's configuration. Examples in the
initial sample include C#, C++, Bats and a Rust source module. `--coverage-report`
keeps its single JavaScript scope. A scope per language waits for a
frontend to declare what it reads. THREATMODEL row 194 keeps both gaps
open. Reusing this table to decide a role would require resolving its
wider matches first. The role under SPEC §2, the boundary between
frontends and the choice of a third language remain for later rounds of
#671.

Maintainer approval (2026-12-02, Asia/Taipei). Nelson approved the fourth
version of the three protected passages for round 1 and authorized their
application, verification and merge in PR #672. The approved review file
has SHA-256 `5555d68d02ff5232658c83168d07da531548c4f29dcc4789208889b7d6ac3c70`.

## D-224 (2026-12-02): assign a test role to two unsupported-language path conventions

Issue #671's first round identified changed test-shaped paths in languages
without a frontend. Its broader advisory table reads only paths and can
include files a tool does not collect. For Q1, use a separate, conservative
role rule. Apply it to otherwise `prod` paths bearing Go's test filename
suffix or RSpec's spec filename suffix below the repository-root `spec/`,
with the exclusions in SPEC §2. Go's package conventions and RSpec's
default directory and file pattern support these two choices. Nested RSpec
project roots, JVM source-directory conventions, Cargo test directories
and Swift targets do not gain a new role from this decision.

Keep the existing configured roles and CI evidence ahead of this rule.
Apply the same path conventions to ordinary file classification and the
old side's eligibility for production credit. Extend rename supervision
only when the conventions actually give either endpoint a new test role.
Existing direct and one-hop CI classification keeps precedence. This
can change a finding's severity and verdict when it previously depended
on that credit. E7 keeps its existing table-role fallback. Intake still
decides whether a file is readable and reaches classification. The broader
reporting rule, the test frontends and the severity policy are unchanged.

## D-225 (2026-12-02): version frontend coverage and bound JS/TS evidence

Adopt a frontend registry for classification, parsing, collection and
reporting. Preserve D-223's version 1 sidecar by default. Offer the
per-language evidence specified in §9 through explicit version 2
selection. A path, an aligned unit and an assertion candidate describe
different observations and carry the scope stated in their own record.

Round 6 (#671, #320) records literal runner selectors, enclosing suite
tables, bounded computed titles and direct same-file callbacks. Use
selector evidence for path-match warnings. Carry changed JS/TS production
functions and directly imported calls in optional IR3 footprints. Actual
CI collection and JS/TS repair credit require their existing independent
evidence.

## D-226 (2026-12-02): admit bounded Go test analysis and refuse opaque repair credit

Admit the Go test frontend on D-224's qualifying Go paths. Its
standard-library and Testify evidence, test obligations and limits are
specified in §2b. Bounded same-package signatures can inform the
comparison of test predicates. Transfer Go out of D-223's unsupported-layout table.
Expose identifiable gaps on ordinary reporting channels and in the
version 2 `bounded_test_scan` scope. A gap alone supplies no finding.

Refuse the opaque production fallback for an oracle finding on a judged
Go test file. Use the recorded `go` language and the existing role or
test obligation. The other repair-evidence clauses and normal gate
ordering still apply. Retain IR version 3 and the findings version.
