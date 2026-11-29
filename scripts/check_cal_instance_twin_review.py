#!/usr/bin/env python3
"""Review-only case matrix and scalar illustration. Not a runtime/authority API."""
import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs/compatibility/cal-instance-twin-review.v0.1.json"
PINS = {
    "core": "afe1a831b950a4e6560f0285a0103fc4eaa343b7",
    "cal": "292d42aab5e04392b736693233811734bffb603e",
    "register": "4c0276bf76c3487f5711972841ab09321f4474dc",
    "evol": "4a14e72e0642d4a9345641f5aad70893daf20e8a",
    "identity": "4286f632120d94d8f042737fcf5ce92e55adaeb4",
    "twins": "a765990f6e91391ec6b44335f7ce5880be88753e",
    "twins_runtime": "ef172ece9e7ce86743d83d7cb606e65b3c7f134a",
}
ROUTES = {
    "calibration_reestimate": "none", "calibration_commit": "none",
    "historical_evidence_reconciliation": "none", "observed_drift": "none",
    "temporary_pose_or_load": "none", "inventory_correction": "inventory_correction_event",
    "component_replacement": "hardware_mutation_event", "physical_relocation": "hardware_mutation_event",
    "repair_without_inventory_delta": "hardware_mutation_event",
    "failed_or_unknown_intervention": "hardware_mutation_event",
    "structural_deformation": "hardware_mutation_event", "design_revision": "cross_model_review_only",
    "visual_asset_revision": "none", "reboot": "none",
    "unexplained_mismatch": "undetermined_review", "life_rebinding": "external_identity_review",
    "calibration_with_physical_adjustment": "hardware_mutation_event",
}
AUTHORITY = ("normative", "identity_issued", "as_built_accepted",
             "physical_calibration_certified", "actuation_enabled")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_review(data):
    require(data["schema_version"] == "0.1.0-review" and
            data["status"] == "non_normative_design_review", "wrong review maturity")
    require(data["pins"] == PINS, "pin mismatch")
    require(set(data["authority"]) == set(AUTHORITY) and
            all(data["authority"][key] is False for key in AUTHORITY), "authority overclaim")
    rows = {r["id"]: r for r in data["change_matrix"]}
    require(len(rows) == len(data["change_matrix"]) and set(rows) == set(ROUTES), "case coverage")
    for key, route in ROUTES.items():
        row = rows[key]
        require(row["evol"] == route, "incorrect routing " + key)
        require(row["identity"] in {"retain", "review_association", "review_if_context_changed",
                                   "external_identity_authority_only"}, "identity issuance")
        if route == "none":
            require(row["as_built"] == "retain", "non-mutation advances inventory " + key)
        if route in {"hardware_mutation_event", "inventory_correction_event"}:
            require(row["calibration"] == "review_required", "mutation carried calibration " + key)
        if key in {"repair_without_inventory_delta", "failed_or_unknown_intervention", "unexplained_mismatch"}:
            require(row["as_built"] == "retain_or_unknown", "fabricated successor " + key)
    require(rows["calibration_commit"]["design"] == "retain" and
            rows["calibration_commit"]["calibration"] == "new_reviewed_revision" and
            rows["calibration_commit"]["package_revision"] == "yes", "wrong CAL commit axes")
    require(rows["design_revision"]["calibration"] == "review_required", "cross-root reuse")
    roles = [r["role"] for r in data["roles"]]
    require(len(roles) == len(set(roles)) == 9 and set(roles) ==
            {"design", "as_built", "calibration", "evidence", "embodiment_association",
             "visual", "policy", "derived_twin", "package"}, "role coverage")
    return rows


def scalar_illustration(expected, observed, tolerance, bound, *,
                        same_context, evidence_state, unit_matches, frame_matches):
    """Compare supplied decimal strings ONLY. No evidence authenticity or acceptance.

    Bound is supplied by a hypothetical independent protocol, not inferred from
    calibration RMS. This is deliberately not an operational decision function.
    """
    result = {"numerical_result": "not_assessed", "physical_calibration_certified": False,
              "actuation_enabled": False}
    if (same_context is not True or unit_matches is not True or frame_matches is not True
            or evidence_state != "declared_comparable"):
        return result
    if any(not isinstance(v, str) or len(v) > 64 for v in (expected, observed, tolerance, bound)):
        return result
    try:
        values = [Decimal(v) for v in (expected, observed, tolerance, bound)]
        if not all(v.is_finite() and abs(v) <= Decimal("1e20") for v in values):
            return result
        a, b, t, u = values
        if t < 0 or u < 0:
            return result
        d = abs(b - a)
        low, high = max(Decimal(0), d - u), d + u
    except (InvalidOperation, ArithmeticError):
        return result
    result["numerical_result"] = ("within_declared_tolerance" if high <= t else
                                  "outside_declared_tolerance" if low > t else "indeterminate")
    return result


def pin(root, expected):
    actual = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    require(actual == expected, "wrong checkout " + str(root))


def check_owner_shapes(evol, identity, cal, core):
    ev = read(evol / "contracts/evolution/v0.2.0/schemas/evolution.schema.json")["$defs"]
    require({"HardwareMutationEvent", "InventoryCorrectionEvent", "AsBuiltRevision"} <= set(ev),
            "EVOL record mismatch")
    require({"design_source_root", "calibration_revision_claim", "component_slots",
             "previous_revision", "cause_kind", "record_digest", "digest_profile"} <=
            set(ev["AsBuiltRevision"]["properties"]), "as-built context mismatch")
    for name in ("HardwareMutationEvent", "InventoryCorrectionEvent"):
        require({"before_revision", "after_revision"} <= set(ev[name]["properties"]), "missing EVOL refs")
    ids = read(identity / "contracts/identity/v0.1.0/schemas/identity.schema.json")["$defs"]
    require({"life_id", "robot_id", "robot_enrollment_ref", "source_root", "binding_id",
             "forge_id", "artifact_id"} <= set(ids["RobotLifeBinding"]["properties"]), "binding roles")
    assoc = read(identity / "contracts/identity/embodiment-association/v0.1.0/schemas/association.schema.json")["properties"]
    require(set(assoc["as_built_revision"]["properties"]) ==
            {"record_id", "record_digest", "digest_profile"}, "as-built reference mismatch")
    require(assoc["grants_authority"]["const"] is False and
            assoc["physical_execution_authorized"]["const"] is False and
            assoc["binding_verified"]["const"] is False, "association authority changed")
    profile = read(cal / "contracts/calibration-profile.v0.1.schema.json")["properties"]
    require({"model_sha256", "physical_instance_id", "previous_profile_id",
             "integrity_sha256", "hardware", "evidence", "measurements", "corrections"} <= set(profile),
            "CAL profile boundary mismatch")
    pose = read(cal / "contracts/position-observation.v0.1.schema.json")["properties"]
    require({"boot_id", "observed_at_monotonic_ns", "position_rad"} <= set(pose), "boot scope mismatch")
    require((core / "spec/01_foundation/calibration.jsonc").is_file(), "legacy design-tree calibration missing")
    print("PASS exact owner record shape boundaries (not actual owner validators or live verification)")


def main():
    p = argparse.ArgumentParser()
    for name in ("core", "cal", "evol", "identity"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    for name in ("core", "cal", "evol", "identity"):
        pin(getattr(a, name), PINS[name])
    rows = validate_review(read(REGISTER))
    check_owner_shapes(a.evol, a.identity, a.cal, a.core)
    print("PASS", len(rows), "change cases and 9 roles; design review only")


if __name__ == "__main__":
    main()
