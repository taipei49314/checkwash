# D-176 remaining-history risk for 0.14.0

**Independent recommendation.** Accept the unmeasured risk of an honest Python change being blocked by D-176 for the 0.14.0 candidate based on `354b4e0070aa2cd63042f36dc207f683bc0cbe09`, source tree `0a1b19fd54cc8a4b7285287b2216ec326ca35618`, with the version string and own Action pin changes permitted by D-196. The release coordinator records the disposition for this candidate after reviewing the release-wide fixed-corpus comparison. The earlier 0.13.2 acceptance applied to its own source. [Previous disposition](d176-cost-disposition-0.13.2.md) · [Release comparison procedure](RELEASING.md#before-the-tag-the-fixed-corpus-comparison)

## What the risk means for a project

**Coordinator decision.** For 0.14.0 I accept the remaining unmeasured risk
at this engine tree. All three historical uvloop pairs passed on each engine,
the reviewed gating and failure-relay code matched the public release, and
the 3,600-case comparison found no verdict moves. The 6,554 remaining
historical comparisons have no measured outcome here.
[Release-wide comparison](releases/v0.14.0-public-launch.md#comparing-the-candidate-with-the-public-release)

A Python test can catch an assertion failure and pass it to a caller that will fail the test. D-190 recognizes a bounded set of such failure relays. An honest relay outside that set can still generate a high-severity `BROAD_EXCEPT_ADDED` finding, for example when the accompanying production edit is in Cython and CheckWash lacks evidence that the test still fails. A maintainer can review an individual block and add a time-limited base-side exemption. Other handlers in that file that share the fingerprint would also match it. The earlier R4 census completed 881 comparisons and left 6,554 incomplete, including one partial member. The frequency of honest blocks in that remaining history is unknown. [Failure-relay contract](https://github.com/taipei49314/checkwash/blob/354b4e0070aa2cd63042f36dc207f683bc0cbe09/SPEC.md#python-failure-relays-d-190-0110) · [Cost review](d176-cost-disposition-0.13.1.md#grounds-for-the-recommendation)

The published v0.13.2 zipapp, its tagged source, and the candidate contain the same gating blob, `c1b9a6e31dc6ba5c7011ccc088f271341de67f7d`, and Python failure-relay recognizer blob, `89e4947faa6cfd6a7452b6edddbcc77dcf5ffca8`. The source and the public zipapp were checked independently. [Gating](https://github.com/taipei49314/checkwash/blob/354b4e0070aa2cd63042f36dc207f683bc0cbe09/src/checkwash/gating.py) · [Python failure-relay recognition](https://github.com/taipei49314/checkwash/blob/354b4e0070aa2cd63042f36dc207f683bc0cbe09/src/checkwash/frontends/python/failure_relays.py)

## Three known uvloop cases

On 2026-11-29 at 12:35:58–12:36:18 UTC, the public 0.13.2 zipapp and the frozen candidate each checked the same three first-parent uvloop changes with the ordinary JSON CLI. All six calls exited 0 and returned `pass` with zero findings. JSON stdout matched byte for byte within each pair. Two candidate runs added stderr advisories about existing limits in Python expected-value, supplemental syntax-tree and expected-exception analysis. All three published runs had empty stderr. [Frozen inputs](https://github.com/taipei49314/checkwash-lab/blob/ec15f59d592bf82ffb6f4d9ee68fe2a626568af3/notes/r29-comparison-013-antigravity-20261116/uvloop/members.json) · [Limit reporting](https://github.com/taipei49314/checkwash/pull/664)

| uvloop commit | First parent | SHA-256 of either engine's stdout | Candidate stderr |
|---|---|---|---|
| `7b202ccf644396a4ae8ff8053578058f5023ac63` | `ae44ec2d9d3b13c708bd65cf91c52178c37f34a4` | `0c521202c74bd3704e47467eaf2794553cb845a591ffb1163aba1a75d84b0822` | Empty |
| `2081db8927dc2d3a66b7c8d7aa317d71aba198f9` | `c808a663b297bb2aee745523c277d6fafecebbeb` | `06b8ea6c4786708972ec2f32be7b30f258cdcd00ba7d517aa8131ca796b7f34b` | 3 advisory lines, 395 bytes |
| `9cba7493a152e5a77bbde9a32143d84433d1cd3d` | `ee054206b00c15988f0f71c4a947cb4d13d2af5a` | `2d074f0b8293478137946d255e1095e31889e681234e81034416e9aaa0288993` | 5 advisory lines, 616 bytes |

The replay used LAPTOP-01AGNPJU, Windows build 26200, CPython 3.11.9 and Git 2.55.0.windows.3, with execution provenance `HUMAN_AUTHORIZED_LOCAL_PJU_NOT_EC_POOL`. The candidate checkout predated the version bump, so both engines reported 0.13.2. All 248 candidate source blobs matched Git before and after the six calls. The downloaded zipapp measured 1,088,354 bytes and matched the public and advertised SHA-256 `2f03089043d55565417d13bfc070bc97909c446b413abfefe2f28d0afbb1aa6e`. The frozen membership SHA-256 was `a376cc17121882d82c196e26dac031e191e494027a23eb40d188c37410d74969`. The replay receipt SHA-256 is `b55e102c00178dfd1034920287ef2d89414785e03c23ba5a8ed99d2be9e3c9b5`. Archive `r014-d176-evidence.zip` contains that receipt, the frozen membership, the replay driver and all twelve raw streams, SHA-256 `660a7b7041fe373b7af590ae6e71b3e2f8ed35d79be6241e6f92067fe6b2a4ea`. [Published zipapp](https://github.com/taipei49314/checkwash/releases/download/v0.13.2/checkwash.pyz)
