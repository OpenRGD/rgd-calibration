# CAL-SCHEMA-01B — RGD Source of Truth, Instance Architecture & Twin alignment

**Design candidate / non-normative / offline.** Builds on merged [CAL-SCHEMA-01A #18](https://github.com/OpenRGD/rgd-calibration/pull/18) at c2e7b563176b9b8418f14dddf03038d74f727189. [125-row register](compatibility/cal-parameter-register.v0.1-candidate.json). [Machine-readable architecture/change review](compatibility/cal-instance-twin-review.v0.1.json) covers 17 cases and 9 logical roles, not a new runtime/identity/package schema. No physical approval.

## 1. One logical source of truth, several immutable revision axes

An RGD artifact should be sufficient to reconstruct the declared state of an embodiment at a specified revision, with all required semantics and exact resolvable dependencies. Consumers must not need hidden CAL private settings to interpret a correction. "Source of truth" means a traceable authoritative representation of **what is known and what remains unknown**, not proof that every assertion is true.

- Model/design: immutable nominal source and its qualified root. Preserve existing OPENRGD_SOURCE_TREE_SHA256_V1; the legacy calibration.jsonc inside spec is committed. Do not exclude it from V1 or normalize existing records. A new packaging profile and any reference/template split require Core adoption.
- Instance: independent accepted physical identity/enrollment and exact declared as-built revision, including component and slot distinctions. CAL references rather than mints identity.
- Calibration: immutable reviewed profile revision scoped to exact model/as-built/component/firmware/environment and evidence. A candidate or historic profile is not current. Keep observed values, estimates, corrections and reviewed validity/applicability distinct.
- Visual assets, evidence, policy, runtime/session and derived views have distinct roles. An ordinary sensor sample is not an RGD design revision. Large/privacy-sensitive evidence may live externally; exact content commitments and availability are explicit. Missing evidence is not a successful resolution.
- Package: propose a Core-owned manifest joining immutable role references (with role, owner schema/version, qualified digest, exact record/ref, scope and requiredness) and optional authorized embedded attachments. Offline resolution of all required dependencies is a portable-export goal; unresolved required refs prevent a complete claim. No credentials, leases or live permissions in a portable RGD. Optional/excluded scope is explicit, not an implicit waiver. Artifact byte digest, canonical design root and record digest are separate. No new RGD ID/hash algorithm, self-reference or trust issuer here. Official Forge/publication remains separate from local candidate assembly.
- A package is an as-of snapshot, not the current-head authority. Resolve accepted current references through their owners; immutable refs never retarget silently. Composition must reject mixed scopes, missing required refs, incompatible versions, same record ID/different bytes, stale/revoked context and competing heads. A later package may select new CAL with the same AsBuilt; no rewriting or resealing either predecessor. No duplicated editable value in Twin-B or Console.

## 2. EVOL boundary — change of body vs change of knowledge

Use actual [EVOL v0.2 lifecycle](https://github.com/OpenRGD/openrgd/blob/4a14e72e0642d4a9345641f5aad70893daf20e8a/contracts/evolution/v0.2.0/README.md) and [D.2 reconciliation](https://github.com/OpenRGD/openrgd/blob/4a14e72e0642d4a9345641f5aad70893daf20e8a/contracts/evolution/v0.2.0/LIFE_BINDING_RECONCILIATION.md). Its three records are HardwareMutationEvent, InventoryCorrectionEvent, AsBuiltRevision; no CAL-only event type. A profile commit alone changes knowledge and package context, not declared component inventory. AsBuilt's existing calibration_revision_claim is point-in-time historical context, not a mutable current pointer. Do not create an AsBuilt successor solely to refresh that claim. Conversely a measured deviation is not proof of a replacement, a mechanical action or a new component.

| Case | Route | Revision consequence |
| --- | --- | --- |
| Recalculate, reconcile historical metadata, or approve new offset | CAL | Candidate estimate or new CAL revision; AsBuilt unchanged |
| Drift/wear or transient pose/load | Observation / CAL review | Scope-dependent revalidation, no assumed mutation |
| Reported replacement/relocation/permanent configuration change | EVOL HardwareMutationEvent + CAL review | New AsBuilt only for material declared slot delta, exact evidence and valid lifecycle |
| Reported repair, partial/failed/unknown intervention | EVOL report + CAL review | May have no successor; uncertainty preserved, never infer unaffected |
| Discovery/correction of substantive inventory error | EVOL InventoryCorrectionEvent | New declared AsBuilt where justified, not a fabricated physical event |
| New model | Core design revision + EVOL C.4 mapping review | No cross-root transfer of instance corrections; report actual intervention separately |
| Visual-only change | Visual owner | Separate asset revision, no automatic physical mutation |
| Reboot | Core-C / runtime | New boot context; live pose invalid if reference absent |
| Life rebinding | External Identity | Exact authorized binding review; not CAL or EVOL issuance |

If a calibration procedure includes actual mechanical work, represent the intervention and the measurement/estimate/commit as separate records. Never infer EVOL causality from numerical differences. EVOL #32/#34 scoped impact remains a recommendation, unknown/unreached not unaffected. No auto-invalidation or auto-preservation; old calibration stays historical. Proposed 01D immutable applicability sidecar and exact scoped owner decision must resolve whether measured scope remains usable. Do not embed this matrix as a second EVOL lifecycle engine.

## 3. Identity consequences

Reuse [Core-C v0.1](https://github.com/OpenRGD/openrgd/blob/4286f632120d94d8f042737fcf5ce92e55adaeb4/contracts/identity/v0.1.0/README.md) and [EmbodimentAssociationClaim](https://github.com/OpenRGD/openrgd/blob/4286f632120d94d8f042737fcf5ce92e55adaeb4/contracts/identity/embodiment-association/v0.1.0/README.md) from #38, and EVOL #39. These are candidates with false verification/authority flags.

| Axis | Ordinary calibration commit | AsBuilt change | Design/model change |
| --- | --- | --- | --- |
| Canonical source root | unchanged | unchanged if same design | new root when canonical bytes change |
| Exact as-built record ref | unchanged | new if material declared delta | review mapping, no automatic physical revision |
| CAL revision ref | new immutable reviewed ref | review applicable scopes, no silent reuse | review; no transfer |
| Package/artifact bytes | changed if composed snapshot changes | changed if selected snapshot changes | changed if selected snapshot changes |
| Slot ID vs component instance claim | no CAL issuance | slot may stay while unit changes; owner establishes claim | explicit mapping only |
| robot_id / enrollment / RIN / DID | no automatic change | external identity review if applicable | external review; not determined by root |
| life_id | no automatic change | no automatic change | no automatic change |
| Exact binding/association | preserve if exact bound records unchanged; context refresh as needed | old association no longer applies to new exact AsBuilt; review new claim | review source binding and association |
| Runtime/boot/session and fences | no automatic rotation by CAL | external context owner may close/fence affected Work | same; no authority minted by CAL |

Changing a physical or calibration revision does not in itself change identity. Existing Core-C exact association binds record_id + raw hash for Life/Binding and EVOL record_id + record_digest + digest_profile for AsBuilt, plus source root and enrollment claim. Same ID/different bytes is a review conflict under this candidate. Do not reinterpret old model_sha256, description hash, Forge ID, package ID or artifact ID. No automatic Life continuity, split, enrollment, activation epoch or role fence from a numerical mismatch, part-count rule or calibration update. Runtime receivers must use actual owner context and current grants; no new role manager here.

## 4. DDTIP — describe a difference without losing the twin

Historical DDTIP (Dual Digital Twin Integrity Pairing) distinguished canonical immutable Twin-A and locally evolutionary Twin-B; historical project reconciliation describes structural, semantic and volitional diffs and graded responses. The digital-twins repository at a765990f6e91391ec6b44335f7ce5880be88753e and digital-twin-runtime at ef172ece9e7ce86743d83d7cb606e65b3c7f134a were inspected: both contain README descriptions of the A/B pairing; no implemented comparator/schema was found in those trees. The original historical patent material was not independently reopened; this proposal uses the recovered historical reconciliation as background, not proof of an existing verifier, patent status or approved SHA3-512 profile. Preserve Core V1/owner digests. No new DDTIP service or safety-lock implementation.

Propose three independently scoped comparisons instead of a Boolean "is twin":

1. Twin-A nominal design vs Twin-B effective declared model: intentional declared/calibrated differences can be represented. A difference is not necessarily tampering or failure.
2. Twin-B effective model vs physical observation: compare the predicted/effective quantity and independently supported measurement at exact scope/time/conditions. This is the physical consistency question; nominal fit alone insufficient.
3. Twin-A nominal vs physical observation: optional diagnostic; never use it in place of #2 or assume the nominal reference is the correct operating target.

A portable report should express per-parameter/family scope (canonical parameter ref, logical component/slot, frame, unit/type), comparison basis, exact reference and observed artifact/revision refs, algorithm and conditions, observation origin/freshness, mapping compatibility, numerical residual, externally reviewed tolerance source and uncertainty, difference provenance and review disposition. Distinguish not observed/unresolved/incompatible/stale from observed mismatch. Distinguish expected declared difference, reported physical change, unknown condition and unapproved deviation. "Candidate explained" does not certify that correction is accurate or accepted. A correct source hash is not evidence of physical similarity, and distinct valid hashes are expected for different revisions. Identity, integrity, physical alignment, metrology, applicability and operational authorization are independent.

For a scalar-only **illustration**, use a supplied bound U on residual error and supplied tolerance T, in exactly the same unit/frame and comparison context. With absolute residual d, lower=max(0,d-U), upper=d+U. If upper <= T the supplied interval lies within declared tolerance; if lower > T it is outside; otherwise indeterminate. Missing U/T, unknown evidence, incompatible scopes, unverified units/frame or stale context => not assessed. No arbitrary universal thresholds, no conversion of RMS fit to physical uncertainty, no covariance combination assumption. This is an interval arithmetic example, not an approved metrological protocol. Orientation, topology, vectors and time require owner-defined metrics/conventions in 01C. A numerical result never grants permission. Qualitative differences do not become a zero residual.

Illustrative review: a nominal joint offset of 0 rad and a documented proposed offset of 0.02 rad can differ by design while the effective model may be consistent with a physical observation near 0.02 rad. A separate unexpected 0.10 rad residual against the effective model may trigger review; no inference of a specific hardware cause. A missing measurement must display UNKNOWN, not MATCH. For optics, K/D/R/T and rectification are distinct raw/derived quantities; a repeatable estimate remains unverified in physical scale/identity until independently validated. Do not use historical camera values as normative fixtures.

For a twin view, display exact compared versions, covered scopes and unresolved/missing/failed comparisons; allow partial correspondence without claiming whole-robot equivalence. No average confidence score that can hide unknown or unsafe scopes. DDTIP policy/operational owner decides response using separately authorized current state, not CAL; F-API external attestations and historical security responses remain independent owner proposals.

## 5. Ownership, migration and next gates

Core/Forge owns package semantics and source profiles; EVOL inventory lifecycle; Core-C/Identity enrollment and binding; CAL metrology, immutable calibration and applicability; RI/Chronograf/History observations and time/history; Perception derived interpretation; Console presentation; external Safety authorizes effects. DDTIP consumes reviewed scoped comparison, not an alternate writer. Do not overwrite existing spec/mirror/seed, old profiles or reference hash. Legacy export is possible only by explicit compatibility mapping; unsupported typed fields remain sidecar with unknown representation, never flattened or dropped silently.

This wave includes a review-only scenario matrix and small scalar-interval conformance illustration. CI checks exact owner source pins and existence of actual EVOL/Core-C/CAL record roles, false-authority properties, matrix invariants, and negative cases. It does not execute an EVOL intervention, prove actual identity, resolve a real RGD package or validate a physical twin. 01C typed quantities/frame semantics; 01D exact applicability/EVOL/identity interoperability and authenticated owner decisions; Core/Forge must negotiate 01B package revision before normative adoption. Keep CAL #17 and independent D.4 distribution gates open.
