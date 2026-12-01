# CAL-SCHEMA-01E.1 owner handoff

[27-family crosswalk and design](../CAL_SCHEMA_01E1_JOINT_MODEL.md). Review only; no normative schema changes.

Core/Foundation #24: exact existing paths with distinct role labels. Proposed scalar SI/compound units and separate joint/input/encoder coordinate and frame semantics; preserve legacy angular values and distinct reduction ratio/direction. Do not change V1 hash or overwrite nominal model. Review shared units, exact per-value nominal binding and typed session adoption in 01E.2.

EVOL #53 / CAL #17: actual Core/EVOL nominal source resolver and slot declaration checks, not physical identity or effective reconstruction. Pure calibration updates no mutation, no new AsBuilt, cross-root transfer or automatic applicability. Measured range, unknown and coupled relation remain explicit.

PERIPH / HAL / Body Adapter / Safety: native encoder counts/reference scope and boot, firmware claim, actuator input vs output axis, separate controller/safety settings. No CAN/device access, homing, movement, effort commands or parameter writes. Need owner binding to physical sensor/actuator and independent non-actuating reference procedures before calibration acceptance.

Console / Twin: show measured/estimated/historical values and missing family/uncertainty separately from nominal and safe policy. No accepted correction, live position or Twin-B projection. Keep #17 and 01D authority gates open; no Registry/runtime repin.
