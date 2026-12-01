#!/usr/bin/env python3
"""CAL 01E.2: exact-source scalar candidate projection; never apply."""
from decimal import Decimal, localcontext
import json
from pathlib import Path
import re
import tempfile

import review as joint

HERE=Path(__file__).resolve().parent
require,sha,decode,encode=joint.require,joint.sha,joint.decode,joint.encode
RULES=joint.ROOT/"docs/compatibility/cal-joint-correction-rules.v0.1-candidate.json"
DECIMAL=re.compile(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12})?")
AUTH=("grants_authority","source_verified","physical_identity_verified","evidence_origin_verified",
      "time_qualified","metrology_certified","applicability_verified","effective_model_verified",
      "approval_accepted","profile_committed","history_committed","actuation_enabled")
LEGACY={
    "joint.zero_offset":("kinematic_offsets_map","zero_point_offset_rad_float"),
    "joint.backlash":("kinematic_offsets_map","backlash_hysteresis_rad_float"),
    "dynamics.friction_factor":("dynamics_correction_map","friction_scale_factor_float"),
    "dynamics.damping_factor":("dynamics_correction_map","damping_scale_factor_float"),
}


def rules():
    data=joint.session.read(RULES)["families"]
    out={x["family_id"]:x for x in data}
    require(len(out)==len(data) and set(out)==set(joint.family_map()),"CORRECTION_RULE_COVERAGE")
    return out


def text(x):
    require(type(x) is Decimal and x.is_finite(),"NOMINAL_NOT_FINITE_DECIMAL")
    # Reject extreme exponents before formatting, not after allocating.
    require(x.is_zero() or -24<=x.adjusted()<=11,"DECIMAL_INTERCHANGE_RANGE")
    with localcontext() as ctx:
        ctx.prec=100
        require(x==x.quantize(Decimal("0.000000000001")),"DECIMAL_INTERCHANGE_PRECISION")
    if x==0:return "0"
    out=format(x,"f")
    if "." in out:out=out.rstrip("0").rstrip(".")
    require(DECIMAL.fullmatch(out) is not None,"DECIMAL_INTERCHANGE_RANGE")
    return out


def tokens(pointer):
    require(pointer.startswith("/") and not re.search(r"~(?![01])",pointer),"INVALID_POINTER")
    return [p.replace("~1","/").replace("~0","~") for p in pointer[1:].split("/")]


def rule_matches(rule, ref):
    pattern=tokens(rule["pattern"]);actual=tokens(ref["pointer"])
    return (rule["file"]==ref["file"] and rule["unit"]==ref["unit"]
            and len(pattern)==len(actual) and all(a=="*" or a==b for a,b in zip(pattern,actual)))


def get(doc,parts):
    for p in parts:
        require(type(doc) is dict and p in doc,"NOMINAL_POINTER_UNRESOLVED")
        doc=doc[p]
    return doc


def numeric(raw,source):
    # Core's exact conservative parser first. Parse its comment-stripped
    # source with Decimal for arithmetic, never binary64 round-trip.
    _,clean,_=source.parse_conservative(raw)
    return json.loads(clean,parse_float=Decimal,parse_int=Decimal)


def source_document(resolver, resolution, spec, file, expected_hash=None):
    """Reuse exact owner raw commitments. Dynamics lacks a Core fragment."""
    sc,source=resolver.sc,resolver.source
    path=file.removeprefix("spec/")
    report=resolution["core_review"]["source_conformance"]
    rows=[x for x in report["components"] if x["path"]==path]
    require(len(rows)==1 and rows[0]["applicability"] in ("REQUIRED","OPTIONAL") and
            rows[0]["present"],"NOMINAL_DOCUMENT_NOT_CLASSIFIED_PRESENT")
    entries=[x for x in report["source_assessment"]["raw_file_commitments"] if x["path"]==path]
    require(len(entries)==1,"NOMINAL_DOCUMENT_COMMITMENT_MISSING")
    raw=source.read_regular(spec/path,source.MAX_FILE)
    require(source.sha(raw)==entries[0]["raw_sha256"] and len(raw)==entries[0]["size_bytes"],
            "NOMINAL_DOCUMENT_COMMITMENT_MISMATCH")
    if expected_hash is not None:require(sha(raw)==expected_hash,"NOMINAL_RAW_HASH_MISMATCH")
    if path in sc.FRAGMENTS:
        require(resolver.fc.document(report,spec,path) is not None,"NOMINAL_OWNER_FRAGMENT_BLOCKED")
        status="owner_fragment_checked"
    else:
        require(path=="01_foundation/actuation_dynamics.jsonc","UNSUPPORTED_NOMINAL_DOCUMENT")
        status="raw_root_bound_narrow_field_review"
    return numeric(raw,source),status


def nominal_value(ref, rule, q, b, resolver, resolution, spec):
    doc,status=source_document(resolver,resolution,spec,ref["file"],ref["raw_sha256"])
    parts=tokens(ref["pointer"])
    key=parts[1];row=get(doc,parts[:2])
    require(type(row) is dict,"NOMINAL_ROW_SHAPE")
    a=q["actuator"];ns=rule["namespace"]
    if ns=="joint":
        require(key==q["joint_ref"],"NOMINAL_JOINT_TARGET_MISMATCH")
    else:
        require(a is not None,"NOMINAL_ACTUATOR_REQUIRED")
        slot=next(x for x in b["component_slots"] if x["slot_id"]==a["slot_id"])
        model=slot["component_model_ref"]
        if ns=="actuator_model":
            require(key==model,"NOMINAL_COMPONENT_MODEL_MISMATCH")
            if parts[0]=="actuator_model_dynamics_map":
                require(row.get("base_component_ref_str")==model,"NOMINAL_BASE_MODEL_MISMATCH")
        else:
            require(ns=="joint_dynamics" and row.get("target_joint_ref_str")==q["joint_ref"] and
                    row.get("component_model_ref_str")==model,"NOMINAL_DYNAMICS_TARGET_MISMATCH")
            # A row's map key is not an actuator identity. No aliasing.
            # Only the single-actuator/single-matching-row declared scope.
            desc,_=source_document(resolver,resolution,spec,"spec/01_foundation/description.jsonc")
            actuators=[x for x in desc["actuators_topology_map"].values()
                       if type(x) is dict and x.get("drives_joint_ref_str")==q["joint_ref"]]
            rows=[x for x in doc["joint_dynamics_map"].values() if
                  type(x) is dict and x.get("target_joint_ref_str")==q["joint_ref"] and
                  x.get("component_model_ref_str")==model]
            require(len(actuators)==1 and len(rows)==1,"AMBIGUOUS_DYNAMICS_TARGET")
    v=get(doc,parts)
    require(type(v) is Decimal,"NOMINAL_NUMERIC_SCALAR_REQUIRED")
    text(v)
    return v,status


def check_range(family,x):
    kind=joint.family_map()[family]["range"]
    ok={"signed":True,"positive":x>0,"nonnegative":x>=0,"fraction":0<=x<=1,
        "direction":x in (Decimal(-1),Decimal(1)),"integer_signed":x==x.to_integral_value()}[kind]
    require(ok,"NOMINAL_OR_CANDIDATE_RANGE")


class Reviewer:
    def __init__(self,*,core,evol,history):
        from jsonschema import Draft202012Validator
        from referencing import Registry,Resource
        self.joint=joint.Reviewer(core=core,evol=evol)
        self.sessions=joint.session.SessionReviewer(history)
        met=joint.session.read(joint.session.met.REQUEST)
        reg=Registry(retrieve=joint.session.no_fetch).with_resource(met["$id"],Resource.from_contents(met))
        self.v={}
        for n in ("joint-correction-review","joint-correction-review-result"):
            sch=joint.session.read(HERE/"schemas"/(n+".v0.1-candidate.schema.json"))
            Draft202012Validator.check_schema(sch)
            self.v[n]=Draft202012Validator(sch,registry=reg)

    def session_link(self,link,q,s,manifest_raw,event_raws,availability):
        require(s["family_id"] in LEGACY and s["kind"]=="estimated" and s["uncertainty"]=={"kind":"unknown"},
                "LEGACY_SESSION_BRIDGE_UNSUPPORTED")
        require(type(manifest_raw) is bytes and type(event_raws) in (tuple,list) and 1<=len(event_raws)<=512,
                "LEGACY_SESSION_PACKETS_REQUIRED")
        require(sha(manifest_raw)==link["manifest_raw_sha256"] and
                [sha(x) for x in event_raws]==link["event_raw_sha256"],"LEGACY_SESSION_BYTES_MISMATCH")
        sr=self.sessions.review(manifest_raw,event_raws,availability=availability)
        require(sr["phase"]=="candidate_recorded" and link["estimate_event"] in sr["candidate"]["estimate_refs"]
                and link["correction_event"] in sr["candidate"]["correction_refs"],"LEGACY_SESSION_CANDIDATE_REQUIRED")
        require(not any(e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]
                        for e in sr["evidence"]),"SESSION_EVIDENCE_WITHHELD")
        m=decode(manifest_raw);require(m["context"]==q["context"],"LEGACY_SESSION_CONTEXT_MISMATCH")
        events={e["event_id"]:e for e in map(decode,event_raws)}
        est=events[link["estimate_event"]["event_id"]]["payload"]
        corr=events[link["correction_event"]["event_id"]]["payload"]
        v=est["value"];x=v["quantity"];cv=corr["candidate_value"]
        section,field=LEGACY[s["family_id"]]
        p="/"+section+"/"+q["joint_ref"]+"/"+field
        require(v["scope"] is not None and v["family_id"]==s["family_id"] and
                v["parameter_ref"]==p and v["component_ref"]==q["joint_ref"] and
                x["kind"]=="scalar" and cv==x and x["unit"]==s["unit"] and
                x["frame_ref"]==q["joint_coordinate"]["frame_ref"] and
                Decimal(x["value"])==Decimal(s["value"]) and v["uncertainty"]==s["uncertainty"] and
                corr["estimate_ref"]==link["estimate_event"] and corr["operation"]==rules()[s["family_id"]]["legacy_session_operation"],
                "LEGACY_SESSION_VALUE_OR_OPERATION_MISMATCH")
        require(s["method_ref"]==est["algorithm_ref"],"LEGACY_SESSION_METHOD_MISMATCH")
        ids=set()
        for r in est["input_refs"]:
            e=events[r["event_id"]]
            if e["event_type"]=="measurement":
                ids.update(i["event_id"] for i in e["payload"]["evidence_refs"])
            else:ids.add(e["event_id"])
        rows=[events[k]["payload"] for k in ids]
        require(all(e["digest_interpretation"]=="raw_bytes_sha256_review" for e in rows),
                "LEGACY_SESSION_EVIDENCE_DOMAIN_UNQUALIFIED")
        refs={(e["source_ref"],e["content_sha256"]) for e in rows}
        require(refs=={(e["ref"],e["raw_sha256"]) for e in s["evidence_refs"]},"LEGACY_SESSION_EVIDENCE_MISMATCH")
        return sha(encode(sr))

    def review(self, request_raw, model_raw, as_built_raw, *, bundle, source_profile_raw,
               manifest_raw=None,event_raws=(),availability=()):
        require(type(event_raws) in (list,tuple) and len(event_raws)<=512 and
                type(availability) in (list,tuple) and len(availability)<=128,"PACKET_LIMIT")
        inputs=[request_raw,model_raw,as_built_raw,source_profile_raw,*event_raws,*availability]
        if manifest_raw is not None:inputs.append(manifest_raw)
        require(all(type(x) is bytes and 0<len(x)<=joint.app.LIMIT for x in inputs) and
                sum(map(len,inputs))<=joint.app.TOTAL,"PACKET_LIMIT")
        r=decode(request_raw);self.v["joint-correction-review"].validate(r)
        require((sha(model_raw),sha(as_built_raw),sha(source_profile_raw))==
                (r["joint_model_raw_sha256"],r["as_built_raw_sha256"],r["source_profile_raw_sha256"]),"REVIEW_PACKET_PIN")
        q=decode(model_raw);b=decode(as_built_raw)
        self.joint.v["joint-actuator-parameter-model"].validate(q)
        require(r["sample_index"]<len(q["samples"]),"SAMPLE_INDEX")
        s=q["samples"][r["sample_index"]];family=s["family_id"];rule=rules()[family]
        require(family==r["family_id"] and r["operation"] in rule["operations"],"CORRECTION_FAMILY_OR_OPERATION")
        op=r["operation"];target=r["target_family_id"];ref=r["nominal"]
        if op=="record_only":
            require(target is None and ref is None,"RECORD_ONLY_HAS_NOMINAL_TARGET")
        else:
            require(s["kind"]!="historical_declaration" and target in rule["target_families"] and ref is not None,
                    "CORRECTION_TARGET_OR_SAMPLE_KIND")
            require(s["coordinate_ref"]==ref["coordinate_ref"],"CORRECTION_COORDINATE_MISMATCH")
            candidates=[v for v in rules()[target]["nominal_rules"] if rule_matches(v,ref)]
            require(len(candidates)==1,"NOMINAL_RULE_NOT_SUPPORTED")
            f=joint.family_map()[target]
            coordinate=q["actuator"]["coordinate"] if f["domain"]=="actuator" and q["actuator"] is not None else q["joint_coordinate"]
            # Every current nominal physical rule is angular, except electrical
            # resistance/inductance whose units are independent of axis kind.
            require(f["units"][coordinate["kind"]]==ref["unit"] and
                    (coordinate["kind"]=="angular" or target in ("actuator.phase_resistance","actuator.phase_inductance")),
                    "NOMINAL_UNIT_OR_COORDINATE_KIND")
            require((op=="multiplicative_factor" and s["unit"]=="1") or
                    (op!="multiplicative_factor" and s["unit"]==ref["unit"]),"OPERAND_UNIT_MISMATCH")
        link=r["legacy_session"]
        if link is None:
            require(manifest_raw is None and not event_raws and not availability,"UNDECLARED_SESSION_PACKET")
            session_digest=None
        else:
            require(op=="record_only" or op==rule["legacy_session_operation"],"LEGACY_CORRECTION_OPERATION_NOT_PRESERVED")
            session_digest=self.session_link(link,q,s,manifest_raw,event_raws,availability)
        reasons={"PHYSICAL_AUTHORITY_AND_APPLICABILITY_UNVERIFIED","NO_ACCEPTED_EFFECTIVE_VALUE_OR_PROFILE",
                 "NO_UNCERTAINTY_PROPAGATION","INTERPRETATION_METHOD_AND_EVIDENCE_UNRESOLVED"}
        if link is None:reasons.add("TYPED_SESSION_BINDING_NOT_SUPPLIED")
        else:reasons.add("LEGACY_SESSION_METADATA_ONLY")
        projection=None;status="record_only"
        resolver=self.joint.resolver
        with tempfile.TemporaryDirectory(prefix="cal-correction-review-") as tmp:
            spec=resolver.source.snapshot_spec(bundle,tmp)
            jr=self.joint.review(model_raw,as_built_raw,bundle=spec,source_profile_raw=source_profile_raw)
            require(all(v is False for v in jr["authority"].values()),"JOINT_REVIEW_AUTHORITY")
            if jr["source_status"]!="exact_declared_root_and_joint":
                status="source_unresolved";reasons.add("SOURCE_UNRESOLVED")
            elif op!="record_only":
                if q["actuator"] is not None and jr["scope_status"]!="joint_and_actuator_declarations_linked":
                    status="source_unresolved";reasons.add("ACTUATOR_CATALOG_UNRESOLVED")
                else:
                    resolution=resolver.resolve(spec,source_profile_raw,b,catalog_slots=() if q["actuator"] is None else (q["actuator"]["slot_id"],))
                    require(sha(encode(resolution))==jr["source_resolution_sha256"],"OWNER_RESOLUTION_CHANGED")
                    n,fragment=nominal_value(ref,candidates[0],q,b,resolver,resolution,spec)
                    with localcontext() as ctx:
                        ctx.prec=100
                        v=Decimal(s["value"]);check_range(target,n)
                        if op=="absolute_override":operand=v;value=v;semantic="absolute_sample"
                        elif op=="additive_delta":operand=v-n;value=n+operand;semantic="derived_sample_minus_nominal"
                        else:operand=v;value=n*v;semantic="declared_factor"
                        check_range(target,value)
                        projection={"nominal_ref":ref,"nominal_value":text(n),"operand_value":text(operand),
                            "operand_unit":s["unit"],"candidate_value":text(value),"candidate_unit":ref["unit"],
                            "coordinate_ref":ref["coordinate_ref"],"operand_semantics":semantic,
                            "uncertainty":{"kind":"unknown"},"nominal_fragment_status":fragment}
                    status="candidate_projection"
                    if fragment=="raw_root_bound_narrow_field_review":reasons.add("DYNAMICS_FULL_FRAGMENT_NOT_DEFINED")
            else:reasons.add("NO_NUMERIC_PROJECTION_FOR_RECORD_ONLY")
        if "OWNER_SOURCE_REVIEW_GAPS_RETAINED" in jr["reasons"]:reasons.add("OWNER_SOURCE_REVIEW_GAPS_RETAINED")
        out={"schema_version":"cal.joint-correction-review-result.v0.1-candidate",
             "request_raw_sha256":sha(request_raw),"joint_model_raw_sha256":sha(model_raw),
             "joint_model_review_sha256":sha(encode(jr)),"as_built_raw_sha256":sha(as_built_raw),
             "source_profile_raw_sha256":sha(source_profile_raw),"source_resolution_sha256":jr["source_resolution_sha256"],
             "family_id":family,"sample_index":r["sample_index"],"sample_kind":s["kind"],"sample_value":s["value"],
             "sample_unit":s["unit"],"target_family_id":target,"operation":op,
             "legacy_session_review_sha256":session_digest,"legacy_session_status":"not_supplied" if link is None else "exact_candidate_metadata_link",
             "projection":projection,"status":status,"review_status":"REVIEW_REQUIRED","reasons":sorted(reasons),
             "authority":{k:False for k in AUTH}}
        self.v["joint-correction-review-result"].validate(out)
        return out
