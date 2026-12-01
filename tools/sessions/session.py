#!/usr/bin/env python3
"""Immutable candidate session-chain review. No storage/current-head authority."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from decimal import localcontext
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
LIMIT=262144
TOTAL=8*1024*1024
HISTORY_PIN="e793d29ea51b95635ed052e55feb88a56853bf34"
AUTH=("grants_authority","source_verified","historical_subject_verified","physical_identity_verified",
      "evidence_origin_verified","availability_verified","time_qualified","metrology_certified",
      "applicability_verified","profile_committed","history_committed","actuation_enabled")
TERMINAL={"candidate_recorded","cancelled","aborted","failed"}
PHYSICAL={"physical_sensor","human_measurement"}


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


app=module("cal_session_applicability",ROOT/"tools/applicability/review.py")
met=module("cal_session_metrology",ROOT/"tools/metrology/compare.py")
require,sha,encode,decode=app.require,app.sha,app.encode,app.decode


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def no_fetch(uri):
    raise NoSuchResource(ref=uri)


def validators():
    base=read(met.REQUEST)
    reg=Registry(retrieve=no_fetch).with_resource(base["$id"],Resource.from_contents(base))
    result={}
    for name in ("session-manifest","session-event","session-review"):
        schema=read(HERE/"schemas"/(name+".v0.1-candidate.schema.json"))
        Draft202012Validator.check_schema(schema)
        result[name]=Draft202012Validator(schema,registry=reg)
    return result


def event_ref(record,raw):
    return {"event_id":record["event_id"],"raw_sha256":sha(raw)}


def identity(value):
    return (value["family_id"],value["parameter_ref"],value["component_ref"],value["scope"])


def validate_value(value,manifest):
    sc=value["scope"]
    context=manifest["context"]
    if sc is None:
        require(manifest["mode"]=="historical_import","MISSING_TYPED_SCOPE")
        # A local historical field name is not a canonical parameter binding.
    else:
        require(context is not None and
                all(sc[k]==context[k] for k in ("source","instance_scope","as_built_revision")) and
                sc["comparison_context"]==context["conditions_ref"],"SESSION_CONTEXT_MISMATCH")
        require(all(sc[k]==value[k] for k in ("family_id","parameter_ref","component_ref")),
                "VALUE_SCOPE_MISMATCH")
        require(met.canonical_path_matches(sc),"CANONICAL_PATH_MISMATCH")
    f=met.load_families().get(value["family_id"])
    require(f is not None and met.family_matches(f,value["quantity"]),"UNSUPPORTED_FAMILY_OR_QUANTITY")
    with localcontext() as ctx:
        ctx.prec=100
        met.validate_quantity(value["quantity"])
        met.validate_uncertainty(value["uncertainty"])


class SessionReviewer:
    def __init__(self,history_checkout):
        root=app.exact_checkout(history_checkout,HISTORY_PIN)
        self.temporal=module("cal_session_core_d",root/"contracts/temporal-memory/v0.1.0/validate.py")
        self.v=validators()

    # Versioned reviewers can supply their own closed schemas and value
    # semantics. Default v0.1 behavior and wire schemas are unchanged.
    def validate_value(self,value,manifest):
        validate_value(value,manifest)

    def compatible_values(self,a,b):
        return identity(a)==identity(b) and met.compatible(a["quantity"],b["quantity"])

    def validate_correction(self,estimate,payload):
        v=estimate["value"];q=payload["candidate_value"]
        with localcontext() as ctx:
            ctx.prec=100;met.validate_quantity(q)
        require(met.family_matches(met.load_families()[v["family_id"]],q) and
                met.compatible(v["quantity"],q),"CORRECTION_QUANTITY_MISMATCH")
        if payload["operation"]!="typed_review_only":
            allowed=app.FAMILIES.get(v["family_id"])
            require(allowed is not None and q["kind"]=="scalar" and payload["operation"]==allowed[3],
                    "UNSUPPORTED_CORRECTION_OPERATION")

    def result_version(self):
        return "cal.session-review.v0.1-candidate"

    def review(self,manifest_raw,event_raws,*,evidence_packets=None,availability=(),comparison_packets=None):
        evidence_packets={} if evidence_packets is None else evidence_packets
        comparison_packets={} if comparison_packets is None else comparison_packets
        require(type(event_raws) in (list,tuple) and len(event_raws)<=512 and
                type(availability) in (list,tuple) and len(availability)<=128 and
                type(evidence_packets) is dict and len(evidence_packets)<=128 and
                type(comparison_packets) is dict and len(comparison_packets)<=128,"PACKET_LIMIT")
        raw_inputs=[manifest_raw,*event_raws,*availability,*evidence_packets.values(),*comparison_packets.values()]
        require(all(type(x) is bytes and 0<len(x)<=LIMIT for x in raw_inputs) and
                sum(map(len,raw_inputs))<=TOTAL,"TOTAL_PACKET_LIMIT")
        m=decode(manifest_raw);self.v["session-manifest"].validate(m)
        require(m["context"] is not None or m["mode"]=="historical_import","MISSING_SESSION_CONTEXT")
        mh=sha(manifest_raw)
        records={};refs={};leaves={};phase="declared";previous=None
        evidence_entries=[];declarations=[];reviews=[];candidate=None
        # First pass admits only session metadata; evaluate supplied holds before
        # inspecting any optional comparison packet or hashing evidence bytes.
        parsed=[]
        for raw in event_raws:
            event=decode(raw);self.v["session-event"].validate(event);parsed.append(event)
        for event in parsed:
            if event["event_type"]!="evidence":continue
            p=event["payload"];key=event["event_id"]
            require(len(evidence_entries)<128,"EVIDENCE_LIMIT")
            evidence_entries.append({"id":key,"source_ref":p["source_ref"],"content_sha256":p["content_sha256"],"origin":p["origin"]})
            declarations.append({"evidence_id":key,"source_ref":p["source_ref"],"content_sha256":p["content_sha256"],
                                 "digest_interpretation":p["digest_interpretation"]})
        needed={x["id"] for x in evidence_entries}
        require(len(needed)==len(evidence_entries),"DUPLICATE_EVIDENCE_EVENT")
        evidence=app.review_evidence_entries(self.temporal,evidence_entries,declarations,needed,evidence_packets,availability)
        held_digests={e["content_sha256"] for e in evidence if e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]}
        used_comparisons=set();event_hashes=[]
        reasons={"EXTERNAL_AUTHORITY_UNVERIFIED","NO_CURRENT_HEAD_OR_DURABLE_COMMIT",
                 "PHYSICAL_VALIDATION_AND_APPLICABILITY_UNVERIFIED"}
        if m["context"] is None:reasons.add("HISTORICAL_CONTEXT_UNRESOLVED")
        if m["started_time_ref"] is None:reasons.add("SESSION_TIME_UNQUALIFIED")

        def prior(ref,types):
            key=ref["event_id"]
            require(key in records and refs[key]==ref and records[key]["event_type"] in types,
                    "PRIOR_EVENT_REF_MISMATCH")
            return records[key]["payload"]

        def prior_leaves(items,types):
            ids=set()
            for item in items:
                prior(item,types)
                ids.update(leaves[item["event_id"]])
            return ids

        def prior_type(kind):
            return {k for k,e in records.items() if e["event_type"]==kind}

        for i,(raw,e) in enumerate(zip(event_raws,parsed),1):
            key=e["event_id"];kind=e["event_type"];p=e["payload"]
            require(phase not in TERMINAL,"EVENT_AFTER_TERMINAL")
            require(e["session_raw_sha256"]==mh and e["sequence"]==i and
                    e["previous_event_raw_sha256"]==previous and key not in records,"SESSION_CHAIN_MISMATCH")
            leaf=set()
            if kind in ("cancel","abort","fail"):
                phase={"cancel":"cancelled","abort":"aborted","fail":"failed"}[kind]
            elif kind=="inspect":
                require(phase=="declared","INVALID_TRANSITION");phase="inspected"
            elif kind=="prepare":
                require(phase=="inspected" and p["procedure_ref"]==m["procedure_ref"],"INVALID_PREPARATION")
                phase="measuring"
            elif kind=="evidence":
                require(phase in ("measuring","validating"),"INVALID_EVIDENCE_PHASE")
                require(p["purpose"]==("estimation" if phase=="measuring" else "validation"),"EVIDENCE_PURPOSE_MISMATCH")
                if m["mode"]=="synthetic":require(p["origin"] not in PHYSICAL,"SYNTHETIC_PHYSICAL_ORIGIN")
                # Origin is a claim, historical or guided, never actual sensor admission.
                leaf={key}
            elif kind=="measurement":
                require(phase=="measuring","INVALID_MEASUREMENT_PHASE")
                self.validate_value(p["value"],m)
                leaf=prior_leaves(p["evidence_refs"],{"evidence"})
                origins={records[x]["payload"]["origin"] for x in leaf}
                require(p["origin"] in origins,"MEASUREMENT_ORIGIN_MISMATCH")
                if m["mode"]=="synthetic":require(p["origin"] not in PHYSICAL,"SYNTHETIC_PHYSICAL_ORIGIN")
                if p["time_ref"] is None:reasons.add("MEASUREMENT_TIME_UNQUALIFIED")
            elif kind=="begin_estimation":
                require(phase=="measuring" and bool(prior_type("evidence")),"ESTIMATION_INPUT_MISSING")
                phase="estimating"
            elif kind=="estimate":
                require(phase=="estimating","INVALID_ESTIMATE_PHASE")
                self.validate_value(p["value"],m)
                leaf=prior_leaves(p["input_refs"],{"evidence","measurement"})
                # Measurement-to-estimate scope compatibility only; arbitrary
                # multi-parameter fusion is a later typed estimator contract.
                for r in p["input_refs"]:
                    item=records[r["event_id"]]
                    if item["event_type"]=="measurement":
                        v=item["payload"]["value"]
                        require(self.compatible_values(v,p["value"]),
                                "ESTIMATE_INPUT_SCOPE_MISMATCH")
            elif kind=="correction_proposed":
                require(phase=="estimating","INVALID_CORRECTION_PHASE")
                est=prior(p["estimate_ref"],{"estimate"});leaf=leaves[p["estimate_ref"]["event_id"]].copy()
                self.validate_correction(est,p)
                # The candidate is never applied or composed here.
            elif kind=="begin_validation":
                require(phase=="estimating" and bool(prior_type("estimate")),"VALIDATION_ESTIMATE_MISSING")
                phase="validating"
            elif kind=="validation":
                require(phase=="validating" and len(reviews)<128,"INVALID_VALIDATION_PHASE")
                est=prior(p["estimate_ref"],{"estimate"})
                leaf=prior_leaves(p["evidence_refs"],{"evidence"})
                est_leaves=leaves[p["estimate_ref"]["event_id"]]
                independence="not_claimed"
                if p["method"]=="independent_reference":
                    require(leaf and all(records[x]["payload"]["purpose"]=="validation" for x in leaf),
                            "INDEPENDENT_REFERENCE_REQUIRED")
                    require(all(records[x]["payload"]["digest_interpretation"]=="raw_bytes_sha256_review" for x in leaf|est_leaves),
                            "INDEPENDENT_REFERENCE_DIGEST_UNQUALIFIED")
                    old={records[x]["payload"]["content_sha256"] for x in est_leaves}
                    new={records[x]["payload"]["content_sha256"] for x in leaf}
                    require(not old&new,"VALIDATION_REUSES_ESTIMATION_BYTES")
                    independence="disjoint_declared_bytes_only"
                    if m["mode"]!="synthetic":
                        require(any(records[x]["payload"]["origin"] in PHYSICAL for x in leaf),
                                "INDEPENDENT_PHYSICAL_ORIGIN_NOT_DECLARED")
                if p["reported_outcome"]=="pass_claim":
                    require(p["method"]=="schema_review" or bool(leaf),"PASS_CLAIM_EVIDENCE_REQUIRED")
                status="not_supplied";ch=None;rh=None
                cr=p["comparison_request"]
                if cr is not None:
                    if cr["raw_sha256"] in held_digests or any(records[x]["payload"]["content_sha256"] in held_digests for x in leaf|est_leaves):
                        if key in comparison_packets:used_comparisons.add(key)
                        status="withheld_for_review";reasons.add("COMPARISON_EVIDENCE_HOLD")
                    else:
                        require(key in comparison_packets and sha(comparison_packets[key])==cr["raw_sha256"],
                                "COMPARISON_PACKET_MISMATCH")
                        used_comparisons.add(key);raw_comp=comparison_packets[key];ch=sha(raw_comp)
                        result=met.compare(raw_comp);val=est["value"];sc=val["scope"]
                        if (sc is not None and result["basis"]=="effective_to_observed" and
                                result["reference_scope"]==sc and result["target_scope"]==sc):
                            status="recomputed_diagnostic";rh=sha(encode(result))
                            reasons.add("COMPARISON_EFFECTIVE_PROJECTION_UNVERIFIED")
                        else:
                            status="context_mismatch";reasons.add("COMPARISON_SCOPE_MISMATCH")
                reviews.append({"event_ref":event_ref(e,raw),"estimate_ref":p["estimate_ref"],
                                "method":p["method"],"reported_outcome":p["reported_outcome"],
                                "independence":independence,"comparison_status":status,
                                "comparison_request_raw_sha256":ch,"comparison_result_raw_sha256":rh})
                leaf=leaf|est_leaves
            elif kind=="record_candidate":
                require(phase=="validating","INVALID_CANDIDATE_PHASE")
                selected={r["event_id"] for r in p["estimate_refs"]}
                all_estimates=prior_type("estimate")
                require(selected==all_estimates,"CANDIDATE_ESTIMATE_SCOPE_INCOMPLETE")
                require({r["event_id"] for r in p["validation_refs"]}==prior_type("validation"),
                        "CANDIDATE_VALIDATION_SCOPE_INCOMPLETE")
                require({r["event_id"] for r in p["correction_refs"]}==prior_type("correction_proposed"),
                        "CANDIDATE_CORRECTION_SCOPE_INCOMPLETE")
                for name,kindset in (("estimate_refs",{"estimate"}),("validation_refs",{"validation"}),
                                     ("correction_refs",{"correction_proposed"})):
                    leaf|=prior_leaves(p[name],kindset)
                covered={r["estimate_ref"]["event_id"] for r in reviews}
                require(covered==selected,"CANDIDATE_VALIDATION_MISSING")
                require(not any(r["reported_outcome"]=="fail_claim" for r in reviews),"CANDIDATE_HAS_FAILED_VALIDATION")
                phase="candidate_recorded"
                candidate={"event_ref":event_ref(e,raw),**p}
            else:
                raise ValueError("UNSUPPORTED_EVENT")
            records[key]=e;refs[key]=event_ref(e,raw);leaves[key]=leaf
            previous=sha(raw);event_hashes.append(previous)

        require(set(comparison_packets)==used_comparisons,"UNDECLARED_COMPARISON_PACKET")
        if any(e["local_byte_status"]!="raw_bytes_match" or e["availability_conflict"] for e in evidence):
            reasons.add("EVIDENCE_REVIEW_INCOMPLETE")
        if any(e["local_byte_status"]=="withheld_for_review" for e in evidence):
            reasons.add("EVIDENCE_WITHHELD_REVIEW_HOLD")
        estimated={k for k,e in records.items() if e["event_type"]=="estimate"}
        independently_reviewed={r["estimate_ref"]["event_id"] for r in reviews if r["method"]=="independent_reference" and r["reported_outcome"]=="pass_claim"}
        if not estimated or independently_reviewed!=estimated:
            reasons.add("INDEPENDENT_REFERENCE_NOT_RECORDED_FOR_ALL_ESTIMATES")
        if any(r["reported_outcome"]!="pass_claim" for r in reviews):
            reasons.add("VALIDATION_REVIEW_INCOMPLETE")
        if phase not in TERMINAL:reasons.add("INCOMPLETE_SESSION_PREFIX")
        out={"schema_version":self.result_version(),"session_raw_sha256":mh,
             "event_raw_sha256":event_hashes,"declared_mode":m["mode"],"phase":phase,
             "terminal":phase in TERMINAL,"candidate":candidate,"evidence":evidence,"validation_reviews":reviews,
             "reasons":sorted(reasons),"review_status":"REVIEW_REQUIRED","authority":{k:False for k in AUTH}}
        self.v["session-review"].validate(out)
        return out
