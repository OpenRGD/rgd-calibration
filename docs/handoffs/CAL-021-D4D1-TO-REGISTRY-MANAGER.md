# HANDOFF — CAL-021-D.4D.1 → Registry / Module Manager

2026-11-29 — GO for parallel source review only; no publication, install, enable or deployment.

CAL [#14](https://github.com/OpenRGD/rgd-calibration/pull/14) merged at `b4fab56ea049b29f1308d678f7964ba7c2c0242f`. Keep old CAL 0.2.0 source `81700401e2fa6d370a86b6c1f5a48802bc5f1fc7` and candidate package 0.2.1 source `292d42aab5e04392b736693233811734bffb603e`. Original D.4A helper `d4ead1d0907530c210a4350027521ceb87377fbb` remains the Console test pin. Console #24 head `adad4e70d4202a8e6fc20c51a3fea37650f81a17` passed the real private-catalog API/Agent integration; no deployment. See [reconciliation](../CAL_021_D4D1_CONSOLE_RECONCILIATION.md).

## Registry — D.4B

Continue the original [request on #6](https://github.com/OpenRGD/rgd-modules/pull/6#issuecomment-7234707678) through the existing stacked publication/provenance/admission work, in particular [#8](https://github.com/OpenRGD/rgd-modules/pull/8). Return exact reviewed source/descriptor/index identity, test run and explicit decision for Git/Cargo distribution: supported under a reviewed policy, or unsupported with open requirements. No substitution of the wheel trust model or D.4 CI digest for an installed receipt. Private review only. Preserve old catalog/descriptor bytes; no public entry or release promotion.

## Module Manager — EXT-01C.2 and future C.3

Use CAL as one generic regression case for exact module_id/version/source/artifact/profile selection and deterministic dependency lock, with no ambiguous latest, implicit provider or fallback. Keep legacy local status distinct from authenticated preview; neither grants installation or execution. Include explicit absent, source-only, ready and tampered status; preserve the old/new installed identities and receipt checks in the later C.3 adapter, not a new CAL-specific installer. Registry owns admission, Manager owns generic plans and lifecycle, CAL owns inspection and evidence. No actual install or runtime work requested in C.2. Return exact PR/head/CI and compatibility/gaps to the CAL D.4D.1 coordination PR; do not repin automatically. Standalone [Manager #1](https://github.com/OpenRGD/rgd-module-manager/pull/1) is the owner line; Registry staging #9 remains historical and must not merge.

D.4D.2 can replay existing legacy-backed conformance independently; formal closure requires the Registry return and reconciled relevant Manager compatibility. E/F remain gated. No physical authority, device access, profile mutation or release approval.
