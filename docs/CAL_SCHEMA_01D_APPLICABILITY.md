# CAL-SCHEMA-01D.1 — Evidence, Lifecycle & Applicability (candidate)

**Non-normative / offline / one scoped historical v0.1 measurement at a time.** Parent 01C #20 merged after 17/17 workflows at d0f477f58c66a0cc47621a11a27f9be78c89077b. This increment opens 01D with a machine-readable exact immutable applicability review and actual owner interoperability tests. No profile or operational schema migration, authentication, durable current-head service, effect authorization or real physical data.

## Source and owner review

- CAL 0.2.1 source package 292d42aab5e04392b736693233811734bffb603e. Actual legacy profile schema and Rust `verify()` via existing read-only CLI inspect. Legacy model_sha256, local seal and raw bytes are distinct. No change to package contracts/, src/, registry or CLI. Schemas isolated in tools/applicability/schemas/.
- EVOL #32/#34, #39, D.4 #42 e1b2440d18f0d177df407b3f7198cf0d839ca5f9 and latest D.5 #43 60ef1e97e4572e9f0b56bcd3a269063eae05352f. Reconcile [D4-02](https://github.com/OpenRGD/rgd-calibration/issues/17#issuecomment-7260782250) and [D.5 owner review](https://github.com/OpenRGD/openrgd/blob/60ef1e97e4572e9f0b56bcd3a269063eae05352f/contracts/evolution/v0.2.0/EVOL_D5_OWNER_RECONCILIATION.md). Recompute actual C.3 impact on trusted local exact inputs, using Core-CAL #24 06fd57f37b7dd810734873608e694e105258e0e0. No trust in caller-provided report or guessed graph aliases.
- Core-D #40 e793d29ea51b95635ed052e55feb88a56853bf34: actual EvidenceAvailability validator, reported not attested. No parallel availability vocabulary, ledger or Chronon creation. RI/Chronograf authenticated time, subject and access still pending.
- 01C actual isolated comparison tool recomputed from exact request bytes, not trusted submitted result.

## Record design

[Request schema](../tools/applicability/schemas/applicability-review.v0.1-candidate.schema.json), [result schema](../tools/applicability/schemas/applicability-review-result.v0.1-candidate.schema.json), [reviewer](../tools/applicability/review.py). No new durable robot, component, Life, EVOL or evidence identifier. The original request/result bytes have ordinary raw SHA-256 commitments, not a new canonical hash/issuer or signature scheme.

A request identifies one exact CAL profile artifact (raw hash, local seal, profile_id, legacy model digest), one measurement index and optional correction index with exact parameter/family/unit and logical joint, exact calibrated context and optional review context. Context includes qualified design source root, EVOL record ID + record digest + digest profile, instance namespace and reference, exact declared enrollment artifact, slot, component-instance claim, CAL hardware UID/firmware claim and exact conditions artifact reference. Literal legacy physical_instance_id must match instance_ref; unsupported alias/namespace interpretation is not guessed. The old hardware claim must exist in the actual sealed profile; relationship of opaque hardware ref to the physical slot is still unverified. Slot/joint linkage checked against actual EVOL declarations, not physical identity. Missing/removed/unknown slot is unresolved. Same record ID/different record digest rejects. Context refs are not attested or assumed to be current.

Only four implemented v0.1 scalar preview families supported by this first wave: joint zero offset, backlash, friction and damping factor. Exact dotted path/unit/operation and measurement/correction index; no transfer across model/instance or automatic typed data migration. Validation record evidence included along with measurement and correction evidence (unique scope exact union). Profile's historical lifecycle state retained verbatim; verified local seal not metrology. Current pose is never reconstructed from zero. Legacy profile fork semantics unchanged (clear old measurements/evidence/corrections on recalibration); no state changes performed here.

## Lifecycle and applicability

| Circumstance | Candidate outcome |
| --- | --- |
| Exact same declared model/body/scope | Review required; scope reuse can be requested, never granted |
| Changed context, replacement, relocation, maintenance | Revalidation review; old profile remains historical |
| Inventory correction | Applicability review, not proof of an intervention |
| Repair/failed/unknown report without successor | Previous-only review, no synthetic current body |
| Unknown/unreached graph | Dependency unknown; no preservation/invalidation |
| Cross-root or cross-instance | Hold, no profile transfer; actual C.4 mapping and owner decision required |
| Historical or withdrawal intent | Candidate recommendation only; never erase or revoke profile bytes |

A new CAL-only revision does not mint an AsBuilt successor or mutate calibration_revision_claim. For a successor and same design root, validate actual EVOL transition; for no successor validate actual report against prior revision. If exact source and conformance profile supplied, recompute actual C.3 graph and select only the exact parameter/node/unit row; output assessment digest and selected disposition. No passive report, blocked graph, ambiguous/missing exact target or missing successor remains unresolved. Complete case genealogy, accepted head, authenticated enrollment, firmware provenance, full physical dependency closure and current owner decisions remain absent. Cross-root comparison explicitly held, not a forged same-root result. Changes not backed by a report remain unresolved.

An optional predecessor raw result is checked against exact original profile, measurement selection and calibrated context; no overwritten review, no full historical chain or current-head verification. Reviewer/decision and review time are unverified claims; later authenticated owner receipt must bind exact request/result, profile, measurement/evidence scope, body/context, policy/issuer, time, expiry and revocation. No caller-supplied grant or accepted disposition field. Every result REVIEW_REQUIRED and all authority flags false. This is not a storage engine or lifecycle executor.

## Evidence and time

Preserve original CAL evidence ID, source_ref, digest, origin and observation kind. Explicit selected digest interpretation only: legacy_unqualified or raw_bytes_sha256_review. Legacy digest never silently migrated. Supplied bytes are already admitted by caller; no network/file resolution of refs, no vault, no access grant. Check exact bytes when permitted by declared review context, or report not supplied, mismatch, unknown domain, withheld. Actual Core-D EvidenceAvailability validated and bound to exact declared ref/digest; preserve all reported states and exact report byte hashes. AVAILABLE does not prove access or freshness; any MISSING/WITHHELD/REDACTED/ERASED report holds inspection of that evidence even when bytes supplied. Conflict explicit, not latest-state selection. No deletion, erasure proof, causal history, origin authentication or evidence time qualification. Raw source refs and hashes may be sensitive; keep local. A direct physical-origin claim is not independent measurement proof. Import/review time is not capture/exposure time.

Optional 01C comparison bound to exact proposed context, family, logical joint, canonical pointer and conditions. Recompute actual diagnostic, return its digest (local sorted JSON serialization only). Exact context match does not attest effective projection from profile, observation subject/time, uncertainty or a positive physical comparison. All existing RI metric-depth and Safety gates unchanged.

## Conformance / scope

Dedicated CI builds the actual pinned Rust passive binary and synthetic contract_exchange exporter. Reuse actual EVOL C.3 source fixture, adjust its declared nominal joint for the actual CAL fixture parameter, and invoke actual C.3 graph/transition and Core-D validator. Test-only records and raw packets, no physical observations. `32` new distinct test methods normal and -O, retained 01A/B/C and actual EVOL C.3 owner suite. Test altered schema-valid CAL profile, raw/legacy digest mismatch, exact selection/slot/body mismatch, direct/unreached/correction/no-successor/failed/unknown cases, withheld/conflicting availability, evidence gaps, predecessor and withdrawal, recomputed 01C context. No raw bytes or measurements returned in result. The CLI verifier writes only a private ephemeral fixture and original copy, never edits original artifacts. Trusted owner checkout/executable input (exact commits and clean tracked source, actual build in CI), not an OS sandbox, receipt or stable runtime ABI.

## Follow-on gates

01D.2 typed estimate/session and historical evidence manifests (including OCCHI recovery; explicit conversion to new immutable format, no v0.1 rewrite), independent reference/tolerance/uncertainty and typed parameter applicability. 01D.3 actual RI access/evidence/time and Core-C accepted enrollment/context + owner-authenticated reviewer/receipt, revocation/current head, durable compare-and-swap and crash/restart lifecycle; exact cross-model C.4 and owner dependency semantics, no transfer default. Negotiate Core packaging and DDTIP policy separately. EVOL-CAL-01 #17 remains open for all external-owner acceptance; no deployment, operational repin, new registry descriptor or actuation.
