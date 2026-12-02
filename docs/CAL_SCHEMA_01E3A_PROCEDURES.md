# CAL-SCHEMA-01E.3A — Guided Calibration Procedure Registry

**Candidate, offline supplied metadata review only.** Parent 01E.2B #28 merged at 096021b01dc29e1234973aca88b50f4cc96e10e3 after 20/20 exact-head workflows. The procedure registry is a description of research and validation requirements, not an executable recipe, procedure engine, physical preflight or admission. No motion, electrical test, device read, source change, approved calibration or current authority. 01D approval/commit HOLD, #16/#17 independent.

## Reviewed owner inputs

Use actual CAL 01E.1/01E.2A/01E.2B, Core-CAL #24, EVOL #53 and Core-D #40 exact pins in the registry. Reviewed [PROP-CAL-01B request](https://github.com/OpenRGD/rgd-calibration/pull/28#issuecomment-7343287125) (2026-12-02) and [PROPRIO recovery #2](https://github.com/OpenRGD/rgd-proprioception/pull/2) at 1649caac6c9f263cd7f9a89934f9b2302f3aa33b, public recovery and test map documentation only. No private recovered legacy source or physical evidence imported. See [specific owner return](handoffs/PROP-CAL-01B-RESPONSE.md). RI #19 exact 3430f4c8267fb0879c4f69692479325d869b3741 bounded logical delivery candidate, PERIPH #9 exact f63436682dcadc9874d72a373b546570945a51ba portable trace review; neither supplies actual calibrated joint acquisition or approval. Core witness #58 and Chronograf qualification work remain separate. No positive owner adoption of shared units or stable physical observation interface identified.

## Registry

[Registry](compatibility/cal-guided-procedures.v0.1-candidate.json), [closed schema](../tools/joint_model/schemas/guided-procedure-registry.v0.1-candidate.schema.json), [session binding](../tools/joint_model/schemas/procedure-session-binding.v0.1-candidate.schema.json), [review result](../tools/joint_model/schemas/procedure-session-review.v0.1-candidate.schema.json), [reviewer](../tools/joint_model/procedure_registry.py).

12 procedure descriptions partition the 27 scalar families exactly once (inspection has no output); this is a catalog of available research scopes, not a universal obligation to calibrate every parameter. One procedure per existing scoped single-joint v0.2 session. Required context and family/unit/range checks reuse actual 01E.1; no new units, coordinate mapping, canonical parameters or estimator. All physical_execution HOLD including stored-observation review. No executable fields, device address, command, executable method/threshold, hardware action, auto-start, read operation or lease. Future independently reviewed methods, instrument/protocol limits, uncertainty, time, identity, authorization and protective measures are not supplied by the catalog.

| Procedure | Families | Acquisition classification (not authorization) |
| --- | --- | --- |
| INSPECT | 0 | Offline inventory |
| ENCODER | 3 | Independent physical reference required |
| DATUM | 3 | Independent physical reference required |
| SAVED | 2 | Offline saved reference review |
| TRANSMISSION | 2 | Independent physical reference required |
| EFFICIENCY | 1 | Active method not defined |
| RANGE | 2 | Stored observation review |
| HYSTERESIS | 2 | Active method not defined |
| FRICTION | 5 | Active method not defined |
| COMPLIANCE | 3 | Active method not defined |
| ACTUATOR | 2 | Active method not defined |
| ELECTRICAL | 2 | Active method not defined |

A registry entry is versioned and selected by exact manifest procedure_ref (local cal-procedure: ID plus raw registry SHA-256) and procedure_version. All session/event bytes and role assignments are committed by detached binding; procedure selection cannot be switched without changed session bytes. Registry ID and procedure ID not new global identity. Reference to registry as a whole intentionally commits the versioned complete catalog. No network resolution, remote schema or dynamic registry override. v0.1 historical and v0.2 sessions unchanged; other sessions can exist without this optional review layer. A registry result is not a new session revision.

## Evidence and validation

Ten evidence role labels constrain purpose/origin claims. Required role coverage checked per estimate against actual transitive estimation evidence refs from the v0.2 reviewer, not inferred from arbitrary session rows. Every provided role must link exact evidence event ID and raw hash; at most one role per event; wrong role/purpose/origin rejected. Unassigned rows explicit. Required distinct roles may not use the same declared content digest via different aliases. This is a conservative role-coverage rule, not evidence authenticity or physical independence. Independent validation uses actual 01D.2 checks and a single selected estimate's declared method, pass claim and required validation role. Replay is not independent reference. Schema review suffices only for documented saved references, not physical calibration. All quantities remain declared estimates, not accepted parameters. No numeric defaults, statistical threshold, native resolution inference, safe range, or generated correction. Procedure review accepts no raw evidence content or correction request packets and never invokes the 01E.2A corrector; actual typed reviewer validates operation and source/lifecycle/metadata only. A complete role coverage result is precisely declared_role_coverage_only; missing or ambiguous roles, other estimates' evidence, replay-only, unresolved source or incomplete chain stay explicit. Underlying non-authoritative validation outcomes remain unchanged.

Reuse actual CAL/Core-D availability, including raw-domain digest alias holds. A hold on input model/registry/session/binding/AsBuilt/policy metadata rejects before source review; any supplied evidence hold prevents actual source review and correction projection through the underlying typed reviewer. Already-admitted metadata only; no vault/read grant, global erasure or current availability inference. No qualification by event order or receipt time. No status is physical GO, including offline review with declared coverage. All authority flags false.

## Owner gates / next

25 new tests normal/-O, actual CAL typed/session/joint/correction and original Core/EVOL/History source and availability validators, entirely synthetic fixtures. 01E.3B: independently admitted read-side evidence and reference binding; distinguish native original/normalized state and qualified time, instrument identity and conditions; no new reader. 01E.3C: versioned method, independent reference, uncertainty/tolerance/repeatability/negative validation with CAL and owners, no invented physical thresholds. 01E.3D: versioned Console Calibration Studio review on existing UI, no parallel store or dispatch. 01E.3E: actual non-actuating pilot only after explicit physical/support, exclusive owner/access, abort/restore and procedure acceptance. Active research procedures remain HOLD and outside these steps. Core vocabulary, authority, accepted current body and commit separate. No release or hardware change.
