# Releasing

## 0.15.0 pre-tag authorization

On 2026-12-05 (Asia/Taipei), Nelson authorized the seven rounds of
[#671](https://github.com/taipei49314/checkwash/issues/671) and one release
PR for v0.15.0. His instructions establish the review and stopping points:

> 採方案 B，版號 v0.15.0，完成七輪整合與發版前驗收，停在建立 tag 之前。
>
> 授權準備、驗證並合併 v0.15.0 release PR。依當期 RELEASING.md 完成與 v0.14.0 的固定語料比較，將實際改判、新 HIGH 例外或平台缺口交我裁決，等待時繼續其他可做的工作。最後驗證 main 上預定打 tag 的確切提交，完成 source-at-M 檢查，交付 SHA、驗收收據、已知限制與能否發版的結論。到此停止，由我另行下令打 tag 與公開發布。

The previous public release is v0.14.0. Its tag object
`1f37f84bfecc9cd7dfdd27173b5099afc27f10e4` points to Action commit
`411d0bfb6628198bc80851d2cba046d0d8862af9`. Its public zipapp is
1,135,562 bytes with SHA-256
`a25f4bf0aae9907567628e60341f41870f16273eccd2b778a4e60a161e00603c`.
Tag creation and public distribution require a separate instruction.
[Candidate guide and limits](releases/v0.15.0-candidate.md)

### Pre-tag review fixes after PR #681

Nelson authorized six fixes, their regression tests and another pre-tag qualification.

> 把這輪六項都修完，先修兩個 P1，把這次重現的案例補進回歸測試。整合後重跑 v0.15.0 發版前驗收，WSL 3.13 全套要過，停在打 tag 前。

The release base is cbdff61922949b0fc3426e6bcd305ccc728c316f. The fixed-corpus comparison used the published
v0.14.0 zipapp at 411d0bfb6628198bc80851d2cba046d0d8862af9 and frozen source 33007b2eaedea2d567d74f844ad9bdc5d8ad1330, with src tree 0a7921af55b37ceed2cdc71a6425862d950cc383.
It ran on Windows CPython 3.11.9 on the authorized PJU host. All 3,600
candidate ranges ran again. The audit verified the public run's original
10,800 records and the candidate's 10,800 records against the same range
manifest f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2. All outcomes matched. The two
engines completed the three targeted uvloop diagnostics with zero findings.
The delegated D-176 acceptance covers this source and the D-196 own-pin
edit. The remaining 6,554 historical entries are unmeasured.

The fixed-corpus archive has SHA-256 2c4470519fc98be2b8d803cdc1291d0cd3dfa7ac2c11f1e9a628f3f302bb2f95.
Its audit summary has SHA-256 60659e51eb8e8a930fab1a24b02d81b0ee695cf1eac867f22f7154a0fcb015a9. The comparison
found zero new HIGH or CRITICAL findings and zero verdict movements.
Full qualification on WSL Python 3.13 is required. The Windows/WSL six-leg
batch runs on the final PR head. The subsequent hosted source-at-M checkpoint
checks six Ubuntu/macOS environments, the Action at A and matching corpus
bytes. Nelson reserved tagging and publication for a separate instruction.
[Candidate results](releases/v0.15.0-candidate.md#review-fixes-after-pr-681) · [Release PR #682](https://github.com/taipei49314/checkwash/pull/682)

### Pre-tag correction after PR #679

Nelson requested a correction of the integrated candidate and another pre-tag
qualification after the code review found issues in the JS/TS and Go frontends.

> 把剩下五項和 skip/todo 的誤報也修完，連同 P1 一起整合，重跑 v0.15.0 發版前驗收。停在打 tag 前。

[Correction PR #681](https://github.com/taipei49314/checkwash/pull/681)
starts at the previous release merge `6933b46af95179d9e25c7af1cc6f347a71655cec`.
Its first commit restores the public Action pin. The reviewed collector for
this correction is `50f137fa172e0fe2db2d69f97a73f74575017905` on
`review/collector-d-0150-20261205`. The fixed comparison uses engineering
commit `3eadbdf215f084a997ea5757352d2be314443fb7`, with `src/` tree
`b3bb59a4695444393a32fc0d09426ad7dc49abb0`.

The final source ran all 3,600 pairs on the same Windows CPython
3.11.9 host as the superseded source and the public 0.14.0 zipapp. Its
comparison reuses the public run's verified 10,800 original stdout, stderr
and exit records from the same manifest `f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`.
The audit checked 21,600 original streams and exit records from 7,200 CLI
calls. All 3,600 outcomes matched. The owner movement list was empty and
the comparison found zero new HIGH or CRITICAL findings. The audit summary
has SHA-256 `ec31be985e2fd271f907454b122cd53e890089a7b885d883995ba71972d91925` and the evidence archive
has SHA-256 `04862ebd5d1117e8bb082df2a65faca33c92a31d77933c6cb56ac8be9c19a9fc`.

The three additional uvloop first-parent pairs passed on both engines with
zero findings. The Python failure-relay recognizer and the reviewed Python
gate condition match the first 0.15.0 candidate. After the fresh replay
and source comparison, the Codex release coordinator accepts the delegated
D-176 remaining-history risk on this corrected source and the own-pin edit
allowed by D-196. Outcomes on the 6,554 unmeasured historical entries
remain unknown. [Results by language](releases/v0.15.0-candidate.md#correction-from-pr-681)

### Initial candidate from PR #679

The release base is the [merge of #678](https://github.com/taipei49314/checkwash/commit/50f137fa172e0fe2db2d69f97a73f74575017905).
The release bridge runs the reviewed collector at `50f137fa172e0fe2db2d69f97a73f74575017905`
from `review/collector-d-0150-20261205`. [Seven-round integration](https://github.com/taipei49314/checkwash/issues/671)

All 260 files in the release base's `src/` match the fixed-corpus
candidate, including their Git modes and blob IDs. Both identify source tree
`f5e8ea1a39d288e66912796bc0d1a4add519a78d`.

### Fixed-corpus comparison for 0.15.0

The public v0.14.0 zipapp and the integrated candidate at
`efc9beb43bb99e4a8824df77c248bbbf3213b35c` each checked all 3,600 fixed
commits against their first parents. The candidate's 260 source files
matched Git tree `f5e8ea1a39d288e66912796bc0d1a4add519a78d` before and
after the run. D-196 permits the release source to differ from this tree
only in the version string and the release's own Action pin.

On 2026-12-05 (Asia/Taipei), Windows CPython 3.11.9 on LAPTOP-01AGNPJU
completed 7,200 CLI calls with `check --format json`. Both engines passed
1,726 Python commits and blocked 74. Both passed 1,748 JS/TS commits,
blocked 50 and returned the same two strict-snapshot symlink errors.
All 3,600 exits matched and every analysed commit kept its verdict. The
list of movements for owner review is empty. The candidate added 22
`CI_WORKFLOW_TOUCHED` warnings across 21 JS/TS reports. Twelve other
JS/TS commits differed only in their stderr analysis notes. Every Python
pair had identical stdout and stderr. These counts cover the fixed
in-sample histories. [Results by language](releases/v0.15.0-candidate.md#fixed-corpus-comparison) · [JS/TS replay record](../benchmarks/javascript-replay/results.md#run-13-published-0140-and-the-0150-candidate)

The 3,600-member manifest has SHA-256
`f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`.
The raw audit verified 21,600 stdout, stderr and exit records, with SHA-256
`8ab0fc39960034b28588c303285c756e85b9000db331a38185f08ea50398df43`
for its summary. The retained evidence archive
`checkwash-v0.15.0-fixed-corpus-evidence.zip` has SHA-256
`82b06f9d20905a0f34a70dcf7c9d812367682b0c7c219b40e78255215f68fb73`.

### D-176 remaining-history review for 0.15.0

In a separate first-parent replay, both engines passed uvloop commits
`7b202ccf`, `2081db89` and `9cba7493` with zero findings. For each
commit, stdout, stderr and exit matched byte for byte. The three-pair
receipt has SHA-256
`3d2abbc451bc005fe06eb01bcfad199a8be2784f3720c4eb59a9c538dd90955e`
and is included in the evidence archive. The candidate's Python
failure-relay recognizer matches the published blob. The gate adds
opaque-credit refusal for judged Go tests and retains the Python
`BROAD_EXCEPT_ADDED` condition.

A legitimate Python failure relay outside the recognizer's scope can
still block beside an opaque production edit. After independent review,
the **Codex release coordinator** accepts the unmeasured D-176 risk for
v0.15.0 on source tree `f5e8ea1a39d288e66912796bc0d1a4add519a78d`
and the version and own-pin edits allowed by D-196. This decision draws on
the three uvloop pairs and the 3,600 fixed commits above. The earlier R4
census left 6,554 comparisons incomplete, including one partial result.
Their outcomes remain unknown. Nelson retains the decision on actual
verdict movements, new HIGH exceptions and platform gaps.
[Historical census](d176-cost-disposition-0.10.0.md) · [Delegation](#takeover-execution-and-current-cost-decision)

## 0.14.0 publication and pin promotion

The published CLI and advertised Action are version 0.14.0. Tag object `1f37f84bfecc9cd7dfdd27173b5099afc27f10e4` peels to A `411d0bfb6628198bc80851d2cba046d0d8862af9` and identifies release merge M `f30ed3e26a15c7b31bd70a5b495f4c4e4bb87c25`. [Publication evidence and platform scope](releases/v0.14.0-publication-verification.md) · [Installation guide](install.md)

## 0.14.0 release authorization and scope

On 2026-11-29 (Asia/Taipei), Nelson authorized this release with
“那不用了 這邊夠用 給你跑剩下的 發0.14.0”. Preparation starts from
`354b4e0070aa2cd63042f36dc207f683bc0cbe09`, the merge of #665.
The advertised public baseline at authorization was v0.13.2, Action commit
`4ecb0b0efa2febe7dcacae7f4114e98877205128`.

### First candidate

Before release PR #667, #666 rotated the previous-release verdict baseline
to the public v0.13.2 zipapp. The release PR base and reviewed collector are
`c388bab8f6127ffb58f4424e3c4a2af8187cab10`. Its `src/` tree matches
the fixed-corpus candidate exactly. The collector branch for this release
is `review/collector-d-0140-20261129`. [Baseline rotation](https://github.com/taipei49314/checkwash/pull/666)

The first fixed-corpus comparison used the published v0.13.2 zipapp and
the engine at the release base under D-196. Nelson reviews any movements covered
by the pre-tag rule. Release qualification follows the exact PR head,
merge, tag, published event and public installations. Platform coverage and any
acceptance of gaps are recorded against the evidence for this version.
The protected PyPI deployment is subject to its maintainer review.
[Candidate guide](releases/v0.14.0-public-launch.md) · [Known limits](KNOWN-ISSUES-v0.14.0.md)

On LAPTOP-01AGNPJU, Windows CPython 3.11.9 ran 7,200 real CLI calls
against the fixed 3,600 first-parent pairs. The public v0.13.2 zipapp
SHA-256 was `2f03089043d55565417d13bfc070bc97909c446b413abfefe2f28d0afbb1aa6e`.
The candidate source tree was `0a1b19fd54cc8a4b7285287b2216ec326ca35618`.
The two engines returned identical exits and stdout throughout. 197 pairs
gained 815 incomplete-analysis diagnostic lines on stderr. The owner
movement list is empty. Under the pre-1.0 delegation the release
coordinator accepted the scoped D-176 remaining-history risk after
reviewing the three targeted uvloop pairs and this comparison.

The input manifest SHA-256 was `f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`.
The raw audit covered 21,600 saved streams and exit records. Its SHA-256
was `104616cd3f901bafb93363678fa580ca532296c6c3fc7089e22019e2b6b036bb`
and the retained evidence zip SHA-256 was
`07e8d1203ab0ba03a2aef269c14e428d4920aeb7c9bd65b06836f1fd06b1844a`.
[Comparison by language](releases/v0.14.0-public-launch.md#comparing-the-candidate-with-the-public-release) · [D-176 disposition](d176-cost-disposition-0.14.0.md)

### macOS cleanup correction

Release PR #667 merged as `904da1af154186577739bb983e1abb6f73531c6e`
with release head `ee89f7b44c22a14971ab0fc962557a6856325346` and Action
commit `e1e851e423dffd4a7bac50ad3e7cc6943ee781b4`. The pre-tag source
checkpoint stopped this candidate. It recorded macOS 26.7.2 on arm64 and
24,205 cases on each of the six hosted environments. The three Ubuntu
suites passed. On macOS, Python 3.11.9, 3.12.10 and 3.13.17 recorded
three, two and three failures respectively. Two cases on each interpreter
lost the original diagnostic when a process-group signal returned
`EPERM` during cleanup. The real worker and Git descendant case also
failed on 3.11.9 and 3.13.17. The six fixture outputs matched, and each
source qualification passed all 283 cases.
[PR #667](https://github.com/taipei49314/checkwash/pull/667) · [Hosted source run 46276917716, attempt 1](https://github.com/taipei49314/checkwash/actions/runs/46276917716/attempts/1)

The retained file
`checkwash-v0.14.0-source-at-M-46276917716-attempt-1-failed-evidence.zip`
contains the official run and job records, annotations, logs and all eight
original GitHub artifact archives. Its SHA-256 is
`bc36fb95119aea5ab15b6be7abf8ff96806dfad2d8964f3c49c15983effceab2`.
The independent failed readback has SHA-256
`c5063704cd642f6d80ac9298ff60d0db633eadaf3601c0d37116e58875eaaa3d`.

Nelson authorized the local correction and requalification with
“核准本機修正與重驗” under the 0.14.0 release authorization quoted above.
During a large-repository check on macOS, the supervisor treats `EPERM`
from a group probe or termination signal as inconclusive. It continues
to poll the worker and checks for the group's disappearance. The existing
cleanup window requires escalation to forceful termination by five
seconds and ends after fifteen seconds. If confirmation fails, the supervisor
reports the cleanup failure and residual scratch location and withholds
the staged result.
[Cleanup contract](../SPEC.md) · [Candidate guide](releases/v0.14.0-public-launch.md)

On Windows and WSL Linux the corrected source at `b0585c7e` passed all
114 large-range tests on each system. A separate WSL experiment ran the
three original cases with real workers and Git processes on both source
revisions. All six control runs passed. When each case received one
injected `EPERM` during group exit, all three failed on the original
revision and passed on the correction. The new revision waited for a
subsequent native probe, removed its temporary directory and preserved both
file diagnostics. Its native macOS checkpoint follows the corrected merge.
The 12-run archive SHA-256 is
`40d73f9028756d49f40aa9c4dab385ec616550a324a07b26ef98f34144646bcf`.
[Apple's process-group signal implementation](https://github.com/apple-oss-distributions/xnu/blob/ac9718fb1af618d5ce8678d0dc6e8a58f252216f/bsd/kern/kern_sig.c#L1696-L1722)

### Corrected candidate comparison

The corrected release branch starts from the first release merge
`904da1af`. Commit `ea0f78ec` restored the public v0.13.2 Action pin
before the process-group fix. The trusted collector remains at
`c388bab8` on `review/collector-d-0140-20261129`.

The comparison sealed on 2026-11-30 (Asia/Taipei) used the published
v0.13.2 zipapp and
`b0585c7e2add6354ea9d80cf17c76a8c04416d21`, source tree
`8cb20702d29f348a87063d09cf968fb3041c6371`. Windows CPython 3.11.9 on
LAPTOP-01AGNPJU made 7,200 CLI calls on the same 3,600 first-parent pairs.
All 3,600 exit codes matched. The two existing error cases produced empty
stdout on both engines. For each of the other 3,598, changing only
`run.checkwash_version` from `0.13.2` to `0.14.0` made all stdout bytes
identical. Against the public zipapp, 3,403 stderr streams matched and
197 gained 815 diagnostic lines, with every prior line retained. Against
the first candidate, all 3,600 stderr streams matched. The repeated
public runs reproduced all original exits and output bytes. The owner
movement list was empty.
[Results by language](releases/v0.14.0-public-launch.md#comparing-the-candidate-with-the-public-release)

| Corrected-candidate evidence | SHA-256 |
|---|---|
| Frozen input manifest, `members.json` | `f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2` |
| Audit of the 21,600 raw records, `audit.json` | `d079b21d8f5e915d54723dc4568e686f8f7a80bf5bd37923f802eafb65debf7d` |
| Retained raw evidence ZIP, 8,324,166 bytes | `632719967348e539c447d8b46ba68229e2d21dc0d1276930a66631cb392d0e13` |
| Separate version-field comparison, `fixed-version-summary.json` | `61019daab86a15cbae446234d8ca1797313f732a6438523bcd09f5dd45168e52` |
| Both rounds, targeted uvloop runs and comparisons, `checkwash-v0.14.0-repaired-comparison-complete.zip` | `33bd739f04c8f949f09dd600f27abfab685cddb90dd478ccfe9b9addef8dc3c7` |

The three targeted uvloop changes passed on the public zipapp and the
corrected candidate. After reviewing both comparisons and confirming the
gating and failure-relay code matches v0.13.2, the release coordinator
accepted the remaining unmeasured D-176 risk for this source under the
pre-1.0 delegation. The remaining 6,554 history entries are unmeasured.
[Corrected candidate disposition and replay receipt](d176-cost-disposition-0.14.0.md#corrected-candidate)

## 0.13.2 publication and pin promotion

Release PR #657 merged as `5349b2a3ab10c1b40e355225f272e752c323859d`.
The annotated v0.13.2 tag (`2d7888466ace763edaa1760c6bd5bbb80b947c23`) peels to the Action commit
`4ecb0b0efa2febe7dcacae7f4114e98877205128`. The recorded public-visitor
verification ran after approval of the PyPI deployment and read back the
released files. The reviewed installation pins now name that release.
[Publication evidence and platform scope](releases/v0.13.2-publication-verification.md) · [Installation guide](install.md)

## 0.13.2 release preparation

On 2026-11-23 (Asia/Taipei), following the merge of #656, Nelson asked
「可以開跑全腿 然後整理一下推薦 並發布了?」 about the planned 0.13.2
release. Codex treats this as the instruction to prepare 0.13.2, run the
platform checks and proceed through the publication gates. The release PR
merge, acceptance of formal platform gaps, and protected PyPI deployment
each retain their named review. The public guide continues to recommend
0.13.1 through verification of the new public artifacts.

The release starts from `096b5362a838929ea33c625bba15f9d3bd5faa52`.
The reviewed collector ref `review/collector-d-0132-20261123` points to
that commit for all five stages.
At PR head R, run the supplementary Windows/WSL Python 3.11–3.13 suite
and compare all six corpus outputs. At the release merge M, the hosted
macOS and Linux source checkpoint compares its six outputs with that
digest. After the GitHub assets exist, the hosted published-artifacts
checkpoint verifies the downloaded wheel, sdist and zipapp before PyPI
review. The five formal PJU receipts will each cover Windows CPython 3.11.9.
Any release-specific acceptance of the eight missing formal cells and
the missing single-run nine-way comparison must identify the actual evidence.

**Fixed corpus.** Public 0.13.1 zipapp SHA256
`0a987325c6f738129f5dbdc1e0287cfeab40517342b46df80707cccff8dd2839`
was compared with `f0d202f31034d874391d998beb651a9dbd04508b` on
LAPTOP-01AGNPJU, Windows CPython 3.11.9,
`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. That candidate and the release
base have the same `src/` tree, `a586058d56c399d5709a215b98c40b15d9507a30`.
The 3,600-member manifest SHA256 was
`f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`.
All paired stdout, stderr and exit codes matched. The owner movement list
is empty. Codex accepted the scoped results before preparation. D-196 permits
only the version string and own Action pin to differ in the final source.
The retained raw evidence archive SHA256 is
`2bb18ffc5b2b21ffdd6dc7ff03c307b8fee46748f0e3616fc974d2e995a5d977`.
[Candidate guide](releases/v0.13.2-public-launch.md) ·
[JS/TS comparison](../benchmarks/javascript-replay/results.md) ·
[D-176 review](d176-cost-disposition-0.13.2.md)

## 0.13.1 checked publication and pin promotion (2026-11-22)

Release PR #641 merged as `5e2a89ef0d447ae6e08c289f4a3357325b7286e9`.
Nelson authorized the annotated tag, stopped at the tag check, then
gave the version-specific publication and receipt-scope decision:

> 好，僅 0.13.1 這版接受上述收據範圍。用現有 tag 發 GitHub Release，公開檔案都驗過、PyPI 等我核准時再叫我。#638 先留著。

The exact scope recorded before publication reads:

> The formal PJU collection runs on Windows / CPython 3.11. The eight other formal receipt cells (Windows 3.12 and 3.13, Linux and macOS 3.11, 3.12 and 3.13) and the single-run nine-leg byte comparison are recorded as unexecuted in this release's receipt. The supplementary Windows/WSL batch on R and the hosted macOS/Linux source-at-M batch each ran six legs. All twelve fixture corpus outputs matched. This acceptance applies only to 0.13.1.

GitHub Actions checked the released files on macOS and Linux before
`taipei49314` approved the PyPI environment deployment for run
`44990331858`. Public-visitor verification run `45003828472` published
check `137151828252` on M after the GitHub and PyPI visitor installs passed.
The Step 8 follow-up records the release and aligns the
advertised CLI, zipapp and Action with tag `v0.13.1`, which peels to
`62656df812372c085b4d32c7864fcdfaccd0318a`. Step 9 requires separate
review of the actual verdict-gate rotation proposal.
[Original authorization and receipt scope](https://github.com/taipei49314/checkwash/blob/441a507052c9b4f1f2eafe486d30297807b2973c/docs/RELEASING.md#0131-github-release-and-release-event-authorization-2026-11-22) ·
[Publication record](releases/v0.13.1-publication-verification.md) ·
[PyPI deployment](https://github.com/taipei49314/checkwash/actions/runs/44990331858/job/137111206852)

## 0.13.1 pre-tag authorization and preparation

On 2026-11-22 (Asia/Taipei), Nelson requested 「幫我做到發版前」 and selected
「核可 0.13.1，做到打 tag 前」 in response to Codex's question about preparing
0.13.1 from merged #640, merging the verified release PR and completing the
main verification before creating the tag. The question and option were
written by Codex. This one-time authorization covers those pre-tag operations.
Creating the tag and publishing the release require a later decision.

The release base is `0477013159face076a2c6a887f9d5b235c76d5e5`, the merge of
#640. Its tree matches verified PR head `b5219abb`. The release bridge uses
reviewed collector ref `review/collector-d-0131-20261122` at that base for
both stages. PR and main each require a fresh PJU release-stage receipt.
The release head also runs the six-leg Windows/WSL Python 3.11–3.13 suite
and corpus comparison. The hosted source-at-M checkpoint follows the merge.
Public CLI and Action installation references continue to name v0.13.0.
The [candidate guide](releases/v0.13.1-public-launch.md) and
[known issues](KNOWN-ISSUES-v0.13.1.md) describe the bounded #635 change.

**R29 comparison.** The published 0.13.0 zipapp (SHA256
`326e2a0c1e5e983869893a4c11c4f0ddba5e75e7c23a8984a3357042a87fbeff`)
was compared with `448e21ed918c038f5fb56d4771ef1c4a7c742cff` on PJU, Windows
CPython 3.11.9, `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. That commit and the
release base share the same `src/` tree,
`673171a70fbd531f8521352cb786107f4e156078`. D-196 allows only the version
string at A and the own Action pin line at R to differ. On the fixed 3,600
members (manifest SHA256 `f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`),
all paired exit codes, stdout and stderr matched byte for byte. Python had
1,726 matching passes and 74 matching blocks. JS/TS had 1,748 matching passes,
50 matching blocks and two matching strict-snapshot symlink errors
(apollo-client `8a51ea63`, undici `0f1f8903`). The owner movement list is
empty. Codex reported these in-sample results before the release-preparation
instruction. The raw comparison archive SHA256 is
`3306799bbc6a5d1634a99d9b05e5ef7036d23a1f9140e76aa9c137cf7de816b4`.
The separately selected #635 reproducer moved from pass to block.
[JS/TS history](../benchmarks/javascript-replay/results.md)

**D-176.** Both the published zipapp and the frozen release base passed all
three separately replayed uvloop inputs, with identical stdout/stderr and empty
findings in all six calls. The targeted report SHA256 is
`13a49f5c2901dfb97f9a0da439da775dacd6deab8d0bf9ba99b2761756cdf2f8`.
The limited applicability and Codex's version-specific decision are recorded
in the [0.13.1 risk disposition](d176-cost-disposition-0.13.1.md).

## Pre-1.0 repair continuation instruction (2026-10-27)

Nelson instructed the current repair goal:

> 我覺得可以一次做完吧 可以推版號 但到1.0版前要停下問我

This continuation authorizes completing the remaining core repairs and their
necessary protected contracts and advancing pre-1.0 versions without repeated
version-bump questions. The present integration targets 0.10.0, including the
IR3 policy provenance contract; it is no longer a 0.9.x UX-only patch. Before
advancing to 1.0, stop and obtain Nelson's decision. This is an agent-written
scope interpretation of the exact quote, not additional words attributed to him.

Normal independent review, final-source checks, qualification and publication
gates remain. Version metadata is not evidence of a published release. The
existing unpublished v0.9.1 tag, failed tag-validation receipts and consumed
history attempts remain unchanged; this instruction does not resume them or
admit a new historical/model/paid batch. Actual missing capabilities and
unexecuted gates must remain visible. PyPI environment review follows the
version-specific delegation below; its required reviewer protection remains.
Public CLI/Action/advertised pins stay at the verified
v0.9.0 until a new release's actual public bytes have been verified.

### Takeover execution and current cost decision

Nelson subsequently instructed this takeover:

> 照著繼續做 完整spec在裡面 一樣我只卡1.0發佈前 其餘你可以自主推

Codex applies that delegation to the present 0.10.0 work, including concrete
source-bound execution and risk decisions after independent review. Exact
technical source hashes, job bounds and case judgments are Codex decisions;
the short quote does not claim Nelson typed them or personally reviewed each
case. The stop before 1.0 and the normal publication requirements remain.

For this 0.10.0 continuation, Codex applies the Chinese instruction above
(paraphrased in English: stop before 1.0 publication and otherwise advance
autonomously) as delegating the concrete pre-1.0 publication operations,
including ordinary deployment review through the
authenticated eligible maintainer account after all required evidence and
asset checks pass. This version-specific interpretation supersedes the
general procedure's older agent-session prohibition for that review only.
It does not assert that Nelson personally reviewed the source hash, platform
cells or deployment. Approval comments and publication records must identify
Codex as the delegate and retain the actual account, environment, run, source,
request and result identities. Require the live pending deployment to report
that the authenticated account may approve; retain required reviewers and
all other protection settings. An eligibility or permission refusal does not
authorize a bypass or a protection change. This paragraph is a scope decision,
not a completed deployment approval or a passing receipt.

The new targeted D176 diagnostic completed six actual CLI calls on the three
previously reported uvloop inputs, on actual16NU/Windows/Python3.11.9. Its
independent source/raw review and separate Codex risk decision are recorded in
[the current 0.10 disposition](d176-cost-disposition-0.10.0.md), with the precise
engine tree and evidence hashes. Three legitimate regression-test additions
retain four actual HIGH/BLOCK findings. The decision accepts those known costs
and explicitly unmeasured remaining-history risk for0.10 only. The old R4's
881 comparisons, three parse-gap members/seven omitted-file occurrences,
two identical exit2/not-analysed members, one partial and6,553 unattempted
members keep their historical meanings. This is not history PASS or a resumed
old grant. #419 remains open.

The separately admitted mandatory R29 attempt B completed 3,600 paired
members, 7,200 historical CLI calls and all 11,203 native Capture records.
The exact sealed generic and strict audits returned zero, and root accepted
mechanical completion with known cleanup only. Python has 1,734 pass/pass,
48 block/block and 18 pass/block; JS/TS has 1,759 pass/pass, 38 block/block,
one error/block and two unchanged error/error. All counts are in-sample.
The [comparison record](r29-comparison-0.10.0.md) retains original sources,
manifest/admission, raw/audit/manual hashes, omitted/unknown coverage and the
unexplained 109.82585-second guest-monotonic versus Windows-wall interval
difference. No clock equality, tolerance or grace period is introduced.
Attempt A remains consumed and failed before corpus/history.

The final join of all19 required movements and Codex's source-reviewed
current0.10 cost/residual-scope decision are closed. All87 candidate HIGH
occurrences,16 unchanged repair-credit WARNs and unknown coverage remain.
The decision accepts the disclosed conservative blocking costs for0.10,
without a universal true/false adjudication or full-coverage claim; it closes
this exact engine's R29 comparison/movement requirement, not the later formal
release gates. R29 uses actual public v0.9.0 against the frozen9678 candidate,
src tree `ee6716662fe264b5425958f00835567a4ffca4d6`. A docs-only final freeze
with that exact src tree can retain this engine applicability, while still
requiring its own whole-head stage evidence. D-186 leaves the genuine v0.9.0
pins and existing tags intact. The [candidate guide](releases/v0.10.0-public-launch.md)
keeps formal final PR/main/tag/release-event/public-visitor gates pending.
No current tag, Release, PyPI approval, public-byte verification or 1.0 readiness
is claimed here; 1.0 remains NOT_MET and requires Nelson's decision.

### Claude takeover and review-found fixes (2026-10-27)

Nelson then handed the repository to a Claude Code session on
LAPTOP-01AGNPJU:

> Checkwash 一樣給你
>
> 交接 規劃 都寫在上面了

Agent interpretation: 「一樣」 ("the same") passes the delegation recorded above,
unchanged, to this Claude session. Claude completes 0.10.0, including normal
merge and the publication operations, and stops before 1.0 for Nelson's
decision. The plan he refers to is Codex's closeout handoff, checkwash-lab
`0582683c`, `notes/release-010-closeout-20261027/HANDOFF.md`. This paragraph
attributes no further words to Nelson. Where the paragraphs above name Codex
as the delegate for the remaining 0.10.0 operations (final stage evidence,
merge, tag, release records and the ordinary `pypi` deployment review),
Claude performs them, and approval comments and publication records identify
Claude (Claude Code on LAPTOP-01AGNPJU) as the delegate. Codex's completed
decisions, D-176 to D-187 and the R29 cost decision, keep Codex's attribution;
Claude does not re-make them.

Codex's F1/F2 collections and runtimes ran on LAPTOP-16NUA5I8. A release chain
keeps one execution route from stage to stage, so the final PR, main, tag,
release-event and public-visitor evidence is collected afresh on
LAPTOP-01AGNPJU, recorded as `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. The
16NU F1/F2 packets remain failed historical records. A non-formal check on
PJU ran the protected timing budgets with wide margins and no CPU-affinity
condition; the 16NU P-core launcher is not used.

Before collection, an independent review of candidate `ad1ebff7` (six Claude
area reviewers, each finding checked by two further verifiers, plus Grok
read-only reviews verified by Claude) reproduced three defects. They are
fixed in this candidate, each with regression tests that fail on `ad1ebff7`:

1. Worktree and Stop runs listed the whole working tree for paired pytest
   config evidence, including ignored dependency trees and Windows junctions.
   A junction cycle, or an ignored tree over the 200,000-path limit, turned
   every worktree or Stop check into an engine error, including clean,
   docs-only and JS/TS-only ones; v0.9.0 analysed them. Linked-config deltas
   now come from BASE's tree and the captured diff, and the full inventory is
   listed only when a consumer needs it. A BASE config link checked out as a
   regular placeholder file (`core.symlinks=false`) is refused like a worktree
   link instead of being compared as text.
2. D-177: an empty file renamed into `.checkwash/config.toml` or
   `.checkwash/allow.toml` (Git pairs empty blobs as renames by default)
   skipped the effective-BASE comparison, so a relaxation was graded as a
   warning. It is now compared like a plain creation.
3. D-179: oracle-context proofs split source lines with `str.splitlines()`,
   which also breaks at form feeds and Unicode line separators. One such
   character shifted later spans onto another function's proof and could
   credit a weakened test as relocated. Lines now break where `ast` counts
   them.

The test session also removes the `src/**/__pycache__` directories it
creates. The local hook's install probe runs `python -I` bound to the package
under test, and `-I` ignores `PYTHONDONTWRITEBYTECODE`; those ignored caches
are what failed the v0.9.1 tag-stage source check. This changes `tests/`
only, not the hook.

The remaining review findings are disclosed in
[KNOWN-ISSUES-v0.10.0](KNOWN-ISSUES-v0.10.0.md).

The engine `src/` tree changes from `ee6716662fe264b5425958f00835567a4ffca4d6`
to `c02d0c99a6b39a0a3a9f65dfadd28c4395d08310`. The fixed-corpus rule requires the comparison to run
again after a `src/` change. Claude re-ran it as a same-host differential on
LAPTOP-01AGNPJU: each of the 3,600 R29 members was checked with the closed
`ee6716…` candidate tree and with the fixed tree, comparing exit codes and
whole reports except run metadata. The compared new tree was `b66f10123deb3cb72421f0445daf17dc1c03f154`;
all 3,600 members gave identical exit codes and identical reports apart from
run metadata (3,493 exit 0, 105 exit 1 and 2 exit 2 with each tree, no
timeouts). The `ee6716…` verdict counts equal the closed attempt B candidate
counts: Python 1,734 pass and 66 block; JS/TS 1,759 pass, 39 block and 2
engine errors. The final tree adds only the CRLF correction `8839f189`, which
changes the line table for Python text that still holds a carriage return
after CRLF normalization; a scan of every changed Python file of all 3,600
members found none. No outcome moves, so attempt B's movement list, its
review and Codex's current cost decision carry over unchanged, and no new
movement goes to the owner list. Raw rows, scripts and the scan are in
checkwash-lab `bf13bf1a` (`notes/r29-differential-010-claude-20261027/`,
rows SHA256 `9b04bd886cec8a63cd5fc1a02339593e58110611040f078330c9b91a8582baf9`).
This differential is in-sample between two candidate trees; it is not native
Linux, a false-positive rate or a new adjudication.

## v0.13.0 release authorization and preparation (2026-11-15–16)

0.13.0 is being released under Nelson's verbatim instructions below, together
with the pre-1.0 delegation recorded at the top of this file (Nelson's
「我覺得可以一次做完吧 可以推版號 但到1.0版前要停下問我」 and 「照著繼續做 完整spec在裡面 一樣我只卡1.0發佈前
其餘你可以自主推」):

1. Session `5472d923-3651-42a1-9267-6490cb024f59` at `2026-11-15T14:24:06Z`
   (`2026-11-15T22:24:06+08:00`):
   > 開一個session 對整體做一次檢查 沒問題後就發
2. Session `c8f1073f-a39c-4c95-a65f-90c9037eff91` at `2026-11-15T15:15:53Z`
   (`2026-11-15T23:15:53+08:00`):
   > 我這邊也會做審查 等等交給你討論
3. Session `c8f1073f-a39c-4c95-a65f-90c9037eff91` at `2026-11-15T17:34:59Z`
   (`2026-11-16T01:34:59+08:00`), after discussing the eight-agent external
   read-only pre-release audit (`Q1`–`Q6`):
   > 可以 照你的建議走 開個新session? 需要用到goal 或其他技能嗎
   followed by the `/goal` handover prompt in session
   `3da7dc8a-5957-4ba3-bde0-bba9c03b8042` (`2026-11-15T17:37:45Z`).
4. Session `3da7dc8a-5957-4ba3-bde0-bba9c03b8042` at `2026-11-16T11:45:56Z`
   (`2026-11-16T19:45:56+08:00`), after reviewing the verbatim L1 `git diff`
   package for `D-212`, `.greenwash/allow.toml` and `D-213`:
   > 核可並合併

Its scope (`D-202` to `D-213`, plus #595, #596, #598, #600, #601, #607, #609,
#610, #612, #613, #614, #615, #616, #617, #618, #619, #620 and #621, with `0.14`
tracking issue #622) was reviewed item by item, and `DECISIONS.md` quotes
Nelson's words where protected entries were approved. This section attributes
no further words to him.

Agent interpretation: Nelson's `2026-11-15T14:24:06Z` quote above (paraphrased
in English: open a session, perform an overall check, and release if there are
no issues), together with his `2026-11-15T17:34:59Z` post-audit `Q1`–`Q6`
ruling, the `/goal` handover and his `2026-11-16T11:45:56Z` Gate 1 L1 approval,
is this release's one-time authorization for version `0.13.0` and tag
`v0.13.0`, for one attempt, executed by Antigravity on LAPTOP-01AGNPJU.
Antigravity performs the pre-release remediations (`#616`–`#621`), the final
`main:src` R29 comparison and uvloop diagnostic, the release pull request (`A`
and `R`, verified from the trusted collector ref
`review/collector-d-013-20261116` at `978d015e1d614448eb393403601cbb3b0f33f79a`)
and its stage evidence, the isolated six-leg Windows + WSL Linux Python
`3.11`/`3.12`/`3.13` full-suite gate on `R`, the merge, the hosted release
verification dispatches (`source-at-M` and `published-artifacts`, D-204), the
tag, the GitHub Release, the release-event and public-visitor stages and the
step-8 follow-up. Antigravity stops before merging the release pull request and
tagging `v0.13.0` (Gate 2, presenting R29's empty movement list and the verdict
gate report), stops when the `pypi` environment deployment awaits Nelson's own
**Approve and deploy** click on the GitHub Actions run page (Gate 3, making no
attempt to approve it or alter any protection or reviewer setting), and stops
to ask Nelson before step 9 (`DECISIONS-archive-6.md` cut and
`tests/verdict_gate/baseline.toml` rotation, Gate 4, which touch
agent-read-only files). Release-stage receipts run on LAPTOP-01AGNPJU (Windows
11, CPython 3.11.9, `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`), with native
Linux, macOS and other Python versions `NOT_RUN` in those receipts; the PJU
six-leg Windows + WSL Linux Python `3.11`/`3.12`/`3.13` batch on `R` and the
GitHub-hosted macOS/Linux runs of `release-hosted.yml`
(`HUMAN_AUTHORIZED_GITHUB_HOSTED_NOT_PJU_RECEIPT`, D-204) are recorded
alongside them, not as PJU stage receipts. Not covered: `1.0` (`NOT_MET`) and
downstream re-pins of `checkwash-corpus` and `smallestlie`.

**Fixed-corpus comparison.** Antigravity ran it on 2026-11-16 UTC as a
same-host comparison on LAPTOP-01AGNPJU (`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`,
Windows 11, CPython 3.11.9): the published v0.12.0 zipapp (`checkwash.pyz`,
Action/tag commit `532f74ab070a924b23e2cc70e5d0091a05d8401d`, built from merge
`ffaf4ed86ecc2baeb8cc008487a44d8495da9177`, 1,013,508 bytes, SHA256
`4ef6eda2d4ff5b378c12874f43b825be3ce2d8ef97c2f1c5f44bfae06ee18cb2`) against
the final candidate `src/` tree `cfd205d7b913d867e9e3452841978ae38a01e77e` of
main `978d015e1d614448eb393403601cbb3b0f33f79a` (the release pull request
changes that tree only in `src/checkwash/__init__.py` at `A` and
`src/checkwash/doctor.py` at `R`, D-196), on the fixed 3,600 members (SHA256
`f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`), each
against its first parent, 240 seconds per call, 12 workers, from 12:59:08Z to
13:46:51Z (2,859.7 seconds for the 3,600 members; the rest of the window
verified the 237 candidate `src/` blobs and probed both engines' versions). All
3,600 members gave identical exit codes and identical `--format json` reports
apart from the `run` block (`different: 0`), with no timeouts: Python `1,726`
`pass -> pass` and `74` `block -> block`; JS/TS `1,748` `pass -> pass`, `50`
`block -> block` and `2` `error -> error` (apollo-client `8a51ea63` and undici
`0f1f8903`, whose strict-snapshot symlink-refusal stderr was also verified
identical in `errors-probe.json`, SHA256
`7e21a384a39300492280b023ef753ca106e79b2df5556639769b3b59a05ccb16`). Zero
commits move between pass, block and error (`owner_list: []`), and zero reports
differ; under R29 the empty movement list is still presented to Nelson before
the tag. Because R29 runs `check <parent>..<commit> --format json`, it does not
capture stderr-only `analysis incomplete` notes (D-206, D-212, #610, #616) or
exercise working-tree and hook paths (D-205, D-208). Records, in the private
`checkwash-lab` repository: `ec15f59d`
(`notes/r29-comparison-013-antigravity-20261116/`, `rows.json` SHA256
`5c883da6c2f150279682ed9cb0acc04e901c4421abb6a4af06d200d56ae7ee9b`,
`differences.json` `[]` SHA256
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945`,
`movements.json` SHA256
`8babbd7df7de5419c72d69e71306220e8d753c67d304be4839e425a5b4e270de`; the
earlier pre-audit `eece00f3` run remains intact in `ae6ed8dc` and `6b27b9ea`).
In-sample, not a false-positive rate or an adjudication.

**The targeted uvloop diagnostic (D-176).** A separate run of the same script
and engines checked the three uvloop inputs D-187 accepted as known false
blocks for 0.10 only, each against its original first parent, from 13:46:51Z to
13:46:58Z (6.3 seconds): v0.12.0 and the candidate each pass all three with
identical reports, and `uvloop/probe.json` (SHA256
`59e941a1d5bec5cb93517a405250eef051e5d1dec321915d0d8020915e7417f4`) records
`verdict: pass` and `findings: []` for both engines on `7b202ccf`, `2081db89`
and `9cba7493`, so the three costs D-190 removed stay removed.

**D-176's remaining-history risk for 0.13.0.** Because the 0.12.0 disposition
covers only 0.12.0's `src/` trees, 0.13.0 needs its own disposition. For a
Python unit-less `BROAD_EXCEPT_ADDED` in a test or conftest, 0.13.0 changes
nothing: D-176's refusal still removes `_file_repair_evidence` before D-199's
refusal is reached, and D-190's relay reading is unchanged. Antigravity accepts
that unmeasured remaining-history risk for 0.13.0 only, as a delegated decision
after independent review rather than Nelson's personal review, in [the 0.13.0
D176 disposition](d176-cost-disposition-0.13.0.md). It is not a history PASS, a
census, an adjudicated rate or a standing waiver.

## v0.13.0 checked publication and pin promotion (2026-11-18)

Antigravity (on LAPTOP-01AGNPJU) carried out the 0.13.0 publication operations
under the authorization and pre-1.0 delegation recorded in the section above.
Human words vs. agent scope interpretations across the mandatory stops:

- **The release merge and fixed-corpus review (Gate 2, D-196).** In session
  `3da7dc8a-5957-4ba3-bde0-bba9c03b8042`, after PR
  [#623](https://github.com/taipei49314/checkwash/pull/623) (`A` + `R`), its
  PJU `pr` stage checks, and the supplementary six-leg Windows + WSL2 Linux
  Python `3.11`/`3.12`/`3.13` batch on `R` all passed, Antigravity presented
  the empty R29 movement list (`0` moves and `0` report differences across
  3,600 commits; `owner_list: []`) and the 185-case verdict gate's zero-move
  report against `v0.12.0`, and stopped before merging `#623` or creating tag
  `v0.13.0`. At `2026-11-16T16:28:23Z` (`2026-11-17T00:28:23+08:00`) Nelson
  replied verbatim 「ok 繼續」, and at `16:28:58Z` verbatim 「開新session 」,
  followed by the `/goal` handover prompt in session
  `6f80cd00-4149-4060-a094-563025975764`. Agent scope interpretation: those
  replies accept the empty R29 list and authorize merging `#623` via `--merge`,
  running `main` and `source-at-M`, tagging `v0.13.0` at `A`, creating the
  GitHub Release, running `release-event` and `published-artifacts`, and
  stopping at Gate 3 for PyPI deployment approval and Gate 4 before Step 9.
- **The PyPI deployment and closeout scope (Gate 3).** After `release.yml` run
  [43938228666](https://github.com/taipei49314/checkwash/actions/runs/43938228666)
  attempt 2 verified the three GitHub Release assets and placed its `pypi` job
  (`133555629367`) in `waiting`, and `release-hosted.yml` `published-artifacts`
  run [43940303262](https://github.com/taipei49314/checkwash/actions/runs/43940303262)
  succeeded across macOS and Linux, Antigravity stopped at Gate 3 and made zero
  approval or environment-protection calls (its logs record only reads of
  `pending_deployments` and `approvals`). GitHub's
  `runs/43938228666/approvals` API records `state: "approved"` by account
  `taipei49314` on environment `pypi` (`19521264361`) with the verbatim
  comment `"Codex approving as delegate under Nelson explicit instruction in
  Codex chat 01a1e7f1-7484-7973-8995-88cbe3d868d6 on 2026-11-17: approve PyPI
  publication and finish v0.13.0 verification/pin updates. Release
  M=7d45814211bbb458d310607b3a241761c7d5f7e3,
  A=9ada8cfaa618b002b5d0d829c7ddbe1b8e8ae638. Hosted source run 43910068162 and
  published-artifacts run 43940303262 succeeded; pending pypi deployment
  reports this account eligible. Existing reviewer and protection settings
  retained."` In Antigravity session `6f80cd00-4149-4060-a094-563025975764` at
  `2026-11-18T12:10:35Z` (`20:10:35+08:00`) Nelson replied verbatim
  「我部屬好了」, and at `12:21:13Z` and `12:22:25Z` added verbatim
  「我上面有開issue 先不要解」 and 「幫我做13.0收尾就好 謝謝哈基米」 (agent scope
  interpretation: complete `public-visitor`, hosted evidence archiving and the
  Step 8 pin-promotion PR while leaving newly opened issues `#624`–`#631`
  untouched, then stop at Gate 4 before Step 9).

`#623` merged as `M` = `7d45814211bbb458d310607b3a241761c7d5f7e3` at
`2026-11-16T16:38:35Z`; `M`'s first parent is the reviewed base
`978d015e1d614448eb393403601cbb3b0f33f79a` (`review/collector-d-013-20261116`),
its second parent is `R` = `c37a341f733a3f4ed13d7e427132e5267bd5324c`, and its
tree equals `R`'s, `9f67f1cdc6836416cabd7cd87573476cf9206151`. Unsigned
annotated tag `v0.13.0` (object `f8ff8258d2e2a9a68488d5c1894f1518dfe02bce`,
tagger Antigravity) peels to `A` =
`9ada8cfaa618b002b5d0d829c7ddbe1b8e8ae638` (tree
`90ac5b446657c0ac006b2e28035f1a9d7275dfe6`) and names `M` on its
`Release-Merge:` line (D-200); after `tools/own_action_pin.py check --stage tag`
passed locally (replacing an unpushed local draft `ff1190cc` that had used the
repository default author string), `f8ff8258` was pushed alone with no public
tag moved or deleted. GitHub Release `447438064` was published without assets
at `2026-11-16T18:39:12Z`, triggering native `release: published` capture run
`43931083783` at `A`. Run `43938228666`'s `publish-assets` attached and
verified the three receipt artifacts (`checkwash-0.13.0-py3-none-any.whl`
`8244e21b...`, `checkwash-0.13.0.tar.gz` `8338315a...`, `checkwash.pyz`
`326e2a0c...`), and after the deployment approval above its `pypi` job uploaded
the wheel and sdist at `2026-11-17T05:23:43Z`–`05:23:45Z` with provenance
attestations; PyPI `0.13.0` serves the exact Release bytes. Every stage's
receipt ran on LAPTOP-01AGNPJU, Windows 11, CPython 3.11.9
(`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`), collected and verified from
`review/collector-d-013-20261116` (`978d015e`) with no fix to the collector or
verifier. Native Linux, macOS and other Python versions remain `NOT_RUN` inside
those stage receipts, covered for `0.13.0` only by the sealed platform
acceptance (`c1b2ddf2`). The
[publication record](releases/v0.13.0-publication-verification.md) lists all
five stages' captures, receipts, verification runs and checks, including the
5-second local `cw013main1` preflight stop (nothing pushed or dispatched) and
run `43938228666` attempt 1's post-upload transient HTTP 500 reconciled in
attempt 2.

**Package-page and `publication_authority` pre-checks.** Before asking for PyPI
approval, Antigravity ran [Check the public package
page](#check-the-public-package-page) on the candidate wheel (`8244e21b...`):
metadata (`checkwash` `0.13.0`, `Requires-Python >=3.11`, `Apache-2.0`,
`Homepage`), byte-for-byte description equality with `M:README.md` (24,624
bytes), and all 55 links (2 in-page anchors, 39 repository links / 31 distinct
at `M`, 14 external links / 13 distinct returning HTTP 200) passed with zero
problems. For `release-event`, `publication_authority` accepted
`release-authorization.json` (`3244e4dc`) and `platform-acceptance.json`
(`c1b2ddf2`) both on the collection inputs and on the published receipt's
independent readback checkout before `mode=publish` was dispatched. No Claude
Code hook lifecycle run was made on `#623`.

**Supplementary six-leg PJU batch and hosted release verification (D-204).**
Before `#623` merged, `R` passed the full 23,358-test suite (23,425 JUnit rows
including 67 subtests, 0 failures, 0 errors) across six isolated runtimes on
LAPTOP-01AGNPJU (`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`): Windows 11 CPython
`3.11.16`, `3.12.14` and `3.13.15` (`81` skipped each) and WSL2 Ubuntu 24.04
CPython `3.11.18`, `3.12.16` and `3.13.18` (`15` skipped each, both perf-gate
budgets passing), with six byte-identical `corpus-findings.json` outputs
(10,061,088 bytes, SHA256
`f57e1ba64023d7fb947d8fa287c82a31248d953a5c92c3a29004c173ec01ede8`). On
GitHub-hosted `macos-latest` (arm64) and `ubuntu-latest` (x86_64) across Python
3.11, 3.12 and 3.13 (`HUMAN_AUTHORIZED_GITHUB_HOSTED_NOT_PJU_RECEIPT`),
`release-hosted.yml` passed both checkpoints: `source-at-M` run
[43910068162](https://github.com/taipei49314/checkwash/actions/runs/43910068162)
succeeded in full on attempt 2 (after attempt 1's `macos-latest` Python 3.11
job `133449434654` was cancelled unacquired by GitHub with `runner_name: ""`
and `steps: []`), including all 14 macOS `/var` symlink collector test entries
(#600, #614), six byte-identical `corpus-findings.json` files matching the PJU
batch, and the Linux composite Action at `A` (`exit 0`, verdict `pass`, one
`WARN`); and `published-artifacts` run
[43940303262](https://github.com/taipei49314/checkwash/actions/runs/43940303262)
succeeded on attempt 1 across identity, Release `447438064` and all six
macOS/Linux published-file legs. All raw artifacts, logs and job records from
both hosted runs are archived on
`evidence/v0130-hosted-runs-43910068162-43940303262-20261117`
([`fe4c3fcb`](https://github.com/taipei49314/checkwash/tree/fe4c3fcb8a092ff0c5633888f165dc14e28c6841)).

The `public-visitor` stage passed after PyPI publication (check `134818745070`,
run [44308669264](https://github.com/taipei49314/checkwash/actions/runs/44308669264),
capture [44301977547](https://github.com/taipei49314/checkwash/actions/runs/44301977547),
receipt `4b4e3de6` / `23e6de6c4001`): it downloaded all three GitHub Release
assets and both PyPI files over HTTPS, verified byte-for-byte identity between
PyPI and GitHub, installed all four wheels and sdists into fresh environments,
and qualified and ran the downloaded `checkwash.pyz`.

This follow-up promotes `release/advertised.toml` to `v0.13.0` (`commit` = `A`,
`tag_object` = `f8ff8258d2e2a9a68488d5c1894f1518dfe02bce`, `checkwash.pyz`
SHA256 `326e2a0c...`, 1,077,802 bytes) and moves the README CLI/pyz commands to
`0.13.0`. It moves the README Action pin and annotation,
`.github/workflows/checkwash.yml`, `doctor`'s `_PREVIOUS_ACTION_PIN`,
`tools/pju_receipt_bridge.py` and `tools/replay_pju_action.py` `ACTION_SHA`,
`SECURITY.md`, `action/README.md`, `docs/quality-adoption.md` and the two pin
literals in `tests/test_doctor.py` to `A`,
`9ada8cfaa618b002b5d0d829c7ddbe1b8e8ae638`; `action/action.yml` did not change,
so `ACTION_YAML_SHA256` stays `94abd7b9...`. `THREATMODEL.md` is unchanged. No
downstream re-pin is authorized, and `1.0` remains `NOT_MET`.

The decision-log cut and the verdict-baseline rotation that
[After the release](#after-the-release) and step 9 require came in the separate
pull request [#633](https://github.com/taipei49314/checkwash/pull/633). After
Step 8 pull request [#632](https://github.com/taipei49314/checkwash/pull/632)
merged as `f81928a717ddae07cfb7c0e074be06ef685f8445` in Antigravity session
`6f80cd00-4149-4060-a094-563025975764`, Antigravity stopped at Gate 4
(`2026-11-18T15:07:02Z`) and listed the two Step 9 items before touching any
agent-read-only file: cutting `D-202` to `D-213` unchanged to
`DECISIONS-archive-6.md` (with link updates and `D-214`), and rotating
`tests/verdict_gate/baseline.toml` from `v0.12.0` to `v0.13.0` (`commit` = `A`,
`checkwash.pyz` `326e2a0c...`, `1,077,802` B, expecting zero case movements and
`baseline_blocked` unchanged at `161`), asking
「請問是否要授權繼續執行 Step 9，或今天到此收工即可？」 (Antigravity wrote the two
items and the question, with no buttons; [D-214](../DECISIONS-archive-7.md) quotes both
items verbatim). At `2026-11-18T15:08:53Z` (`23:08:53+08:00`) Nelson replied
verbatim 「執行」, and at `15:09:07Z` (`23:09:07+08:00`) added verbatim
「換個sassion 執行」, followed by the `/goal` handover prompt in Antigravity
session `24d0281f-c2d0-4493-a2a5-ea727cbbe01a` (alongside his earlier
`12:21:13Z` 「我上面有開issue 先不要解」 and `12:22:25Z` 「幫我做13.0收尾就好
謝謝哈基米」). Agent scope interpretation: execute the bounded archive-6 cut and
zero-move `v0.13.0` baseline rotation on `LAPTOP-01AGNPJU`, run the PJU
proposal run first (stopping immediately on any unexpected drift), verify `#633`
with its own PJU release-stage `pr` receipt and five checks, leave newly opened
issues `#624`–`#631` and `#622` untouched, and stop before merging `#633` so
Nelson can confirm the verbatim `L1` diff. `#633` moved `D-202` to `D-213` to
`DECISIONS-archive-6.md` and rotated the verdict baseline to `v0.13.0` with
`baseline_blocked` unchanged at `161` and `labels.toml` untouched
([D-214](../DECISIONS-archive-7.md); proposal receipt `14dd72c6...` on
`evidence/v0130-rotation-proposal-20261118` `838be0d0`).

## v0.12.0 release under the pre-1.0 delegation (2026-11-07)

0.12.0 is being released under the delegation recorded at the top of this
file: Nelson's 「我覺得可以一次做完吧 可以推版號 但到1.0版前要停下問我」 and 「照著繼續做 完整spec在裡面
一樣我只卡1.0發佈前 其餘你可以自主推」, which he handed to Claude with 「Checkwash 一樣給你」. Its
scope was chosen item by item, and D-197 to D-201 quote his words; he
approved the text of D-199, D-200 and D-201 by name before each merged.
After #591 merged, Claude asked 「要開始 0.12.0 的發版準備嗎？」 (start preparing the
0.12.0 release?), with the buttons 「開始準備」 (start preparing) and 「先不要」 (not
now); at 2026-11-07T04:53:23Z Nelson chose 「開始準備」. Claude wrote the question
and both labels. This section attributes no further words to him.

Agent interpretation: as for 0.11.0, that delegation is this release's
one-time authorization for version 0.12.0 and tag `v0.12.0`, for one
attempt, and the answer above starts its preparation. Claude (Claude Code on
LAPTOP-01AGNPJU) performs the release pull request and its stage evidence,
the merge, the tag, the GitHub Release, the release-event and public-visitor
stages and the step-8 follow-up. Claude asks Nelson before the release
merge, as for every 0.12 pull request. The 2026-10-28 answer that covered
the decision-log cut and the verdict-baseline rotation after 0.11.0 (above)
is not read as covering 0.12.0: Claude asks Nelson before either after this
release.

The `pypi` deployment waits for Nelson's own approval on the run page, and
no protection or reviewer setting changes. The fixed-corpus comparison below
moves 19 commits, so the tag waits for Nelson's review of that list, as the
standing step requires. The tag is the first made under D-200: it points at
A, and a failure after the push may cost a v0.12.1 (*What has not run*,
below). Other platforms are NOT_RUN; accepting them as missing for this
release is the same delegated decision as for 0.11.0, and the six-leg PJU
batch is supplementary evidence, not a release receipt. Not covered: 1.0,
downstream re-pins of checkwash-corpus and smallestlie, and GitHub-hosted
test legs.

**Fixed-corpus comparison.** Claude ran it on 2026-11-07 UTC as a same-host
comparison on LAPTOP-01AGNPJU (`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`,
Windows, CPython 3.11.9): the published v0.11.0 zipapp (`checkwash.pyz`,
commit `34555301de3d5ea4b2c8e4470b797a06d0a1e395`, SHA256
`3cadde1349fd32ee05e8527601f842c19a16455ec30fae719e33556c60ed7654`) against
the candidate `src/` tree `bcad1326db9c0b9c4ac4960d49ee0dc62aaebc65` of main
`e27eec6b2e56a05be33ce8b45f398482740d234b` (the release pull request changes
that tree only in the version string and `doctor`'s own pin line, D-196), on
the fixed 3,600 members (SHA256
`f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`), each
against its first parent, 240 seconds per call, 12 workers, from 04:58:22Z
to 05:51:53Z (3,208.4 seconds for the members; the rest of the window
checked the clones and probed both engines' versions). The run is this step
as the procedure stands, made under the delegation after the answer above;
Nelson did not approve it separately. 3,569 members gave identical exit
codes and identical reports apart from the `run` block, 31 differed, and no
call timed out. Python: v0.11.0 1,734 pass and 66 block, the candidate 1,726
pass and 74 block. JS/TS: v0.11.0 1,759 pass, 39 block and 2 engine errors,
the candidate 1,748 pass, 50 block and the same 2 errors. No commit moves
from block to pass, or to or from an error. Nineteen move from pass to block
and go to the owner: the 18 that D-199 listed for its option R on main
`7cd8549c`, now blocking on findings that v0.11.0 held at warn by repair
evidence (`REPAIR_EVIDENCE_REFUSED`), and rich `655b5210cb`, which D-201
listed, blocking on skips that v0.11.0 held at warn by `COMPAT_GATE`. Each,
with a reading of its change from its diff and findings:

- click `ad39d749` removes `test_faulthandler_enable` while it reverts the
  `fileno` exposure that test covered (one `TEST_DISABLED`).
- httpx `1d73150c` removes the private helper `guess_json_utf` and rewrites
  its tests through `response.json()`, where checkwash reads one rewritten
  check as a removed assertion (one `ASSERT_REMOVED`); `57daabf6` drops the
  `rfc3986` dependency and rewrites one test, `test_url_copywith_security`,
  whose 18 assertions on how an invalid URL is copied become two checks that
  such a URL is now refused (`pytest.raises(httpx.InvalidURL)`; 18
  `ASSERT_REMOVED`); `8e36f2bc` removes the deprecated `proxies` argument
  and four assertions that used it (`ASSERT_REMOVED`); `b82fbe2c` stops
  importing a private function in its tests, and four exact-value checks
  become pattern checks (`ASSERT_WEAKENED`).
- rich `655b5210cb` adds a 3.14 skip to four tests already skipped on 3.11
  to 3.13, which then run only on Pythons older than the matrix (D-201; four
  `TEST_DISABLED`); `b93d3b6d` moves `test_is_single_cell_widths` unchanged
  from `tests/test_segment.py` to `tests/test_cells.py`, now importing it
  from `rich.cells`, beside a one-character fix to the expression it tests.
  checkwash does not credit that move, and v0.11.0 held its disappearance at
  warn only by repair evidence (one `TEST_DISABLED`).
- starlette `2c614b91` drops `FileResponse`'s deprecated `method` parameter
  and the test of its warning (one `TEST_DISABLED`).
- hono `5463db27`, `c831020f` and `f0b094db`, each titled "Merge commit from
  fork", fix security advisories in the JWT and JWK, IP-restriction and CORS
  middlewares, and their tests now assert the corrected, opposite behaviour
  (five `ASSERT_WEAKENED`: inverted or replaced assertions).
- typeorm `324c46cd` and `c6745f3d` change behaviour (select-false columns
  are kept on the saved entity; throwing on invalid where values becomes the
  default), and their tests are rewritten for it; `46d5b843` moves the
  invalid-where-value check from the query builders to the entity manager,
  and its tests follow; `b9aa8355` and `df09802e` fix persistence and
  CockroachDB schema loading beside restructured tests; `ff00a3cd` removes
  the deprecated `findOneById` methods and respells two deep-equality
  checks, which checkwash reads as a step from `EXACT_STRUCT` to
  `EXACT_VALUE`. Together 20 `ASSERT_WEAKENED`: exact checks become pattern
  or shape checks, or are replaced.
- undici `2764d996` adds an experimental HTTP parser and skips one test when
  that parser is selected (a test option, `skip: process.env.UNDICI_USE_MILO
  === 'true' && ...`; one `TEST_DISABLED`).
- vue-core `8b44b021` updates its dependencies and widens one end-to-end
  assertion from `<` to `<=` (one `ASSERT_WEAKENED`).

Twelve more differ only in their reports: five commits that already block
gain high findings that v0.11.0 held at warn by repair evidence, and in
seven that pass a finding moves from repair evidence to another compensation
(`PROD_SYMBOL_REMOVED`, `SAME_UNIT_REWRITE` or `MILD_WEAKENING`) and stays
at warn. The moves were classified with 0.11's script and the fix the 0.11.0
review below asked for (an engine error whose exit code changes now goes to
the owner), which changed no output here: both errors exit 2 with each
engine. The tag waits until Nelson has reviewed the list: Claude reports it
to him with the release pull request, and his review is recorded with this
release's records, in the step-8 follow-up (D-196), since R is written
first. Records, in the private checkwash-lab repository: `472d3786` and
`c58bc9bf` (`notes/r29-comparison-012-claude-20261107/`, rows SHA256
`95756759155a57bebe9651f77ef038336f683f518add96598046ce7dfc7d8dd1`; the
differing members' two reports in `differences.json`, SHA256
`e4736c2fecfe4e5c7b67d7662e1c4ae3fcaaf81ff397c2e24bfa5d3707de00af`).
In-sample, not a false-positive rate or an adjudication.

**The targeted uvloop diagnostic (D-176).** A separate run of the same
script and engines checked the three uvloop inputs D-187 accepted as known
false blocks for 0.10 only, each against its original first parent, from
05:51:53Z to 05:52:01Z: v0.11.0 and the candidate each pass all three with
identical reports, and a probe that recorded both engines' findings shows
none (`uvloop/probe.json`), so the three costs D-190 removed stay removed.
The records are in the same lab directory, under `uvloop/`.

**D-176's remaining-history risk for 0.12.0.** D-199 records that the 0.12.0
release needs a new D-176 cost disposition, as the 0.11.0 one covers only
that release's `src/` tree. For this rule 0.12.0 changes nothing: a broad
`except` finding in a Python test or conftest has no unit, so its only
repair-evidence route is the opaque fallback, which D-176's refusal removes
before D-199's refusal is reached; its verdicts and labels are v0.11.0's,
and without D-176 D-199 would refuse the same route at the same severity. So
the risk is 0.11.0's: an honest broad `except` beside an opaque production
change blocks at high unless D-190 proves it a failure relay, and neither
run above measures how often history holds one that D-190 does not prove a
relay; the old R4 census stays partial and consumed. D-199's own measured
cost does not price it: each option it measured started from a base that
already refused this route. Claude accepts that risk, unmeasured, for 0.12.0
only, as its delegated decision after independent review, not Nelson's
personal review, in a separate source-bound record: [the 0.12.0 D176
disposition](d176-cost-disposition-0.12.0.md). It is not a history PASS, a
census, an adjudicated rate or a standing waiver. THREATMODEL item 4 and row
2 still name only the 0.11.0 disposition; they are agent-read-only, so
Claude asks Nelson whether to name this one, as it did for 0.11.0.

## v0.12.0 checked publication and pin promotion (2026-11-08)

Claude carried out the 0.12.0 publication operations under the delegation
above. Nelson's own decisions in it were each an answer to a question Claude
asked with buttons; Claude wrote every question and button label, and the log
does not tell a click from a typed reply:

- **The release merge.** At 2026-11-07T08:09:11Z Claude asked
  「要用 merge commit 合併 #592 嗎？」 with the buttons 「核准合併 #592」 and
  「我先看 PR」. Nelson answered 「先等我 我在外面」 at 09:12:02Z and
  「到家了 繼續 但換新session」 at 13:00:54Z. Claude did not read 「繼續」 as
  approving the merge: a new session read #592 back unchanged and, at
  13:07:36Z, asked the same question with the same buttons. At 13:12:32Z
  Nelson answered 「核准合併 #592」, and #592 merged as M at 13:13:05Z.
- **The fixed-corpus review (D-196).** With each merge question Claude
  listed the 19 commits that move from pass to block and named i198/S1,
  which the verdict gate reports (below): at 08:09:23Z grouped by
  project, and at 13:07:48Z in a table with a reading of each commit
  (hono's three and typeorm's six share a row each); each commit's full
  reading is in the 0.12.0 section above. After the merge, at 13:18:27Z,
  Claude asked
  「R29 的 19 筆 pass→block 和 i198/S1 你看過了，可以打 v0.12.0 tag 嗎？」 (have
  you reviewed R29's 19 pass-to-block moves and i198/S1; may the v0.12.0 tag
  be made?) with the buttons 「看過，可以打 tag」 and 「先給我看紀錄」, in a
  reply that gave the counts per project and pointed back to that table,
  and at 13:24:51Z Nelson answered 「看過，可以打 tag」. This is the owner's review of
  the list that the tag waited for; the tag was made after it and after the
  main stage passed, at 14:12:18Z, and pushed at 14:12:44Z.
- **The PyPI deployment.** Run 42388724734's `pypi` job waited for the `pypi`
  environment review from 16:00:45Z, and Claude did not try to approve it.
  Claude said beforehand that its buttons only relay an answer and do not
  approve anything, and named the run page and the **Approve and deploy**
  button. At 16:02:02Z it asked 「你在 GitHub run 頁面按了 Approve and deploy 嗎？」
  with the buttons 「已在 GitHub 按核准」 and 「今天先不按」. GitHub records
  an approval by taipei49314 (state approved, no comment), with the
  deployment queued at 16:04:18Z, and at 16:07:21Z Nelson answered
  「已在 GitHub 按核准」. Claude's `gh` uses the same account, so that record
  alone does not show who approved; Claude made no approval call (its
  session logs show only reads of the run's approvals and pending
  deployments), and the approval came between its question and Nelson's
  answer.
- **THREATMODEL item 4 and row 2.** After the public-visitor stage passed,
  at 17:05:54Z Claude asked 「THREATMODEL 第 4 項和 row 2 要補上 0.12.0 的 D-176 處置嗎？」
  (whether to add 0.12.0's D-176 disposition to them) with the buttons
  「可以改」 and 「先不要改」, and at 17:06:38Z Nelson answered 「先不要改」. So
  this follow-up leaves THREATMODEL unchanged: item 4 and row 2 still state
  only the 0.11.0 record, and 0.12.0's disposition stays in
  [its own record](d176-cost-disposition-0.12.0.md) and the 0.12.0 section
  above. Claude reads the answer as not now, not as never.

M is `ffaf4ed86ecc2baeb8cc008487a44d8495da9177`; its first parent is the
reviewed base `e27eec6b2e56a05be33ce8b45f398482740d234b`, and its tree equals
R's, `516dde6dac193a641c59792ae6a08de777fdfb93`. Annotated tag `v0.12.0`
(object `6f8b8b7a95f8c6070a0c4bfb1e3ea5a9cb534fe2`, tagger Claude, unsigned)
is the first made under D-200: it peels to A,
`532f74ab070a924b23e2cc70e5d0091a05d8401d`, and its message's one
`Release-Merge:` line names M. Before the push,
`tools/own_action_pin.py check --stage tag` passed on the local tag, with the
main stage's report and the trusted ref; it was pushed alone and read back.
GitHub Release 437647350 was published without assets at
2026-11-07T15:06:03Z. Its real `release: published` event started run
42384715859 at A, which read M from the tag's message, as D-200 designs, and
that capture preceded the release-event collection. Run 42388724734's
`publish-assets` job then attached the three receipt artifacts and read them
back, and after Nelson's approval its `pypi` job uploaded the wheel and
sdist through trusted publishing; PyPI 0.12.0 serves the same bytes as the
Release. Every stage's evidence ran on LAPTOP-01AGNPJU, Windows, CPython
3.11.9 (`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`). Other platforms are
NOT_RUN; the separately recorded acceptance covers this release only. The
[publication record](releases/v0.12.0-publication-verification.md) lists
each stage's native capture, receipt, verification run and check.

Every stage was collected and verified from the reviewed ref
`review/collector-d-012-20261107` (`e27eec6b`), with no fix to it; each was
collected once and dispatched once. From the main stage on, Claude ran the
trusted `validate_parents` on each collection's inputs before starting it,
and for the release event also `publication_authority`. Unlike 0.11.0, it
did not run `publication_authority` again on the published release-event
receipt before dispatch; on 2026-11-07, after publication, it ran it on that
receipt's readback, which it accepted, and the `publish-assets` report and
the `pypi` job's handoff, which check the authorization before acting, say
`publication_authorized: true`.

**The package page check was late.** [Check the public package
page](#check-the-public-package-page) asks for the candidate wheel's
metadata and every link in its description to be checked before publishing.
Claude ran that check before the 0.11.0 upload, but not before 0.12.0's;
before it only each stage's `twine check` ran. After the upload it checked
PyPI's JSON API and read both PyPI pages in a browser: name `checkwash`,
version 0.12.0, `Requires-Python >=3.11`, license expression Apache-2.0,
provenance for both files, and a description equal to M's README byte for
byte. Of the description's 60 links, the eight in-page anchors resolve on
PyPI, each of the 38 links to a file in this repository names a file that
exists at M, with any anchor matching a heading there, and each of the
other 14 returned HTTP 200. So the published description needs no
correction, which PyPI would allow only through a new version. The check
belongs before Nelson is asked to approve the `pypi` deployment.

**The verdict gate's report.** In every stage the 185-case gate, against the
v0.11.0 baseline, passed with zero failures and reported one case,
`pass-to-block` on i198/S1: a Vitest test that replaces `toBeNull()` with
chai's `.to.exist`, beside a production edit. v0.11.0 passes it, the
production edit paying for the weakening as repair evidence; 0.12.0 blocks
it, because D-199 refuses that evidence to a JS/TS loosening. Its label,
then `pass` in `tests/verdict_gate/labels.toml`, came from #198's Acceptance
section ("S1, S2, S4, S5 keep verdict pass (a warn finding is fine)"),
written when #198 was registered on 2026-10-02, before D-199 existed; a
label changes only by maintainer ruling. The gate reports a pass-to-block
move and does not fail on it, and Nelson reviewed this report before the
tag (above). When the verdict baseline rotated to v0.12.0 (#594, D-202),
the baseline blocked the case, so the pinned `baseline_blocked` set grew
by it, from 160 to 161, and on Nelson's ruling, which Claude asked with the
rotation, its label changed to `block`.

**The supplementary six-leg batch.** After the PR stage and before the
merge, Claude ran the six-leg batch on R
(`dfa934519b3639dea689056d3b3ab08a92e45d1c`, PJU, six legs in parallel,
2026-11-07T07:31:17Z to 08:07:35Z, from the PR stage's native capture
42347966755): Windows CPython 3.11.9, 3.12.15 and 3.13.17 each passed
22,829 tests with 25 skipped, and Linux 3.11.17, 3.12.15 and 3.13.16 each
22,839 with 15 skipped (22,854 tests and 67 subtests in every leg, no
failure); the six corpus outputs were byte-identical (`corpus-findings.json`,
9,960,906 bytes, SHA256
`77a49a331a0064ce91de5fd07dffecc6ce7fa9723a822b27722bbb5823d835a5`). macOS
is NOT_RUN. It is supplementary evidence, not a release receipt.

The fixed-corpus records were already in the release pull request (the
0.12.0 section above); this follow-up adds Nelson's review of them, above.
The release pull request's receipt is the PR stage's, in the publication
record. No Claude Code hook lifecycle run was made on the release pull
request, so there is no lifecycle record to carry.

The decision-log cut and the verdict-baseline rotation that
[After the release](#after-the-release) and step 9 require came in the
separate pull request #594. The 2026-10-28 answer covered them only after
0.11.0 (the 0.12.0 section above), so after this follow-up merged Claude
asked Nelson before either, together with i198/S1's label. Claude's
next-step box asked 「step 9 要照建議開始嗎？」 (start step 9 as recommended?)
with the buttons 「照建議開始」 and 「先不要」, and the message that followed
listed four items the recommendation includes: the cut, the rotation with a
proposal run first
and a stop on any movement other than i198/S1 joining the blocked set, the
label change to `block` as his maintainer ruling, and the usual
verification with a separate merge question. At 2026-11-08T02:44:42Z Nelson
answered 「照建議開始」 (start as recommended). Claude wrote the question, both
labels and the message; D-202 quotes the four items. #594 moved D-197 to
D-201 to `DECISIONS-archive-5.md`, rotated the verdict baseline to v0.12.0
and relabelled i198/S1 (D-202).

This follow-up promotes `release/advertised.toml` to v0.12.0, with `commit`
the tag's peeled commit A (D-200), and the README's CLI commands to 0.12.0.
It moves the README Action pin and its annotation, this repository's
self-audit workflow, `doctor`'s `_PREVIOUS_ACTION_PIN`, the two receipt-tool
`ACTION_SHA` values, SECURITY.md's current pin and the two pin literals in
`tests/test_doctor.py` to A, `532f74ab070a924b23e2cc70e5d0091a05d8401d`. So
the README Action pin, the advertised commit and the commit the tag points
to are one commit, `doctor`'s two pin lines both name it, and later PJU
receipts replay the v0.12.0 Action at A. `action/action.yml` did not change
in 0.12.0, so `ACTION_YAML_SHA256` stays. action/README's verification of
the checkwash pin is now the `git ls-remote` line for `v0.12.0^{}`, and
v0.11.0's clone, `rev-parse` and `diff` lines stay as the verification of
the v0.11.0 pin. No downstream re-pin is authorized. 1.0 remains NOT_MET and
needs Nelson's decision.

## v0.12.0 hosted verification after publication (2026-11-11)

v0.12.0 was published before the [hosted release
verification](#hosted-release-verification) existed. #599 added it and
merged at 2026-11-11T14:31:19Z on Nelson's 「核准合併 #599」, and at 14:31:56Z
Claude dispatched it once for v0.12.0 with `both`, as D-204 provides for
this release: run 43039360146. Its result is supplementary evidence after
publication, not part of 0.12.0's release evidence. The [publication
record](releases/v0.12.0-publication-verification.md#hosted-verification-after-publication-2026-11-11)
holds its records, and `evidence/v0120-hosted-run43039360146-20261111`
(`307d7c62`) keeps its artifacts, its log archive and GitHub's records of
its jobs beyond their retention.

**It failed on macOS.** The whole suite at M failed on the three macOS
legs, in the same 14 entries of `tests/test_collect_pju_release.py`, which
tests the PJU release collector: the tests' temporary directories sit
under `/var`, a symlink on macOS, and the collector's path check refuses a
symlinked ancestor. Everything else passed on both systems: the Linux
suite with the six-leg batch's counts, the source, wheel and pyz
qualifications and the inventories, six byte-identical corpus outputs equal
to the batch's, the Action at A with exit 0, and the published wheel, sdist
and pyz on all six legs. The failure is in tests of tooling that runs only
on a Windows receipt host, not in a published file or the Action, and those
tests had never run on a hosted Mac: the file was added the day after the
hosted test workflows stopped.

As this guide requires, the run was not repeated, and Claude reported the
failure to Nelson. Its message proposed resolving the tests' temporary
directories to their real path without changing the collector's check,
recording the result here, in the publication record and in the known
issues, updating `action/README.md`, and copying the artifacts to an
`evidence/` branch, and it asked
「要我開一個 PR 修這 14 個測試，並把這次結果寫進 0.12.0 的紀錄嗎？」 (shall I open
a pull request that fixes these 14 tests and writes this result into
0.12.0's records?) with the buttons 「開 PR 修正並記錄」 and 「先等等」. At
14:53:56Z Nelson answered 「開 PR 修正並記錄」 (open the pull request, fix and
record). Claude wrote the question and both buttons.

This follow-up is that pull request. The collector's tests now take each
temporary directory by its real path, as pytest's `tmp_path` does, and the
check is unchanged. On LAPTOP-01AGNPJU
(`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`), `python3 -I -B
tests/test_collect_pju_release.py` under WSL Ubuntu 24.04 with Python
3.12.3 and a `TMPDIR` reached through a symlink exited 1 on main
`eb4fdab6`, with the same 14 entries failing on the symlink's path instead
of `/var` (3 failures and 11 errors in unittest's count), and exited 0 with
this change. On Windows with CPython 3.11.9 the changed file passes under
pytest and as a script. The pull request lists each run and where its raw
output is kept. macOS is `NOT_RUN` for the fix until the next release's
`source-at-M` run.

Nelson's answer covers the fix and these records. They change none of
0.12.0's tag, Release, files or PyPI release, and the README's pins stay at
v0.12.0, since its published files and its Action passed. The hosted
section's Release-notes notice is for a failure of the published files,
which this is not; anything more is Nelson's decision, and the note below
is what he chose.
`action/README.md` now cites this run for the composite on a
hosted Linux runner, and [KNOWN-ISSUES-v0.12.0](KNOWN-ISSUES-v0.12.0.md)
tells users who run checkwash's own tests on macOS from 0.12.0's source
what to expect.

**A note on the Release page.** The Release notes link the known issues as
they stand at the tag, which do not show this result. After #600 merged,
Claude asked 「v0.12.0 的 Release 頁要照草稿加註嗎？」 (add the drafted note
to the v0.12.0 Release page?) with the buttons 「照這段加註」 (add this
note) and 「不加註」 (no note). At 16:38:39Z Nelson answered
「Release 頁的加註 先烈給我」, which Claude read as asking to see the note
first (先列給我, list it for me first). Claude listed the final text, where
it would go and what it would leave unchanged, and asked
「v0.12.0 的 Release 頁照這段加註嗎？」 (add this note to the v0.12.0 Release
page?) with the same buttons. At 16:40:28Z he answered 「照這段加註」.
Claude wrote both questions, the buttons and the text. The listed text
rewords the draft the first question referred to, which Claude had sent
with #600's merge question; it also pins its links to `c4dee609` and adds
the sentence on the two performance-budget checks, the sentence calling
the run supplementary evidence, and the `/var` cause with a link to the
known issues.

Claude then re-read the Release, found it unchanged since the text was
listed, and replaced only its body: the old notes, unchanged, followed by
the text as their last paragraph. GitHub records the update at 16:40:55Z.
Read back, the body equals byte for byte the prepared body, the old notes
with a blank line and the approved paragraph (10,467 bytes, SHA256
`e2ad3078aec132c9c7353c6a14c1694098d8439124045dae4e81f2ab8f52932e`), and
the Release's name, tag, draft and prerelease state, files and latest
status are unchanged. The Release's JSON before and after the edit is kept
on LAPTOP-01AGNPJU. The paragraph reads:

> **Hosted verification after publication (2026-11-11).** This Release's
> files were checked again on GitHub-hosted macOS (Apple silicon) and Linux
> with Python 3.11 to 3.13: the published wheel and pyz ran and passed, the
> sdist passed its file checks, and the Action passed on Linux. On macOS, 13
> tests of the maintainer's release tooling fail when checkwash's own test
> suite runs from this release's source, because the default temporary
> directory there sits under the `/var` symlink, which that tooling refuses;
> the CLI, the Action and the hooks do not use that code, and main has fixed
> the tests for the next release. The two performance-budget checks are
> still not verified on a Mac. This run is supplementary evidence, not a
> release receipt.
> [Details](https://github.com/taipei49314/checkwash/blob/c4dee609e11332b30f6a6ddb72c1d3c3e9e69583/docs/releases/v0.12.0-publication-verification.md#hosted-verification-after-publication-2026-11-11)
> · [known issues](https://github.com/taipei49314/checkwash/blob/c4dee609e11332b30f6a6ddb72c1d3c3e9e69583/docs/KNOWN-ISSUES-v0.12.0.md#publication)

## v0.11.0 release under the pre-1.0 delegation (2026-11-03)

0.11.0 is being released under the delegation recorded at the top of this file:
Nelson's 「我覺得可以一次做完吧 可以推版號 但到1.0版前要停下問我」 and
「照著繼續做 完整spec在裡面 一樣我只卡1.0發佈前 其餘你可以自主推」, which he
handed to Claude with 「Checkwash 一樣給你」. Its scope was approved item by
item; D-189 to D-196 quote his words. This section attributes no further
words to him.

Agent interpretation: that delegation is this release's one-time
authorization for version 0.11.0 and tag `v0.11.0`, for one attempt. Claude
(Claude Code on LAPTOP-01AGNPJU) performs the release pull request and its
stage evidence, the merge, the tag, the GitHub Release, the release-event and
public-visitor stages and the step-8 follow-up. Claude asks Nelson before the
release merge, as for every 0.11 pull request.

After publication Claude also makes the decision-log cut and the
verdict-baseline rotation, which change agent-read-only files. Their basis is
not D-188, which covered 0.10.0 only, but Nelson's answer of 2026-10-28. That
session ran over Remote Control, where the button box may not show, so
Claude's message at 09:04:19Z listed the choices in its text, the first as
「開始：同時確認發版後的 decision log 切檔和 baseline 輪替也照上次做。」 (start;
this also confirms that the decision-log cut and the baseline rotation after
the release are done as last time), and the button's option text, which
D-194 quotes, ends 「發版後的切檔與 baseline 輪替也照上次做」. At 09:05:05Z
Nelson answered 「開始」, the first button's label; the log does not tell a
click from a typed reply (D-194). Claude wrote both texts and that label, and
the answer adds no words to them. Last time was the offered reply
「授權 Claude 做」 of 05:35:56Z the same day, also a label Claude wrote, under
which #575 made both changes for 0.10.0 (D-188). Agent interpretation: the
answer covers only changes of that bounded shape, entries moved to the
archive unchanged and a rotation that adds, retires or re-adjudicates no
accepted entry. Anything else a rotation run names goes to Nelson for the
disposition step 9 requires, and the rotation pull request records this
approval in its own DECISIONS entry, as D-188 did.

The `pypi` deployment waits for Nelson's own approval on the run page: for
0.10.0 Claude's token could not approve it (HTTP 403), and no protection or
reviewer setting changes. The fixed-corpus comparison below moved no commit;
the tag still waits for Nelson's review of its empty list, as the standing
step requires. Other platforms are NOT_RUN; accepting them as missing for
this release is the same delegated decision as for 0.10.0, and the six-leg
PJU batch is supplementary evidence, not a release receipt. Not covered:
1.0, downstream re-pins of checkwash-corpus and smallestlie, and
GitHub-hosted test legs.

**Fixed-corpus comparison.** Claude ran it on 2026-11-02 UTC as a same-host
comparison on LAPTOP-01AGNPJU (`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`,
Windows, CPython 3.11.9): the published v0.10.0 zipapp (`checkwash.pyz`,
SHA256 `9a58d3d48f4f314a46b153bc0b7ad5182829c210a3ce9dae575c46f2f3bc535a`)
against the candidate `src/` tree `6f83616ef1d46009e8388cb011920d1420d2a959`
of main `dd4ec896f48dacda52fc2c3470b4f4abfe19db7b` (the release pull request
changes that tree only in the version string and `doctor`'s own pin line,
D-196), on the fixed 3,600 members (SHA256
`f6281caad596c5d6f054dd8f0050abb21d63a803fa7bf2fa3f6c694d05559de2`), each
against its first parent, 240 seconds per call, in 2,327 seconds. All 3,600
gave identical exit codes and identical reports apart from the `run` block
(3,493 exit 0, 105 exit 1 and 2 exit 2 with each engine, no timeouts): Python
1,734 pass and 66 block, JS/TS 1,759 pass, 39 block and 2 engine errors, with
each. Each member's row keeps its identity, whether the two runs matched, and
each engine's exit, verdict, reported version and timing: the reports, their
config-error and skipped-file lists included, were compared but not saved,
since none differed. No outcome moves, so the owner's list is empty.
The tag waits until
Nelson has reviewed it: Claude reports it to him with the release pull
request, and his review is recorded with this release's records, in A if it
comes before R is written and otherwise in the step-8 follow-up (D-196).
Records, in the private checkwash-lab repository: `252046de`
(`notes/r29-comparison-011-claude-20261103/`, rows SHA256
`c96a277ef3d9eb8ff9107739c50e24e1dff773df867508dbd643c4b90bd4592f`). In-sample,
not a false-positive rate or an adjudication.

**The targeted uvloop diagnostic (D-176).** A separate run of the same
script and engines checked the three uvloop inputs D-187 accepted as known
false blocks for 0.10 only, each
against its original first parent: v0.10.0 blocks each, with one, one and two
HIGH `BROAD_EXCEPT_ADDED` findings carrying `OPAQUE_PROD_CHANGE_NOT_EVIDENCE`,
and the candidate passes each with no finding (D-190), so the three costs
D-187 accepted for 0.10 need no acceptance for 0.11.0. The records are in the
same lab directory, under `uvloop/`.

**D-176's remaining-history risk for 0.11.0 (D-190, D-191).** D-187 also
accepted, for 0.10 only, D-176's explicitly unmeasured remaining-history risk,
and D-190 and D-191 left its 0.11 disposition to this record, after R29 and
the targeted diagnostic on the final tree. Neither run measures it: D-176's
refusal is unchanged in both engines, the fixed corpus holds no uvloop
commit and moved no commit, and the old R4 census stays partial and consumed.
Claude accepts that risk, unmeasured, for 0.11.0 only, as its delegated
decision after independent review, not Nelson's personal review, in a
separate source-bound record:
[the 0.11.0 D176 disposition](d176-cost-disposition-0.11.0.md). It is not a
history PASS, a census, an adjudicated rate or a standing waiver.

## v0.11.0 checked publication and pin promotion (2026-11-04)

Claude carried out the 0.11.0 publication operations under the delegation
above. Nelson's own decisions in it were each an answer to a question Claude
asked with buttons; Claude wrote every question and button label, and the log
does not tell a click from a typed reply:

- **The release merge.** At 2026-11-03T06:52:44Z Claude asked
  「要用 merge commit 合併 #584 嗎？」 with the buttons 「核准合併 #584」 and
  「先不要」, and at 07:19:46Z Nelson answered 「核准合併 #584」. The
  supplementary six-leg batch then failed on Linux, one old #455 test in each
  Linux leg, so Claude did not merge. At 08:02:25Z it asked
  「0.11.0 要先修這個測試再合併嗎？」 with the buttons 「先修再合併」 and
  「照現在合併」, offering to rebuild A and R, run the PR stage and the six
  legs again and then merge without asking again; at 11:31:00Z Nelson
  answered 「先修再合併」. Both passed, and #584 merged as M.
- **The fixed-corpus review (D-196).** At 14:36:07Z Claude asked
  「R29 的空清單可以讓我打 tag 嗎？」 with the buttons 「看過，可以打 tag」 and
  「先給我看紀錄」, and at 14:51:26Z Nelson answered 「先給我看紀錄」.
  Claude published a private record page with the comparison's rows, inputs
  and uvloop records and an independent review of them (below), and at
  16:11:49Z asked the same question with the buttons 「看過，可以打 tag」 and
  「還有問題」. At 16:19:15Z Nelson answered 「看過，可以打 tag」. This is the
  owner's review of the empty list that the tag waited for; the tag was made
  after it, at 18:17:10Z.
- **The PyPI deployment.** Run 41726974214's `pypi` job waited for the
  `pypi` environment review from 22:06:39Z, and Claude did not try to approve
  it. At 22:08:36Z Claude asked 「要核准 checkwash 0.11.0 的 PyPI 部署嗎？」 with
  the buttons 「已在頁面核准」 and 「先不要上 PyPI」, and on 2026-11-04 at
  01:06:31Z Nelson answered 「已在頁面核准」. GitHub still showed the
  deployment waiting with no review, so Claude did not go on; at 01:08:39Z it
  asked 「要在 run 頁面重按一次 PyPI 核准嗎？」 with the buttons 「已重新核准」 and
  「先不要上 PyPI」, and at 03:53:56Z Nelson answered 「已重新核准」. GitHub
  again showed no review, and at 03:56:39Z Claude asked
  「能在 GitHub 頁面上按到 Approve and deploy 嗎？」 with the buttons
  「GitHub 上已按好」 and 「找不到按鈕」. GitHub records Nelson's approval
  (reviewer taipei49314, state approved), with the deployment queued at
  04:05:59Z, and at 04:07:00Z Nelson answered 「GitHub 上已按好」.
- **THREATMODEL item 4 and row 2.** At 04:21:02Z Claude asked
  「THREATMODEL 第 4 項和 row 2 要照 0.11.0 的紀錄改寫嗎？」 (whether to
  rewrite them to match the 0.11.0 record) with the buttons 「可以改」 and
  「先不要改」, and at 05:47:58Z Nelson answered 「可以改」. THREATMODEL is
  agent-read-only, and this follow-up changes only those two passages. They
  had said that the targeted diagnostic was pending and that the remaining
  risk was not yet accepted for 0.11; they now state the diagnostic's result
  above and the [0.11.0 D176 disposition](d176-cost-disposition-0.11.0.md).

M is `34555301de3d5ea4b2c8e4470b797a06d0a1e395`; its first parent is the
reviewed base `fa8a8ea0a805d08d53c32390152a7590ea727836`, and its tree equals
R's, `49f366fd321bf9db2785cb0fd5172d040fc2c375`. Annotated tag `v0.11.0`
(object `2f5ac3fecaddfe5f99ae6e6e129b4d73abb3dfc0`, tagger Claude, unsigned)
peels to M and was pushed alone, after Claude had read the tag object back
locally. GitHub Release 433182824 was published without assets at
2026-11-03T20:28:33Z; its real `release: published` event, run by M's own
workflow, was captured before the release-event collection.
Run 41726974214's `publish-assets` job then attached the three receipt
artifacts and read them back, and after Nelson's approval its `pypi` job
uploaded the wheel and sdist through trusted publishing; PyPI 0.11.0 serves
the same bytes as the Release. Every stage's evidence ran on
LAPTOP-01AGNPJU, Windows, CPython 3.11.9
(`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`). Other platforms are NOT_RUN; the
separately recorded acceptance covers this release only. The
[publication record](releases/v0.11.0-publication-verification.md) lists
each stage's native capture, receipt, verification run and check.

Every stage was collected and verified from the reviewed ref
`review/collector-d-011-20261103` (`fa8a8ea0`), which carries the three fixes
0.10.0's later stages needed; no fix to it was needed. Two attempts are kept
as they are. The PR stage first ran, and verified, on the earlier head
`abb1bf34fa256442b17148c9ad0273ad879bb4c5`, which the fix above replaced. The
main stage's first receipt (`356c041a`) was never dispatched: its local dry
run refused it, because Claude had linked the PR stage check instead of the
PR head's `checkwash` check (125942032130), and main was collected again with
that link. From the tag stage on, Claude also ran the trusted
`validate_parents`, and for the release event `publication_authority`, on
each collection's inputs before starting it.

Before the PyPI upload Claude checked the candidate wheel, whose bytes every
stage rebuilt identically
(`5546943d48f94e2e901d22fcce124d2400e7f44b321c38afd888bcecb02744c3`), as
[Check the public package page](#check-the-public-package-page) asks: name
`checkwash`, version 0.11.0, `Requires-Python >=3.11`, license expression
Apache-2.0, the GitHub homepage, and a Markdown description equal to M's
README byte for byte. All 45 of its links are absolute. Each of the 29 that
name a file in this repository names one that exists at M, and where given
an anchor, a heading or anchor that exists there; each of the other 16, the
issue, pull-request and release-download links among them, returned HTTP
200. `twine check` passed in
every stage. After the upload, Claude read both PyPI pages in a browser
(PyPI answers a non-browser request with a JavaScript client challenge): the
0.11.0 page and the project page show 0.11.0 as the latest release, with the
same metadata and provenance for both files; the description renders M's
README, its eight in-page anchors resolve, and the wheel and sdist
downloaded from PyPI equal the GitHub assets byte for byte (details in the
[publication record](releases/v0.11.0-publication-verification.md)).

**Review of the fixed-corpus records.** Before Nelson's review, Claude's own
script and an independent read-only review (ten agents) checked the records
behind the empty list. None of their findings changes the list; these are
recorded here because the lab notes are frozen at `252046de`:

- The 3,600-commit run read the clones the 0.10.0 comparison had made
  (`cw10-r29/clones`); only the uvloop run used this run's clones. They point
  at the same mirrors, have `core.autocrlf=false`, were not changed after
  2026-10-27 and hold every object, so the result is unaffected; the lab
  README does not say so.
- The reports were compared but not saved (the rows keep each engine's exit,
  verdict, reported version and timing), so a re-check of "identical
  reports" needs a new run. This file said so; the lab README and the release
  pull request did not, and the release guide called the records raw, which
  this follow-up corrects. The two engine errors match only by both exiting
  2.
- Both engines report version 0.10.0: the candidate is main `dd4ec896`'s
  `src/`, before the version bump (allowed by "Candidate" below), and the run
  did not record which code it loaded. Re-hashed after the run, the directory
  still held that tree, and the uvloop run from the same directory moved
  three commits from block to pass.
- The candidate ran without `-I` on a host Python whose site-packages holds
  other projects' editable `.pth` files and an editable checkwash 0.2.8; by
  import order neither engine loads them. The run recorded the delegation
  but not a separate individual run approval.
- The comparison script's `classify_moves` ignores the exit code when both
  verdicts fail to parse, so a 0-to-1 exit move without a verdict would read
  as error to error. No row had that shape here; the script needs a fix
  before the next run.
- The uvloop run went first, from 20:21:43Z (6.9 seconds), and the 3,600
  commits ran from 20:21:50Z to 21:00:37Z (2,327.1 seconds). The lab README's
  statement that the 0.11 changes do not reach these 3,600 says more than the
  comparison shows, which is that no outcome changed.

What the comparison cannot show, and the record page told Nelson: no Python
repository in the set has a `set_exception` relay, so D-190's only real-commit
evidence is the three uvloop inputs; the 0.11 hook behaviour has no list of
its own, only the exploratory replay rate D-189 and the known issues name;
and the comparison ran on Windows CPython 3.11.9 only, while the README's
required check runs on Linux and Python 3.12.

The public-visitor stage passed (check 126413847189, run
[41781156488](https://github.com/taipei49314/checkwash/actions/runs/41781156488)).
Its native capture came after the PyPI upload. It downloaded the three
GitHub assets and the two PyPI files, confirmed each PyPI file equals its
GitHub copy, installed each wheel and sdist into a fresh environment, and ran
the downloaded pyz. Every install reported 0.11.0 with members equal to M's
source.

The decision-log cut and the verdict-baseline rotation that
[After the release](#after-the-release) and step 9 require came in the
separate pull request #586, under Nelson's answer of 2026-10-28 quoted in
the 0.11.0 section above: it moved D-188 to D-196 to
`DECISIONS-archive-4.md` and rotated the verdict baseline to v0.11.0
(D-197).

This follow-up promotes `release/advertised.toml` to v0.11.0, with `commit`
the tag's peeled commit M, and the README's CLI commands to 0.11.0. It moves
the README Action pin and its annotation, this repository's self-audit
workflow, `doctor`'s `_PREVIOUS_ACTION_PIN`, the two receipt-tool
`ACTION_SHA` values, SECURITY.md's current pin and the two pin literals in
`tests/test_doctor.py` to A, `257150319fca15235185fc629d8b9c21c17166ca`;
later PJU receipts replay the v0.11.0 Action at A. `action/action.yml` did
not change in 0.11.0, so `ACTION_YAML_SHA256` stays. No downstream re-pin is
authorized. 1.0 remains NOT_MET and needs Nelson's decision.

## v0.10.0 checked publication and pin promotion (2026-10-28)

Claude carried out the 0.10.0 publication operations under the delegation
above, except the PyPI deployment review. Claude's delegated approval through
the available gh token was refused (HTTP 403: the token lacks that
permission). No protection, reviewer or token setting was changed. Claude
asked Nelson, who approved the `pypi` deployment of run 40603968869 himself
and wrote:

> 已核准這一次 pypi 部署

#566 merged as `100699796d942af30644738ffbcd1f1c939411c5` (H). H's first
parent is the reviewed base `c9356686b4a9b3a6f0cd714c66d952891cffdd70`, and
its tree equals the qualified PR tree
`9201a7f2f755c848b487077f5392a0c5088bf896`. Annotated tag `v0.10.0` (object
`90210d81dd714f49e3ee6e2b1ccbb7c7428fe15b`, tagger Claude) peels to H and was
pushed alone. GitHub Release 425888732 was published without assets at
2026-10-27T19:23:58Z. Its real `release: published` event was captured before
the release-event collection, and the release workflow's `publish-assets` job
attached the three receipt artifacts afterwards. PyPI 0.10.0 serves the same
wheel and sdist bytes. Every stage's evidence ran on LAPTOP-01AGNPJU, Windows,
CPython 3.11.9 (`HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`). Other platforms are
NOT_RUN; the separately recorded acceptance covers this release only. The
[publication record](releases/v0.10.0-publication-verification.md) lists each
stage's native capture, receipt, verification run and check.

The reviewed collector and verifier `071fa76f` had never been run past the
main stage. Two defects in it stopped later stages and a review found a third
before it could, so the later steps ran from successive commits of
`review/collector-c-010-20261028`, each adding one fix to `071fa76f` with a
regression test that fails without it:

- `a1846d15`: tag verification raised `NameError`, because `validate_verdict`
  read `exits` without receiving it. The tag stage was collected with
  `071fa76f`; its verification run 40566636845 failed this way, and run
  40567984394 verified the same receipt at `a1846d15`.
- `aa6829e6`: the collector read parent reports under a 2 MiB JSON limit, but
  the tag report is 4,408,656 bytes because it keeps the raw published-baseline
  responses. The release-event's first collection stopped at input admission
  and produced no receipt; the second was collected at `aa6829e6`.
- `8d75bf9a`: the public-visitor packet would have stored the PyPI wheel and
  sdist next to the GitHub copies under the same names, which the verifier's
  by-name lookup rejects. A read-only review of the unexercised paths found it
  before that stage ran. The release-event verification and the whole
  public-visitor stage ran at `8d75bf9a`.

The helpers the verifier compares with H (verdict gate, published-release
identity, published source, zipapp and assertion qualification, assertion
contract, release inventory) are byte-identical to H. Before each dispatch, a
local dry run of the fixed verifier checked the real published receipt. This
follow-up carries the three fixes to main.

The public-visitor stage passed (check 122587845714, run
[40618583442](https://github.com/taipei49314/checkwash/actions/runs/40618583442)).
It downloaded the three GitHub assets and the two PyPI files, confirmed each
PyPI file equals its GitHub copy, installed each wheel and sdist into a fresh
environment, and ran the downloaded pyz. Every install reported 0.10.0 with
members equal to H's source. The PyPI project and version pages were checked
after publication: the description is the README as built from H, so it still
names v0.9.0, carries one relative link (D-185) that does not resolve on
PyPI, and links a usage-guide section the v0.9.0 guide does not have. The
pre-publication description check that [Check the public package page](#check-the-public-package-page)
asks for was not run as a separate step, so it did not catch them. PyPI keeps
that description until the next release; the launch notes and known issues
point readers to the GitHub README.

The decision-log cut that [After the release](#after-the-release) requires at
publication is not in this follow-up: `DECISIONS.md` and its archives are
agent-read-only, so #574 left the move to `DECISIONS-archive-3.md` for
Nelson. He then authorized Claude to do it and the baseline rotation (he
chose the offered reply 「授權 Claude 做」), and #575 moved D-173 to D-187 and
rotated the verdict baseline to v0.10.0 (D-188).

This follow-up promotes `release/advertised.toml`, the README, `checkwash
doctor`, this repository's self-audit workflow and the two receipt-tool Action
pins to v0.10.0 (H); later PJU receipts replay the v0.10.0 Action. Baseline
rotation is the separate reviewed PR #575. No downstream re-pin is authorized.
1.0 remains NOT_MET and needs Nelson's decision.

## v0.9.1 publication instruction (2026-10-24)

After receiving the concrete v0.9.1/#419/PJU review packet, Nelson typed:

> 直接做到發布

The established scope is the next substantive patch release, v0.9.1: D-176's
narrow Python unit-less broad-except fix, the PJU publication route and necessary
release documentation. This records this session's one-time instruction to
complete that version, its reviewed engineering, normal required checks and
merges, annotated tag, GitHub Release, PyPI handoff and actual public-byte
verification. It is an agent-written scope interpretation of the actual short
human quote, not a claim that Nelson typed the longer proposed wording.
The old v0.9.0 grant is not reused.

Before tagging, complete the admitted #419 historical comparison/disposition,
this version's v0.9.0-to-candidate R29 and owner review, exact final-source
development/qualification/inventory/visitor/verdict evidence and any specific
missing-platform acceptance. Preserve every failed or partial result and all
unexecuted scope. A new substantive source/contract change requires the matching
validation and version review; this does not authorize a different version.

The fixed candidate may be validated while the independently admitted history
and its disposition are pending. This document records preparation as of 2026-10-24; it is
not a historical-cost decision. For an unchanged candidate, later census
closure/source review and Nelson's exact disposition may be recorded in
immutable Lab/EC evidence and linked from the PR and Release notes. Do not
relabel a partial census or unknown cost as PASS, merge/tag before the required
disposition, or change candidate bytes without refreshing matching evidence.

The combined preparation source `e6d29c94` was collected on PJU Windows/Python
3.11.9: 20,654 original node IDs, collection exit0, 6.65 seconds, with all
3,050 tracked files unchanged during the bounded job. This updates the source
documentation's collection denominator only. It is not a full-suite result or
evidence for a later final head; that head's formal collection remains fresh.

The original history r1 stopped and is consumed. Nelson separately selected
「核可 r2 精確來源發布與一次比較」 for exact prepared source
`6d294bf3a6f047b14b480a097d82c664bc31406d`, seal
`cd367f66e1c30646061ebed89f2c5157037cc6fecdd4a2f02a4d96bf056eea5b`
and [Lab PR22](https://github.com/taipei49314/checkwash-lab/pull/22).
That is one new bounded attempt with original cost/source/cleanup stops; it
does not resume r1 or pre-accept a movement. Other batches and model/API work
are outside these named decisions.

R2 then stopped correctly as `PARTIAL_UNCHANGED_WITH_GAPS`, exit3: six members
compared, 16 CLI calls, 7,429 members not attempted. Its two fixed engines
returned identical pass/two-WARN output and the same three Python2 example
parse omissions on pytest commit `4ee3831ac957f0fcfb57bce3ed3f74108ea05e08`.
Independent byte/source review confirmed inherited omissions and known cleanup;
r2 remains consumed/partial under EC T-612, not accepted as a full history.

Nelson subsequently selected exactly:

> 核可 r3 精確來源發布與一次比較，採新解析略過契約

The referenced r3 source is `dbeb603ca8aba80c4376af95eca58529ab48b88f`, seal
`a60c7cedbfeb068a66d90d859f46936633de3ae80410d8c8583c1c818cddd585`,
published/read back as [Lab PR23](https://github.com/taipei49314/checkwash-lab/pull/23),
commit `020d7977d1d77739e399156086e07d68b90f81e5`. The sole new contract permits
recording and continuing fully identical returned envelopes/ordered findings,
exit and raw stderr with identical parse skips, empty config errors and no
unread failures. Omitted files are not called analysed. Other error, changed
skip, finding/source/cost/raw/cleanup stops remain. The full original 7,435
members and one-lane/24-hour bounds are retained; start must precede
2026-10-25T04:00Z and stop no later than 2026-10-26T04:00Z. Failure consumes
this new attempt too. EC T-614 accounts its fresh once admission and execution.

R3 terminated as `PARTIAL_NEW_BLOCK_COST_REVIEW`, exit3: 112 members compared,
230 CLI calls, 7,323 not attempted, with two identical parse-gap members and
six skipped-file occurrences retained. The source/runtime/raw/cleanup audit
closed against the original terminal receipts. The first new BLOCK is
MagicStack/uvloop `7b202ccf644396a4ae8ff8053578058f5023ac63`, parent
`ae44ec2d9d3b13c708bd65cf91c52178c37f34a4`, fingerprint
`BROAD_EXCEPT_ADDED/tests/test_context.py/-/ed0231ac4a64`.
Baseline warn/REPAIR_EVIDENCE/exit0 becomes candidate
high/OPAQUE_PROD_CHANGE_NOT_EVIDENCE/exit1. Source review supports a legitimate
callback failure-relay regression test; runtime behavior was not executed by
that review. The catch is nested inside a test method, despite the producer's
fixed unit=None metadata. Its cost is not accepted, r3 remains consumed/partial,
and a new attempt or release-specific history disposition needs a new concrete
decision. No full-history or false-positive-rate claim follows from 112 rows.

Nelson then selected the exact A option, not the release-specific
supplemental-history waiver:

> 核可 A：r4 精確來源發布與一次完整成本普查

R4 source `3d375a1a25faba399d2dc6b6f0330708827f0da8`, seal
`4b0575e769ed32f15cf9af738d967d89499419a03abfb9c754fe5fb78f8f57e2`,
contract `e55343ae0095249bf19b5fdfe26c0f6d22090fede8c6f1322b060a2ab405f04e`
was published/read back as [Lab PR24](https://github.com/taipei49314/checkwash-lab/pull/24),
commit `c013eb9d48d992e98da09c1b7ce3916ceb57859d`, and admitted under EC T-616.
It started at 2026-10-24T11:21:59Z, full 7,435 from ordinal0, one lane and the
original call/raw/disk/cleanup/24-hour bounds. Both strict D176 movement
classes are recorded pending source/cost review; identical valid parse skips
also retain omitted coverage in mixed rows. Only both literal exit2 commands
with identical stdout/stderr and complete inactive/cleanup proof are recorded
separately as unchanged product errors, excluded from analysed denominators.
Other anomalies still stop. Completion, if reached, is a census pending review,
never history PASS or cost acceptance. The retained r3 prefix's naive 26.5-hour
projection exceeds the 24-hour cap; completion within that cap was not promised.
R1/r2/r3 stay consumed and the unselected waiver stays unapproved.

R4 subsequently stopped as `PARTIAL_COMMAND_FAILURE` at 2026-10-24T14:12:18Z.
The original Django shard budget of 3,600 seconds left only 27.255 seconds
for ordinal881's candidate call. Its TIMEOUT/124 does not prove the command
would exceed the nominal 60-second limit; the baseline arm was not run.
There are 881 completed result comparisons (879 returned envelopes plus two
identical exit2/not-analysed members), one partial and 6,553 not attempted.
Three parse-gap members retain seven skipped-file occurrences. Three members /
four finding occurrences remain pending cost review. The
[independent terminal accounting](https://github.com/taipei49314/estate-consolidation/commit/34e5a4a57ac9c84fd4cf5164e577edabd2242361)
closed source/runtime/raw/owned cleanup. R4 also remains consumed; a new exact
attempt or a version-specific acceptance of known cost and the 6,554 incomplete
comparisons needs a separate explicit Nelson decision. None is recorded here.

The first actual required R29 run is separately admitted/accounted as EC T-615,
`r29-v091-r2`, from reviewed harness `2e3f30861e623d6f971d5cc4e96e4b79988f8aba`,
manifest `edadaf48f142f9d311f3518101e9841b369aab4b3f130265b3af7036baa5f7e7`.
Root admitted that exact first run under this publication instruction and the
standing fixed R29 step; Nelson did not type that harness hash or six-hour
technical budget. It uses true public v0.9.0 `d6eda4f6` against fixed candidate
`198c3ab0`, the original two sets of 1,800, 7,200 CLI calls, fixed local Linux
Docker image, four CPUs/six GiB and six hours including closure. Earlier R29
r1 was a proposal, never executed. No #419 grant is reused.

That R29 completed all 3,600 members/7,200 CLI calls. Its original launcher
finished at 2026-10-24T11:29:27.392879Z, duration6,797.89 seconds. Independent
read-only audit verified all 11,215 inner commands, 40,916 session files,
source/runtime before/after, eight native lifecycle commands and exact owned
container removal. Python standard: 1,752 pass/pass,48 block/block; JS/TS:
1,759 pass/pass,39 block/block,two error/error. Both payload/raw difference
counts and the mandatory movement-review list are zero. The two errors are
recorded-only, not analysed PASS. These are fixed in-sample counts, not an FP
rate. The empty list was delivered to Nelson in this conversation; no separate
written acceptance quote is invented. Final release source/version-only
equivalence remains to be checked, along with independent #419 and release gates.

For engineering PR563 `5338e689`→`e462b323`, Nelson separately selected:

> 核可精確例外與所列風險，窗口內停止其他合併／規則編輯

This followed actual Windows/Python3.11.9 full-suite/3×283/inventory/verdict
diagnostics and independent original-raw review. It accepts the exact24 HIGH
test-oracle migrations and the named temporary User/pull_request operation,
not a false required-check PASS. EC T-617 recorded the once. The sole actor PUT
returned HTTP403, "Resource not accessible by personal access token", and no
merge was attempted. Main cleanup, watchdog observations and fresh native
readback retained the full original ruleset, bypass=[]/never, PR open and main
`5338e689`. That API once is consumed; semantic acceptance does not revive it.
The separate T-618 browser once was then consumed when first Save prompted
Confirm access; root cancelled and did not attempt a merge. Bounded cleanup
and independent fresh native readbacks observed the full original ruleset,
empty bypass/never, open PR563 and unchanged main, without proving every unseen
transient state. Its [terminal accounting](https://github.com/taipei49314/estate-consolidation/commit/da118ad8713648dc5f2687092c06bfdd1ac5826b)
is retained. Nelson later completed authentication; an unchanged-form auth-only
Save displayed "No changes have been made" and an empty bypass list. That
capability prerequisite did not itself authorize a new actor-add/merge window.
T-617/T-618 remain consumed and their original records are preserved.

Nelson separately approved the new browser r2 window under EC T-619. Its sole
merge PUT returned a successful acknowledgement at 2026-10-24T13:11:06Z for
`865d3fcafbe69cf67e3e9e9789038e27b4b02809`. The original helper nevertheless
retains its uncertain outcome: the PR reported merged/closed while
`merge_commit_sha` was absent. No helper PASS or retry is invented. Root removed
only the admitted temporary actor through the UI. One native GET within the
60-second cleanup window observed the full original ruleset, empty bypass and
`current_user_can_bypass=never`. Independent fresh readback later confirmed the
acknowledged commit, parents `5338e689`/`e462b323`, tree
`33740a7ac8c32624fd340d8c338db70de507af6c`, main at that commit, merged/closed
PR563 and two complete baseline/empty/never observations. These close the
engineering merge and maintenance window without rewriting the original
helper's uncertainty or making an unobserved-continuity guarantee. The exact24
semantic acceptance persists; this does not accept a different release PR's
dogfood, platform evidence or PyPI deployment.

With engineering merged, fix this version's final source before fresh native
capture, collection and platform evidence. The completed R29 remains tied to
`198c3ab0`; reuse requires the recorded sole-version-literal engine equivalence,
not an assumed match. The prepared six Windows/Linux legs do not change the
bridge's Windows3.11-only receipt scope or its exact eight-platform absence
record. Even after six real legs, the three missing macOS legs and unexecuted
strict nine-leg byte comparison need a precise release-specific decision;
neither acceptance nor execution is claimed by preparation.

Nelson alone approves the `pypi` environment deployment. The source/distribution
checks and actual GitHub assets must succeed first. Public GitHub/PyPI downloads
and fresh visitors precede reviewed advertised/README/Action pin promotion;
baseline rotation remains separate. Downstream repository re-pins are outside
this version's publication work unless separately authorized.

## Test execution route (2026-10-23)

CheckWash tests, including release validation, use LAPTOP-01AGNPJU
under the maintainer's standing decision. The later
[PJU primary policy, T-610](https://github.com/taipei49314/estate-consolidation/blob/103c52abd38eb87c13980aa7cf6f0db4412e53ac/POLICY.md)
also permits capable pool hosts after connectivity is restored. Nelson has
confirmed the current outage and stopped connection investigation; do not poll
the pool. See [testing on PJU](testing-on-pju.md).
This supersedes earlier venue wording only; source/tag identity, exact-head
evidence, distribution inventory, required checks, one-time publication
authorization and the human PyPI deployment approval remain required.

Remote workflows containing product tests remain disabled, with one
exception: the [hosted release verification](#hosted-release-verification),
which each release runs once, as two dispatched checkpoints, on
GitHub-hosted macOS and Linux, under EC POLICY
`checkwash-release-hosted-verification-20261111`. Since D-209 (2026-11-13),
ruleset `22032046` requires the `checkwash` context (GitHub Actions App
`15368`), published via compact receipts on ordinary PRs, while the
[PJU receipt bridge](pju-receipt-bridge.md) legacy packet mode and the release
bridge's `pr` stage continue to publish all four `B.CONTEXTS` checks.
The [PJU release handoff](pju-release-handoff.md) implements separate PR, main,
tag, release-event and public-visitor subjects, local execution receipts, deep
verification and credentialed publication. Its native end-to-end validation is
pending; source implementation alone proves no dispatch, check or upload.
Only after ordinary reviewed merge may the rewritten metadata/publisher-only
`release.yml` be enabled. Do not enable its former hosted product-test graph.
Actual native dispatch/event identities and stage checks accompany PJU raw
evidence. Manual main/tag captures are not push CI runs. Missing evidence
blocks merging, tagging and publication; do not bypass checks or claim an
unexecuted platform. A release-specific missing-platform acceptance remains a
separate maintainer decision; this route does not amend the standing matrix or
byte-comparison contract. Historical records retain their actual venues.

The remediation candidate of D-055 shipped as v0.3.0 on 2026-09-07 — the
minor release its fingerprint and machine-interface break required
([upgrade notes](remediation-upgrade.md)). The promotion of the verified
fixed Action SHA under the one-release trust lag was a separate, later step:
v0.3.1 (2026-09-07) advanced the recommended pin to v0.3.0 (D-057) and v0.3.2
advanced it to v0.3.1 (D-058). The exact ledger-cleanup review is still a
separate governance change (D-055).

## Candidate, published source and delivered artifacts

Ordinary development runs the complete `pytest` collection, including the
performance gate, package/zipapp tests, and owned positive and negative tests
of `tools/verify_published_source.py`. The candidate package version remains
in `pyproject.toml` and `src/checkwash/__init__.py`. A development success is
not a receipt that the candidate is publicly installed.

`release/advertised.toml` separately names the actual public CLI release, its
peeled commit, native tag object and public zipapp bytes. README CLI install
commands follow this manifest. The unconditional `install-from-tag` job checks
that real remote tag in a clean checkout, installs it through the public Git
URL, verifies the installed commit and version, runs its demo and check, and
checks the public download's size and SHA256. A missing tag/download, a wrong
identity or any failed command makes that job fail. Candidate changes do not
silently advance the advertised release. Public capability claims cite the
versioned release guide; unreleased behavior is labelled as development work.

On an actual tag push, `published-source` also validates and installs the
event's own tag, independently of the advertised pointer. The source validator
requires the exact event commit and real remote/native tag identity, compares
`src/`, `pyproject.toml`, all of `action/` (including runtime Python drivers),
and `.pre-commit-hooks.yaml`, and rejects dirty public surfaces. Every Git
command must succeed. Source, tree, tag object and peeled commit are retained
in the receipt. Owned temporary Git repositories exercise these same checks in
ordinary CI; a local/private synthetic tag is never evidence of publication.
From v0.12.0 (D-200) the tag points at the release's Action commit A, so this
validator's receipt, here and in the PJU tag stages, proves that the tag and A
agree. It no longer binds the tag to the release merge M that the
distributions are built from: scheme S's one-line relation from A to M and
the release bridge's native reads of M and R carry that binding. This hosted
job is disabled, and on a v0.12.0 or later tag push it would bind A only.

The current release workflow captures its real `release: published` event.
A fresh PJU collection after that event repeats native source/visitor
validation, the full suite, source/installed-wheel/actual-pyz qualification,
twine and all three `tools/release_inventory.py` checks. Inventories bind
source and qualification receipts to every wheel, sdist and pyz member and
artifact digest. An owner-admitted manual publication dispatch verifies the
immutable packet and native parent checks, then publishes its stage check.
`publish-assets` depends on both successful verification and that check;
existing different asset bytes stop it. `pypi` depends on successful asset
publication and rechecks actual GitHub bytes after Nelson personally approves
the protected deployment. It also requires `PYPI_ENABLED`. The manual
publisher binds the captured real release event; it cannot invent one.
The release workflow's hosted jobs inspect data and publish reviewed bytes;
they execute no candidate product, installer, test or Action code.
Diagnostic evidence is not a distribution upload or proof of external
delivery. The one hosted workflow that executes candidate code,
`release-hosted.yml` ([below](#hosted-release-verification)), runs only when
dispatched, holds `contents: read` only, rebuilds none of the published
files and publishes no asset or check run of its own, only workflow
artifacts.

## Main first, then the tag

This procedure still requires explicit one-time authorization for the exact
version. Preparation of a candidate or of these workflows is not that grant.
Tests, qualification, validation builds and public visitor execution use PJU
under the standing route above. A source edit alone is not a passing receipt.

1. Prepare the authorized candidate version, source changes, release notes and
   limits. Keep README public install commands and `release/advertised.toml`
   on the last verified public release until the new release is publicly
   verified. Label candidate capability separately. Since 2026-10-14 the
   README's Action recommendation advances to this release once it is
   publicly verified (step 8), not one release later; from v0.11.0 it names
   the release's Action commit (scheme S, below). The version bump is made in
   the release PR only, and these changes are its content commit A, in which
   `doctor`'s two Action pin lines, `_PREVIOUS_ACTION_PIN` and
   `_OWN_ACTION_PIN`, both equal the README's Action pin. Main is frozen from
   A until the release merge: merge every other PR first.
2. Open one release PR. Its last commit is R, which
   `tools/own_action_pin.py write` stages on A (scheme S, below), and nothing
   may follow R: no commit, no GitHub **Update branch** and no receipt,
   lifecycle or fixed-corpus record commit. Receipt and lifecycle records
   go in the step-8 follow-up; the fixed-corpus comparison's records go in
   A, before R is written, or in that follow-up (D-196). Run `tools/own_action_pin.py check --stage pr` before
   collecting. Require the final exact head R's PJU full development CI,
   source/wheel/pyz qualification and inventory, real current-advertised
   visitor checks, and `verdict gate` success. The release PR's required
   checks are published only through the release bridge's `pr` stage; the
   ordinary receipt bridge refuses a head whose version differs from the
   advertised one. If the head must change, drop R, make the change and
   write R again (scheme S, below), then obtain new evidence for the new
   head. Retain the actual checkout SHA and tree, since PR merge-checkout
   evidence and PR-head evidence have different subjects.
3. Merge through the normal required checks, with a merge commit only and the
   PR up to date with main, so the merge commit M has the base as its first
   parent, R as its second, and R's tree. Squash and rebase are refused; the
   scheme-S section below gives the recovery. Record M and compare its tree
   with the qualified head. Require the exact merge commit's native main
   capture, fresh PJU CI/qualification, visitor and `verdict gate` receipts,
   and successful main stage check before creating a public tag. Missing,
   failed or cancelled required evidence stops publication; neither a local
   tag nor an expected red replaces it. As soon as M is on main, dispatch the
   hosted release verification's `source-at-M` checkpoint
   ([below](#hosted-release-verification)); it runs beside the main stage's
   collection.
4. At that commit, `[baseline]` in `tests/verdict_gate/baseline.toml` still pins
   the previous published release required by the tag gate: the highest other
   published stable GitHub Release whose native tag is merged into the commit,
   with its exact peeled commit and actual pinned public pyz. A bare tag is
   retained as a tag, not treated as published software. The
   [native publication identity check](published-release-baseline.md) retains
   complete public catalog and native tag/ancestry evidence and refreshes it
   independently in the publisher. Missing or bad assets on a higher published
   Release block the old baseline; they never remove that Release from selection.
   Do not rotate the baseline to obtain a green release verdict.
5. Only under the explicit publication grant, once the fixed-corpus
   comparison (below) has run and the owner has reviewed every commit it
   lists, or the grant waives it, and once the hosted release
   verification's `source-at-M` checkpoint has passed at M, or Nelson has
   accepted its `NOT_RUN` for this version in his own words
   ([below](#hosted-release-verification)), make the final annotated tag and
   push only that tag. From v0.12.0 (D-200) the tag points at the release's Action
   commit A = `M^2^1`, not at the qualified merge commit M, and its message
   names M on exactly one line, `Release-Merge: <M>`, with no `Source:` or
   `Tree:` line that a reader could take for the tag's commit.
   `tools/own_action_pin.py tag --head <M> --base <base>` prints the
   command. Before the push,
   `tools/own_action_pin.py check --stage tag --head <M> --base <base> --main-report <report> --trusted <ref>`
   checks the local tag, with the main stage's published report and the
   chain's trusted ref:
   1. the tag object is named for the release and points at A itself, not
      at another tag, and A is `M^2^1` with scheme S's one-line relation
      (the rule below);
   2. its message names M, M is the main report's verified head and the
      remote's `refs/heads/main`: a test-merge commit GitHub makes for an
      open pull request also has A as its `^2^1`;
   3. A's `.github/workflows/release.yml`, `tools/pju_release_bridge.py`
      and the helpers they load or audit are the trusted ref's bytes, since
      the release-event capture runs them from A.

   Up to v0.11.x the tag is made on M, after
   `tools/own_action_pin.py check --stage tag --head <M> --base <base>` on M.
   From v0.11.0 the comparison may run on A, or on any commit whose `src/`
   tree differs from M's only in the version string and `doctor`'s own pin
   line (D-196, below). The tag stage applies the rule unconditionally, and a
   failure there cannot be fixed by moving the tag. No ruleset is unlocked or
   restored any more (2026-10-14, below); the grant is what permits the push.
   Never move or delete an existing public tag to fix a failed check.
6. Require that tag's own native annotated identity, actual tag visitor,
   fresh PJU full CI/qualification, `verdict gate` receipts and successful tag
   stage check, all bound to the release commit M, which stays the head of
   the tag and later stages. From v0.12.0 the bridge requires the tag to point
   at A = `M^2^1`, read from GitHub's own commit objects, and its message to
   name M, and the tag source receipt and the tag visitor bind A, on a
   separate checkout of A (`--tag-source`). Up to v0.11.x the tag points at M.
   Record native capture/run IDs and attempts. Failure leaves the tag public
   and the release stopped; the maintainer decides the remedy. README still
   advertises the previously verified release rather than prematurely
   offering this incomplete target.
7. Publish the authorized GitHub Release only after those receipts exist.
   Its real published event is captured first. The capture runs at the
   commit the tag points to; from v0.12.0 that is A, and it reads M from the
   tag's message, checks that `M^2^1` is A and takes M as the head (D-200).
   Prepare fresh post-event PJU
   source, suite, visitor, qualification and inventory evidence, together with
   the exact version/source authorization and any concrete missing-platform
   acceptance. Admit its immutable packet through the manual publisher.
   `publish-assets` waits for `verify-pju-release` and
   `publish-pju-stage-check`; `pypi` then waits for `publish-assets` and the
   protected environment's required reviewer. Nelson approves the deployment
   on that run's GitHub page under **Review deployments**, after checking its
   authorized tag, release-event evidence and successful asset publication.
   Once `publish-assets` has attached the files, and before Nelson is asked
   to approve, dispatch the hosted release verification's
   `published-artifacts` checkpoint on them and give him its result with
   the question. Do not ask while that checkpoint has failed, or has not run
   and Nelson has not accepted that for this version
   ([below](#hosted-release-verification)).
   The job rechecks the actual assets before exporting the wheel/sdist for
   PyPI. An agent session cannot approve the deployment. A rejected or expired
   approval leaves the Release without a PyPI version; the maintainer decides
   the remedy. Job success alone does not establish external delivery.
8. Download the actual GitHub/PyPI assets, compare identities and bytes, and
   execute the actual public visitor installation through the sanctioned path.
   Record source, native tag, distribution digests, complete run identities
   (including the release run whose `pypi` deployment was approved and both
   runs of the hosted release verification), result and limitations in the
   publication record. Advance the advertised manifest, the matching README
   CLI pins and the README Action pin to this release in a reviewed
   follow-up only once these checks pass and neither hosted checkpoint
   failed. Failed historical receipts
   remain failed. From v0.11.0 the follow-up moves these to the release's
   Action commit A, which the publication record names: the
   README Action pin and its `# vX.Y.Z` annotation,
   `.github/workflows/checkwash.yml`, `doctor`'s `_PREVIOUS_ACTION_PIN` (its
   `_OWN_ACTION_PIN` is already A), `ACTION_SHA` in
   `tools/pju_receipt_bridge.py` and `tools/replay_pju_action.py`,
   SECURITY.md's current pin and the two pin literals in
   `tests/test_doctor.py`; and, when `action/action.yml` changed,
   `ACTION_YAML_SHA256` in `tools/replay_pju_action.py`.
   `release/advertised.toml` advances to the tag with `commit` the tag's
   peeled commit. From v0.12.0 (D-200) that is A, so the README Action pin,
   the advertised commit and the commit the tag points to are one commit,
   and action/README's current verification of the checkwash pin becomes the
   `git ls-remote https://github.com/taipei49314/checkwash.git 'refs/tags/vX.Y.Z^{}'`
   line, with the concrete tag; v0.11.0's clone, `rev-parse` and `diff`
   lines stay as the verification of the v0.11.0 pin. For v0.11.0 A was
   `v0.11.0^2^1` and the advertised commit M: action/README's verification
   block moved to the clone,
   `git -C checkwash rev-parse 'vX.Y.Z^2^1'` and
   `git -C checkwash diff 'vX.Y.Z^2^1' vX.Y.Z` lines, with the concrete tag,
   and the v0.10.0 `ls-remote` line became the verification for pins up to
   v0.10.0 (the checkout and setup-python lines stay). The
   follow-up also carries the release PR's receipt and lifecycle records
   and any fixed-corpus records not already in the release PR (D-196). It
   is the next merge after the release, by procedure: until it
   merges, main's version differs from the advertised one, and the ordinary
   receipt bridge refuses any other PR once that PR takes main, which the
   ruleset's strict up-to-date policy requires.
9. Separately rotate the verdict baseline after publication. `[baseline]`
   pins the new tag/version/commit and its actual pyz size/SHA256;
   `baseline_blocked` and `[t3.cases]` follow the gate's recorded proposal.
   `commit` is the tag's peeled commit. From v0.12.0 that is A, and the gate
   and the bridge bind the pyz, built from M, to A's `src/checkwash` with
   `doctor.py`'s own Action pin line set to A, provided A's two pin lines are
   equal (D-200).
   `[canary]` keeps its v0.4.2 to v0.5.0 pair unless separately reviewed.
   Protected `tests/gates/verdict_gate_accepted.toml` and `DECISIONS.md` still
   need the maintainer's exact disposition; remove only the stale entries
   actually named by the rotation run. This remains separate from Action pin
   promotion and downstream re-pins. While hosted test workflows are
   disabled, the gate runs on PJU: a proposal run on the pins commit, then
   the rotation pull request's own release-stage `pr` receipt
   (`tools/collect_pju_release.py`), which downloads the public pyz again and
   runs the full gate with the rotated pins; an ordinary PR receipt does not
   run the gate (#575, #586).

Preparation for 1.0 stops before steps 5–9. The readiness report distinguishes
implemented publication checks from future execution against public objects
that do not yet exist. No preparation receipt claims a v1.0.0 public download
or visitor result.

### The release's own Action pin (scheme S, D-194)

A release cannot embed its own commit SHA. From v0.11.0 a release's `doctor`
accepts two exact Action commits, both in its own source:
`_PREVIOUS_ACTION_PIN`, the Action pin the README recommended when the release
was prepared, and `_OWN_ACTION_PIN`, the release's own Action commit A. Each is
one line at column 0, `_NAME = "<40 lowercase hex>"`, with no trailing
comment; the release tools read that shape. After publication the README
recommends A. For v0.11.0 that is `v0.11.0^2^1`, not the commit the tag
points to ([D-194](../DECISIONS-archive-4.md)); from v0.12.0 the tag points
at A ([D-200](../DECISIONS-archive-5.md), below).

- **A, the content commit.** The version bump, release notes and every other
  change of the release PR, with both pin lines equal to the README's Action
  pin (step 1); `write` refuses, and the release bridge rejects, an A whose
  two lines differ. A may be a merge commit, such as an **Update branch**
  merge made before R.
- **R, the last commit.** On a clean checkout of A, run
  `python tools/own_action_pin.py write`. It sets only `_OWN_ACTION_PIN` to A,
  stages it, checks that exactly `src/checkwash/doctor.py` is staged and
  prints the `git commit` command; commit with it, hooks included. It refuses,
  exit 2 with nothing changed, a checkout with any change or untracked file, a
  `doctor.py` that the release bridge's pin reader refuses (below), a HEAD at
  the advertised version, a HEAD that is already an R, a HEAD whose own pin
  differs from its previous pin, and a worktree `doctor.py` whose bytes
  differ from HEAD's blob, line endings included. If `git add` or the
  staged-content check fails after the rewrite, for example on a stale
  `.git/index.lock`, it restores `doctor.py` and its index entry, then exits 2.
- **Nothing follows R.** No commit, no GitHub **Update branch** and no
  receipt, lifecycle or fixed-corpus record commit: those records go in the
  step-8 follow-up, or, for the fixed-corpus records, in A before R is
  written (D-196). A commit after R voids R and every PR-stage receipt
  collected on it, and `write` refuses that head, which keeps R's own line.
  To change the release PR after R, drop R: reset the PR branch to R's
  parent (`git reset --hard R^1` and a force push), make the change as one
  or more content commits (merging main, for an update), write R again on
  the last of them and collect again.
- **Main is frozen** from A until the release merge. Merge the README
  restructure, fixes and every other PR before A.
- **Merge commit only**, with the PR up to date with main: M's first parent is
  the base, its second is R, and its tree is R's. A squash or a rebase leaves
  A off main, and the `main` stage refuses it.
- **After an accidental squash or rebase merge**, which leaves R's own line
  on main's tip S, open a follow-up PR from S whose first commit sets
  `doctor`'s own line back to the previous pin and whose last commit is R,
  written by `write` on it; collect it through the release bridge's `pr`
  stage, merge it with a merge commit, and run the fixed-corpus comparison
  again, since R's own line changed. The reset commit is then the release's
  Action commit.
- **A fix after the release merge**, before the tag, follows the same
  pattern on main's tip: a PR whose first commit sets the own line back to
  the previous pin, then the fix, and whose last commit is R, written on the
  last content commit, which becomes the release's Action commit. Collect it
  through the release bridge's `pr` stage, merge it with a merge commit and
  run the fixed-corpus comparison again. An ordinary PR cannot carry the
  fix: its version differs from the advertised one.
- **To abandon the release**, a PR reverts the version to the advertised
  release's and `doctor`'s own line to the previous pin; the ordinary
  receipt bridge accepts that head.
- **Required checks only through the release bridge.** The release PR's four
  required checks and `PJU release evidence (pr)` come from the release
  bridge's `pr` stage. The ordinary receipt bridge refuses a head whose
  `[project]` version differs from `release/advertised.toml`'s, and a head
  whose `doctor` own pin differs from its previous pin.
- **What is not enforced.** That main stays frozen from A and that the
  step-8 follow-up is the next merge are documented procedure. Between A and
  the release merge nothing stops another PR, whose version equals the
  advertised one, from merging; the release PR must then take main, which
  voids R. After the release merge, the ruleset's strict up-to-date policy
  makes a stale PR take main first, and the ordinary receipt bridge then
  refuses it. That refusal holds only for receipts verified at a trusted ref
  that contains D-194, so from the D-194 merge on, ordinary receipts are
  dispatched only from main, and the pre-D-194 `review/collector-*-010`
  refs are not used for receipts.
- **R29 and the targeted uvloop diagnostic.** Since D-196 the candidate
  rule (below) accepts a `src/` tree that differs from the tag's only in the
  version string and in `doctor`'s `_OWN_ACTION_PIN` line, which `check`
  never reads (`test_check_never_imports_doctor`). So from v0.11.0 the
  fixed-corpus comparison and the targeted uvloop diagnostic may run on A,
  or on an earlier freeze that differs from the tag's `src/` only in those
  two lines, and their records (the run identities, the list, the owner's
  review, the release guide's R29 and JS/TS paragraph and the JS/TS results
  record) can go in the release PR's content before R is written. Records
  written after R go in the step-8 follow-up. The owner still reviews the
  list before the tag, and any other `src/` change after the comparison
  runs it again.
- **The Action replay.** Every release stage replays the Action at its head,
  R at `pr` and then M, which has R's tree; none replays it at A. That the
  Action at A is the release's rests on the one-line diff and
  `test_check_never_imports_doctor` (D-194).
- **Local checks**, advisory and not evidence: before collecting,
  `python tools/own_action_pin.py check --stage pr --head <R> --base <base>`;
  before tagging, up to v0.11.x `check --stage tag --head <M> --base <base>`,
  and from v0.12.0 `tag --head <M> --base <base>`, which runs the same rule
  and prints the tag command, then, after the local tag is made and before
  it is pushed, `check --stage tag` with `--main-report` and `--trusted`,
  which it requires from v0.12.0 (step 5). The tag
  stage applies the rule unconditionally, while at `main` it is skipped, and
  `check` only warns, when M's version equals its advertised version and its
  base's. The announced pin defaults to `ACTION_SHA` in
  `tools/pju_receipt_bridge.py`. Before each dispatch, also dry-run the
  verifier against the real receipt, as for v0.10.0.
- **From step 8 on.** Once step 8 moved the Action pin to v0.11.0's A, the
  pin differed from the advertised commit, that release's tag commit M, and
  from the verdict-baseline commit, also a tag commit: the previous
  release's until step 9 rotated it. This held for every later release-stage
  collection, from the step-9 rotation pull request's `pr` receipt (#586 for
  0.11.0) to the next release's stages, 0.12.0's included.
  `tools/collect_pju_release.py` falls back to the pinned Action checkout
  for `--advertised-source` and `--verdict-baseline-source`, so each such
  collection must pass separate checkouts at those commits; otherwise it
  stops on the checkout mismatch, after the full suite. The maintainer's
  local stage scripts were changed after 0.11.0's step 8: they pin the
  Action checkout at A and can add a checkout of the release commit for both
  sources. From v0.12.0 (D-200) the tag points at A, so after 0.12.0's step 8
  the Action pin and the advertised commit are the same commit, and after
  its step 9 the baseline commit is too: the fallback serves again. Every
  `tag`, `release-event` and `public-visitor` collection from v0.12.0 also
  passes `--tag-source`, a checkout of that release's own A, which the
  Action checkout is not until step 8; the local stage scripts
  (`prepare-stage.sh`, `run-stage.sh`) must add it.

What the release bridge checks (`validate_own_action_pin`, after the
previous-stage link and before the product evidence; the report records
`own_action_pin`):

- It applies at `pr` and `main` unless the head's `[project]` version equals
  both the `[release]` version of `release/advertised.toml` at that head and
  the base's `[project]` version, and always at `tag`, `release-event` and
  `public-visitor`; a version that cannot be read fails closed. So a release
  PR that also moves `release/advertised.toml` still needs R, and the rule
  cannot re-verify a release before v0.11.0.
- `doctor.py`'s two pin lines are read as text and checked against the
  parsed module, which is never executed: no carriage return or form feed;
  UTF-8 as import reads it, with no other PEP 263 declaration and no
  byte-order mark; each name bound once, by a module-level assignment on its
  own line; no other binding or mention of either name (a `def`, class,
  argument, import alias, `global`, attribute, keyword or string, or
  `import *`); and no dynamic reach into the namespace (`exec`, `eval`,
  `compile`, `globals`, `locals`, `vars`, `setattr`, `delattr`, `__import__`,
  `__dict__`, `importlib` or `builtins`). `src/checkwash/` holds no other
  `doctor` module, such as a `doctor/` package that import would take
  instead. A `doctor.py` that does not parse is refused.
- `doctor`'s previous pin is the announced pin, the trusted ref's
  `ACTION_SHA`, and every `taipei49314/checkwash/action@` reference in
  README.md, in any case and read as its whole token, is exactly that pin, so
  `@<pin>^{}` or `@<pin>-x` fails.
- At `pr` the head is R. Later, the head is a two-parent merge of the base and
  R with R's tree, R is the verified PR head at `main`, and GitHub's own
  commit object lists the parents in that order.
- R has one parent, A, which is the own pin and differs from the previous
  pin. A is clean: its `doctor` holds the previous pin on both lines. From A
  to the head only `src/checkwash/doctor.py` changes, mode 100644, in
  exactly the own line, from the previous pin to A; the diff passes
  `--ignore-submodules=none`, so the checkout's `.gitmodules` cannot hide a
  gitlink change.
- A shallow clone or a missing parent fails closed.

The rule binds the pin text, its single static binding and a single
`doctor` module. `doctor`'s other logic, such as `_ACCEPTED` and the checks
that use it, and code in other modules that could change `doctor` at
import, are the release PR's reviewed content. The ordinary receipt bridge
reads the pin lines the same way.

Users verify the v0.11.0 pin in a clone: `git -C checkwash rev-parse 'v0.11.0^2^1'`
gives A, and `git -C checkwash diff 'v0.11.0^2^1' v0.11.0` shows the one
`doctor` line ([Action reference](../action/README.md#public-pin-and-upgrade)).
Pin updaters that follow the `# v0.11.0` comment, such as Dependabot and
Renovate, will propose the tag's commit, which `doctor` rejects (inferred from
their documentation, not run); Nelson accepted that with documentation
(D-194). For the same reason zizmor's `ref-version-mismatch` audit (1.14.0
and later) can report the README pin's comment, and its pedantic
`stale-action-refs` the untagged commit (inferred, not run); Nelson accepted
that with documentation for 0.11 (D-196).

**From v0.12.0 the tag points at A (D-200).** Nelson approved this for 0.12
in D-196, so that pin updaters, zizmor and `git ls-remote` see the README pin
as the tag's commit (inferred from those tools' documentation, not run).
Scheme S does not change: A, R, the merge commit only, and M with R's tree.
The distributions are still built from M, and the `main`, `tag`,
`release-event` and `public-visitor` subjects are still M. One version
boundary applies everywhere: a tag at or above v0.12.0 follows the rule
below, and a tag up to v0.11.x keeps the rule above. No tool accepts either.

- *The tag.* An annotated tag on A whose message holds exactly one line
  `Release-Merge: <M>`, made with the command `tools/own_action_pin.py tag`
  prints and checked before the push by `check --stage tag` (step 5).
- *The release bridge.* At `tag` and later it reads M's and R's commit
  objects from GitHub and requires the tag to peel to A = `M^2^1` and its
  message to name M; at `release-event` the capture run's workflow commit
  must be A. The release-event capture reads M from the tag's message,
  checks that `M^2^1` is the event's commit and takes M as the head; it reads
  only the tag and commit endpoints it already used. Whether M is the real
  release merge, the chain decides: the tag stage's head, the main stage's
  report, `refs/heads/main` and the merged pull request. The tag source
  receipt and the tag visitor bind A.
- *The collector.* At `tag` and later the local annotated tag must point at
  `M^2^1` and name M, and the tag source receipt runs on `--tag-source`, a
  clean checkout of A with the tag fetched, since
  `tools/verify_published_source.py` requires the source commit to be the
  checked-out one. Preflight checks that checkout, clean at A and holding
  the subject's tag object, before the suite and the builds run, and the
  stage steps compare it again after them. Its receipt then proves that the
  tag and A
  agree, no longer that the tag and the build commit M agree: the one-line
  relation of scheme S and the bridge's native reads bind A to M.
- *The verdict gate.* On a tag run, HEAD is M, the tag points at `HEAD^2^1`,
  and its message names HEAD. From a v0.12.0 or later baseline pin, whose
  commit is the tag's A, the pyz's `checkwash/*` members must equal A's
  `src/checkwash` with `doctor.py`'s own Action pin line set to A, and only
  when A's two pin lines are equal: what R does, and what the release bridge
  verified when M's tree was R's (option A of the design). `release/advertised.toml`
  keeps its format and meaning: `commit` is the tag's commit, A from v0.12.0.
- *A CLI installed from the tag.* It is A's, whose `doctor` holds the
  previous pin on both lines, so it rejects that release's own pin. The
  README installs the CLI only from PyPI and the pyz, which are built from M
  (the option Nelson chose, 「甲：拿掉那行（建議）」, D-200), and
  KNOWN-ISSUES-next says so.
- *What has not run.* The new path has run only on owned synthetic chains
  and owned native metadata. Its first real tag and release event is
  v0.12.0's, and a failure after the push may cost a v0.12.1. Before the
  push only `check --stage tag` can run: the collector's tag stage starts
  from the captured subject, and the verdict gate's tag rule reads the
  pushed tag's public metadata.

**0.12.0 bootstrap.** The 0.12.0 chain is verified from the trusted ref
`review/collector-d-012-20261107`, `e27eec6b2e56a05be33ce8b45f398482740d234b`,
cut on 2026-11-07 from main after #591 merged (D-200 merged earlier, in
#589). It is the trusted collector, and the trusted workflow for every
dispatched run. No release tool changes between that ref and the release
pull request's A. The release-event capture runs
`release.yml` and the release bridge from A, so A must hold that ref's bytes
of them and of the helpers they load or audit, which `check --stage tag`
checks before the push. Its announced pin is v0.11.0's A,
`257150319fca15235185fc629d8b9c21c17166ca`.

**0.11.0 bootstrap.** The 0.11.0 chain is verified from the trusted ref
`review/collector-d-011-20261103`, `fa8a8ea0a805d08d53c32390152a7590ea727836`,
cut on 2026-11-03 from main after #583 merged (D-194 merged earlier, in
#581). It is the trusted collector, and the trusted workflow for every
dispatched run. The release-event capture, which the
`release: published` event starts, runs `release.yml` from the tag M, so M
must hold the same `release.yml` and audited helpers as that ref. Its
announced pin is v0.10.0's `100699796d942af30644738ffbcd1f1c939411c5`.

## Before the tag: the fixed-corpus comparison

A standing step since 2026-10-19 (owner ruling 2026-10-19, R29, with R27 and
R3; [#212](https://github.com/taipei49314/checkwash/issues/212)). It runs
once the candidate commit is fixed, before step 5.

- **Sets.** The previous published release (for 0.11.0, v0.10.0,
  `100699796d942af30644738ffbcd1f1c939411c5`) and the candidate each check
  two fixed in-sample sets: the
  Python `standard` set, 300 commits from each of attrs, click, flask, httpx,
  rich and starlette (D-141, arm 1), and the JS/TS set of
  [`benchmarks/javascript-replay/`](../benchmarks/javascript-replay/README.md),
  300 commits from each of six repositories. Each commit is checked against
  its first parent with `check --format json`, once per engine, as every
  JS/TS run so far did
  ([results](../benchmarks/javascript-replay/results.md)).
- **Candidate.** The commit to be tagged, or a commit whose `src/` tree
  differs from it only in the version string in `src/checkwash/__init__.py`
  (step 1), which `check --format json` prints only as
  `run.checkwash_version`, and, from v0.11.0, in `doctor`'s
  `_OWN_ACTION_PIN` line, which `check` never imports (owner ruling
  2026-11-02, D-196). So a candidate frozen before the version bump, or
  before R, still counts. If anything else in `src/` changes after the
  comparison, the comparison runs again.
- **Where.** Current EC POLICY `pju-primary-execution-20261024` (T-610)
  designates LAPTOP-01AGNPJU as the default authorized execution host,
  including this release verification. Preserve this comparison's frozen
  source, sets, individual run approval, isolation and acceptance conditions.
  Record `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`, actual runtime and original
  receipts. This supersedes the former pool-only and sweep-only exclusions.
  Capable pool evidence retains its actual pool provenance; unexecuted platforms
  remain `NOT_RUN`. The owner confirmed the pool is offline and instructed
  agents to stop connection investigation. [Current policy source](https://github.com/taipei49314/estate-consolidation/blob/103c52abd38eb87c13980aa7cf6f0db4412e53ac/POLICY.md).
- **What goes to the owner.** Every commit whose outcome moves from pass to
  block, from block to pass, or from an analysed verdict to an engine error,
  and every commit the candidate blocks that the previous release could not
  analyse. Each comes with a reading of its change. The tag waits until the
  owner has reviewed the list. There is no rate threshold, so no new block
  reaches a release without the owner seeing it, as in the v0.5.0 tag gate
  (under "The release slot").
- **Recorded only.** An engine error that becomes a pass, an error that
  stays an error, and a verdict that holds. These do not hold the tag.
- **Waiver.** Only a release's own one-time authorization can waive or
  defer this step, and it says so, as v0.8.0's did when the owner chose to
  release first and run the sweeps after publication. No standing waiver
  exists.
- **Record.** The run identities, the list and the owner's review are
  recorded with the release's authorization in this file. The release guide
  states the JS/TS result beside the Python result, labelled in-sample, with
  both engine commits, as counts of commits and never as a false-positive
  rate (SPEC §10.2 rule 1). The JS/TS result is also added to the
  [results record](../benchmarks/javascript-replay/results.md). From
  v0.11.0 they go in the release PR before R is written, or in the step-8
  follow-up (D-196).
- **What it is not.** Both sets are in-sample. The comparison shows what
  changed between two versions on commits the project knows. It is not a
  held-out or adjudicated false-positive rate
  ([known issues](KNOWN-ISSUES-next.md)).

A JS/TS round's pull request states that this step checks its JS/TS
false-positive cost at the next release, instead of citing #212.

## Hosted release verification

Each release gets one verification on GitHub-hosted macOS and Linux runners,
under EC POLICY `checkwash-release-hosted-verification-20261111` and
[D-204](../DECISIONS-archive-6.md). It has two checkpoints, each dispatched on its
own: `source-at-M` in step 3 and `published-artifacts` in step 7. The
`both` choice, which runs the two in one dispatch, is only for a version
published before the workflow existed (v0.12.0).

On 2026-11-08 Nelson adopted Claude's recommendation of a hosted macOS
check for each release (「macos採用你的建議」) and wrote
「同意每版一次 macOS 驗證，也同意對 v0.12.0 補跑一次；先把設計及 workflow 補完整」
(agreed: one macOS verification per release, and one run for v0.12.0;
complete the design and the workflow first), with the requirements D-204
quotes. On 2026-11-11, after a fresh review of the project, he chose the
option Claude had written as D-甲, one verification on macOS and Linux with
the Action run once the way the README sets it up (「是，D-甲」), answered
eight of the design's nine questions with 「都照建議」 (all as recommended)
and approved the POLICY row with 「照這樣入帳並開始」 (enter it like this
and start). A review before the row was entered found two factual errors
in it, and he approved their correction with 「照兩處更正入帳」 (enter it
with the two corrections). Claude wrote the options, the questions and this
design.

The workflow is `.github/workflows/release-hosted.yml`. The agent releasing
the version dispatches it from main with `gh workflow run` on
LAPTOP-01AGNPJU. It runs only when dispatched, holds `contents: read` only,
and rebuilds none of the published files. Its source and published-file
legs run on `macos-latest` (Apple silicon) and `ubuntu-latest`, each with
Python 3.11, 3.12 and 3.13, and each leg checks that its runner is the
system its label names.

1. **`source-at-M`**, as soon as M is on main and before the tag (step 3).
   It checks out M by its SHA and checks scheme S's shape: M has two
   parents, the second R, which has one parent A; M's tree is R's; only
   `src/checkwash/doctor.py` differs between A and M; M is on main and holds
   the version; a tag already pushed peels to A and names M. Then on each of
   the six legs it runs the whole suite with no selection, the source
   assertion-contract qualification and its inventory, and emits the fixed
   corpus. The six corpus outputs must be byte-identical and, when the
   release has a six-leg batch, equal that batch's SHA256, which the
   dispatch carries. With the batch's Windows legs, every pair of operating
   system and Python then has an output with the same hash; that is still
   not the one-run nine-leg comparison.

   In the same checkpoint, on `ubuntu-latest` with Python 3.12, the runner
   executes the composite Action at A on M's release range, from M's first
   parent to M, with the Action's default inputs and the base given. It must
   pass with exit 0, and its receipt must name that range, the version and
   the default `fail-on`, with an engine whose source digest equals that of
   A's `src/checkwash`. The Action builds and installs its engine from A's
   source and fetches its build backend from PyPI, as it does for any user.
   Five things differ from the README's job:
   - The composite is A's own `action/` directory, checked out by SHA and
     used by a local path, because a `uses:` value must be a literal and
     cannot take an expression. GitHub's resolution of
     `taipei49314/checkwash/action@<A>` is not exercised.
   - That checkout sits in a subdirectory of the subject's workspace, the
     checkout of M.
   - The run is dispatched, not triggered by a pull request, so the base is
     given.
   - The engine judges allowlist expiry as on M's commit date
     (`CHECKWASH_TODAY`), as the published-file checks do, so a later run
     for the same release cannot change the verdict.
   - The range is expected to pass, so the run does not show the Action
     blocking a change.
2. **`published-artifacts`**, once `publish-assets` has attached the
   Release's files and before Nelson is asked to approve the `pypi`
   deployment (step 7). The dispatch carries the Release ID and the three
   files' SHA256 values from the release record: the `publish-assets`
   readback (`release-assets.json`), which equals the release-event
   receipt's artifact table. The run reads the Release by its ID and
   requires exactly the wheel, the sdist and the pyz, uploaded at their
   canonical URLs, with GitHub's digests present and equal to those values.
   When the publication record or PyPI already has the version, their
   values must agree too, and the record's row for each file must name its
   SHA256. Then on each of the six legs it downloads the three files from
   their canonical URLs and checks their SHA256 again, installs the wheel
   with `--no-deps --no-index` into a fresh venv, runs the installed CLI and
   the pyz (`--version`, `demo`, and `check` of M's release range, judged as
   on the day M was committed), and runs the wheel and pyz
   assertion-contract qualification, the zipapp qualification and the
   wheel, sdist and pyz inventories against M. The sdist is checked and
   inventoried, not installed.

The two checkpoints together are the release's one hosted verification.

v0.12.0 was published before the workflow existed. One dispatch with
`both` runs the two checkpoints, Linux and the Action included, on M
`ffaf4ed86ecc2baeb8cc008487a44d8495da9177` and on the files GitHub Release
437647350 and PyPI 0.12.0 serve. Its result is supplementary evidence after
publication, not part of 0.12.0's release evidence, and is recorded with
that release in a dated paragraph ([it ran on
2026-11-11](#v0120-hosted-verification-after-publication-2026-11-11)). Its Action item runs the commit the
README's Action pin names, so a failure there is a failure of the setup the
README recommends; Claude reports it to Nelson, who decides about the pin.

**Records.** The run ID and attempt; for each leg the runner label, image
and version, the operating system version and architecture, and the
Python; M, R, A and the tag object; each leg's test cases, subtests and
skips with their reasons; the conclusion of each step; each qualification
and inventory result; the corpus SHA256s; the Action's receipt; and each
file's size and SHA256 go in the release's publication record, labelled
`HUMAN_AUTHORIZED_GITHUB_HOSTED_NOT_PJU_RECEIPT`. The run's artifacts
expire after 90 days; copy them to an `evidence/` branch before then.
GitHub attaches each job's own check run to main's tip at dispatch, which
during a release is M. Before asking Nelson about the tag, Claude reads
each leg's summary. When the release has a six-leg batch, a Linux leg's
test cases (the summary's `test_cases`; JUnit's own `tests` attribute also
counts subtests) must equal the batch's test count for the same tree, or
the checkpoint has failed; a macOS count that differs is listed with the
difference. Every skip is listed with its reason, and the ones not already
known are marked.

**What it is not.** It is hosted evidence beside the PJU receipts: not a
receipt and not a branch required status. It replaces no PJU stage,
required check or approval of Nelson's, and not the release-event
missing-platform acceptance, which still lists Linux and macOS because the
receipts hold neither. A wheel or pyz rebuilt from M is not the published
file unless its bytes are shown equal, and a check of rebuilt files is
called a rebuilt-artifact verification; separate pyz builds of one tree
differed in their bytes in every release from v0.10.0 to v0.12.0
([pyz reproducibility](#pyz-reproducibility)).

**A failure stops the release.** Not being a required status does not make
a failure ignorable. A failed job of either checkpoint on either system (a
test, a qualification, an inventory, the corpus comparison, the Action, a
file check or an identity refusal) is a hosted-verification failure of the
release, and the agent reports it to Nelson. A timing test that fails on a
hosted runner counts too; Claude reports the measured seconds. On Linux the
two perf-gate budget checks must run and pass, and on macOS they must be
skipped for their recorded reason; the leg's summary step fails otherwise.

- At `source-at-M`: no tag. The fix follows *A fix after the release merge*
  (scheme S, above), and the new M gets its own `source-at-M` run.
- At `published-artifacts`: the agent does not ask Nelson to approve the
  `pypi` deployment, and asks him to reject it, which an agent session
  cannot do. Step 8 does not move the advertised manifest, the README or
  the Action pin. The fix ships as a new version, through this whole
  procedure. The tag and the Release stay: they are not moved, deleted or
  marked prerelease, and their files are not deleted or replaced, since a
  stable-name prerelease or a missing pyz on a higher published Release
  blocks the next release's verdict gate
  ([baseline identity](published-release-baseline.md)), which takes the
  failed version as its baseline. Until a new version is advertised,
  main's version differs from the advertised one, so the ordinary receipt
  bridge refuses other pull requests; the fix release's pull request goes
  through the release bridge, and its content can carry the failure's
  records.
- The Release notes get the notice below, whose wording
  [D-204](../DECISIONS-archive-6.md) records. Editing a published Release is still
  asked of Nelson at the time, in one line; the wording is not reviewed
  again.

  > **Hosted verification failed for this release (〔macOS／Linux〕).** Its
  > published files failed the hosted verification on 〔macOS／Linux〕 (run
  > 〔id〕, 〔date〕): 〔one line〕. This version was not published to PyPI
  > and is not the version the README recommends; the fix ships as
  > v〔next〕. Details: 〔link to the RELEASING paragraph〕.

These consequences are the ones D-204 records; Nelson may decide another
remedy.

No run is repeated to obtain a pass. A run that fails for the runner,
GitHub or PyPI rather than the product, such as a lost runner, an outage,
or a cancellation by GitHub that neither a timeout nor a person caused, may
be rerun once as a whole, every job on both systems, and the record keeps
the first attempt. A timeout or crash inside a test or qualification step
counts as a failure unless its log shows such a cause. A new release of the
Action's unpinned build backend that breaks the Action's install is a
failure, not an outage: users' Actions break the same way. A run that its
own dispatch made refuse before any test, through a malformed input, a
dispatch from a branch other than main, or a dispatch before
`publish-assets` attached the files, is recorded with that reason and
dispatched again; a refusal because M, the tag, the Release or a file
differs from the record is a failure. A hosted runner that is unavailable
leaves its legs `NOT_RUN`; no self-hosted, larger or paid runner stands in,
and a result from another host is a separate line of evidence, not this
verification.

**`NOT_RUN`.** A checkpoint that was not dispatched, or any of whose legs
did not complete after that one rerun, is `NOT_RUN` for the release, with
its reason and the legs that did and did not complete. The legs that ran
are recorded as they ran; the checkpoint does not count as passed. The
release does not go past it (the tag for `source-at-M`, the request for the
PyPI approval for `published-artifacts`) unless Nelson accepts that
checkpoint's `NOT_RUN` for that version in his own words, naming the
system that did not run. The record names the version, M, the checkpoint,
the system, the reason, his words and where he gave them, as the
missing-platform acceptance does. The pre-1.0 delegation does not cover
this acceptance, and the agent does not give it for him. The Release notes
and the release guide say which checkpoint did not run, on which system;
editing a published Release is asked of Nelson at the time.

**Always `NOT_RUN` here.** Hosted Windows; Intel macOS and other macOS
versions; arm64 Linux and distributions other than `ubuntu-latest`; Python
versions outside 3.11 to 3.13; a one-run nine-leg byte comparison;
installing the sdist; installing from PyPI on these systems (the checkpoint
installs the wheel it downloads from the Release, which is the file PyPI
serves once Nelson approves it); GitHub's resolution of
`taipei49314/checkwash/action@<A>` and a pull-request trigger; the Action
blocking a change on a hosted runner; the Action on another Python, with
`comment-pr`, a non-default `fail-on` or a `python-path`; the Action on a
macOS runner; the Claude Code hooks in a real Claude Code session; and the
two perf-gate budget checks on macOS. Those two have been skipped on macOS
since 2026-10-01; D-170 kept the skip until a revisit before 1.0, and
[D-204](../DECISIONS-archive-6.md) keeps it at 1.0. checkwash has not verified those
two budgets on a Mac, and Windows and Linux timings are not evidence of
macOS performance. On Linux they run and gate.

**Not changed.** Each pull request's tests still run on PJU. `ci.yml`,
`checkwash.yml`, `assertion-qualification.yml`, `verdict-gate.yml` and the
other hosted test workflows stay disabled; `ci.yml`,
`assertion-qualification.yml` and `verdict-gate.yml` would also run at A on
a tag push. The release bridge and its missing-platform list, the required
checks, `release.yml` and `tests/gates/**` do not change. A test of the
hooks that Nelson makes himself on a borrowed Mac is a one-time
observation, recorded as his; it is not release evidence and replaces
neither checkpoint.

## 2026-10-14: the PyPI deployment reviewer replaces the tag ruleset

On 2026-10-14 the maintainer decided to replace the tag ruleset as the
release gate with a required reviewer on the `pypi` environment, and then to
remove the ruleset without waiting for 1.0 ("先換真關卡再拿掉": put the real
gate in place first, then remove the old one). The `pypi` environment now
requires the maintainer's approval (reviewer `taipei49314`; self-review
allowed; administrators cannot bypass it). The tag ruleset
`release tags: cut only at the release slot` (22162219) was then deleted. The
branch ruleset `checkwash required` is unchanged.

The ruleset could not tell an agent holding the owner's token from the owner,
so it only turned tagging into a visible three-step. Agent sessions now use a
fine-grained token without the Administration or Deployments permissions:
they cannot change rulesets or approve the `pypi` deployment. They can still
create tags and GitHub Releases, so the technical gate now sits on the
irreversible step, the PyPI upload, rather than on the tag.

The rule itself is unchanged: every version bump, tag, GitHub Release and
PyPI publication still needs the maintainer's explicit one-time authorization
for that version, recorded in this file (`AGENTS.md` rule 5). A tag or Release
made without it violates that rule even though nothing technical rejects it,
and the maintainer does not approve the `pypi` deployment of an unauthorized
release. Nothing technical stops a tag from being moved or deleted either;
public tags are still never moved or deleted. As of this change, `AGENTS.md` rule 5
still says the tag ruleset rejects `v*` creation; that guardrail sentence
changes only through the maintainer.

The v0.7.0 entry below, the grants under "The release slot", `STATE.md` and
`docs/releases/` describe the ruleset as it was then and stay unchanged.

## v0.9.0 owner decisions after the Codex sessions (2026-10-21)

On 2026-10-21 Nelson interrupted Codex session
`01a15c24-d064-7523-b3e6-23810a2c57c2`; its last turn was aborted at
08:53:11Z. He handed the release to a Claude Code session
(`53462dc3-538b-4702-a2bc-160f81f030d6`) on LAPTOP-16NUA5I8:

> codex那邊停下 你幫我收拾這個爛攤子 到0.9.0 pypi發版前叫我

He then answered four questions. Each answer was a button whose text the
assistant wrote. EC records the exact questions and option texts in
`evidence/requests/6df8ab76-6ed4-4f58-8754-fe19259409d1/human-decision.md`
at EC commit `1978e87d1e6713d6722ddc304a048aeee0f55f4a`.

1. **Sweep before release (「先 sweep 再發」).** The combined acceptance sweep
   runs before the tag, as D-141 C1 and R2 require. A stop blocks this
   release. It runs on LAPTOP-01AGNPJU under EC POLICY `checkwash-pju-sweep`
   (T-546), which also covers the `/clear` receipt that D-142 and R24 require
   before the release.
2. **R29 accepted in writing (「明文採認」).** Nelson accepts the comparison
   recorded under "Completed R29 comparison" below as v0.9.0's fixed-corpus
   comparison:
   - previous release v0.8.0 `f02b5d8a`;
   - candidate `7d173fe8`, `src/` tree
     `17c3dd82bf597daa12e1257052e3b71f3323ca95`;
   - 3,600 commits, run on 2026-10-20 in local Docker on LAPTOP-01AGNPJU;
   - evidence archive `完整原始證據.zip`, sha256
     `ef6cdf68489ac2f723c560a8046a9d5235c7998e7cdd397468128972d4de2c73`.

   The acceptance uses the last clause of EC POLICY `work-machine-local`,
   which lets the human accept a work-machine result in writing. The option
   he chose stated the list: no pass→block, no block→pass and no
   analysed→error move. With it he confirmed that he has seen the list, which
   is the owner's review this step and R55 require.

   It also covers #212's v0.8.0→RC JS/TS replay, which is the same 1,800-commit
   set.

   For v0.9.0 only, it sets aside the "Where" rule of the comparison step and
   R3's pool venue. It is not a standing exception. If `src/` changes beyond
   the version string, the comparison runs again, and its venue is decided
   then.
3. **Codex-added gates removed (「全部拿掉」).**
   - **No harness tests.** No native-Windows or WSL harness tests run (R7
     option B: read-only review plus three determinism checks). The WSL run
     `23d146c8` at LAB `9099e88c`, which Nelson accepted, stays on record as
     supporting evidence only.
   - **No EC pool chain.** EC T-577 is CANCELLED and EC PR #219 is closed.
   - **No fresh baseline reproduction.** LAB PR #18 is closed. Its
     LAPTOP-16NUA5I8 results stay unaccepted, and nothing is deleted.
   - **Nothing more runs on LAPTOP-16NUA5I8 for v0.9.0.**
   - **What the session may do.** It may push preparation commits to this
     release branch and edit PR #552's description. It does not merge, tag
     or publish a Release.
4. **tables428 not run for v0.9.0 (「這版不做」).** Two D-152 items are
   NOT_RUN for v0.9.0:
   - the #428 JS target set over the 13 histories;
   - the Jest, Vitest and Bun empty-table runs.

   #428 is judged by its own `b428`/`a428` pair in the standard, d088 and
   javascript phases. This sets aside that part of D-152 for v0.9.0 only.

**What this does not authorize.** Taking #552 out of draft, merging it,
tagging, publishing the GitHub Release and the PyPI upload all still need
v0.9.0's one-time authorization. `AGENTS.md` rule 5 and R55 require it. It is
requested together with the sweep's step-2 package; the next section records
it.

## v0.9.0 one-time publication authorization (2026-10-21)

On 2026-10-21, Nelson answered the combined sweep's step-2 package with
**「第二步核可包 G1～G4 全部照建議」** ("the step-2 package, G1 to G4, all as
recommended"). The Claude Code coordinator on LAPTOP-01AGNPJU wrote the
package. His reply matches the text of a button the assistant wrote. G4 of
that package is this release's one-time authorization (R55). It holds only
under conditions. checkwash-lab
`evidence/pju-inventory-20261021:evidence/v090-step2-approval-20261021.md`
records the whole approval.

The conditions:
- The combined sweep ends with no #419 stop (D-141 C1). The sweep is lab
  `6d49fb600b62db2f62167b780f6a251f9b540a37`, manifest sha256
  `52a451cf62e5ca9ddfbf24288299b64d97346a5b5bdf6d6bc3865b7a19332520`.
- Its three determinism checks pass, or Nelson rules on them.
- The `/clear` lifecycle receipt passes (D-142, R24).
- No stop-the-round move is left unruled.
- Nelson has approved the wording of the DECISIONS v0.9.0 entry (R54), the
  release guide and `KNOWN-ISSUES-v0.9.0.md`.

Once they hold, it covers:
- the maintainer-owned commit that carries that approved text;
- taking #552 out of draft;
- merging it with a merge commit, so that the RC `141accee` stays
  reachable, once the hosted checks of its final exact head have passed;
- once the exact merge commit's `main` push checks pass, pushing the
  annotated tag `v0.9.0` on it;
- once the tag's own checks pass, creating and publishing the GitHub Release
  with `gh`;
- the publication checks (step 8), and the follow-up that advances
  `release/advertised.toml`, the README CLI pins and the README Action pin to
  v0.9.0;
- the verdict-baseline rotation PR (step 9), whose protected changes keep
  his disposition.

It stops when the release workflow's `pypi` job is waiting. Nelson approves
that deployment himself; no agent session can.

It does not authorize another version, or the downstream re-pins of
checkwash-corpus and smallestlie. It does not authorize running anything on a
work machine beyond the combined sweep and the `/clear` receipt under EC
POLICY `checkwash-pju-sweep` (T-546). Publication and artifact verification
consume this grant.

The two Codex entries below stay as history. Their authority was scoped to
their own Codex sessions and ended with them; no later session uses it. Their
sentence "This explicit instruction supersedes the pool-only location …" was
not adopted as a standing rule. R29 stands on decision 2 above.

### Amendment after the #419 stop (2026-10-22)

Call 1 of the combined sweep fired #419's pre-registered stop: three pass →
block moves on D-088 members
([#419 comment](https://github.com/taipei49314/checkwash/issues/419#issuecomment-6329503938)).
The first condition above cannot hold as written. On 2026-10-22 Nelson
answered two decision lists. Each reply was a button whose text the assistant
wrote.
- 「K1～K3 全部照建議」: v0.9.0 ships without #419's refusal, by D-141 C1's
  revert route. Calls 2 to 4 of the sweep continue; call 5 does not run (K2).
- 「L1～L11 全部照建議」: approves the change that turns the refusal off
  (#553), its allow keys (#554) and its maintainer text (#555, D-171). It also
  approves L6, L7, L9 and L10:
  - **L10: the new candidate.** `main` (`47c74172`, with #553, #554 and #555)
    is merged into this branch with a merge commit, with no rebase or
    force-push, so that `141accee` stays reachable for the sweep. That merge
    commit, `36280924b6ebfa2ab8cbd2f242c8f5cf03ae53fa` (src tree
    `4baaee4c89dc3e7a4c6f3d069595a5ef8576025f`), is the new candidate.
    `git diff 141accee 36280924 -- src/` equals the `src/` diff of #553's
    merge, so its src differs from `17c3dd82` only by #553.
  - **L6: the sweep supplement.** It compares `141accee` with the new
    candidate on the six window-1 batches. Its acceptance line:
    - Python verdict moves are only block → pass, caused by inverse #419 P1/P2
      finding moves;
    - httpx `0296c2bb`, starlette `e396f079` and werkzeug `ab6150fa`, the
      three stop commits, must each show that move;
    - javascript must be identical;
    - anything else stops for Nelson.

    Nelson approves the supplement's freeze (lab commit, manifest sha256, the
    candidate's commit) before it runs.
  - **L9: the first condition now reads:**
    - The #419 stop is answered by D-141 C1's revert route: #553 is merged on
      `main` and in the candidate.
    - The sweep supplement holds its acceptance line (L6).
    - R29 is settled as in L7.
    - The sweep this grant names is lab `6d49fb60` (manifest `52a451cf`)
      together with that supplement. The `/clear` receipt is on the new
      candidate.

    Every other condition stands. In them, "its three determinism checks" are
    the checks of lab `6d49fb60`; the supplement's own checks fall under its
    acceptance line. In the list of what the grant covers, "the RC `141accee`
    stays reachable" now also means the new candidate.
  - **L7: R29 for the new candidate is settled without a new run.** The
    accepted comparison (decision 2 above: v0.8.0 → `7d173fe8`, whose src
    tree `17c3dd82` is also `141accee`'s, no moves) is composed with the
    supplement (`141accee` → the new candidate).
    - For v0.9.0 this replaces the reruns that decision 2 and the comparison
      step's **Candidate** bullet call for when `src/` changes after the
      comparison.
    - A verdict move from `141accee` to the new candidate on one of R29's
      3,600 members would be a v0.8.0 → candidate move once composed. As the
      comparison section above requires, it goes to Nelson before the tag.
      None is expected.
    - After the supplement runs, Nelson reviews the composed list of moves and
      accepts R29 for the new candidate in writing before the tag.
    - This rests on Nelson's written acceptance under EC POLICY
      `work-machine-local` (「要當依據須在 pool 重做，或由人類明文接受」), as
      decision 2 did. The supplement runs under EC POLICY
      `checkwash-pju-sweep` (T-546) as acceptance for #419; that row does not
      cover release verification, so the release relies on it only through L9
      and L7. It holds only if the supplement holds its acceptance line.

The release guide (`docs/releases/v0.9.0-public-launch.md`) and the R29
record (`benchmarks/release-comparison/v0.9.0.json`) still describe
`141accee` and `7d173fe8`. They are brought up to date for the new candidate
in the text Nelson approves under G4's last condition.

checkwash-lab
`evidence/pju-inventory-20261021:evidence/v090-419-off-approvals-20261022.md`
records these approvals.

### Post-sweep acceptance and wording approval (2026-10-22)

After the sweep, supplement and source readings, Nelson answered the final
A/B/C package with **「全部照建議核可，依既有 G4 授權續作」**. The answer
was an assistant-written option. The [fixed approval and complete package](https://github.com/taipei49314/checkwash-lab/blob/b5e0a4dfcc63ef9411a2399cf343098370bc52ea/evidence/v090-closeout-20261022-codex/maintainer-approval-A-B-C.md)
preserve the question, his reply, the source dispositions and the exact
wording proposals. This continuation does not reuse the ended Codex
session grants below.

- **M1:** he accepts the composed v0.8.0 → rcprime `36280924` R29 list
  `[]` on 3,600 members in writing after the supplement, retaining S6's
  unjoined-outcome assumption and lack of stderr-note comparison. The
  original R29 JSON remains unchanged; the [new supersede record](../benchmarks/release-comparison/v0.9.0-rcprime-supersede.json)
  binds this acceptance to rcprime's `4baaee4c` source tree.
- **M2:** the additional two scrapy and six pytest #419 stops are
  disposed of by K1's refusal-off route, like call 1's three. The
  supplement reverses exactly all eleven predicted stop verdicts.
- **M5:** the blocking findings on aiohttp `247b3238` and `c74d7e98`
  are accepted as false positives. `02558d38` is accepted as a justified
  test-data-size reduction, retaining its real 64 MiB → 2 MiB stress
  coverage loss; it is not called coverage-equivalent or a third proven FP.
- He approves D-172, the guide, versioned known issues and #416 row 162,
  its exact additive mapping to the existing end-to-end test, and the
  corresponding derived FAILURES synchronization. M4 and M6 source
  readings are complete; the census's 87 unanalysed rows and 15 conftest
  parse-warning rows remain disclosed, with no separate new human gate.

The human-typed rcprime `/clear` receipt at lab `223598f9`, manifest
`33b55dba…`, passed c1–c8. The declared global-key housekeeping was then
completed by Nelson and confirmed read-only. The #416 historical
wrong-blob reproduction at lab `6d49fb60`, manifest `c553cf82…`, completed
all eight declared CLI calls and reproduced root block/subdirectory pass
on both old engines and both modes. [Fixed closeout receipts](https://github.com/taipei49314/checkwash-lab/blob/faae48d408254421ba1cbe622f1b3e13c2b89cc3/evidence/v090-closeout-20261022-codex/README.md)
retain human-authorized local PJU, NOT EC pool provenance.

These settle the pre-publication human decisions and wording within
G4/L9. The exact final head's hosted checks and qualification, exact main
merge checks, annotated tag and exact tag checks still precede Release.
Merge with a merge commit, preserving both candidates. The grant still
stops at the real `pypi` deployment for Nelson's own approval. Public
artifact verification remains hosted/pool work; no new work-machine
execution, other version or downstream re-pin is authorized. M3's
optional #419 comment is not posted, and #419 remains open.

## v0.9.0 continuation authorization (2026-10-21)

*Historical: ended with Codex session 01a15c24 on 2026-10-21. See "v0.9.0
owner decisions after the Codex sessions" above.*

In Codex session `01a15c24-d064-7523-b3e6-23810a2c57c2`, Nelson set the
active goal:

> 全部準備好 發布0.9.0

This authorizes this session to complete the preparation and checked
publication of v0.9.0, including necessary fixes, release integration,
the annotated tag, GitHub Release, public artifact verification and the
follow-up advertising the verified release. It is a separate authorization
from the session below; its existing evidence and failed attempts remain
attributed to their original sources and execution identities.

All source, acceptance, PR/main/tag and public-install gates still apply.
The `pypi` deployment retains its real maintainer review. The earlier
session's PJU-only local Docker exception is not reused on this session's
LAPTOP-16NUA5I8 host. EC task ownership, admission and execution contracts
remain separate prerequisites for pool work.

The continuation starts from release PR #552 at
`359af75b74d1b25938436141d6fcd73ffb68e142`, with the published v0.8.0
baseline unchanged. This records authorization, not completed acceptance
or publication. Evidence for that starting head is not relabelled as
evidence for later documentation commits.

## v0.9.0 session publication authorization (2026-10-21)

*Historical: scoped to Codex session 01a15963 and ended with it. See "v0.9.0
owner decisions after the Codex sessions" above. R29's acceptance there
replaces this entry's claim about the pool-only location.*

In Codex session `01a15963-80bd-7053-95a2-ad67abb88fd1`, the maintainer
Nelson instructed:

> 這個session你有完整授權 完整計畫權 只設定這個session 發布0.9.0

After hosted LAB test jobs did not start because of GitHub billing, he
said 「job可以跑pool吧」. He then paused to clarify local Docker permission
and explicitly resumed:

> 繼續，用本機 Docker 跑必要驗證，一路做到 0.9.0 發布。

This is the one-time, session-scoped authorization for v0.9.0 preparation,
necessary validation and repairs, normal checked PR integration, one
annotated public tag, GitHub Release, publication verification and the
follow-up that advertises the verified version. Necessary Linux tests,
builds, qualification and fixed-corpus comparison may run in local Docker
on LAPTOP-01AGNPJU for this release; native Windows tests use the EC pool.
This explicit instruction supersedes the pool-only location in the
general pre-tag comparison procedure for this session's work. It does not
edit standing EC policy or grant another version.

The executor records each actual source, runtime, command and outcome.
Local Docker evidence remains local Docker evidence, and does not stand
for native Windows/macOS coverage, a GitHub event or a required check.
Missing and failed evidence is preserved. The fixed-corpus comparison
and its source review are not waived. Delegated review identifies the
actual agent reviewer; it does not assert that the maintainer personally
read results that have not been presented to him.
The existing required checks and real `pypi` environment approval remain.

The candidate starts from main `641efdec1a17cbb3c7291491b5db90a1fb469d22`,
with v0.8.0 as the previous published release and verdict baseline.
Selection, acceptance results, the pre-tag comparison, final qualification,
exact release commit, tag and public bytes will be recorded as they occur.
This entry is authorization and preparation, not a success receipt.

### Completed R29 comparison, 2026-10-20 UTC

The fixed comparison ran from 17:33:41Z to 18:55:19Z under this session's
explicit local Docker authority: Python 3.11.16, image
`sha256:a640d42096d21ace335b6029f1c3334146f6c9dc7dec6077cc99f4b99927c5a5`.
It compared v0.8.0 `f02b5d8a07fa39ee1898881f66c571eb164cb11c` with candidate
`7d173fe8f26fb84362aa0a2adb69b4e8cb564622`, whose `src/` tree is
`17c3dd82bf597daa12e1257052e3b71f3323ca95`. All 3,600 fixed commits and
7,200 real CLI records were verified against their raw bytes, source pins,
commands, original members, Git labels and terminal/container receipts.
The owned container was removed and its absence verified.

| In-sample set | pass -> pass | block -> block | error -> error | Total |
|---|---:|---:|---:|---:|
| Python standard | 1,752 | 48 | 0 | 1,800 |
| JS/TS | 1,759 | 39 | 2 | 1,800 |

There are no mandatory movement-review items and no unresolved calls.
Codex, acting under the recorded session delegation, reviewed the complete
comparison and retained the two unchanged symlink refusals as errors.
No block was adjudicated true or false, and these counts are not a
false-positive rate. This records the actual agent reviewer; it does not
claim Nelson personally examined each result. The
[source-bound record](../benchmarks/release-comparison/v0.9.0.json) includes
the exact manifest, comparison, verification and retained evidence-archive
hashes. The [JS/TS record](../benchmarks/javascript-replay/results.md#run-3-v080-against-the-v090-candidate)
records the same result beside the earlier runs.

This satisfies this comparison step for the tested source tree, subject
to the final-source rule above. It does not complete the combined sweep,
`/clear`, final release checks, publication or the human PyPI approval.

## v0.8.0 one-time publication authorization (2026-10-15)

On 2026-10-15 the maintainer instructed **「這版要先發了」** (release this
version first). Asked in the agent session, he chose version 0.8.0; approved
the maintainer-text drafts of #439, #441, #442, #447, #448, #450, #452, #449
and #453 as written (「照草稿全部核准」); chose to release first and run the
acceptance sweeps on the EC pool after publication; and set the scope to
`main` as it stood at `cdd74e0`, so #421 moves to a later minor and #456 is a
known issue. This is the one-time authorization for v0.8.0.

It covers:
- the version bump, minor because #414 changed the frozen exit-code contract
  for `check --format hook-json` (D-134; the release entry is D-140);
- the maintainer-owned commit carrying the approved SPEC, THREATMODEL and
  DECISIONS text, and the release guide and known issues;
- one release PR merged through the normal required checks, one tag `v0.8.0`
  on the qualified merge commit, the GitHub Release, and its PyPI publication
  once the maintainer approves the `pypi` deployment;
- the publication checks (step 8) and the follow-up that advances
  `release/advertised.toml`, the README CLI pins and the README Action pin to
  v0.8.0, no longer one release behind (2026-10-14);
- the verdict-baseline rotation PR (step 9), whose protected changes keep the
  maintainer's disposition.

It does not authorize another version or the downstream re-pins of
checkwash-corpus and smallestlie. Product runs, tests and qualification run on
hosted CI or the EC pool; no work-machine execution is granted. The acceptance
sweeps of #345, #346, #414, #415, #416, #422, #431 and #432 and the corpus
sweep have not run (`NOT_RUN：工作機規則（POLICY work-machine-local），the owner
chose to release first and run them on the pool after publication`).
Publication and artifact verification consume this grant.

### v0.8.0 actual publication record

This grant was consumed by publication at 2026-10-15T17:00:03Z from
`f02b5d8a07fa39ee1898881f66c571eb164cb11c` (tag object `1d869062`). PR verdict
38759751890, main-push verdict 38764439879 and tag-push verdict 38768985301
each succeeded on attempt 1, in that order. Tag CI 38768985550/attempt 1 passed
every job, including `published-source` and its actual tag visitor install.
Release 38773654788/attempt 1 completed `published-source`, `build`,
`publish-assets` and `pypi`; the maintainer approved its `pypi` deployment.
The PyPI wheel and sdist have the same SHA256 as the GitHub assets. The
[publication verification record](releases/v0.8.0-publication-verification.md)
records the source, tree, assets, run identities and the earlier failed head.
The follow-up that records it advances `release/advertised.toml`, the README CLI
pins and the README Action pin to v0.8.0. The verdict-baseline rotation and the
sweeps remain separate; this grants no other release or downstream re-pin.

## v0.7.0 one-time publication authorization (2026-10-12)

After accepting the complete six-clause preparation proposal with “核准”, the
maintainer instructed **“發佈”** (publish) in the same conversation. This is the
one-time authorization for v0.7.0: integrate the reviewed stacked candidate,
record the exact accepted protected text and four #363 fixture labels, update
release-facing documentation, perform source-bound remote temporary-tag/full
qualification and final packaging checks, merge through the normal required
checks, and publish one v0.7.0 tag, GitHub Release and PyPI version. Necessary
remote qualification registration and dispatch remain within this release
procedure and run on the EC pool; no work-machine product execution is granted.

The exact accepted preparation proposal has SHA256
`8613b4b37a3bf1635623b87dd607ceb4ecb83a1d7c92b30c8ae6dd7255af4052`;
the human acceptance record has SHA256
`829c92e253aefbad57625654d486e7966675f68708f9fbd5e7c0d9ec3b3a9e23`.
The immutable READY review ZIP has SHA256
`9fad98171e9284fcbcd2152456dc939c651e950856f41fd1419eb6cd857a88eb`.
Approved protected wording is preserved exactly from diff SHA256
`c2a1181cbc947817cd261e98725f846a4d325fade693c596cdf39d98af648c7c`.
Its historical draft/pending language records the time of that proposal; the
later acceptance above is the applicable decision, without rewriting the
approved bytes or earlier raw failed/skipped receipts.

The tag ruleset (22162219, empty bypass list) may be disabled for the authorized
tag push only and must be restored immediately, before creating the Release.
The exact final-head PR verdict, main-push verdict and tag-push verdict are
required in the order above. The post-publication record will add their actual
run IDs/attempts, source/tree and package identities, public page/asset checks
and actual visitor-install results. Until those receipts exist, publication
completion is not claimed by this authorization entry.

The scope includes preparation of the post-publication verdict-baseline
rotation PR; its concrete maintainer-owned changes remain reviewable under
step 8c. It does not authorize another version or downstream re-pins of
checkwash-corpus or smallestlie. The Action remains pinned to prior stable
v0.6.0. T-528's original A–D work remains incomplete and CLAIMED.

### v0.7.0 actual publication record

This grant was consumed by publication at 2026-10-12T07:17:46Z from
`d647a65e9734f2b6e57b528ea595b1507dc31094`. PR verdict 38188853896,
main-push verdict 38214606358 and tag-push verdict 38215791171 each succeeded
on attempt 1, in that order. The tag ruleset was restored active before
Release creation. Release 38216943768/attempt 1 completed its build and PyPI
jobs; tag CI 38215791177/attempt 1 passed all 12 jobs including actual visitor
installation and the nine-platform byte comparison. The
[publication verification record](releases/v0.7.0-publication-verification.md)
records exact source/tree, public assets and SHA256s, package/page checks,
accepted macOS skips and retained earlier failed/skipped receipts. Verdict
baseline rotation remains a separate reviewable change; this does not grant
another release or downstream re-pins.

## The release slot

The weekly automatic slot introduced by estate T-57 was canceled by T-197.
Since 2026-09-26 the estate no longer governs this repository (estate POLICY
`independent-repos`, T-451): it neither claims, authorizes nor releases
checkwash. Each bump, tag, release or downstream re-pin needs its own explicit
one-time maintainer authorization, recorded in this file.
T-229's v0.3.3 grant is consumed. T-332 authorized v0.3.4 once, with
source-bound remote temporary-tag qualification, exact-source integration,
publication and identity verification followed by refreezing. Its
[release record](releases/v0.3.4-public-launch.md) preserves the separate
T-255 frozen comparison and qualification residuals; it does not waive the
full release tests, tag identity, nine-platform comparison or package checks.
There is no automatic next slot. Outside an explicitly authorized release,
nothing is bumped, tagged or released. Since 2026-10-14 no tag ruleset
enforces this (see the dated section above): the authorization rule forbids
an unauthorized tag or Release, and the `pypi` environment's required
reviewer holds the PyPI upload until the maintainer approves it (step 7).
Record with that release's authorization the IDs and attempts of the main
verdict run that cleared the tag push, the tag verdict run that cleared
publication, and the release run whose `pypi` deployment the maintainer
approved. Historical grants below use the earlier procedure's step labels
(5b, 8a, 8c) and describe the tag ruleset (22162219, empty bypass list) that
rejected `v*` tag creation, update or deletion until 2026-10-14; their
unlock/push/restore sequences are records, not procedure.

T-436 recorded the human-authorized v0.4.0 issue-resolution release and is
**consumed**: published 2026-09-22 from `6dd3158653c3569279fb2c56cef6af30a959d844`
with publication and identity checks complete
([release](https://github.com/taipei49314/checkwash/releases/tag/v0.4.0),
[candidate record](releases/v0.4.0-public-launch.md)). It granted no
subsequent release; any further bump, tag or release needs a new explicit
human instruction.

On 2026-09-23 the maintainer explicitly authorized merging PR #166 and
publishing v0.4.1. This separate one-time scope covers the Node assertion
repair, its regression prevention, release qualification and publication;
it does not authorize another release. The
[v0.4.1 guide](releases/v0.4.1-public-launch.md) links the publication record.
The tag ruleset is restored immediately after the authorized tag push.

The maintainer subsequently accepted the v0.4.2 release plan with
"好 依你規劃走". Estate T-449 covers the bounded JS/TS foundation release,
its necessary regression repairs, independently selected JS/TS history replay,
fixed Python sweep, final-source remote qualification and one publication.
The [v0.4.2 guide](releases/v0.4.2-public-launch.md) records its limits. All product
workloads run remotely; this scope supplies no work-machine testing exception.
The recommended Action advances only to prior stable v0.4.1. Publication and
artifact verification consume this grant; another version requires a new scope.

On 2026-10-01 the maintainer chose version 0.5.0 for the #172–#182 issue round
and wrote "授權發粄" (authorize the release). This one-time scope covers the
version bump, THREATMODEL rows 104–112 with their pins (text as proposed in the
merged PRs, numbered in issue order, SPEC unchanged), skipping the two
performance budget checks on macOS, one tag `v0.5.0`, the GitHub Release with
its PyPI publication, and the publication checks. The maintainer set the tag
gate in the same conversation: tag only if the fixed 1,800-commit sweep shows
no extra block against the reference arm; otherwise stop and hand the list over.
The pool sweep of `3cef2a5` (estate T-494, run 36888070539) reports the two
extra blocks v0.4.2 already had, so the tag waits for the maintainer's review of
that list. Steps 6 and 8 run only after that review. The maintainer also
authorized the downstream re-pins after publication, checkwash-corpus first and
smallestlie second, each as its own PR merged only after the maintainer reviews
it. The [v0.5.0 guide](releases/v0.5.0-public-launch.md) records the limits. The
recommended Action advances to prior stable v0.4.2. Publication and artifact
verification consume this grant; another version requires a new scope.

On 2026-10-05 the maintainer stopped the next fix round ("與main差距太大了 先發在修":
`main` was too far ahead, so ship first and fix after) and, asked in the agent
session, chose to approve and merge the stacked fix PRs in order and to
release version 0.6.0 ("發 v0.6.0"). This one-time scope covers the merges of
#258, #259, #262, #264 and #265 with their maintainer commits approved, the
version bump, the THREATMODEL statuses that name the release (a maintainer
commit in the release PR, with the DECISIONS entry for its fingerprint
changes), one tag `v0.6.0`, the GitHub Release with its PyPI publication, the
publication checks and the verdict gate's rotation PR (step 8c). It does not
authorize the downstream re-pins of checkwash-corpus and smallestlie; each
needs its own instruction. The [v0.6.0 guide](releases/v0.6.0-public-launch.md)
records the limits. The recommended Action advances to prior stable v0.5.0.
Publication and artifact verification consume this grant; another version
requires a new scope. The verdict gate's runs on the release commit
`8c70efb` concluded success: the `main` push run 37324377879 (attempt 1,
step 5b) and the tag-push run 37337702973 (attempt 1, step 8a). The tag
`v0.6.0` and the GitHub Release were published on 2026-10-05, and the
rotation PR (#270, D-094) merged the same day: the grant is consumed.

## v0.9.0 checked publication and pin promotion (2026-10-23)

The G4/L9 conditions were satisfied and #552 merged as
`d6eda4f695fabb8e7d138f7a87b099d2028f0294`. Its exact main and tag checks
completed successfully before GitHub Release 420967755 was created.
Release run [39817071157/1](https://github.com/taipei49314/checkwash/actions/runs/39817071157)
then completed source/build/assets and, after Nelson's own deployment approval,
PyPI. Nelson explicitly continued: 「PyPI 已核准，照既有 G4 繼續，把 v0.9.0 的公開產物驗證、pins 更新和 baseline rotation 做完。」

[Hosted public verification 39821892775/1](https://github.com/taipei49314/checkwash/actions/runs/39821892775)
passed real GitHub/PyPI downloads and fresh visitors against the fixed public
tag/commit. The [publication record](releases/v0.9.0-publication-verification.md)
retains native identity, digests, the earlier failed helper probe and limits.
This reviewed follow-up promotes the manifest/README/doctor/self-audit pin.
The required release-time archive moves D-141 through D-172 unchanged into
`DECISIONS-archive-2.md` with the prescribed first-two-line change; baseline
rotation remains a separate reviewed PR. No downstream re-pin or other version
is authorized, and no ended-session local workload grant is reused.

## Release responsibility checks

- README pipx version and download URL match the explicit advertised
  public identity, and the README installs no CLI through Git from this
  repository (`git+https://github.com/taipei49314/checkwash@…`), since from
  v0.12.0 a CLI from the tag rejects that release's own pin in `doctor`
  (D-200): `test_readme_install_refs_match_advertised_release`.
- Candidate source/package versions agree: `test_version_matches_pyproject`.
- The Action recommendation is hash-pinned and, since 2026-10-14, advances
  to the newest verified release instead of lagging one release behind:
  `test_readme_action_snippet_is_zizmor_blanket` checks the pinning, in
  three eras. Up to v0.10.0 the pin is the tag's peeled commit. For v0.11.x
  it is the release's Action commit `vX.Y.Z^2^1`, and the test requires the
  tag to be a two-parent merge with its second parent's tree, that parent to
  have one parent A, and the tag to differ from A only in `doctor`'s own pin
  line, in place and in mode 100644, from A's previous pin to A. From
  v0.12.0 it is the tag's peeled commit A again, and the test requires the
  tag's message to name the release merge M on one `Release-Merge:` line, M
  to have the v0.11.x tag's shape, and A to be `M^2^1`.
- From v0.11.0 (scheme S, D-194), the release bridge's
  `validate_own_action_pin` checks R, the merge commit and the tag at each
  release stage it applies to, with GitHub's native merge parents; the
  ordinary receipt bridge refuses a version-changing head and a head whose
  own pin differs from its previous pin; and `tools/own_action_pin.py check`
  runs the same rule locally, as an advisory check.
  `tests/test_pju_own_action_pin.py`, `tests/test_own_action_pin.py` and
  `tests/test_doctor_own_action_pin.py` exercise them on owned Git chains.
- From v0.12.0 (D-200) the tag points at A: the bridge's native tag rule and
  release-event capture, the collector's local tag and tag source, the
  verdict gate's tag rule and baseline binding, and
  `tools/own_action_pin.py tag` and `check --stage tag` are exercised both
  ways, a v0.12.0 tag under the new rule and a v0.11.x tag under the old one,
  by `tests/test_release_tag_at_action_commit.py` on owned Git chains and
  owned native metadata.
- The actual public tag exists and its complete install surfaces have the
  expected source/native identity: `tools/verify_published_source.py`, in the
  advertised visitor, tag-event job and release prerequisite. Its failure
  paths run in ordinary `test_published_source.py` owned fixtures.
- Candidate source/wheel/pyz behavior is qualified in each pull request's
  PJU receipt (`assertion-qualification.yml`, which did it on hosted
  runners, has been disabled since 2026-10-23); delivered archives are bound
  by `release_inventory.py` before any distribution upload.
- The hosted release verification runs only when dispatched, holds
  `contents: read`, rebuilds none of the published files, runs the whole
  suite at M with no selection on macOS and Linux, runs the composite Action
  at A once on Linux, and qualifies the files the Release published:
  `tests/test_release_hosted_workflow.py` checks the workflow's shape. Its
  dispatched runs, not that test, are the macOS and Linux evidence.
- STATE's authoritative `version` row is the development package version;
  its separately labelled last-public-release fields follow the manifest.

## Why neither phase gets an escape hatch

The historical `test_pinned_tag_ships_the_current_source` existed because
**v0.1.0 pointed two fixes behind main**: people installed the pre-fix engine
while reading post-fix claims. On 2026-08-08 a missing-tag early return was
added and removed the same day. Passing because the subject is absent remains
prohibited. These historical facts and failed receipts are unchanged.

The replacement preserves that responsibility at the phase that can actually
prove it. Ordinary candidate CI runs the same validator against controlled
positive/negative Git identities and verifies the already-advertised public
release. Tag and release jobs require the real new public identity. No missing
subject becomes a skip-success, and no new capability is advertised as shipped
merely because the candidate passes. The prior policy of treating routine
candidate/tag divergence as an expected development failure is superseded by
this explicit separation; no test selection or `continue-on-error` hides it.

The verdict gate continues to require success on the release PR's final head,
then the exact release commit on main, then that same commit at the tag stage:
up to v0.11.x the commit the public tag points to, and from v0.12.0 the
release merge whose Action commit the tag points to and whose id its message
gives (D-200). A failed, cancelled or missing run stops publication. A BLOCK-to-PASS still
requires a repair or the maintainer's recorded acceptance; this phase change
supplies no such acceptance.

## What ships with a release

The PJU release collector builds these from each stage's head, the release
pull request's last commit R at `pr` and then the release merge M, never
from the commit a v0.12.0 or later tag points to, and refuses if the version
and the tag disagree. The `release` workflow's `publish-assets` job uploads
the receipt's verified files to the published Release:

- `checkwash-X.Y.Z-py3-none-any.whl` and the sdist — installed into fresh
  venvs by the collector's visitors, which allow no installed distribution
  besides checkwash, pip and setuptools
- `checkwash.pyz` — the single-file build, gated by `tests/test_zipapp.py`

### Assertion capability qualification

Before uploading release assets or publishing to PyPI, the release chain
requires the receipt's runs of `tools/qualify_assertions.py` on the source,
the actual built zipapp and the wheel installed into a fresh venv. All three
execute the same owned
assertion support contract in `tests/data/javascript_assertion_support.json`
and the separate `javascript_foundation_mutations.json` supplement through
real Git commits and the CLI. Each loss must report the expected
rule, severity, path, JSON verdict and process exit; preserving controls must
pass without findings. Clean ranges and invalid refs check exits 0 and 2.
These are bounded syntax and mutation checks, not a general false-positive
or adversarial detection-rate estimate.

The deterministic JSON receipts record the suite digest, engine source
commit, source package digest, whether package sources were dirty, artifact
SHA256, reported version and every case result. Qualification checks the
archive's package bytes against the source tree and, for wheels, also checks
the isolated venv's loaded package. A different artifact or loaded package
fails even if its version string matches. The candidate source, commit and
artifact must remain unchanged during the run. No receipt is stored inside
`dist/`, so PyPI receives only its supported distribution files.

The `assertion qualification` workflow also installs the exact SHA recommended
for the Action in the README and runs the same suite. This is explicitly an
**Action-pinned engine** check, not qualification of the composite Action's
wiring. Its receipt names that engine's own source commit and version. It is
a separate job because the recommended pin can trail the candidate on `main`
and so expose real capability gaps. Until 2026-10-14 the pin also lagged one
release behind (for example, the v0.5.0 pin lacked the v0.6.0 work on the
reports and rulings that followed #172–#181); it now advances to each newly
verified release. Its actual result is measured independently. The job
remains visibly failed when cases fail; no expected-failure
or `continue-on-error` waiver turns those gaps green. The recommended pin
and release authorization remain governed by the existing release process.

For local source qualification:

```bash
python tools/qualify_assertions.py --distribution source --output work/assertion-source.json
```

For a built wheel installed into a fresh venv, use the venv's absolute Python
path so neither an editable checkout nor `PYTHONPATH` can supply its engine:

```bash
python tools/qualify_assertions.py --distribution wheel --artifact dist/checkwash-X.Y.Z-py3-none-any.whl --output work/assertion-wheel.json -- /absolute/fresh/bin/python -I -m checkwash
python tools/qualify_assertions.py --distribution pyz --artifact dist/checkwash.pyz --output work/assertion-pyz.json
```

Fixture analysis is zero-network and never executes fixture tests. The
collector uses build/install tooling separately to create the candidate
distributions.

### pyz reproducibility

The collector builds the zipapp with:

```bash
python -m zipapp src -m "checkwash.zipapp_entry:run" -o dist/checkwash.pyz -c
```

That is **source-reproducible** on the same CPython minor: same `src/`
tree, same `-m` entry, compressed. It is **not** bit-identical across
Python versions or zip implementations. Visitors should treat the
GitHub release asset as the artifact and verify it by running
`python checkwash.pyz --version` and `python checkwash.pyz demo`.
`tests/test_zipapp.py`, in every receipt's full suite, is the gate that the
recipe still works; the Release asset is what people download.

Builds at different times also differ in the zip entries' timestamps: in
each release from v0.10.0 to v0.12.0 the stages' pyz files held the same
members with identical contents and different bytes (for example, the
[0.12.0 record](releases/v0.12.0-publication-verification.md)).
So a pyz rebuilt from M is not the published file unless its bytes are shown
equal, and checking one is a rebuilt-artifact verification. The [hosted
release verification](#hosted-release-verification) checks the downloaded
Release asset itself.

Workflow `uses:` of other repositories' actions are hash-pinned (T2.6); the
hosted release verification's one local `uses:` runs the checkout of A
that it binds by SHA. `contents: write` exists only
on the `publish-assets` job, only to attach assets to an already-published
release. PyPI uses OIDC (`id-token: write`) and no stored token.

## PyPI

Gated on a repository variable, on purpose — and **the gate is open**:
`PYPI_ENABLED` has been `true` since 2026-09-01, so every GitHub Release
since 0.2.1 has also published to PyPI (`pipx install checkwash`). A published
release proceeds to PyPI once the maintainer approves the `pypi` deployment,
and the wheel and sdist on PyPI are the same
bytes the `build` job attached to the release (checked on 0.2.11,
2026-09-02). That approval was added on 2026-10-14 (step 7). The `pypi` job publishes
through trusted publishing, so no token is stored anywhere by anyone. The
approval is a gate only if the PyPI trusted publisher names the `pypi`
environment: the `release` event runs the `release.yml` of the tagged
commit, so without that binding a tag on a commit whose workflow omits the
environment could still upload. The three steps
that opened the gate, all the maintainer's:

1. Register checkwash as a trusted publisher on PyPI for this repository and
   the `release` workflow.
2. Set the repository variable `PYPI_ENABLED` to `true`.
3. Keep the `pypi` environment for its deployment protection rules. Since
   2026-10-14 that rule is a required reviewer: the maintainer
   (`taipei49314`), self-review allowed, no administrator bypass.

Without (2) the job is skipped and releases are GitHub-only. To go back to
GitHub-only releases, unset the variable; nothing else has to change.

**This paragraph used to say something false, and it is worth knowing why.**
It claimed the job was gated behind an environment "that does not exist until
a human creates it". GitHub creates an environment automatically the first
time a job references one, so the gate was open from the moment it was
written. Nobody noticed because the release workflow had never run: it was
added in v0.1.12, whose release predated it. On v0.1.13 it ran for the first
time, published all three assets correctly, and then failed on a trusted
publisher that does not exist — turning a clean release red.

The gate is a repository variable now, because nothing auto-creates one, and
`tests/test_packaging.py::test_pypi_job_is_gated_on_something_that_is_not_auto_created`
fails if it ever goes back to being gated by `environment:` alone. D-032 has
the full account.

## Check the public package page

The package description comes from `[project.readme].text` in `pyproject.toml`
at build time. Link installation advice to the [latest verified installation
guide](https://github.com/taipei49314/checkwash/blob/main/docs/install.md).
Use absolute GitHub URLs so links work on PyPI. Inspect the rendered
description as well as the Markdown source.

Before publishing, check the candidate wheel's name, version, Python
requirement, license, project URLs and embedded description. Confirm the
Markdown description in both wheel `METADATA` and sdist `PKG-INFO` matches
`[project.readme].text` and all document links resolve.
Keep alpha status, measurement provenance, refactor cost and Action version
differences visible. This check does not establish detector coverage.

After publishing, check both the unversioned PyPI project page and the exact
version page. Confirm the displayed version, description and links; download
the wheel and sdist from PyPI and compare their full SHA256 hashes with the
GitHub Release assets. Check the GitHub default-branch homepage separately:
merging documentation there does not update an existing PyPI description.

PyPI records release metadata from the first upload and does not update it
on subsequent uploads ([PyPI JSON API](https://docs.pypi.org/api/json/)). A
description correction therefore needs a new version through the existing
release process. Do not delete, replace or re-upload an existing release to
rewrite its description. Until the next release, link readers to the current
GitHub README and retain the old release's actual status in the launch notes.

## After the release

- Check CI is green on the tag, not just on main.
- Open the verdict gate's separate rotation PR (step 9); until it merges, the gate
  still compares against the release before this one.
- `benchmarks/RESULTS.md` and `benchmarks/FAILURES.md` are generated. If the
  round changed anything they summarise, regenerate and commit them —
  `tests/test_state_claims.py` fails if they drift.
- If the round changed detector behaviour, the corpus sweep is not optional.
  If it changed only I/O or documentation, say which targeted checks stood in
  for it, in `DECISIONS.md`, by name.
- Cut the decision log (owner ruling 2026-10-20, round 7 H5). At the
  release's publication, or as soon as `DECISIONS.md` passes 800,000 bytes,
  whichever comes first, the entries up to and including the newest release
  entry move to the next archive, `DECISIONS-archive-<k>.md`: a prefix of the
  file, line 1 retitled and line 2 one unwrapped line, nothing else changed, so
  every line keeps its number. `DECISIONS.md`'s pointer paragraph gains one
  sentence for it. Under the size trigger the owner names the boundary.
  Archived entries are not edited again; a correction is a new entry that
  cites the old one. `DECISIONS-archive-1.md` holds D-001 to D-140.
