# OpenRGD Calibration — Master Development Checklist

**Status reviewed:** 2026-11-29  
**Scope:** `OpenRGD/rgd-calibration` (Rust, offline-first, hardware-agnostic) and its versioned contracts with Canonical Core, Module Registry, Console, Chronograf/Chronon and Somatic Runtime.  
**Rule:** `[x]` means verified in the existing source/CI **for that scope only**; `[ ]` means not yet proven or implemented. Passing synthetic tests never constitutes a physical robot calibration.

## Goal / definition of product

A robot must be able to distinguish its **ideal theoretical body**, **measured physical body**, **uncertainty**, **current position observability**, **reference/rest configurations**, and **calibration lifecycle**. The module proposes or validates evidence-backed *instance corrections*, but does not redefine the ideal RGD model or authorize actuation.

```text
Canonical RGD description (immutable theory)
        + verified physical instance identity
        + independent timestamped physical evidence
                         |
                         v
   Discover -> Inspect -> Prepare -> Measure -> Estimate
                         |
                         v
         Validate -> Commit revision -> Monitor
                         |
                         +--> Calibration Profile + immutable evidence
                         +--> Read-only status/report for Console
                         +--> Proposed instance delta for explicit controlled approval
                         +--> Optional Chronon evidence references (external)
                         |
                   [External Somatic Safety Gate]
                         |
              Motion requests only in CAL-0.4+
```

**Safety invariants for every milestone**

- [x] Calibration has no direct CAN, STM32, Feetech, ROS 2, LeRobot or motor-driver dependency in current CAL-0.2.
- [x] CAL-0.2 `inspect` is read-only; it never moves a robot, commits a correction, asserts a live joint pose or claims physical drift.
- [x] Nominal values, calibration declarations and historically saved measurement claims are separate.
- [x] Synthetic, nominal and derived evidence cannot alone validate a physical profile in the current structural contract.
- [ ] Add permanent negative integration tests proving **load / install / inspect / reboot / malformed input => zero motor commands** across Console and Runtime adapters.
- [ ] Define a fail-closed permission boundary for **any** future motion: valid safety gate, fresh identity/pose evidence, limits, consent, watchdog and safe stop.
- [ ] Prohibit an AI/LLM inference, nominal model, simulator trace or Chronon projection from silently becoming certified physical observation or motor authorization.
- [ ] Reconcile the Canonical Core's calibration-severity conflict via a separate RFC; no silent local reinterpretation.

## Verified baseline — CAL-0.1 Foundation [complete for implementation scope]

- [x] Independent Rust crate, schema-versioned `CalibrationProfile` and stable public library API.
- [x] Instance/model references, hardware/firmware identity fields, observation evidence, scalar measurements with uncertainty and proposed corrections.
- [x] Distinct historical joint zero references and reboot-scoped *ephemeral* position claims.
- [x] Explicit lifecycle states and guarded transitions; active mode rejected.
- [x] SHA-256 profile content seal with immutable, no-clobber local persistence and linked revisions.
- [x] Invalid/missing evidence, changed model/device, stale reboot claims and tampering negative tests.
- [x] Rustfmt, Clippy and 15 foundation tests green when merged by PR #1.
- [x] Canonical Core `spec/01_foundation` audit documenting namespace, policy and field mismatches without modifying Core.

## Verified baseline — CAL-0.2 Passive Inspection [complete for implementation scope]

- [x] Local bounded JSON/JSONC reader for same-version `spec/` or `standard/` Foundation inputs.
- [x] File-byte digests clearly distinguished from canonical model/source-tree identity.
- [x] Joint zero/backlash, sensor extrinsic and camera intrinsic **candidate** field inventory.
- [x] Missing-field coverage, malformed vectors, orphan IDs and unresolved cross-domain references reported without guesses.
- [x] Historical saved measurements tracked independently from RGD declarations; scalar unit mismatch rejected.
- [x] Sealed profile and caller-bound instance/model claims required before optional, unapplied delta preview.
- [x] Candidate `passive-report.v0.2` JSON contract and operator-invoked `rgd-calibration inspect` CLI.
- [x] Pinned Canonical Core BHL example regression: **13 candidate fields, 8 declared, 0 verified physical measurements** for that example only.
- [x] 31 tests, Rustfmt/Clippy, synthetic and pinned-reference CLI smoke green; PR #2 merged.
- [x] Module Registry v0.1 lists `org.openrgd.calibration@0.2.0` pinned to merged source commit, with actual GitHub CI install/build smoke.
- [ ] Console v0.4 deployment on the user's Ubuntu/Fedora hosts: source integration exists, **Docker/UI hardware-host acceptance not yet verified**.

---

## PR consolidation / RI-INTEGRATION-01 — status verified 2026-11-25

**Consolidated and merged after reviewed changes and green CI:**

| Pull request | Code accepted into `main` | Runtime maturity |
| --- | --- | --- |
| [CAL #3](https://github.com/OpenRGD/rgd-calibration/pull/3) | Documentation and master checklist | Documentation only |
| [CAL #4](https://github.com/OpenRGD/rgd-calibration/pull/4) | `tools/occhi_stereo` | **Optional isolated experiment**, no metrological acceptance or runtime activation |
| [CAL #5](https://github.com/OpenRGD/rgd-calibration/pull/5) | `src/ri_association.rs`, candidate sidecar | **Opt-in Rust feature `ri-candidate`**, disabled in default Cargo build |

A merged candidate **does not** turn RI's independent [Draft PR #4](https://github.com/OpenRGD/rgd-reality-ingress/pull/4) into an accepted producer schema. The Module Registry remains pinned to Calibration `0.2.0` at source commit `81700401e2fa6d370a86b6c1f5a48802bc5f1fc7`: it does not silently deliver OCCHI or RI changes.

### CAL #4 — stereo experiment, only optional lab tooling

- [x] Isolated OpenCV tool integrated without modifying the CAL-0.2 Rust profile format, Canonical Core or Somatic Runtime.
- [x] Camera capture requires an explicit `--confirm-exclusive-camera-owner` acknowledgment **before** opening V4L2; this is **not a verified peripheral lease**.
- [x] Explicit captured board size required and checked again when estimating; the 20 mm / 25 mm datasets cannot be silently mixed. Existing estimates are not overwritten.
- [x] Stereo estimates explicitly retain `square_size_physically_verified=false` and unverified physical A/B order.
- [x] Six synthetic OCCHI tests, including missing owner acknowledgment and board mismatch, pass; Rust regressions remain green.
- [ ] Integrate a real exclusive host/PERIPH camera lease or consume pre-acquired frames from the **single** camera owner; never open a competing shared stream.
- [ ] Reconcile and independently check the reported 35-pair/20 mm session, ~0.652px stereo RMS and ~64.905 mm estimated baseline against independently measured physical geometry; no calibration certification from fitting alone.
- [ ] Verify actual camera A/B optical identity, lens/exposure geometry, source time, camera→neck→torso transforms and changes after physical modifications.
- [ ] Enforce privacy/retention/access controls for original image captures outside Git.
- [ ] Introduce typed, reviewed CAL-0.3 session/estimate and validation before any candidate becomes a physical CAL profile.
- [ ] Require separate Perception gate before displaying depth with metric unit or relying on pose alignment.

### CAL #5 — RI reference association, candidate off by default

- [x] Add read-only sidecar without modifying RI `observation_id`, payload hashes, legacy v0.4 envelopes or historical timestamps.
- [x] Distinguish `experimental_estimate` (`artifact_resolution_status=unverified_claim`) from a genuinely sealed CAL-0.1 profile (`cal_profile_seal_only`), neither of which proves metrological correctness.
- [x] Unknown/stale/expired state, unverified robot identity, missing camera geometry and unknown Chronograf source time cannot authorize metric depth or movement.
- [x] `ri-candidate` Cargo feature is **disabled by default**. Default 31 tests and opt-in 46 tests, Clippy/Rustfmt, candidate schema syntax and CLI regressions passed.
- [x] CAL→RI return handoff delivered for upstream review; no edits to RI owner code, History, Console or Registry.
- [ ] RI owner must approve candidate-ref schema/transport, read ACL, retention and per-record digest qualification; RI PR #4 remains Draft independently.
- [ ] Add independent artifact resolver for experimental estimate ID/revision/content bytes/hash; the sidecar currently does not authenticate a claimed OCCHI estimate.
- [ ] Add compatibility tests against the final reviewed RI contract version before any Console/Perception consumer enables `ri-candidate`.
- [ ] Introduce physical device/frame/time verification and metrology validation separate from RI hash consistency.
- [ ] Define Perception depth-derived revision, unit, uncertainty, residual/error gates and graceful degradation independent of CAL.
- [ ] Continue forbidding access to payloads, automatic camera capture, Chronon minting and motor/safety grants from the association.

**Consolidation complete at repository level:** all three CAL PRs are merged and the baseline tests pass. **System integration remains open:** RI upstream contract, host camera owner, experimental data validation, Console host acceptance and Perception depth gates are not approved. Existing default CAL-0.2 behavior is unaffected by the opt-in candidate adapter.

---

## P0 — CAL-0.2.1: Console/Registry readiness and contract hardening

**Wave status (2026-11-29):** A/B/C/D.1/D.2/D.3/D.4A merged in Calibration source; historical A/B/C returns reconciled. [D.4D.1]( CAL_021_D4D1_CONSOLE_RECONCILIATION.md) records Console D.4C candidate acceptance; Registry D.4B and integrated D.4D.2 remain open. Source package 0.2.1 accepted without publication. [D.4 integration and migration plan](CAL_021_D4_INTEGRATION_MIGRATION.md) separates isolated installer verification, owner consumer work and final acceptance; E/F remain gated. Historical [D.2 matrix](CAL_021_D2_COMPATIBILITY_VERSIONING.md) is not a live release catalog. See [historical consolidation register](CAL_021_ABC_CONSOLIDATION.md). The distribution registry remains on CAL-0.2.0 (81700401e2fa6d370a86b6c1f5a48802bc5f1fc7). No software release, consumer deployment, canonical contract promotion or physical acceptance follows from these merges.

**Why first:** guided/active calibration is premature until the first module can reliably inspect a real imported RGD bundle without claiming false identity or measurements.

### CAL-021-A — Bundle & Parser Compatibility

- [x] Define the conservative JSON/JSONC subset, source precedence, bounded reads, rejection of duplicates/ambiguity, explicit missing fields and exact byte hashes; [PR #7](https://github.com/OpenRGD/rgd-calibration/pull/7) merged.
- [x] Exercise the 22-case syntax corpus and 27 pinned Console Module Agent extraction/report checks, including six negative ZIP tests.
- [ ] Align the Console JSON5 importer/Agent compatibility diagnostics; reject unsupported syntax explicitly rather than silently altering uploaded bytes. Preserve model use outside Calibration.
- [ ] Add remaining cross-layer ZIP traversal/size/symlink/decompression-bomb and parser-fuzz tests spanning both Console importer and Calibration reader.

### CAL-021-B — Canonical Identity & Provenance

- [x] Reuse the Core-owned actual OPENRGD_SOURCE_TREE_SHA256_V1 implementation on the full available private spec snapshot and check every CAL source file against the resulting index; [PR #8](https://github.com/OpenRGD/rgd-calibration/pull/8) merged.
- [x] Pass 15 identity regressions, including pinned Core 76-file reference, non-Foundation mutation, partial manifest, unindexed input and no source mutation.
- [ ] Confirm Core-supported verifier interface, version and completeness/schema checking independently of a root-hash match.
- [ ] Distinguish source_tree_hash_match, structural parsing, partial Foundation, and unknown identity in the Console API/UI. Do not equate a hash match with canonical schema acceptance or physical binding.
- [ ] Produce a deterministic model-version/physical-instance binding reference; no automatic assignment of legacy profile model_sha256 or alias inference from similar joint names.
- [ ] Plan, review and test explicit mapping proposals for knee_joint_right vs leg_right_knee_pitch and other Core example discrepancies; make no normative Core change without approved RFC.
- [ ] Complete consumer stable error mapping and versioned report adapter; unknown fields must never become implicit valid calibration.

### CAL-021-C — Contract Validation & Cross-Repository Testing

- [x] Resolve the Measurement schema reference locally and validate Rust-emitted profiles, position records, reports and candidate sidecars against seven owner schemas; [PR #9](https://github.com/OpenRGD/rgd-calibration/pull/9) merged.
- [x] Enforce unique evidence links, reject dangling zero-reference evidence and use RI Unicode character counts. Preserve legacy profile review/migration rather than automatically resealing.
- [x] Exercise the actual pinned RI producer/store and Console Module Agent, actual Core verifier, and CAL Rust exchange fixture; characterize known incompatibilities instead of hiding them.
- [x] Publish [Console](handoffs/CAL-021-C-TO-CONSOLE.md), [Core](handoffs/CAL-021-C-TO-CORE.md), [RI](handoffs/CAL-021-C-TO-REALITY-INGRESS.md) and [Registry](handoffs/CAL-021-C-TO-REGISTRY.md) handoffs.
- [x] Record RI-A02B owner response as a proposed native-u64 profile and separate evidence entry, without repinning the frozen RI consumer schema.
- [x] Review remaining owner responses (Console, Core and RI) and record their exact evidence in the D.1 reconciliation document.
- [ ] Agree and test a lossless versioned JSON/JS transport above 2^53-1 before enabling a consumer that needs that domain. RI native-u64 is a compatible candidate subset, not a released wire policy.
- [ ] Complete property/fuzz tests for canonical ref paths, units, NaN/infinite input, truncated evidence, duplicate IDs, corrupted revisions and recursive/symlink paths.
- [ ] Characterize and resolve any affected historical profile compatibility without changing or resealing existing evidence.

### CAL-021-D — Registry & Console Compatibility

- [x] D.1: Review the three owner returns, exact revisions and disposition in [CAL-021-D.1](CAL_021_D1_RECONCILIATION.md).
- [x] D.1: Candidate reconciliation merged in [PR #11](https://github.com/OpenRGD/rgd-calibration/pull/11) after 10 green workflows, retaining all A/B/C historical pins.
- [x] D.2: Document the version axes, exact-pair compatibility matrix, legacy/next version boundary and explicit selection/migration policy; [strategy](CAL_021_D2_COMPATIBILITY_VERSIONING.md).
- [x] D.2: Review and merge [PR #12](https://github.com/OpenRGD/rgd-calibration/pull/12) at 68f5b855e10d4549f639c5044d99951f6a61b78e after all 12 CI runs; no release authorized.
- [x] D.3: Prepare aligned Cargo.toml, Cargo.lock, module.openrgd.json version 0.2.1 and document the exact CLI/metadata contract; only inspect is an operational command.
- [x] D.3: Review real locked release build, version/schema checks, negative CLI cases and exact artifact digest evidence; [PR #13](https://github.com/OpenRGD/rgd-calibration/pull/13) merged at f912a961f55bb051022eadc25e1ebd8b95e8f4ef after 14 green workflows. No Registry publication or version-aware Console claim.
- [x] D.4A: Review isolated real Registry install/build, exact selection, tamper/rollback and legacy profile characterization on CAL PR CI. [PR #14](https://github.com/OpenRGD/rgd-calibration/pull/14) merged at b4fab56ea049b29f1308d678f7964ba7c2c0242f after 16/16 green exact-head workflows. No installer mock, no live host claim.
- [ ] D.4B: Registry owner return: additive candidate descriptor review, generated index and publication/ledger policy; preserve the original immutable 0.2.0 pin. No catalog publication until explicitly accepted.
- [x] D.4C: Console owner return reviewed at exact [RC #24](https://github.com/OpenRGD/rgd-console/pull/24) head adad4e70d4202a8e6fc20c51a3fea37650f81a17 (eight green workflows). Accept source-candidate evidence for versioned API/Agent, legacy wrapper, selector and negative tests only; Console remains Draft.
- [x] D.4D.1: Record exact D.4A/Console pins, evidence scopes and Registry/Manager coordination in [reconciliation](CAL_021_D4D1_CONSOLE_RECONCILIATION.md). Documentation and source-candidate disposition only.
- [ ] D.4D.2: Independently replay the pinned actual consumer/installer tests; reconcile an explicit Registry owner-approved private descriptor and admission-policy return, and track Manager resolution/lock compatibility without premature cutover. No implicit fallback or production activation; E remains HOLD.
- [ ] Review full report schema/context/source-digest checks, full bounded source tree provenance and explicit unsupported/unknown outcomes on the Console side; preserve non-actuating isolation.
- [ ] Prepare coordinated new-version proposal and install/upgrade plan in reviewable PRs; do not distribute or replace CAL-0.2.0 until D/E/F gates are accepted.

### CAL-021-E — End-to-End & Rollback

- [ ] Test Console v0.4.3 or reviewed successor Docker Compose api + web + module-agent + gateway on Ubuntu 22.04 mini-PC and Fedora notebook; preserve console_data and module_data.
- [ ] Verify exact installed Registry pin/version, checksum, module state and immutable source commit through the Console interface.
- [ ] UI flow: browse -> explicit consent -> install -> verify -> select imported RGD -> inspect -> view report.
- [ ] Test offline restart with installed binary, retained imports, no implicit inspection network requirement, and rollback to the known previous version.
- [ ] Verify error states: no Git/Cargo/network, missing binary, corrupted install, unverified model, invalid ZIP, disconnected agent, no imported models, unsupported host.
- [ ] Keep the module sidecar without device/Docker-socket mounts and host ports, and keep Console loopback/tunnel-only until actual authentication exists.

### CAL-021-F — Release Candidate

- [ ] Confirm reviewed D/E results, publication metadata, version-specific compatibility and rollback; human release approval separate from merge.
- [ ] Define signed/provenance-attested distribution policy for production; commit pin + Cargo.lock + local SHA-256 are not independent signatures.

**CAL-0.2.1 acceptance gate:** import an RGD in Console on each supported host, explicitly install the pinned Calibration binary, inspect it read-only, display all unknowns honestly, survive offline restart and verify rollback. Tests and logs must demonstrate zero actuation. This is not a successful physical calibration.

---

## CAL-SCHEMA-01 — Core schema reconciliation (candidate)

- [x] 01A: [Parameter register and exact source coverage](CAL_SCHEMA_01A_PARAMETER_RECONCILIATION.md), #18 merged after 17/17 CI; no normative change.
- [x] 01B: [Instance architecture and change routing](CAL_SCHEMA_01B_INSTANCE_ARCHITECTURE.md), #19 merged after 17/17 CI; normative packaging/owner approvals remain open.
- [x] 01C: [Typed metrology/scoped comparison](CAL_SCHEMA_01C_TYPED_METROLOGY.md), #20 merged after 17/17 CI; no operational adoption.
- [x] 01D.1: [Scoped historical profile/evidence applicability candidate and owner exchange](CAL_SCHEMA_01D_APPLICABILITY.md), #21 merged after 17/17 CI; owner authority pending.
- [x] 01D.2: [Typed session chain, estimates and historical OCCHI reconciliation](CAL_SCHEMA_01D2_SESSIONS.md), #22 merged after 18/18 CI; not durable commit.
- [x] 01D.3A: [Identity/evidence/time exact binding](CAL_SCHEMA_01D3A_BINDING.md), #23 merged after 17/17 CI; qualified owner time and positive authority HOLD.
- [x] 01D.3B.1: [Signed review recommendation / Core trust exchange](CAL_SCHEMA_01D3B_APPROVAL.md), #24 merged after 17/17 CI; not accepted approval.
- [x] 01D.3B.2A: [Pre-acceptance / Core hierarchy and owner gate register](CAL_SCHEMA_01D3B2_ACCEPTANCE.md), #25 merged after 18/18 CI; positive authority HOLD.
- [ ] 01D.3B.2B: Actual authenticated current appointment/holder/role/purpose, owner approval/revocation, qualified time, accepted historical/current body and typed applicability; all eight owner gates must close before positive approval.
- [ ] 01D.3C: Immutable commit/recovery and Core RGD manifest integration, durable lifecycle and cross-model review.
- [x] 01E.1: [Joint and actuator parameter model](CAL_SCHEMA_01E1_JOINT_MODEL.md), #26 merged after 17/17 CI; owner adoption pending.
- [x] 01E.2A: [Exact nominal and typed scalar correction reconciliation, legacy session bridge](CAL_SCHEMA_01E2_CORRECTIONS.md), #27 merged after 18/18 CI; candidate only.
- [x] 01E.2B: [Shared units and versioned joint session review](CAL_SCHEMA_01E2B_TYPED_SESSIONS.md), #28 merged after 20/20 CI; Core vocabulary and consumer adoption pending.
- [x] 01E.3A: [Guided procedure registry and exact session role coverage](CAL_SCHEMA_01E3A_PROCEDURES.md), #29 merged after 20/20 CI; all physical execution HOLD.
- [x] 01E.3B.1: [Supplied passive observation and independent reference review](CAL_SCHEMA_01E3B_PASSIVE_REFERENCES.md), #30 merged after 20/20 CI; actual acquisition HOLD.
- [ ] 01E.3B.2A: [Actual owner negative evidence exchange and PROPRIO O01 review](CAL_SCHEMA_01E3B2_OWNER_EXCHANGE.md); CI and owner review, not native admission.
- [ ] 01E.3B.2B: Owner-admitted original/normalized joint and native encoder evidence exchange, actual reference instrument and time/subject/access binding (HOLD until actual owner implementation).
- [ ] 01E.3C: Independent procedure method, uncertainty and validation conformance.
- [ ] 01E.3D: Versioned Calibration Studio candidate integration.
- [ ] 01E.3E: Actual non-actuating robot pilot, only after explicit owner and physical acceptance.
- [ ] 01F–01H: Multisensor families, compatibility and normative Core review.

## P1 — CAL-0.3A: Guided Session & typed metrology contracts

**Architecture first, not BHL-specific drivers.**

- [ ] Define `CalibrationSession` with immutable session ID, model and physical instance digests, operator role, started/ended times, environment, mode, procedure/method version and terminal disposition.
- [ ] Define procedural state machine `Discover -> Inspect -> Prepare -> Measure -> Estimate -> Validate -> Commit -> Monitor`, with guarded cancel/abort/failure and idempotent retries.
- [ ] Introduce explicit typed measured quantities: scalar, vector, matrix, transform/quaternion, covariance and strongly specified units/frame IDs; retain backwards compatibility with v0.1 scalar profiles.
- [ ] Specify coordinate conventions: right/left handedness, axes, joint sign, angular wrapping, frame composition order, SI conversion and conversion uncertainty.
- [ ] Define `MeasurementObservation` with sample provenance, raw reading, sampling method, uncertainty, clock domain/boot scope, temporal uncertainty and quality flags.
- [ ] Define `CalibrationEstimate` separate from `CorrectionCandidate`, with algorithm version, input evidence refs, residuals and confidence/uncertainty; do not confuse confidence with a certificate.
- [ ] Define `ValidationProtocol` and `ValidationResult` with tolerance source, independence from estimation, hold-out evidence, repeatability, outlier policy and explicit pass/fail reasons.
- [ ] Define `CalibrationCommit` as a new immutable instance revision, linked to prior profile and approved evidence; default deny on conflicting model/hardware/firmware identity.
- [ ] Specify evidence authenticity and integrity options (signed/attested external receipt where available); distinguish an unverified human/sensor claim from measured proof.
- [ ] Add persistent session recovery/cancellation/crash consistency, append-only audit trail and idempotent commit without overwriting previous revisions.
- [ ] Support physical, guided/manual, simulated and replayed *inputs* but never cross-promote evidence origins; tests must fail if simulation alone is presented as verified physical truth.
- [ ] Add versioned schema and backward-compatibility tests on v0.1/v0.2 stored records.

**Gate:** a fully synthetic **guided session** can start, collect labelled inputs, estimate, independently validate, reject bad input and save a revision offline — **without sending any motion command**.

## P1 — CAL-0.3B: Guided joint, encoder and reference calibration

- [ ] Represent explicitly and individually: encoder zero, mechanical zero, kinematic/model zero, **currently observed pose**, initial reference pose, safe rest pose and homing procedure.
- [ ] Specify encoder type (absolute/incremental/multi-turn), resolution, turn-count observability, offset, direction and power-cycle/boot validity.
- [ ] Guided joint-axis polarity and transmission ratio/sign identification from **independently measured or manually positioned** poses, not inferred from commanded motors.
- [ ] Detect ambiguous/missing absolute reference after restart; produce `POSITION_UNKNOWN` rather than reusing previous pose or assuming mechanical zero.
- [ ] Validate repeatability and uncertainty of zero offsets with independent samples, measured joint/frame conventions and configurable device-specific acceptance tolerances.
- [ ] Record measured mechanical limits and soft safety envelopes **without automatic contact with end stops**; runtime safety limits stay independently authoritative.
- [ ] Keep backlash/hysteresis, friction and compliance hypotheses separate from verified measurements; report what method supports each estimate.
- [ ] Support multi-DOF, coupled and multi-actuator joints through versioned abstract relationships, without assuming a 1:1 motor/joint identity.
- [ ] Add discrepancy reports for actuator/joint identifiers and topology mappings, with explicit human-approved alias proposal workflows.
- [ ] Produce per-joint coverage: unknown / insufficient evidence / estimated / independently validated / degraded; no global invented readiness score.
- [ ] Run first **passive physical-data** acceptance with SO-101 and Paky-01 isolated components as adapter conformance tests, not as hard-coded library dependencies.

**Gate:** after a simulated reboot and missing absolute sensor, status remains unknown; after independent measured evidence, an offset candidate can be reviewed and committed as an instance correction, never as an instruction to move to zero.

## P1 — CAL-0.3C: Guided sensors and spatial/temporal alignment

- [ ] Camera intrinsics: target/board metadata, lens/distortion model, focal/center values, reproducible observation sets, reprojection residuals and uncertainty.
- [ ] Camera extrinsics: sensor-to-body and external-camera-to-world frames, rigid transforms and evidence-based estimation; do not confuse external environment view with robot POV.
- [ ] IMU orientation, gravity alignment, accelerometer/gyroscope bias, scale/cross-axis errors and thermal/context dependence when observable.
- [ ] Force/torque sensor zero/tare and sign; optional pressure, tactile and foot contact calibration with source-specific evidence and uncertainty.
- [ ] Sensor-to-sensor and command-to-feedback latency candidates with clock-domain ID, offset uncertainty, reboot scope and sampling provenance.
- [ ] Use **Robot Chronograf/Chronograph** as temporal authority only if its actual stable APIs are available; local receipt time must remain marked as unsynchronized otherwise.
- [ ] Validate frame graph consistency, impossible transforms, disconnected frames and unresolved sensor IDs without writing hardware configuration.
- [ ] Add typed vector/pose/matrix canonical delta preview once its semantics, acceptance and compatibility tests are approved.
- [ ] Exercise passive/guided fixtures on Logitech C920 POV + external observation and at least one IMU **only when physical evidence is actually collected**; never recycle nominal camera specs as measurements.
- [ ] Preserve temperature, payload, mounting and device replacement as validity conditions; trigger revalidation after changes.

**Gate:** a sensor calibration report identifies exact frames, capture procedure, uncertainties and residuals, supports independent verification, and makes no claim of synchronization absent an authoritative time source.

## P1 — CAL-0.3D: Console wizard, review and commit

- [ ] Add Console UI for calibration session creation, method selection, preflight checklist, acquisition status, measurement upload, review and explicit approve/reject.
- [ ] Show nominal vs observed vs estimated vs committed values with units, uncertainty, provenance and linked evidence.
- [ ] Expose per-component blockers and unavailable procedures instead of offering fake buttons or silently filling defaults.
- [ ] Provide a clear immutable before/after diff, operator attribution and rollback **via a new revision**, never by rewriting history.
- [ ] Define a controlled export/import contract for **instance-only** RGD calibration overlays; do not edit canonical `description.jsonc` or normative schemas in this module.
- [ ] Keep revisions local-first and recoverable offline; optional Chronon links are external pointers, not synthetic ledger entries.
- [ ] Publish/version the module via `rgd-modules`; update the Console adapter only after schema/CLI compatibility verification.

**Gate:** a human can complete a no-motion guided calibration from Console with audit-quality evidence and reject/rollback paths.

---

## P2 — CAL-0.4: Safe Active Calibration (OFF by default)

**Hard stop:** do not start any physical actuation work until an external Somatic Runtime/Safety Gate can prove the required capabilities. A calibration module must NEVER write CAN, motor commands or bypass a safety controller.

- [ ] Finalize a versioned `CalibrationMotionRequest` / `AuthorizedMotionResult` contract with an external Somatic Runtime authority; no raw motor IDs, bus frames or device-specific logic.
- [ ] Require explicit operator consent, configured test mode, hardware identity, current boot/clock, **fresh absolute pose evidence** or independently approved homing method, and safe test fixture.
- [ ] Gate requests against body/collision model, validated per-joint position/velocity/torque/acceleration/jerk limits, payload and environment.
- [ ] Establish bounded micro-motion amplitude/rate/time budgets, monitoring of expected effect and observed residuals, and independent emergency-stop/communication-loss handling.
- [ ] Define deny-by-default watchdog, lease/expiry, timeout, replay protection, human-presence policy and software restart behavior.
- [ ] Ensure the 1 kHz Somatic control loop does not block on calibration storage, UI, network or cognitive inference.
- [ ] Test safety-denial paths: unknown pose, expired calibration, mismatched model or controller, lost communications, E-stop, out-of-envelope request, poor observations and time uncertainty.
- [ ] Exercise SIL/simulation fault injection first; then hardware-in-the-loop and a physically supported, isolated low-risk joint with a human-approved procedure.
- [ ] Allow a single physically constrained experiment only after a separately verified safety checklist and explicit permission; a safe-rest pose is **not** equivalent to zero and returning to it is not a substitute for E-stop.
- [ ] Record the full authorization chain, commanded abstract capability, actual observations, procedure limits, cancellation and rollback evidence.
- [ ] Require independent post-movement validation before a proposed correction is approved; never apply parameters from the same noisy sample uncritically.
- [ ] Keep any machine-specific driver under a separate Body Adapter/Synapse repository, never directly in `rgd-calibration`.

**Gate:** repeated negative tests demonstrate that every missing authority or unknown physical condition **prevents movement**; test-bench acceptance is explicitly signed off separately from software CI.

---

## P3 — CAL-0.5: Continuous Calibration & drift

- [ ] Define per-component validity policies tied to real measurement methods, uncertainty, operating conditions and declared tolerance sources, not arbitrary universal thresholds.
- [ ] Detect revalidation triggers: motor/encoder replacement, mechanical changes, firmware update, model change, reboot without absolute reference, impact, thermal shift and sustained residual deviations.
- [ ] Compare **compatible timestamped physical measurements** across revisions; distinguish sensor noise, changing load, calibration drift and model changes.
- [ ] Define statuses uncalibrated, required, in progress, validated, degraded, expired, invalid, and enforce controlled transitions without implicit success.
- [ ] Add passive observation ingestion and explainable drift report (metrics, intervals, uncertainty, source IDs, decisions and confidence limitations).
- [ ] Provide a degraded/expired result to Console and external Runtime policy consumers; do not itself decide motor authorization.
- [ ] Keep a human-approved revalidation schedule and notification policy; never auto-commit unknown or unverified corrections.
- [ ] Add longitudinal replay over physical and synthetic streams with clearly labelled origins, missing data and repeatability metrics.
- [ ] Link events to authoritative Chronons/HyperAion only when production contracts exist; corrected projections must not rewrite original evidence.
- [ ] Validate reboot and partial-hardware-replacement cases, including preservation of physical-instance history without accidentally reusing obsolete device calibration.

**Gate:** replayed labelled drift scenarios cause correct deterioration/revalidation status without changing motor parameters, overwriting history or inventing measurements.

## P4 — CAL-0.6+: Evidence-driven self-calibration and fleet use

- [ ] Introduce bounded calibration-plan suggestions based on known observability and missing information, with reasons and required sensors.
- [ ] Prioritize experiments by expected information gain, physical risk, permitted authority and time budget, not only by an AI confidence score.
- [ ] Treat HyperAion learning, simulated/dreamed traces and prediction as **hypotheses** until independently observed and validated.
- [ ] Permit autonomous experiment proposal only through the same external safety gate as CAL-0.4; explicit policy decides human approval requirements.
- [ ] Reuse **procedures and generic models** across SO-101, Paky-01 and future robots, but never transplant instance-specific offsets without independent measurement.
- [ ] Define fleet/multi-robot profile lookup scoped to authenticated physical instance + model + device/firmware identity, with conflict detection.
- [ ] Support versioned compatibility/migration and provenance-preserving revocation of bad calibration estimates.
- [ ] Benchmark convergence, uncertainty reduction and reproducibility on independently collected physical datasets.

**Gate:** any autonomous suggestion can be refused without side effects; no autonomous motor/write privilege is derived from cognitive or memory outputs.

## P5 — CAL-1.0: Production and evidence readiness

- [ ] Complete documented schema governance, backward-compatible migrations, semver, changelog and long-term support policy.
- [ ] Separate release maturity (`candidate` vs `accepted`) from whether a given physical instance has a trustworthy calibration.
- [ ] Define reviewer-approved acceptance tests and measured tolerances for every implemented calibration method, with units, uncertainty budgets and independent test sets.
- [ ] Harden file/ZIP/JSONC parser attack surface, local permissions, audit retention, path/symlink attacks, recovery and install-time supply-chain risks.
- [ ] Reproducible CI matrix: formatting, lint, units, schema conformance, property/fuzz, integration, Console end-to-end, registry pinned install and offline restart.
- [ ] Signed release artifacts and provenance, protected branch/review process, rollback protocol, and incident/vulnerability handling.
- [ ] Host-level tests on Ubuntu 22.04 and Fedora for documented supported architectures; driver support remains external.
- [ ] Publish a device/procedure compatibility matrix with explicit unsupported/unverified cases, not a blanket “all robots supported” assertion.
- [ ] Run traceable physical trials covering at least two different robot embodiments and multiple fresh boots, with manual safety review for any moving tests.
- [ ] Produce complete developer/user/operator guides: quickstart, offline backup, diagnostics, migration, measurement protocol, limitations and dispute/recalibration workflow.
- [ ] Define privacy and retention for operator identities, images, physical measurements and immutable event references.
- [ ] Consider formal metrological/safety claims **only** after an independent standards, evidence and hardware safety assessment; software unit tests never constitute safety certification.

---

## Current key blockers / cross-repository ownership

| Blocker | Owner of the solution | Required before |
| --- | --- | --- |
| Console v0.4 Docker/manual acceptance | OpenRGD Console + local operator | CAL-0.2.1 accepted |
| JSON5/JSONC importer compatibility and canonical bundle hash | Console importer + Canonical Core tooling | Trusted model/instance binding |
| Joint-ID aliases and contradictory calibration-validity policy | Canonical Core RFC + reviewed resolution | Automated Core mapping or motion policy |
| Structured vector/pose measurements, session/evidence contracts | `rgd-calibration` | CAL-0.3 sensor procedures |
| Hardware UID, firmware and boot-pose truth | External Body Adapters/Synapse; verified physical evidence | Physically validated joint reference |
| True clock-domain synchronization | Robot Chronograf/Chronograph | Certified temporal correlations |
| Safety-gated motion execution with stop/watchdog | Somatic Runtime + physical safety system | **Any** CAL-0.4 motor test |
| Append-only canonical time/experience history | Chronon/HyperAion producer, when real | Canonical memory linkage |
| Versioned distribution and Console CLI compatibility | `rgd-modules` + Console | Each released module wave |

### Gate definitions

| Gate | What must be demonstrated |
| --- | --- |
| G0 — Source | Correct Canonical Core model and source identity; no mixed/guessed mappings |
| G1 — Instance | Independently supported instance/hardware/firmware bindings and boot-scope, not only typed caller claims |
| G2 — Measurement | Raw evidence, method/version, units, frames, timestamps, uncertainty and provenance |
| G3 — Validation | Independent hold-out / tolerance acceptance and immutable reviewed commit |
| G4 — Movement | External runtime safety permit + fresh pose + E-stop/watchdog + bounded, authorized operation |
| G5 — Monitor | Repeated comparable observations, drift diagnosis, controlled degradation and recalibration |

**CAL-0.1/0.2 implemented only subsets of G0-G3 as structurally claimed software contracts. They do not satisfy G1/G3 as physical attestation, G4, or G5.**

## Test/evidence matrix

| Input | Expected result | Never infer |
| --- | --- | --- |
| Pinned canonical BHL reference sample | Read-only candidate inventory + mismatch findings | Real Paky-01 measurements |
| Synthetic RGD with known correct values | Deterministic expected estimates and validation | Real physical correctness |
| Missing/ambiguous joint name | Explicit unresolved/missing state | Fuzzy alias mapping |
| Incremental encoder after reboot | Position unknown until a valid current reference | Last saved value as present pose |
| Wrong device/firmware/model | Invalid/degraded binding, no commit or motion | Previous calibration still applies |
| Noisy/inconsistent measurements | Uncertainty/outlier flag, rejection when outside protocol | Pass based on one convenient reading |
| Simulated “physical sensor” field without trusted attestation | Provenance claim only; review required | Certification from a string |
| Loss of communication / E-stop in future active test | External safety gate denies/halts operation | Automatic recovery by returning to zero |
| Changed temperature/payload/mounting | Policy-defined revalidation warning | Forever-valid offsets |
| Console offline restart | Read-only report works if installed data valid | Any automatic download/motor initialization |

## Priority: next three implementation PRs

1. **CAL-0.2.1 / Contract & Console interoperability:** pin the v0.4 Console acceptance fixture, finish canonical importer/hash checks, support clean report/unknown-state UX and negative end-to-end tests. *No motor controls.*  
   **Definition of done:** real Ubuntu/Fedora Compose smoke evidence, false-claim tests, and compatible Registry/Console JSON version.
2. **CAL-0.3A / Sessions & typed measurements:** independent offline session lifecycle, typed SI quantities/frames/covariance, evidence provenance, separate estimator/validation/commit contracts, and immutable migrations. *Synthetic only.*  
   **Definition of done:** full guided lifecycle synthetic tests, rejection/tampering/rollback/concurrency checks and no physical actuator access.
3. **CAL-0.3B / Joint reference guided proof:** generic joint zero/encoder/reference workflow and reboot uncertainty cases, with non-actuating physical observation only where actually available.  
   **Definition of done:** unknown-after-reboot remains unknown; approved measured offsets are traceable, repeatable and instance-specific.

Each implementation PR updates this checklist, documents evidence/test outcomes, includes explicit negative/safety tests, and updates Registry/Console compatibility **only** when its interface changes. Do not merge motor-related functionality based only on green software CI.
