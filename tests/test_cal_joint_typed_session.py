"""Versioned session review using actual CAL 01E.1/E.2A and Core/EVOL/History."""
import copy
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

import test_cal_joint_correction as old
import typed_session as t

R=t.Reviewer(core=old.previous.CORE,evol=old.previous.EVOL,history=Path(os.environ["CAL_01D2_HISTORY"]))
raw=t.encode
cp=copy.deepcopy
art=old.art
H=lambda v:"sha256:"+v*64


class Chain(old.sessions.Chain):
    def __init__(self,m,fixture):
        super().__init__(m["mode"])
        self.m=m
        self.f=fixture
        self.estimates=[]
        self.validations=[]
        self.corrections=[]
        self.requests={}

    def add(self,kind,payload):
        super().add(kind,payload)
        self.events[-1]["schema_version"]="cal.joint-session-event.v0.2-candidate"
        return self.ref(-1)

    def estimate_value(self,value,inputs):
        e=self.add("estimate",{"value":value,"algorithm_ref":art("algorithm"),"algorithm_version":"1",
                   "environment_ref":None,"input_refs":inputs,"residual_report_ref":None})
        self.estimates.append(e)
        return e

    def propose(self,estimate,operation="record_only",target=None,pointer=None,unit=None,file=old.DYN):
        records={e["event_id"]:e for e in self.events}
        p=records[estimate["event_id"]]["payload"]
        derived=t.derive_model(self.f.model,p,records)
        v=p["value"]
        ref=None if pointer is None else {"file":"spec/"+file,"pointer":pointer,
            "raw_sha256":t.sha((self.f.old.f.spec/file).read_bytes()),"unit":unit or v["unit"],
            "coordinate_ref":v["coordinate_ref"]}
        req={"schema_version":"cal.joint-correction-review.v0.1-candidate",
             "joint_model_raw_sha256":t.sha(derived),"as_built_raw_sha256":self.m["as_built_raw_sha256"],
             "source_profile_raw_sha256":self.m["source_profile_raw_sha256"],"sample_index":0,
             "family_id":v["family_id"],"operation":operation,"target_family_id":target,"nominal":ref,
             "interpretation_method_ref":art("interpretation"),"legacy_session":None,"grants_authority":False}
        packet=raw(req)
        e=self.add("correction_proposed",{"estimate_ref":estimate,"operation":operation,
                                        "correction_request_ref":{"ref":"correction-request","raw_sha256":t.sha(packet)}})
        self.requests[e["event_id"]]=packet
        self.corrections.append(e)
        return e

    def validate_all(self,*,same_bytes=False,outcome="pass_claim"):
        self.add("begin_validation",{})
        v=self.add_evidence(b"fixture estimate evidence" if same_bytes else b"fixture holdout evidence",
                            "validation",ref="validation-evidence")
        for e in self.estimates:
            self.validations.append(self.add("validation",{"estimate_ref":e,"method":"independent_reference",
                "protocol_ref":art("protocol"),"reported_outcome":outcome,"evidence_refs":[v],"comparison_request":None}))

    def finish_all(self):
        self.add("record_candidate",{"estimate_refs":self.estimates,"validation_refs":self.validations,
                                     "correction_refs":self.corrections})


class Tests(unittest.TestCase):
    def setUp(self):
        self.old=old.Tests()
        self.old.setUp();self.addCleanup(self.old.doCleanups)
        self.configure()

    def configure(self,kind="REVOLUTE",drive="angular"):
        self.old.configure(kind,drive)
        self.model=cp(self.old.q)
        self.model["samples"]=[]
        self.model_raw=raw(self.model)
        self.body_raw=raw(self.old.rev)
        self.policy=self.old.f.policy

    def chain(self,mode="guided"):
        m=old.sessions.manifest(mode)
        m.update(schema_version="cal.joint-session-manifest.v0.2-candidate",context=cp(self.model["context"]),
            joint_model_raw_sha256=t.sha(self.model_raw),as_built_raw_sha256=t.sha(self.body_raw),
            source_profile_raw_sha256=t.sha(self.policy),unit_registry_raw_sha256=t.sha(R.units_raw))
        return Chain(m,self)

    def value(self,family="joint.backlash",value="0.003",unit="rad",coord="joint-axis",frame="joint-frame",uncertainty=None):
        return {"family_id":family,"value":value,"unit":unit,"coordinate_ref":coord,"frame_ref":frame,
                "uncertainty":{"kind":"unknown"} if uncertainty is None else uncertainty}

    def one(self,v=None,*,operation="record_only",target=None,pointer=None,unit=None,complete=True,mode="guided"):
        v=self.value() if v is None else v
        c=self.chain(mode);c.prepare();ev=c.add_evidence(b"fixture estimate evidence")
        obs=c.add("measurement",{"value":cp(v),"origin":c.events[-1]["payload"]["origin"],
                "method_ref":art("measurement-method"),"evidence_refs":[ev],"time_ref":None})
        c.add("begin_estimation",{})
        e=c.estimate_value(v,[obs]);c.propose(e,operation,target,pointer,unit)
        if complete:c.validate_all();c.finish_all()
        return c

    def call(self,c,**kwargs):
        options={"evidence_packets":c.packets,"correction_packets":c.requests}
        options.update(kwargs)
        before={p.relative_to(self.old.f.spec).as_posix():p.read_bytes() for p in self.old.f.spec.rglob("*") if p.is_file()}
        out=R.review(raw(c.m),[raw(e) for e in c.events],self.model_raw,self.body_raw,bundle=self.old.f.bundle,
                     source_profile_raw=self.policy,**options)
        after={p.relative_to(self.old.f.spec).as_posix():p.read_bytes() for p in self.old.f.spec.rglob("*") if p.is_file()}
        self.assertEqual(before,after)
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        self.assertEqual(out["session_raw_sha256"],t.sha(raw(c.m)))
        return out

    def denied(self,c,code,**kw):
        with self.assertRaisesRegex(ValueError,code):self.call(c,**kw)

    def test_exact_unit_registry_union_and_semantics(self):
        self.assertEqual(len(R.units),34)
        for symbol in ("rad/rad","m/m","1"):
            self.assertEqual(R.units[symbol]["si_exponents"],R.units["1"]["si_exponents"])
        self.assertEqual(len({R.units[s]["quantity_role"] for s in ("rad/rad","m/m","1")}),3)
        self.assertEqual(R.units["rad"]["si_exponents"],R.units["1"]["si_exponents"])
        self.assertEqual(R.units["rad"]["semantic_exponents"]["plane_angle"],1)
        self.assertEqual(R.units["count/rad"]["semantic_exponents"],{"plane_angle":-1,"native_count":1,"image_pixel":0})
        self.assertEqual(R.units["N*m*s/rad"]["si_exponents"],{"mass":1,"length":2,"time":-1,"current":0,"temperature":0})
        self.assertEqual(R.units["ohm"]["si_exponents"],{"mass":1,"length":2,"time":-3,"current":-2,"temperature":0})
        self.assertTrue(all(x["conversion"]=="none" for x in R.units.values()))

    def test_full_chain_exact_actual_projection(self):
        c=self.one(operation="absolute_override",target="joint.backlash",pointer=old.BACK)
        x=self.call(c)
        self.assertEqual(x["phase"],"candidate_recorded")
        self.assertEqual(x["source_status"],"exact_declared_root_and_joint")
        self.assertEqual(x["corrections"][0]["status"],"recomputed_candidate")
        p=x["corrections"][0]["candidate_review"]
        self.assertEqual(p["projection"]["candidate_value"],"0.003")
        self.assertEqual(p["projection"]["nominal_value"],"0.005")
        self.assertEqual(p["joint_model_raw_sha256"],x["estimates"][0]["derived_model_sha256"])
        self.assertEqual(x["corrections"][0]["correction_result_sha256"],t.sha(raw(p)))
        self.assertEqual(x,self.call(c))

    def test_compound_damping_projection(self):
        c=self.one(self.value("dynamics.damping","42","N*m*s/rad"),operation="additive_delta",
                   target="dynamics.damping",pointer=old.DAMP)
        p=self.call(c)["corrections"][0]["candidate_review"]["projection"]
        self.assertEqual((p["operand_value"],p["candidate_value"],p["candidate_unit"]),("2","42","N*m*s/rad"))

    def test_factor_specific_unit_target(self):
        c=self.one(self.value("dynamics.friction_factor","1.2","1"),operation="multiplicative_factor",
                   target="dynamics.viscous_friction",pointer=old.FRIC,unit="N*m*s/rad")
        self.assertEqual(self.call(c)["corrections"][0]["candidate_review"]["projection"]["candidate_value"],"0.18")

    def test_prismatic_rotary_drive_record_only(self):
        self.configure("PRISMATIC","angular")
        c=self.one(self.value("transmission.output_per_input","0.005","m/rad"))
        p=self.call(c)["corrections"][0]["candidate_review"]
        self.assertEqual(p["status"],"record_only")
        self.assertIsNone(p["projection"])

    def test_encoder_scope_and_native_count(self):
        c=self.one(self.value("encoder.zero_native","1234","count","motor-axis","motor-frame"))
        self.assertEqual(self.call(c)["estimates"][0]["unit"],"count")

    def test_all_27_families_in_one_session(self):
        c=self.chain();c.prepare();ev=c.add_evidence(b"fixture estimate evidence")
        c.add("begin_estimation",{})
        for k,f in t.joint.family_map().items():
            motor=f["domain"] in ("actuator","encoder")
            u=f["units"]["angular"] or "rad/rad"
            v=self.value(k,"1",u,"motor-axis" if motor else "joint-axis","motor-frame" if motor else "joint-frame")
            c.estimate_value(v,[ev])
        c.validate_all();c.finish_all()
        out=self.call(c)
        self.assertEqual(len(out["estimates"]),27)
        self.assertEqual({e["family_id"] for e in out["estimates"]},set(t.joint.family_map()))

    def test_exact_context_and_unit_registry_pin(self):
        c=self.chain();c.m["unit_registry_raw_sha256"]=H("0")
        self.denied(c,"JOINT_SESSION_INPUT_PIN")
        c=self.chain();c.m["context"]["conditions_ref"]=art("other-conditions")
        self.denied(c,"JOINT_SESSION_CONTEXT_MISMATCH")

    def test_no_model_samples_in_manifest_template(self):
        c=self.chain()
        self.model["samples"]=[old.sample("joint.backlash","0.003","rad")]
        self.model_raw=raw(self.model);c.m["joint_model_raw_sha256"]=t.sha(self.model_raw)
        self.denied(c,"JOINT_SESSION_TEMPLATE_NOT_EMPTY")

    def test_wrong_frame_and_wrong_encoder_coordinate(self):
        c=self.one(self.value(frame="motor-frame"))
        self.denied(c,"JOINT_SESSION_FRAME_MISMATCH")
        c=self.one(self.value("encoder.zero_native","5","count","joint-axis","joint-frame"))
        self.denied(c,"PARAMETER_COORDINATE_MISMATCH")

    def test_dimensionless_ratio_not_factor(self):
        c=self.one(self.value("transmission.output_per_input","1","1"))
        self.denied(c,"PARAMETER_UNIT_MISMATCH")

    def test_unknown_unit_not_admitted(self):
        c=self.one(self.value("dynamics.damping","1","Nms"))
        with self.assertRaises(ValidationError):self.call(c)

    def test_no_implicit_angle_or_linear_conversion(self):
        self.configure("PRISMATIC","angular")
        c=self.one(self.value("joint.zero_offset","1","rad"))
        self.denied(c,"PARAMETER_UNIT_MISMATCH")

    def test_uncertainty_unit_not_inferred(self):
        u={"kind":"standard_uncertainty","value":"0.001","unit":"N*m","method_ref":art("u")}
        c=self.one(self.value("dynamics.damping","1","N*m*s/rad",uncertainty=u))
        self.denied(c,"UNCERTAINTY_UNIT_OR_RANGE")

    def test_same_family_measurement_estimate_scope(self):
        c=self.chain();c.prepare();ev=c.add_evidence(b"fixture estimate evidence")
        obs=c.add("measurement",{"value":self.value("joint.backlash"),"origin":"human_measurement",
                  "method_ref":art("method"),"evidence_refs":[ev],"time_ref":None})
        c.add("begin_estimation",{})
        c.estimate_value(self.value("joint.hysteresis_width"),[obs])
        self.denied(c,"ESTIMATE_INPUT_SCOPE_MISMATCH")

    def test_duplicate_family_and_reversed_observed_pair(self):
        for families in (("joint.backlash","joint.backlash"),("joint.observed_range_lower","joint.observed_range_upper")):
            c=self.chain();c.prepare();ev=c.add_evidence(b"fixture estimate evidence")
            c.add("begin_estimation",{})
            c.estimate_value(self.value(families[0],"2"),[ev]);c.estimate_value(self.value(families[1],"1"),[ev])
            self.denied(c,"DUPLICATE_PARAMETER_FAMILY" if families[0]==families[1] else "OBSERVED_RANGE_ORDER")

    def test_not_terminal_no_projection_even_with_packet(self):
        c=self.one(complete=False,operation="absolute_override",target="joint.backlash",pointer=old.BACK)
        with patch.object(R.corrector,"review",side_effect=AssertionError("prefix may not project")):
            self.assertEqual(self.call(c)["corrections"][0]["status"],"not_terminal_candidate")
        c.add("cancel",{"reason":"cancelled"})
        self.assertEqual(self.call(c)["corrections"][0]["status"],"not_terminal_candidate")

    def test_missing_correction_packet_explicit(self):
        c=self.one()
        x=self.call(c,correction_packets={})
        self.assertEqual(x["corrections"][0]["status"],"not_supplied")
        self.assertIn("CORRECTION_REVIEW_INCOMPLETE",x["reasons"])

    def test_correction_packet_hash_and_target_binding(self):
        c=self.one();k=c.corrections[0]["event_id"]
        c.requests[k]+=b"\n"
        self.denied(c,"JOINT_SESSION_CORRECTION_PIN")

    def test_wrong_derived_sample_even_with_new_request_pin(self):
        c=self.one(complete=False);k=c.corrections[0]["event_id"]
        q=t.decode(c.requests[k]);q["joint_model_raw_sha256"]=H("0");c.requests[k]=raw(q)
        c.events[-1]["payload"]["correction_request_ref"]["raw_sha256"]=t.sha(c.requests[k])
        c.corrections[0]=c.ref(-1);c.validate_all();c.finish_all()
        self.denied(c,"JOINT_SESSION_CORRECTION_CONTEXT")

    def test_forbidden_record_only_family_operation(self):
        c=self.one(self.value("joint.zero_offset","0.02","rad"),operation="absolute_override",
                   target="joint.zero_offset",pointer=old.BACK)
        self.denied(c,"JOINT_SESSION_CORRECTION_OPERATION")

    def test_competing_corrections_no_double_projection(self):
        c=self.chain();c.prepare();ev=c.add_evidence(b"fixture estimate evidence")
        c.add("begin_estimation",{})
        a=c.estimate_value(self.value("dynamics.damping","42","N*m*s/rad"),[ev])
        b=c.estimate_value(self.value("dynamics.damping_factor","1.1","1"),[ev])
        c.propose(a,"absolute_override","dynamics.damping",old.DAMP)
        c.propose(b,"multiplicative_factor","dynamics.damping",old.DAMP,"N*m*s/rad")
        c.validate_all();c.finish_all()
        self.denied(c,"JOINT_SESSION_COMPETING_CORRECTIONS")

    def test_duplicate_correction_for_same_estimate(self):
        c=self.one(complete=False);c.propose(c.estimates[0])
        self.denied(c,"JOINT_SESSION_DUPLICATE_CORRECTION")

    def test_held_evidence_before_owner_or_correction_review(self):
        c=self.one();hold=raw(old.sessions.availability(c.events[2]["payload"]))
        with patch.object(R.joint,"review",side_effect=AssertionError("held source review")), \
             patch.object(R.corrector,"review",side_effect=AssertionError("held correction review")):
            x=self.call(c,availability=[hold])
        self.assertEqual(x["source_status"],"withheld_for_review")
        self.assertEqual(x["corrections"][0]["status"],"withheld_for_review")
        self.assertIsNone(x["corrections"][0]["candidate_review"])

    def test_validation_reuses_same_digest_rejected(self):
        c=self.one(complete=False);c.validate_all(same_bytes=True);c.finish_all()
        self.denied(c,"VALIDATION_REUSES_ESTIMATION_BYTES")

    def test_unqualified_evidence_not_new_session(self):
        c=self.chain();c.prepare();p=old.sessions.evidence(b"legacy");p["digest_interpretation"]="legacy_unqualified"
        c.add("evidence",p)
        self.denied(c,"JOINT_SESSION_EVIDENCE_DOMAIN_UNQUALIFIED")

    def test_synthetic_cannot_claim_physical_source(self):
        c=self.chain("synthetic");c.prepare();c.add_evidence(b"synthetic",origin="physical_sensor")
        self.denied(c,"SYNTHETIC_PHYSICAL_ORIGIN")

    def test_mixed_version_and_old_consumer_reject_new_session(self):
        c=self.chain();c.prepare()
        legacy=t.session.SessionReviewer(Path(os.environ["CAL_01D2_HISTORY"]))
        with self.assertRaises(ValidationError):legacy.review(raw(c.m),[raw(x) for x in c.events])
        c.events[0]["schema_version"]="cal.session-event.v0.1-candidate"
        with self.assertRaises(ValidationError):self.call(c)

    def test_legacy_reviewer_same_fixture_unchanged(self):
        c=old.sessions.Chain();c.estimate();c.validate();c.finish()
        self.assertEqual(c.output()["schema_version"],"cal.session-review.v0.1-candidate")

    def test_unresolved_source_no_projection(self):
        c=self.one(operation="absolute_override",target="joint.backlash",pointer=old.BACK)
        d=self.old.f.get(old.DESC);d["joint_topology_map"]["unsealed"]={}
        self.old.f.put(old.DESC,d)
        x=self.call(c)
        self.assertEqual(x["source_status"],"unresolved")
        self.assertEqual(x["corrections"][0]["status"],"source_unresolved")

    def test_comparison_and_authority_fields_not_admitted(self):
        c=self.one(complete=False);c.validate_all()
        c.events[-1]["payload"]["comparison_request"]=art("unsupported-comparison")
        with self.assertRaises(ValidationError):self.call(c)
        c=self.one();x=self.call(c);x["authority"]["approval_accepted"]=True
        with self.assertRaises(ValidationError):R.v["result"].validate(x)

if __name__=="__main__":unittest.main()
