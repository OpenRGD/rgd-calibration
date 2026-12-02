#!/usr/bin/env python3
"""CAL 01E.3B.1: supplied observation/reference review, no device or reader."""
from decimal import Decimal
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

import procedure_registry as procedures

typed=procedures.typed
joint=typed.joint
session=typed.session
require,sha,decode,encode=joint.require,joint.sha,joint.decode,joint.encode
PINS={
    "cal_position":"292d42aab5e04392b736693233811734bffb603e",
    "cal_procedures":"640616c40a7f8a1b8c93310ee6f9212feeb83e8e",
    "console_observation":"b331dd32415eeda0d107676920a6dea91170cc4f",
    "ri_stored":"bb8a48037bd309d739b66ca36132bb2e6b288b38",
    "ri_pairing":"3430f4c8267fb0879c4f69692479325d869b3741",
    "periph":"f63436682dcadc9874d72a373b546570945a51ba",
    "paky01":"e38a82a07dc855b27dbf4acf28275b3eed3f75e6",
    "proprio":"1649caac6c9f263cd7f9a89934f9b2302f3aa33b",
}
AUTH=("grants_authority","source_verified","historical_subject_verified","physical_identity_verified",
      "encoder_binding_verified","native_encoder_resolution_verified","origin_verified",
      "independent_reference_verified","current_access_verified","time_qualified","freshness_verified",
      "metrology_certified","applicability_verified","safe_limits_verified","procedure_execution_enabled",
      "profile_committed","actuation_enabled")
ROLES={"native_encoder_observation","joint_coordinate_observation","independent_reference"}
ABSOLUTE={"absolute_encoder","verified_homing","external_measurement"}


def decimal_lexical(raw,key):
    # Preserve the source numeric token, not a binary64 conversion or a rounded
    # value. v0.1 schema is checked first. Do not silently narrow full precision.
    obj=json.loads(raw.decode("utf8"),parse_float=Decimal,parse_int=Decimal)
    value=obj[key]
    if value is None:return None,"missing"
    require(type(value) is Decimal and value.is_finite(),"OBSERVATION_NUMBER")
    try:
        return typed.correction.text(value),"declared_scalar_only"
    except (ValueError,ArithmeticError):
        return None,"outside_interchange"


def tick(value):
    if value is None:return None
    require(type(value) is int and 0<=value<2**64,"NATIVE_TICK_OUT_OF_RANGE")
    return str(value)


class Reviewer:
    """Trusted local inputs already admitted by caller. No access resolver.

    The legacy position and Console schemas are exact owner sources, not
    source authorization. A reference declaration is a CAL transcription of
    an opaque original artifact, not a new instrument wire format.
    """
    def __init__(self,*,core,evol,history,cal_position,console):
        self.proc=procedures.Reviewer(core=core,evol=evol,history=history)
        self.cal=joint.app.exact_checkout(cal_position,PINS["cal_position"])
        self.console=joint.app.exact_checkout(console,PINS["console_observation"])
        s=session.read(self.cal/"contracts/position-observation.v0.1.schema.json")
        self.position=Draft202012Validator(s)
        s=session.read(self.console/"contracts/console/v1/physical-observation.v0.1-candidate.schema.json")
        self.console_position=Draft202012Validator(s,format_checker=FormatChecker())
        self.req=procedures.validator("passive-reference-review")
        self.res=procedures.validator("passive-reference-review-result")

    def read_row(self,link,e,raw,model,row):
        kind=link["record_kind"]
        role=link["role"]
        if kind=="owner_observation_unresolved":
            require(raw is None,"UNSUPPORTED_OWNER_PAYLOAD")
            row["status"]="owner_contract_unresolved"
            return
        if raw is None:return
        require(sha(raw)==e["content_sha256"],"PASSIVE_ARTIFACT_BYTES_MISMATCH")
        row["inspected_artifact_sha256"]=sha(raw)
        if kind=="independent_reference_declaration":
            d=link["reference_reading"]
            require(role=="independent_reference" and d is not None,"REFERENCE_ROLE_REQUIRED")
            require(d["original_artifact"]=={"ref":e["source_ref"],"raw_sha256":e["content_sha256"]},
                    "REFERENCE_ORIGINAL_ARTIFACT_MISMATCH")
            # Opaque original content only hashed, never decoded or executed.
            # The numeric reading is a caller declaration and not a replay of
            # an independently verified instrument parser.
            u=d["uncertainty"]
            require(d["unit"]==("rad" if model["joint_coordinate"]["kind"]=="angular" else "m"),
                    "REFERENCE_UNIT_MISMATCH")
            if u["kind"]=="standard_uncertainty":
                require(u["unit"]==d["unit"] and Decimal(u["value"])>=0,"REFERENCE_UNCERTAINTY_MISMATCH")
            row.update(status="reference_transcription_only",value=d["reading_value"],
                       value_status="declared_scalar_only",unit=d["unit"],
                       reference_kind=d["reference_kind"],uncertainty=u,
                       instrument_claim_sha256=d["instrument_claim"]["raw_sha256"],
                       method_ref_sha256=d["method_ref"]["raw_sha256"])
            return
        require(role=="joint_coordinate_observation","POSITION_NOT_NATIVE_OR_INDEPENDENT_REFERENCE")
        require(model["joint_coordinate"]["kind"]=="angular","LEGACY_POSITION_ANGULAR_ONLY")
        r=decode(raw)
        if kind=="legacy_cal_position":
            self.position.validate(r)
            require(r["joint_ref"]==model["joint_ref"],"POSITION_JOINT_MISMATCH")
            # Missing boot on the event is not an implicit match.
            require(e["boot_ref"] is not None and r["boot_id"]==e["boot_ref"],"POSITION_BOOT_MISMATCH")
            v,status=decimal_lexical(raw,"position_rad")
            row.update(status="legacy_position_claim_only",value=v,value_status=status,unit="rad",
                       reference_kind=r["reference_kind"],boot_claim=r["boot_id"],
                       monotonic_tick_ns_dec=tick(r["observed_at_monotonic_ns"]),
                       quality_claim="legacy_evidence_ids_present" if r["evidence_ids"] else "legacy_evidence_ids_absent")
        elif kind=="console_design_observation":
            self.console_position.validate(r)
            require(r["quantity"]=="joint.position" and r["unit"]=="rad" and
                    r["logical_component_id"]==model["joint_ref"] and
                    r["provider_instance_id"]==link["source_claim_ref"],
                    "CONSOLE_POSITION_SCOPE_MISMATCH")
            require(r["robot_instance_id"]==model["context"]["instance_scope"]["instance_ref"] and
                    e["clock_domain_ref"] is not None and r["clock_domain"]==e["clock_domain_ref"],
                    "CONSOLE_DECLARED_CONTEXT_MISMATCH")
            require(r["source_verified"] is False and r["mapping_verified"] is False and
                    r["actuation_enabled"] is False,"CONSOLE_UNVERIFIED_FLAGS_REQUIRED")
            require((r["source_kind"]=="physical" and e["origin"] in ("unknown","physical_sensor","human_measurement"))
                    or (r["source_kind"]=="simulated" and e["origin"]=="simulation"),
                    "CONSOLE_ORIGIN_MISMATCH")
            tick(r["sequence"])
            v,status=decimal_lexical(raw,"value")
            # Design schema has no boot or canonical frame association. Never
            # treat even an observed/absolute label as an admitted source.
            row.update(status="console_design_only",value=v,value_status=status,unit="rad",
                       reference_kind=r["position_reference"],quality_claim=r["quality"])
        else:raise ValueError("UNSUPPORTED_OBSERVATION_PROFILE")

    def review(self,request_raw,binding_raw,manifest_raw,event_raws,model_raw,as_built_raw,*,
               bundle,source_profile_raw,packets=None,availability=()):
        packets={} if packets is None else packets
        require(type(event_raws) in (tuple,list) and len(event_raws)<=512 and
                type(availability) in (tuple,list) and len(availability)<=128 and
                type(packets) is dict and len(packets)<=64,"PASSIVE_PACKET_LIMIT")
        inputs=[request_raw,binding_raw,manifest_raw,model_raw,as_built_raw,source_profile_raw,
                *event_raws,*packets.values(),*availability]
        require(all(type(x) is bytes and 0<len(x)<=session.LIMIT for x in inputs)
                and sum(map(len,inputs))<=session.TOTAL,"PASSIVE_PACKET_LIMIT")
        q=decode(request_raw);self.req.validate(q)
        require(q["procedure_binding_raw_sha256"]==sha(binding_raw) and
                q["manifest_raw_sha256"]==sha(manifest_raw),"PASSIVE_REQUEST_PIN")
        b=decode(binding_raw);self.proc.req.validate(b)
        require(b["registry_raw_sha256"]==self.proc.registry.digest and
                b["manifest_raw_sha256"]==sha(manifest_raw) and
                b["event_raw_sha256"]==[sha(x) for x in event_raws],"PROCEDURE_BINDING_PIN")
        records={};refs={};entries=[];decl=[]
        for raw in event_raws:
            r=decode(raw);self.proc.typed.v["session-event"].validate(r)
            k=r["event_id"];require(k not in records,"PASSIVE_EVENT_CONFLICT")
            records[k]=r;refs[k]=session.event_ref(r,raw)
            if r["event_type"]=="evidence":
                e=r["payload"]
                entries.append({"id":k,"source_ref":e["source_ref"],"content_sha256":e["content_sha256"],"origin":e["origin"]})
                decl.append({"evidence_id":k,"source_ref":e["source_ref"],"content_sha256":e["content_sha256"],
                             "digest_interpretation":e["digest_interpretation"]})
        ids={e["id"] for e in entries}
        require(len(ids)<=128,"PASSIVE_EVIDENCE_LIMIT")
        av=joint.app.review_evidence_entries(self.proc.typed.corrector.sessions.temporal,entries,decl,ids,{},availability)
        held={e["content_sha256"] for e in av if
              e["local_byte_status"]=="withheld_for_review" or e["related_hold_report_sha256"]}
        require(not held&{sha(request_raw),sha(binding_raw),sha(manifest_raw),sha(model_raw),
                         sha(as_built_raw),sha(source_profile_raw),*(sha(x) for x in event_raws)},
                "PASSIVE_METADATA_WITHHELD")
        # Actual CAL registry and typed-session reviewer. Pass no raw evidence
        # or correction packets. Held content never reaches the parsers below.
        pr=self.proc.review(binding_raw,manifest_raw,event_raws,model_raw,as_built_raw,
                             bundle=bundle,source_profile_raw=source_profile_raw,availability=availability)
        require(all(v is False for v in pr["authority"].values()),"PASSIVE_PROCEDURE_AUTHORITY")
        k=q["selected_estimate"]["event_id"]
        require(k in records and refs[k]==q["selected_estimate"] and records[k]["event_type"]=="estimate",
                "PASSIVE_ESTIMATE_REF")
        require(any(x["estimate_event"]==q["selected_estimate"] for x in pr["estimates"]),"PASSIVE_ESTIMATE_SCOPE")
        est=records[k]["payload"]
        leaves=typed.evidence_ids(est,records)
        validation=[]
        for r in records.values():
            if r["event_type"]=="validation" and r["payload"]["estimate_ref"]==q["selected_estimate"]:
                validation.append(r["payload"])
        v_ids={x["event_id"] for v in validation for x in v["evidence_refs"]}
        roles={a["evidence_event"]["event_id"]:a["role"] for a in b["evidence_roles"]}
        selected={x for x in leaves|v_ids if roles.get(x) in ROLES}
        links={x["evidence_event"]["event_id"]:x for x in q["links"]}
        require(len(links)==len(q["links"]) and set(links)<=selected and set(packets)<=set(links),
                "PASSIVE_EVIDENCE_SCOPE")
        model=decode(model_raw);jc=model["joint_coordinate"]
        rows=[]
        for key,x in sorted(links.items()):
            e=records[key]["payload"]
            require(refs[key]==x["evidence_event"] and roles[key]==x["role"] and
                    x["joint_ref"]==model["joint_ref"],"PASSIVE_EVIDENCE_ROLE_OR_JOINT")
            # This first bridge handles joint-output coordinate only. Native
            # count/encoder source needs a versioned owner contract instead.
            if x["role"]!="native_encoder_observation":
                require(x["coordinate_ref"]==jc["ref"] and x["frame_ref"]==jc["frame_ref"],
                        "PASSIVE_COORDINATE_OR_FRAME_MISMATCH")
            else:
                require(x["record_kind"]=="owner_observation_unresolved","NATIVE_OWNER_CONTRACT_REQUIRED")
                encoder=model["encoder"]
                require(encoder is not None and x["coordinate_ref"]==encoder["sensed_coordinate_ref"],
                        "NATIVE_DECLARED_COORDINATE_MISMATCH")
                typed.coordinate(model,x)
            r=x["reference_reading"]
            require((r is not None)==(x["record_kind"]=="independent_reference_declaration"),
                    "REFERENCE_DECLARATION_PRESENCE")
            if r is not None:
                require(x["role"]=="independent_reference" and r["original_artifact"]==
                        {"ref":e["source_ref"],"raw_sha256":e["content_sha256"]},"REFERENCE_ORIGINAL_ARTIFACT_MISMATCH")
                require(r["unit"]==("rad" if jc["kind"]=="angular" else "m"),"REFERENCE_UNIT_MISMATCH")
                u=r["uncertainty"]
                if u["kind"]=="standard_uncertainty":
                    require(u["unit"]==r["unit"] and Decimal(u["value"])>=0,"REFERENCE_UNCERTAINTY_MISMATCH")
            if x["record_kind"] in ("legacy_cal_position","console_design_observation"):
                require(x["role"]=="joint_coordinate_observation","POSITION_NOT_NATIVE_OR_INDEPENDENT_REFERENCE")
            row={"evidence_event":refs[key],"role":x["role"],"record_kind":x["record_kind"],
                 "status":"not_supplied","declared_artifact_sha256":e["content_sha256"],"inspected_artifact_sha256":None,
                 "source_claim_ref":x["source_claim_ref"],"coordinate_ref":x["coordinate_ref"],"frame_ref":x["frame_ref"],
                 "unit":None,"value":None,"value_status":"not_assessed","reference_kind":None,
                 "boot_claim":None,"monotonic_tick_ns_dec":None,"quality_claim":None,"uncertainty":None,
                 "instrument_claim_sha256":None,"method_ref_sha256":None}
            if held:
                row["status"]="withheld_for_review"
            elif pr["source_status"]!="exact_declared_root_and_joint":
                row["status"]="source_unresolved"
            else:
                self.read_row(x,e,packets.get(key),model,row)
            rows.append(row)
        missing=[refs[key] for key in sorted(selected-set(links))]
        pair=None
        reasons={"SUPPLIED_BYTES_ARE_NOT_OWNER_ADMISSION","SUBJECT_AND_TIME_QUALIFICATION_UNAVAILABLE",
                 "REFERENCE_TRANSCRIPTION_NOT_INSTRUMENT_VERIFICATION","NO_NUMERIC_METROLOGY_OR_CORRECTION",
                 "NO_NATIVE_ENCODER_ACQUISITION_CONTRACT"}
        if held:status="withheld_for_review";reasons.add("SUPPLIED_EVIDENCE_HOLD")
        elif pr["source_status"]!="exact_declared_root_and_joint":status="source_unresolved"
        elif pr["phase"]!="candidate_recorded":status="not_terminal_candidate"
        else:
            # One exact declared pair only, and only for the output position
            # procedures with a single selected estimate in that coordinate.
            # The pair does not establish synchronized measurement or actual
            # independence and is not itself an estimate input conversion.
            observations=[r for r in rows if r["status"]=="legacy_position_claim_only" and r["value"] is not None
                          and r["reference_kind"] in ABSOLUTE and r["quality_claim"]=="legacy_evidence_ids_present"
                          and r["monotonic_tick_ns_dec"] is not None and
                          records[r["evidence_event"]["event_id"]]["payload"]["clock_domain_ref"] is not None]
            references=[r for r in rows if r["status"]=="reference_transcription_only" and
                        r["uncertainty"]["kind"]=="standard_uncertainty"]
            pairs=[]
            for a in observations:
                for r in references:
                    ai=a["evidence_event"]["event_id"];ri=r["evidence_event"]["event_id"]
                    # Same independent-reference validation must actually
                    # reference the second event; not another estimate's data.
                    if (ai in leaves and any(v["method"]=="independent_reference" and
                            v["reported_outcome"]=="pass_claim" and r["evidence_event"] in v["evidence_refs"] for v in validation)
                            and a["unit"]==r["unit"] and a["source_claim_ref"]!=r["source_claim_ref"]
                            and a["declared_artifact_sha256"]!=r["declared_artifact_sha256"]
                            and records[ai]["payload"]["source_ref"]!=records[ri]["payload"]["source_ref"]
                            and r["instrument_claim_sha256"] not in (a["declared_artifact_sha256"],r["declared_artifact_sha256"])):
                        pairs.append((a,r))
            if len(pairs)>1:status="ambiguous_declared_pair"
            elif (len(pairs)==1 and not missing and pr["coverage_status"]=="declared_role_coverage_only" and
                  pr["procedure_id"] in ("CAL-PROC-RANGE-01","CAL-PROC-DATUM-01") and
                  est["value"]["coordinate_ref"]==jc["ref"] and est["value"]["frame_ref"]==jc["frame_ref"]):
                a,r=pairs[0]
                status="declared_pair_metadata_only";pair={"observation_event":a["evidence_event"],"reference_event":r["evidence_event"]}
            else:status="incomplete_or_unresolved"
        if status!="declared_pair_metadata_only":reasons.add("PASSIVE_PAIR_NOT_ESTABLISHED")
        out={"schema_version":"cal.passive-reference-review-result.v0.1-candidate",
             "request_raw_sha256":sha(request_raw),"procedure_binding_raw_sha256":sha(binding_raw),
             "procedure_review_sha256":sha(encode(pr)),"manifest_raw_sha256":sha(manifest_raw),
             "selected_estimate":q["selected_estimate"],"procedure_id":pr["procedure_id"],"phase":pr["phase"],
             "source_status":pr["source_status"],"owner_pins":dict(PINS),"observations":rows,
             "missing_evidence_links":missing,"pair_status":status,"pair":pair,
             "qualified_measurement_time":None,"freshness":"UNKNOWN","physical_execution":"HOLD",
             "review_status":"REVIEW_REQUIRED","reasons":sorted(reasons),"authority":{k:False for k in AUTH}}
        self.res.validate(out)
        return out
