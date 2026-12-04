# Corpus registration for a frontend

Register tuning inputs and independent evaluation inputs separately, before
the first engine run for the new frontend. Use permanent repository identity
(owner and repository, including aliases or moves), full commit IDs, the
window selection rule, and each commit's comparison parent. Keep the date and
commit of registration distinct from the date of execution.
[SPEC §10](../SPEC.md#10-corpora-tuning-versus-held-out)

## Known development exposure

Use the following engine-side records when reconciling a proposed draw with
the corpus catalogue. This is a source index for known exposure, not the
catalogue's complete exclusion list.

| Record | Repositories | Evidence and disposition |
|---|---|---|
| Python wave 0 | attrs, click, flask, httpx, rich, starlette | Fixed tuning history, permanently in-sample. The individual sweep records contain engine versions and window endpoints. [Sweep records](sweeps/README.md) |
| JS/TS fixed replay | moment/luxon, apollographql/apollo-client, honojs/hono, vuejs/core, typeorm/typeorm, nodejs/undici | Six repositories, 300 non-merge commits apiece, pinned in the [original selection](javascript-replay/selection-2026-10-07.json). The owner subsequently classified all six as permanently in-sample. Preserve the original undecided class in that dated file. [Ruling and results](javascript-replay/README.md) |
| Additional documented JS development history | axios/axios, expressjs/express, tj/commander.js | The [selection correction](javascript-replay/correction-2026-10-09.md) identifies all three as prior measurements. It also distinguishes planned exclusions from confirmed runs. |
| #671 round 1 development replay | mastodon/mastodon, HypothesisWorks/hypothesis, nodejs/node, jestjs/jest, pallets/flask, python-attrs/attrs, vuejs/core | The development replay compared seven repositories at `f4829bd5` and `19eaea55`. The 320-range follow-up is a subset of the original 650. Exclude these repositories from a new independent draw, including on different dates or in a different language. [PR #672 evidence](https://github.com/taipei49314/checkwash/pull/672) |

A new language, fork alias or commit window does not reset prior repository
exposure. For a tuning run, record which source material and findings were
read, by whom and when, alongside the candidate, harness and scope. If an
older record omitted a source or misstated its chronology, append a
source-linked correction. [JS/TS chronology correction](javascript-replay/correction-2026-10-09.md)

## Register a held-out draw

Use the existing `checkwash-corpus` registry. Keep candidate histories and
findings unopened while checking catalogue metadata.

1. Define the language population, runner/layout inclusion criteria, sample
   size and window. Record how metadata was obtained and any prior exposure
   across selectors, developers and earlier runs. A repository with unresolved
   eligibility stays out of the draw.
2. Reconcile the proposed population against the catalogue, its recorded
   sweeps, field runs, earlier draws and the spent-elsewhere ledger. Include
   known external work such as the table above. Reconcile missing exclusions
   in that catalogue before drawing. If the catalogue cannot represent the
   language or its reserve, register that population there first. Use the
   catalogue's eligibility calculation and a public, prior seed.
3. Before any engine run on the draw, merge
   `records/holdout/<date>/DRAW.json` in the corpus repository. Freeze
   repository IDs, remotes, pins and windows, the seed and eligible frame,
   the exact engine and harness, and the predicted direction against the
   tuning result. Record selection, custody and access times. Recompute
   the draw with the catalogue validator and retain the merged commit as
   the preregistration reference.
4. Link later measurements to that immutable record. Report engine version,
   class, draw date, denominator and errors. A raw block rate needs separate
   adjudication to become a false-positive measurement. Record when findings
   or blocked diffs were opened. A spent repository stays in-sample for
   subsequent tuning and cannot re-enter a future held-out draw.

The corpus repository supplies the [draw format and custody rules](https://github.com/taipei49314/checkwash-corpus/blob/86ffe1560d72356f6e59a032d1c84c061753c06a/records/holdout/README.md),
[recorded draw](https://github.com/taipei49314/checkwash-corpus/blob/86ffe1560d72356f6e59a032d1c84c061753c06a/records/holdout/2026-09-08/DRAW.json),
[eligibility and validation code](https://github.com/taipei49314/checkwash-corpus/blob/86ffe1560d72356f6e59a032d1c84c061753c06a/src/corpus/holdout.py)
and [external exposure ledger](https://github.com/taipei49314/checkwash-corpus/blob/86ffe1560d72356f6e59a032d1c84c061753c06a/records/holdout/spent-elsewhere.json).
Resolve the live catalogue and ledger revisions when preparing a draw.

## Go candidate registration

The Go proposal freezes two tuning candidates, four reserve candidates and
windows of up to 30 first-parent comparisons per repository. Its first
commit records the names, window and proposed draw size before the branch
tips were read. The registration includes the six pinned tips. The
eligibility review must fix the final ordered pool before its merge commit
can supply the public draw seed. The draw record, engine identity and
execution have separate custody records. The registration provides no
held-out measurement. [Candidate registration](https://github.com/taipei49314/checkwash-corpus/pull/25)
