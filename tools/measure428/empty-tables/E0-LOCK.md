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
