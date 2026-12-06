# OpenRGD Calibration — Roadmap

**Canonical planning checklist:** [Master Development Checklist](CALIBRATION_MASTER_CHECKLIST.md).  
This file is a brief milestone index. The checklist contains acceptance gates, dependencies, negative tests and explicit status.

| Milestone | Focus | Current state |
| --- | --- | --- |
| CAL-0.1 | Rust foundation, immutable profiles, lifecycle, structural evidence | **Merged / CI verified** |
| CAL-0.2 | Passive Core inspection, coverage, read-only proposal, CLI JSON | **Merged / CI verified** |
| CAL-0.2.1 | Console/Registry interoperability hardening | **A/B/C/D.1–D.3/D.4A merged; D.4C source evidence accepted; D.4B/D.4D.2/E/F open** — [D.4D.1](CAL_021_D4D1_CONSOLE_RECONCILIATION.md) |
| CAL-RI-01 | RI consumer-reference sidecar (CAL PR #5, RI PR #4 upstream) | **Merged as opt-in Rust feature**; upstream RI Draft; no runtime authority |
| CAL-0.3 OCCHI | Optional experimental stereo/OpenCV tooling (CAL PR #4) | **Merged as isolated experiment**; no physical verification or module release |
| CAL-SCHEMA-01A | [Canonical parameter register and Core/EVOL owner review](CAL_SCHEMA_01A_PARAMETER_RECONCILIATION.md) | Candidate / CI review |
| CAL-SCHEMA-01B | [Instance/source-of-truth and twin alignment architecture](CAL_SCHEMA_01B_INSTANCE_ARCHITECTURE.md) | Candidate / owner review |
| CAL-SCHEMA-01C | [Typed metrology and scoped twin comparison](CAL_SCHEMA_01C_TYPED_METROLOGY.md) | Candidate / CI review |
| CAL-SCHEMA-01D.1 | [Scoped evidence and applicability owner exchange](CAL_SCHEMA_01D_APPLICABILITY.md) | Candidate / CI review |
| CAL-SCHEMA-01D.2 | [Typed session chain and historical evidence candidate](CAL_SCHEMA_01D2_SESSIONS.md) | Candidate / CI review |
| CAL-SCHEMA-01D.3A | [Identity, evidence and qualified time binding candidate](CAL_SCHEMA_01D3A_BINDING.md) | Candidate / authority HOLD |
| CAL-SCHEMA-01D.3B.1 | [Signed review recommendation / owner trust exchange](CAL_SCHEMA_01D3B_APPROVAL.md) | Candidate / authority HOLD |
| CAL-SCHEMA-01D.3B.2A | [Authority readiness / actual Core-C.2D.1 exchange](CAL_SCHEMA_01D3B2_ACCEPTANCE.md) | Candidate / authority HOLD |
| CAL-SCHEMA-01E.1 | [Joint and actuator parameter model](CAL_SCHEMA_01E1_JOINT_MODEL.md) | Candidate / CI review |
| CAL-SCHEMA-01E.2A | [Exact nominal and typed scalar correction reconciliation](CAL_SCHEMA_01E2_CORRECTIONS.md) | Candidate / CI review |
| CAL-SCHEMA-01E.2B | [Shared units and versioned joint sessions](CAL_SCHEMA_01E2B_TYPED_SESSIONS.md) | Candidate / CI and owner review |
| CAL-SCHEMA-01E.3A | [Guided procedure registry / supplied metadata review](CAL_SCHEMA_01E3A_PROCEDURES.md) | Candidate / physical execution HOLD |
| CAL-SCHEMA-01E.3B.1 | [Supplied passive observation and independent reference review](CAL_SCHEMA_01E3B_PASSIVE_REFERENCES.md) | Candidate / acquisition HOLD |
| CAL-SCHEMA-01E.3B.2A | [Actual owner evidence negative exchange and O01 review](CAL_SCHEMA_01E3B2_OWNER_EXCHANGE.md) | Candidate / native admission HOLD |
| CAL-0.3A | Offline guided session engine and typed metrology contracts | Planned |
| CAL-0.3B | Guided joint/encoder/zero/reference procedures | Planned |
| CAL-0.3C | Guided camera, IMU, force/contact and temporal alignment | Planned |
| CAL-0.3D | Console guided wizard, review, approvals, immutable commit | Planned |
| CAL-0.4 | Runtime-authorized safe active calibration only | Planned; blocked on safety gate |
| CAL-0.5 | Physical drift monitoring and revalidation | Planned |
| CAL-0.6+ | Evidence-driven self-calibration proposals and fleet workflows | Research/future |
| CAL-1.0 | Production QA, provenance, documentation and release governance | Release target |

**Safety boundary:** module installation, RGD import, passive inspection or Console startup MUST NOT trigger motion. The Calibration crate is not a motor controller or safety authority.

**Planning rule:** no physical calibration claim based solely on sample RGD values, hashes, synthetic data or green unit tests. See the [master checklist](CALIBRATION_MASTER_CHECKLIST.md) for verification criteria.
