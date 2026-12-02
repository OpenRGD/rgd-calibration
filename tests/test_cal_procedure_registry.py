"""Procedure metadata registry and real CAL typed-session review; synthetic only."""
import copy
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

import test_cal_joint_typed_session as previous
import procedure_registry as p

R=p.Reviewer(core=previous.old.previous.CORE,evol=previous.old.previous.EVOL,
             history=Path(os.environ["CAL_01D2_HISTORY"]))
raw=p.encode
cp=copy.deepcopy
art=previous.art
H=lambda x:"sha256:"+x*64


class Tests(unittest.TestCase):
    def setUp(self):
        self.f=previous.Tests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def chain(self,pid,mode="guided"):
        m=self.f.chain(mode).m
        m["procedure_ref"]=R.registry.reference(pid)
        m["procedure_version"]=R.registry.procedures[pid]["version"]
        return previous.Chain(m,self.f),[]

    def bind(self,c,roles,pid):
        return {"schema_version":"cal.procedure-session-binding.v0.1-candidate",
                "procedure_id":pid,"registry_raw_sha256":R.registry.digest,
                "manifest_raw_sha256":p.sha(raw(c.m)),"event_raw_sha256":[p.sha(raw(e)) for e in c.events],
                "evidence_roles":roles,"grants_authority":False}

    def add_role(self,c,roles,role,content=None,purpose="estimation",origin=None):
        if origin is None:
            origin="derived" if role in ("observed_sample_spacing","response_hypothesis","replay_record") else (
                "simulation" if c.m["mode"]=="synthetic" else "human_measurement")
        r=c.add_evidence(content if content is not None else ("fixture-"+role).encode(),purpose,
                         origin=origin,ref="fixture-"+role)
        roles.append({"evidence_event":r,"role":role})
        return r

    def complete(self,pid,value=None,*,est_roles=None,method=None,validation=True,aliases=False,
                 mode="guided",propose=False):
        proc=R.registry.procedures[pid]
        c,roles=self.chain(pid,mode);c.prepare()
        selected=proc["required_estimation_roles"] if est_roles is None else est_roles
        ev=[self.add_role(c,roles,r,b"same-declared-bytes" if aliases else None) for r in selected]
        c.add("begin_estimation",{})
        if value is None:
            value=self.f.value("joint.observed_range_lower","-0.1","rad")
        e=c.estimate_value(value,ev)
        if propose:c.propose(e)
        if validation:
            c.add("begin_validation",{})
            method=method or proc["required_validation_method"]
            evidence=[]
            if method=="independent_reference":
                evidence=[self.add_role(c,roles,"independent_reference",b"fixture holdout",purpose="validation")]
            elif method=="computational_replay":
                evidence=[self.add_role(c,roles,"replay_record",b"fixture replay",purpose="validation")]
            c.validations.append(c.add("validation",{"estimate_ref":e,"method":method,
                "protocol_ref":art("protocol"),"reported_outcome":"pass_claim","evidence_refs":evidence,
                "comparison_request":None}))
            c.finish_all()
        return c,roles

    def call(self,c,roles,pid,binding=None,**kw):
        b=self.bind(c,roles,pid) if binding is None else binding
        before={x.relative_to(self.f.old.f.spec).as_posix():x.read_bytes()
                for x in self.f.old.f.spec.rglob("*") if x.is_file()}
        out=R.review(raw(b),raw(c.m),[raw(e) for e in c.events],self.f.model_raw,self.f.body_raw,
                     bundle=self.f.old.f.bundle,source_profile_raw=self.f.policy,**kw)
        after={x.relative_to(self.f.old.f.spec).as_posix():x.read_bytes()
               for x in self.f.old.f.spec.rglob("*") if x.is_file()}
        self.assertEqual(before,after)
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["physical_execution"],"HOLD")
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        self.assertEqual(out["binding_raw_sha256"],p.sha(raw(b)))
        return out

    def denied(self,c,roles,pid,code,**kw):
        with self.assertRaisesRegex(ValueError,code):self.call(c,roles,pid,**kw)

    def test_exact_registry_coverage_and_no_executable_procedures(self):
        r=R.registry
        self.assertEqual(len(r.procedures),12)
        self.assertEqual(len(r.roles),10)
        families=[k for x in r.procedures.values() for k in x["output_families"]]
        self.assertEqual(len(families),27)
        self.assertEqual(set(families),set(p.joint.family_map()))
        for proc in r.procedures.values():
            self.assertEqual(proc["physical_execution"],"HOLD")
            self.assertFalse(proc["grants_authority"])
            self.assertEqual(proc["recording_scope"],"offline_supplied_metadata_only")

    def test_registry_closed_no_command_or_execution_field(self):
        d=p.decode(R.registry.raw)
        d["procedures"][0]["command"]="fixture-command"
        with self.assertRaises(ValidationError):p.validator("guided-procedure-registry").validate(d)
        del d["procedures"][0]["command"];d["physical_execution"]="ALLOW"
        with self.assertRaises(ValidationError):p.validator("guided-procedure-registry").validate(d)

    def test_range_declared_coverage_not_operational_corridor(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"declared_role_coverage_only")
        self.assertFalse(x["authority"]["safe_limits_verified"])
        self.assertFalse(x["authority"]["actuation_enabled"])
        self.assertEqual(x,self.call(c,roles,pid))

    def test_encoder_sample_spacing_is_not_native_resolution(self):
        pid="CAL-PROC-ENCODER-01"
        value=self.f.value("encoder.counts_per_unit","10","count/rad","motor-axis","motor-frame")
        c,roles=self.complete(pid,value,est_roles=["observed_sample_spacing","method_context"])
        x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"incomplete_declared_coverage")
        self.assertEqual(x["estimates"][0]["missing_estimation_roles"],["native_encoder_observation"])
        self.assertFalse(x["authority"]["native_encoder_resolution_verified"])

    def test_encoder_native_role_with_independent_validation_still_hold(self):
        pid="CAL-PROC-ENCODER-01"
        value=self.f.value("encoder.zero_native","1234","count","motor-axis","motor-frame")
        c,roles=self.complete(pid,value)
        x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"declared_role_coverage_only")
        self.assertFalse(x["authority"]["native_encoder_resolution_verified"])

    def test_response_hypothesis_not_backlash_measurement(self):
        pid="CAL-PROC-HYSTERESIS-01"
        c,roles=self.complete(pid,self.f.value("joint.backlash","0.003","rad"),
                              est_roles=["response_hypothesis","method_context"])
        x=self.call(c,roles,pid)
        self.assertEqual(x["estimates"][0]["missing_estimation_roles"],["response_observation"])
        self.assertFalse(x["authority"]["metrology_certified"])

    def test_active_method_never_dispatches_or_projects(self):
        pid="CAL-PROC-FRICTION-01"
        c,roles=self.complete(pid,self.f.value("dynamics.damping","42","N*m*s/rad"),propose=True)
        with patch.object(R.typed.corrector,"review",side_effect=AssertionError("procedure must not compute a projection")):
            x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"declared_role_coverage_only")
        self.assertEqual(x["acquisition_class"],"active_method_not_defined")
        self.assertFalse(x["authority"]["procedure_execution_enabled"])

    def test_saved_rest_reference_only_schema_review(self):
        pid="CAL-PROC-SAVED-01"
        c,roles=self.complete(pid,self.f.value("joint.safe_rest_reference","3","rad"),propose=True)
        x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"declared_role_coverage_only")
        self.assertFalse(x["authority"]["safe_limits_verified"])

    def test_inventory_prefix_only(self):
        pid="CAL-PROC-INSPECT-01";c,roles=self.chain(pid)
        c.add("inspect",{"inspection_ref":None,"notes_ref":None})
        x=self.call(c,roles,pid)
        self.assertEqual(x["phase"],"inspected")
        self.assertEqual(x["coverage_status"],"inspection_or_prefix_only")
        c.add("cancel",{"reason":"fixture"})
        self.assertEqual(self.call(c,roles,pid)["phase"],"cancelled")

    def test_wrong_output_family_rejected_before_review(self):
        pid="CAL-PROC-RANGE-01"
        c,roles=self.complete(pid,self.f.value("joint.backlash","0.003","rad"))
        with patch.object(R.typed,"review",side_effect=AssertionError("wrong family")):
            self.denied(c,roles,pid,"PROCEDURE_FAMILY_OUT_OF_SCOPE")

    def test_wrong_registry_or_session_version(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid);b=self.bind(c,roles,pid)
        b["registry_raw_sha256"]=H("0")
        self.denied(c,roles,pid,"PROCEDURE_BINDING_PIN",binding=b)
        c.m["procedure_version"]="other-version"
        self.denied(c,roles,pid,"PROCEDURE_MANIFEST_MISMATCH")

    def test_wrong_procedure_cannot_relabel_manifest(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        self.denied(c,roles,"CAL-PROC-DATUM-01","PROCEDURE_MANIFEST_MISMATCH")

    def test_exact_event_ref_not_label_only(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        roles[0]["evidence_event"]["raw_sha256"]=H("0")
        self.denied(c,roles,pid,"PROCEDURE_EVIDENCE_ROLE_REF")

    def test_duplicate_role_assignment_rejected(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        roles.append(cp(roles[0]));roles[-1]["role"]="method_context"
        self.denied(c,roles,pid,"PROCEDURE_EVIDENCE_ROLE_REF")

    def test_role_purpose_and_origin_cannot_be_substituted(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        roles[0]["role"]="independent_reference"
        self.denied(c,roles,pid,"PROCEDURE_EVIDENCE_ROLE_MISMATCH")
        pid="CAL-PROC-ENCODER-01"
        c,roles=self.complete(pid,self.f.value("encoder.zero_native","5","count","motor-axis","motor-frame"),
                             est_roles=["observed_sample_spacing","method_context"])
        roles[0]["role"]="native_encoder_observation"
        self.denied(c,roles,pid,"PROCEDURE_EVIDENCE_ROLE_MISMATCH")

    def test_same_digest_alias_cannot_fill_distinct_required_roles(self):
        pid="CAL-PROC-TRANSMISSION-01"
        c,roles=self.complete(pid,self.f.value("transmission.output_per_input","0.1","rad/rad"),aliases=True)
        x=self.call(c,roles,pid)
        self.assertTrue(x["estimates"][0]["role_digest_conflict"])
        self.assertEqual(x["coverage_status"],"incomplete_declared_coverage")

    def test_replay_not_independent_validation(self):
        pid="CAL-PROC-RANGE-01"
        c,roles=self.complete(pid,method="computational_replay")
        x=self.call(c,roles,pid)
        self.assertFalse(x["estimates"][0]["validation_method_declared"])
        self.assertEqual(x["coverage_status"],"incomplete_declared_coverage")

    def test_unassigned_evidence_and_per_estimate_scope(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.chain(pid);c.prepare()
        a=self.add_role(c,roles,"joint_coordinate_observation")
        b=self.add_role(c,roles,"method_context")
        c.add("begin_estimation",{})
        c.estimate_value(self.f.value("joint.observed_range_lower","-1","rad"),[a,b])
        c.estimate_value(self.f.value("joint.observed_range_upper","1","rad"),[a])
        c.add("begin_validation",{})
        v=self.add_role(c,roles,"independent_reference",purpose="validation")
        for e in c.estimates:
            c.validations.append(c.add("validation",{"estimate_ref":e,"method":"independent_reference",
                "protocol_ref":art("protocol"),"reported_outcome":"pass_claim","evidence_refs":[v],"comparison_request":None}))
        c.finish_all()
        x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"incomplete_declared_coverage")
        self.assertEqual(x["estimates"][1]["missing_estimation_roles"],["method_context"])
        x=self.call(c,roles[:-1],pid)
        self.assertEqual(len(x["unassigned_evidence"]),1)

    def test_exact_context_delegated_to_typed_reviewer(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid,self.f.value("joint.observed_range_lower","1","rad",frame="other"))
        self.denied(c,roles,pid,"JOINT_SESSION_FRAME_MISMATCH")

    def test_held_evidence_never_reviews_source_or_correction(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid,propose=True)
        hold=raw(previous.old.sessions.availability(c.events[2]["payload"]))
        with patch.object(R.typed.joint,"review",side_effect=AssertionError("held source")):
            x=self.call(c,roles,pid,availability=[hold])
        self.assertEqual(x["coverage_status"],"withheld_for_review")
        self.assertEqual(x["source_status"],"withheld_for_review")

    def test_held_model_dependency_rejects_before_typed_review(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.chain(pid);c.prepare()
        self.add_role(c,roles,"method_context",content=self.f.model_raw)
        hold=raw(previous.old.sessions.availability(c.events[-1]["payload"]))
        with patch.object(R.typed,"review",side_effect=AssertionError("held dependency")):
            self.denied(c,roles,pid,"PROCEDURE_METADATA_WITHHELD",availability=[hold])

    def test_unresolved_source_no_complete_coverage(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        d=self.f.old.f.get(previous.old.DESC);d["joint_topology_map"]["unsealed"]={}
        self.f.old.f.put(previous.old.DESC,d)
        self.assertEqual(self.call(c,roles,pid)["coverage_status"],"source_unresolved")

    def test_synthetic_session_no_physical_promotion(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid,mode="synthetic")
        x=self.call(c,roles,pid)
        self.assertEqual(x["coverage_status"],"declared_role_coverage_only")
        self.assertFalse(x["authority"]["physical_identity_verified"])

    def test_prefix_does_not_report_completion(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid,validation=False)
        self.assertEqual(self.call(c,roles,pid)["coverage_status"],"inspection_or_prefix_only")

    def test_positive_authority_rejected(self):
        pid="CAL-PROC-RANGE-01";c,roles=self.complete(pid)
        b=self.bind(c,roles,pid);b["grants_authority"]=True
        with self.assertRaises(ValidationError):self.call(c,roles,pid,binding=b)
        x=self.call(c,roles,pid);x["authority"]["metrology_certified"]=True
        with self.assertRaises(ValidationError):R.res.validate(x)


if __name__=="__main__":unittest.main()
