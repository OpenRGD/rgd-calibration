# CAL-SCHEMA-01E.1 — Joint & Actuator Calibration Parameter Model

**Candidate / non-actuating / source review only.** Parent 01D.3B.2A #25 merged at b8641d81fa38be7c45cd54c24af630c10d5b6f93 after 18/18 CI. 01D.3B.2B and 01D.3C remain HOLD; no accepted calibration or motion. This increment returns to metrology independently of identity/approval work.

## Exact source crosswalk

[27-family register](compatibility/cal-joint-actuator-families.v0.1-candidate.json). Core main afe1a831b950a4e6560f0285a0103fc4eaa343b7, Core-CAL #24 06fd57f37b7dd810734873608e694e105258e0e0, EVOL E.3 #53 74256e7b4e675f437d79a011a5ea04fd441aec01. Reuse 01A register (125 rows) and actual Core-CAL / EVOL Foundation resolver. All listed source paths are reviewed existing families in canonical spec and strict mirror, not guaranteed present for every robot. Wildcard is a whole map-key token, not alias or executable path. Roles distinguish legacy corrections, nominal model/catalog, identity/mapping and policy, not measurement equivalence.

- description: nominal joint kind, axis, connectivity, angular limits, actuator relation, mechanical reduction and polarity.
- actuation_library: catalog motor/electrical/mechanical declarations (internal gear ratio, motor inertia, torque constant, resistance/inductance etc.). Catalog values are not measured instance values.
- actuation_topology: control profiles, mapping, transmission efficiency, application limits. Mapping key is not necessarily a joint ID or the actuator ID in description.
- actuation_dynamics: model-level electrical/rotor data, joint-level friction, inertia, compliance and limits. `joint_dynamics_map` keys may be actuator names with explicit target_joint_ref_str. No alias by matching strings or guessing hip/knee.
- calibration: existing angular offset/backlash and multiplicative friction/damping declarations. Legacy zero fields in CAL profile separate encoder/mechanical/kinematic/initial/rest. No automatic migration or calibrated values inserted in the model tree.
- HAL/firmware: hardware/driver/firmware claims and safety invariants; no authoritative encoder native semantics in inspected file. Controller gains, catalog capacity, firmware limits, measured range and safety policy must not be conflated.

## Model

[Request schema](../tools/joint_model/schemas/joint-actuator-parameter-model.v0.1-candidate.schema.json), [review result](../tools/joint_model/schemas/joint-actuator-parameter-review.v0.1-candidate.schema.json), [reviewer](../tools/joint_model/review.py). One logical joint coordinate in this first profile (REVOLUTE, CONTINUOUS candidate, PRISMATIC), optional single declared actuator/slot/instance and firmware artifact reference, optional encoder and transmission relation. A passive joint is allowed. Separate joint and actuator coordinate kinds and frame refs. Encoder may observe either input or output. Native count representation with declared counter semantics and boot/persistent claim; unknown allowed, no guessed turn unwrapping, current pose or boot continuity. Homing requirement and procedure ref are declarations, not runnable procedures.

27 distinct parameter families, one sample per family per scoped packet; repeat observations remain separate evidence/records. Scalar measurement/estimate/historical declaration, explicit coordinate, unit, unknown or standard uncertainty in same unit with method ref, method and exact evidence refs, conditions artifact and exact declared source/AsBuilt/instance. No implicit observed-to-estimated-to-applied conversion. Reuse exact 01C Decimal representation; **new compound-unit labels are proposed locally** for review with Core, not a normative unit system, no conversion/normalization or covariance in this first scalar profile. Existing 01C session/comparator family map remains unchanged; do not assume new rows are consumable there until versioned adoption (01E.2). No accepted correction/preview, output commands or firmware setting changes.

| Group | Parameters |
| --- | --- |
| Joint reference | offset; mechanical/kinematic/initial/rest |
| Encoder | native zero count; counts per rad/m; sign; metadata reference scope |
| Transmission | output-per-input positive magnitude, separate sign, efficiency |
| Geometry / observed range | backlash, hysteresis width, lower/upper observed bound |
| Dynamics | friction/damping multipliers, Coulomb/viscous friction, damping, stiffness, compliance, reflected inertia/equivalent mass |
| Actuator | rotor inertia/equivalent mass, effort constant, phase resistance, phase inductance |

Ratio direction explicitly defined as **output coordinate magnitude per input coordinate**, unit rad/rad, m/rad, rad/m or m/m, sign separate. Not necessarily vendor reduction ratio or internal gearbox. Encoder scale and polarity independent from transmission magnitude/sign; no automatic sign reversal from negative firmware ratio. Coupled/nonlinear transmission only an external relation artifact reference, no flattened scalar or fabricated independence. Multi-DOF joints, differential/spherical/floating, nonlinear and coupled systems, multiple encoders, native voltage/resolver and full-width counters require reviewed successor profile. No homing, end-stop test, motor excitation, gain tuning or movement. Observed lower/upper bounds only in reported conditions; partial allowed, reversed interval rejected; even full observed interval is not a safety envelope. Continuous observed window is not a mechanical limit. Reference/rest not automatically approved or even reachable. Safety owner independent.

The reviewer validates actual EVOL record and exact source/instance/AsBuilt references; selected slot must be PRESENT_REPORTED with exact component claim and joint membership. Use actual Core snapshot and EVOL FoundationResolver on private copy, then actual Core document binding for selected joint kind and explicit nominal actuator-to-joint/component-model declaration. Catalog resolution must be explicit. This is only consistency of declarations, not actual slot-to-actuator enrollment/encoder/firmware binding. Source errors remain unresolved; owner gaps preserved. Do not assign arbitrary physical mappings from matching catalog names. References to nominal parameter paths in registry are source crosswalk only; this implementation does not read or compose nominal numeric values or produce effective Twin-B. Core source/root, hash policy and old calibration ABI unchanged.

Result retains raw request/AsBuilt/source-policy and exact local owner-resolution digest, present/missing applicable families and scope diagnostic. Missing family is inventory gap, not failed calibration or mandatory requirement; applicability to an actual technology must be owner-reviewed. No media retrieval, current evidence authorization, independent reference check, current head or physical metrology. All authority flags false. This is not a hardware driver, runtime guard or accepted profile.

## Conformance and next step

30 new methods including real pinned Core JSONC/strict mirror/seed path coverage and actual EVOL/Core Foundation resolution in synthetic private fixtures. Python 3.10/3.12 normal/-O, original Foundation suite and 01A/01C regressions. No real robot or hardware evidence; no deployed code. No new canonical schema, frozen contracts, registry or Rust package changes.

01E.2: shared typed unit and coordinate conventions / versioned parameter/session crosswalk (including exact nominal parameter binding, paired encoder/actuator observations and explicit correction operations); 01E.3: guided non-actuating data acquisition and independent reference procedures with CAL/RI/PERIPH/Body Adapter/Safety review. Active test plans, output commands and application remain separate HOLD. Core-C.2D.2 #52 now candidate; 01D.3B.2B authority dependencies and durable commit remain independent. No EVOL event for pure CAL knowledge; physical adjustment/mutation or material inventory correction follows existing EVOL owner. No current identity, accepted body or cross-model transfer.
