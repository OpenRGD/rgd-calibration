# CAL-021-D.4D.2 — Independent Integration Replay

**2026-11-29 — bootstrap replay implementation; review CI at exact head. D.4B and final D.4D.2 OPEN, E/F and publication HOLD.**

D.4D.1 merged in [CAL #15](https://github.com/OpenRGD/rgd-calibration/pull/15) at `4d53599776e2377f29776c9b84d94b2dcac7459d` after sixteen green push/PR workflows. The [D.4D.1 evidence register](CAL_021_D4D1_CONSOLE_RECONCILIATION.md) remains the authority for historical owner pins and scope. This step does not merely re-read Console's old CI: a new CAL-owned job runs the original pinned installer and Console test suites in fresh disposable workspaces. It independently orchestrates the existing owner tests, not an independently implemented second API or installer.

## D.4D.2a — legacy-backed replay

- [Workflow](../.github/workflows/cal-021-d4d2-replay.yml) and [runner](../scripts/replay_d4d2_integration.py) fetch exact Registry 0268b374, accepted CAL 292d42aa, helper d4ead1d0, Console adad4e70 and previous Console dba4e7d7. Full SHA pins in runner/workflow. Validate Git HEAD and unchanged tracked files, legacy descriptor/index before/after, absence of a candidate entry in the original Registry, and byte-equality of the two report/profile schemas. Old 0.2.0 source pin 81700401 is checked against descriptor, actual owner installs and receipt evidence.
- Execute the actual D.4A owner script unmodified: real locked Git/Cargo installs, distinct paths and exact versions, historical profile refusal/immutability, tamper and explicit rollback, fresh local resolution with build tools absent from PATH. Validate unsigned receipt evidence and actual install records. No mock installer.
- Build the actual Console API and execute its exact D.4C owner script unmodified in a separate private prefix: real Agent/API over loopback, versioned/legacy contracts, correct identity/cache, wrong pin/source-only/tamper refusal, explicit rollback, retained cache API restart and previous Agent refusal. Both scripts must exit successfully and emit their required completion records.
- Run evidence parser negative tests with and without Python optimization. Owner suites run with assertions enabled. Retain only a small unsigned JSON review artifact for 30 days; include actual run/commit, schema and legacy catalog digests, toolchains, generated Console lock digest, API digest and actual installation hashes from each suite. No binaries, private catalogs, profiles or operator data exported. No digest substituted for an installed receipt.
- CAL builds use Rust 1.90.0 and the original locked installer. The exact Console source does **not** track its API Cargo.lock; match the owner build with stable Rust, record the generated lock and actual toolchain. Binary digest equality between separately installed copies is an observation, not a reproducible-build or signature claim. CI requires network access to fetch/build. The process-level tests do not establish network isolation, physical reboot or actual mixed Docker-image/browser acceptance.

## D.4D.2b — cross-owner closure remains separate

The [Registry #8 handoff](https://github.com/OpenRGD/rgd-modules/pull/8#issuecomment-7248990829) and [Manager #1 handoff](https://github.com/OpenRGD/rgd-module-manager/pull/1#issuecomment-7248991177) have no formal return in their reviewed conversations or CAL #15 as of this implementation. No new Registry/Manager source is substituted in the replay.

- Registry: exact approved private descriptor/catalog identity and explicit Git/Cargo admission support or unsupported disposition; repeat applicable tests on that approved private catalog or hold. The legacy synthesized fixture is not admission.
- Manager: reconcile exact discovery/lock, catalog/profile separation, no implicit fallback, local receipt boundary, generic status semantics; later actual installation belongs to C.3. No premature cutover and no CAL-specialized generic resolver.
- Keep final D.4D.2 open even if bootstrap CI succeeds. E requires actual supported-host browser/API, network-isolated restart, retained volumes, mixed-image matrix, historical profile inventory/migration policy and zero-actuation acceptance. F requires explicit release/provenance approval. No operational code, schema, descriptor, release, deployment or hardware changes in this wave.

**Review rule:** success is determined by the actual new CAL CI at the reviewed commit and its evidence artifact, not this document. Do not infer execution from the implementation alone.
