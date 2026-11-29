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

## D-215 (2026-11-22): v0.13.1 post-publication verdict baseline

The [publication record](https://github.com/taipei49314/checkwash/blob/69bc20b28fd23a3070c3ef8a7115642e7f62ecdc/docs/releases/v0.13.1-publication-verification.md) binds the release to merge `5e2a89ef0d447ae6e08c289f4a3357325b7286e9`. The tag peels to Action commit `62656df812372c085b4d32c7864fcdfaccd0318a`. The public `checkwash.pyz` is 1,079,499 bytes with SHA256 `0a987325c6f738129f5dbdc1e0287cfeab40517342b46df80707cccff8dd2839`.

The [Step 9 proposal](https://github.com/taipei49314/checkwash/blob/64aa06f031a444865be888ba24a06432d878ff2c/proposal/receipt.json) ran on pins commit `69bc20b28fd23a3070c3ef8a7115642e7f62ecdc` on LAPTOP-01AGNPJU, Windows CPython 3.11.9, `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. Its receipt SHA256 is `89209c81f45c9a5434e896985c6958ac1a2f6148bc66051b27b73d84b406ffcb`. The gate ran 159 T1 and 26 T3 cases, with 161 block to block and 24 pass to pass. It reported zero case movements. The sole failure, `acceptance-baseline`, identified the v0.13.0 header in the existing acceptance file. The gate proposed zero accepted entries. The existing 161 baseline-blocked IDs, 26 T3 hashes and 71 canary block-to-pass IDs matched.

The disposition advances the baseline tag, version, peeled commit, public zipapp size and digest, and changes the acceptance header to v0.13.1. The separately reviewed rotation PR requires its own release-stage PR receipt, including a fresh download and full gate, and final maintainer merge confirmation.

## D-218 (2026-11-29): the expected-value pass names the modules it drops as a whole for its own limits

(D-216 and D-217 are not used: drafts of #661 that were never committed held
them, and the first two versions of this change, kept on branches, were
titled D-216.)

The expected-value pass (D-206, D-212) reads a changed test helper's old
and new versions, and each unchanged test that imports it, as modules of its
own, up to `table_oracles.MAX_SOURCE_BYTES` (65,536 bytes) and
`MAX_AST_NODES` (4,096 syntax nodes), and drops a module whose tests, with
the helpers they call, compare more than `MAX_EVENTS` (128) values. On main
`d151293f` it said nothing when it did: an expected value rewritten in
`tests/helpers.py` (`expected = 4` -> `expected = 5`) passed with no finding
when its one unchanged importer was 65,537 bytes, and blocked at 65,536.
Claude found this on main on 2026-11-28, in its triage of a finding that
Gemini 4 Carbon raised against the large-repository mode.

The pass also drops single tests on its own: past 128 compared values
counting the helpers', at a module over those limits that a call reaches, at
a substituted expression over 4,096 nodes, past `MAX_DEPTH` (8) nested calls
or blocks, past the `MAX_STEPS` (2,048) steps its module side's tests share
or the run's `MAX_READS` (48) source reads, at a decorator, or at a form it
does not analyse. It refuses a module whose top level holds a statement it
does not model, and loses one to Python's recursion limit. The review recorded three examples of these residual limits. Their helper
sources measured 3,906, 99 and 568 bytes. The 568-byte example reached
Python's recursion limit with a 250-term expression.

**Decisions.** On 2026-11-29 Claude proposed pausing the large-repository
mode and first making the places where an analysis pass stops without a
note visible, with the conclusions unchanged, and asked 「要選 B（模式先停，
先處理 main 的靜默放行）嗎？」 (choose B: pause the mode, and first deal with
main's silent passes?). Nelson answered 「照建議選 B」 (choose B, as
recommended). A first version set such helpers aside under D-206 and D-212;
its review found that this changed verdicts (false blocks on refactors, exit
2 under `on_engine_error = "block"`) and that its notes mostly named
importers that did not exist. It was withdrawn. Claude then proposed notes
of B6's kind, which change no exit code under any policy, and asked
「新的提示照 B6 的規則（block 政策下也不改結束碼）可以嗎？」 (may the new
notes follow B6's rule, so that even the block policy keeps the exit code?).
Nelson answered 「照 B6」 (as B6). The design is Claude's. Its second
version named the modules dropped for a module limit; the third also
named single tests dropped for a bound, and the fourth, which Claude
proposed and Nelson answered 「照這個方向做」 (go in this direction),
every dropped test of an unchanged importer that calls the helper,
whatever the reason. The fourth version's review found more ways
the pass drops a test without a note (a decorator, a refused top level, the
recursion limit), an import scan that took quadratic time on a run of dots,
and that its notes for a form the pass does not analyse mostly named tests
that pass the helper no expected value. Claude proposed narrowing the change
to the modules the pass drops as a whole for a module limit, with the rest
recorded in THREATMODEL row 193, and asked 「第一個 PR 要縮小範圍，只做最確
定的那一種提示嗎？」 (should the first PR be narrowed to the most certain kind
of note only?). Nelson answered 「縮小範圍」 (narrow the scope).

The independent review of the fifth draft found that an import could
identify more than one candidate file and that an import alone could not
show whether a test passed an expected value. Nelson chose 「保留強保證。利用 snapshot 核對唯一目標，只在能確認時點名。」
(retain the stronger guarantee and name a target only when the snapshot confirms it is unique).

**What the run does.** The comparison keeps its existing module and
per-test limits. In `check`, a note identifies an unchanged test module
dropped for its byte, syntax-node or comparison limit, or a changed helper
whose old or new version exceeds the byte or syntax-node limit. To name
an import it scans the test's top-level statements and checks the
snapshot's inventory of paths. The note describes the import without
inferring a call or an argument. For a helper note, the affected side
must identify that helper uniquely. For an importer note, both sides
must identify the same unique helper path. For example, `from m import n`
can reach either `m` or `m.n`. When both exist the diagnostic omits the
association. It also omits an association when a candidate is beneath an
opaque directory or the inventory is unavailable. Checking uniqueness
does not read additional source files.

For an over-limit old helper the run searches by its module name. It
reads at most 48 candidate tests per helper and 192 distinct candidates
in total, reusing earlier reads. When 64 unchanged Python files mention
the name, more than 48 unchanged tests mention it, or the next group
would exceed the read budget, the notice gives the limit. A failed
search produces its own notice. Helpers beyond the first 16 are grouped
without a search. These notices state what prevented verification. Path
lists show up to four paths and the number omitted.

A D-218 note appears on stderr, in the term report and in SARIF.
Verdicts, exit codes, JSON stdout, IR output and hook answers retain
their existing behavior under every engine-error policy. `hook-json` runs
(with or without `--emit-ir`), session-commit analysis, the PreToolUse
hook, `sweep`, `bench` and `demo` do no work for this note.

**Not covered.** THREATMODEL row 193 records tests the pass drops on
their own, rejected module top levels, recursion limits, and imports the
scan or the snapshot cannot confirm. A changed test file's own tests and
an unchanged helper over the limits called by a changed test are row
192. Making the pass read past its bounds or fail closed is later work.

**Tests.** `tests/test_expected_provenance_module_limits.py`
(80 cases) covers an importer at the byte limit and
over each of the three module limits, and a helper over the byte or node
limit on either side. Tests exercise import spelling and resolution,
multiple helpers, bounded searches and shared reads, the block policy,
term and SARIF rendering, JSON stdout, `hook-json` with and without
`--emit-ir`, and the PreToolUse hook. The fifth draft also tested the scan
on 28 spellings and timed four inputs of about 1 MB.

## D-219 (2026-11-29): report observed analysis limits in ordinary check reports

D-218 identifies whole modules the expected-value pass dropped while
examining unchanged importers of changed helpers. A changed test's own
comparison could also stop early. The report now distinguishes a whole
module the pass dropped on the old or new side from individual tests whose
projection stopped for a measured reason. The individual-test note counts
the affected tests on that side for that reason. An unchanged importer's
relationship to a changed helper still requires a unique target in both
snapshots (SPEC §9).

Other passes can contribute a fixed message when they reach a limit during
ordinary `check` analysis. One message per distinct reason keeps repeated
attempts from filling the report. It describes what the pass did, including
a fallback when one exists. A note supplies no new finding and does not
estimate how many findings the skipped work would have produced.

The existing report context carries these notes to stderr, the terminal
report and SARIF. JSON and IR consumers retain their existing output and
exit behavior, including under the block policy. `--format hook-json` and the hooks
keep their existing payloads. The B6 stderr path now honors the existing
SPEC §9 exception for hook-json, including when it is combined with
`--emit-ir`. THREATMODEL rows 192–193 retain the remaining expected-value
coverage limits.
