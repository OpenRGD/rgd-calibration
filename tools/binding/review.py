#!/usr/bin/env python3
"""CAL 01D.3A: detached binding of already admitted historical evidence claims.

Not a provider, credential validator, clock or access resolver. No live I/O.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
from pathlib import Path
import sys
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
PINS = {
    "identity":"4286f632120d94d8f042737fcf5ce92e55adaeb4",
    "identity_inventory":"e20d9c4a7c82fabef9b6f745de000be8292c5d39",
    "evol":"35fc0703c55416ed4e67d2ac7bfdc95d9d45a60c",
    "history":"e793d29ea51b95635ed052e55feb88a56853bf34",
    "ri":"bb8a48037bd309d739b66ca36132bb2e6b288b38",
    "core_ri":"b1b52a0989060b1c6d3ef6f8f7445f5cc4f308bf",
    "periph":"a17c841a21755aa3c72fc8a4d3137937b52137c8",
    "chronograf":"80dc9cc3dd0cf16a94a0c6b08ce4c8c5a37ae6b5",
}
AUTH=("grants_authority","operator_authenticated","source_verified","historical_subject_verified",
      "physical_identity_verified","binding_verified","current_head_verified","current_access_verified",
      "evidence_origin_verified","availability_verified","time_qualified","applicability_verified",
      "metrology_certified","profile_committed","history_committed","live_delivery","decision_eligible","actuation_enabled")
LIMIT=262144
TOTAL=8*1024*1024
MAX_U64=2**64-1


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


session=load("cal_binding_session",ROOT/"tools/sessions/session.py")
app=session.app
require,sha,decode,encode=app.require,app.sha,app.decode,app.encode


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def schema(name):
    def no_fetch(uri):raise NoSuchResource(ref=uri)
    met=read(session.met.REQUEST)
    reg=Registry(retrieve=no_fetch).with_resource(met["$id"],Resource.from_contents(met))
    v=read(HERE/"schemas"/(name+".v0.1-candidate.schema.json"))
    Draft202012Validator.check_schema(v)
    return Draft202012Validator(v,registry=reg)


def exact_ref(ref,raw):
    require(ref is not None and type(raw) is bytes and sha(raw)==ref["raw_sha256"],"PACKET_RAW_DIGEST_MISMATCH")


def match_packet(ref,raw):
    require((ref is None)==(raw is None),"PACKET_PRESENCE_MISMATCH")


def same_digest_hold(ref,held):
    return ref is not None and ref["raw_sha256"] in held


def native_u64(x):
    require(type(x) is int and 0<=x<=MAX_U64,"OUTSIDE_NATIVE_U64_DOMAIN")
    return str(x)


def nullable_u64(x):
    return None if x is None else native_u64(x)


def receipt_view(ref,stamp):
    t=ref["time"]
    return {"clock_domain_id":t["clock_domain_id"],"boot_id":t["boot_id"],
            "received_monotonic_ns_dec":native_u64(t["received_monotonic_ns"]),
            "received_unix_estimate_ns_dec":None if stamp is None else native_u64(stamp["received_unix_estimate_ns"]),
            "host_wall_pair_span_ns_dec":None if stamp is None else native_u64(stamp["host_wall_pair_span_ns"]),
            "receive_timestamp_method":None if stamp is None else stamp["receive_timestamp_method"]}


class BindingReviewer:
    def __init__(self,*,identity,evol,history,ri):
        self.identity=app.exact_checkout(identity,PINS["identity"])
        self.evol=app.exact_checkout(evol,PINS["evol"])
        self.history=app.exact_checkout(history,PINS["history"])
        self.ri=app.exact_checkout(ri,PINS["ri"])
        self.ev=load("cal_binding_evol_validate",self.evol/"contracts/evolution/v0.2.0/validate.py")
        self.assoc=load("cal_binding_association",self.identity/"contracts/identity/embodiment-association/v0.1.0/association.py")
        self.session=session.SessionReviewer(self.history)
        # Exact trusted local RI owner package; no caller-provided imports.
        sys.path.insert(0,str(self.ri/"src"))
        self.ri_temporal=importlib.import_module("reality_ingress.temporal_review")
        self.ri_access=importlib.import_module("reality_ingress.evidence_access")
        for mod in (self.ri_temporal,self.ri_access):
            require(Path(mod.__file__).resolve().is_relative_to(self.ri/"src/reality_ingress"),"RI_MODULE_COLLISION")
        self.ref_validator=Draft202012Validator(read(self.ri/"contracts/consumer-observation-ref.v0.1-candidate.schema.json"))
        self.time_validator=Draft202012Validator(read(self.ri/"contracts/temporal-assessment.v0.1-candidate.schema.json"))
        self.req=schema("session-evidence-binding")
        self.res=schema("session-evidence-binding-result")

    def historical_body(self,raw,ref,context):
        exact_ref(ref,raw)
        require(context is not None,"HISTORICAL_CONTEXT_CANNOT_BE_INVENTED")
        r=decode(raw)
        self.ev.validate(r)
        require(r["record_type"]=="AsBuiltRevision","AS_BUILT_REQUIRED")
        require(app.evol_ref(r)==context["as_built_revision"] and
                r["instance_scope"]==context["instance_scope"] and
                r["design_source_root"]==context["source"]["source_root"],"AS_BUILT_CONTEXT_MISMATCH")
        return r

    def temporal_link(self,raw,ref,fingerprint,key,stamp):
        t=self.ri_temporal._decode(raw, LIMIT)
        require(self.time_validator.is_valid(t),"RI_TEMPORAL_SCHEMA")
        require(t["observation_id"]==ref["observation_id"] and
                t["reference_content_sha256"]==fingerprint and
                t["payload_sha256_hex"]==ref["payload_sha256_hex"],"RI_TEMPORAL_LINK_MISMATCH")
        original=t["original_receipt"]
        require(all(original[k]==ref["time"][k] for k in ("clock_domain_id","boot_id","received_monotonic_ns")),
                "RI_ORIGINAL_RECEIPT_MISMATCH")
        require(t["source_session_id"]==(key.session_id if key is not None else None),"RI_SESSION_LINK_MISMATCH")
        require(all(original[k]==(stamp[k] if stamp is not None else None) for k in
                    ("received_unix_estimate_ns","host_wall_pair_span_ns","receive_timestamp_method")),
                "RI_ORIGINAL_RECEIPT_MISMATCH")
        # Do not qualify any clock. Merely reject impossible native counter
        # representations and inconsistent arithmetic in the supplied report.
        for value in (t["assessment_monotonic_ns"],original["received_monotonic_ns"],
                      original["received_unix_estimate_ns"],original["host_wall_pair_span_ns"],
                      t["receipt_age_ns"]):
            if value is not None:native_u64(value)
        for k in ("import_mark","verification_mark"):
            if t[k] is not None:
                native_u64(t[k]["monotonic_ns"])
                if t[k]["clock"]==t["assessment_clock"]:
                    require(t[k]["monotonic_ns"]<=t["assessment_monotonic_ns"],"RI_FUTURE_OPERATION_MARK")
        if t["receipt_clock_relation"]=="HOST_SAME_BOOT_ASSERTED":
            require(key is not None and t["publisher_host_label"]==t["assessment_clock"]["host_label"]
                    and original["clock_domain_id"]==t["assessment_clock"]["clock_domain_id"]
                    and original["boot_id"]==t["assessment_clock"]["boot_id"],"RI_DECLARED_CLOCK_SCOPE_MISMATCH")
            age=t["assessment_monotonic_ns"]-original["received_monotonic_ns"]
            require(age>=0 and t["receipt_age_ns"]==age and t["receipt_age_state"]==
                    ("STALE_RECEIPT" if age>=t["receipt_age_limit_ns"] else "RECENT_RECEIPT"),"RI_RECEIPT_AGE_CLAIM_MISMATCH")
        else:
            require(t["receipt_age_ns"] is None and t["receipt_age_state"]=="UNKNOWN","RI_UNQUALIFIED_AGE_CLAIM")
        return t["receipt_age_state"]

    def review(self,request_raw,manifest_raw,event_raws,*,body_raw=None,association_raw=None,
               life_raw=None,binding_raw=None,access=None,ri_temporal_raw=None,
               historical_time_raw=None,import_anchor_raw=None,availability=()):
        # No store reads or credential presentation. Session metadata and the
        # exact owner view are already admitted by the caller.
        require(type(event_raws) in (list,tuple) and len(event_raws)<=512 and
                type(availability) in (list,tuple) and len(availability)<=128,"INPUT_LIMIT")
        view_bytes=[]
        if access is not None:
            require(type(access) is self.ri_access.AccessResult,"RI_VIEW_TYPE")
            view_bytes=[access.reference_json,access.payload_bytes]
            require(all(getattr(access,k) is False for k in
                        ("erasure_verified","source_verified","robot_binding_verified","history_committed","actuation_enabled")),
                    "RI_AUTHORITY_CLAIM_REJECTED")
        inputs=[request_raw,manifest_raw,*event_raws,*availability,body_raw,association_raw,life_raw,
                binding_raw,ri_temporal_raw,historical_time_raw,import_anchor_raw,*view_bytes]
        require(all(x is None or type(x) is bytes and 0<len(x)<=LIMIT for x in inputs)
                and sum(len(x) for x in inputs if x is not None)<=TOTAL,"INPUT_BYTE_LIMIT")
        q=decode(request_raw);self.req.validate(q)
        require(sha(manifest_raw)==q["session_raw_sha256"] and [sha(x) for x in event_raws]==q["event_raw_sha256"],
                "SESSION_CHAIN_BYTES_MISMATCH")
        # 01D.3A binds a selected evidence event, not an accepted estimate.
        # This narrow review accepts session metadata without optional 01C
        # comparison packets; held comparisons may be retained as metadata.
        sr=self.session.review(manifest_raw,event_raws,availability=availability)
        m=decode(manifest_raw)
        require(q["operator_claim_ref"]==m["operator_claim_ref"],"OPERATOR_CLAIM_MISMATCH")
        matches=[decode(x) for x in event_raws if sha(x)==q["evidence_event"]["raw_sha256"]]
        require(len(matches)==1 and matches[0]["event_id"]==q["evidence_event"]["event_id"] and
                matches[0]["event_type"]=="evidence","SELECTED_EVIDENCE_EVENT_MISMATCH")
        e=matches[0]["payload"]
        selected=next(x for x in sr["evidence"] if x["evidence_id"]==q["evidence_event"]["event_id"])
        held={x["content_sha256"] for x in sr["evidence"] if
              x["local_byte_status"]=="withheld_for_review" or x["related_hold_report_sha256"]}
        hold_hashes=set()
        def hold_refs(*refs):
            ds={r["raw_sha256"] for r in refs if r is not None}
            hit=ds&held
            for row in sr["evidence"]:
                if row["content_sha256"] in hit:
                    hold_hashes.update(row["availability_report_sha256"])
                    hold_hashes.update(row["related_hold_report_sha256"])
            return bool(hit)
        reasons={"EXTERNAL_OPERATOR_AND_SUBJECT_AUTHORITY_UNAVAILABLE","CURRENT_HEAD_AND_ACCESS_UNVERIFIED",
                 "CHRONOGRAF_OWNER_QUALIFICATION_UNAVAILABLE","STORED_REVIEW_NOT_LIVE",
                 "METROLOGY_AND_APPLICABILITY_UNVERIFIED"}
        body={"status":"not_supplied","raw_sha256":None,"enrollment_claim_present":False}
        identity={"operator_status":"claim_only" if q["operator_authority_ref"] is None else "authority_reference_unresolved",
                  "association_status":"not_supplied","association_raw_sha256":None,"life_raw_sha256":None,"binding_raw_sha256":None}
        evidence={"status":"not_supplied_or_not_admitted","local_ri_status":None,"reference_raw_sha256":None,
                  "payload_raw_sha256":None,"subject_status":"not_assessed","origin_status":None,"related_hold_report_sha256":[]}
        time={"ri_temporal_status":"not_supplied","ri_temporal_raw_sha256":None,"receipt":None,
              "receipt_age_state_claim":None,"historical_assertion_status":"not_supplied","historical_assertion_raw_sha256":None,
              "import_anchor_status":"not_supplied","import_anchor_raw_sha256":None,
              "source_measurement_time":None,"source_time_uncertainty_ns":None,"qualified_chronograf_anchor_ref":None,
              "qualification_status":"OWNER_QUALIFICATION_UNAVAILABLE","freshness":"UNKNOWN",
              "live_eligibility":"NOT_ELIGIBLE_STORED_REVIEW"}
        revision=None
        match_packet(q["as_built_artifact"],body_raw)
        if body_raw is not None:
            if hold_refs(q["as_built_artifact"]):
                body["status"]="withheld_for_review"
            else:
                revision=self.historical_body(body_raw,q["as_built_artifact"],m["context"])
                body.update(status="exact_declared_revision_match",raw_sha256=sha(body_raw),
                            enrollment_claim_present=revision["physical_enrollment_claim"] is not None)
        elif m["context"] is not None:reasons.add("DECLARED_AS_BUILT_BYTES_NOT_SUPPLIED")
        else:reasons.add("HISTORICAL_SUBJECT_UNRESOLVED")
        a=q["embodiment_association"]
        if a is None:
            require(all(x is None for x in (association_raw,life_raw,binding_raw)),"UNDECLARED_IDENTITY_PACKET")
        else:
            require(all(type(x) is bytes for x in (association_raw,life_raw,binding_raw)),"IDENTITY_PACKET_REQUIRED")
            if body["status"]=="withheld_for_review" or hold_refs(a["association"],a["life"],a["binding"]):
                identity["association_status"]="withheld_for_review"
            else:
                require(revision is not None,"ASSOCIATION_WITHOUT_BODY")
                for name,raw in (("association",association_raw),("life",life_raw),("binding",binding_raw)):
                    exact_ref(a[name],raw)
                claim,_,_=self.assoc.inspect(association_raw,life_raw,binding_raw)
                require(claim["as_built_revision"]==app.evol_ref(revision) and
                        claim["source_root"]==revision["design_source_root"] and
                        claim["physical_enrollment_claim"]==revision["physical_enrollment_claim"],"ASSOCIATION_BODY_MISMATCH")
                identity.update(association_status="exact_references_match_unverified",
                                association_raw_sha256=sha(association_raw),life_raw_sha256=sha(life_raw),
                                binding_raw_sha256=sha(binding_raw))
        ri=q["ri"]
        if ri is None:
            require(access is None and ri_temporal_raw is None,"UNDECLARED_RI_PACKET")
        else:
            match_packet(ri["temporal_assessment"],ri_temporal_raw)
            chosen=ri["reference"] if ri["evidence_domain"]=="ri_reference_raw" else ri["payload"]
            require((e["source_ref"],e["content_sha256"])==(chosen["ref"],chosen["raw_sha256"]),
                    "RI_EVIDENCE_ARTIFACT_MISMATCH")
            if hold_refs(ri["reference"],ri["payload"],ri["temporal_assessment"]) or selected["local_byte_status"]=="withheld_for_review":
                evidence["status"]="withheld_for_review"
                if ri_temporal_raw is not None:time["ri_temporal_status"]="withheld_for_review"
                reasons.add("RI_PACKET_OR_DEPENDENCY_WITHHELD")
            elif e["digest_interpretation"]!="raw_bytes_sha256_review":
                evidence["status"]="legacy_domain_unqualified"
            elif access is None or access.status in ("BLOCKED","UNAVAILABLE"):
                if access is not None:
                    require(access.reference_json is None and access.payload_bytes is None,"DENIED_VIEW_HAS_BYTES")
                reasons.add("RI_VIEW_NOT_SUPPLIED_OR_NOT_ADMITTED")
            else:
                exact_ref(ri["reference"],access.reference_json)
                ref,fingerprint,key,stamp=self.ri_temporal._input(access)
                require(self.ref_validator.is_valid(ref),"RI_REFERENCE_SCHEMA")
                require((ref["observation_id"],ref["source_id"],ref["modality"],ref["reference_frame_id"])==
                        (ri["observation_id"],ri["source_id"],ri["modality"],ri["frame_ref"]),"RI_SOURCE_SCOPE_MISMATCH")
                require("sha256:"+ref["payload_sha256_hex"]==ri["payload"]["raw_sha256"],"RI_PAYLOAD_COMMITMENT_MISMATCH")
                allowed={"physical_sensor":{"source_claimed_physical"},"simulation":{"source_declared_simulated"},
                         "unknown":{"unknown","source_claimed_physical","source_declared_simulated"}}
                require(ref["origin_status"] in allowed.get(e["origin"],set()),"RI_ORIGIN_CLAIM_MISMATCH")
                if e["clock_domain_ref"] is not None:
                    require(e["clock_domain_ref"]==ref["time"]["clock_domain_id"],"RI_CLOCK_LABEL_MISMATCH")
                if e["boot_ref"] is not None:
                    require(e["boot_ref"]==ref["time"]["boot_id"],"RI_BOOT_LABEL_MISMATCH")
                evidence.update(local_ri_status=access.status,reference_raw_sha256=sha(access.reference_json),
                                origin_status=ref["origin_status"],subject_status="metadata_subject_unresolved",
                                status="exact_reference_match" if ri["evidence_domain"]=="ri_reference_raw" else "payload_not_admitted")
                if access.payload_bytes is not None:
                    exact_ref(ri["payload"],access.payload_bytes)
                    evidence["payload_raw_sha256"]=sha(access.payload_bytes)
                    if ri["evidence_domain"]=="ri_payload_raw":evidence["status"]="exact_payload_match"
                    subject=ri["subject_claim"]
                    if subject is not None:
                        # A06 already validated the exact original bounded IMU
                        # row; labels are claims, not credential/ID resolution.
                        sample=self.ri_temporal._decode(access.payload_bytes,LIMIT)["payload"]["console_ingest_sample"]
                        require((sample["robot_id"],sample["sensor_id"])==(subject["robot_label"],subject["sensor_ref"]),
                                "RI_SUBJECT_LABEL_MISMATCH")
                        slots=[] if revision is None else [x for x in revision["component_slots"] if x["slot_id"]==subject["slot_id"]]
                        if revision is not None:
                            require(len(slots)==1 and slots[0]["state"]=="PRESENT_REPORTED" and
                                    subject["sensor_ref"] in slots[0]["sensor_refs"],"RI_SENSOR_SLOT_MISMATCH")
                            evidence["subject_status"]="declared_labels_match_unverified"
                        else:evidence["subject_status"]="body_scope_unresolved"
                time["receipt"]=receipt_view(ref,stamp)
                if ri_temporal_raw is not None:
                    exact_ref(ri["temporal_assessment"],ri_temporal_raw)
                    time.update(ri_temporal_status="original_receipt_labels_match_only",
                                ri_temporal_raw_sha256=sha(ri_temporal_raw),
                                receipt_age_state_claim=self.temporal_link(ri_temporal_raw,ref,fingerprint,key,stamp))
        # Historical source time and import/receipt anchor are independently
        # typed Core-D claims. Neither is a qualified observation time.
        ht=q["historical_time_assertion"];anchor=q["import_anchor_evidence"]
        match_packet(ht,historical_time_raw);match_packet(anchor,import_anchor_raw)
        require(anchor is None or ht is not None,"IMPORT_ANCHOR_WITHOUT_HISTORICAL_CLAIM")
        if ht is not None:
            require(e["source_time_ref"]==ht,"SOURCE_TIME_REF_MISMATCH")
            if selected["local_byte_status"]=="withheld_for_review" or hold_refs(ht):
                time["historical_assertion_status"]="withheld_for_review"
                if anchor is not None:time["import_anchor_status"]="withheld_for_review"
            else:
                exact_ref(ht,historical_time_raw)
                t=self.session.temporal.validate(decode(historical_time_raw))
                require(t["record_type"]=="HistoricalTimeAssertion" and
                        t["source_event_ref"]==q["evidence_event"]["event_id"],"HISTORICAL_ASSERTION_LINK_MISMATCH")
                if e["clock_domain_ref"] is not None:
                    require(t["source_clock_domain_ref"]==e["clock_domain_ref"],"HISTORICAL_CLOCK_LABEL_MISMATCH")
                time.update(historical_assertion_status="unqualified_claim_linked",historical_assertion_raw_sha256=sha(historical_time_raw))
                if anchor is not None:
                    if hold_refs(anchor):
                        time["import_anchor_status"]="withheld_for_review"
                    else:
                        exact_ref(anchor,import_anchor_raw)
                        a=self.session.temporal.validate(decode(import_anchor_raw))
                        require(a["record_type"]=="ImportAnchorEvidence" and
                                a["historical_assertion_ref"]==t["record_id"],"IMPORT_ANCHOR_LINK_MISMATCH")
                        time.update(import_anchor_status="unverified_import_reference_only",import_anchor_raw_sha256=sha(import_anchor_raw))
        if selected["local_byte_status"]=="withheld_for_review":
            evidence["status"]="withheld_for_review"
            hold_hashes.update(selected["availability_report_sha256"])
            hold_hashes.update(selected["related_hold_report_sha256"])
        if hold_hashes:reasons.add("SUPPLIED_AVAILABILITY_HOLD")
        evidence["related_hold_report_sha256"]=sorted(hold_hashes)
        if revision is not None and not body["enrollment_claim_present"]:reasons.add("ENROLLMENT_CLAIM_MISSING")
        out={"schema_version":"cal.session-evidence-binding-result.v0.1-candidate",
             "request_raw_sha256":sha(request_raw),"session_raw_sha256":sha(manifest_raw),
             "event_raw_sha256":q["event_raw_sha256"],"evidence_event":q["evidence_event"],
             "session_review_sha256":sha(encode(sr)),"session_phase":sr["phase"],"owner_pins":dict(PINS),
             "historical_body":body,"identity":identity,"evidence":evidence,"time":time,
             "review_status":"REVIEW_REQUIRED","reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.res.validate(out)
        return out
