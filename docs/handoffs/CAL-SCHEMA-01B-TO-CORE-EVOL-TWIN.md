# CAL-SCHEMA-01B → Core/Forge, EVOL, Identity, Twin/DDTIP owners

Candidate architecture review; [decision record](../CAL_SCHEMA_01B_INSTANCE_ARCHITECTURE.md), [change matrix](../compatibility/cal-instance-twin-review.v0.1.json). No new ABI or normative field.

Core/Forge: one logical RGD composition, distinct exact design root, as-built, calibration, evidence/validation, visual, policy and package references. Keep V1 and legacy bytes; negotiate new packaging/manifest profile, requiredness, digest/record resolution, privacy and offline completeness. Do not mint a new ID/hash/authority here.

EVOL: use #32/#34 and #39. Pure calibration/re-estimate/reconciliation/condition observations do not require AsBuilt successor. Reported physical interventions use actual HardwareMutationEvent, material inventory correction uses InventoryCorrectionEvent. No successor can be legitimate; unresolved work remains review-required. Existing AsBuilt calibration_revision_claim is historical context, not mutable head. No cross-root value/profile transfer. CAL #17 stays open; 01D owner-specific applicability and actual interoperability pending.

Core-C/Identity: reuse #38 exact association, not new identity namespace. New CAL ref changes calibration/package context; exact AsBuilt or source change requires owner association review. No automatic robot/Life/DID/RIN/epoch/fence change. Current accepted binding/authority external.

Twin/DDTIP: separate nominal→effective, effective→observed and nominal→observed, per scoped quantity. Distinguish expected declared deviation from numerical consistency, unknown/stale/incompatible, out-of-tolerance and independent acceptance. Do not compare hashes as physical equality or grant control. Original historical DDTIP full source not reopened; current Italia Robotica twin repos are README-only at recorded pins. Need owner review of comparison dimensions, policy mapping and eventual interface; no second comparator or safety lock. 01C/01D before operational acceptance.
