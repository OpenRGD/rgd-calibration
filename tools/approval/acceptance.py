#!/usr/bin/env python3
"""01D.3B.2A: actual owner hierarchy exchange and approval readiness.

An offline candidate, not an authorization or current-state endpoint.
The original C2C recommendation is replayed at its original supplied
bounds, not reinterpreted as a C2D.1 signature or renewed permission.
"""
from __future__ import annotations

from dataclasses import dataclass
import importlib
from pathlib import Path
import sys
import subprocess

import review as prior

HERE=Path(__file__).resolve().parent
prior.require(Path(prior.__file__).resolve()==HERE/"review.py","CAL_APPROVAL_MODULE_COLLISION")
require,sha,encode,decode=prior.require,prior.sha,prior.encode,prior.decode
PINS={
    "cal_parent":"d4478177435bc11887f8500310681998f7eba9c5",
    "core_c2c":"9cab96eb02d846c963bfe1bf102dd58d60408e21",
    "core_c2d1":"470d98ebb33ec92d27db46828dda7762d9dc8740",
    "periph_stored_review":"f0ab5bb7edfb28c463879af02eeade53e5ba9baa",
    "chronograf":"80dc9cc3dd0cf16a94a0c6b08ce4c8c5a37ae6b5",
    "evol_e2":"8eb2b8b2fff47d76b6b6d5800b3baaf96b3d8bc4",
}
HIERARCHY_PACKETS=("anchor_raw","hierarchy_raw","receipt_raw","checkpoint_raw",
                   "retained_checkpoint_raw","claim_raw")
GATES=("protected_trust_and_current_checkpoint","authenticated_holder_and_appointment",
       "domain_approval_authority_and_policy","qualified_review_and_measurement_time",
       "historical_subject_and_current_accepted_body","current_evidence_access_and_origin",
       "independent_metrology_and_typed_applicability","durable_acceptance_and_commit")
AUTH=("grants_authority","reviewer_authenticated","appointment_verified","current_authority_verified",
      "holder_verified","time_qualified","physical_identity_verified","current_head_verified",
      "current_access_verified","evidence_origin_verified","metrology_certified",
      "applicability_verified","approval_accepted","profile_committed","history_committed","actuation_enabled")


@dataclass(frozen=True)
class AcceptanceExpectation:
    """Trusted local comparison pins only. No wire parser or trust bootstrap.

    original_result_sha256 refers to CAL's documented sorted JSON encoding
    of the exact B.1 recomputation, not a normative record digest. Hierarchy
    pins and owner expectation must be independently supplied; None means
    explicitly absent, never fall back to the original C2C trust lane.
    """
    original_result_sha256: str
    hierarchy_packet_sha256: tuple | None
    hierarchy_expectation: object | None


class AcceptanceReviewer:
    def __init__(self, *, core, hierarchy_core, history):
        self.original=prior.ApprovalReviewer(core=core,history=history)
        self.hierarchy_core=prior.app.exact_checkout(hierarchy_core,PINS["core_c2d1"])
        # C2D.1 intentionally imports its unchanged C2C verifier. Reuse the
        # exact historical module already loaded by CAL only after verifying
        # the source bytes match the hierarchy owner's checkout.
        for rel in ("contracts/identity/provider-trust/v0.1.0/trust_review.py",
                    "contracts/identity/provider-trust/v0.1.0/schemas/provider-trust.schema.json",
                    "contracts/identity/principal-binding/v0.1.0/principal_binding.py",
                    "contracts/identity/principal-binding/v0.1.0/schemas/principal-binding.schema.json",
                    "contracts/identity/v0.1.0/validate.py",
                    "contracts/identity/v0.1.0/schemas/identity.schema.json",
                    "contracts/identity/v0.1.0/STATUS.json"):
            require((self.original.core/rel).read_bytes()==(self.hierarchy_core/rel).read_bytes(),
                    "CORE_PRIOR_PROFILE_CHANGED")
        directory=self.hierarchy_core/"contracts/identity/trust-hierarchy/v0.1.0"
        sys.path.insert(0,str(directory))
        self.h=importlib.import_module("hierarchy_review")
        require(Path(self.h.__file__).resolve()==directory/"hierarchy_review.py" and
                self.h.prior is self.original.trust,"CORE_HIERARCHY_MODULE_COLLISION")
        self.validator=prior.schema(HERE/"schemas/approval-acceptance-readiness.v0.1-candidate.schema.json")

    def review(self, *, original_inputs, expectation, hierarchy_packets=None, hierarchy_projection=None):
        require(type(expectation) is AcceptanceExpectation and
                self.original.trust.is_digest(expectation.original_result_sha256),
                "INDEPENDENT_ACCEPTANCE_EXPECTATION_REQUIRED")
        require(type(original_inputs) is dict and
                {"request_raw","manifest_raw","event_raws","appointment_raw","decision_raw",
                 "trust_packets","projection","expectation"}<=set(original_inputs) and
                set(original_inputs)<={"request_raw","manifest_raw","event_raws","appointment_raw","decision_raw",
                 "trust_packets","projection","expectation","binding_results","availability"},
                "ORIGINAL_REVIEW_INPUTS_REQUIRED")
        oi=original_inputs
        oe=oi["expectation"]
        require(type(oe) is prior.ReviewExpectation and type(oe.trust_packet_sha256) is tuple
                and len(oe.trust_packet_sha256)==len(prior.TRUST_PACKETS)
                and all(self.original.trust.is_digest(d) for d in
                        (oe.request_sha256,oe.appointment_sha256,oe.review_policy_sha256,
                         oe.decision_envelope_sha256,*oe.trust_packet_sha256)),
                "ORIGINAL_EXPECTATION_REQUIRED")
        events=oi["event_raws"];availability=oi.get("availability",())
        tr=oi["trust_packets"];bindings=oi.get("binding_results",{}) or {}
        require(type(events) in (tuple,list) and 1<=len(events)<=512 and
                type(availability) in (tuple,list) and len(availability)<=128 and
                type(tr) is dict and set(tr)==set(prior.TRUST_PACKETS) and
                type(bindings) is dict and len(bindings)<=128,"PACKET_LIMIT")
        has_h=hierarchy_packets is not None
        if has_h:
            require(type(hierarchy_packets) is dict and set(hierarchy_packets)==set(HIERARCHY_PACKETS) and
                    type(expectation.hierarchy_packet_sha256) is tuple and
                    len(expectation.hierarchy_packet_sha256)==len(HIERARCHY_PACKETS) and
                    all(self.original.trust.is_digest(x) for x in expectation.hierarchy_packet_sha256) and
                    type(expectation.hierarchy_expectation) is self.h.ReviewExpectation and
                    hierarchy_projection is not None,"INDEPENDENT_HIERARCHY_EXPECTATION_REQUIRED")
        else:
            require(expectation.hierarchy_packet_sha256 is None and expectation.hierarchy_expectation is None
                    and hierarchy_projection is None,"UNDECLARED_HIERARCHY_CONTEXT")
        packets=[oi[k] for k in ("request_raw","manifest_raw","appointment_raw","decision_raw")]
        packets.extend([*events,*availability,*tr.values(),*bindings.values()])
        if has_h:packets.extend(hierarchy_packets.values())
        require(all(type(x) is bytes and 0<len(x)<=prior.LIMIT for x in packets) and
                sum(map(len,packets))<=prior.TOTAL,"TOTAL_PACKET_LIMIT")
        # These are already admitted session metadata. Check supplied local
        # availability before inspecting any of the new trust lane's bytes.
        # B.1 separately checks its own exact scope and dependent holds.
        sr=self.original.sessions.review(oi["manifest_raw"],events,availability=availability)
        held={e["content_sha256"] for e in sr["evidence"] if
              e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]}
        targets={expectation.original_result_sha256}
        if has_h:targets.update(expectation.hierarchy_packet_sha256)
        require(not held&targets,"ACCEPTANCE_DEPENDENCY_WITHHELD")
        # Re-execute B.1: no trust in caller-supplied result flags. Its time
        # inputs are historical fixture/owner assertions, never current time.
        original=self.original.review(**oi)
        od=sha(encode(original))
        require(od==expectation.original_result_sha256,"ORIGINAL_REVIEW_RESULT_PIN")
        require(original["acceptance_status"]=="HOLD_EXTERNAL_AUTHORITY" and
                all(x is False for x in original["authority"].values()),"ORIGINAL_REVIEW_NOT_INERT")
        h={"status":"not_supplied","anchor_raw_sha256":None,"hierarchy_raw_sha256":None,
           "receipt_raw_sha256":None,"checkpoint_raw_sha256":None,
           "retained_checkpoint_raw_sha256":None,"claim_raw_sha256":None,"checkpoint_sequence":None,
           "supplied_utc_bounds_s":None,"distinct_review_key_in_configured_hierarchy":False,
           "recommendation_window_in_supplied_bounds":"not_assessed"}
        reasons={"NO_ACCEPTED_APPROVAL","OWNER_QUALIFICATION_UNAVAILABLE",
                 "HOLDER_AND_APPOINTMENT_AUTHORITY_UNAVAILABLE","CURRENT_AUTHORITY_UNVERIFIED",
                 "CURRENT_ACCEPTED_BODY_AND_TYPED_APPLICABILITY_UNVERIFIED",
                 "NO_CURRENT_EVIDENCE_ACCESS_OR_METROLOGY_CERTIFICATION",
                 "ORIGINAL_C2C_REVIEW_HISTORICAL_ONLY"}
        if has_h:
            for k,d in zip(HIERARCHY_PACKETS,expectation.hierarchy_packet_sha256):
                require(sha(hierarchy_packets[k])==d,"HIERARCHY_PACKET_PIN")
            hp=hierarchy_packets
            require(hp["claim_raw"]==tr["claim_raw"],"HIERARCHY_PRINCIPAL_CLAIM_BYTES_MISMATCH")
            # Actual Core owner verifier checks root quorum, scoped issuer,
            # status signatures, exact refs and current+retained lane. No
            # copy of the owner's signature or checkpoint algorithm.
            result=self.h.review(**hp,projection=hierarchy_projection,
                                 expectation=expectation.hierarchy_expectation)
            require(result["status"]=="HIERARCHY_SIGNED_EVIDENCE_MATCH_ONLY" and
                    all(result[k] is True for k in ("root_threshold_signatures_verified",
                        "distinct_configured_key_material_verified","issuer_receipt_signature_verified",
                        "status_checkpoint_signatures_verified","matches_supplied_pins_and_time_bounds"))
                    and all(result[k] is False for k in ("identity_verified","target_verified",
                        "current_authority_verified","holder_verified","grants_authority","actuation_enabled")),
                    "HIERARCHY_REVIEW_NOT_INERT")
            require(result["claim_sha256"]==original["principal_binding_raw_sha256"],
                    "HIERARCHY_CLAIM_RESULT_MISMATCH")
            anchor=self.h.record(hp["anchor_raw"],"TrustAnchorSet")
            hierarchy=self.h.signed_record(hp["hierarchy_raw"],"KeyHierarchy",
                                         anchor["root_keys"],anchor["root_threshold"])
            a=decode(oi["appointment_raw"])
            key=a["reviewer_key"]
            # The decision signer must not be a root (even nonparticipating),
            # issuer or status key of the new configured hierarchy.
            require(all(key["keyid"]!=x["keyid"] and key["public_key_hex"]!=x["public_key_hex"]
                        for x in (*anchor["root_keys"],hierarchy["issuer_key"],hierarchy["status_key"])),
                    "HIERARCHY_REVIEW_KEY_ROLE_SEPARATION")
            d,_=self.original.verify_decision(oi["decision_raw"],key)
            clock=expectation.hierarchy_expectation
            aw=self.original.trust.interval(a,self.original.trust.MAX_DELEGATION_S)
            dw=self.original.trust.interval(d,self.original.trust.MAX_RECEIPT_S)
            within=all(w[0]<=clock.utc_lower_s<=clock.utc_upper_s<w[1] for w in (aw,dw))
            # The second set of supplied bounds cannot renew or re-sign the
            # prior recommendation. Neither set is independently qualified.
            if not within:reasons.add("RECOMMENDATION_WINDOW_NOT_CURRENT_IN_SUPPLIED_BOUNDS")
            h={"status":result["status"],"anchor_raw_sha256":sha(hp["anchor_raw"]),
               "hierarchy_raw_sha256":sha(hp["hierarchy_raw"]),"receipt_raw_sha256":sha(hp["receipt_raw"]),
               "checkpoint_raw_sha256":sha(hp["checkpoint_raw"]),
               "retained_checkpoint_raw_sha256":sha(hp["retained_checkpoint_raw"]),
               "claim_raw_sha256":sha(hp["claim_raw"]),"checkpoint_sequence":result["checkpoint_sequence"],
               "supplied_utc_bounds_s":{"lower":clock.utc_lower_s,"upper":clock.utc_upper_s},
               "distinct_review_key_in_configured_hierarchy":True,
               "recommendation_window_in_supplied_bounds":"within_supplied_bounds" if within else "outside_supplied_bounds"}
            reasons.add("HIERARCHY_SIGNATURES_MATCH_SUPPLIED_INPUTS_ONLY")
        else:reasons.add("HIERARCHY_EVIDENCE_NOT_SUPPLIED_NO_FALLBACK")
        if original["scope"] is None:reasons.add("HISTORICAL_CANONICAL_SCOPE_UNRESOLVED")
        if original["binding_metadata_status"]!="complete_declared_links":reasons.add("EVIDENCE_BINDING_COVERAGE_INCOMPLETE")
        if "INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_SELECTED_ESTIMATE" in original["reasons"]:
            reasons.add("INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_SELECTED_ESTIMATE")
        if original["decision"]!="recommend_accept":reasons.add("SIGNED_RECOMMENDATION_NOT_FOR_ACCEPTANCE")
        out={"schema_version":"cal.approval-acceptance-readiness.v0.1-candidate",
             "original_review_result_sha256":od,"original_request_raw_sha256":original["request_raw_sha256"],
             "decision_envelope_raw_sha256":original["decision_envelope_raw_sha256"],
             "appointment_raw_sha256":original["appointment_raw_sha256"],
             "principal_binding_raw_sha256":original["principal_binding_raw_sha256"],
             "candidate_event":original["candidate_event"],"estimate_event":original["estimate_event"],
             "scope":original["scope"],"recommendation":original["decision"],
             "original_supplied_utc_bounds_s":original["supplied_utc_bounds_s"],"hierarchy":h,
             "owner_pins":dict(PINS),"gates":{k:"HOLD" for k in GATES},
             "acceptance_status":"HOLD_OWNER_PREREQUISITES" if original["decision"]=="recommend_accept" else
                "RECOMMENDATION_NOT_FOR_ACCEPTANCE","review_status":"REVIEW_REQUIRED",
             "reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.validator.validate(out)
        return out
