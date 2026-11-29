#!/usr/bin/env python3
"""Bounded offline candidate comparison of declarations, not an authority or runtime gate."""
import argparse
import hashlib
import json
import math
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[2]
REQUEST = ROOT / "tools/metrology/schemas/scoped-twin-comparison.v0.1-candidate.schema.json"
RESULT = ROOT / "tools/metrology/schemas/scoped-twin-comparison-result.v0.1-candidate.schema.json"
FAMILIES = ROOT / "docs/compatibility/cal-metrology-family-map.v0.1-candidate.json"
REGISTER = ROOT / "docs/compatibility/cal-parameter-register.v0.1-candidate.json"
LIMIT = 128 * 1024
ZERO = Decimal(0)
ONE = Decimal(1)
# Serialization sanity guards, not metrological tolerances.
QUAT_NORM_TOL = Decimal("0.000000000001")
MATRIX_ORTHO_TOL = Decimal("0.000000001")
ANGLE_GUARD = Decimal("0.0000001")
ROLES = {"nominal_to_effective": ("nominal", "effective"),
         "effective_to_observed": ("effective", "observed"),
         "nominal_to_observed": ("nominal", "observed")}
EVIDENCE_ORIGINS = {"nominal": {"nominal_model"}, "effective": {"effective_model"},
                    "observed": {"physical_sensor", "human_measurement"}}
AUTHORITY = ("source_verified", "artifact_resolved", "identity_verified",
             "applicability_verified", "metrology_certified", "twin_equivalence_verified",
             "history_committed", "actuation_enabled")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pairs(items):
    out = {}
    for key, value in items:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def constant(_):
    raise ValueError("nonfinite JSON token")


def decode(raw):
    require(isinstance(raw, bytes) and 0 < len(raw) <= LIMIT, "request byte limit")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)
    todo = [(value, 0)]
    nodes = 0
    while todo:
        v, depth = todo.pop()
        nodes += 1
        require(depth <= 24 and nodes <= 16000, "request complexity limit")
        if isinstance(v, dict):
            todo.extend((x, depth+1) for x in v.values())
        elif isinstance(v, list):
            todo.extend((x, depth+1) for x in v)
    return value


def dvalues(seq):
    return [Decimal(x) for x in seq]


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), ZERO)


def norm2(a):
    return dot(a, a)


def matmul(a, b):
    return [[dot(row, col) for col in zip(*b)] for row in a]


def rotation_matrix(values):
    a = [values[i:i+3] for i in range(0, 9, 3)]
    g = matmul(list(zip(*a)), a)
    require(all(abs(g[i][j] - (ONE if i == j else ZERO)) <= MATRIX_ORTHO_TOL
                for i in range(3) for j in range(3)), "rotation matrix not orthonormal")
    det = (a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])
           - a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])
           + a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0]))
    require(abs(det-ONE) <= MATRIX_ORTHO_TOL, "rotation matrix not proper")
    return a


def quaternion(values):
    q = dvalues(values)
    require(abs(norm2(q)-ONE) <= QUAT_NORM_TOL, "quaternion norm outside serialization guard")
    return q


def validate_uncertainty(u):
    if u["kind"] == "unknown":
        return
    n = len(u["axes"])
    require(len(u["axis_units"]) == n, "uncertainty basis size")
    v = dvalues(u["values"])
    if u["kind"] == "standard_uncertainty":
        require(len(v) == n and all(x >= ZERO for x in v), "invalid standard uncertainty")
        return
    require(len(v) == n*n, "covariance shape")
    # Exact rational PSD check via symmetric Schur complements; no eigenvalue
    # tolerance, no implicit conversion or covariance propagation.
    a = [[Fraction(v[i*n+j]) for j in range(n)] for i in range(n)]
    require(all(a[i][j] == a[j][i] for i in range(n) for j in range(n)), "covariance not symmetric")
    for i in range(n):
        pivot = a[i][i]
        require(pivot >= 0, "covariance not PSD")
        if pivot == 0:
            require(all(a[i][j] == 0 for j in range(i+1, n)), "covariance zero-pivot conflict")
            continue
        for j in range(i+1, n):
            for k in range(i+1, n):
                a[j][k] -= a[j][i] * a[i][k] / pivot


def validate_quantity(q):
    if q is None:
        return
    kind = q["kind"]
    if kind == "matrix":
        n = q["rows"]*q["cols"]
        require(len(q["values"]) == n and len(q["units"]) in (1, n), "matrix shape/units")
    if kind in ("quaternion", "rotation_matrix", "rigid_transform"):
        require(q["source_frame_ref"] != q["target_frame_ref"], "ambiguous self-frame relation")
    if kind == "quaternion":
        quaternion(q["xyzw"])
    if kind == "rotation_matrix":
        rotation_matrix(dvalues(q["values"]))
    if kind == "rigid_transform":
        quaternion(q["quaternion_xyzw"])


def expanded_units(q):
    return q["units"] * len(q["values"]) if len(q["units"]) == 1 else q["units"]


def family_matches(f, q):
    if q is None:
        return False
    kind = q["kind"]
    if f["kind"] == "rotation":
        return kind in ("quaternion", "rotation_matrix")
    if kind != f["kind"]:
        return False
    if kind == "scalar":
        if q["unit"] != f["unit"]:
            return False
        if f["family_id"] in ("joint.backlash", "stereo.baseline") and Decimal(q["value"]) < ZERO:
            return False
        if f["family_id"] in ("dynamics.friction_factor", "dynamics.damping_factor") and Decimal(q["value"]) <= ZERO:
            return False
        # Spatial/joint scalar fields need an exact coordinate reference.
        if f["family_id"].startswith("joint.") and q["frame_ref"] is None:
            return False
    if kind == "vector":
        return q["unit"] == f["unit"] and len(q["values"]) == f["count"]
    if kind == "matrix":
        if len(q["values"]) != f["count"]:
            return False
        if f["family_id"] == "camera.k":
            v = dvalues(q["values"])
            return (q["semantic"] == "camera_intrinsic" and (q["rows"], q["cols"]) == (3, 3)
                    and expanded_units(q) == ["px"]*6 + ["1"]*3
                    and v[0] > ZERO and v[4] > ZERO and v[3] == ZERO
                    and v[6:] == [ZERO, ZERO, ONE])
        if f["family_id"] == "stereo.projection":
            return q["semantic"] == "projection" and (q["rows"], q["cols"]) == (3, 4)
        if f["family_id"] == "stereo.reprojection":
            return q["semantic"] == "reprojection" and (q["rows"], q["cols"]) == (4, 4)
        return (q["semantic"] == "generic" and (q["rows"], q["cols"]) == (3, 3)
                and all(u == f["unit"] for u in expanded_units(q)))
    return True


def compatible(a, b):
    if a["kind"] != b["kind"]:
        return False
    # No automatic unit, frame, angle convention, model or representation conversion.
    fields = {"scalar": ("unit", "frame_ref"), "vector": ("unit", "frame_ref"),
              "matrix": ("semantic", "rows", "cols", "frame_ref"),
              "quaternion": ("source_frame_ref", "target_frame_ref", "convention"),
              "rotation_matrix": ("source_frame_ref", "target_frame_ref", "convention"),
              "rigid_transform": ("source_frame_ref", "target_frame_ref", "convention"),
              "enum": ("domain_ref",), "topology_ref": ()}[a["kind"]]
    return (all(a[k] == b[k] for k in fields) and
            (a["kind"] != "matrix" or expanded_units(a) == expanded_units(b)))


def q_angle(a, b):
    # Relative quaternion conjugate(a)*b. atan2 handles antipodal q/-q and near pi.
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    vec = [aw*bx-ax*bw-ay*bz+az*by,
           aw*by+ax*bz-ay*bw-az*bx,
           aw*bz-ax*by+ay*bx-az*bw]
    n2 = norm2(vec)
    if n2 == ZERO:
        return ZERO, ZERO
    angle = 2*math.atan2(math.sqrt(float(n2)), float(abs(dot(a, b))))
    return Decimal(str(angle)), ANGLE_GUARD


def r_angle(a, b):
    aa, bb = rotation_matrix(dvalues(a)), rotation_matrix(dvalues(b))
    relative = matmul(list(zip(*aa)), bb)
    skew = [relative[2][1]-relative[1][2], relative[0][2]-relative[2][0],
            relative[1][0]-relative[0][1]]
    sin_theta = norm2(skew).sqrt()/2
    cos_theta = (sum((relative[i][i] for i in range(3)), ZERO)-ONE)/2
    return Decimal(str(math.atan2(float(sin_theta), float(cos_theta)))), ANGLE_GUARD


def numeric_metrics(f, a, b):
    method = f["metric"]
    if method == "absolute":
        d = abs(Decimal(a["value"])-Decimal(b["value"]))
        return [("absolute", a["unit"], d*d, d, ZERO)]
    if method in ("l2", "frobenius", "elements"):
        delta = [x-y for x, y in zip(dvalues(a["values"]), dvalues(b["values"]))]
        if method == "elements":
            units = expanded_units(a) if a["kind"] == "matrix" else [a["unit"]]*len(delta)
            return [("element_"+str(i), units[i], v*v, abs(v), ZERO) for i, v in enumerate(delta)]
        n2 = norm2(delta)
        unit = a["unit"] if a["kind"] == "vector" else expanded_units(a)[0]
        return [(method, unit, n2, n2.sqrt(), ZERO)]
    if method == "angle":
        angle, guard = (q_angle(quaternion(a["xyzw"]), quaternion(b["xyzw"]))
                        if a["kind"] == "quaternion" else r_angle(a["values"], b["values"]))
        return [("rotation_angle", "rad", angle*angle, angle, guard)]
    if method == "transform":
        diff = [x-y for x,y in zip(dvalues(a["translation_m"]), dvalues(b["translation_m"]))]
        n2 = norm2(diff)
        angle, guard = q_angle(quaternion(a["quaternion_xyzw"]), quaternion(b["quaternion_xyzw"]))
        return [("translation_l2", "m", n2, n2.sqrt(), ZERO),
                ("rotation_angle", "rad", angle*angle, angle, guard)]
    return []


def classification(squared, policy, guard):
    if policy is None:
        return "not_assessed"
    t = Decimal(policy["tolerance"])
    u = Decimal(policy["residual_error_bound"]) + guard
    # Exact squared comparisons for scalar/L2/Frobenius; angle is an
    # approximate engineering illustration with a separate numeric guard.
    if t >= u and squared <= (t-u)**2:
        return "within_declared_tolerance"
    if squared > (t+u)**2:
        return "outside_declared_tolerance"
    return "indeterminate"


def load_families():
    entries = read(FAMILIES)["families"]
    result = {x["family_id"]: x for x in entries}
    require(len(result) == len(entries), "duplicate family map ID")
    return result


def canonical_path_matches(scope):
    row = next((x for x in read(REGISTER)["entries"] if x["id"] == scope["family_id"]), None)
    # New family paths are still owner claims; only known legacy paths are
    # checked here. No guessed alias or canonical reference resolution.
    if row is None or not row["canonical_paths"]:
        return True
    for ref in row["canonical_paths"]:
        expected = ref["pointer"].split("/")
        actual = scope["parameter_ref"].split("/")
        if len(expected) == len(actual) and all(
                (x == y or (x == "*" and y == scope["component_ref"])) for x,y in zip(expected,actual)):
            if "global_body" in expected and scope["component_ref"] != "global_body":
                continue
            return True
    return False


def compare(raw):
    with localcontext() as ctx:
        ctx.prec = 100
        return _compare(raw)


def _compare(raw):
    data = decode(raw)
    Draft202012Validator(read(REQUEST)).validate(data)
    a, b = data["reference"], data["target"]
    require((a["role"], b["role"]) == ROLES[data["basis"]], "comparison roles/basis mismatch")
    for side in (a, b):
        validate_quantity(side["quantity"])
        validate_uncertainty(side["uncertainty"])
    policies = {x["metric_id"]: x for x in data["policies"]}
    require(len(policies) == len(data["policies"]), "duplicate metric policy")
    require(all(Decimal(p["tolerance"]) >= ZERO and Decimal(p["residual_error_bound"]) >= ZERO
                for p in policies.values()), "negative policy bound")
    out = {"schema_version":"cal.scoped-twin-comparison-result.v0.1-candidate",
           "request_raw_sha256":"sha256:"+hashlib.sha256(raw).hexdigest(),
           "basis":data["basis"], "reference_artifact":a["artifact"], "target_artifact":b["artifact"],
           "reference_scope":a["scope"], "target_scope":b["scope"],
           "difference_origin":data["difference_origin"], "evidence_state":"not_assessed",
           "reasons":[], "metrics":[], "categorical_result":"not_assessed",
           "review_disposition":"review_required", "authority":{k:False for k in AUTHORITY}}
    reasons = out["reasons"]
    for side in (a,b):
        role = side["role"]
        if side["evidence_state"] != "declared_comparable":
            reasons.append(role+"_"+side["evidence_state"])
        if side["artifact"] is None or side["scope"] is None or side["quantity"] is None:
            reasons.append(role+"_missing_context")
        if side["origin"] not in EVIDENCE_ORIGINS[role]:
            reasons.append(role+"_origin_incompatible")
        if role == "observed" and (side["observation_time_ref"] is None or not side["evidence_refs"]):
            reasons.append("observed_missing_evidence_or_time")
    if (a["artifact"] is not None and b["artifact"] is not None
            and a["artifact"]["ref"] == b["artifact"]["ref"]
            and a["artifact"]["raw_sha256"] != b["artifact"]["raw_sha256"]):
        reasons.append("artifact_reference_conflict")
    if a["scope"] != b["scope"]:
        reasons.append("scope_mismatch")
    if not reasons:
        f = load_families().get(a["scope"]["family_id"])
        qa, qb = a["quantity"], b["quantity"]
        if f is None:
            reasons.append("unsupported_family")
        elif not canonical_path_matches(a["scope"]):
            reasons.append("legacy_parameter_path_mismatch")
        elif not family_matches(f,qa) or not family_matches(f,qb):
            reasons.append("family_shape_or_unit_mismatch")
        elif not compatible(qa,qb):
            reasons.append("quantity_context_mismatch")
        else:
            out["evidence_state"] = "declared_comparable"
            if f["metric"] == "external_evol_review":
                require(not policies, "numeric policy for topology reference")
                reasons.append("external_evol_mapping_required")
            elif f["metric"] == "representation_only":
                require(not policies, "numeric policy for representation-only family")
                reasons.append("representation_only_metric_not_defined")
            elif f["metric"] == "category":
                require(not policies, "numeric policy for categorical family")
                out["categorical_result"] = ("equal_declared_symbol" if qa["symbol"] == qb["symbol"]
                                             else "different_declared_symbol")
            else:
                metrics = numeric_metrics(f,qa,qb)
                require(set(policies) <= {m[0] for m in metrics}, "policy metric not defined for family")
                for key, unit, n2, estimate, guard in metrics:
                    p = policies.get(key)
                    require(p is None or p["unit"] == unit, "policy unit mismatch")
                    out["metrics"].append({"metric_id":key,"unit":unit,"estimate":str(estimate),
                        "numeric_guard":str(guard),"policy":p,"numerical_result":classification(n2,p,guard)})
                if any(m["policy"] is None for m in out["metrics"]):
                    reasons.append("missing_metric_policy")
    Draft202012Validator(read(RESULT)).validate(out)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("request", type=Path)
    a = p.parse_args()
    try:
        require(a.request.is_file() and not a.request.is_symlink(), "regular input required")
        with a.request.open("rb") as f:
            raw = f.read(LIMIT+1)
        print(json.dumps(compare(raw), indent=2, allow_nan=False))
    except (ValueError, OSError, RecursionError, ValidationError) as exc:
        p.exit(2, "comparison rejected: " + str(exc)[:300] + "\n")


if __name__ == "__main__":
    main()
