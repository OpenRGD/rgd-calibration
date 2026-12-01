#!/usr/bin/env python3
"""CAL 01D.3B.1: verify signed review recommendations, never grant approval.

Trusted local independent expectations and owner code only. No issuance,
network access, token handling, accepted head or durable revocation state.
"""
from __future__ import annotations

from dataclasses import dataclass
import importlib
import importlib.util
import json
from pathlib import Path
import sys
from copy import deepcopy
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource
from securesystemslib.dsse import Envelope
from securesystemslib.signer import SSlibKey

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
CORE_PIN="9cab96eb02d846c963bfe1bf102dd58d60408e21"
HISTORY_PIN="e793d29ea51b95635ed052e55feb88a56853bf34"
PAYLOAD_TYPE="application/vnd.openrgd.cal.review-recommendation.v0.1-candidate+json"
AUTH=("grants_authority","operator_authenticated","reviewer_authenticated","appointment_verified",
      "current_authority_verified","physical_identity_verified","current_head_verified",
      "evidence_origin_verified","current_access_verified","time_qualified","metrology_certified",
      "applicability_verified","approval_accepted","profile_committed","history_committed","actuation_enabled")
LIMIT=262144
TOTAL=8*1024*1024
TRUST_PACKETS=("policy_raw","delegation_raw","receipt_raw","checkpoint_raw","retained_checkpoint_raw","claim_raw")


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


session=module("cal_approval_session",ROOT/"tools/sessions/session.py")
app=session.app
require,sha,encode,decode=app.require,app.sha,app.encode,app.decode


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def schema(path):
    def no_fetch(uri):raise NoSuchResource(ref=uri)
    base=read(session.met.REQUEST)
    reg=Registry(retrieve=no_fetch).with_resource(base["$id"],Resource.from_contents(base))
    s=read(path)
    Draft202012Validator.check_schema(s)
    return Draft202012Validator(s,registry=reg)


@dataclass(frozen=True)
class ReviewExpectation:
    """Independent, process-local fixture/owner inputs, not a wire credential.

    Caller must independently provision the exact request, appointment, key,
    policy and packet commitments and trust/current-state/time expectation.
    No trust from a request, presented key or portable RGD file.
    """
    request_sha256: str
    appointment_sha256: str
    review_policy_sha256: str
    reviewer_keyid: str
    reviewer_public_key_hex: str
    decision_envelope_sha256: str
    trust_packet_sha256: tuple
    trust_expectation: object


def exact_record(row,raw):
    return {"record_id":row["record_id"],"sha256":sha(raw)}


class ApprovalReviewer:
    def __init__(self,*,core,history):
        self.core=app.exact_checkout(core,CORE_PIN)
        self.history=app.exact_checkout(history,HISTORY_PIN)
        directory=self.core/"contracts/identity/provider-trust/v0.1.0"
        sys.path.insert(0,str(directory))
        self.trust=importlib.import_module("trust_review")
        require(Path(self.trust.__file__).resolve()==directory/"trust_review.py","CORE_TRUST_MODULE_COLLISION")
        require(Path(self.trust.binding.__file__).resolve()==self.core/"contracts/identity/principal-binding/v0.1.0/principal_binding.py",
                "CORE_BINDING_MODULE_COLLISION")
        self.sessions=session.SessionReviewer(self.history)
        self.v={n:schema(HERE/"schemas"/(n+".v0.1-candidate.schema.json")) for n in
                ("approval-review-request","scoped-review-appointment","review-recommendation","approval-review-result")}
        self.binding_result=schema(ROOT/"tools/binding/schemas/session-evidence-binding-result.v0.1-candidate.schema.json")

    def verify_decision(self,raw,key):
        # Reuse actual Core-C.2C strict JSON/base64 parser and the same
        # standard DSSE library; distinct domain-specific payload type.
        env=self.trust.parse(raw)
        require(type(env) is dict and set(env)=={"payloadType","payload","signatures"} and
                env["payloadType"]==PAYLOAD_TYPE,"DECISION_DSSE_TYPE")
        sig=env["signatures"]
        require(type(sig) is list and len(sig)==1 and type(sig[0]) is dict and
                set(sig[0])=={"keyid","sig"} and sig[0]["keyid"]==key["keyid"],"DECISION_SIGNER")
        payload=self.trust._base64(env["payload"],self.trust.MAX_PAYLOAD)
        self.trust._base64(sig[0]["sig"],64,exact=True)
        try:
            k=SSlibKey.from_dict(key["keyid"],{"keytype":"ed25519","scheme":"ed25519",
                                               "keyval":{"public":key["public_key_hex"]}})
            envelope=Envelope.from_dict(deepcopy(env))
            envelope.verify([k],1)
        except Exception:
            raise ValueError("DECISION_SIGNATURE") from None
        require(envelope.payload==payload,"DECISION_PAYLOAD")
        row=self.trust.parse(payload)
        self.v["review-recommendation"].validate(row)
        return row,payload

    def review(self,request_raw,manifest_raw,event_raws,*,appointment_raw,decision_raw,
               trust_packets,projection,expectation,binding_results=None,availability=()):
        binding_results={} if binding_results is None else binding_results
        require(type(expectation) is ReviewExpectation and
                type(expectation.trust_packet_sha256) is tuple and len(expectation.trust_packet_sha256)==len(TRUST_PACKETS)
                and all(self.trust.is_digest(x) for x in (*expectation.trust_packet_sha256,expectation.request_sha256,
                    expectation.appointment_sha256,expectation.review_policy_sha256,expectation.decision_envelope_sha256)),
                "EXTERNAL_REVIEW_EXPECTATION_REQUIRED")
        require(type(trust_packets) is dict and set(trust_packets)==set(TRUST_PACKETS)
                and type(event_raws) in (tuple,list) and len(event_raws)<=512
                and type(binding_results) is dict and len(binding_results)<=128
                and type(availability) in (tuple,list) and len(availability)<=128,"PACKET_LIMIT")
        inputs=[request_raw,manifest_raw,*event_raws,appointment_raw,decision_raw,
                *trust_packets.values(),*binding_results.values(),*availability]
        require(all(type(x) is bytes and 0<len(x)<=LIMIT for x in inputs) and
                sum(map(len,inputs))<=TOTAL,"TOTAL_PACKET_LIMIT")
        require(sha(request_raw)==expectation.request_sha256,"REVIEW_REQUEST_PIN")
        q=decode(request_raw);self.v["approval-review-request"].validate(q)
        require(q["review_policy_ref"]["raw_sha256"]==expectation.review_policy_sha256,"REVIEW_POLICY_PIN")
        require(sha(manifest_raw)==q["session_raw_sha256"] and [sha(x) for x in event_raws]==q["event_raw_sha256"],
                "SESSION_CHAIN_BYTES_MISMATCH")
        # Narrow first profile: completed candidate, already-admitted metadata,
        # no additional comparison packets, no raw evidence retrieval.
        sr=self.sessions.review(manifest_raw,event_raws,availability=availability)
        require(sr["phase"]=="candidate_recorded" and sr["candidate"]["event_ref"]==q["candidate_event"],
                "SESSION_CANDIDATE_REQUIRED")
        records={};refs={}
        for raw in event_raws:
            e=decode(raw);records[e["event_id"]]=e;refs[e["event_id"]]=session.event_ref(e,raw)

        def prior(ref,kind):
            k=ref["event_id"]
            require(k in records and refs[k]==ref and records[k]["event_type"]==kind,"EXACT_EVENT_REQUIRED")
            return records[k]["payload"]

        selected=q["estimate_event"]
        require(selected in sr["candidate"]["estimate_refs"],"ESTIMATE_NOT_IN_CANDIDATE")
        est=prior(selected,"estimate");scope=est["value"]["scope"]
        # Reconstruct the selected estimate's transitive evidence closure
        # from already validated session events, not caller selected evidence.
        leaves=set()
        for r in est["input_refs"]:
            k=r["event_id"]
            if records[k]["event_type"]=="measurement":
                leaves.update(x["event_id"] for x in prior(r,"measurement")["evidence_refs"])
            else:
                prior(r,"evidence");leaves.add(k)
        reviews=[]
        for r in sr["candidate"]["validation_refs"]:
            v=prior(r,"validation")
            if v["estimate_ref"]==selected:
                reviews.append(v)
                leaves.update(x["event_id"] for x in v["evidence_refs"])
        require(leaves and reviews,"SELECTED_EVIDENCE_OR_VALIDATION_MISSING")
        links={x["evidence_event"]["event_id"]:x for x in q["evidence_bindings"]}
        require(len(links)==len(q["evidence_bindings"]) and set(links)<=leaves and
                set(binding_results)==set(links),"EVIDENCE_BINDING_SCOPE_MISMATCH")
        # All supplied raw-domain holds are considered before reading trust,
        # decision or binding-result content. Metadata itself is already
        # admitted by caller; this is not a global privacy/access service.
        held={e["content_sha256"] for e in sr["evidence"] if
              e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]}
        targets={expectation.request_sha256,expectation.appointment_sha256,
                 expectation.decision_envelope_sha256,expectation.review_policy_sha256,
                 q["session_raw_sha256"],*q["event_raw_sha256"],*expectation.trust_packet_sha256,
                 *(x["result_raw_sha256"] for x in links.values()),
                 *(records[k]["payload"]["content_sha256"] for k in leaves)}
        require(not held&targets,"SUPPLIED_EVIDENCE_OR_DEPENDENCY_WITHHELD")
        for key,d in zip(TRUST_PACKETS,expectation.trust_packet_sha256):
            require(sha(trust_packets[key])==d,"TRUST_PACKET_COMMITMENT_MISMATCH")
        require(sha(appointment_raw)==expectation.appointment_sha256 and
                sha(decision_raw)==expectation.decision_envelope_sha256,"REVIEW_ARTIFACT_PIN")
        a=decode(appointment_raw);self.v["scoped-review-appointment"].validate(a)
        key={"keyid":expectation.reviewer_keyid,"public_key_hex":expectation.reviewer_public_key_hex}
        require(a["reviewer_key"]==key,"REVIEW_KEY_NOT_INDEPENDENTLY_SELECTED")
        require(a["request_raw_sha256"]==sha(request_raw) and a["scope"]==scope and
                a["review_policy_ref"]==q["review_policy_ref"] and a["state"]=="DECLARED",
                "APPOINTMENT_SCOPE_OR_STATE")
        # Actual Core-C.2C verifies the independently supplied trust lane and
        # C.2B principal projection; its output remains non-authoritative.
        t=self.trust.review(**trust_packets,projection=projection,expectation=expectation.trust_expectation)
        require(t["status"]=="SIGNED_BINDING_EVIDENCE_MATCH_ONLY" and all(t[k] is True for k in
                ("root_delegation_signature_verified","delegated_receipt_signature_verified",
                 "root_checkpoint_signatures_verified","matches_supplied_pins_and_time_bounds")) and
                all(t[k] is False for k in ("identity_verified","target_verified",
                    "current_authority_verified","grants_authority","actuation_enabled")),"CORE_TRUST_NOT_INERT")
        claim=self.trust.binding.claim_shape(trust_packets["claim_raw"])
        require(claim["principal"]["kind"]=="HUMAN" and claim["target"]["kind"]=="HUMAN_APPOINTMENT" and
                claim["target"]["appointment"]==exact_record(a,appointment_raw),"EXACT_HUMAN_APPOINTMENT_REQUIRED")
        p=self.trust.record(trust_packets["policy_raw"],"LocalTrustPolicy")
        delegation=self.trust.signed_record(trust_packets["delegation_raw"],"IssuerDelegation",p["root_key"])
        receipt=self.trust.signed_record(trust_packets["receipt_raw"],"BindingReceipt",delegation["delegate_key"])
        require(all(key["keyid"]!=k["keyid"] and key["public_key_hex"]!=k["public_key_hex"] for k in
                    (p["root_key"],delegation["delegate_key"])),"REVIEW_KEY_ROLE_SEPARATION")
        d,payload=self.verify_decision(decision_raw,key)
        require(d["request_raw_sha256"]==sha(request_raw) and d["appointment_ref"]==exact_record(a,appointment_raw)
                and d["principal_binding_raw_sha256"]==sha(trust_packets["claim_raw"])
                and d["binding_receipt_raw_sha256"]==sha(trust_packets["receipt_raw"])
                and d["binding_checkpoint_raw_sha256"]==sha(trust_packets["checkpoint_raw"])
                and d["review_policy_ref"]==q["review_policy_ref"],"DECISION_EXACT_CONTEXT_MISMATCH")
        require(d["decision"] in a["allowed_decisions"],"DECISION_OUTSIDE_APPOINTMENT")
        # Same bounded external UTC expectation as Core, never local time
        # inference or Chronograf qualification. No extension of receipt.
        aw=self.trust.interval(a,self.trust.MAX_DELEGATION_S)
        dw=self.trust.interval(d,self.trust.MAX_RECEIPT_S)
        rw=self.trust.interval(receipt,self.trust.MAX_RECEIPT_S)
        self.trust.nested(aw,dw);self.trust.nested(rw,dw)
        clock=expectation.trust_expectation
        for w in (aw,dw):
            self.trust.active_at(w,clock.utc_lower_s,clock.utc_upper_s)
        evidence_scope=[]
        reasons={"EXTERNAL_APPOINTMENT_AND_HOLDER_AUTHORITY_UNVERIFIED","CLOCK_BOUNDS_NOT_QUALIFIED",
                 "CURRENT_HEAD_AND_ACCESS_UNVERIFIED","METROLOGY_AND_TYPED_APPLICABILITY_UNVERIFIED",
                 "OPERATOR_REVIEWER_INDEPENDENCE_UNVERIFIED",
                 "NO_ACCEPTED_APPROVAL_OR_DURABLE_REVOCATION_STATE"}
        for k in sorted(leaves):
            link=links.get(k)
            if link is None:
                evidence_scope.append({"evidence_event":refs[k],"binding_result_raw_sha256":None,"status":"not_supplied"})
                continue
            raw=binding_results[k]
            require(link["evidence_event"]==refs[k] and sha(raw)==link["result_raw_sha256"],
                    "EVIDENCE_BINDING_RAW_REF_MISMATCH")
            b=decode(raw);self.binding_result.validate(b)
            require(b["session_raw_sha256"]==q["session_raw_sha256"] and
                    b["event_raw_sha256"]==q["event_raw_sha256"] and b["evidence_event"]==refs[k] and
                    b["session_review_sha256"]==sha(encode(sr)) and b["session_phase"]==sr["phase"],
                    "EVIDENCE_BINDING_CONTEXT_MISMATCH")
            require(b["review_status"]=="REVIEW_REQUIRED" and all(v is False for v in b["authority"].values()),
                    "BINDING_AUTHORITY_OVERCLAIM")
            require(b["evidence"]["status"]!="withheld_for_review" and
                    b["historical_body"]["status"]!="withheld_for_review" and
                    b["identity"]["association_status"]!="withheld_for_review" and
                    all(b["time"][x]!="withheld_for_review" for x in
                        ("ri_temporal_status","historical_assertion_status","import_anchor_status")),
                    "BINDING_REPORTED_HOLD")
            evidence_scope.append({"evidence_event":refs[k],"binding_result_raw_sha256":sha(raw),
                                   "status":"exact_metadata_link_unverified"})
        if len(links)!=len(leaves):reasons.add("EVIDENCE_BINDING_COVERAGE_INCOMPLETE")
        if links:reasons.add("SUPPLIED_BINDING_RESULTS_NOT_AUTHENTICATED_OR_RECOMPUTED")
        if scope is None:reasons.add("HISTORICAL_CANONICAL_SCOPE_UNRESOLVED")
        if not any(v["method"]=="independent_reference" and v["reported_outcome"]=="pass_claim" for v in reviews):
            reasons.add("INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_SELECTED_ESTIMATE")
        if any(v["reported_outcome"]!="pass_claim" for v in reviews):
            reasons.add("VALIDATION_REVIEW_INCOMPLETE")
        # A signed recommendation may be retained even with unresolved evidence;
        # it is never an authorization, accepted profile or positive clearance.
        out={"schema_version":"cal.approval-review-result.v0.1-candidate",
             "request_raw_sha256":sha(request_raw),"session_review_raw_sha256":sha(encode(sr)),
             "candidate_event":q["candidate_event"],"estimate_event":selected,"scope":scope,
             "review_policy_ref":q["review_policy_ref"],"appointment_raw_sha256":sha(appointment_raw),
             "principal_binding_raw_sha256":sha(trust_packets["claim_raw"]),
             "binding_receipt_raw_sha256":sha(trust_packets["receipt_raw"]),
             "binding_checkpoint_raw_sha256":sha(trust_packets["checkpoint_raw"]),
             "retained_checkpoint_raw_sha256":sha(trust_packets["retained_checkpoint_raw"]),
             "trust_policy_raw_sha256":sha(trust_packets["policy_raw"]),
             "delegation_raw_sha256":sha(trust_packets["delegation_raw"]),
             "decision_envelope_raw_sha256":sha(decision_raw),"decision_payload_raw_sha256":sha(payload),
             "decision_record_id":d["record_id"],"decision":d["decision"],"reason_code":d["reason_code"],
             "reviewer_key_ref_sha256":sha(encode(key)),
             "core_trust_source_commit":CORE_PIN,
             "trust_review_status":t["status"],"decision_signature_status":"VERIFIED_AGAINST_SUPPLIED_REVIEW_KEY",
             "clock_status":"SUPPLIED_BOUNDS_ONLY_NOT_QUALIFIED",
             "supplied_utc_bounds_s":{"lower":clock.utc_lower_s,"upper":clock.utc_upper_s},
             "binding_metadata_status":"not_supplied" if not links else
                 "complete_declared_links" if set(links)==leaves else "partial_declared_links",
             "evidence_scope":evidence_scope,"acceptance_status":"HOLD_EXTERNAL_AUTHORITY",
             "review_status":"REVIEW_REQUIRED","reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.v["approval-review-result"].validate(out)
        return out
