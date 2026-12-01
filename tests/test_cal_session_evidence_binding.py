"""Synthetic actual owner exchange: no device, credential, private media or live grant."""
import copy
from dataclasses import replace
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

ROOT=Path(__file__).resolve().parents[1]
RI=Path(os.environ["CAL_01D3A_RI"])
HISTORY=Path(os.environ["CAL_01D3A_HISTORY"])
IDENTITY=Path(os.environ["CAL_01D3A_IDENTITY"])
EVOL=Path(os.environ["CAL_01D3A_EVOL"])
sys.path.insert(0,str(ROOT/"tools/binding"))
import review as b
R=b.BindingReviewer(identity=IDENTITY,evol=EVOL,history=HISTORY,ri=RI)
# Actual A03/A04/A06 synthetic fixture; use its source-owned reader and report.
sys.path.insert(0,str(RI/"tests_temporal"))
import test_temporal_review as owner_fixture

H=lambda v:"sha256:"+v*64
cp=copy.deepcopy
raw=b.encode
def art(ref,data):return {"ref":ref,"raw_sha256":b.sha(data)}
def digest_ref(ref,digest):return {"ref":ref,"raw_sha256":digest}


def availability(ref,digest,state="WITHHELD",rid="avail-1"):
    return {"schema_version":"openrgd_temporal_memory_v0.1-candidate","record_type":"EvidenceAvailability",
        "record_id":rid,"producer_ref":"fixture-vault","evidence_refs":[],"grants_authority":False,
        "evidence_ref":ref,"content_sha256":digest,"reported_state":state,"reason_code":"SYNTHETIC_REVIEW",
        "retention_policy_ref":"fixture-policy","affected_storage_locations":["L1_VAULT"],
        "assessment_clock_domain_ref":"fixture-clock","assessed_at_ms":1,"proof_ref":"fixture-proof",
        "verification_state":"REPORTED_NOT_ATTESTED"}


def body(sensor):
    d={"schema_version":"openrgd.evolution.v0.2-candidate","record_type":"AsBuiltRevision",
       "record_id":"body-1","record_digest":H("0"),"digest_profile":"EVOL_V02_PYTHON_SORTED_JSON_SHA256",
       "instance_scope":{"namespace_ref":"fixture","instance_ref":"instance-1"},
       "physical_enrollment_claim":{"ref":"fixture:enrollment","sha256":H("e")},
       "actor_claim_ref":"fixture-operator","evidence_refs":[],"claimed_event_time":None,
       **{k:False for k in R.ev.AUTHORITY_FLAGS},
       "revision_number":0,"previous_revision":None,"cause_kind":"GENESIS","cause_assertion_id":None,
       "design_source_root":H("a"),"visual_manifest_sha256":None,"calibration_revision_claim":None,
       "calibration_review_required":True,"safety_review_required":True,
       "component_slots":[{"slot_id":"slot-imu","state":"PRESENT_REPORTED","component_model_ref":"imu-model",
           "component_instance_claim":{"namespace_ref":"fixture-components","instance_ref":"imu-1",
                                       "assurance":"LOCAL_PROVISIONAL"},
           "hardware_serial_claim":None,"physical_configuration_claim":None,"mount":None,
           "link_refs":[],"joint_refs":[],"sensor_refs":[sensor]}]}
    d["record_digest"]=R.ev.digest(d)
    R.ev.validate(d)
    return d


def association(rev):
    def common(kind,name):
        return {"schema_version":"openrgd_identity_v0.1-candidate","record_type":kind,
                "record_id":"fixture:"+name,"issuer_ref":"fixture:issuer","proof_refs":["fixture:proof"],
                "grants_authority":False}
    life=dict(common("LifeIdentity","life-record"),life_id="fixture:life",assurance="ATTESTED_CLAIM",
              state="ACTIVE",custody_ref="fixture:custody",creation="EXPLICIT_ENROLLMENT",predecessor_life_id=None)
    binding=dict(common("RobotLifeBinding","binding-record"),life_id=life["life_id"],robot_id="fixture:robot",
                 binding_id="fixture:binding",robot_enrollment_ref=rev["physical_enrollment_claim"]["ref"],
                 source_root=rev["design_source_root"],forge_id=None,artifact_id=None,state="DECLARED")
    c={"schema_version":"openrgd.identity-embodiment-association.v0.1-candidate",
       "record_type":"EmbodimentAssociationClaim","life_identity_record":R.assoc.exact_ref(life,raw(life)),
       "robot_life_binding_record":R.assoc.exact_ref(binding,raw(binding)),
       "as_built_revision":b.app.evol_ref(rev),"source_root":rev["design_source_root"],
       "physical_enrollment_claim":cp(rev["physical_enrollment_claim"]),
       **{k:False for k in ("grants_authority","physical_enrollment_verified","as_built_accepted",
                 "binding_verified","continuity_verified","activation_authorized","history_committed","physical_execution_authorized")}}
    return c,life,binding


def historical():
    return {"schema_version":"openrgd_temporal_memory_v0.1-candidate","record_type":"HistoricalTimeAssertion",
        "record_id":"historical-1","producer_ref":"fixture","evidence_refs":[],"grants_authority":False,
        "source_event_ref":"event-3","claimed_time_token":"2026-10-24T10:00:00Z",
        "source_clock_domain_ref":"fixture-unqualified-clock","timestamp_format":"ISO8601_SOURCE",
        "time_quality":"SOURCE_REPORTED","uncertainty_ms":None,
        "assertion_kind":"HISTORICAL_EVENT_TIME_CLAIM","measured_by_chronograf":False}


def import_anchor(ht):
    return {"schema_version":"openrgd_temporal_memory_v0.1-candidate","record_type":"ImportAnchorEvidence",
        "record_id":"import-1","producer_ref":"fixture","evidence_refs":[],"grants_authority":False,
        "historical_assertion_ref":ht["record_id"],"anchor_namespace_id":"fixture-anchor",
        "anchor_handle_uint64_dec":"18446744073709551615","time_atom_sha256_hex":"c"*64,
        "measured_clock_domain_ref":"fixture-import-clock","measured_at_ms":1,
        "anchor_purpose":"IMPORT_OR_RECEIPT_TIME","anchor_issuer_ref":"fixture-issuer",
        "anchor_record_proof_ref":"fixture-proof","verification_state":"UNVERIFIED_REFERENCE_ONLY"}


class Tests(unittest.TestCase):
    def setUp(self):
        f=owner_fixture.TemporalTests(methodName="test_original_receipt_preserved")
        f.setUp();self.addCleanup(f.doCleanups);self.f=f
        self.view=f.view()
        self.report=f.assess(self.view,publisher_clock=f.claim)
        self.assertEqual(self.report.status,"ASSESSED")
        self.temporal=self.report.assessment_json
        self.ref=b.decode(self.view.reference_json)
        self.rev=body(f.scope.sensor_id)
        self.body_raw=raw(self.rev)
        self.identity=association(self.rev)

    def inputs(self,*,domain="ri_payload_raw",access="default",temporal="default",
               assoc=False,context=True,origin="unknown",legacy=False,ht=None,anchor=None,
               boot_label=None,clock_label=None,
               extra_evidence=(),body_packet=True,with_ri=True,authority_ref=None):
        v=self.view if access=="default" else access
        tr=self.temporal if temporal=="default" else temporal
        ri={"reference":art("fixture-ri-ref",self.view.reference_json if v is None or v.reference_json is None else v.reference_json),
            "payload":digest_ref("fixture-ri-payload","sha256:"+self.ref["payload_sha256_hex"]),
            "observation_id":self.ref["observation_id"],"source_id":self.ref["source_id"],"modality":"imu",
            "frame_ref":self.ref["reference_frame_id"],"subject_claim":{"robot_label":self.f.scope.robot_id,
                "sensor_ref":self.f.scope.sensor_id,"slot_id":"slot-imu"},
            "temporal_assessment":None if tr is None else art("fixture-ri-temporal",tr),"evidence_domain":domain}
        chosen=ri["payload"] if domain=="ri_payload_raw" else ri["reference"]
        if not with_ri:chosen=art("historical-evidence",b"fixture-old-observation")
        m={"schema_version":"cal.session-manifest.v0.1-candidate","session_id":"fixture-session",
           "mode":"guided" if context else "historical_import","procedure_ref":art("procedure",b"procedure"),
           "procedure_version":"1","operator_claim_ref":"fixture-operator","context":None if not context else {
            "source":{"digest_profile":"OPENRGD_SOURCE_TREE_SHA256_V1","source_root":self.rev["design_source_root"]},
            "instance_scope":cp(self.rev["instance_scope"]),"as_built_revision":b.app.evol_ref(self.rev),
            "conditions_ref":art("conditions",b"conditions")},"environment_ref":None,"started_time_ref":None,
           "grants_authority":False}
        mh=b.sha(raw(m));events=[]
        def add(kind,payload):
            i=len(events)+1
            e={"schema_version":"cal.session-event.v0.1-candidate","session_raw_sha256":mh,"event_id":"event-"+str(i),
               "sequence":i,"previous_event_raw_sha256":None if not events else b.sha(events[-1]),
               "event_time_ref":None,"grants_authority":False,"event_type":kind,"payload":payload}
            events.append(raw(e))
        add("inspect",{"inspection_ref":None,"notes_ref":None})
        add("prepare",{"procedure_ref":m["procedure_ref"],"preflight_ref":None})
        ep={"source_ref":chosen["ref"],"content_sha256":chosen["raw_sha256"],
            "digest_interpretation":"legacy_unqualified" if legacy else "raw_bytes_sha256_review",
            "origin":origin,"purpose":"estimation","source_time_ref":None if ht is None else art("historical-time",raw(ht)),
            "clock_domain_ref":(clock_label or self.ref["time"]["clock_domain_id"]) if with_ri else None,
            "boot_ref":(boot_label or self.ref["time"]["boot_id"]) if with_ri else None}
        add("evidence",ep)
        for ref,digest in extra_evidence:
            p=cp(ep);p.update(source_ref=ref,content_sha256=digest,source_time_ref=None);add("evidence",p)
        ar,lr,br=[raw(x) for x in self.identity] if assoc else (None,None,None)
        q={"schema_version":"cal.session-evidence-binding.v0.1-candidate","session_raw_sha256":mh,
           "event_raw_sha256":[b.sha(x) for x in events],"evidence_event":{"event_id":"event-3","raw_sha256":b.sha(events[2])},
           "operator_claim_ref":m["operator_claim_ref"],"operator_authority_ref":authority_ref,
           "as_built_artifact":art("body",self.body_raw) if body_packet else None,
           "embodiment_association":None if not assoc else {"association":art("association",ar),"life":art("life",lr),"binding":art("binding",br)},
           "ri":ri if with_ri else None,"historical_time_assertion":None if ht is None else art("historical-time",raw(ht)),
           "import_anchor_evidence":None if anchor is None else art("import-anchor",raw(anchor)),"grants_authority":False}
        kw={"body_raw":self.body_raw if body_packet else None,"association_raw":ar,"life_raw":lr,"binding_raw":br,
            "access":v if with_ri else None,"ri_temporal_raw":tr if with_ri else None,
            "historical_time_raw":None if ht is None else raw(ht),"import_anchor_raw":None if anchor is None else raw(anchor)}
        return q,raw(m),events,kw,ep

    def call(self,packet=None,**changes):
        q,m,events,kw,_=self.inputs() if packet is None else packet
        kw.update(changes)
        out=R.review(raw(q),m,events,**kw)
        self.assertEqual(out["request_raw_sha256"],b.sha(raw(q)))
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        self.assertEqual(out["time"]["qualification_status"],"OWNER_QUALIFICATION_UNAVAILABLE")
        self.assertIsNone(out["time"]["source_measurement_time"])
        return out

    def test_owner_payload_and_original_receipt(self):
        out=self.call(self.inputs(assoc=True))
        self.assertEqual(out["historical_body"]["status"],"exact_declared_revision_match")
        self.assertEqual(out["identity"]["association_status"],"exact_references_match_unverified")
        self.assertEqual(out["evidence"]["status"],"exact_payload_match")
        self.assertEqual(out["evidence"]["origin_status"],"unknown")
        self.assertEqual(out["evidence"]["subject_status"],"declared_labels_match_unverified")
        self.assertEqual(out["time"]["receipt"]["received_monotonic_ns_dec"],"3900000000")
        self.assertEqual(out["time"]["receipt_age_state_claim"],"RECENT_RECEIPT")
        self.assertEqual(out["time"]["live_eligibility"],"NOT_ELIGIBLE_STORED_REVIEW")
        self.assertEqual(out["time"]["freshness"],"UNKNOWN")

    def test_robot_only_no_life_required(self):
        out=self.call()
        self.assertEqual(out["identity"]["association_status"],"not_supplied")
        self.assertEqual(out["evidence"]["status"],"exact_payload_match")

    def test_operator_reference_is_not_login(self):
        out=self.call(self.inputs(authority_ref=art("operator-authority",b"fixture claim")))
        self.assertEqual(out["identity"]["operator_status"],"authority_reference_unresolved")

    def test_metadata_only_no_subject_or_payload(self):
        v=self.f.view(payload=False)
        out=self.call(self.inputs(domain="ri_reference_raw",access=v,temporal=None))
        self.assertEqual(out["evidence"]["status"],"exact_reference_match")
        self.assertEqual(out["evidence"]["subject_status"],"metadata_subject_unresolved")
        self.assertIsNone(out["evidence"]["payload_raw_sha256"])
        self.assertIsNone(out["time"]["receipt"]["received_unix_estimate_ns_dec"])

    def test_payload_not_admitted(self):
        out=self.call(self.inputs(access=self.f.view(payload=False),temporal=None))
        self.assertEqual(out["evidence"]["status"],"payload_not_admitted")

    def test_denial_no_oracle(self):
        v=self.f.view(payload=False)
        v=replace(v,status="BLOCKED",availability="NOT_AUTHORIZED",reference_json=None,payload_bytes=None)
        out=self.call(self.inputs(access=v,temporal=None))
        self.assertEqual(out["evidence"]["status"],"not_supplied_or_not_admitted")
        self.assertIsNone(out["evidence"]["reference_raw_sha256"])

    def test_denied_bytes_rejected(self):
        v=replace(self.view,status="BLOCKED",availability="NOT_AUTHORIZED")
        with self.assertRaisesRegex(ValueError,"DENIED_VIEW_HAS_BYTES"):
            self.call(self.inputs(access=v,temporal=None))

    def test_same_root_different_body_not_substituted(self):
        p=self.inputs();d=cp(self.rev);d["record_id"]="other-body";d["record_digest"]=R.ev.digest(d)
        p[0]["as_built_artifact"]=art("body",raw(d));p[3]["body_raw"]=raw(d)
        with self.assertRaisesRegex(ValueError,"AS_BUILT_CONTEXT_MISMATCH"):self.call(p)

    def test_body_digest_mismatch(self):
        with self.assertRaisesRegex(ValueError,"PACKET_RAW_DIGEST_MISMATCH"):
            self.call(body_raw=self.body_raw+b"\n")

    def test_identity_reference_wrong_body(self):
        p=self.inputs(assoc=True);c=cp(self.identity[0]);c["as_built_revision"]["record_id"]="other"
        ar=raw(c);p[0]["embodiment_association"]["association"]=art("association",ar);p[3]["association_raw"]=ar
        with self.assertRaisesRegex(ValueError,"ASSOCIATION_BODY_MISMATCH"):self.call(p)

    def test_revoked_binding_rejected_by_core_c(self):
        p=self.inputs(assoc=True);c,l,br=cp(self.identity);br["state"]="REVOKED";br=raw(br)
        c["robot_life_binding_record"]["raw_sha256"]=b.sha(br);ar=raw(c)
        p[0]["embodiment_association"]["association"]=art("association",ar)
        p[0]["embodiment_association"]["binding"]=art("binding",br);p[3].update(association_raw=ar,binding_raw=br)
        with self.assertRaisesRegex(ValueError,"REVOKED_CLAIM"):self.call(p)

    def test_subject_label_not_guessed(self):
        p=self.inputs();p[0]["ri"]["subject_claim"]["robot_label"]="another-robot"
        with self.assertRaisesRegex(ValueError,"RI_SUBJECT_LABEL_MISMATCH"):self.call(p)

    def test_wrong_sensor_slot(self):
        p=self.inputs();p[0]["ri"]["subject_claim"]["slot_id"]="other"
        with self.assertRaisesRegex(ValueError,"RI_SENSOR_SLOT_MISMATCH"):self.call(p)

    def test_wrong_source(self):
        p=self.inputs();p[0]["ri"]["source_id"]="another-source"
        with self.assertRaisesRegex(ValueError,"RI_SOURCE_SCOPE_MISMATCH"):self.call(p)

    def test_origin_mismatch(self):
        with self.assertRaisesRegex(ValueError,"RI_ORIGIN_CLAIM_MISMATCH"):self.call(self.inputs(origin="simulation"))

    def test_unknown_origin_never_promoted_to_physical(self):
        with self.assertRaisesRegex(ValueError,"RI_ORIGIN_CLAIM_MISMATCH"):
            self.call(self.inputs(origin="physical_sensor"))

    def test_changed_boot_not_bound(self):
        with self.assertRaisesRegex(ValueError,"RI_BOOT_LABEL_MISMATCH"):
            self.call(self.inputs(boot_label="other-boot"))

    def test_foreign_clock_label_not_bound(self):
        with self.assertRaisesRegex(ValueError,"RI_CLOCK_LABEL_MISMATCH"):
            self.call(self.inputs(clock_label="other-clock"))

    def test_legacy_digest_no_reinterpretation(self):
        out=self.call(self.inputs(legacy=True))
        self.assertEqual(out["evidence"]["status"],"legacy_domain_unqualified")
        self.assertIsNone(out["time"]["receipt"])

    def test_selected_event_exact_bytes(self):
        p=self.inputs();p[0]["event_raw_sha256"][0]=H("0")
        with self.assertRaisesRegex(ValueError,"SESSION_CHAIN_BYTES_MISMATCH"):self.call(p)

    def test_wrong_selected_event(self):
        p=self.inputs();p[0]["evidence_event"]["event_id"]="event-2"
        with self.assertRaisesRegex(ValueError,"SELECTED_EVIDENCE_EVENT_MISMATCH"):self.call(p)

    def test_wrong_operator(self):
        p=self.inputs();p[0]["operator_claim_ref"]="someone-else"
        with self.assertRaisesRegex(ValueError,"OPERATOR_CLAIM_MISMATCH"):self.call(p)

    def test_temporal_receipt_not_replaced(self):
        t=b.decode(self.temporal);t["original_receipt"]["received_monotonic_ns"]+=1
        with self.assertRaisesRegex(ValueError,"RI_ORIGINAL_RECEIPT_MISMATCH"):
            self.call(self.inputs(temporal=raw(t)))

    def test_temporal_forged_age(self):
        t=b.decode(self.temporal);t["receipt_age_ns"]=1
        with self.assertRaisesRegex(ValueError,"RI_RECEIPT_AGE_CLAIM_MISMATCH"):
            self.call(self.inputs(temporal=raw(t)))

    def test_stale_age_stays_stored(self):
        self.f.clock.now=6_900_000_000
        r=self.f.new_review().assess(self.f.owner,self.view,publisher_clock=self.f.claim)
        out=self.call(self.inputs(temporal=r.assessment_json))
        self.assertEqual(out["time"]["receipt_age_state_claim"],"STALE_RECEIPT")
        self.assertEqual(out["time"]["freshness"],"UNKNOWN")

    def test_native_u64_not_binary64_or_signed63(self):
        self.assertEqual(b.native_u64(2**64-1),"18446744073709551615")
        self.assertEqual(b.native_u64(2**53+1),"9007199254740993")
        with self.assertRaisesRegex(ValueError,"OUTSIDE_NATIVE_U64_DOMAIN"):b.native_u64(2**64)
        t=b.decode(self.temporal);t["assessment_monotonic_ns"]=2**64
        with self.assertRaises(ValueError):self.call(self.inputs(temporal=raw(t)))

    def test_selected_evidence_hold_before_owner_parser(self):
        p=self.inputs()
        hold=raw(availability(p[4]["source_ref"],p[4]["content_sha256"]))
        with patch.object(R.ri_temporal,"_input",side_effect=AssertionError("held bytes not to be parsed")):
            out=self.call(p,availability=[hold])
        self.assertEqual(out["evidence"]["status"],"withheld_for_review")
        self.assertEqual(out["time"]["ri_temporal_status"],"withheld_for_review")
        self.assertIsNone(out["time"]["receipt"])

    def test_reference_alias_hold_suppresses_payload(self):
        p=self.inputs(extra_evidence=[("alias-ref",b.sha(self.view.reference_json))])
        hold=raw(availability("alias-ref",b.sha(self.view.reference_json),"REDACTED"))
        with patch.object(R.ri_temporal,"_input",side_effect=AssertionError("held ref")):
            out=self.call(p,availability=[hold])
        self.assertEqual(out["evidence"]["status"],"withheld_for_review")

    def test_held_identity_no_parse(self):
        p=self.inputs(assoc=True,extra_evidence=[("alias-body",b.sha(self.body_raw))])
        hold=raw(availability("alias-body",b.sha(self.body_raw)))
        with patch.object(R.assoc,"inspect",side_effect=AssertionError("held association")):
            out=self.call(p,availability=[hold])
        self.assertEqual(out["historical_body"]["status"],"withheld_for_review")
        self.assertEqual(out["identity"]["association_status"],"withheld_for_review")
        self.assertEqual(out["evidence"]["subject_status"],"body_scope_unresolved")

    def test_historical_time_and_import_anchor_not_qualified(self):
        ht=historical();a=import_anchor(ht)
        p=self.inputs(context=False,body_packet=False,with_ri=False,ht=ht,anchor=a)
        out=self.call(p)
        self.assertEqual(out["time"]["historical_assertion_status"],"unqualified_claim_linked")
        self.assertEqual(out["time"]["import_anchor_status"],"unverified_import_reference_only")
        self.assertIsNone(out["time"]["qualified_chronograf_anchor_ref"])

    def test_import_anchor_wrong_historical_claim(self):
        ht=historical();a=import_anchor(ht);a["historical_assertion_ref"]="other"
        with self.assertRaisesRegex(ValueError,"IMPORT_ANCHOR_LINK_MISMATCH"):
            self.call(self.inputs(context=False,body_packet=False,with_ri=False,ht=ht,anchor=a))

    def test_no_invented_historical_body(self):
        with self.assertRaisesRegex(ValueError,"HISTORICAL_CONTEXT_CANNOT_BE_INVENTED"):
            self.call(self.inputs(context=False,with_ri=False))

    def test_no_positive_authority(self):
        p=self.inputs();p[0]["grants_authority"]=True
        with self.assertRaises(ValidationError):self.call(p)
        out=self.call();out["authority"]["time_qualified"]=True
        with self.assertRaises(ValidationError):R.res.validate(out)

if __name__=="__main__":unittest.main()
