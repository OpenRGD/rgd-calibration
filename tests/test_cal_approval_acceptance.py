"""Actual B.1 and Core-C.2D.1 owner exchange; synthetic trust inputs only."""
from dataclasses import replace
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

import test_cal_approval_review as original
import acceptance as a

CORE=Path(os.environ["CAL_01D3B_CORE"])
HISTORY=Path(os.environ["CAL_01D2_HISTORY"])
HIERARCHY=Path(os.environ["CAL_01D3B2_CORE"])
R=a.AcceptanceReviewer(core=CORE,hierarchy_core=HIERARCHY,history=HISTORY)
spec=importlib.util.spec_from_file_location("cal_test_hierarchy_owner",
    HIERARCHY/"contracts/identity/trust-hierarchy/v0.1.0/conformance.py")
owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
raw=a.encode
H=lambda v:"sha256:"+v*64


def inputs(f=None, h=None, *, has_h=True, decision="recommend_accept", original_options=None,
           hierarchy_options=None):
    f=original.Fixture(bind=True) if f is None else f
    oi=f.inputs(decision=decision,**(original_options or {}))
    prior=R.original.review(**oi)
    od=a.sha(raw(prior))
    if not has_h:
        return {"original_inputs":oi,"expectation":a.AcceptanceExpectation(od,None,None)}
    h=owner.Fixture() if h is None else h
    h.claim=a.decode(oi["trust_packets"]["claim_raw"])
    hi=h.inputs(**(hierarchy_options or {}))
    packets={k:hi[k] for k in a.HIERARCHY_PACKETS}
    exp=a.AcceptanceExpectation(od,tuple(a.sha(packets[k]) for k in a.HIERARCHY_PACKETS),hi["expectation"])
    return {"original_inputs":oi,"expectation":exp,"hierarchy_packets":packets,
            "hierarchy_projection":hi["projection"]}


def repin_h(i):
    p=i["hierarchy_packets"]
    i["expectation"]=replace(i["expectation"],hierarchy_packet_sha256=tuple(a.sha(p[k]) for k in a.HIERARCHY_PACKETS))


class Tests(unittest.TestCase):
    def checked(self,i):
        out=R.review(**i)
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertTrue(all(v=="HOLD" for v in out["gates"].values()))
        self.assertEqual(out["original_review_result_sha256"],i["expectation"].original_result_sha256)
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        return out

    def denied(self,i,code):
        with self.assertRaisesRegex(ValueError,code):R.review(**i)

    def test_actual_two_of_three_hierarchy_and_original_review(self):
        i=inputs()
        x=self.checked(i)
        self.assertEqual(x["acceptance_status"],"HOLD_OWNER_PREREQUISITES")
        self.assertEqual(x["hierarchy"]["status"],"HIERARCHY_SIGNED_EVIDENCE_MATCH_ONLY")
        self.assertTrue(x["hierarchy"]["distinct_review_key_in_configured_hierarchy"])
        self.assertEqual(x["hierarchy"]["claim_raw_sha256"],x["principal_binding_raw_sha256"])
        self.assertEqual(x["hierarchy"]["recommendation_window_in_supplied_bounds"],"within_supplied_bounds")
        self.assertEqual(self.checked(i),x)

    def test_missing_hierarchy_no_c2c_fallback(self):
        x=self.checked(inputs(has_h=False))
        self.assertEqual(x["hierarchy"]["status"],"not_supplied")
        self.assertIn("HIERARCHY_EVIDENCE_NOT_SUPPLIED_NO_FALLBACK",x["reasons"])

    def test_negative_recommendations_not_acceptance(self):
        for kind in ("reject","request_revalidation","recommend_withdrawal"):
            with self.subTest(kind=kind):
                x=self.checked(inputs(decision=kind))
                self.assertEqual(x["acceptance_status"],"RECOMMENDATION_NOT_FOR_ACCEPTANCE")
                self.assertEqual(x["recommendation"],kind)

    def test_external_expectation_required(self):
        i=inputs();i["expectation"]=None
        self.denied(i,"INDEPENDENT_ACCEPTANCE_EXPECTATION_REQUIRED")

    def test_original_result_exact_recomputed_not_caller_flags(self):
        i=inputs();i["expectation"]=replace(i["expectation"],original_result_sha256=H("0"))
        self.denied(i,"ORIGINAL_REVIEW_RESULT_PIN")

    def test_original_signature_checked_again(self):
        i=inputs();i["original_inputs"]["decision_raw"]+=b"\n"
        self.denied(i,"REVIEW_ARTIFACT_PIN")

    def test_no_independent_hierarchy_pin(self):
        i=inputs();i["expectation"]=replace(i["expectation"],hierarchy_packet_sha256=None)
        self.denied(i,"INDEPENDENT_HIERARCHY_EXPECTATION_REQUIRED")

    def test_no_implicit_hierarchy_from_projection(self):
        i=inputs(has_h=False);i["hierarchy_projection"]=owner.Fixture().base.projection
        self.denied(i,"UNDECLARED_HIERARCHY_CONTEXT")

    def test_exact_hierarchy_packet_bytes(self):
        i=inputs();i["hierarchy_packets"]["receipt_raw"]+=b"\n"
        self.denied(i,"HIERARCHY_PACKET_PIN")

    def test_valid_different_claim_not_mapped_by_subject(self):
        i=inputs();h=owner.Fixture()
        h.claim=a.decode(i["original_inputs"]["trust_packets"]["claim_raw"])
        h.claim["proof_refs"]=["fixture:other-proof"]
        v=h.inputs();i["hierarchy_packets"]={k:v[k] for k in a.HIERARCHY_PACKETS}
        i["hierarchy_projection"]=v["projection"]
        i["expectation"]=replace(i["expectation"],hierarchy_expectation=v["expectation"])
        repin_h(i)
        self.denied(i,"HIERARCHY_PRINCIPAL_CLAIM_BYTES_MISMATCH")

    def test_actual_owner_quorum_required(self):
        h=owner.Fixture()
        self.denied(inputs(h=h,hierarchy_options={"h_signers":h.roots[:1]}),"SIGNATURE_QUORUM")

    def test_actual_owner_status_key_not_root(self):
        h=owner.Fixture()
        self.denied(inputs(h=h,hierarchy_options={"status_signer":h.roots[0]}),"UNEXPECTED_OR_DUPLICATE_SIGNER")

    def test_actual_owner_foreign_anchor_pin(self):
        i=inputs();e=i["expectation"]
        i["expectation"]=replace(e,hierarchy_expectation=replace(e.hierarchy_expectation,anchor_sha256=H("0")))
        self.denied(i,"ANCHOR_PIN")

    def test_actual_owner_competing_hierarchy_pin(self):
        i=inputs();e=i["expectation"]
        i["expectation"]=replace(e,hierarchy_expectation=replace(e.hierarchy_expectation,hierarchy_sha256=H("0")))
        self.denied(i,"HIERARCHY_PIN")

    def test_actual_owner_revoked_and_retained_denial(self):
        self.denied(inputs(hierarchy_options={"c_overrides":{"state":"REVOKED"}}),"CHECKPOINT_NOT_ACTIVE")
        self.denied(inputs(hierarchy_options={"c_overrides":{"state":"REVOKED"},"successor":{"state":"ACTIVE"}}),
                    "CHECKPOINT_NOT_ACTIVE")

    def test_actual_owner_direct_successor(self):
        x=self.checked(inputs(hierarchy_options={"successor":{}}))
        self.assertEqual(x["hierarchy"]["checkpoint_sequence"],2)
        self.assertNotEqual(x["hierarchy"]["checkpoint_raw_sha256"],x["hierarchy"]["retained_checkpoint_raw_sha256"])

    def test_actual_owner_rollback(self):
        i=inputs(hierarchy_options={"successor":{}});p=i["hierarchy_packets"]
        p["checkpoint_raw"],p["retained_checkpoint_raw"]=p["retained_checkpoint_raw"],p["checkpoint_raw"]
        e=i["expectation"];t=replace(e.hierarchy_expectation,current_checkpoint_sha256=a.sha(p["checkpoint_raw"]),
            retained_checkpoint_sha256=a.sha(p["retained_checkpoint_raw"]))
        i["expectation"]=replace(e,hierarchy_expectation=t);repin_h(i)
        self.denied(i,"CHECKPOINT_NOT_DIRECT_SUCCESSOR")

    def test_actual_owner_expired_checkpoint(self):
        i=inputs();e=i["expectation"]
        i["expectation"]=replace(e,hierarchy_expectation=replace(e.hierarchy_expectation,utc_lower_s=129,utc_upper_s=130))
        self.denied(i,"TIME_NOT_CURRENT")

    def test_hierarchy_does_not_renew_old_decision(self):
        i=inputs();e=i["expectation"]
        i["expectation"]=replace(e,hierarchy_expectation=replace(e.hierarchy_expectation,utc_lower_s=120,utc_upper_s=121))
        x=self.checked(i)
        self.assertEqual(x["original_supplied_utc_bounds_s"],{"lower":100,"upper":101})
        self.assertEqual(x["hierarchy"]["supplied_utc_bounds_s"],{"lower":120,"upper":121})
        self.assertEqual(x["hierarchy"]["recommendation_window_in_supplied_bounds"],"outside_supplied_bounds")
        self.assertIn("RECOMMENDATION_WINDOW_NOT_CURRENT_IN_SUPPLIED_BOUNDS",x["reasons"])

    def test_review_key_not_any_configured_root(self):
        f=original.Fixture();h=owner.Fixture()
        h.roots[2]=f.reviewer;h.a["root_keys"]=[owner.key(x) for x in h.roots]
        self.denied(inputs(f,h),"HIERARCHY_REVIEW_KEY_ROLE_SEPARATION")

    def test_review_key_not_status_or_issuer(self):
        for role in ("status","issuer"):
            with self.subTest(role=role):
                f=original.Fixture();h=owner.Fixture()
                setattr(h,role,f.reviewer);h.h[role+"_key"]=owner.key(f.reviewer)
                self.denied(inputs(f,h),"HIERARCHY_REVIEW_KEY_ROLE_SEPARATION")

    def test_independent_projection_not_same_label_in_different_issuer(self):
        i=inputs();p=i["hierarchy_projection"]
        i["hierarchy_projection"]=replace(p,issuer=p.issuer+"/foreign")
        self.denied(i,"C2B_DECLARATION_MISMATCH")

    def test_missing_evidence_and_unresolved_scope_remain_hold(self):
        x=self.checked(inputs(original.Fixture(historical=True,independent=False)))
        self.assertIsNone(x["scope"])
        self.assertIn("HISTORICAL_CANONICAL_SCOPE_UNRESOLVED",x["reasons"])
        self.assertIn("EVIDENCE_BINDING_COVERAGE_INCOMPLETE",x["reasons"])
        self.assertIn("INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_SELECTED_ESTIMATE",x["reasons"])

    def test_selected_evidence_hold_stops_before_new_hierarchy(self):
        f=original.Fixture();i=inputs(f)
        i["original_inputs"]["availability"]=[raw(original.sessions.availability(f.chain.events[2]["payload"]))]
        with patch.object(R.h,"review",side_effect=AssertionError("must not inspect held evidence")):
            self.denied(i,"SUPPLIED_EVIDENCE_OR_DEPENDENCY_WITHHELD")

    def test_actual_alias_hold_on_new_anchor_before_hierarchy_parse(self):
        f=original.Fixture()
        h=owner.Fixture()
        # Anchor bytes do not reference the CAL request/appointment; no
        # circular digest. Register an extra supplied evidence alias.
        anchor=h.inputs()["anchor_raw"]
        c=original.sessions.Chain()
        c.estimate()
        c.add("begin_validation",{})
        c.add_evidence(anchor,"validation",ref="held-anchor-alias")
        hold_payload=c.events[-1]["payload"]
        v=c.add_evidence(b"fixture holdout evidence","validation",ref="validation-evidence")
        c.validation=c.add("validation",{"estimate_ref":c.est,"method":"independent_reference",
            "protocol_ref":original.sessions.art("protocol"),"reported_outcome":"pass_claim",
            "evidence_refs":[v],"comparison_request":None})
        c.finish()
        f.chain=c
        f.manifest_raw=raw(c.m);f.events=[raw(x) for x in c.events]
        f.q.update(session_raw_sha256=a.sha(f.manifest_raw),event_raw_sha256=[a.sha(x) for x in f.events],
                   candidate_event=c.ref(-1),estimate_event=c.est,evidence_bindings=[])
        f.binding_results={};f.resign_request()
        i=inputs(f,h)
        self.assertEqual(a.sha(anchor),a.sha(i["hierarchy_packets"]["anchor_raw"]))
        i["original_inputs"]["availability"]=[raw(original.sessions.availability(hold_payload))]
        with patch.object(R.h,"review",side_effect=AssertionError("held anchor must not be inspected")), \
             patch.object(R.original,"review",side_effect=AssertionError("held dependency must stop before replay")):
            self.denied(i,"ACCEPTANCE_DEPENDENCY_WITHHELD")

    def test_no_positive_approval_or_gate_in_schema(self):
        x=self.checked(inputs());x["authority"]["approval_accepted"]=True
        with self.assertRaises(ValidationError):R.validator.validate(x)
        x=self.checked(inputs());x["gates"]["qualified_review_and_measurement_time"]="PASS"
        with self.assertRaises(ValidationError):R.validator.validate(x)


if __name__=="__main__":unittest.main()
