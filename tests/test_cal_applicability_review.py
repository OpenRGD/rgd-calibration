"""Actual pinned CAL/EVOL/Core-D owner exchange; synthetic evidence only."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from jsonschema import ValidationError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools/applicability"))
from review import Reviewer, sha, encode, evol_ref

CAL=Path(os.environ["EVOL_CAL_CHECKOUT"])
CORE=Path(os.environ["EVOL_CORE_CHECKOUT"])
EVOL=Path(os.environ["CAL_01D_EVOL"])
HISTORY=Path(os.environ["CAL_01D_HISTORY"])
BINARY=Path(os.environ["EVOL_CAL_BINARY"])
# Import the EVOL fixture before the Core loader inserts its own conformance path.
# Owner helper imports are exact; a same-named Core module cannot substitute.
sys.path.insert(0,str(EVOL/"contracts/evolution/v0.2.0"))
from calibration_impact_conformance import IndependentAssembliesFixture, SC
from conformance import seal, successor, report, operation, correction, slot
R=Reviewer(cal=CAL,evol=EVOL,core=CORE,history=HISTORY,binary=BINARY)

EXAMPLE=CAL/"target/debug/examples/contract_exchange"
EXCHANGE=json.loads(subprocess.check_output([str(EXAMPLE)],input=b"{}",timeout=30))
PROFILE=EXCHANGE["profile"]
RAW=encode(PROFILE)
JOINT="right_knee"
PARAM="kinematic_offsets_map.right_knee.zero_point_offset_rad_float"

def cp(x):return copy.deepcopy(x)
def artifact(ref,raw=None):
    return {"ref":ref,"raw_sha256":sha(raw if raw is not None else ref.encode())}

def ctx(record,slot_id="slot-a",hw=None):
    found=next((x for x in record["component_slots"] if x["slot_id"]==slot_id),None)
    return {"source_root":record["design_source_root"],"source_digest_profile":"OPENRGD_SOURCE_TREE_SHA256_V1",
            "as_built":evol_ref(record),"instance_scope":cp(record["instance_scope"]),
            "physical_enrollment_claim":cp(record["physical_enrollment_claim"]),"slot_id":slot_id,
            "component_instance_claim":None if found is None else cp(found["component_instance_claim"]),
            "hardware_claim":cp(PROFILE["hardware"][0] if hw is None else hw),
            "conditions_ref":artifact("fixture-conditions")}

def request(before,after=None,mutation=None,conformance=None,profile=PROFILE,raw=RAW):
    ev=profile["evidence"][0]
    return {"schema_version":"cal.applicability-review.v0.1-candidate",
            "profile":{"artifact":artifact("fixture-profile",raw),"profile_id":profile["profile_id"],
                       "local_seal_sha256":profile["integrity_sha256"],"legacy_model_sha256":profile["model_sha256"]},
            "selection":{"family_id":"joint.zero_offset","joint_ref":JOINT,"parameter_ref":PARAM,
                         "measurement_index":0,"correction_index":0},
            "calibrated_context":ctx(before),"review_context":ctx(after) if after is not None else None,
            "mutation_assertion":None if mutation is None else evol_ref(mutation),
            "conformance_profile":None if conformance is None else artifact("fixture-conformance",conformance),
            "evidence_scope":[{"evidence_id":ev["id"],"source_ref":ev["source_ref"],
                               "content_sha256":ev["content_sha256"],"digest_interpretation":"raw_bytes_sha256_review"}],
            "previous_review":None,"comparison_request":None,"reviewer_claim_ref":"synthetic-reviewer",
            "review_time_ref":None,"intent":"review_only","grants_authority":False}

def availability(state="AVAILABLE",rid="avail-1",evidence=None):
    e=PROFILE["evidence"][0] if evidence is None else evidence
    return {"schema_version":"openrgd_temporal_memory_v0.1-candidate","record_type":"EvidenceAvailability",
            "record_id":rid,"producer_ref":"fixture-vault","evidence_refs":[],"grants_authority":False,
            "evidence_ref":e["source_ref"],"content_sha256":e["content_sha256"],"reported_state":state,
            "reason_code":"SYNTHETIC_REVIEW","retention_policy_ref":"fixture-policy",
            "affected_storage_locations":["L1_VAULT"],"assessment_clock_domain_ref":"fixture-clock",
            "assessed_at_ms":1,"proof_ref":"fixture-proof","verification_state":"REPORTED_NOT_ATTESTED"}


class ApplicabilityTests(unittest.TestCase):
    def setUp(self):
        self.f=IndependentAssembliesFixture(self)
        desc=self.f.get(SC.DESCRIPTION)
        desc["meta_group"]={"model_id_str":"synthetic-applicability"}
        desc["joint_topology_map"][JOINT]=desc["joint_topology_map"].pop("a")
        desc["actuators_topology_map"]["motor-a"]["drives_joint_ref_str"]=JOINT
        desc["sensors_mounting_map"]={"camera_a":{"parent_frame_ref_str":"tip-a","device_type_enum":"RGBD_CAMERA",
                 "mount_pose_xyz_m_vec3_float":[0,0,0],"mount_pose_rpy_rad_vec3_float":[0,0,0]},
             "imu_b":{"parent_frame_ref_str":"tip-b","device_type_enum":"IMU_6DOF","mount_pose_rpy_rad_vec3_float":[0,0,0]}}
        self.f.put(SC.DESCRIPTION,desc)
        topology=self.f.get(SC.TOPOLOGY)
        topology["joint_actuator_mapping_map"]["mapping-a"]["target_joint_ref_str"]=JOINT
        self.f.put(SC.TOPOLOGY,topology)
        hal=self.f.get(SC.HAL)
        hal["sensor_drivers_map"]["camera-driver-a"]["logical_sensor_ref_str"]="camera_a"
        hal["sensor_drivers_map"]["camera-driver-b"]["logical_sensor_ref_str"]="imu_b"
        self.f.put(SC.HAL,hal)
        self.f.reseal()
        self.before=self.f.revision([self.f.part("a",joints=(JOINT,)),self.f.part("b")])
        self.before["instance_scope"]["instance_ref"]=PROFILE["physical_instance_id"]
        self.before=seal(self.before)
        self.same=request(self.before,self.before)
        self.passive=subprocess.check_output([str(BINARY),"inspect","--bundle",str(self.f.bundle)],timeout=30)

    def call(self,q=None,*,before=None,after="same",mutation=None,profile_raw=RAW,**kwargs):
        before=self.before if before is None else before
        if after=="same":after=before
        q=self.same if q is None else q
        raw=encode(q)
        out=R.review(raw,profile_raw,encode(before),after_raw=None if after is None else encode(after),
                     mutation_raw=None if mutation is None else encode(mutation),**kwargs)
        self.assertEqual(out["request_raw_sha256"],sha(raw))
        self.assertEqual(out["profile_raw_sha256"],sha(profile_raw))
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        return out

    def transition(self,which="a"):
        slots=cp(self.before["component_slots"])
        i=0 if which=="a" else 1
        new=self.f.part(which,"replacement-"+which,joints=(JOINT,) if i==0 else ("b",))
        old=slots[i]
        slots[i]=new
        after=successor(self.before,slots)
        event=report(self.before,[operation("REPLACE_COMPONENT",old,new)],after)
        return event,after

    def impact(self,event,after):
        q=request(self.before,after,event,self.f.policy)
        return self.call(q,after=after,mutation=event,bundle=self.f.bundle,
                         conformance_raw=self.f.policy,passive_raw=self.passive)

    def test_schemas(self):
        R.req.check_schema(R.req.schema)
        R.res.check_schema(R.res.schema)

    def test_actual_cal_seal_and_historical_state(self):
        out=self.call()
        self.assertEqual(out["local_profile_validation"],"actual_cal_verify_pass")
        self.assertEqual(out["historical_profile_state"],"validated")
        self.assertEqual(out["measurement_kind"],"observed")
        self.assertEqual(out["context_status"],"same_declared_context")
        self.assertEqual(out["evidence"][0]["local_byte_status"],"not_supplied")
        self.assertIn("LEGACY_MODEL_DIGEST_NOT_SOURCE_ROOT",out["reasons"])

    def test_schema_valid_tamper_rejected_by_real_cal(self):
        p=cp(PROFILE);p["measurements"][0]["value"]=9.0
        raw=encode(p);q=request(self.before,self.before,profile=p,raw=raw)
        with self.assertRaisesRegex(ValueError,"CAL_PROFILE_VERIFY_FAILED"):
            self.call(q,profile_raw=raw)

    def test_raw_digest_mismatch(self):
        with self.assertRaisesRegex(ValueError,"ARTIFACT_BYTES_MISMATCH"):
            self.call(profile_raw=RAW+b"\n")

    def test_legacy_digest_no_alias(self):
        q=cp(self.same);q["profile"]["legacy_model_sha256"]=self.before["design_source_root"]
        with self.assertRaisesRegex(ValueError,"PROFILE_CLAIM_MISMATCH"):self.call(q)

    def test_wrong_measurement_index(self):
        q=cp(self.same);q["selection"]["measurement_index"]=1
        with self.assertRaisesRegex(ValueError,"MEASUREMENT_INDEX"):self.call(q)

    def test_scope_and_unit_not_guessed(self):
        q=cp(self.same);q["selection"]["parameter_ref"]="kinematic_offsets_map.other.zero_point_offset_rad_float"
        with self.assertRaisesRegex(ValueError,"PARAMETER_MAPPING_MISMATCH"):self.call(q)

    def test_hardware_claim_mismatch(self):
        q=cp(self.same);q["calibrated_context"]["hardware_claim"]["hardware_uid"]="wrong"
        with self.assertRaisesRegex(ValueError,"HISTORICAL_HARDWARE_CLAIM_MISMATCH"):self.call(q)

    def test_as_built_digest_mismatch(self):
        q=cp(self.same);q["calibrated_context"]["as_built"]["record_digest"]="sha256:"+"0"*64
        with self.assertRaisesRegex(ValueError,"AS_BUILT_CONTEXT_MISMATCH"):self.call(q)

    def test_no_physical_clearance_for_scope_reuse(self):
        q=cp(self.same);q["intent"]="consider_scoped_reuse"
        out=self.call(q)
        self.assertEqual(out["recommendation"],"scope_reuse_review_required")
        self.assertIn("HARDWARE_OR_FIRMWARE_UNRESOLVED",out["reasons"])

    def test_same_root_replacement_direct(self):
        event,after=self.transition()
        out=self.impact(event,after)
        self.assertEqual(out["impact"]["status"],"candidate_impact_recomputed")
        self.assertEqual(out["impact"]["selected_target_status"],"DIRECT_REVIEW")
        self.assertEqual(out["conformance_profile_raw_sha256"],sha(self.f.policy))
        self.assertEqual(out["passive_report_raw_sha256"],sha(self.passive))
        self.assertEqual(out["cal_binary_sha256"],R.binary_sha256)
        self.assertEqual(out["recommendation"],"revalidation_review_required")

    def test_unreached_not_unaffected(self):
        event,after=self.transition("b")
        out=self.impact(event,after)
        self.assertEqual(out["impact"]["selected_target_status"],"DEPENDENCY_UNKNOWN")
        self.assertEqual(out["recommendation"],"revalidation_review_required")

    def test_no_successor_repair(self):
        part=self.before["component_slots"][0]
        event=report(self.before,[operation("REPAIR_COMPONENT",part,part)])
        out=self.impact(event,None)
        self.assertIsNone(out["review_context"])
        self.assertIn("NO_SUCCESSOR_NOT_UNAFFECTED",out["reasons"])
        self.assertEqual(out["impact"]["selected_target_status"],"DIRECT_REVIEW")

    def test_failed_or_unknown_report(self):
        part=self.before["component_slots"][0]
        for outcome,aggregate in (("REPORTED_FAILED","FAILED"),("UNKNOWN","UNKNOWN")):
            with self.subTest(outcome=outcome):
                event=report(self.before,[operation("REPAIR_COMPONENT",part,None,outcome=outcome)],outcome=aggregate)
                out=self.impact(event,None)
                self.assertEqual(out["recommendation"],"revalidation_review_required")
                self.assertIsNone(out["review_context"])

    def test_inventory_correction_not_physical_report(self):
        slots=cp(self.before["component_slots"])
        old=slots[0];new=cp(old);new["hardware_serial_claim"]="corrected-serial"
        slots[0]=new
        after=successor(self.before,slots,"correction-1",kind="INVENTORY_CORRECTION")
        event=correction(self.before,after,[{"slot_id":"slot-a","before":old,"after":new}],kind="CORRECTION")
        out=self.impact(event,after)
        self.assertEqual(out["impact"]["selected_target_status"],"APPLICABILITY_REVIEW")

    def test_changed_revision_without_report(self):
        _,after=self.transition()
        out=self.call(request(self.before,after),after=after)
        self.assertIn("CHANGED_AS_BUILT_WITHOUT_ASSERTION",out["reasons"])

    def test_missing_impact_inputs(self):
        event,after=self.transition()
        out=self.call(request(self.before,after,event),after=after,mutation=event)
        self.assertEqual(out["impact"]["status"],"unresolved")

    def test_cross_root_hold(self):
        _,after=self.transition()
        after["design_source_root"]="sha256:"+"9"*64
        seal(after)
        out=self.call(request(self.before,after),after=after)
        self.assertEqual(out["impact"]["status"],"cross_root_review_required")
        self.assertIn("CROSS_ROOT_NO_PROFILE_TRANSFER",out["reasons"])

    def test_cross_instance_is_not_transfer(self):
        after=cp(self.before);after["record_id"]="unrelated-body";after["instance_scope"]["instance_ref"]="other-instance";seal(after)
        out=self.call(request(self.before,after),after=after)
        self.assertIn("CROSS_INSTANCE_NO_PROFILE_TRANSFER",out["reasons"])
        self.assertEqual(out["recommendation"],"revalidation_review_required")

    def test_same_record_id_different_digest_rejected(self):
        after=cp(self.before);after["visual_manifest_sha256"]="sha256:"+"1"*64;seal(after)
        with self.assertRaisesRegex(ValueError,"AS_BUILT_RECORD_ID_CONFLICT"):
            self.call(request(self.before,after),after=after)

    def test_evidence_scope_exact(self):
        q=cp(self.same);q["evidence_scope"][0]["source_ref"]="different"
        with self.assertRaisesRegex(ValueError,"EVIDENCE_REF_MISMATCH"):self.call(q)
        with self.assertRaisesRegex(ValueError,"UNDECLARED_EVIDENCE_PACKET"):self.call(packets={"other":b"fake"})

    def test_legacy_unqualified_evidence(self):
        q=cp(self.same);q["evidence_scope"][0]["digest_interpretation"]="legacy_unqualified"
        out=self.call(q,packets={"synthetic_claim":b"fake"})
        self.assertEqual(out["evidence"][0]["local_byte_status"],"unqualified_digest")

    def test_exact_available_claim_not_attestation(self):
        out=self.call(availability=[encode(availability())])
        self.assertEqual(out["evidence"][0]["reported_states"],["AVAILABLE"])
        self.assertEqual(out["evidence"][0]["local_byte_status"],"not_supplied")

    def test_withheld_and_conflicting_reports(self):
        for state in ("WITHHELD","MISSING","REDACTED","ERASED"):
            with self.subTest(state=state):
                out=self.call(packets={"synthetic_claim":b"not-to-be-checked"},
                              availability=[encode(availability()),encode(availability(state,"avail-2"))])
                e=out["evidence"][0]
                self.assertEqual(e["local_byte_status"],"withheld_for_review")
                self.assertTrue(e["availability_conflict"])

    def test_actual_core_d_redaction_proof_required(self):
        a=availability("ERASED");a["proof_ref"]=None
        with self.assertRaisesRegex(ValueError,"REDACTION_PROOF_REFERENCE_REQUIRED"):
            self.call(availability=[encode(a)])

    def test_wrong_availability_artifact(self):
        a=availability();a["content_sha256"]="sha256:"+"b"*64
        with self.assertRaisesRegex(ValueError,"AVAILABILITY_REF_OR_ID_MISMATCH"):
            self.call(availability=[encode(a)])

    def test_raw_byte_mismatch(self):
        out=self.call(packets={"synthetic_claim":b"not the synthetic claimed digest"})
        self.assertEqual(out["evidence"][0]["local_byte_status"],"raw_bytes_mismatch")

    def test_evidence_helper_positive_raw_hash_only(self):
        # A separate synthetic byte fixture, NOT a sealed profile or actual observation.
        content=b"synthetic immutable artifact bytes"
        p=cp(PROFILE);p["evidence"][0]["content_sha256"]=sha(content)
        d=cp(self.same["evidence_scope"]);d[0]["content_sha256"]=sha(content)
        e=R.evidence_review(p,d,{"synthetic_claim"},{"synthetic_claim":content},())[0]
        self.assertEqual(e["local_byte_status"],"raw_bytes_match")

    def test_digest_alias_cannot_bypass_withheld_report(self):
        # Synthetic helper input only, not a sealed profile, not real evidence.
        content=b"synthetic bytes withheld under another reference"
        p=cp(PROFILE);first=p["evidence"][0];first["content_sha256"]=sha(content)
        other=cp(first);other.update(id="other-evidence",source_ref="fixture-alias")
        p["evidence"].append(other)
        d=[{"evidence_id":e["id"],"source_ref":e["source_ref"],"content_sha256":e["content_sha256"],
            "digest_interpretation":"raw_bytes_sha256_review"} for e in p["evidence"]]
        hold=encode(availability("WITHHELD",evidence=first))
        supplied={e["id"]:content for e in p["evidence"]}
        output=R.evidence_review(p,d,set(supplied),supplied,[hold])
        by_id={e["evidence_id"]:e for e in output}
        self.assertEqual(by_id["other-evidence"]["local_byte_status"],"withheld_for_review")
        self.assertEqual(by_id["other-evidence"]["reported_states"],[])
        self.assertEqual(by_id["other-evidence"]["related_hold_report_sha256"],[sha(hold)])
        self.assertEqual(by_id["synthetic_claim"]["local_byte_status"],"withheld_for_review")

    def test_previous_review_and_withdrawal(self):
        previous=encode(self.call())
        q=cp(self.same);q["previous_review"]=artifact("previous-review",previous);q["intent"]="withdrawal_review"
        out=self.call(q,previous_raw=previous)
        self.assertEqual(out["previous_review_raw_sha256"],sha(previous))
        self.assertEqual(out["recommendation"],"withdrawal_review_required")
        self.assertEqual(out["historical_profile_state"],"validated")
        self.assertFalse(out["authority"]["profile_changed"])

    def test_previous_review_wrong_scope(self):
        previous=self.call();previous["profile_raw_sha256"]="sha256:"+"0"*64
        raw=encode(previous);q=cp(self.same);q["previous_review"]=artifact("previous",raw)
        with self.assertRaisesRegex(ValueError,"PREDECESSOR_SCOPE_MISMATCH"):
            self.call(q,previous_raw=raw)

    def comparison(self,q,wrong=False):
        c=q["review_context"]
        s={"source":{"digest_profile":"OPENRGD_SOURCE_TREE_SHA256_V1","source_root":c["source_root"]},
           "instance_scope":c["instance_scope"],"as_built_revision":c["as_built"],
           "component_ref":JOINT,"family_id":"joint.zero_offset","parameter_ref":"/"+PARAM.replace(".","/"),
           "comparison_context":artifact("wrong") if wrong else c["conditions_ref"]}
        def side(role):
            return {"role":role,"artifact":artifact(role),"scope":cp(s),"evidence_state":"declared_comparable",
                    "origin":"effective_model" if role=="effective" else "physical_sensor",
                    "quantity":{"kind":"scalar","unit":"rad","frame_ref":JOINT,"value":"0.05"},
                    "uncertainty":{"kind":"unknown"},"observation_time_ref":artifact("time") if role=="observed" else None,
                    "evidence_refs":[artifact("evidence")] if role=="observed" else []}
        return encode({"schema_version":"cal.scoped-twin-comparison.v0.1-candidate","basis":"effective_to_observed",
                       "reference":side("effective"),"target":side("observed"),"difference_origin":"unspecified","policies":[]})

    def test_typed_comparison_recomputed_without_clearance(self):
        q=cp(self.same);raw=self.comparison(q);q["comparison_request"]=artifact("comparison",raw)
        out=self.call(q,comparison_raw=raw)
        self.assertEqual(out["comparison"]["status"],"recomputed_diagnostic")
        self.assertIn("COMPARISON_EFFECTIVE_PROJECTION_UNVERIFIED",out["reasons"])

    def test_typed_comparison_scope_mismatch(self):
        q=cp(self.same);raw=self.comparison(q,wrong=True);q["comparison_request"]=artifact("comparison",raw)
        self.assertEqual(self.call(q,comparison_raw=raw)["comparison"]["status"],"context_mismatch")

    def test_no_positive_authority(self):
        q=cp(self.same);q["grants_authority"]=True
        with self.assertRaises(ValidationError):self.call(q)
        out=self.call();out["authority"]["calibration_preserved"]=True
        with self.assertRaises(ValidationError):R.res.validate(out)


if __name__=="__main__":unittest.main()
