import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import unittest
from jsonschema import Draft202012Validator, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/metrology"))
import compare as cal


def artifact(name, digit="a"):
    return {"ref":name,"raw_sha256":"sha256:"+digit*64}


def quantity(value="0", unit="rad", frame="joint_axis"):
    return {"kind":"scalar","unit":unit,"frame_ref":frame,"value":value}


def scope(family="joint.zero_offset", parameter="/kinematic_offsets_map/axis_1/zero_point_offset_rad_float"):
    return {"source":{"digest_profile":"OPENRGD_SOURCE_TREE_SHA256_V1","source_root":"sha256:"+"b"*64},
            "instance_scope":{"namespace_ref":"fixture","instance_ref":"robot_1"},
            "as_built_revision":{"record_id":"asbuilt_1","record_digest":"sha256:"+"c"*64,
                                 "digest_profile":"EVOL_V02_PYTHON_SORTED_JSON_SHA256"},
            "component_ref":"axis_1","family_id":family,"parameter_ref":parameter,
            "comparison_context":artifact("context","d")}


def side(role, q, s):
    return {"role":role,"artifact":artifact(role,"e" if role=="effective" else "f"),
            "scope":copy.deepcopy(s),"evidence_state":"declared_comparable",
            "origin":{"nominal":"nominal_model","effective":"effective_model",
                      "observed":"physical_sensor"}[role],
            "quantity":q,"uncertainty":{"kind":"unknown"},
            "observation_time_ref":artifact("time") if role=="observed" else None,
            "evidence_refs":[artifact("observation")] if role=="observed" else []}


def policy(metric="absolute", unit="rad", tolerance="0.005", bound="0.001"):
    return {"metric_id":metric,"unit":unit,"tolerance":tolerance,
            "residual_error_bound":bound,"protocol_ref":artifact("protocol")}


def request(qa=None,qb=None,family="joint.zero_offset",param="/kinematic_offsets_map/axis_1/zero_point_offset_rad_float"):
    s=scope(family,param)
    return {"schema_version":"cal.scoped-twin-comparison.v0.1-candidate",
            "basis":"effective_to_observed",
            "reference":side("effective",qa if qa is not None else quantity(),s),
            "target":side("observed",qb if qb is not None else quantity("0.001"),s),
            "difference_origin":"unspecified","policies":[policy()]}


def run(r):
    raw=json.dumps(r,allow_nan=False).encode()
    result=cal.compare(raw)
    if result["request_raw_sha256"]!="sha256:"+hashlib.sha256(raw).hexdigest():
        raise ValueError("request hash mismatch")
    return result


def quat(xyzw, source="sensor", target="body"):
    return {"kind":"quaternion","source_frame_ref":source,"target_frame_ref":target,
            "convention":"target_from_source","xyzw":xyzw}


def transform(xyz,q):
    return {"kind":"rigid_transform","source_frame_ref":"sensor","target_frame_ref":"body",
            "convention":"target_from_source","translation_m":xyz,"quaternion_xyzw":q}


def vec(values,unit="m",frame="body"):
    return {"kind":"vector","unit":unit,"frame_ref":frame,"values":values}


def matrix(values,units,rows=3,cols=3,semantic="generic",frame="sensor"):
    return {"kind":"matrix","semantic":semantic,"rows":rows,"cols":cols,"units":units,
            "frame_ref":frame,"values":values}


class Tests(unittest.TestCase):
    def assert_result(self,r,expected):
        result=run(r)
        self.assertEqual(result["metrics"][0]["numerical_result"],expected)
        self.assertTrue(all(v is False for v in result["authority"].values()))
        self.assertEqual(result["review_disposition"],"review_required")
        return result

    def assert_gap(self,r,reason):
        result=run(r)
        self.assertIn(reason,result["reasons"])
        self.assertEqual(result["metrics"],[])
        self.assertTrue(all(v is False for v in result["authority"].values()))
        return result

    def test_schemas(self):
        for path in (cal.REQUEST,cal.RESULT):
            Draft202012Validator.check_schema(cal.read(path))

    def test_scalar_within(self):
        self.assert_result(request(),"within_declared_tolerance")

    def test_scalar_outside(self):
        self.assert_result(request(qb=quantity("0.02")),"outside_declared_tolerance")

    def test_scalar_guard_boundary(self):
        self.assert_result(request(qb=quantity("0.004")),"within_declared_tolerance")
        self.assert_result(request(qb=quantity("0.006")),"indeterminate")

    def test_bound_larger_than_tolerance(self):
        r=request(qb=quantity("0"))
        r["policies"]=[policy(bound="0.01")]
        self.assert_result(r,"indeterminate")

    def test_nominal_effective_distinct(self):
        r=request(qa=quantity("0"),qb=quantity("0.02"))
        r["basis"]="nominal_to_effective"
        r["reference"]=side("nominal",quantity(),r["reference"]["scope"])
        r["target"]=side("effective",quantity("0.02"),r["target"]["scope"])
        self.assert_result(r,"outside_declared_tolerance")
        self.assert_result(request(qa=quantity("0.02"),qb=quantity("0.021")),"within_declared_tolerance")

    def test_roles_rejected(self):
        r=request();r["basis"]="nominal_to_observed"
        with self.assertRaises(ValueError):run(r)

    def test_missing_measurement(self):
        r=request();r["target"]["quantity"]=None;r["target"]["evidence_state"]="not_observed"
        self.assert_gap(r,"observed_not_observed")

    def test_stale(self):
        r=request();r["target"]["evidence_state"]="stale"
        self.assert_gap(r,"observed_stale")

    def test_no_simulation_promotion(self):
        for origin in ("simulation","derived","nominal_model"):
            with self.subTest(origin=origin):
                r=request();r["target"]["origin"]=origin
                self.assert_gap(r,"observed_origin_incompatible")

    def test_missing_clock(self):
        r=request();r["target"]["observation_time_ref"]=None
        self.assert_gap(r,"observed_missing_evidence_or_time")

    def test_cross_root(self):
        r=request();r["target"]["scope"]["source"]["source_root"]="sha256:"+"9"*64
        self.assert_gap(r,"scope_mismatch")

    def test_cross_asbuilt(self):
        r=request();r["target"]["scope"]["as_built_revision"]["record_id"]="asbuilt_2"
        self.assert_gap(r,"scope_mismatch")

    def test_same_artifact_ref_different_bytes(self):
        r=request()
        r["target"]["artifact"]["ref"]=r["reference"]["artifact"]["ref"]
        self.assert_gap(r,"artifact_reference_conflict")

    def test_wrong_parameter(self):
        r=request()
        for s in (r["reference"],r["target"]):s["scope"]["parameter_ref"]="/kinematic_offsets_map/other/zero_point_offset_rad_float"
        self.assert_gap(r,"legacy_parameter_path_mismatch")

    def test_unit_mismatch(self):
        self.assert_gap(request(qb=quantity("0.01","deg")),"family_shape_or_unit_mismatch")
        self.assert_gap(request(quantity("0","m"),quantity("0","m")),"family_shape_or_unit_mismatch")

    def test_frame_mismatch(self):
        self.assert_gap(request(qb=quantity("0.001",frame="different_axis")),"quantity_context_mismatch")

    def test_no_auto_wrap(self):
        self.assert_result(request(qa=quantity("-3.14"),qb=quantity("3.14")),"outside_declared_tolerance")

    def test_missing_policy(self):
        r=request();r["policies"]=[]
        x=self.assert_result(r,"not_assessed")
        self.assertIn("missing_metric_policy",x["reasons"])

    def test_bad_policies(self):
        for p in (policy(unit="m"),policy(metric="unknown"),policy(bound="-0.001")):
            r=request();r["policies"]=[p]
            with self.assertRaises(ValueError):run(r)
        r=request();r["policies"].append(copy.deepcopy(r["policies"][0]))
        with self.assertRaises(ValueError):run(r)

    def test_vector_exact_squared_boundary(self):
        r=request(vec(["0","0","0"]),vec(["0.003","0.004","0"]),
                  "sensor.relative_translation","sensor_1/relative_translation")
        r["policies"]=[policy("l2","m","0.006","0.001")]
        self.assert_result(r,"within_declared_tolerance")
        r["policies"]=[policy("l2","m","0.005","0.001")]
        self.assert_result(r,"indeterminate")

    def test_matrix_frobenius(self):
        a=matrix(["1","0","0","0","1","0","0","0","1"],["1"])
        b=copy.deepcopy(a);b["values"][0]="1.1"
        r=request(a,b,"imu.gyro_scale","imu_1/scale")
        r["policies"]=[policy("frobenius","1","0.2","0.01")]
        self.assert_result(r,"within_declared_tolerance")

    def test_mixed_camera_matrix(self):
        a=matrix(["800","0","640","0","800","360","0","0","1"],["px"]*6+["1"]*3,semantic="camera_intrinsic",frame="pixel")
        b=copy.deepcopy(a);b["values"][0]="801"
        r=request(a,b,"camera.k","/sensor_intrinsics_map/axis_1/camera_matrix_k_vec9_float")
        r["policies"]=[policy("element_0","px","2","0.1")]
        x=self.assert_result(r,"within_declared_tolerance")
        self.assertEqual(len(x["metrics"]),9)
        self.assertEqual(x["metrics"][8]["unit"],"1")
        self.assertEqual(x["metrics"][8]["numerical_result"],"not_assessed")

    def test_matrix_shape(self):
        q=matrix(["1"],["1"])
        with self.assertRaises(ValueError):run(request(q,q,"imu.gyro_scale","imu/scale"))

    def test_camera_wrong_units(self):
        q=matrix(["800","0","640","0","800","360","0","0","1"],["px"],semantic="camera_intrinsic")
        self.assert_gap(request(q,q,"camera.k","/sensor_intrinsics_map/axis_1/camera_matrix_k_vec9_float"),
                        "family_shape_or_unit_mismatch")

    def test_quaternion_antipodal(self):
        r=request(quat(["0","0","0","1"]),quat(["0","0","0","-1"]),"sensor.relative_rotation","sensor/rotation")
        r["policies"]=[policy("rotation_angle","rad","0","0")]
        x=self.assert_result(r,"within_declared_tolerance")
        self.assertEqual(x["metrics"][0]["estimate"],"0")

    def test_quaternion_pi(self):
        r=request(quat(["0","0","0","1"]),quat(["0","0","1","0"]),"sensor.relative_rotation","sensor/rotation")
        r["policies"]=[policy("rotation_angle","rad","3","0.001")]
        self.assert_result(r,"outside_declared_tolerance")

    def test_quaternion_invalid(self):
        with self.assertRaises(ValueError):
            run(request(quat(["0","0","0","0"]),quat(["0","0","0","1"]),"sensor.relative_rotation","sensor/rotation"))

    def test_proper_matrix_and_reflection(self):
        def rot(v):return {"kind":"rotation_matrix","source_frame_ref":"sensor","target_frame_ref":"body",
                           "convention":"target_from_source","values":v}
        a=rot(["1","0","0","0","1","0","0","0","1"])
        b=rot(["0","-1","0","1","0","0","0","0","1"])
        r=request(a,b,"sensor.relative_rotation","sensor/rotation")
        r["policies"]=[policy("rotation_angle","rad","2","0.01")]
        self.assert_result(r,"within_declared_tolerance")
        r["target"]["quantity"]=rot(["-1","0","0","0","1","0","0","0","1"])
        with self.assertRaises(ValueError):run(r)

    def test_no_cross_representation_conversion(self):
        r=request(quat(["0","0","0","1"]),
                  {"kind":"rotation_matrix","source_frame_ref":"sensor","target_frame_ref":"body",
                   "convention":"target_from_source","values":["1","0","0","0","1","0","0","0","1"]},
                  "sensor.relative_rotation","sensor/rotation")
        self.assert_gap(r,"quantity_context_mismatch")

    def test_transform_separate_axes(self):
        r=request(transform(["0","0","0"],["0","0","0","1"]),
                  transform(["0.001","0","0"],["0","0","1","0"]),
                  "sensor.relative_transform","sensor/relative_transform")
        r["policies"]=[policy("translation_l2","m","0.01","0.001"),
                       policy("rotation_angle","rad","0.01","0.001")]
        x=self.assert_result(r,"within_declared_tolerance")
        self.assertEqual([(m["unit"],m["numerical_result"]) for m in x["metrics"]],
                         [("m","within_declared_tolerance"),("rad","outside_declared_tolerance")])

    def test_covariance_psd_not_bound(self):
        r=request()
        r["reference"]["uncertainty"]={"kind":"covariance","basis_ref":artifact("basis"),
             "axes":["x","y"],"axis_units":["m","rad"],"values":["1","1","1","1"]}
        r["policies"]=[]
        self.assert_result(r,"not_assessed")

    def test_covariance_negative_or_asymmetric(self):
        for values in (["1","2","2","1"],["1","1","0","1"],["0","1","1","1"]):
            r=request()
            r["target"]["uncertainty"]={"kind":"covariance","basis_ref":artifact("basis"),
                 "axes":["x","y"],"axis_units":["m","m"],"values":values}
            with self.assertRaises(ValueError):run(r)

    def test_unknown_vs_zero_uncertainty(self):
        r=request();r["target"]["uncertainty"]={"kind":"unknown","values":["0"]}
        with self.assertRaises(ValidationError):run(r)

    def test_category(self):
        a={"kind":"enum","domain_ref":artifact("lens_model"),"symbol":"PLUMB_BOB"}
        b={**a,"symbol":"FISHEYE"}
        r=request(a,b,"camera.distortion_model","/sensor_intrinsics_map/axis_1/distortion_model_enum")
        r["policies"]=[]
        self.assertEqual(run(r)["categorical_result"],"different_declared_symbol")

    def test_topology_needs_evol(self):
        q={"kind":"topology_ref","graph_ref":artifact("graph")}
        r=request(q,q,"topology.review","graph")
        r["policies"]=[]
        self.assert_gap(r,"external_evol_mapping_required")

    def test_rpy_not_euclidean(self):
        q=vec(["0","0","0"],"rad")
        r=request(q,q,"sensor.mount_rotation_delta","/sensor_extrinsics_delta_map/axis_1/mount_delta_rpy_rad_vec3_float")
        r["policies"]=[]
        self.assert_gap(r,"representation_only_metric_not_defined")

    def test_duplicate_nonfinite_or_numeric_strings(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b' '* (cal.LIMIT+1)):
            with self.assertRaises(ValueError):cal.compare(raw)
        r=request(qb=quantity("NaN"))
        with self.assertRaises(ValidationError):run(r)

    def test_request_hash_and_authority(self):
        r=request();x=run(r)
        self.assertEqual(x["request_raw_sha256"],"sha256:"+hashlib.sha256(json.dumps(r).encode()).hexdigest())
        x["authority"]["identity_verified"]=True
        with self.assertRaises(ValidationError):Draft202012Validator(cal.read(cal.RESULT)).validate(x)


if __name__=="__main__":
    unittest.main()
