"""Actual Core-CAL/EVOL source resolver and synthetic scalar declarations only."""
import copy
import json
import os
from pathlib import Path
import sys
import unittest
from jsonschema import ValidationError

ROOT=Path(__file__).resolve().parents[1]
CORE=Path(os.environ["EVOL_CORE_CHECKOUT"])
EVOL=Path(os.environ["CAL_01E1_EVOL"])
STANDARD=Path(os.environ["CAL_01E1_STANDARD"])
sys.path.insert(0,str(ROOT/"tools/joint_model"))
import review as m
# Import original EVOL fixture BEFORE Core loader inserts conformance path.
sys.path.insert(0,str(EVOL/"contracts/evolution/v0.2.0"))
import foundation_conformance as owner
R=m.Reviewer(core=CORE,evol=EVOL)
raw=m.encode
cp=copy.deepcopy


def art(name):
    return {"ref":name,"raw_sha256":m.sha(name.encode())}


def sample(family,value,unit,coordinate="joint-axis",uncertainty=None):
    return {"family_id":family,"kind":"estimated","value":value,"unit":unit,
            "coordinate_ref":coordinate,"uncertainty":{"kind":"unknown"} if uncertainty is None else uncertainty,
            "method_ref":art("fixture-method"),"evidence_refs":[art("fixture-evidence")]}


class Tests(unittest.TestCase):
    def setUp(self):
        f=owner.FoundationConformance()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.f=f
        self.configure("REVOLUTE")

    def configure(self,kind,drive_kind="angular"):
        f=self.f
        d=f.description()
        d["joint_topology_map"]["axis"]["type_enum"]=kind
        d["actuators_topology_map"]={"drive-actuator":{"drives_joint_ref_str":"axis",
                "component_model_ref_str":"drive-model"}}
        f.put(owner.SC.DESCRIPTION,d)
        f.reseal()
        self.rev=f.revision()
        slot=self.rev["component_slots"][0]
        self.q={"schema_version":"cal.joint-actuator-parameter-model.v0.1-candidate",
                "context":{"source":{"digest_profile":"OPENRGD_SOURCE_TREE_SHA256_V1","source_root":self.rev["design_source_root"]},
                    "instance_scope":self.rev["instance_scope"],"as_built_revision":m.app.evol_ref(self.rev),
                    "conditions_ref":art("conditions")},
                "joint_ref":"axis","joint_kind":kind,
                "joint_coordinate":{"ref":"joint-axis","kind":"linear" if kind=="PRISMATIC" else "angular","frame_ref":"joint-frame"},
                "actuator":{"actuator_ref":"drive-actuator","slot_id":slot["slot_id"],
                    "component_instance_claim":slot["component_instance_claim"],"firmware_artifact":None,
                    "coordinate":{"ref":"motor-axis","kind":drive_kind,"frame_ref":"motor-frame"}},
                "encoder":{"encoder_ref":"encoder-fixture","sensed_coordinate_ref":"motor-axis",
                    "representation":"native_count","counter_semantics":"multi_turn","reference_scope":"unknown","boot_ref":None},
                "transmission":{"kind":"independent_single_axis","input_coordinate_ref":"motor-axis",
                                "output_coordinate_ref":"joint-axis","external_relation_ref":None},
                "homing_procedure_ref":None,"homing_requirement":"unknown","samples":[],"grants_authority":False}
        # Avoid aliasing the actual EVOL validator's decoded records.
        self.q=cp(self.q)

    def call(self,q=None):
        data=self.q if q is None else q
        before={p.relative_to(self.f.spec).as_posix():p.read_bytes() for p in self.f.spec.rglob("*") if p.is_file()}
        out=R.review(raw(data),raw(self.rev),bundle=self.f.bundle,source_profile_raw=self.f.policy)
        after={p.relative_to(self.f.spec).as_posix():p.read_bytes() for p in self.f.spec.rglob("*") if p.is_file()}
        self.assertEqual(before,after)
        self.assertEqual(out["request_raw_sha256"],m.sha(raw(data)))
        self.assertEqual(out["as_built_raw_sha256"],m.sha(raw(self.rev)))
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        return out

    def checked(self,*samples):
        self.q["samples"]=list(samples)
        return self.call()

    def denied(self,code,*samples):
        self.q["samples"]=list(samples)
        with self.assertRaisesRegex(ValueError,code):self.call()

    def test_actual_core_source_and_evol_slot(self):
        out=self.checked(sample("joint.zero_offset","0.01","rad"),
                         sample("encoder.zero_native","1234","count","motor-axis"),
                         sample("encoder.direction","-1","1","motor-axis"),
                         sample("transmission.output_per_input","0.1","rad/rad"),
                         sample("transmission.direction","1","1"))
        self.assertEqual(out["source_status"],"exact_declared_root_and_joint")
        self.assertEqual(out["scope_status"],"joint_and_actuator_declarations_linked")
        self.assertEqual(out["sample_count"],5)
        self.assertIn("joint.mechanical_zero",out["missing_families"])

    def test_nominal_ratio_not_implicitly_applied(self):
        self.assertIn("transmission.output_per_input",self.call()["missing_families"])

    def test_prismatic_rotary_drive_explicit_m_per_rad(self):
        self.configure("PRISMATIC")
        out=self.checked(sample("joint.zero_offset","0.002","m"),
                         sample("encoder.counts_per_unit","600","count/rad","motor-axis"),
                         sample("transmission.output_per_input","0.005","m/rad"),
                         sample("dynamics.stiffness","500","N/m"),
                         sample("dynamics.reflected_inertia","2","kg"))
        self.assertEqual(out["sample_count"],5)

    def test_linear_drive_angular_joint(self):
        self.configure("REVOLUTE","linear")
        self.assertEqual(self.checked(sample("transmission.output_per_input","10","rad/m"),
                    sample("encoder.counts_per_unit","1000","count/m","motor-axis"),
                    sample("actuator.effort_constant","1","N/A","motor-axis"))["sample_count"],3)

    def test_prismatic_linear_drive(self):
        self.configure("PRISMATIC","linear")
        self.assertEqual(self.checked(sample("transmission.output_per_input","1","m/m"))["sample_count"],1)

    def test_no_angular_value_in_linear_joint(self):
        self.configure("PRISMATIC");self.denied("PARAMETER_UNIT_MISMATCH",sample("joint.zero_offset","0.02","rad"))

    def test_no_negative_ratio_or_zero(self):
        for x in ("-15","0"):
            self.denied("PARAMETER_RANGE",sample("transmission.output_per_input",x,"rad/rad"))

    def test_direction_is_explicit_binary_sign(self):
        self.denied("PARAMETER_RANGE",sample("encoder.direction","0","1","motor-axis"))
        self.denied("PARAMETER_RANGE",sample("transmission.direction","2","1"))

    def test_encoder_native_zero_is_integer(self):
        self.denied("PARAMETER_RANGE",sample("encoder.zero_native","1.5","count","motor-axis"))

    def test_encoder_cannot_use_unbound_frame(self):
        self.denied("PARAMETER_COORDINATE_MISMATCH",sample("encoder.zero_native","12","count"))

    def test_encoder_can_measure_joint_coordinate(self):
        self.q["encoder"]["sensed_coordinate_ref"]="joint-axis"
        self.assertEqual(self.checked(sample("encoder.zero_native","0","count"))["sample_count"],1)

    def test_boot_scoped_reference_requires_boot(self):
        self.q["encoder"]["reference_scope"]="boot_scoped"
        with self.assertRaisesRegex(ValueError,"ENCODER_BOOT_SCOPE"):self.call()
        self.q["encoder"]["boot_ref"]="boot-fixture"
        self.assertEqual(self.call()["sample_count"],0)

    def test_persistent_claim_does_not_infer_current_position(self):
        self.q["encoder"]["reference_scope"]="persistent_claim"
        self.assertFalse(self.call()["authority"]["encoder_binding_verified"])

    def test_coupled_relation_declared_not_flattened(self):
        self.q["transmission"].update(kind="coupled_or_nonlinear_unresolved",external_relation_ref=art("coupled-relation"))
        self.assertIn("TRANSMISSION_RELATION_UNRESOLVED",self.call()["reasons"])
        self.denied("TRANSMISSION_MODEL_UNRESOLVED",sample("transmission.output_per_input","1","rad/rad"))

    def test_coupled_needs_external_relation(self):
        self.q["transmission"]["kind"]="coupled_or_nonlinear_unresolved"
        with self.assertRaisesRegex(ValueError,"TRANSMISSION_RELATION_REQUIRED"):self.call()

    def test_observed_bounds_not_safe_limits(self):
        out=self.checked(sample("joint.observed_range_lower","-2","rad"),
                         sample("joint.observed_range_upper","1","rad"),
                         sample("joint.safe_rest_reference","3","rad"))
        self.assertFalse(out["authority"]["safe_limits_verified"])
        self.assertFalse(out["authority"]["actuation_enabled"])

    def test_observed_bounds_order(self):
        self.denied("OBSERVED_RANGE_ORDER",sample("joint.observed_range_lower","2","rad"),
                    sample("joint.observed_range_upper","1","rad"))

    def test_duplicate_family_not_last_writer_wins(self):
        self.denied("DUPLICATE_PARAMETER_FAMILY",sample("joint.zero_offset","0","rad"),sample("joint.zero_offset","1","rad"))

    def test_nonnegative_physical_coefficients(self):
        self.denied("PARAMETER_RANGE",sample("dynamics.viscous_friction","-1","N*m*s/rad"))
        self.denied("PARAMETER_RANGE",sample("joint.backlash","-0.01","rad"))
        self.denied("PARAMETER_RANGE",sample("transmission.efficiency","1.1","1"))

    def test_unknown_not_zero_uncertainty(self):
        out=self.checked(sample("joint.zero_offset","0","rad"))
        self.assertIn("UNKNOWN_UNCERTAINTY",out["reasons"])
        u={"kind":"standard_uncertainty","value":"0","unit":"rad","method_ref":art("uncertainty")}
        self.assertNotIn("UNKNOWN_UNCERTAINTY",self.checked(sample("joint.zero_offset","0","rad",uncertainty=u))["reasons"])

    def test_uncertainty_same_unit(self):
        u={"kind":"standard_uncertainty","value":"0.1","unit":"m","method_ref":art("uncertainty")}
        self.denied("UNCERTAINTY_UNIT_OR_RANGE",sample("joint.zero_offset","0","rad",uncertainty=u))

    def test_nominal_type_cannot_be_substituted(self):
        self.q["joint_kind"]="PRISMATIC";self.q["joint_coordinate"]["kind"]="linear"
        with self.assertRaisesRegex(ValueError,"NOMINAL_JOINT_KIND_OR_REF_MISMATCH"):self.call()

    def test_no_actuator_name_alias(self):
        self.q["actuator"]["actuator_ref"]="Drive-Actuator"
        with self.assertRaisesRegex(ValueError,"NOMINAL_ACTUATOR_RELATION_MISMATCH"):self.call()

    def test_as_built_scope_mismatch(self):
        self.q["context"]["as_built_revision"]["record_id"]="other"
        with self.assertRaisesRegex(ValueError,"AS_BUILT_CONTEXT_MISMATCH"):self.call()

    def test_component_instance_not_inferred_from_model(self):
        self.q["actuator"]["component_instance_claim"]["instance_ref"]="other"
        with self.assertRaisesRegex(ValueError,"ACTUATOR_SLOT_CLAIM_MISMATCH"):self.call()

    def test_unsealed_source_no_positive_resolution(self):
        d=self.f.get(owner.SC.DESCRIPTION);d["joint_topology_map"]["other"]={}
        self.f.put(owner.SC.DESCRIPTION,d)
        self.assertEqual(self.call()["source_status"],"unresolved")

    def test_passive_joint_without_actuator(self):
        self.q.update(actuator=None,transmission=None,encoder=None)
        self.assertEqual(self.checked(sample("joint.mechanical_zero","0","rad"))["scope_status"],"joint_declaration_only")

    def test_homing_reference_no_execution(self):
        self.q["homing_requirement"]="required_claim"
        self.assertIn("HOMING_REQUIREMENT_OR_PROCEDURE_UNRESOLVED",self.call()["reasons"])
        self.q["homing_procedure_ref"]=art("procedure")
        self.assertFalse(self.call()["authority"]["actuation_enabled"])

    def test_safety_setting_and_positive_authority_forbidden(self):
        self.q["torque_limit"]=100
        with self.assertRaises(ValidationError):self.call()
        del self.q["torque_limit"]
        self.q["grants_authority"]=True
        with self.assertRaises(ValidationError):self.call()
        self.q["grants_authority"]=False
        out=self.call();out["authority"]["profile_committed"]=True
        with self.assertRaises(ValidationError):R.v["joint-actuator-parameter-review"].validate(out)


class CrosswalkTests(unittest.TestCase):
    def test_exact_canonical_source_paths_and_register(self):
        root=m.app.exact_checkout(STANDARD,"afe1a831b950a4e6560f0285a0103fc4eaa343b7")
        reg=m.session.read(m.REGISTRY)
        prior=m.session.read(ROOT/"docs/compatibility/cal-parameter-register.v0.1-candidate.json")
        ids={x["id"] for x in prior["entries"]}
        self.assertEqual(len(m.family_map()),27)
        self.assertEqual(len(reg["families"]),27)
        refs=[]
        for row in reg["families"]:
            self.assertTrue(set(row["register_refs"])<=ids)
            refs.extend(row["source_references"])
        refs.extend(reg["related_non_metrology"])
        for ref in refs:
            with self.subTest(path=ref["file"],pointer=ref["pointer"]):
                # Actual Core conservative JSONC parser, not guessed aliases.
                _,_,doc=R.resolver.source.parse_conservative((root/ref["file"]).read_bytes())
                mirror=json.loads((root/("standard/"+ref["file"][5:-1])).read_bytes())
                self.assertEqual(doc,mirror)
                states=[doc]
                for part in ref["pointer"].split("/")[1:]:
                    states=[v for x in states if isinstance(x,dict)
                            for v in (list(x.values()) if part=="*" else [x[part]] if part in x else [])]
                self.assertTrue(states,"unresolved source pointer")
        self.assertEqual((root/"spec/01_foundation/calibration.jsonc").read_bytes(),
                         (root/"src/openrgd/seeds/default/spec/01_foundation/calibration.jsonc").read_bytes())


if __name__=="__main__":unittest.main()
