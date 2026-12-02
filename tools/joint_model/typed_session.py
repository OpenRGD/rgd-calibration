#!/usr/bin/env python3
"""CAL 01E.2B versioned joint sessions; offline candidate only."""
from copy import deepcopy
from pathlib import Path
import tempfile

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

import correction as correction
joint=correction.joint
session=joint.session
require,sha,decode,encode=joint.require,joint.sha,joint.decode,joint.encode
ROOT=joint.ROOT
HERE=Path(__file__).resolve().parent
UNITS=ROOT/"docs/compatibility/cal-shared-units.v0.1-candidate.json"
UNIT_SCHEMA=UNITS.with_name("cal-shared-units.v0.1-candidate.schema.json")
AUTH=("grants_authority","source_verified","physical_identity_verified","evidence_origin_verified",
      "time_qualified","metrology_certified","applicability_verified","effective_model_verified",
      "approval_accepted","profile_committed","history_committed","actuation_enabled")


def unit_registry():
    raw=UNITS.read_bytes()
    doc=decode(raw)
    Draft202012Validator(session.read(UNIT_SCHEMA)).validate(doc)
    old=session.read(session.met.REQUEST)["$defs"]["Quantity"]["oneOf"][0]["properties"]["unit"]["enum"]
    new=session.read(HERE/"schemas/joint-actuator-parameter-model.v0.1-candidate.schema.json")[
        "properties"]["samples"]["items"]["properties"]["unit"]["enum"]
    rows={r["symbol"]:r for r in doc["units"]}
    require(len(rows)==len(doc["units"]) and set(rows)==set(old)|set(new),"UNIT_REGISTRY_COVERAGE")
    require(all(r["legacy_metrology"]==(k in old) and r["joint_scalar"]==(k in new)
                for k,r in rows.items()),"UNIT_REGISTRY_DOMAIN_MISMATCH")
    return raw,rows


def validators():
    # Resolve exact local schema resources only, including unchanged v0.1
    # payload definitions. No network or arbitrary caller-selected registry.
    names=("session-manifest","session-event","session-review")
    old=[session.read(session.HERE/"schemas"/(n+".v0.1-candidate.schema.json")) for n in names]
    met=session.read(session.met.REQUEST)
    cr=session.read(HERE/"schemas/joint-correction-review-result.v0.1-candidate.schema.json")
    reg=Registry(retrieve=session.no_fetch).with_resources(
        (x["$id"],Resource.from_contents(x)) for x in [met,cr,*old])
    out={}
    for key,name in (("session-manifest","manifest"),("session-event","event"),
                     ("session-review","lifecycle-review"),("result","review")):
        s=session.read(HERE/"schemas"/("joint-session-"+name+".v0.2-candidate.schema.json"))
        Draft202012Validator.check_schema(s)
        out[key]=Draft202012Validator(s,registry=reg)
    return out


def coordinate(model,value):
    q=model["joint_coordinate"]
    a=model["actuator"]
    coords={q["ref"]:q}
    if a is not None:coords[a["coordinate"]["ref"]]=a["coordinate"]
    c=coords.get(value["coordinate_ref"])
    require(c is not None and c["frame_ref"]==value["frame_ref"],"JOINT_SESSION_FRAME_MISMATCH")
    return c


def bare_sample(value):
    return {k:v for k,v in value.items() if k!="frame_ref"}


def validate_value(model,value,units):
    require(value["unit"] in units and units[value["unit"]]["joint_scalar"],"JOINT_SESSION_UNIT_UNKNOWN")
    coordinate(model,value)
    # Reuse actual 01E.1 family, units, range and encoder/transmission rules.
    q=deepcopy(model);q["samples"]=[bare_sample(value)]
    joint.check_samples(q)


def evidence_ids(estimate,records):
    """Exact transitive estimation evidence closure after lifecycle validation."""
    ids=set()
    for r in estimate["input_refs"]:
        e=records[r["event_id"]]
        if e["event_type"]=="measurement":
            ids.update(x["event_id"] for x in e["payload"]["evidence_refs"])
        else:
            require(e["event_type"]=="evidence","ESTIMATION_EVIDENCE_REQUIRED")
            ids.add(e["event_id"])
    require(bool(ids),"ESTIMATION_EVIDENCE_REQUIRED")
    return ids


def derive_sample(estimate,records):
    """Stable local candidate sample; never a new evidence or source claim."""
    value=bare_sample(estimate["value"])
    ids=evidence_ids(estimate,records)
    items=[records[k]["payload"] for k in ids]
    require(all(e["digest_interpretation"]=="raw_bytes_sha256_review" for e in items),
            "JOINT_SESSION_EVIDENCE_DOMAIN_UNQUALIFIED")
    pairs=sorted({(e["source_ref"],e["content_sha256"]) for e in items})
    require(len(pairs)<=32,"JOINT_SAMPLE_EVIDENCE_LIMIT")
    return {**value,"kind":"estimated","method_ref":estimate["algorithm_ref"],
            "evidence_refs":[{"ref":r,"raw_sha256":h} for r,h in pairs]}


def derive_model(model,estimate,records):
    q=deepcopy(model);q["samples"]=[derive_sample(estimate,records)]
    # Same existing CAL local sorted JSON encoding; not a new normative hash.
    return encode(q)


class JointChain(session.SessionReviewer):
    """New wire profile, same exact event lifecycle/evidence engine."""
    def __init__(self,history,model,units):
        super().__init__(history)
        self.model=model
        self.units=units
        self.v=validators()

    def validate_value(self,value,manifest):
        require(manifest["context"]==self.model["context"],"JOINT_SESSION_CONTEXT_MISMATCH")
        validate_value(self.model,value,self.units)

    def compatible_values(self,a,b):
        return all(a[k]==b[k] for k in ("family_id","coordinate_ref","frame_ref","unit"))

    def validate_correction(self,estimate,payload):
        require(payload["operation"] in correction.rules()[estimate["value"]["family_id"]]["operations"],
                "JOINT_SESSION_CORRECTION_OPERATION")

    def result_version(self):
        return "cal.joint-session-lifecycle-review.v0.2-candidate"


class Reviewer:
    def __init__(self,*,core,evol,history):
        self.corrector=correction.Reviewer(core=core,evol=evol,history=history)
        self.joint=self.corrector.joint
        self.history=history
        self.v=validators()
        self.units_raw,self.units=unit_registry()

    def review(self,manifest_raw,event_raws,model_raw,as_built_raw,*,bundle,source_profile_raw,
               evidence_packets=None,availability=(),correction_packets=None):
        evidence_packets={} if evidence_packets is None else evidence_packets
        correction_packets={} if correction_packets is None else correction_packets
        require(type(event_raws) in (tuple,list) and len(event_raws)<=512 and
                type(availability) in (tuple,list) and len(availability)<=128 and
                type(evidence_packets) is dict and len(evidence_packets)<=128 and
                type(correction_packets) is dict and len(correction_packets)<=27,"JOINT_SESSION_PACKET_LIMIT")
        inputs=[manifest_raw,model_raw,as_built_raw,source_profile_raw,*event_raws,*availability,
                *evidence_packets.values(),*correction_packets.values()]
        require(all(type(x) is bytes and 0<len(x)<=session.LIMIT for x in inputs) and
                sum(map(len,inputs))<=session.TOTAL,"JOINT_SESSION_PACKET_LIMIT")
        m=decode(manifest_raw);self.v["session-manifest"].validate(m)
        require((sha(model_raw),sha(as_built_raw),sha(source_profile_raw),sha(self.units_raw))==
                (m["joint_model_raw_sha256"],m["as_built_raw_sha256"],m["source_profile_raw_sha256"],
                 m["unit_registry_raw_sha256"]),"JOINT_SESSION_INPUT_PIN")
        # Preflight already admitted event metadata with the existing evidence
        # helper, before decoding the selected model or any correction packet.
        parsed=[decode(x) for x in event_raws]
        entries=[];decl=[]
        for e in parsed:
            self.v["session-event"].validate(e)
            if e["event_type"]!="evidence":continue
            p=e["payload"];k=e["event_id"]
            require(p["digest_interpretation"]=="raw_bytes_sha256_review","JOINT_SESSION_EVIDENCE_DOMAIN_UNQUALIFIED")
            entries.append({"id":k,"source_ref":p["source_ref"],"content_sha256":p["content_sha256"],"origin":p["origin"]})
            decl.append({"evidence_id":k,"source_ref":p["source_ref"],"content_sha256":p["content_sha256"],
                         "digest_interpretation":p["digest_interpretation"]})
        ids={x["id"] for x in entries}
        require(len(ids)==len(entries)<=128,"JOINT_SESSION_EVIDENCE_LIMIT")
        e0=joint.app.review_evidence_entries(self.corrector.sessions.temporal,entries,decl,ids,{},availability)
        held={e["content_sha256"] for e in e0 if
              e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]}
        require(not held&{sha(model_raw),sha(manifest_raw),sha(self.units_raw),*(sha(x) for x in event_raws)},
                "JOINT_SESSION_METADATA_WITHHELD")
        model=decode(model_raw);self.joint.v["joint-actuator-parameter-model"].validate(model)
        require(model["samples"]==[],"JOINT_SESSION_TEMPLATE_NOT_EMPTY")
        require(model["context"]==m["context"],"JOINT_SESSION_CONTEXT_MISMATCH")
        joint.check_samples(model)
        chain=JointChain(self.history,model,self.units)
        life=chain.review(manifest_raw,event_raws,evidence_packets=evidence_packets,availability=availability)
        require(all(x is False for x in life["authority"].values()),"JOINT_SESSION_AUTHORITY_OVERCLAIM")
        records={e["event_id"]:e for e in parsed}
        refs={e["event_id"]:session.event_ref(e,r) for e,r in zip(parsed,event_raws)}
        estimates={};sample_set=[];estimate_rows=[];correction_rows=[]
        corrections=[e for e in parsed if e["event_type"]=="correction_proposed"]
        require(set(correction_packets)<={e["event_id"] for e in corrections},"UNDECLARED_CORRECTION_PACKET")
        for e in parsed:
            if e["event_type"]!="estimate":continue
            k=e["event_id"];p=e["payload"]
            s=derive_sample(p,records);sample_set.append(s)
            derived=derive_model(model,p,records)
            self.joint.v["joint-actuator-parameter-model"].validate(decode(derived))
            estimates[k]=derived
            v=p["value"]
            estimate_rows.append({"estimate_event":refs[k],"family_id":v["family_id"],"unit":v["unit"],
                "coordinate_ref":v["coordinate_ref"],"frame_ref":v["frame_ref"],"derived_model_sha256":sha(derived),
                "evidence_event_refs":[refs[x] for x in sorted(evidence_ids(p,records))]})
        # At most one estimate per family in a scoped session; range pairs
        # checked together. Repeated raw observations can remain measurements.
        q=deepcopy(model);q["samples"]=sample_set
        self.joint.v["joint-actuator-parameter-model"].validate(q)
        joint.check_samples(q)
        require(len({x["payload"]["estimate_ref"]["event_id"] for x in corrections})==len(corrections)<=27,
                "JOINT_SESSION_DUPLICATE_CORRECTION")
        reasons=set(life["reasons"])|{"UNIT_REGISTRY_CORE_ADOPTION_PENDING",
                "JOINT_SESSION_CONSUMER_ADOPTION_PENDING","NO_ACCEPTED_EFFECTIVE_VALUE_OR_PROFILE",
                "COMPOUND_COMPARISON_NOT_DEFINED"}
        jr=None;source_status="withheld_for_review" if held else "unresolved"
        targets=set()
        # Any supplied hold in this bounded session conservatively stops source
        # and correction review. A prefix/cancelled/failed session never
        # projects a correction. No artifact resolution or vault access.
        if held:
            reasons.add("JOINT_SESSION_DEPENDENCY_WITHHELD")
        with tempfile.TemporaryDirectory(prefix="cal-typed-session-") as tmp:
            spec=None
            if not held:
                spec=self.joint.resolver.source.snapshot_spec(bundle,tmp)
                jr=self.joint.review(model_raw,as_built_raw,bundle=spec,source_profile_raw=source_profile_raw)
                source_status=jr["source_status"]
                require(all(x is False for x in jr["authority"].values()),"JOINT_MODEL_AUTHORITY_OVERCLAIM")
            for e in corrections:
                k=e["event_id"];p=e["payload"];ek=p["estimate_ref"]["event_id"]
                row={"event_ref":refs[k],"estimate_event":p["estimate_ref"],"operation":p["operation"],
                     "correction_request_ref":p["correction_request_ref"],"status":"not_supplied",
                     "correction_result_sha256":None,"candidate_review":None}
                if held:
                    row["status"]="withheld_for_review"
                elif life["phase"]!="candidate_recorded":
                    row["status"]="not_terminal_candidate"
                elif source_status!="exact_declared_root_and_joint":
                    row["status"]="source_unresolved"
                elif k in correction_packets:
                    raw=correction_packets[k]
                    require(sha(raw)==p["correction_request_ref"]["raw_sha256"],"JOINT_SESSION_CORRECTION_PIN")
                    req=decode(raw);self.corrector.v["joint-correction-review"].validate(req)
                    derived=estimates[ek]
                    require(req["joint_model_raw_sha256"]==sha(derived) and req["sample_index"]==0 and
                            req["family_id"]==records[ek]["payload"]["value"]["family_id"] and
                            req["operation"]==p["operation"] and req["legacy_session"] is None and
                            req["as_built_raw_sha256"]==m["as_built_raw_sha256"] and
                            req["source_profile_raw_sha256"]==m["source_profile_raw_sha256"],
                            "JOINT_SESSION_CORRECTION_CONTEXT")
                    # Different families (e.g. damping and damping factor)
                    # cannot target the same nominal semantic coefficient.
                    if req["target_family_id"] is not None:
                        target=req["target_family_id"]
                        require(target not in targets,"JOINT_SESSION_COMPETING_CORRECTIONS")
                        targets.add(target)
                    result=self.corrector.review(raw,derived,as_built_raw,bundle=spec,
                                                  source_profile_raw=source_profile_raw)
                    require(all(x is False for x in result["authority"].values()) and
                            result["source_resolution_sha256"]==jr["source_resolution_sha256"],
                            "JOINT_SESSION_CORRECTION_OWNER_MISMATCH")
                    row.update(status="recomputed_candidate",correction_result_sha256=sha(encode(result)),
                               candidate_review=result)
                correction_rows.append(row)
        if any(x["status"]!="recomputed_candidate" for x in correction_rows):
            reasons.add("CORRECTION_REVIEW_INCOMPLETE")
        if source_status!="exact_declared_root_and_joint":reasons.add("SOURCE_REVIEW_INCOMPLETE")
        out={"schema_version":"cal.joint-session-review.v0.2-candidate","session_raw_sha256":sha(manifest_raw),
             "event_raw_sha256":[sha(x) for x in event_raws],"joint_model_raw_sha256":sha(model_raw),
             "as_built_raw_sha256":sha(as_built_raw),"source_profile_raw_sha256":sha(source_profile_raw),
             "unit_registry_raw_sha256":sha(self.units_raw),"joint_model_review_sha256":None if jr is None else sha(encode(jr)),
             "source_status":source_status,"lifecycle_review_sha256":sha(encode(life)),"phase":life["phase"],"terminal":life["terminal"],
             "estimates":estimate_rows,"corrections":correction_rows,"review_status":"REVIEW_REQUIRED",
             "reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.v["result"].validate(out)
        return out
