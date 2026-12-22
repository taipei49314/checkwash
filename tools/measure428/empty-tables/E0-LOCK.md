# #428 E0 dependency-lock receipt

The one approved lock-only run [39940235394](https://github.com/taipei49314/checkwash/actions/runs/39940235394), EC T-602, completed successfully on source `b6bb93d51a34addfc1c9eb81d03db458cfedf017`. It ran `npm install --package-lock-only --ignore-scripts --no-audit --no-fund`; no fixture or package script was executed.

- package-lock.json SHA256: `49775a1c24f4cf8546b7749a2fb6283f268818f4eff0f6a7dcf060fd392d64c7`
- Node: `v26.12.1`; npm: `11.20.0`
- ImageOS: `ubuntu24`; ImageVersion: `20261012.334.1`; architecture: `X64`
- Exact direct versions in the lock: Jest30.5.2, Vitest5.0.5, Vite8.3.5.
- Artifact: `issue428-resolve-lock-39940235394`, including the complete lock and setup-record files.

This commit only seals that returned lock for the later E1 packet. E1's30 fixture observations require a separately approved exact source and the above lock hash. No runner-equivalence result or #428 closure follows from E0 success. S1/S2 historical scope work remains separate.

## Addendum: cross-spawn 7.1.2 (2026-12-11)

The lock above is unchanged except for one entry. Dependabot PR #680 (commit `df31c9494148609b3ef34b5b409f56479bdad930`) raised `node_modules/cross-spawn` from 7.0.6 to 7.1.2 for GHSA-ghv9-86vm-4v8m, GHSA-m6qr-m48x-3xhh and GHSA-w3gc-668g-rf8f, all Windows-only. Only that entry's `version`, `resolved` and `integrity` changed; the lock still holds the same 369 packages, and 7.1.2 has the same three dependencies as 7.0.6. Its integrity matches the npm registry.

- package-lock.json SHA256 after this change: `fb28b54a595233288afdafae06861209c07f8dfd88652e83abd6a226d6606af5`
- E1 must use this hash as `lock_sha256`. The hash above records only the lock that E0 run 39940235394 returned.

glob and minimatch alerts in this lock remain: their patched versions (glob 14.0.6, minimatch 11.0.8) are outside the ranges Jest 30.5.2 accepts.

## Addendum: vite 8.4.4 (2026-12-22)

Dependabot PR #684 (commit `a3cea9271db504440744ea0c8b7dce24336e159e`) raised the direct dependency `vite` from 8.3.5 to 8.4.4. Vite 8.3.5 is inside the 8.3.0 to 8.3.6 range that GHSA-p4f5-76q4-ffq7 (CVE-2026-140097) lists as affected; the PR text names no advisory. `package.json` and the lock here are that commit's files, byte for byte.

This is not a one-entry change like cross-spawn. Vite 8.4.4 requires `rolldown` ~1.5.0 and `postcss` ^8.5.35, and the lock goes from 369 to 371 packages:

- Changed (21 entries): `vite` 8.3.5 to 8.4.4; `rolldown` and its fifteen `@rolldown/binding-*` entries 1.2.15 to 1.5.1; `@rolldown/pluginutils` 1.0.1 to 1.1.2; `@oxc-project/types` 0.155.0 to 0.163.0; `postcss` 8.5.31 to 8.5.35; `source-map-js` 1.2.2 to 1.3.0. The root entry's `vite` requirement changed with them.
- Added (2 entries): `@rolldown/binding-wasm32-wasi` 1.5.1 and `napi-windows-process-start-time` 0.1.0.
- Every other entry is unchanged, glob and minimatch included. The `resolved` and `integrity` of all 23 changed or added entries match the npm registry.

- package-lock.json SHA256 after this change: `8f96a85c6528cf6c02cff3cf223c789d22e6c9d4fbc0f1ea01254ef159e5f572`
- Any later run must use this hash as `lock_sha256`; it replaces the hash in the cross-spawn addendum.
- The direct versions in the lock are now Jest 30.5.2, Vitest 5.0.5 and Vite 8.4.4. `cases.json` `runner_versions.vite` is 8.4.4 to match, because `run-observations.mjs` stops with `vite version differs` when the installed version is not the one `cases.json` names.

E1 already ran, once, before this change: run [39946853758](https://github.com/taipei49314/checkwash/actions/runs/39946853758) on 2026-10-23, on source `55c9fe2778850b89519562bb594f55fdba95f48e`, with the E0 lock (`49775a1c24f4cf8546b7749a2fb6283f268818f4eff0f6a7dcf060fd392d64c7`) and Vite 8.3.5. Its result, `OBSERVATIONS_CAPTURED_REVIEW_REQUIRED`, and its artifact digest are recorded on #428, and its review is listed on #504. Those observations describe that source and that lock, not the files as they are now. `cases.json` still reads `DRAFT_NOT_RUN`; it was not edited to record that run.

No hosted run has resolved or installed the 8.4.4 lock. Dependabot produced it, and this workflow has run only twice, both on 2026-10-23 (E0 and E1). #428's note of 2026-10-23 does not authorize a rerun, so nothing has observed Jest, Vitest or Bun on Vite 8.4.4.
