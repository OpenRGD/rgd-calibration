"""Synthetic exact-session and owner availability tests. No devices or real media."""
import copy
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools/sessions"))
import session as s

R=s.SessionReviewer(Path(os.environ["CAL_01D2_HISTORY"]))
H=lambda v:"sha256:"+v*64
def cp(x):return copy.deepcopy(x)
def art(ref,raw=None):return {"ref":ref,"raw_sha256":s.sha(ref.encode() if raw is None else raw)}

def manifest(mode="guided"):
    return {"schema_version":"cal.session-manifest.v0.1-candidate","session_id":"fixture-session",
            "mode":mode,"procedure_ref":art("fixture-procedure"),"procedure_version":"0.1",
            "operator_claim_ref":"fixture-operator","context":None if mode=="historical_import" else {
                "source":{"digest_profile":"OPENRGD_SOURCE_TREE_SHA256_V1","source_root":H("a")},
                "instance_scope":{"namespace_ref":"fixture","instance_ref":"robot-1"},
                "as_built_revision":{"record_id":"body-1","record_digest":H("b"),
                    "digest_profile":"EVOL_V02_PYTHON_SORTED_JSON_SHA256"},
                "conditions_ref":art("conditions")},"environment_ref":None,"started_time_ref":None,
            "grants_authority":False}

def value(m,number="0.05",family="joint.zero_offset"):
    context=m["context"]
    sc=None if context is None else {"source":cp(context["source"]),"instance_scope":cp(context["instance_scope"]),
        "as_built_revision":cp(context["as_built_revision"]),"comparison_context":cp(context["conditions_ref"]),
        "component_ref":"axis_1","family_id":family,
        "parameter_ref":"/kinematic_offsets_map/axis_1/zero_point_offset_rad_float"}
    return {"family_id":family,"component_ref":"axis_1","parameter_ref":"/kinematic_offsets_map/axis_1/zero_point_offset_rad_float",
            "scope":sc,"quantity":{"kind":"scalar","unit":"rad","frame_ref":"axis_1","value":number},
            "uncertainty":{"kind":"unknown"}}

def evidence(raw,purpose="estimation",origin="human_measurement",ref="fixture-evidence"):
    return {"source_ref":ref,"content_sha256":s.sha(raw),"digest_interpretation":"raw_bytes_sha256_review",
            "origin":origin,"purpose":purpose,"source_time_ref":None,"clock_domain_ref":None,"boot_ref":None}

def availability(payload,state="WITHHELD",rid="avail-1"):
    return {"schema_version":"openrgd_temporal_memory_v0.1-candidate","record_type":"EvidenceAvailability",
        "record_id":rid,"producer_ref":"fixture-vault","evidence_refs":[],"grants_authority":False,
        "evidence_ref":payload["source_ref"],"content_sha256":payload["content_sha256"],"reported_state":state,
        "reason_code":"SYNTHETIC_REVIEW","retention_policy_ref":"fixture-policy",
        "affected_storage_locations":["L1_VAULT"],"assessment_clock_domain_ref":"fixture-clock",
        "assessed_at_ms":1,"proof_ref":"fixture-proof","verification_state":"REPORTED_NOT_ATTESTED"}

class Chain:
    def __init__(self,mode="guided"):
        self.m=manifest(mode);self.events=[];self.packets={};self.comparisons={}
    def ref(self,i):
        e=self.events[i];return s.event_ref(e,s.encode(e))
    def add(self,kind,payload):
        i=len(self.events)+1
        e={"schema_version":"cal.session-event.v0.1-candidate","session_raw_sha256":s.sha(s.encode(self.m)),
           "event_id":"event-"+str(i),"sequence":i,"previous_event_raw_sha256":None if i==1 else s.sha(s.encode(self.events[-1])),
           "event_time_ref":None,"grants_authority":False,"event_type":kind,"payload":payload}
        self.events.append(e);return self.ref(-1)
    def prepare(self):
        self.add("inspect",{"inspection_ref":None,"notes_ref":None})
        self.add("prepare",{"procedure_ref":self.m["procedure_ref"],"preflight_ref":None})
    def add_evidence(self,raw,purpose="estimation",origin=None,ref="fixture-evidence"):
        p=evidence(raw,purpose,origin or ("simulation" if self.m["mode"]=="synthetic" else "human_measurement"),ref)
        r=self.add("evidence",p);self.packets[r["event_id"]]=raw;return r
    def estimate(self):
        self.prepare()
        self.a=self.add_evidence(b"fixture estimate evidence")
        obs=self.add("measurement",{"value":value(self.m),"origin":self.events[-1]["payload"]["origin"],
                                   "method_ref":art("measurement-method"),"evidence_refs":[self.a],"time_ref":None})
        self.add("begin_estimation",{})
        self.est=self.add("estimate",{"value":value(self.m),"algorithm_ref":art("algorithm"),"algorithm_version":"1",
             "environment_ref":None,"input_refs":[obs],"residual_report_ref":None})
    def validate(self,independent=True,fail=False,same_bytes=False,comparison=None):
        self.add("begin_validation",{})
        raw=b"fixture estimate evidence" if same_bytes else b"fixture holdout evidence"
        v=self.add_evidence(raw,"validation",ref="validation-evidence")
        self.validation=self.add("validation",{"estimate_ref":self.est,
            "method":"independent_reference" if independent else "computational_replay",
            "protocol_ref":art("protocol"),"reported_outcome":"fail_claim" if fail else "pass_claim",
            "evidence_refs":[v],"comparison_request":None if comparison is None else art("comparison",comparison)})
        if comparison is not None:self.comparisons[self.validation["event_id"]]=comparison
    def finish(self):
        self.add("record_candidate",{"estimate_refs":[self.est],"validation_refs":[self.validation],
                    "correction_refs":[self.corr] if hasattr(self,"corr") else []})
    def output(self,**kwargs):
        options={"evidence_packets":self.packets,"comparison_packets":self.comparisons}
        options.update(kwargs)
        out=R.review(s.encode(self.m),[s.encode(x) for x in self.events],**options)
        if any(out["authority"].values()):raise AssertionError("authority overclaim")
        return out

class SessionTests(unittest.TestCase):
    def test_full_guided_chain(self):
        c=Chain();c.estimate();c.validate();c.finish()
        out=c.output()
        self.assertEqual(out["phase"],"candidate_recorded")
        self.assertTrue(out["terminal"])
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        self.assertEqual(out["validation_reviews"][0]["independence"],"disjoint_declared_bytes_only")
        self.assertTrue(all(x["local_byte_status"]=="raw_bytes_match" for x in out["evidence"]))
        self.assertEqual(out,c.output())

    def test_incomplete_prefix(self):
        c=Chain();c.prepare()
        self.assertEqual(c.output()["phase"],"measuring")
        self.assertIn("INCOMPLETE_SESSION_PREFIX",c.output()["reasons"])

    def test_terminal_cancel_abort_fail(self):
        for kind,state in (("cancel","cancelled"),("abort","aborted"),("fail","failed")):
            with self.subTest(kind=kind):
                c=Chain();c.prepare();c.add(kind,{"reason":"fixture"})
                self.assertEqual(c.output()["phase"],state)
                c.add("begin_estimation",{})
                with self.assertRaisesRegex(ValueError,"EVENT_AFTER_TERMINAL"):c.output()

    def test_invalid_transition(self):
        c=Chain();c.add("begin_estimation",{})
        with self.assertRaisesRegex(ValueError,"ESTIMATION_INPUT_MISSING"):c.output()

    def test_chain_link_mutation(self):
        c=Chain();c.prepare();c.events[0]["payload"]["notes_ref"]=art("changed")
        with self.assertRaisesRegex(ValueError,"SESSION_CHAIN_MISMATCH"):c.output()

    def test_reordered_events(self):
        c=Chain();c.prepare();c.events.reverse()
        with self.assertRaisesRegex(ValueError,"SESSION_CHAIN_MISMATCH"):c.output()

    def test_duplicate_event_id(self):
        c=Chain();c.prepare();c.events[1]["event_id"]=c.events[0]["event_id"]
        with self.assertRaisesRegex(ValueError,"SESSION_CHAIN_MISMATCH"):c.output()

    def test_invalid_preparation(self):
        c=Chain();c.prepare();c.events[-1]["payload"]["procedure_ref"]=art("other")
        with self.assertRaisesRegex(ValueError,"INVALID_PREPARATION"):c.output()

    def test_unknown_scope_only_historical(self):
        c=Chain("historical_import");c.estimate();out=c.output()
        self.assertIn("HISTORICAL_CONTEXT_UNRESOLVED",out["reasons"])
        c=Chain();c.m["context"]=None
        with self.assertRaisesRegex(ValueError,"MISSING_SESSION_CONTEXT"):c.output()

    def test_actual_scope_exact(self):
        c=Chain();c.estimate()
        c.events[-1]["payload"]["value"]["scope"]["as_built_revision"]["record_id"]="other"
        with self.assertRaisesRegex(ValueError,"SESSION_CONTEXT_MISMATCH"):c.output()

    def test_wrong_legacy_path(self):
        c=Chain();c.estimate();v=c.events[-1]["payload"]["value"]
        v["parameter_ref"]=v["scope"]["parameter_ref"]="/kinematic_offsets_map/other/zero_point_offset_rad_float"
        with self.assertRaisesRegex(ValueError,"CANONICAL_PATH_MISMATCH"):c.output()

    def test_typed_quantity_mismatch(self):
        c=Chain();c.estimate();c.events[-1]["payload"]["value"]["quantity"]["unit"]="m"
        with self.assertRaisesRegex(ValueError,"UNSUPPORTED_FAMILY_OR_QUANTITY"):c.output()

    def test_bad_covariance(self):
        c=Chain();c.estimate();c.events[-1]["payload"]["value"]["uncertainty"]={
            "kind":"covariance","basis_ref":art("basis"),"axes":["x","y"],"axis_units":["rad","rad"],
            "values":["1","2","2","1"]}
        with self.assertRaisesRegex(ValueError,"covariance not PSD"):c.output()

    def test_future_or_wrong_input(self):
        c=Chain();c.estimate();c.events[-1]["payload"]["input_refs"][0]["raw_sha256"]=H("0")
        with self.assertRaisesRegex(ValueError,"PRIOR_EVENT_REF_MISMATCH"):c.output()

    def test_estimate_cross_parameter(self):
        c=Chain();c.estimate();v=c.events[-1]["payload"]["value"]
        v["component_ref"]=v["scope"]["component_ref"]="axis_2"
        v["parameter_ref"]=v["scope"]["parameter_ref"]="/kinematic_offsets_map/axis_2/zero_point_offset_rad_float"
        with self.assertRaisesRegex(ValueError,"ESTIMATE_INPUT_SCOPE_MISMATCH"):c.output()

    def test_no_synthetic_physical_claim(self):
        c=Chain("synthetic");c.prepare();c.add_evidence(b"fixture",origin="physical_sensor")
        with self.assertRaisesRegex(ValueError,"SYNTHETIC_PHYSICAL_ORIGIN"):c.output()

    def test_measurement_origin_mismatch(self):
        c=Chain();c.prepare();a=c.add_evidence(b"fixture",origin="simulation")
        c.add("measurement",{"value":value(c.m),"origin":"human_measurement","method_ref":art("method"),
                             "evidence_refs":[a],"time_ref":None})
        with self.assertRaisesRegex(ValueError,"MEASUREMENT_ORIGIN_MISMATCH"):c.output()

    def test_validation_not_independent_alias(self):
        c=Chain();c.estimate();c.validate(same_bytes=True)
        with self.assertRaisesRegex(ValueError,"VALIDATION_REUSES_ESTIMATION_BYTES"):c.output()

    def test_replay_is_not_independent(self):
        c=Chain();c.estimate();c.validate(independent=False,same_bytes=True);c.finish()
        self.assertIn("INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_ALL_ESTIMATES",c.output()["reasons"])

    def test_failed_validation_no_candidate(self):
        c=Chain();c.estimate();c.validate(fail=True);c.finish()
        with self.assertRaisesRegex(ValueError,"CANDIDATE_HAS_FAILED_VALIDATION"):c.output()

    def test_unvalidated_estimate_no_candidate(self):
        c=Chain();c.estimate();c.add("begin_validation",{})
        c.add("record_candidate",{"estimate_refs":[c.est],"validation_refs":[c.est],"correction_refs":[]})
        with self.assertRaisesRegex(ValueError,"CANDIDATE_VALIDATION_SCOPE_INCOMPLETE"):c.output()

    def test_correction_candidate_only(self):
        c=Chain();c.estimate();c.corr=c.add("correction_proposed",{"estimate_ref":c.est,"operation":"additive_delta",
                                                               "candidate_value":value(c.m)["quantity"]})
        c.validate();c.finish();self.assertFalse(c.output()["authority"]["profile_committed"])

    def test_wrong_correction_operation(self):
        c=Chain();c.estimate();c.add("correction_proposed",{"estimate_ref":c.est,"operation":"multiplicative_factor",
                                                          "candidate_value":value(c.m)["quantity"]})
        with self.assertRaisesRegex(ValueError,"UNSUPPORTED_CORRECTION_OPERATION"):c.output()

    def test_withheld_evidence_and_digest_alias(self):
        c=Chain();c.estimate();c.validate(independent=False,same_bytes=True);c.finish()
        hold=s.encode(availability(c.events[2]["payload"]))
        out=c.output(availability=[hold])
        self.assertTrue(all(e["local_byte_status"]=="withheld_for_review" for e in out["evidence"]))
        self.assertIn("EVIDENCE_WITHHELD_REVIEW_HOLD",out["reasons"])

    def test_hold_before_comparison_parser(self):
        c=Chain();c.estimate();c.validate(independent=False,comparison=b"not valid JSON");c.finish()
        hold=s.encode(availability(c.events[2]["payload"]))
        with patch.object(s.met,"compare",side_effect=AssertionError("must not inspect held comparison")):
            out=c.output(availability=[hold])
        self.assertEqual(out["validation_reviews"][0]["comparison_status"],"withheld_for_review")

    def test_actual_core_d_redaction_proof(self):
        c=Chain();c.estimate();a=availability(c.events[2]["payload"],"REDACTED");a["proof_ref"]=None
        with self.assertRaisesRegex(ValueError,"REDACTION_PROOF_REFERENCE_REQUIRED"):c.output(availability=[s.encode(a)])

    def test_no_authority_in_manifest_event_or_result(self):
        c=Chain();c.m["grants_authority"]=True
        with self.assertRaises(ValidationError):c.output()
        c=Chain();c.prepare();c.events[-1]["grants_authority"]=True
        with self.assertRaises(ValidationError):c.output()
        c=Chain();out=c.output();out["authority"]["profile_committed"]=True
        with self.assertRaises(ValidationError):R.v["session-review"].validate(out)

    def test_missing_bytes_explicit(self):
        c=Chain();c.estimate();c.validate();c.finish()
        out=c.output(evidence_packets={})
        self.assertIn("EVIDENCE_REVIEW_INCOMPLETE",out["reasons"])
        self.assertTrue(all(e["local_byte_status"]=="not_supplied" for e in out["evidence"]))

    def test_unqualified_independence_rejected(self):
        c=Chain();c.prepare()
        ev=evidence(b"fixture");ev["digest_interpretation"]="legacy_unqualified"
        a=c.add("evidence",ev)
        c.add("begin_estimation",{});c.est=c.add("estimate",{"value":value(c.m),"algorithm_ref":art("a"),
           "algorithm_version":"1","environment_ref":None,"input_refs":[a],"residual_report_ref":None})
        c.validate()
        with self.assertRaisesRegex(ValueError,"INDEPENDENT_REFERENCE_DIGEST_UNQUALIFIED"):c.output()


if __name__=="__main__":unittest.main()
