#!/usr/bin/env python3
"""Offline joint/actuator metrology model; no calibration application or device IO."""
from decimal import Decimal
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
CORE_PIN="06fd57f37b7dd810734873608e694e105258e0e0"
EVOL_PIN="74256e7b4e675f437d79a011a5ea04fd441aec01"
REGISTRY=ROOT/"docs/compatibility/cal-joint-actuator-families.v0.1-candidate.json"
AUTH=("grants_authority","source_verified","physical_identity_verified","encoder_binding_verified",
      "transmission_verified","metrology_certified","applicability_verified","safe_limits_verified",
      "profile_committed","actuation_enabled")


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


session=load("cal_joint_session",ROOT/"tools/sessions/session.py")
app=session.app
require,sha,decode,encode=app.require,app.sha,app.decode,app.encode


def schemas():
    from jsonschema import Draft202012Validator
    from referencing import Registry,Resource
    met=session.read(session.met.REQUEST)
    reg=Registry(retrieve=session.no_fetch).with_resource(met["$id"],Resource.from_contents(met))
    result={}
    for n in ("joint-actuator-parameter-model","joint-actuator-parameter-review"):
        s=session.read(HERE/"schemas"/(n+".v0.1-candidate.schema.json"))
        Draft202012Validator.check_schema(s)
        result[n]=Draft202012Validator(s,registry=reg)
    return result


def family_map():
    rows=session.read(REGISTRY)["families"]
    out={x["id"]:x for x in rows}
    require(len(out)==len(rows),"DUPLICATE_FAMILY")
    return out


def check_samples(q):
    """Validate semantics of declared scalar parameters, not their accuracy.

    Same 01C bounded Decimal; compound units proposed only for this family.
    No conversion of quantities, no generic scalar comparison or command.
    """
    joint=q["joint_coordinate"];a=q["actuator"];e=q["encoder"];t=q["transmission"]
    require(joint["kind"]==("linear" if q["joint_kind"]=="PRISMATIC" else "angular"),"JOINT_COORDINATE_KIND")
    coords={joint["ref"]:joint}
    if a is not None:
        ac=a["coordinate"]
        require(ac["ref"]!=joint["ref"],"INPUT_OUTPUT_COORDINATES_NOT_DISTINCT")
        coords[ac["ref"]]=ac
    if e is not None:
        require(e["sensed_coordinate_ref"] in coords,"ENCODER_COORDINATE_UNRESOLVED")
        require((e["reference_scope"]=="boot_scoped")== (e["boot_ref"] is not None),"ENCODER_BOOT_SCOPE")
    if t is not None:
        require(a is not None and t["input_coordinate_ref"]==a["coordinate"]["ref"] and
                t["output_coordinate_ref"]==joint["ref"],"TRANSMISSION_COORDINATE_MISMATCH")
        require((t["kind"]=="coupled_or_nonlinear_unresolved")==(t["external_relation_ref"] is not None),
                "TRANSMISSION_RELATION_REQUIRED")
    families=family_map();seen={}
    for s in q["samples"]:
        k=s["family_id"];f=families[k]
        require(k not in seen,"DUPLICATE_PARAMETER_FAMILY")
        domain=f["domain"]
        if domain=="joint":coord=joint
        elif domain=="actuator":
            require(a is not None,"ACTUATOR_CONTEXT_REQUIRED");coord=a["coordinate"]
        elif domain=="encoder":
            require(e is not None,"ENCODER_CONTEXT_REQUIRED");coord=coords[e["sensed_coordinate_ref"]]
        else:
            require(t is not None and t["kind"]=="independent_single_axis","TRANSMISSION_MODEL_UNRESOLVED")
            coord=joint
        require(s["coordinate_ref"]==coord["ref"],"PARAMETER_COORDINATE_MISMATCH")
        unit=f["units"][coord["kind"]]
        if k=="transmission.output_per_input":
            unit=("rad" if joint["kind"]=="angular" else "m")+"/"+("rad" if a["coordinate"]["kind"]=="angular" else "m")
        require(unit is not None and s["unit"]==unit,"PARAMETER_UNIT_MISMATCH")
        x=Decimal(s["value"]);kind=f["range"]
        ok={"signed":True,"nonnegative":x>=0,"positive":x>0,"fraction":0<=x<=1,
            "direction":x in (Decimal(-1),Decimal(1)),
            "integer_signed":x==x.to_integral_value()}[kind]
        require(ok,"PARAMETER_RANGE")
        u=s["uncertainty"]
        if u["kind"]!="unknown":
            require(u["unit"]==unit and Decimal(u["value"])>=0,"UNCERTAINTY_UNIT_OR_RANGE")
        if kind=="direction":
            require(u["kind"]=="unknown","DIRECTION_NOT_CONTINUOUS_UNCERTAINTY")
        seen[k]=s
    if {"joint.observed_range_lower","joint.observed_range_upper"}<=set(seen):
        require(Decimal(seen["joint.observed_range_lower"]["value"])<=
                Decimal(seen["joint.observed_range_upper"]["value"]),"OBSERVED_RANGE_ORDER")
    return seen


class Reviewer:
    def __init__(self,*,core,evol):
        self.core=app.exact_checkout(core,CORE_PIN)
        self.evol=app.exact_checkout(evol,EVOL_PIN)
        directory=self.evol/"contracts/evolution/v0.2.0"
        sys.path.insert(0,str(directory))
        self.ev=importlib.import_module("validate")
        require(Path(self.ev.__file__).resolve()==directory/"validate.py","EVOL_MODULE_COLLISION")
        owner=importlib.import_module("foundation_resolver")
        require(Path(owner.__file__).resolve()==directory/"foundation_resolver.py","EVOL_MODULE_COLLISION")
        self.resolver=owner.FoundationResolver(self.core)
        self.v=schemas()

    def review(self,request_raw,as_built_raw,*,bundle,source_profile_raw):
        require(all(type(x) is bytes and 0<len(x)<=app.LIMIT for x in
                    (request_raw,as_built_raw,source_profile_raw)),"INPUT_LIMIT")
        q=decode(request_raw);self.v["joint-actuator-parameter-model"].validate(q)
        seen=check_samples(q)
        b=decode(as_built_raw);self.ev.validate(b)
        ctx=q["context"]
        require(b["record_type"]=="AsBuiltRevision" and app.evol_ref(b)==ctx["as_built_revision"] and
                b["instance_scope"]==ctx["instance_scope"] and
                b["design_source_root"]==ctx["source"]["source_root"],"AS_BUILT_CONTEXT_MISMATCH")
        a=q["actuator"];slots=b["component_slots"]
        if a is not None:
            matches=[x for x in slots if x["slot_id"]==a["slot_id"]]
            require(len(matches)==1 and matches[0]["state"]=="PRESENT_REPORTED" and
                    matches[0]["component_instance_claim"]==a["component_instance_claim"] and
                    q["joint_ref"] in matches[0]["joint_refs"],"ACTUATOR_SLOT_CLAIM_MISMATCH")
        reasons={"PHYSICAL_IDENTITY_AND_FIRMWARE_UNVERIFIED","NO_METROLOGY_OR_APPLICABILITY_ACCEPTANCE",
                 "NO_SAFETY_LIMIT_OR_MOTION_AUTHORITY","TYPED_SESSION_ADOPTION_PENDING"}
        if q["encoder"] is None:reasons.add("ENCODER_CONTEXT_UNRESOLVED")
        if q["homing_requirement"]=="unknown" or (q["homing_requirement"]=="required_claim" and q["homing_procedure_ref"] is None):
            reasons.add("HOMING_REQUIREMENT_OR_PROCEDURE_UNRESOLVED")
        if q["transmission"] is None or q["transmission"]["kind"]!="independent_single_axis":
            reasons.add("TRANSMISSION_RELATION_UNRESOLVED")
        if any(s["uncertainty"]["kind"]=="unknown" for s in seen.values()):reasons.add("UNKNOWN_UNCERTAINTY")
        if q["joint_kind"]=="CONTINUOUS" and any(k.startswith("joint.observed_range_") for k in seen):
            reasons.add("CONTINUOUS_COORDINATE_OBSERVED_WINDOW_NOT_LIMIT")
        fc=self.resolver.fc;sc=self.resolver.sc;source=self.resolver.source
        # Snapshot once, use the actual owner resolver on its private stable
        # copy, then bind description through actual Core document verifier.
        with tempfile.TemporaryDirectory(prefix="cal-joint-review-") as tmp:
            spec=source.snapshot_spec(bundle,tmp)
            resolution=self.resolver.resolve(spec,source_profile_raw,b,catalog_slots=() if a is None else (a["slot_id"],))
            require(all(resolution[k] is False for k in ("grants_authority","physical_truth_verified",
                        "calibration_verified","slot_binding_verified","physical_execution_authorized")),
                    "OWNER_AUTHORITY_OVERCLAIM")
            status="unresolved";scope="unresolved"
            if resolution["source_status"]=="BOUND_TO_EXACT_ROOT":
                if resolution["review_status"]!="SCOPED_RESOLVED":reasons.add("OWNER_SOURCE_REVIEW_GAPS_RETAINED")
                doc=fc.document(resolution["core_review"]["source_conformance"],spec,sc.DESCRIPTION)
                require(doc is not None,"DESCRIPTION_UNAVAILABLE")
                desc,_=doc
                j=desc.get("joint_topology_map",{}).get(q["joint_ref"])
                require(j is not None and j.get("type_enum")==q["joint_kind"],"NOMINAL_JOINT_KIND_OR_REF_MISMATCH")
                status="exact_declared_root_and_joint";scope="joint_declaration_only"
                if a is not None:
                    d=desc.get("actuators_topology_map",{}).get(a["actuator_ref"])
                    require(d is not None and d.get("drives_joint_ref_str")==q["joint_ref"] and
                            d.get("component_model_ref_str")==matches[0]["component_model_ref"],
                            "NOMINAL_ACTUATOR_RELATION_MISMATCH")
                    model_rows=[r for r in resolution["references"] if r["slot_id"]==a["slot_id"] and
                                r["namespace"]=="ACTUATION_COMPONENT_MODEL"]
                    if len(model_rows)==1 and model_rows[0]["status"]=="RESOLVED":
                        scope="joint_and_actuator_declarations_linked"
                    else:reasons.add("ACTUATOR_CATALOG_UNRESOLVED")
            else:reasons.add("EXACT_SOURCE_UNRESOLVED")
        applicable=[k for k,f in family_map().items() if f["domain"]=="joint" or
                    (f["domain"]=="actuator" and a is not None) or
                    (f["domain"]=="encoder" and q["encoder"] is not None) or
                    (f["domain"]=="transmission" and q["transmission"] is not None and
                     q["transmission"]["kind"]=="independent_single_axis")]
        out={"schema_version":"cal.joint-actuator-parameter-review.v0.1-candidate",
             "request_raw_sha256":sha(request_raw),"as_built_raw_sha256":sha(as_built_raw),
             "source_profile_raw_sha256":sha(source_profile_raw),"source_resolution_sha256":sha(encode(resolution)),
             "source_status":status,"joint_ref":q["joint_ref"],"joint_kind":q["joint_kind"],"scope_status":scope,
             "sample_count":len(seen),"present_families":sorted(seen),"missing_families":sorted(set(applicable)-set(seen)),
             "review_status":"REVIEW_REQUIRED","reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.v["joint-actuator-parameter-review"].validate(out)
        return out
