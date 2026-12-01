"""Actual Core/EVOL/01E.1 source and 01D.2 session review; synthetic only."""
import copy
import os
from pathlib import Path
import unittest
from jsonschema import ValidationError

import test_cal_joint_model as previous
import correction as c
import test_cal_session_review as sessions

R=c.Reviewer(core=previous.CORE,evol=previous.EVOL,history=Path(os.environ["CAL_01D2_HISTORY"]))
raw=c.encode
cp=copy.deepcopy
art=previous.art
sample=previous.sample
DYN="01_foundation/actuation_dynamics.jsonc"
DESC="01_foundation/description.jsonc"
DAMP="/joint_dynamics_map/declared-row/compliance_model/joint_damping_nm_s_per_rad_float"
FRIC="/joint_dynamics_map/declared-row/friction_model/viscous_friction_nm_s_per_rad_float"
BACK="/joint_dynamics_map/declared-row/friction_model/backlash_hysteresis_rad_float"


class Tests(unittest.TestCase):
    def setUp(self):
        old=previous.Tests();old.setUp();self.addCleanup(old.doCleanups)
        self.old=old;self.f=old.f
        self.configure()

    def configure(self,kind="REVOLUTE",drive="angular"):
        self.old.configure(kind,drive);self.q=self.old.q
        d=self.f.get(DESC)
        d["joint_topology_map"]["axis"]["dynamics_ideal"]={"damping_nms_rad_float":0.1}
        d["actuators_topology_map"]["drive-actuator"]["mechanical_reduction_ratio_float"]=15
        self.f.put(DESC,d)
        self.f.put(DYN,{"joint_dynamics_map":{"declared-row":{
            "target_joint_ref_str":"axis","component_model_ref_str":"drive-model",
            "friction_model":{"viscous_friction_nm_s_per_rad_float":0.15,"coulomb_friction_nm_float":0.4,
                              "backlash_hysteresis_rad_float":0.005},
            "compliance_model":{"joint_damping_nm_s_per_rad_float":40,"joint_stiffness_nm_rad_float":1200},
            "inertia_model":{"reflected_inertia_kgm2_float":0.12}}},
            "actuator_model_dynamics_map":{"drive-model":{"base_component_ref_str":"drive-model",
                "electrical_model":{"phase_resistance_ohm_float":0.125,"phase_inductance_h_float":0.000036,
                                    "torque_constant_kt_nm_a_float":0.095},
                "rotor_dynamics":{"rotor_inertia_kgm2_float":0.00045}}}})
        self.f.policy=previous.owner.policy(self.f.required+[DYN],self.f.optional)
        self.seal()

    def seal(self):
        self.f.reseal();self.rev=self.f.revision()
        self.q["context"]["source"]["source_root"]=self.rev["design_source_root"]
        self.q["context"]["as_built_revision"]=c.joint.app.evol_ref(self.rev)
        self.q["context"]["instance_scope"]=self.rev["instance_scope"]
        self.q["actuator"]["component_instance_claim"]=self.rev["component_slots"][0]["component_instance_claim"]

    def request(self,s,op="record_only",target=None,pointer=None,file=DYN,unit=None):
        self.q["samples"]=[s]
        ref=None if pointer is None else {"file":"spec/"+file,"pointer":pointer,
            "raw_sha256":c.sha((self.f.spec/file).read_bytes()),"unit":unit or s["unit"],
            "coordinate_ref":s["coordinate_ref"]}
        return {"schema_version":"cal.joint-correction-review.v0.1-candidate",
                "joint_model_raw_sha256":c.sha(raw(self.q)),"as_built_raw_sha256":c.sha(raw(self.rev)),
                "source_profile_raw_sha256":c.sha(self.f.policy),"sample_index":0,"family_id":s["family_id"],
                "operation":op,"target_family_id":target,"nominal":ref,
                "interpretation_method_ref":art("fixture-interpretation"),"legacy_session":None,"grants_authority":False}

    def call(self,r,**kw):
        before={p.relative_to(self.f.spec).as_posix():p.read_bytes() for p in self.f.spec.rglob("*") if p.is_file()}
        out=R.review(raw(r),raw(self.q),raw(self.rev),bundle=self.f.bundle,source_profile_raw=self.f.policy,**kw)
        after={p.relative_to(self.f.spec).as_posix():p.read_bytes() for p in self.f.spec.rglob("*") if p.is_file()}
        self.assertEqual(before,after)
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        self.assertEqual(out["request_raw_sha256"],c.sha(raw(r)))
        return out

    def denied(self,r,code,**kw):
        with self.assertRaisesRegex(ValueError,code):self.call(r,**kw)

    def test_rule_coverage_and_no_policy_targets(self):
        rules=c.rules()
        self.assertEqual(len(rules),27)
        self.assertEqual(sum(len(x["operations"])>1 for x in rules.values()),12)
        for k,r in rules.items():
            f=c.joint.family_map()[k]
            for ref in r["nominal_rules"]:
                self.assertTrue(any(x["file"]==ref["file"] and x["pointer"]==ref["pattern"] and
                                    not x["role"].startswith("legacy") for x in f["source_references"]))
                # A catalog group named performance_limits also contains Kt.
                # Reject actual policy/limit leaves, not arbitrary substrings.
                self.assertNotIn("limits_ideal",c.tokens(ref["pattern"]))
                self.assertNotIn("joint_limits",c.tokens(ref["pattern"]))
                self.assertNotIn("application_limits",c.tokens(ref["pattern"]))
                self.assertNotIn("safety_envelopes_map",c.tokens(ref["pattern"]))
                self.assertNotRegex(c.tokens(ref["pattern"])[-1],r"(^|_)(limit|max|peak|min)(_|$)")

    def test_absolute_replacement(self):
        x=self.call(self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK))
        self.assertEqual(x["status"],"candidate_projection")
        self.assertEqual(x["projection"]["nominal_value"],"0.005")
        self.assertEqual(x["projection"]["candidate_value"],"0.003")
        self.assertEqual(x["projection"]["operand_semantics"],"absolute_sample")
        self.assertEqual(x["projection"]["nominal_fragment_status"],"raw_root_bound_narrow_field_review")

    def test_derived_delta_not_double_application(self):
        x=self.call(self.request(sample("dynamics.damping","42","N*m*s/rad"),"additive_delta","dynamics.damping",DAMP))
        self.assertEqual(x["projection"]["nominal_value"],"40")
        self.assertEqual(x["projection"]["operand_value"],"2")
        self.assertEqual(x["projection"]["candidate_value"],"42")

    def test_factor_specific_coefficient(self):
        s=sample("dynamics.friction_factor","1.2","1")
        x=self.call(self.request(s,"multiplicative_factor","dynamics.viscous_friction",FRIC,unit="N*m*s/rad"))
        self.assertEqual(x["projection"]["candidate_value"],"0.18")
        self.assertEqual(x["projection"]["operand_unit"],"1")

    def test_explicit_description_damping(self):
        s=sample("dynamics.damping_factor","1.1","1")
        r=self.request(s,"multiplicative_factor","dynamics.damping","/joint_topology_map/axis/dynamics_ideal/damping_nms_rad_float",DESC,"N*m*s/rad")
        x=self.call(r)
        self.assertEqual(x["projection"]["candidate_value"],"0.11")
        self.assertEqual(x["projection"]["nominal_fragment_status"],"owner_fragment_checked")

    def test_actuator_model_parameter(self):
        s=sample("actuator.phase_resistance","0.13","ohm","motor-axis")
        r=self.request(s,"absolute_override","actuator.phase_resistance",
                      "/actuator_model_dynamics_map/drive-model/electrical_model/phase_resistance_ohm_float")
        self.assertEqual(self.call(r)["projection"]["nominal_value"],"0.125")

    def test_no_invented_zero_or_ratio(self):
        for s in (sample("joint.zero_offset","0.02","rad"),
                  sample("transmission.output_per_input","0.1","rad/rad"),
                  sample("transmission.direction","-1","1")):
            with self.subTest(family=s["family_id"]):
                self.assertIsNone(self.call(self.request(s))["projection"])

    def test_limits_not_policy(self):
        s=sample("joint.observed_range_upper","1","rad")
        self.denied(self.request(s,"absolute_override","joint.observed_range_upper","/joint_topology_map/axis/limits_ideal/position_upper_rad_float",DESC),"CORRECTION_FAMILY_OR_OPERATION")

    def test_wrong_nominal_field(self):
        s=sample("joint.backlash","0.002","rad")
        self.denied(self.request(s,"absolute_override","joint.backlash",DAMP),"NOMINAL_RULE_NOT_SUPPORTED")

    def test_catalog_effort_constant_not_peak_torque_limit(self):
        d=self.f.get("01_foundation/actuation_library.jsonc")
        d["component_catalog_map"]["drive-model"]["performance_limits"]={
            "torque_constant_kt_nm_a_float":0.095,"peak_torque_nm_float":48}
        self.f.put("01_foundation/actuation_library.jsonc",d);self.seal()
        s=sample("actuator.effort_constant","0.1","N*m/A","motor-axis")
        r=self.request(s,"absolute_override","actuator.effort_constant",
            "/component_catalog_map/drive-model/performance_limits/torque_constant_kt_nm_a_float",
            "01_foundation/actuation_library.jsonc")
        self.assertEqual(self.call(r)["projection"]["nominal_value"],"0.095")
        r["nominal"]["pointer"]="/component_catalog_map/drive-model/performance_limits/peak_torque_nm_float"
        self.denied(r,"NOMINAL_RULE_NOT_SUPPORTED")

    def test_factor_not_broadcast(self):
        s=sample("dynamics.friction_factor","1.2","1")
        self.denied(self.request(s,"multiplicative_factor","dynamics.damping",DAMP,unit="N*m*s/rad"),"CORRECTION_TARGET_OR_SAMPLE_KIND")

    def test_historical_claim_not_correction(self):
        s=sample("joint.backlash","0.002","rad");s["kind"]="historical_declaration"
        self.assertIsNone(self.call(self.request(s))["projection"])
        self.denied(self.request(s,"absolute_override","joint.backlash",BACK),"CORRECTION_TARGET_OR_SAMPLE_KIND")

    def test_exact_nominal_raw_hash(self):
        r=self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK)
        r["nominal"]["raw_sha256"]="sha256:"+"0"*64
        self.denied(r,"NOMINAL_RAW_HASH_MISMATCH")

    def test_no_map_key_alias(self):
        self.denied(self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",
                      BACK.replace("declared-row","drive-actuator")),"NOMINAL_POINTER_UNRESOLVED")

    def test_wrong_joint_relation(self):
        d=self.f.get(DYN);d["joint_dynamics_map"]["declared-row"]["target_joint_ref_str"]="other"
        self.f.put(DYN,d);self.seal()
        self.denied(self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK),"NOMINAL_DYNAMICS_TARGET_MISMATCH")

    def test_ambiguous_dynamics_target(self):
        d=self.f.get(DYN);d["joint_dynamics_map"]["other"]=cp(d["joint_dynamics_map"]["declared-row"])
        self.f.put(DYN,d);self.seal()
        self.denied(self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK),"AMBIGUOUS_DYNAMICS_TARGET")

    def test_no_angular_linear_alias(self):
        self.configure("PRISMATIC")
        s=sample("dynamics.damping_factor","1.1","1")
        self.denied(self.request(s,"multiplicative_factor","dynamics.damping",DAMP,unit="N*m*s/rad"),"NOMINAL_UNIT_OR_COORDINATE_KIND")

    def test_unknown_projection_uncertainty(self):
        u={"kind":"standard_uncertainty","value":"0.001","unit":"rad","method_ref":art("u")}
        s=sample("joint.backlash","0.002","rad",uncertainty=u)
        self.assertEqual(self.call(self.request(s,"absolute_override","joint.backlash",BACK))["projection"]["uncertainty"],{"kind":"unknown"})

    def test_exact_decimal_no_rounding(self):
        self.assertEqual(c.text(c.Decimal("0.1800000000000")),"0.18")
        with self.assertRaisesRegex(ValueError,"DECIMAL_INTERCHANGE_PRECISION"):c.text(c.Decimal("0.0000000000001"))
        with self.assertRaisesRegex(ValueError,"DECIMAL_INTERCHANGE_RANGE"):c.text(c.Decimal("1000000000000"))

    def test_unrepresentable_product(self):
        d=self.f.get(DYN);d["joint_dynamics_map"]["declared-row"]["friction_model"]["viscous_friction_nm_s_per_rad_float"]=0.000000000001
        self.f.put(DYN,d);self.seal()
        s=sample("dynamics.friction_factor","0.1","1")
        self.denied(self.request(s,"multiplicative_factor","dynamics.viscous_friction",FRIC,unit="N*m*s/rad"),"DECIMAL_INTERCHANGE_PRECISION")

    def test_unsealed_source_no_projection(self):
        r=self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK)
        d=self.f.get(DESC);d["joint_topology_map"]["unsealed"]={}
        self.f.put(DESC,d)
        x=self.call(r)
        self.assertEqual(x["status"],"source_unresolved")
        self.assertIsNone(x["projection"])

    def test_packet_pin_and_coordinate(self):
        r=self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK)
        r["joint_model_raw_sha256"]="sha256:"+"0"*64
        self.denied(r,"REVIEW_PACKET_PIN")
        r=self.request(sample("joint.backlash","0.003","rad"),"absolute_override","joint.backlash",BACK)
        r["nominal"]["coordinate_ref"]="foreign-axis"
        self.denied(r,"CORRECTION_COORDINATE_MISMATCH")

    def bridge(self,family="joint.backlash",value="0.003"):
        chain=sessions.Chain()
        chain.m["context"]=cp(self.q["context"])
        chain.prepare()
        ev=chain.add_evidence(b"fixture estimate evidence")
        section,field=c.LEGACY[family]
        parameter="/"+section+"/axis/"+field
        unit="rad" if family.startswith("joint.") else "1"
        ctx=self.q["context"]
        sc={"source":ctx["source"],"instance_scope":ctx["instance_scope"],"as_built_revision":ctx["as_built_revision"],
            "comparison_context":ctx["conditions_ref"],"component_ref":"axis","family_id":family,"parameter_ref":parameter}
        v={"family_id":family,"parameter_ref":parameter,"component_ref":"axis","scope":sc,
           "quantity":{"kind":"scalar","unit":unit,"frame_ref":self.q["joint_coordinate"]["frame_ref"],"value":value},
           "uncertainty":{"kind":"unknown"}}
        chain.add("begin_estimation",{})
        chain.est=chain.add("estimate",{"value":v,"algorithm_ref":art("fixture-algorithm"),"algorithm_version":"1",
            "environment_ref":None,"input_refs":[ev],"residual_report_ref":None})
        chain.corr=chain.add("correction_proposed",{"estimate_ref":chain.est,
            "operation":c.rules()[family]["legacy_session_operation"],"candidate_value":v["quantity"]})
        chain.validate();chain.finish()
        s=sample(family,value,unit);s["method_ref"]=art("fixture-algorithm")
        ep=chain.events[2]["payload"];s["evidence_refs"]=[{"ref":ep["source_ref"],"raw_sha256":ep["content_sha256"]}]
        if family=="joint.backlash":r=self.request(s,"absolute_override",family,BACK)
        elif family=="joint.zero_offset":r=self.request(s)
        else:r=self.request(s,"multiplicative_factor","dynamics.damping" if family.endswith("damping_factor") else "dynamics.viscous_friction",DAMP if family.endswith("damping_factor") else FRIC,unit="N*m*s/rad")
        manifest=raw(chain.m);events=[raw(x) for x in chain.events]
        r["legacy_session"]={"manifest_raw_sha256":c.sha(manifest),"event_raw_sha256":[c.sha(x) for x in events],
                            "estimate_event":chain.est,"correction_event":chain.corr}
        return r,{"manifest_raw":manifest,"event_raws":events},chain

    def test_actual_legacy_session_all_four_families(self):
        for family in c.LEGACY:
            with self.subTest(family=family):
                r,kw,_=self.bridge(family,"0.003" if family.startswith("joint.") else "1.1")
                x=self.call(r,**kw)
                self.assertEqual(x["legacy_session_status"],"exact_candidate_metadata_link")

    def test_legacy_operation_preserved(self):
        r,kw,_=self.bridge();r["operation"]="additive_delta"
        self.denied(r,"LEGACY_CORRECTION_OPERATION_NOT_PRESERVED",**kw)

    def test_legacy_value_mismatch(self):
        r,kw,_=self.bridge();self.q["samples"][0]["value"]="0.004";r["joint_model_raw_sha256"]=c.sha(raw(self.q))
        self.denied(r,"LEGACY_SESSION_VALUE_OR_OPERATION_MISMATCH",**kw)

    def test_legacy_evidence_mismatch(self):
        r,kw,_=self.bridge();self.q["samples"][0]["evidence_refs"]=[art("unrelated")];r["joint_model_raw_sha256"]=c.sha(raw(self.q))
        self.denied(r,"LEGACY_SESSION_EVIDENCE_MISMATCH",**kw)

    def test_legacy_held_evidence(self):
        r,kw,chain=self.bridge()
        hold=raw(sessions.availability(chain.events[2]["payload"]))
        self.denied(r,"SESSION_EVIDENCE_WITHHELD",availability=[hold],**kw)

    def test_legacy_context_mismatch(self):
        r,kw,_=self.bridge();self.q["context"]["conditions_ref"]=art("other");r["joint_model_raw_sha256"]=c.sha(raw(self.q))
        self.denied(r,"LEGACY_SESSION_CONTEXT_MISMATCH",**kw)

    def test_legacy_changed_bytes(self):
        r,kw,_=self.bridge();kw["event_raws"][0]+=b"\n"
        self.denied(r,"LEGACY_SESSION_BYTES_MISMATCH",**kw)

    def test_no_extra_or_positive_fields(self):
        r=self.request(sample("joint.zero_offset","0.01","rad"))
        r["safe_limit"]=True
        with self.assertRaises(ValidationError):self.call(r)
        del r["safe_limit"]
        x=self.call(r);x["authority"]["approval_accepted"]=True
        with self.assertRaises(ValidationError):R.v["joint-correction-review-result"].validate(x)

if __name__=="__main__":unittest.main()
