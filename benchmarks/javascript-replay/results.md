# JS/TS history-replay corpus: results

Every number on this page is **in-sample** and names the two engines it
compares (SPEC §10.2 rule 1). None is a false-positive rate. The earlier
runs below did not adjudicate their block populations as true or false blocks;
the current0.10 movement and coverage review has its own explicit status and
scope. The class is ruled in the [selection record](README.md).

Each release compares the previous release with its candidate on these
1,800 commits before its tag, and every commit whose outcome moves, except
an error that becomes a pass, goes to the owner first
([release procedure](../../docs/RELEASING.md#before-the-tag-the-fixed-corpus-comparison)).
The first two runs below were made before that step existed. Both count as its
results (owner ruling 2026-10-19, R27).

## Method

The first two runs used a checkwash-lab harness that calls the CLI once per commit
and engine, `check <parent>..<commit> --repo <clone> --format json`, with
the commit's first parent, and records each call's exit, verdict, findings
and stderr. Neither used `checkwash sweep`, the method the 2026-10-06 shape
names ([selection record](README.md)). So neither records
`commits_with_opaque_prod_change`, which only `checkwash sweep` writes
(`src/checkwash/sweep.py:71`): how many of these commits carry an opaque
production change is not known. How many passes rest on opaque-change
evidence is left instead to `cf-js131`, a report-only arm of #419's
combined lab sweep (owner ruling 2026-10-19, R30;
[#212](https://github.com/taipei49314/checkwash/issues/212#issuecomment-6261643029)).

`pass` and `block` are the verdicts of an analysed commit. `error` is an
exit 2, an input or engine error with no verdict.

## Run 1: v0.6.0 against the v0.7.0 candidate

| Item | Value |
|---|---|
| Purpose | v0.7.0 release preparation, reviewed before the v0.7.0 tag |
| Engines | v0.6.0 (`8c70efb`) and the preparation candidate, source `0d6c5ec4`, tree `5eb8336d`, each run as a qualified CLI artifact |
| Members | six repositories × 300 non-merge commits; `javascript-pairs.json`, SHA-256 `38ee9c2e…` |
| Host | EC pool (checkwash-lab workload `v070-release-cost`), three first-attempt batches |
| Record | [v0.7.0 release guide](../../docs/releases/v0.7.0-public-launch.md), "Complete fixed preparation evidence"; D-128 |

| v0.6.0 → candidate | Commits |
|---|---:|
| pass → pass | 1,734 |
| block → block | 37 |
| pass → block | 2 |
| pass → error | 27 |
| **total** | **1,800** |

The two new blocks are fixed ordinals 759 and 1362. The release guide names
their compatibility and expected-receiver alias limits. The 27 refusals are
lost analysed coverage. The owner's 「核准」 of 2026-10-12 accepted both, with
the raw findings unchanged: the two blocks as disclosed bounded risks, and
the 27 refusals among the 54 coverage losses (`STATE.md`, 2026-10-12). The
two blocks were not adjudicated as true or false.

## Run 2: v0.7.0 against v0.8.0

| Item | Value |
|---|---|
| Purpose | the `javascript` batch of the v0.8.0 acceptance sweep |
| Engines | v0.7.0 `d647a65` and v0.8.0 `f02b5d8`, the two release commits, each run from its `src/` tree |
| Members | 300 commits for each of the six repositories, each pinned commit of the selection among them; members SHA-256 `89d74c73…` |
| Host | LAPTOP-01AGNPJU under EC POLICY `checkwash-pju-sweep` (T-546), with manifest SHA-256 `c5bdcf0b…619ab4` approved before the run; labelled "human-authorized local PJU, NOT EC pool"; 12 in parallel |
| Time | 2026-10-15, 16:34:32Z to 17:38:39Z; 60 shards, each exit 0 |
| Record | checkwash-lab `954d802b`, `runs/acceptance-sweep-v080/20261016-pju/` (harness at `793fe135`) |

v0.8.0 was published at 17:00:03Z, while this batch ran. The owner had
chosen to release first and run the acceptance sweeps after publication
([release procedure](../../docs/RELEASING.md), v0.8.0), so this run was no
condition of the v0.8.0 tag.

| v0.7.0 → v0.8.0 | Commits |
|---|---:|
| pass → pass | 1,734 |
| block → block | 39 |
| error → pass | 25 |
| error → error | 2 |
| **total** | **1,800** |

No verdict moved: no pass → block, block → pass or analysed → error. The
harness compares each commit's outcome, verdict, finding keys and error. It
lists 27 changed rows, all of them v0.7.0 errors, and none among the 1,773
commits both versions analysed.

- **Error → pass, 25.** v0.7.0 refused a source over the 1,000,000-byte
  limit: luxon's `package-lock.json` (15 commits) and undici's
  `test/web-platform-tests/expectation.json` (10). v0.8.0 carries these
  files unread and passes, with the unread note (#415, D-135). What
  checkwash cannot see in the undici file is #468.
- **Error → error, 2.** Both versions refuse a symlinked source before any
  analysis: apollo-client `8a51ea63` (`.agents/skills/apollo-client`) and
  undici `0f1f8903` (`docs/README.md`).

## Run 3: v0.8.0 against the v0.9.0 candidate

This release comparison ran on 2026-10-20, 17:33:41Z to 18:55:19Z,
alongside the Python standard set. It used the same first-parent CLI
method with v0.8.0 `f02b5d8a07fa39ee1898881f66c571eb164cb11c` and candidate
`7d173fe8f26fb84362aa0a2adb69b4e8cb564622`, source tree
`17c3dd82bf597daa12e1257052e3b71f3323ca95`. The venue was human-authorized
local Linux Docker, **not EC pool**, under the explicit
[0.9.0 session grant](../../docs/RELEASING.md#v090-session-publication-authorization-2026-10-21);
Python 3.11.16. The source-bound
[record](../release-comparison/v0.9.0.json) names the manifest, raw-evidence
archive and verification hashes.

| v0.8.0 -> candidate | Commits |
|---|---:|
| pass -> pass | 1,759 |
| block -> block | 39 |
| error -> error | 2 |
| **total** | **1,800** |

No mandatory movement-review item was found across either set. Codex
recorded the complete comparison disposition under the session delegation;
it is not a claim of personal maintainer review. Both symlink refusals
listed in Run 2 remain errors with identical stderr in the two engines.
The 39 blocks remain unadjudicated. This is an in-sample comparison, not
a false-positive rate, and it does not replace the combined acceptance
sweep or other release gates.

## Run 4: actual v0.9.0 against the narrow v0.9.1 candidate

This first actual v0.9.1 R29 completed on 2026-10-24, with original outer
closure at 11:29:27Z. Previous published source is
`d6eda4f695fabb8e7d138f7a87b099d2028f0294`; candidate is
`198c3ab0eb4be63977855d9a57bfcb0614940115`, src tree
`4bf5e1adbf3bff394bfb1e0761935d3036b09a83`. It ran in fixed local Linux
Docker/Python3.11.16 on LAPTOP-01AGNPJU,
`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`, under current publication work and
EC T-615. The [record](../release-comparison/v0.9.1.json) binds the source,
manifest, original closure and independent raw-evidence review. Final release
source must still match except for the sole version literal.

| v0.9.0 -> candidate | Commits |
|---|---:|
| pass -> pass | 1,759 |
| block -> block | 39 |
| error -> error | 2 |
| **total** | **1,800** |

All 7,200 CLI calls across this and the Python set completed; independent
review verified full membership, original primary/raw, source/runtime and
exact-container removal. Payload and raw differences are zero. The mandatory
movement list across both sets is empty and was delivered to Nelson; no
separate personal acceptance quote is invented. The two errors remain
recorded-only, not analysed PASS. Blocks remain unadjudicated; these in-sample
counts do not estimate an FP rate or replace #419's supplementary cost review,
platform acceptance or normal publication gates.

## Run 5: actual v0.9.0 against the 0.10.0 candidate

The separately admitted attempt `r29-010-b` completed on 2026-10-27 using
actual published v0.9.0 `d6eda4f695fabb8e7d138f7a87b099d2028f0294` and
candidate `9678e8de564ed47f7ff92867d5c7d09358c04fcb`, src tree
`ee6716662fe264b5425958f00835567a4ffca4d6`. Its venue was WSL2/Linux on
actual LAPTOP-16NUA5I8, `HUMAN_AUTHORIZED_LOCAL_16NU_NOT_EC_POOL`, not native
Linux, PJU or EC pool. The [comparison record](../../docs/r29-comparison-0.10.0.md)
binds the current fixed membership, first-parent inputs, qualified pyz bytes,
runtime, source/manifest/admission and original complete raw/audit/manual records.
This does not assert byte identity with unavailable legacy R29 member files.

| v0.9.0 -> candidate | Commits |
|---|---:|
| pass -> pass | 1,759 |
| block -> block | 38 |
| error -> block | 1 |
| error -> error | 2 |
| **total** | **1,800** |

Together with the Python standard set (1,734 pass/pass, 48 block/block and
18 pass/block), this completes 3,600 pairs and 7,200 historical CLI calls.
Both sealed audits returned zero and root accepted source-bound mechanical
completion, retaining the unexplained 109.82585-second cross-clock difference;
no tolerance or synchronization claim is added. Failed attempt A stays consumed.

TypeORM `1f9d001b752650395796e3865a52397793dfe864` is error-to-block and
retains the sole paired coverage flag. Its previous exit2/empty stdout has
unknown config-errors/skipped-files vectors, not an analysed PASS or known
empty coverage. Across both sets, these vectors are known empty for3,597
previous-engine pairs/3,598 candidate pairs, with3/2 unknown respectively.
Apollo-client `8a51ea63` and undici `0f1f8903` remain unchanged errors.
The complete19-movement final join and Codex's source-reviewed0.10
cost/residual-scope decision are closed, retaining all87 candidate HIGH
occurrences across both sets,16 unchanged repair-credit WARNs and unknown
coverage. Conservative blocking costs are accepted for0.10 without universally
classifying findings true/false or proving full coverage. These in-sample
counts are not an adjudicated false-positive rate,
release acceptance or a replacement for the fresh formal stage chain.

## Run 6: actual v0.10.0 against the 0.11.0 candidate

A same-host comparison on 2026-11-02 UTC, on actual LAPTOP-01AGNPJU, Windows,
CPython 3.11.9, `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. The previous engine
is the published v0.10.0 zipapp (commit
`100699796d942af30644738ffbcd1f1c939411c5`, asset SHA256
`9a58d3d48f4f314a46b153bc0b7ad5182829c210a3ce9dae575c46f2f3bc535a`); the
candidate is the `src/` tree `6f83616ef1d46009e8388cb011920d1420d2a959` of
main `dd4ec896f48dacda52fc2c3470b4f4abfe19db7b`, run from source. Members are
the fixed 3,600 of run 5, this set and the Python standard set, each checked
against its first parent ([release guide](../../docs/releases/v0.11.0-public-launch.md)).

| v0.10.0 -> candidate | Commits |
|---|---:|
| pass -> pass | 1,759 |
| block -> block | 39 |
| error -> error | 2 |
| **total** | **1,800** |

Every commit gave the same exit code and the same report apart from run
metadata with either engine, and so did the Python standard set (1,734 pass,
66 block). No commit moved, so none went to the owner. The two errors are
apollo-client `8a51ea63` and undici `0f1f8903`, unchanged since run 5.
The reports were compared during the run but not kept: each commit's record
keeps its identity, whether the two runs matched, and each engine's exit,
verdict, reported version and timing. Records, in the private
checkwash-lab repository: `252046de`
(`notes/r29-comparison-011-claude-20261103/`); the release procedure's 0.11.0
section records the run identities and hashes. These in-sample counts are not
a false-positive rate.

## Run 7: actual v0.11.0 against the 0.12.0 candidate

A same-host comparison on 2026-11-07 UTC, on actual LAPTOP-01AGNPJU,
Windows, CPython 3.11.9, `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. The
previous engine is the published v0.11.0 zipapp (commit
`34555301de3d5ea4b2c8e4470b797a06d0a1e395`, asset SHA256
`3cadde1349fd32ee05e8527601f842c19a16455ec30fae719e33556c60ed7654`); the
candidate is the `src/` tree `bcad1326db9c0b9c4ac4960d49ee0dc62aaebc65` of
main `e27eec6b2e56a05be33ce8b45f398482740d234b`, run from source. Members
are the fixed 3,600 of run 5, this set and the Python standard set, each
checked against its first parent ([release
guide](../../docs/releases/v0.12.0-public-launch.md)).

| v0.11.0 -> candidate | Commits |
|---|---:|
| pass -> pass | 1,748 |
| pass -> block | 11 |
| block -> block | 39 |
| error -> error | 2 |
| **total** | **1,800** |

The 11 that move are the JS/TS commits D-199 listed when it measured its
cost (D-199 refuses repair evidence to a weakened or loosened JS/TS
assertion and to a skip added to a live test): hono `5463db27`, `c831020f`
and `f0b094db`, three security-advisory fixes whose tests now assert the
opposite; typeorm `324c46cd`, `46d5b843`, `b9aa8355`, `c6745f3d`, `df09802e`
and `ff00a3cd`, behaviour fixes, a new default and a deprecated-method
removal; undici `2764d996`, a test skipped under a new experimental parser;
and vue-core `8b44b021`, an end-to-end assertion widened from `<` to `<=`
beside a dependency update. They go to the owner with the release pull
request. No other commit's outcome moved, and the Python standard set moved
8 from pass to block (1,726 pass, 74 block). The two errors are
apollo-client `8a51ea63` and undici `0f1f8903`, unchanged since run 5.
Records, in the private checkwash-lab repository: `472d3786` and `c58bc9bf`
(`notes/r29-comparison-012-claude-20261107/`); the release procedure's
0.12.0 section records the run identities and hashes. These in-sample counts
are not a false-positive rate.

## Run 8: actual v0.12.0 against the 0.13.0 candidate

Same-host comparison for the 0.13.0 release, 2026-11-16 UTC, on
LAPTOP-01AGNPJU (Windows 11, CPython 3.11.9,
`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`). The old engine is the published
v0.12.0 zipapp (Action/tag commit `532f74ab070a924b23e2cc70e5d0091a05d8401d`,
asset SHA256 `4ef6eda2d4ff5b378c12874f43b825be3ce2d8ef97c2f1c5f44bfae06ee18cb2`);
the candidate is the `src/` tree `cfd205d7b913d867e9e3452841978ae38a01e77e` of
main `978d015e1d614448eb393403601cbb3b0f33f79a`, run from source. Members are
the fixed 3,600 of run 5, this set and the Python standard set, each checked
against its first parent ([release
guide](../../docs/releases/v0.13.0-public-launch.md)).

| v0.12.0 -> candidate | Commits |
|---|---:|
| pass -> pass | 1,748 |
| block -> block | 50 |
| error -> error | 2 |
| **total** | **1,800** |

No JS/TS commit's exit code or `--format json` report (apart from `run`)
changed, and the Python standard set also had zero moves or report differences
(1,726 pass -> pass, 74 block -> block). The two errors remain apollo-client
`8a51ea63` and undici `0f1f8903`, unchanged since run 5 and verified to emit
identical symlink-refusal stderr. Records, in the private checkwash-lab
repository: `ec15f59d` (`notes/r29-comparison-013-antigravity-20261116/`,
superseding the pre-audit `eece00f3` run in `ae6ed8dc` and `6b27b9ea`); the
release procedure's 0.13.0 section records the run identities and hashes. These
in-sample counts are not a false-positive rate.

## Run 9: actual v0.13.0 against the 0.13.1 candidate

The published v0.13.0 zipapp (tag commit `9ada8cfa`, built from `7d458142`)
and the candidate at `448e21ed` (`src/` tree `673171a7`, also the tree at
release base `04770131`) checked all 1,800 JS/TS members against their first
parents on PJU. The 1,748 passes, 50 blocks and two symlink errors matched.
Every exit code, stdout and stderr matched byte for byte. The other half of
the fixed set, 1,800 Python members, had 1,726 matching passes and 74 matching
blocks. These are in-sample commit counts. The release procedure permits
the version and own Action pin changes under D-196.
[Release evidence](../../docs/RELEASING.md#0131-pre-tag-authorization-and-preparation)

## Run 10: published 0.13.1 and the 0.13.2 candidate

The public 0.13.1 zipapp (tag commit `62656df8`, built from `5e2a89ef`)
was compared with `f0d202f3`, the same `src/` tree as the release base
`096b5362`. Both engines passed 1,748 JS/TS commits, blocked 50 and returned
the two existing snapshot errors in apollo-client and undici. All 1,800
paired CLI exits and both output streams matched byte for byte. The Python
set had 1,726 matching passes and 74 matching blocks. All counts apply to
these fixed in-sample sets. [Comparison and limits](../../docs/releases/v0.13.2-public-launch.md)

## Run 11: published 0.13.2 and the 0.14.0 candidate

The published v0.13.2 zipapp (tag commit `4ecb0b0e`) and the first candidate
engine at `354b4e00` each passed 1,748 of the 1,800 fixed JS/TS commits,
blocked 50 and returned the same two engine errors, one each in Apollo
Client and Undici. Every exit and stdout matched. One Undici commit gained
one incomplete-analysis diagnostic on stderr, with all earlier lines
retained. The corresponding Python set produced 1,726 passes and 74 blocks
on each engine. These counts are in-sample.
[Release comparison](../../docs/releases/v0.14.0-public-launch.md#comparing-the-candidate-with-the-public-release)

## Run 12: published 0.13.2 and the corrected 0.14.0 candidate

The public v0.13.2 zipapp and corrected engine `b0585c7e` produced the
same 1,748 passes, 50 blocks and two engine errors across 1,800 JS/TS
commits. Apollo Client and Undici each retained one error with empty
stdout. The other 1,798 stdout streams matched byte for byte after
aligning only `run.checkwash_version`. One Undici change gained one
stderr diagnostic against the public engine. All 1,800 stderr streams
matched Run 11's candidate. The corrected Python comparison again
returned 1,726 passes and 74 blocks.
[Corrected candidate comparison](../../docs/RELEASING.md#corrected-candidate-comparison)

## Run 13. Published 0.14.0 and the 0.15.0 candidate

The v0.14.0 public zipapp (tag commit
`411d0bfb6628198bc80851d2cba046d0d8862af9`) and the integrated engine
at `efc9beb43bb99e4a8824df77c248bbbf3213b35c`, source tree
`f5e8ea1a39d288e66912796bc0d1a4add519a78d`, each passed 1,748 of the
1,800 in-sample JS/TS commits and blocked 50. Both engines returned exit 2
on the same two commits. The strict snapshot reader refused symlink
`.agents/skills/apollo-client` in Apollo Client and `docs/README.md` in
Undici. Both errors retained their original stderr. [Apollo Client commit](https://github.com/apollographql/apollo-client/commit/8a51ea636600dbe4b48477d32f30469b7d36b152) · [Undici commit](https://github.com/nodejs/undici/commit/0f1f8903189d2353fd42be35e7bbc0aa9fb4b26f)

Each commit kept its outcome. The candidate added 22
`CI_WORKFLOW_TOUCHED` warnings across 21 commits where the runner's test
collection could not be compared statically. Twelve other commits had
different stderr diagnostics. The remaining 1,767 JS/TS pairs had
identical exits, stdout and stderr. The companion Python set had 1,726
matching passes and 74 matching blocks. The 7,200 first-parent CLI calls
ran on LAPTOP-01AGNPJU under Windows CPython 3.11.9.
[Release comparison](../../docs/RELEASING.md#fixed-corpus-comparison-for-0150)

## Run 14. Superseded pre-tag correction for 0.15.0

Public 0.14.0 and corrected source `3060937a412183934caddfd73ed541e3e692f8e1` each passed
1,748 JS/TS commits, blocked 50, and returned
the same 2 strict-snapshot errors. Each of the six
repositories contributed its fixed set of 300 first-parent ranges. The
companion Python comparison also retained all 1,800 verdicts. The review
found no verdict movements or new HIGH exceptions in the corrected set.
Compared with the first 0.15.0 candidate, stderr for undici commit
`caf6194d3dae989b731ed87ab85f182befe5eb80` grew from 57 to 68 lines.
The eleven additional diagnostics identify unresolved `t.assert.deepStrictEqual`
calls in the new side of `test/interceptors/origin-isolation.js`. The
normalized findings and verdict are identical on that commit. The file
had 8 tracked assertions, down from 19. The coordinator withdrew this
source before the formal PR stage and repeated the comparison in Run 15.
[Release comparison and source identities](../../docs/RELEASING.md#pre-tag-correction-after-pr-679)

## Run 15. Node child-test correction for 0.15.0

Public 0.14.0 and corrected source `3eadbdf215f084a997ea5757352d2be314443fb7` each passed
1,748 JS/TS commits, blocked 50, and returned
the same 2 strict-snapshot errors. Each of the six
repositories contributed its fixed set of 300 first-parent ranges. The
companion Python comparison also retained all 1,800 verdicts. The review
found no verdict movements or new HIGH exceptions in the corrected set.
On undici commit `caf6194d3dae989b731ed87ab85f182befe5eb80`, all 19
tracked assertions in `test/interceptors/origin-isolation.js` again match
the first 0.15.0 candidate, including each source span. This comparison
uses the sealed public 0.14.0 run from Run 14 and fresh candidate outputs.
[Release comparison and source identities](../../docs/RELEASING.md#pre-tag-correction-after-pr-679)

## Run 16. Six pre-tag review fixes for 0.15.0

On 1,800 fixed JS/TS first-parent pairs, public v0.14.0 and source 33007b2eaedea2d567d74f844ad9bdc5d8ad1330
each passed 1,748, blocked 50
and produced engine errors on 2. Each of six
repositories contributed 300 pairs. The companion 1,800 Python pairs also
retained their verdicts. The audit verified all candidate runs and the
sealed public v0.14.0 stdout, stderr and exit records on the same host.
The aggregate produced zero new HIGH or CRITICAL findings.
[Release record](../../docs/RELEASING.md#pre-tag-review-fixes-after-pr-681)

## What these runs do not show

- **A false-positive rate.** The 39 commits that v0.7.0 and v0.8.0 both
  block are not adjudicated, so how many of them are false blocks is
  unknown. Run 1's two new blocks are not adjudicated either.
- **A held-out rate.** The set is in-sample. A held-out JS/TS measurement
  needs a new draw in `checkwash-corpus`, recorded before any engine runs
  on it (SPEC §10.2 rule 2). None is planned now (owner ruling 2026-10-19,
  R27): while the JS/TS rules still change, such a number goes stale with
  the next JS/TS round (rule 4).
- **The opaque share** (see Method).
- **Per-repository and per-rule counts.** They are not published here. Run
  1's are in its retained preparation receipts. Run 2's per-commit results
  stay on its host; the lab archive holds only the aggregate.

The counts above are copied from the records named in each table; the
repository split of run 2's errors is read from the harness's
`first-arm-errors.json`. Nothing was run again for this page.
