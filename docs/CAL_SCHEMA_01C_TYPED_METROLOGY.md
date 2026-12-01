# CAL-SCHEMA-01C — Typed Metrology & Scoped Twin Comparison

**Candidate / offline / diagnostic only.** Based on merged CAL-SCHEMA-01B #19 at 1e2031bb896768f9d8544492a88c95cd52342f93. No normative Core change, no actual body/identity verification, no accepted calibration profile, no automatic DDTIP reaction. This is the first testable typed language for CAL-0.3A review, not a new installed module ABI. The new review schemas live in tools/metrology/schemas/, outside the frozen contracts/ tree. The CAL-021-D.3 package check detected the initial placement; relocated without weakening or editing that gate.

## Contracts and ownership

[Request schema](../tools/metrology/schemas/scoped-twin-comparison.v0.1-candidate.schema.json), [result schema](../tools/metrology/schemas/scoped-twin-comparison-result.v0.1-candidate.schema.json), [24 candidate family rules](compatibility/cal-metrology-family-map.v0.1-candidate.json), [offline comparator](../tools/metrology/compare.py). Reuse the 125-row register from 01A; two derived review families (relative transform combines two rows, topology delegates to EVOL). No new normative parameter IDs. Core main afe1a831b950a4e6560f0285a0103fc4eaa343b7, CAL package 292d42aab5e04392b736693233811734bffb603e, EVOL #39 4a14e72e0642d4a9345641f5aad70893daf20e8a. Same V1 design root and EVOL digest profiles, distinct raw artifact hashes. Actual owner schema shapes checked; not actual owner verification, source resolution or authority.

A request binds both roles (nominal/effective/observed), exact declared source root/profile, physical instance namespace/ref, as-built record ID/digest/profile, component/parameter/family, comparison context ref and raw artifact digest, typed quantity, uncertainty, origin, evidence state, and observation evidence/time ref. Nominal projected into the same instance context is a declaration, not a newly authenticated identity. All exact references are unresolved claims here. Legacy canonical paths must match existing register patterns and the declared logical component exactly; prospective paths remain owner-declared. No path alias, source lookup, URI fetch, hidden frame transform, context relaxation or cross-model value transfer. The three bases from 01B stay distinct. A physical observation role accepts physical_sensor or human_measurement *claims* only; generic derived/simulated origin stays unassessed until a future reviewed evidence chain establishes physical origin. Missing context, stale/incompatible/unresolved data, different root/body/context, missing time/evidence or unsupported family cannot produce numerical alignment. Actual freshness and authenticity remain external.

## Typed quantities

| Type | Representation / candidate metric |
| --- | --- |
| Scalar | Explicit unit and coordinate if needed; absolute linear difference (no angle wrapping or invented encoder conversion) |
| Vector | Bounded ordered values, homogeneous unit, exact frame; L2 for listed physical vector families; per-element for legacy D |
| Matrix | Bounded row-major shape; one homogeneous unit or one per cell; Frobenius for homogeneous scale matrices; camera K gets independent per-element residuals |
| Quaternion | xyzw, target_from_source active transform convention, explicit directed frame refs; sign-invariant relative angular distance |
| Rotation matrix | Row-major proper 3x3, same directed convention; relative SO(3) angle approximation |
| Rigid transform | Translation in meters + xyzw rotation, x_target = R x_source + t; separate translation L2 and rotation angle, no combined scalar |
| Enum | Exact symbol and exact enum domain artifact ref, equality/difference of declarations only |
| Topology reference | Exact graph artifact reference; EVOL C.4 typed owner mapping required; no topology equivalence from hash equality or textual IDs |

Canonical numeric input is bounded decimal strings, not JSON floats, exponent notation or platform-dependent serialization (at most 12 integral and 12 fractional digits). This is a candidate interchange decision, not a legacy encoding migration. Units explicitly listed; no automatic mm→m, deg→rad, offset or frame conversions. Use normalized reviewed quantities and retain original conversion evidence; future shared unit/frame convention belongs to Core. No global orientation metric from unqualified legacy RPY, no aggregate norm across mixed-unit K/P/Q. K shape and conventional last row checked, focal positive, units per cell; no proof of camera model, image mode or physical optics. P/Q are representation-only; legacy D exact coefficient convention is a declared context requirement. Matrix and quaternion sanity guards (1e-9 orthogonality/determinant, 1e-12 squared norm) are encoding/algorithm constraints, not physical tolerances. A reflection is invalid. Quaternion vs rotation matrix needs explicit conversion, no implicit equivalence.

## Uncertainty and numerical classification

Uncertainty has explicit unknown, standard_uncertainty with ordered axes, units and basis artifact ref, or full covariance matrix with ordered axes/units/basis. Nonnegative std, shape, symmetry and exact rational PSD checked; a covariance entry has the product of its two axis units. The basis ref is not resolved. No correlation/independence assumption, no propagation, no Gaussian guarantee or automatic conversion from standard uncertainty to expanded error bound; unknown is not zero.

Each assessed metric requires its own protocol artifact ref, unit, nonnegative tolerance T and independently supplied bound U on residual error. No default tolerance or bound. For d >= 0:
- within only if d+U <= T;
- outside only if d-U > T;
- otherwise indeterminate.

For scalar and L2/Frobenius use exact Decimal squared comparisons at precision 100 with bounded inputs; displayed sqrt is approximate, decision uses squared distance. Rotation uses atan2 of relative quaternion or matrix (sign-invariant, near pi well behaved) with explicit 1e-7 rad engineering numerical guard added to supplied bound, not a formally proven error bound or metrology certification. Exact collinear quaternion case produces zero guard. No aggregate across metrics or whole twin. Absent protocol leaves estimate with not_assessed and missing_metric_policy; stale or incompatible evidence leaves no metric. No current authorization ever results from this procedure.

## Example: scope of a stereo calibration

An immutable observed physical reference, when independently supported, could compare a typed relative rotation and translation under an exact frame pair/AsBuilt/mode context; it cannot infer A/B physical order, checkerboard scale, source exposure time, metric uncertainty or current applicability. Existing OCCHI replay is evidence of computational repeatability only. No raw Paky-01 data or measured values are fixtures. RI candidate remains metric_depth_allowed=false. Gyro bias and scale, prismatic/angular coordinates, mass and backlash have different units and explicit families; unsupported cases remain unassessed. No new runtime DDTIP policy or global twin score.

## Run and migration

Local Python review tool with jsonschema 4.23.0:

    python tools/metrology/compare.py request.json

Reads bounded regular JSON only, rejects duplicate/nonfinite input and unexpected fields; output schema requires all authority flags false, original request raw SHA-256 and exact claimed refs. No artifact fetch/verify, canonical writes, hardware, state promotion, profile seal or History writer. Input/output are review artifacts; do not use as live capability. Preserve CAL profile v0.1, passive report v0.2 and package 0.2.1 pins unchanged. No direct vector correction export, no migration or accepted tolerance catalogue. Existing report consumers require versioned owner review before any adoption.

Next: 01D immutable CAL applicability and evidence lifecycle, actual EVOL side-local integration, independent validated method/clock/evidence receipts and safe revision reuse policies. Core/Foundation owns shared units and frames; EVOL topology and mutation; RI/Chronograf evidence/time; DDTIP owner operational comparison policy; CAL metrology. No new duplicate identity, topology engine or time authority. CAL #17 remains open.
