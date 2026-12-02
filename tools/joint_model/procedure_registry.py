#!/usr/bin/env python3
"""CAL 01E.3A: immutable procedure selection and supplied metadata review only."""
from pathlib import Path
from jsonschema import Draft202012Validator

import typed_session as typed

joint=typed.joint
session=typed.session
require,sha,decode,encode=typed.require,typed.sha,typed.decode,typed.encode
HERE=Path(__file__).resolve().parent
REGISTRY=joint.ROOT/"docs/compatibility/cal-guided-procedures.v0.1-candidate.json"
AUTH=("grants_authority","source_verified","historical_subject_verified","physical_identity_verified",
      "evidence_origin_verified","time_qualified","availability_verified","procedure_execution_enabled",
      "physical_execution_authorized","metrology_certified","applicability_verified","safe_limits_verified",
      "native_encoder_resolution_verified","approval_accepted","profile_committed","actuation_enabled")


def validator(name):
    schema=session.read(HERE/"schemas"/(name+".v0.1-candidate.schema.json"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


class Registry:
    def __init__(self):
        self.raw=REGISTRY.read_bytes()
        doc=decode(self.raw)
        validator("guided-procedure-registry").validate(doc)
        self.roles={x["role"]:x for x in doc["roles"]}
        self.procedures={x["procedure_id"]:x for x in doc["procedures"]}
        require(len(self.roles)==len(doc["roles"]) and len(self.procedures)==len(doc["procedures"]),
                "PROCEDURE_REGISTRY_DUPLICATE_ID")
        all_families=[k for p in self.procedures.values() for k in p["output_families"]]
        require(len(all_families)==len(set(all_families)) and set(all_families)==set(joint.family_map()),
                "PROCEDURE_FAMILY_COVERAGE")
        rule=typed.correction.rules()
        for p in self.procedures.values():
            allowed=set(p["allowed_evidence_roles"])
            e=set(p["required_estimation_roles"]);v=set(p["required_validation_roles"])
            require(e|v<=allowed and all(self.roles[x]["purpose"]=="estimation" for x in e)
                    and all(self.roles[x]["purpose"]=="validation" for x in v),"PROCEDURE_ROLE_POLICY")
            require((p["required_validation_method"]=="independent_reference")==("independent_reference" in v),
                    "PROCEDURE_VALIDATION_POLICY")
            if p["acquisition_class"]=="offline_metadata_only":
                require(all(rule[k]["operations"]==["record_only"] for k in p["output_families"]),
                        "OFFLINE_PROCEDURE_PROJECTION")
        self.digest=sha(self.raw)

    def reference(self,procedure_id):
        require(procedure_id in self.procedures,"UNKNOWN_PROCEDURE")
        return {"ref":"cal-procedure:"+procedure_id,"raw_sha256":self.digest}


def roles_for(ids,assigned):
    return {assigned[k] for k in ids if k in assigned}


def conflicting_digests(ids,assigned,required,events):
    # Distinct declared bytes are not proof of independent sources, but the
    # same bytes cannot fill two different required estimation roles by alias.
    seen={}
    for k in ids:
        role=assigned.get(k)
        if role in required:
            h=events[k]["payload"]["content_sha256"]
            seen.setdefault(h,set()).add(role)
    return any(len(v)>1 for v in seen.values())


class Reviewer:
    """Registry review only: accepts no evidence content, correction packets,
    executable steps, permission, device handles or external readers.
    """
    def __init__(self,*,core,evol,history):
        self.typed=typed.Reviewer(core=core,evol=evol,history=history)
        self.registry=Registry()
        self.req=validator("procedure-session-binding")
        self.res=validator("procedure-session-review")

    def review(self,binding_raw,manifest_raw,event_raws,model_raw,as_built_raw,*,bundle,
               source_profile_raw,availability=()):
        require(type(event_raws) in (tuple,list) and len(event_raws)<=512 and
                type(availability) in (tuple,list) and len(availability)<=128,"PROCEDURE_PACKET_LIMIT")
        inputs=[binding_raw,manifest_raw,model_raw,as_built_raw,source_profile_raw,*event_raws,*availability]
        require(all(type(x) is bytes and 0<len(x)<=session.LIMIT for x in inputs)
                and sum(map(len,inputs))<=session.TOTAL,"PROCEDURE_PACKET_LIMIT")
        b=decode(binding_raw);self.req.validate(b)
        require(b["registry_raw_sha256"]==self.registry.digest and
                b["manifest_raw_sha256"]==sha(manifest_raw) and
                b["event_raw_sha256"]==[sha(x) for x in event_raws],"PROCEDURE_BINDING_PIN")
        p=self.registry.procedures[b["procedure_id"]]
        m=decode(manifest_raw);self.typed.v["session-manifest"].validate(m)
        require(m["procedure_ref"]==self.registry.reference(p["procedure_id"]) and
                m["procedure_version"]==p["version"] and m["mode"] in p["session_modes"],
                "PROCEDURE_MANIFEST_MISMATCH")
        records={};refs={};entries=[];declarations=[]
        for raw in event_raws:
            e=decode(raw);self.typed.v["session-event"].validate(e)
            k=e["event_id"];require(k not in records,"PROCEDURE_EVENT_ID_CONFLICT")
            records[k]=e;refs[k]=session.event_ref(e,raw)
            v=e["payload"]
            if e["event_type"] in ("measurement","estimate"):
                require(v["value"]["family_id"] in p["output_families"],"PROCEDURE_FAMILY_OUT_OF_SCOPE")
            if e["event_type"]=="evidence":
                require(v["digest_interpretation"]=="raw_bytes_sha256_review","PROCEDURE_EVIDENCE_DOMAIN")
                entries.append({"id":k,"source_ref":v["source_ref"],"content_sha256":v["content_sha256"],"origin":v["origin"]})
                declarations.append({"evidence_id":k,"source_ref":v["source_ref"],"content_sha256":v["content_sha256"],
                                     "digest_interpretation":v["digest_interpretation"]})
        ids={e["id"] for e in entries}
        require(len(ids)<=128,"PROCEDURE_EVIDENCE_LIMIT")
        # Supplied metadata only. Reuse actual Core-D availability / CAL
        # digest-alias holds. No selected raw evidence packets are read.
        availability_review=joint.app.review_evidence_entries(self.typed.corrector.sessions.temporal,
            entries,declarations,ids,{},availability)
        held={e["content_sha256"] for e in availability_review if
              e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]}
        require(not held&{sha(binding_raw),self.registry.digest,sha(manifest_raw),sha(model_raw),
                         sha(as_built_raw),sha(source_profile_raw),*(sha(x) for x in event_raws)},
                "PROCEDURE_METADATA_WITHHELD")
        model=decode(model_raw);self.typed.joint.v["joint-actuator-parameter-model"].validate(model)
        for k in p["required_context"]:
            if k=="independent_transmission":
                require(model["transmission"] is not None and
                        model["transmission"]["kind"]=="independent_single_axis","PROCEDURE_CONTEXT_MISSING")
            else:
                require(model[k] is not None,"PROCEDURE_CONTEXT_MISSING")
        assigned={}
        for a in b["evidence_roles"]:
            k=a["evidence_event"]["event_id"];role=a["role"]
            require(k in ids and refs[k]==a["evidence_event"] and k not in assigned,
                    "PROCEDURE_EVIDENCE_ROLE_REF")
            r=self.registry.roles[role];e=records[k]["payload"]
            require(role in p["allowed_evidence_roles"] and r["purpose"]==e["purpose"] and
                    e["origin"] in r["origins"],"PROCEDURE_EVIDENCE_ROLE_MISMATCH")
            assigned[k]=role
        # Actual typed reviewer checks exact model / source / chain / lifecycle,
        # range/units, evidence independence and correction operation. This
        # procedure layer never accepts a correction request packet or
        # computes an effective value, even for complete declared coverage.
        sr=self.typed.review(manifest_raw,event_raws,model_raw,as_built_raw,bundle=bundle,
                             source_profile_raw=source_profile_raw,availability=availability)
        require(all(v is False for v in sr["authority"].values()),"PROCEDURE_OWNER_AUTHORITY_OVERCLAIM")
        rows=[]
        for estimate in sr["estimates"]:
            ek=estimate["estimate_event"]["event_id"]
            eids={x["event_id"] for x in estimate["evidence_event_refs"]}
            required=set(p["required_estimation_roles"])
            ev_missing=required-roles_for(eids,assigned)
            vreq=set(p["required_validation_roles"])
            # A single validation event must cover the selected estimate and
            # all required validation roles. No aggregate across other estimates.
            matches=[e["payload"] for e in records.values() if e["event_type"]=="validation" and
                     e["payload"]["estimate_ref"]==estimate["estimate_event"] and
                     e["payload"]["method"]==p["required_validation_method"] and
                     e["payload"]["reported_outcome"]=="pass_claim"]
            gaps=[vreq-roles_for({x["event_id"] for x in v["evidence_refs"]},assigned) for v in matches]
            missing=min(gaps,key=lambda x:(len(x),sorted(x))) if gaps else vreq
            rows.append({"estimate_event":estimate["estimate_event"],"family_id":estimate["family_id"],
                         "missing_estimation_roles":sorted(ev_missing),"validation_method_declared":bool(matches),
                         "missing_validation_roles":sorted(missing),
                         "role_digest_conflict":conflicting_digests(eids,assigned,required,records)})
        unassigned=[refs[k] for k in sorted(ids-set(assigned))]
        reasons={"PHYSICAL_PROCEDURE_NOT_AUTHORIZED","ROLE_LABELS_NOT_ORIGIN_OR_REFERENCE_PROOF",
                 "OWNER_QUALIFICATION_AND_METROLOGY_REQUIRED","NO_PROJECTION_OR_APPLICATION"}
        if held:
            coverage="withheld_for_review";reasons.add("SUPPLIED_EVIDENCE_HOLD")
        elif sr["source_status"]!="exact_declared_root_and_joint":
            coverage="source_unresolved";reasons.add("SOURCE_REVIEW_INCOMPLETE")
        elif sr["phase"]!="candidate_recorded":
            coverage="inspection_or_prefix_only"
        elif not rows or unassigned or any(r["missing_estimation_roles"] or r["missing_validation_roles"] or
                                         not r["validation_method_declared"] or r["role_digest_conflict"] for r in rows):
            coverage="incomplete_declared_coverage";reasons.add("PROCEDURE_DECLARED_ROLE_COVERAGE_INCOMPLETE")
        else:
            coverage="declared_role_coverage_only"
        out={"schema_version":"cal.procedure-session-review.v0.1-candidate","binding_raw_sha256":sha(binding_raw),
             "registry_raw_sha256":self.registry.digest,"procedure_id":p["procedure_id"],
             "manifest_raw_sha256":sha(manifest_raw),"event_raw_sha256":b["event_raw_sha256"],
             "typed_session_review_sha256":sha(encode(sr)),"phase":sr["phase"],"source_status":sr["source_status"],
             "acquisition_class":p["acquisition_class"],"physical_execution":"HOLD","coverage_status":coverage,
             "unassigned_evidence":unassigned,"estimates":rows,"review_status":"REVIEW_REQUIRED",
             "reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.res.validate(out)
        return out
