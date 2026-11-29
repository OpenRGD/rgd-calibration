#!/usr/bin/env python3
"""Source-reviewed candidate registry checks; no runtime or schema promotion."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "docs/compatibility/cal-parameter-register.v0.1-candidate.json"
SCHEMA = REG.with_name("cal-parameter-register.v0.1-candidate.schema.json")
CORE_PIN = "afe1a831b950a4e6560f0285a0103fc4eaa343b7"
CAL_PIN = "292d42aab5e04392b736693233811734bffb603e"
CAL_FILE = "spec/01_foundation/calibration.jsonc"
PROFILE = "contracts/calibration-profile.v0.1.schema.json"
POSITION = "contracts/position-observation.v0.1.schema.json"
INVENTORY = {
    "joint.zero_offset": "rad", "joint.backlash": "rad",
    "sensor.mount_translation_delta": "m", "sensor.mount_rotation_delta": "rad",
    "camera.k": "camera_model", "camera.distortion_coeffs": "camera_model",
    "camera.distortion_model": "enum",
}
PREVIEW = {
    "joint.zero_offset": "additive_delta", "joint.backlash": "absolute_override",
    "dynamics.friction_factor": "multiplicative_factor",
    "dynamics.damping_factor": "multiplicative_factor",
}
LEGACY_ONLY = {"body.mass_delta", "body.com_shift"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pointer_tokens(pointer):
    require(pointer.startswith("/"), "invalid pointer")
    return [p.replace("~1", "/").replace("~0", "~") for p in pointer[1:].split("/")]


def matches(pattern, path):
    tokens = pointer_tokens(pattern)
    return len(tokens) == len(path) and all(a == "*" or a == b for a, b in zip(tokens, path))


def resolve(obj, pointer):
    states = [obj]
    for token in pointer_tokens(pointer):
        next_states = []
        for state in states:
            if isinstance(state, dict):
                if token == "*":
                    next_states.extend(state.values())
                elif token in state:
                    next_states.append(state[token])
        states = next_states
    return states


def leaves(obj, path=()):
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from leaves(value, (*path, key))
    else:
        yield path


def schema_property_paths(schema):
    out = {"/properties/" + k for k in schema["properties"]}
    for name, definition in schema.get("$defs", {}).items():
        out.update("/$defs/" + name + "/properties/" + key
                   for key in definition.get("properties", {}))
    return out


def validate_register(data, schema):
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(data)
    require(data["pins"]["core"] == CORE_PIN and data["pins"]["cal_package"] == CAL_PIN,
            "source pin mismatch")
    rows = {r["id"]: r for r in data["entries"]}
    require(len(rows) == len(data["entries"]), "duplicate register ID")
    inventory = {k: r["support"]["inventory_unit"] for k, r in rows.items()
                 if r["support"]["inventory_unit"] is not None}
    preview = {k: r["support"]["preview_operation"] for k, r in rows.items()
               if r["support"]["preview_operation"] is not None}
    require(inventory == INVENTORY and preview == PREVIEW, "overstated or missing actual support")
    for k, row in rows.items():
        s = row["support"]["status"]
        if k in INVENTORY or k in PREVIEW:
            expected = ("passive_inventory_and_scalar_preview" if k in INVENTORY and k in PREVIEW
                        else "passive_inventory_only" if k in INVENTORY else "scalar_preview_only")
            require(s == expected and len(row["canonical_paths"]) == 1, "incorrect actual family: " + k)
        if k in LEGACY_ONLY:
            require(s == "reference_check_only", "global correction overclaim")
        if s in ("planned", "experimental_only", "shared_owner_review"):
            require(not row["canonical_paths"] and not row["cal_contract_paths"], "future field promoted: " + k)
        if row["canonical_paths"]:
            require(all(x["file"] == CAL_FILE for x in row["canonical_paths"]), "wrong legacy file")
    return rows


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


def checkout(path, pin):
    require(git(path, "rev-parse", "HEAD") == pin, "wrong checkout")
    require(not git(path, "status", "--porcelain", "--untracked-files=no"), "tracked checkout modified")


def core_doc(root, ref):
    path = ref["file"]
    require(path.startswith("spec/") and path.endswith(".jsonc") and ".." not in Path(path).parts,
            "invalid canonical reference")
    require((root / path).is_file(), "missing canonical source " + path)
    mirror = "standard/" + path[5:-1]
    return read(root / mirror)


def check_references(rows, core, cal):
    legacy = read(core / "standard/01_foundation/calibration.json")
    patterns = [ref["pointer"] for row in rows.values() for ref in row["canonical_paths"]]
    require(len(patterns) == 24 and len(set(patterns)) == 24, "legacy family count mismatch")
    for path in leaves(legacy):
        require(sum(matches(p, path) for p in patterns) == 1, "uncovered/ambiguous legacy leaf " + "/".join(path))
    seen = {PROFILE: set(), POSITION: set()}
    for row in rows.values():
        for ref in row["canonical_paths"] + row["related_core_paths"]:
            require(resolve(core_doc(core, ref), ref["pointer"]), "missing Core path " + str(ref))
        for ref in row["cal_contract_paths"]:
            require(ref["file"] in seen, "unexpected CAL schema")
            require(resolve(read(cal / ref["file"]), ref["pointer"]), "missing CAL property " + str(ref))
            seen[ref["file"]].add(ref["pointer"])
        for path in row["support"]["evidence_files"]:
            require(".." not in Path(path).parts and (cal / path).is_file(), "missing source evidence " + path)
    for path, pointers in seen.items():
        require(pointers == schema_property_paths(read(cal / path)), "CAL schema field coverage mismatch " + path)
    require((core / CAL_FILE).read_bytes() ==
            (core / ("src/openrgd/seeds/default/" + CAL_FILE)).read_bytes(), "seed/source mismatch")
    print("PASS all 24 legacy field families and every profile/position property; exact paths and seed bytes")


def check_report(rows, value):
    require(value["report_version"] == "0.2.0" and value["profile_id"] is None
            and value["export_preview"] is None, "not a no-profile passive report")
    for key in ("claims_physical_calibration_certified", "current_robot_position_observed", "physical_drift_evaluated"):
        require(value[key] is False, "authority overclaim")
    seen = set()
    identifiers = set()
    for item in value["parameters"]:
        path = item["parameter_ref"]
        require(path not in identifiers, "duplicate passive parameter")
        identifiers.add(path)
        parts = path.split(".")
        family = [k for k in INVENTORY if matches(rows[k]["canonical_paths"][0]["pointer"], parts)]
        require(len(family) == 1 and item["unit"] == INVENTORY[family[0]], "unmapped passive family/unit " + path)
        require(not item["stored_measurements"], "invented stored measurement")
        seen.add(family[0])
    require(seen == set(INVENTORY), "reference report missing actual family")
    print("PASS actual CAL report:", len(identifiers), "rows;", len(seen), "families; no physical claims")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--cal", type=Path, required=True)
    p.add_argument("--binary", type=Path, required=True)
    a = p.parse_args()
    core, cal, binary = (x.resolve(strict=True) for x in (a.core, a.cal, a.binary))
    checkout(core, CORE_PIN)
    checkout(cal, CAL_PIN)
    rows = validate_register(read(REG), read(SCHEMA))
    check_references(rows, core, cal)
    version = subprocess.check_output([str(binary), "--version"], text=True).strip()
    require(version == "rgd-calibration 0.2.1", "unexpected CAL package")
    value = json.loads(subprocess.check_output([str(binary), "inspect", "--bundle", str(core)], timeout=60))
    check_report(rows, value)
    checkout(core, CORE_PIN)
    checkout(cal, CAL_PIN)
    print("PASS CAL-SCHEMA-01A review only;", len(rows), "rows; no normative or physical authority")


if __name__ == "__main__":
    main()
