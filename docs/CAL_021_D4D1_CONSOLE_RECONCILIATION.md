# CAL-021-D.4D.1 — Consolidation & Console Reconciliation

**2026-11-29 — source-candidate acceptance only. D.4B and D.4D.2 OPEN; E/F and publication HOLD.**
No deployment, runtime activation, canonical promotion or physical calibration acceptance. This record reconciles existing owner evidence; it is not a new executed cross-repository test.

## Frozen identities and evidence

| Scope | Exact commit / reference | Disposition |
| --- | --- | --- |
| Registered CAL 0.2.0 | `81700401e2fa6d370a86b6c1f5a48802bc5f1fc7` | Original descriptor and install path unchanged |
| CAL 0.2.1 package | `292d42aab5e04392b736693233811734bffb603e` | D.3 accepted source, not published; report ABI 0.2.0, profile 0.1.0 |
| CAL D.4A test helper | `d4ead1d0907530c210a4350027521ceb87377fbb` | [#14](https://github.com/OpenRGD/rgd-calibration/pull/14), 16/16 push and PR workflows |
| CAL D.4A merge | `b4fab56ea049b29f1308d678f7964ba7c2c0242f` | Original D.4A head preserved as second parent |
| Registry legacy backend | `0268b3748042d04fd3561553616388368881e04a` | Existing main; not an authenticated publication/manager contract |
| Console D.4C | `adad4e70d4202a8e6fc20c51a3fea37650f81a17` | [#24](https://github.com/OpenRGD/rgd-console/pull/24) Draft, eight exact-head workflows green |
| Previous Console Agent for negative case | `dba4e7d7ed4bcef4f57d8a1510dbaad0f9a96fb9` | Old versioned-route refusal fixture; not a mixed Docker-image test |
| Registry ledger | `467a4569901caf85791e637335448ec2f314e7c6` | [#6](https://github.com/OpenRGD/rgd-modules/pull/6) Draft, original CAL handoff destination |
| Registry authenticated preview | `30e01acb9346ec8fe754607346fcf757d86eed39` | [#8](https://github.com/OpenRGD/rgd-modules/pull/8) Draft, no CAL 0.2.1 admission |
| Core shared contract pin (as declared by Registry #8) | `0ba7a5553d42d2f93913b11cd8a6d54daae7e2a7` | Candidate Core #26; no CAL canonical contract promotion |
| Standalone Manager | `179e93d73674c15e9e04d8242d0ccab17cd86630` | [#1](https://github.com/OpenRGD/rgd-module-manager/pull/1) Draft, read-only extraction candidate |
| Registry staging provenance | `373356271d25cb96bf9c75dc2877a2124a879c6c` | [#9](https://github.com/OpenRGD/rgd-modules/pull/9) superseded; DO NOT MERGE |

Use these exact source pins for replay, not moving branch heads or the D.4A merge in place of the original package. The post-merge main CI is separate from reviewed PR CI.

## D.4C owner return disposition

Accept [Console return on CAL #14](https://github.com/OpenRGD/rgd-calibration/pull/14#issuecomment-7248094574) **for the source candidate only**. Reviewed the pinned [contract](https://github.com/OpenRGD/rgd-console/blob/adad4e70d4202a8e6fc20c51a3fea37650f81a17/docs/CAL-CONSOLE-021D4C.md) and [workflow](https://github.com/OpenRGD/rgd-console/blob/adad4e70d4202a8e6fc20c51a3fea37650f81a17/.github/workflows/cal-console-021d4c.yml), which fetch the same accepted package, original D.4A helper and legacy Registry pins.

- [Actual CAL versioned consumer CI](https://github.com/OpenRGD/rgd-console/actions/runs/46206103355) and [Foundation including Docker smoke](https://github.com/OpenRGD/rgd-console/actions/runs/46206103405) both SUCCESS at the exact final head. All eight workflow records at that SHA were completed successfully, including the final negative cases (source-only install, wrong descriptor, mixed identity/authority). This supersedes the earlier 12/13 job observation in the handoff.
- D.4A [PR install CI](https://github.com/OpenRGD/rgd-calibration/actions/runs/46112361869) and [push install CI](https://github.com/OpenRGD/rgd-calibration/actions/runs/46112357745) succeeded. Owner reports actual installed binaries at SHA-256 `bc1791a525d18c50198701f25e9bf17140991e1ba9d159f6dcb9555a9e67938f` (0.2.0) and `fd5b5fd75037fb4bd63221dc4bddaf2c2df8c4220eaa31325f8040530f60eec5` (0.2.1). Console reports the same observed CI hashes. These are unsigned evidence, never substitutions for verified local receipts or reproducible-build/signature claims.
- Versioned wrapper `console.calibration-inspection.versioned.v0.1-candidate` and Agent discriminator `console.passive-calibration.versioned.v0.1-candidate`: exact explicit module/version, source commit and binary digest; report ABI 0.2.0. Keep legacy v0.4b bound to 0.2.0, separate cache, original ZIP and digest checks, no profile and no physical authority. A cached preview is historical, not current binary or pose verification.
- The owner exercises actual private install, actual API/Agent processes, schema equality, explicit selection, source-only/tamper/wrong-pin refusal, previous Agent 404, preserved legacy data and rollback. No implicit latest, automatic fallback, profile migration, resealing or permission change.
- A green Docker smoke is not actual mixed-image CAL E2E, browser E2E, network-isolated host reboot or operator acceptance. No device or deployed Console modification. Console #24 remains the single integrated RC; no independent #23 merge, no promotion.

## Registry and Manager disposition

D.4B remains open. The [original Registry request](https://github.com/OpenRGD/rgd-modules/pull/6#issuecomment-7234707678) has no owner return in CAL #14 or that Registry #6 conversation as reviewed here. Registry main still distributes only the legacy CAL pin. [Registry #8 authenticated preview CI](https://github.com/OpenRGD/rgd-modules/actions/runs/46143284421) and [ordinary Registry CI](https://github.com/OpenRGD/rgd-modules/actions/runs/46143284484) pass at its exact head; neither demonstrates CAL's Git/Cargo admission under a reviewed production policy. Private descriptor synthesis in D.4A is a test, not admission. Do not treat wheel-oriented review, TUF preview, commit identity or unsigned local hashes as approved source/build provenance for CAL.

[Manager #1 standalone CI](https://github.com/OpenRGD/rgd-module-manager/actions/runs/46205775104) is green at its exact head. Its [architecture](https://github.com/OpenRGD/rgd-module-manager/blob/179e93d73674c15e9e04d8242d0ccab17cd86630/docs/ARCHITECTURE.md) retains read-only legacy and authenticated preview adapters; exact dependency resolution/lock is EXT-01C.2 and source installer extraction is EXT-01C.3. A preview is not executable, a local READY is not runtime readiness, and an inspection is not physical certification. Manager does not admit releases, sign publisher metadata, write the ledger or own CAL inspect. No CAL-specific exception in generic resolver. Staging Registry #9 must not merge. See [coordination handoff](handoffs/CAL-021-D4D1-TO-REGISTRY-MANAGER.md).

## D.4D.2 independent replay and exit criteria

Implementation and review plan: [Independent Integration Replay](CAL_021_D4D2_INDEPENDENT_REPLAY.md).

1. Replay D.4A and the actual pinned Console D.4C workflow with the exact old/new package, legacy Registry, previous Console Agent and original helper pins above. Compare schemas byte-for-byte and record actual job/run IDs, exact source identities, receipt/binary checks, legacy and versioned cache separation, refusal and explicit rollback. A bootstrap replay may proceed immediately but does not close D.4B.
2. Obtain Registry owner disposition: approved private descriptor/catalog snapshot identity, source/build provenance policy for pinned Git/Cargo or explicit unsupported result, generated-index and trust/ledger boundary, preserved 0.2.0 and exact 0.2.1 pin. Rerun actual installation/consumer cases against the approved private catalog or hold this gate if unsupported. No publish, no automatic enrollment.
3. Record Manager return on exact discovery/lock identity, catalog/profile separation, no provider fallback, local receipt/hash boundary and version selection. Evaluate the later installer adapter separately; no fake install implementation and no dependency on unfinished Manager runtime for the legacy replay.
4. Keep D.4D.2 OPEN until owner returns and replay evidence are reviewed. E remains HOLD pending explicit acceptance of D.4D; actual supported-host browser/API, retained-volume offline restart, mixed-image matrix, profile inventory, reviewed historical migration and zero-actuation tests are separate. F requires reviewed release/provenance and explicit human approval.

**No code, package manifest, schema, Registry descriptor, install policy, Console deployment or hardware change in this D.4D.1 documentation record.**
