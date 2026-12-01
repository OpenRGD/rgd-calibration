"""Actual Core-C.2C trust and CAL session review, entirely synthetic keys/data."""
from __future__ import annotations

import base64
import copy
from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from jsonschema import ValidationError
from securesystemslib.dsse import Envelope
from securesystemslib.signer import CryptoSigner

ROOT=Path(__file__).resolve().parents[1]
CORE=Path(os.environ["CAL_01D3B_CORE"])
HISTORY=Path(os.environ["CAL_01D2_HISTORY"])
sys.path.insert(0,str(ROOT/"tools/approval"))
import review as a
R=a.ApprovalReviewer(core=CORE,history=HISTORY)
# The original exact Core trust fixture uses actual PERIPH projection code,
# independently declared principal mapping, and real ephemeral Ed25519 keys.
spec=importlib.util.spec_from_file_location("cal_test_owner_trust",
    CORE/"contracts/identity/provider-trust/v0.1.0/conformance.py")
owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
# Use original CAL-01D.2 session fixture helpers, not a second event engine.
import test_cal_session_review as sessions
B=a.module("cal_approval_actual_binding",ROOT/"tools/binding/review.py")
BR=B.BindingReviewer(identity=Path(os.environ["CAL_01D3A_IDENTITY"]),
    evol=Path(os.environ["CAL_01D3A_EVOL"]),history=HISTORY,ri=Path(os.environ["CAL_01D3A_RI"]))

H=lambda v:"sha256:"+v*64
cp=copy.deepcopy
raw=a.encode


def key(signer):
    return {"keyid":signer.public_key.keyid,"public_key_hex":signer.public_key.keyval["public"]}


def sign(record,signer,payload_type=a.PAYLOAD_TYPE):
    env=Envelope(raw(record),payload_type,{})
    env.sign(signer)
    return raw(env.to_dict())


class Fixture:
    def __init__(self,*,historical=False,independent=True,bind=False,workload=False):
        self.chain=sessions.Chain("historical_import" if historical else "guided")
        self.chain.estimate()
        self.chain.validate(independent=independent)
        self.chain.finish()
        self.manifest_raw=raw(self.chain.m)
        self.events=[raw(x) for x in self.chain.events]
        self.evidence=[self.chain.ref(i) for i,x in enumerate(self.chain.events) if x["event_type"]=="evidence"]
        self.binding_results={}
        links=[]
        if bind:
            for ref in self.evidence:
                q={"schema_version":"cal.session-evidence-binding.v0.1-candidate",
                   "session_raw_sha256":a.sha(self.manifest_raw),"event_raw_sha256":[a.sha(x) for x in self.events],
                   "evidence_event":ref,"operator_claim_ref":self.chain.m["operator_claim_ref"],
                   "operator_authority_ref":None,"as_built_artifact":None,"embodiment_association":None,
                   "ri":None,"historical_time_assertion":None,"import_anchor_evidence":None,"grants_authority":False}
                result=BR.review(raw(q),self.manifest_raw,self.events)
                self.binding_results[ref["event_id"]]=raw(result)
                links.append({"evidence_event":ref,"result_raw_sha256":a.sha(raw(result))})
        self.q={"schema_version":"cal.approval-review-request.v0.1-candidate","purpose":"calibration_review",
                "session_raw_sha256":a.sha(self.manifest_raw),"event_raw_sha256":[a.sha(x) for x in self.events],
                "candidate_event":self.chain.ref(-1),"estimate_event":self.chain.est,
                "review_policy_ref":sessions.art("fixture-review-policy"),"evidence_bindings":links,
                "grants_authority":False}
        self.owner=owner.Fixture(workload=workload)
        self.reviewer=CryptoSigner.generate_ed25519()
        self.other=CryptoSigner.generate_ed25519()
        self.scope=next(x["payload"]["value"]["scope"] for x in self.chain.events if x["event_type"]=="estimate")
        self.appointment={"schema_version":"cal.scoped-review-appointment.v0.1-candidate","record_id":"fixture:appointment",
                "request_raw_sha256":a.sha(raw(self.q)),"scope":cp(self.scope),"review_policy_ref":cp(self.q["review_policy_ref"]),
                "reviewer_key":key(self.reviewer),"allowed_decisions":["recommend_accept","reject","request_revalidation","recommend_withdrawal"],
                "issued_at_s":20,"expires_at_s":800,"state":"DECLARED","grants_authority":False}

    def inputs(self,*,decision="recommend_accept",decision_overrides=None,signer=None,payload_type=a.PAYLOAD_TYPE,
               successor=None,checkpoint_overrides=None,workload=False):
        q,ap=raw(self.q),raw(self.appointment)
        if not workload:
            self.owner.claim["target"]={"kind":"HUMAN_APPOINTMENT","appointment":a.exact_record(self.appointment,ap)}
        ts=self.owner.inputs(successor=successor,checkpoint_overrides=checkpoint_overrides)
        packets={k:ts[k] for k in a.TRUST_PACKETS}
        record={"schema_version":"cal.review-recommendation.v0.1-candidate","record_id":"fixture:cal-decision",
                "request_raw_sha256":a.sha(q),"appointment_ref":a.exact_record(self.appointment,ap),
                "principal_binding_raw_sha256":a.sha(packets["claim_raw"]),
                "binding_receipt_raw_sha256":a.sha(packets["receipt_raw"]),
                "binding_checkpoint_raw_sha256":a.sha(packets["checkpoint_raw"]),
                "review_policy_ref":self.q["review_policy_ref"],"decision":decision,"reason_code":"SYNTHETIC_REVIEW",
                "issued_at_s":95,"expires_at_s":120,"grants_authority":False}
        record.update(decision_overrides or {})
        dr=sign(record,signer or self.reviewer,payload_type)
        exp=a.ReviewExpectation(a.sha(q),a.sha(ap),self.q["review_policy_ref"]["raw_sha256"],
            self.appointment["reviewer_key"]["keyid"],self.appointment["reviewer_key"]["public_key_hex"],
            a.sha(dr),tuple(a.sha(packets[k]) for k in a.TRUST_PACKETS),ts["expectation"])
        return dict(request_raw=q,manifest_raw=self.manifest_raw,event_raws=self.events,
            appointment_raw=ap,decision_raw=dr,trust_packets=packets,projection=ts["projection"],
            expectation=exp,binding_results=self.binding_results)

    def resign_request(self):
        self.appointment["request_raw_sha256"]=a.sha(raw(self.q))


class Tests(unittest.TestCase):
    def checked(self,inputs):
        out=R.review(**inputs)
        self.assertEqual(out["request_raw_sha256"],a.sha(inputs["request_raw"]))
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["acceptance_status"],"HOLD_EXTERNAL_AUTHORITY")
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        self.assertEqual(out["decision_signature_status"],"VERIFIED_AGAINST_SUPPLIED_REVIEW_KEY")
        self.assertEqual(out["trust_review_status"],"SIGNED_BINDING_EVIDENCE_MATCH_ONLY")
        self.assertEqual(out["clock_status"],"SUPPLIED_BOUNDS_ONLY_NOT_QUALIFIED")
        return out

    def denied(self,inputs,code):
        with self.assertRaisesRegex(ValueError,code):R.review(**inputs)

    def test_real_signatures_and_owner_appointment_match_only(self):
        f=Fixture(bind=True)
        i=f.inputs()
        x=self.checked(i)
        self.assertEqual(x["binding_metadata_status"],"complete_declared_links")
        self.assertEqual(len(x["evidence_scope"]),2)
        self.assertEqual(x["supplied_utc_bounds_s"],{"lower":100,"upper":101})
        self.assertEqual(x["decision"],"recommend_accept")
        self.assertIn("SUPPLIED_BINDING_RESULTS_NOT_AUTHENTICATED_OR_RECOMPUTED",x["reasons"])
        self.assertEqual(self.checked(i),x)

    def test_missing_bindings_never_positive(self):
        out=self.checked(Fixture().inputs())
        self.assertEqual(out["binding_metadata_status"],"not_supplied")
        self.assertIn("EVIDENCE_BINDING_COVERAGE_INCOMPLETE",out["reasons"])

    def test_all_recommendations_inert(self):
        for d in ("reject","request_revalidation","recommend_withdrawal"):
            with self.subTest(d=d):
                self.assertEqual(self.checked(Fixture().inputs(decision=d))["decision"],d)

    def test_historical_scope_not_invented(self):
        out=self.checked(Fixture(historical=True,independent=False).inputs())
        self.assertIsNone(out["scope"])
        self.assertIn("HISTORICAL_CANONICAL_SCOPE_UNRESOLVED",out["reasons"])
        self.assertIn("INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_SELECTED_ESTIMATE",out["reasons"])

    def test_no_external_expectation(self):
        i=Fixture().inputs();i["expectation"]=None
        self.denied(i,"EXTERNAL_REVIEW_EXPECTATION_REQUIRED")

    def test_request_pin(self):
        i=Fixture().inputs();i["request_raw"]+=b"\n"
        self.denied(i,"REVIEW_REQUEST_PIN")

    def test_appointment_pin(self):
        i=Fixture().inputs();i["appointment_raw"]+=b"\n"
        self.denied(i,"REVIEW_ARTIFACT_PIN")

    def test_decision_envelope_pin(self):
        i=Fixture().inputs();i["decision_raw"]+=b"\n"
        self.denied(i,"REVIEW_ARTIFACT_PIN")

    def test_external_policy_pin(self):
        i=Fixture().inputs();i["expectation"]=replace(i["expectation"],review_policy_sha256=H("0"))
        self.denied(i,"REVIEW_POLICY_PIN")

    def test_external_key_not_presented_key(self):
        f=Fixture();i=f.inputs();i["expectation"]=replace(i["expectation"],reviewer_public_key_hex=key(f.other)["public_key_hex"])
        self.denied(i,"REVIEW_KEY_NOT_INDEPENDENTLY_SELECTED")

    def test_wrong_signer(self):
        f=Fixture();self.denied(f.inputs(signer=f.other),"DECISION_SIGNER")

    def test_tampered_signature_even_with_exact_new_pin(self):
        i=Fixture().inputs();d=json.loads(i["decision_raw"])
        sig=bytearray(base64.b64decode(d["signatures"][0]["sig"]));sig[0]^=1
        d["signatures"][0]["sig"]=base64.b64encode(sig).decode()
        i["decision_raw"]=raw(d)
        i["expectation"]=replace(i["expectation"],decision_envelope_sha256=a.sha(i["decision_raw"]))
        self.denied(i,"DECISION_SIGNATURE")

    def test_distinct_payload_type(self):
        f=Fixture();self.denied(f.inputs(payload_type=R.trust.PAYLOAD_TYPES["BindingReceipt"]),"DECISION_DSSE_TYPE")

    def test_signed_context_mismatch(self):
        for field in ("request_raw_sha256","principal_binding_raw_sha256","binding_receipt_raw_sha256","binding_checkpoint_raw_sha256"):
            with self.subTest(field=field):
                self.denied(Fixture().inputs(decision_overrides={field:H("0")}),"DECISION_EXACT_CONTEXT_MISMATCH")

    def test_decision_outside_appointment(self):
        f=Fixture();f.appointment["allowed_decisions"]=["reject"]
        self.denied(f.inputs(),"DECISION_OUTSIDE_APPOINTMENT")

    def test_wrong_scope_signed_appointment(self):
        f=Fixture();f.appointment["scope"]["component_ref"]="other"
        self.denied(f.inputs(),"APPOINTMENT_SCOPE_OR_STATE")

    def test_revoked_appointment(self):
        f=Fixture();f.appointment["state"]="REVOKED"
        self.denied(f.inputs(),"APPOINTMENT_SCOPE_OR_STATE")

    def test_actual_core_rejects_workload_as_reviewer(self):
        self.denied(Fixture(workload=True).inputs(workload=True),"EXACT_HUMAN_APPOINTMENT_REQUIRED")

    def test_root_cannot_be_review_key(self):
        f=Fixture();f.reviewer=f.owner.root;f.appointment["reviewer_key"]=key(f.reviewer)
        self.denied(f.inputs(),"REVIEW_KEY_ROLE_SEPARATION")

    def test_owner_binding_revoked(self):
        f=Fixture();f.owner.claim["state"]="REVOKED"
        self.denied(f.inputs(),"C2B_DECLARATION_MISMATCH")

    def test_owner_checkpoint_revoked_and_retained_denial(self):
        self.denied(Fixture().inputs(checkpoint_overrides={"state":"REVOKED"}),"CHECKPOINT_NOT_ACTIVE")
        self.denied(Fixture().inputs(checkpoint_overrides={"state":"REVOKED"},successor={"state":"ACTIVE"}),"CHECKPOINT_NOT_ACTIVE")

    def test_actual_core_checkpoint_rollback(self):
        i=Fixture().inputs(successor={})
        p=i["trust_packets"];p["checkpoint_raw"],p["retained_checkpoint_raw"]=p["retained_checkpoint_raw"],p["checkpoint_raw"]
        exp=i["expectation"];te=replace(exp.trust_expectation,current_checkpoint_sha256=a.sha(p["checkpoint_raw"]),
                                         retained_checkpoint_sha256=a.sha(p["retained_checkpoint_raw"]))
        i["expectation"]=replace(exp,trust_expectation=te,trust_packet_sha256=tuple(a.sha(p[k]) for k in a.TRUST_PACKETS))
        self.denied(i,"CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_checkpoint_exact_binding_of_decision(self):
        f=Fixture();out=self.checked(f.inputs(successor={}))
        self.assertNotEqual(out["binding_checkpoint_raw_sha256"],out["retained_checkpoint_raw_sha256"])

    def test_current_checkpoint_expiry_exclusive(self):
        i=Fixture().inputs();ex=i["expectation"]
        i["expectation"]=replace(ex,trust_expectation=replace(ex.trust_expectation,utc_lower_s=129,utc_upper_s=130))
        self.denied(i,"TIME_NOT_CURRENT")

    def test_decision_expired_or_future(self):
        self.denied(Fixture().inputs(decision_overrides={"expires_at_s":101}),"TIME_NOT_CURRENT")
        self.denied(Fixture().inputs(decision_overrides={"issued_at_s":102}),"TIME_NOT_CURRENT")

    def test_decision_cannot_outlive_appointment(self):
        f=Fixture();f.appointment["expires_at_s"]=110
        self.denied(f.inputs(),"TIME_NOT_NESTED")

    def test_clock_uncertainty_limit_from_actual_core(self):
        i=Fixture().inputs();ex=i["expectation"]
        i["expectation"]=replace(ex,trust_expectation=replace(ex.trust_expectation,utc_upper_s=106))
        self.denied(i,"EXTERNAL_EXPECTATION_REQUIRED")

    def test_other_principal_rejected_by_actual_core(self):
        i=Fixture().inputs();i["projection"]=replace(i["projection"],subject="other-subject")
        self.denied(i,"C2B_DECLARATION_MISMATCH")

    def test_exact_session_bytes(self):
        i=Fixture().inputs();i["event_raws"]=i["event_raws"][:-1]
        self.denied(i,"SESSION_CHAIN_BYTES_MISMATCH")

    def test_estimate_not_in_candidate(self):
        f=Fixture();f.q["estimate_event"]=f.chain.ref(2);f.resign_request()
        self.denied(f.inputs(),"ESTIMATE_NOT_IN_CANDIDATE")

    def test_unrelated_binding_rejected(self):
        f=Fixture(bind=True);f.q["evidence_bindings"][0]["evidence_event"]=f.chain.ref(1);f.resign_request()
        self.denied(f.inputs(),"EVIDENCE_BINDING_SCOPE_MISMATCH")

    def test_exact_binding_result_bytes(self):
        f=Fixture(bind=True);i=f.inputs();k=next(iter(i["binding_results"]))
        i["binding_results"][k]+=b"\n"
        self.denied(i,"EVIDENCE_BINDING_RAW_REF_MISMATCH")

    def test_binding_wrong_context_even_if_signed_link(self):
        f=Fixture(bind=True);link=f.q["evidence_bindings"][0];k=link["evidence_event"]["event_id"]
        v=a.decode(f.binding_results[k]);v["session_review_sha256"]=H("0")
        f.binding_results[k]=raw(v);link["result_raw_sha256"]=a.sha(raw(v));f.resign_request()
        self.denied(f.inputs(),"EVIDENCE_BINDING_CONTEXT_MISMATCH")

    def test_selected_evidence_hold_before_core_or_signatures(self):
        f=Fixture();i=f.inputs();p=f.chain.events[2]["payload"]
        i["availability"]=[raw(sessions.availability(p))]
        with patch.object(R.trust,"review",side_effect=AssertionError("held evidence must stop before trust review")):
            self.denied(i,"SUPPLIED_EVIDENCE_OR_DEPENDENCY_WITHHELD")

    def test_claimed_held_binding_result_blocks(self):
        f=Fixture(bind=True);link=f.q["evidence_bindings"][0]
        k=link["evidence_event"]["event_id"];v=a.decode(f.binding_results[k]);v["evidence"]["status"]="withheld_for_review"
        f.binding_results[k]=raw(v);link["result_raw_sha256"]=a.sha(raw(v));f.resign_request()
        self.denied(f.inputs(),"BINDING_REPORTED_HOLD")

    def test_no_positive_authority(self):
        f=Fixture();i=f.inputs(decision_overrides={"grants_authority":True})
        with self.assertRaises(ValidationError):R.review(**i)
        x=self.checked(Fixture().inputs());x["authority"]["approval_accepted"]=True
        with self.assertRaises(ValidationError):R.v["approval-review-result"].validate(x)

if __name__=="__main__":unittest.main()
