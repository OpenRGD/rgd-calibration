# CAL-SCHEMA-01D.3B.2A — Authority & Approval Acceptance readiness

**Candidate / offline / actual positive acceptance HOLD.** Parent 01D.3B.1 #24 merged at d4478177435bc11887f8500310681998f7eba9c5 after 17/17 workflows. This increment implements a pre-acceptance owner exchange, not a CAL authorization service or actual approval. The requested milestone cannot yet close because actual owner prerequisites are not implemented/accepted. No schema/runtime/Registry changes outside isolated review tooling.

## Exact owner inputs

| Owner | Reviewed source and maturity |
| --- | --- |
| [Core-C.2C #49](https://github.com/OpenRGD/openrgd/pull/49) | 9cab96eb02d846c963bfe1bf102dd58d60408e21; actual previous DSSE binding verifier preserved |
| [Core-C.2D.1 #51](https://github.com/OpenRGD/openrgd/pull/51) | 470d98ebb33ec92d27db46828dda7762d9dc8740; [CI 46708451065](https://github.com/OpenRGD/openrgd/actions/runs/46708451065) SUCCESS, actual genesis-only quorum/issuer/status signature and scoped checkpoint reviewer; no holder/current authority |
| Core-C.2D.2–D.5 / C.2E / C.3 | Not available as accepted owner implementation in reviewed PR inventory; protected provisioning/currentness/rotation/recovery, holder/appointment and physical enrollment still HOLD |
| [PERIPH #4](https://github.com/OpenRGD/rgd-periph/pull/4) | f0ab5bb7edfb28c463879af02eeade53e5ba9baa, [CI 46706062300](https://github.com/OpenRGD/rgd-periph/actions/runs/46706062300) SUCCESS; actual stored RI owner boundary, mTLS deny checkpoint/ACK/durable fence, explicit synthetic grant association only. No CAL current authorization or instant remote revocation |
| [Chronograf issue #1](https://github.com/RobotChronograf/chronograf/issues/1) | main 80dc9cc3dd0cf16a94a0c6b08ce4c5a37ae6b5 unchanged; no direct qualified-time owner return or verifier located |
| [EVOL E.2 #50](https://github.com/OpenRGD/openrgd/pull/50) | 8eb2b8b2fff47d76b6b6d5800b3baaf96b3d8bc4; exact detached historical CAL refs, no effective correction or accepted current body |

Actual C2D.1 review imports exact unchanged C2C code, checked byte-for-byte in both pinned trees (prior identity/schema/validator files included). Original B.1 remains unchanged. Original PERIPH provider projection fixture and locks remain pinned to a17c841a21755aa3c72fc8a4d3137937b52137c8. Independent latest PERIPH stored-boundary conformance rerun in a separate process, not a CAL authorization adapter. No new issuer, root, credential, policy engine, time service, device, store or grant.

## Pre-acceptance contract

[Reviewer](../tools/approval/acceptance.py) / [result schema](../tools/approval/schemas/approval-acceptance-readiness.v0.1-candidate.schema.json). Narrow scope: exact original B.1 input packets and independently expected exact recomputed B.1 result digest; optional independent actual Core-C.2D.1 hierarchy packets and their owner expectation. Local trusted expectation object only, no wire, network, new signing format or receipt issuer.

Re-execute original B.1 actual session, evidence scope, signatures and appointment binding at the original supplied time bounds. Do not trust a submitted result, infer chronology, or treat historical C2C checkpoint as current. Require exact raw bytes of the same original PrincipalBindingClaim in the separate hierarchy lane; no issuer/subject alias or cross-appointment inference. Verify actual root quorum, scoped issuer and status signatures, exact independently provisioned anchor/hierarchy/current/retained checkpoints and actual C2B comparison. Require separate review key material/ID from every configured hierarchy root (including nonparticipating), issuer and status. Original and successor trust lanes remain distinct; no migration/rotation claim or reinterpretation of original recommendation signatures. Explicit absence of hierarchy produces HOLD with no C2C fallback.

The additional hierarchy supplied bounds do not renew the original signed recommendation, appointment, evidence, deadline or checkpoint. Check whether the original appointment/decision interval contains the second supplied bounds, using expiration exclusive; report outside, not an accepted extension or evidence age. Both sets remain unqualified, never a trusted current time. No global current-state or sequence across lanes asserted. Use exact owner pins and independently supplied expected hashes; the caller must establish trust outside this reviewer. A caller fabricating these inputs controls the review.

Actual CAL session metadata review preflights supplied availability. New lane expected digests and original-result digest held by supplied raw-domain aliases stop before replay or new owner packet inspection. B.1 independently checks original selected evidence/dependencies. No retrieval or global availability/erasure claim. Only already-admitted metadata supplied by caller, bounded input. Output retains exact digest commitments, scope and unqualified bounds; no raw claims, credentials, keys, payload or actual authorization.

All eight acceptance gates remain HOLD even on actual valid hierarchy signatures. A negative/revalidation/withdrawal recommendation is not an acceptance request, and is not an actual revocation/withdrawal. Every result REVIEW_REQUIRED and all authority flags false. This gate intentionally has **no positive branch** until real owner interfaces exist. No caller-supplied positive booleans, dummy verifier, synthetic authority service or policy bypass.

## Required owner returns before B.2 can close

| Gate | Owner | Required actual evidence (not a Boolean claim) |
| --- | --- | --- |
| Protected trust and current checkpoint | Core-C.2D.2–D.5, PERIPH | Authenticated protected anchor/hierarchy/current + retained state, rollback/rotation/deny/recovery, exact holder and scoped current-state receipt |
| Authenticated holder and appointment | Core-C.2D.3/4, C.2E, resource governance | Issuer-qualified principal, holder proof bound to exact challenge/session and appointment; actual role/competence, operator/reviewer independence per policy |
| Domain approval authority and policy | Resource governance, CAL, Safety | Independently authenticated domain appointment and approval disposition bound to exact recommendation, selected estimate, context, policy, evidence closure, purpose, validity and revocation; no implied effect grant |
| Qualified review and measurement time | Chronograf | Distinct original measurement/source receipt/arrival/import/review/acceptance relations and qualified uncertainty, exact scope and owner verification; unknown not fresh |
| Historical subject and accepted current body | Core-C.3, EVOL | Verified historical enrollment and component/slot evidence plus exact accepted current AsBuilt/head and revalidation on changes; no transfer by model/root equality |
| Current evidence access and origin | RI, PERIPH, Core-D | Actual current authorized purpose, authenticated source/subject, consent/availability and transitive closure; deny on revoke/expiry/missing/unknown, no renewed TTL |
| Independent metrology and typed applicability | CAL with independent reviewer, EVOL and policy owner | Actual independent reference and verified typed method/frame/uncertainty/tolerance, exact selected scope and current conditions; 01C diagnostics/01D.2 disjoint bytes are not certification |
| Durable acceptance and commit | Core/Forge, CAL, History | Accepted immutable owner decision, exact expected heads, atomic CAS and recovery, publication/History separately authorized; B.3C remains separate |

This table is a proposed owner interface requirement register, not a new trust protocol or normative receipt format. No signed recommendation can be used as approval, and no policy owner self-designates inside RGD. C2E consumer acceptance must test actual owner implementations (not fake providers); CAL can be one candidate consumer, RI/COG remain independent. Workload proposal is not human approval. A later actual approval must be rechecked at use/commit and fail closed on changed context/revocation, never resurrect from a stale receipt or READY acknowledgment. Accepted revision does not itself permit actuation.

## Conformance

26 new tests normal/-O, actual old B.1 replay, new real ephemeral Core-C.2D.1 signatures and owner fixtures, exact original claim and new configured role boundaries, actual rollback/revoke/quorum/expiry tests, original decision non-renewal, missing hierarchy and evidence holds, schema authority rejection. Retain original B.1, C2C/C2B/PERIPH projection and CAL binding/session/historical/metrology suites. Run actual independent PERIPH/RI D.2A stored-access revocation lab under its own pin; no CAL deployment or grant. No actual provider, keys, qualified time, reviewer, physical observation or production state. Test fixture inputs cannot establish owner authority. Do not publish private materials.

**GO:** 01D.3B.2A software candidate only after exact CI. **HOLD:** B.2B authenticated owner acceptance, remaining owner gates above; 01D.3C durable commit/recovery and manifest. CAL #17 and distribution #16 remain independent.
