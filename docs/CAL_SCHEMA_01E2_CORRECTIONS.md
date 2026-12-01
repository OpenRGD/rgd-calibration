# CAL-SCHEMA-01E.2A — Typed Parameter & Correction Reconciliation

**Candidate / non-actuating / diagnostic only.** Parent 01E.1 #26 merged at e154f1a8cbb9465111c1406b98c89418b42847d6 after 17/17 workflows. No effective accepted calibration, normative schema, profile mutation, runtime or device change. Approval gates 01D.3B.2B/C remain independent.

[27-family rules](compatibility/cal-joint-correction-rules.v0.1-candidate.json), [request](../tools/joint_model/schemas/joint-correction-review.v0.1-candidate.schema.json), [result](../tools/joint_model/schemas/joint-correction-review-result.v0.1-candidate.schema.json), [reviewer](../tools/joint_model/correction.py). Reuse actual 01E.1 and 01C bounded Decimal; Core-CAL #24 06fd57f37b7dd810734873608e694e105258e0e0; EVOL #53 74256e7b4e675f437d79a011a5ea04fd441aec01; Core-D #40 e793d29ea51b95635ed052e55feb88a56853bf34. No normative unit adoption. Compound labels still proposed.

## Scalar operations

One immutable 01E.1 sample per request, exact original model/AsBuilt/conformance bytes and sample index/family. Distinct interpretation-method ref is a declared method, not proof. One explicit nominal file/raw hash/JSON pointer/unit/coordinate and target family, or null for record-only. No editable nominal input, automatic target selection or stacking.

| Operation | Operand | Candidate projection |
| --- | --- | --- |
| record_only | Original sample, no nominal target | None |
| absolute_override | Absolute measured/estimated sample | x = sample |
| additive_delta | Derived exact difference, sample minus nominal | x = nominal + (sample - nominal) |
| multiplicative_factor | Declared dimensionless positive factor | x = nominal * factor, one specific coefficient |

Additive here is the exact derived representation of an absolute candidate, not an independently measured delta or permission to apply twice. Legacy joint.zero_offset lacks a qualified scalar nominal datum; record only, no guessed zero or reapplication of existing legacy delta.

Ten absolute-quantity families support explicit projection: backlash, Coulomb/viscous friction, damping, stiffness, reflected inertia, rotor inertia, effort constant, phase resistance and phase inductance. Two factors multiply a single chosen coefficient: friction factor targets Coulomb OR viscous coefficient; damping factor one selected damping term. Remaining 15 families record only, including encoder, zeros, rest/initial reference, measured limits, hysteresis, output-per-input/direction/efficiency and compliance. All 27 support record-only. Historical declarations not automatically promoted. Current nominal physical fields angular, except electrical resistance/inductance which are coordinate-independent. No angular-to-linear substitution, inverse reduction, reciprocal compliance, sign inference, controller gain, safety or firmware setting changes. No coupled/nonlinear/transform composition yet.

## Source and arithmetic

Use private stable Core snapshot, actual 01E.1 review and actual EVOL FoundationResolver. Match exact qualified root, body and declared joint/actuator relation. Recompute owner resolution on same copy and require digest equality. Resolve nominal only if classified REQUIRED/OPTIONAL, present and exact owner raw commitment. Core fragment-covered files use actual document() checks. actuation_dynamics has no full Core fragment rule: exact root/raw commitment and conservative parser plus narrow local field checks, explicitly not complete semantic validation. Dynamics row key is not actuator ID; require exact target joint/component model and unique matching row, one declared actuator for joint. Catalog/model rows match component model and explicit base model ref where applicable; not modifying catalog. Unresolved root/catalog produces no projection; invalid hash/path/unit/scope/operation/range rejects. Unresolved owner gaps remain.

Exact lexical decimals from Core's validated comment-stripped JSONC, no binary64 round-trip for arithmetic. Precision 100, bounded 01C input/output representation; reject nonrepresentable result rather than round. No covariance or uncertainty propagation; candidate uncertainty unknown (not zero), original sample retained via exact digest. No accepted Twin-B state or source-tree change.

## Session bridge

Optional exact actual 01D.2 terminal session candidate and selected estimate/correction for four legacy scalar families. Same source/instance/AsBuilt/conditions, legacy parameter path, unit, frame label, equal Decimal estimate/candidate/sample and exact algorithm ref, unknown uncertainty, qualified raw-domain estimation evidence set. Preserve original operation or explicitly record-only. Recompute actual session review, Core-D availability; any supplied held evidence blocks bridge. No raw retrieval, identity, current access, independent metrology or qualified time. Not a general session upgrade: new compound families require versioned typed session extension (01E.2B) with Core unit/coordinate review. Existing 01C and 01D.2 schemas unchanged.

## Tests and gate

30 new tests normal/-O, actual Core/EVOL/01E.1 and actual 01D.2/Core-D sessions with synthetic inputs. Retain 01E.1, original Foundation, 01A, 01C and session regressions on Python 3.10/3.12. Initial CI detected an overbroad test on the substring `limit` (catalog Kt lives in `performance_limits`). Corrected to exact forbidden policy/limit leaves, with positive Kt and negative peak torque pointer tests; no relaxation of the runtime allowlist. All outputs REVIEW_REQUIRED, all authority flags false. No physical data, hardware, runtime, registry or frozen package change. 01E.2B shared typed session and unit adoption, 01E.3 independent non-actuating procedures. #17 and distribution #16 independent; 01D approval and commit HOLD.
