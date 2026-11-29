# CAL-SCHEMA-01A — Canonical Calibration Parameter Reconciliation

**Candidate / non-normative / read-only review.** The [machine-readable register](compatibility/cal-parameter-register.v0.1-candidate.json) has 125 review rows. It covers all 24 legacy calibration leaf families (metadata included), every field in the existing CAL v0.1 profile and PositionObservation schemas, and a scoped list of future families. This is an inventory/crosswalk, not a parameter schema for operational calibration; the future-family list is not exhaustive. The [register schema](compatibility/cal-parameter-register.v0.1-candidate.schema.json) validates only this review format. No real robot values or raw data are included.

## Authority and source of truth

The goal is a self-describing, machine-readable RGD representation of everything needed to understand the robot and to determine what is known, unknown, valid, applicable or authorized. **One logical RGD source of truth is not one mutable file.** Model, instance, observation, estimates, approved revisions and policies have different lifetimes/owners. RGD must express exact versioned references and meaning; it must not duplicate live state, claim missing facts or depend on hidden module configuration for interpreting physical values.

- Canonical design source under spec/ remains the ideal model and declared applicability/parameter semantics. The existing instance-delta example lives in the V1 root today. V1 hashes all selected spec JSONC bytes, including calibration.jsonc; mutating the instance there changes the design root. Preserve V1 and legacy documents unchanged. A later explicitly versioned design/instance overlay packaging decision is required (01B).
- Instance calibration profiles, as-built references, independently verified measurement and validation records are immutable revisions outside the design-root source set. A logical RGD instance package should resolve these exact artifacts locally/offline using digest + schema/version + role/identity + applicability. A reference without resolvable, verified bytes is unknown, not truth. Core/Identity/EVOL/History owners must agree on transport and digest profile; do not invent a new universal ID/hash here.
- External large/private image or time-series data may remain outside the distributable model, with content-addressed references and controlled retrieval/retention. A complete export may include authorized exact attachments; a portable model must clearly indicate missing evidence. No raw Paky-01 data in universal schemas.
- One authoritative value per scope/revision. Derived artifacts (rectification, projection, Q, baseline, residuals) are tied to exact source parameters, mode, estimator and evidence; do not maintain a second independent editable copy. Live boot-scoped observations are not persisted as current pose; runtime Safety remains independently authoritative.

## Exact source baseline

Core main `afe1a831b950a4e6560f0285a0103fc4eaa343b7` (spec JSONC authoritative, standard strict mirror, default seed); CAL accepted package `292d42aab5e04392b736693233811734bffb603e` (package 0.2.1, report 0.2.0, profile 0.1.0), not a release. [Core-CAL #24](https://github.com/OpenRGD/openrgd/pull/24) `06fd57f37b7dd810734873608e694e105258e0e0` is a draft static consistency candidate. [EVOL #32](https://github.com/OpenRGD/openrgd/pull/32) and [#34](https://github.com/OpenRGD/openrgd/pull/34) are candidate reviews only. The current #16 replay is independent; no distribution/Console gate is closed here.

Read `canonical_paths` as observed legacy fields in spec (JSON pointer with whole-token * wildcard for map keys, **not** an executable query or alias). `related_core_paths` are related nominal/policy fields, never equivalent measured values. `cal_contract_paths` point to existing schema properties, not equivalence/migration. `value_type`, `unit`, `frame`, `validation_method` and `dependencies` include engineering proposals where current source is underspecified; no new normative types or accepted gates. `contract_owner` is proposed coordination responsibility. Review status distinguishes actual passive inventory, scalar preview, reference-only checks, existing candidate record shapes, isolated experiment, roadmap and cross-owner review.

## Verified support boundary

| Actual capability | Families |
| --- | --- |
| Passive inventory + unapplied scalar preview | Joint zero offset and backlash |
| Passive inventory only | Sensor XYZ/RPY mount deltas; camera K, D and distortion model |
| Scalar preview only, no inventory row | Joint friction/damping factors |
| Orphan/reference check only, no measured-value validation | Global mass and CoM deltas |
| Profile/position shapes | Scalar measurements/corrections, identity/evidence/validation claims, separate historical zeros and boot-scoped position |
| Isolated OCCHI tool only | Stereo R/T, K/D, rectification/projection/Q and residuals; no typed operational CAL producer |
| Planned | Typed quantities/uncertainty, session, relative transforms, temporal alignment, sensor/joint calibration and applicability |

Current CAL inventory checks vector shape, not physical correctness, and dotted paths admit only lowercase ASCII letters/digits/underscore. Do not interpret CAL report unit "camera_model" as the physical unit of each matrix entry. Preview has exactly four scalar families, no vector export, no auto-apply. Prismatic, coupled, non-kinematic and other robot types must be explicitly modeled, not squeezed into angular fields. Existing correction operations differ: additive, multiplicative, absolute. A rigid pose requires an explicit composition convention, not component-wise RPY addition.

## Findings and next steps

1. Legacy calibration metadata contains an unqualified empty-string digest placeholder and aggregate confidence/health/date. Separate root identity, per-scope uncertainty, applicability, integrity, metrology, approval and operational authority. No retroactive conversion.
2. The existing master meta-schema has no calibration-specific file pattern. Core-CAL 01B/C already review references and runtime severity conflict (MAJOR global no-motion vs local non-blocking). Reuse their candidate work; do not duplicate or silently choose a policy.
3. Current OCCHI historical replay shows complete data and equivalent numeric matrices but no captured board dimension in the historical capture contract, no independent physical scale/A-B verification and no synchronized exposure. Preserve original flag as historical declaration. A generic historical evidence reconciliation contract belongs to CAL-0.3A; no new physical assertions.
4. EVOL exact before/after/source context and review scope do not prove actual applicability. Agree on a versioned CAL-owned sidecar first, referencing immutable profile/measurement scope and digest, exact source-root profile, as-built revision, enrolled instance, hardware/firmware and evidence. No implicit transfer across models, no inferred alias; unknown/failed/partial/no-successor remain review required. Existing fork discards measurements/corrections/evidence; no silent carry-forward.
5. 01B design/instance authority and packaging; 01C typed metrology and frame/unit conventions; 01D lifecycle/applicability/evidence and EVOL owner return; 01E/F family extensions; 01G compatibility/conformance; 01H Core normative review. Align with CAL-0.3A/B/C rather than parallel implementation. Shared RI/Chronograf/Identity/Safety contracts are dependencies, not local substitutes.

## Review gate

Dedicated CI validates the closed register schema, exact source checkouts, all existing canonical leaf family coverage, source references and all CAL profile/position property paths. It builds the actual accepted passive binary and checks report family/unit coverage, no preview/physical claims and unchanged original source. Negative tests exercise missing fields, orphan paths, overstated support and authority. This is review coverage, not a strict universal runtime schema nor a proof of physical calibration. No normative spec, mirror, seed, manifest/hash, existing CAL ABI or operational code changes.
