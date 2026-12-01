#!/usr/bin/env python3
"""CAL 01D.1 isolated candidate review. Trusted local owner tools; no authority."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PINS = {
    "cal":"292d42aab5e04392b736693233811734bffb603e",
    "evol":"50f94d2450cc5903c25a00a6ab41c4da050d20bd",
    "core":"06fd57f37b7dd810734873608e694e105258e0e0",
    "history":"e793d29ea51b95635ed052e55feb88a56853bf34",
}
LIMIT = 262144
TOTAL = 8*1024*1024
FAMILIES = {
    "joint.zero_offset":("kinematic_offsets_map","zero_point_offset_rad_float","rad","additive_delta"),
    "joint.backlash":("kinematic_offsets_map","backlash_hysteresis_rad_float","rad","absolute_override"),
    "dynamics.friction_factor":("dynamics_correction_map","friction_scale_factor_float","1","multiplicative_factor"),
    "dynamics.damping_factor":("dynamics_correction_map","damping_scale_factor_float","1","multiplicative_factor"),
}
AUTHORITY = ("grants_authority","source_verified","historical_subject_verified",
             "physical_identity_verified","current_head_verified","evidence_origin_verified",
             "availability_verified","time_qualified","reviewer_authenticated",
             "applicability_verified","calibration_preserved","calibration_invalidated",
             "profile_changed","history_committed","actuation_enabled")


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return "sha256:"+hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":")).encode()


def pairs(items):
    result={}
    for k,v in items:
        require(k not in result,"DUPLICATE_KEY")
        result[k]=v
    return result


def decode(raw):
    require(type(raw) is bytes and 0<len(raw)<=LIMIT,"JSON_BYTE_LIMIT")
    def invalid(_):
        raise ValueError("NONFINITE")
    try:
        value=json.loads(raw.decode("utf8"),object_pairs_hook=pairs,parse_constant=invalid)
    except (RecursionError,UnicodeError) as e:
        raise ValueError("INVALID_JSON") from e
    todo=[(value,0)]
    count=0
    while todo:
        v,d=todo.pop()
        count+=1
        require(d<=32 and count<=16000,"JSON_COMPLEXITY_LIMIT")
        if type(v) is dict:
            todo.extend((x,d+1) for x in v.values())
        elif type(v) is list:
            todo.extend((x,d+1) for x in v)
        elif type(v) is float:
            require(math.isfinite(v),"NONFINITE")
    require(type(value) is dict,"EXPECTED_OBJECT")
    return value


def schema(path):
    return json.loads(path.read_text(encoding="utf8"))


def exact_checkout(path,pin):
    root=Path(path).resolve(strict=True)
    require(subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()==pin,"OWNER_PIN_MISMATCH")
    require(not subprocess.check_output(["git","-C",str(root),"status","--porcelain","--untracked-files=no"],text=True).strip(),"OWNER_TRACKED_FILES_CHANGED")
    return root


def load_unique(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    require(spec is not None and spec.loader is not None,"OWNER_MODULE_UNAVAILABLE")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def require_raw(ref,raw):
    require(ref is not None and type(raw) is bytes and sha(raw)==ref["raw_sha256"],"ARTIFACT_BYTES_MISMATCH")


def evol_ref(record):
    return {k:record[k] for k in ("record_id","record_digest","digest_profile")}


def scope_key(context):
    return context["instance_scope"]


class Reviewer:
    """Trusted offline configuration, single owner checkout per process.

    Raw packet bytes have already been admitted by the caller. No network,
    evidence lookup or device access. Owner executables are trusted lab inputs.
    """
    def __init__(self,*,cal,evol,core,history,binary):
        self.cal=exact_checkout(cal,PINS["cal"])
        self.evol=exact_checkout(evol,PINS["evol"])
        self.core=exact_checkout(core,PINS["core"])
        self.history=exact_checkout(history,PINS["history"])
        self.binary=Path(binary).resolve(strict=True)
        require(self.binary.is_file() and self.binary.stat().st_size<=256*1024*1024,"CAL_BINARY_REQUIRED")
        h=hashlib.sha256()
        with self.binary.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""):
                h.update(block)
        self.binary_sha256="sha256:"+h.hexdigest()
        evdir=self.evol/"contracts/evolution/v0.2.0"
        if str(evdir) not in sys.path:
            sys.path.insert(0,str(evdir))
        self.ev=importlib.import_module("validate")
        require(Path(self.ev.__file__).resolve()==evdir/"validate.py","EVOL_MODULE_COLLISION")
        mod=importlib.import_module("calibration_impact")
        require(Path(mod.__file__).resolve()==evdir/"calibration_impact.py","EVOL_MODULE_COLLISION")
        self.impact=mod.CalibrationImpactAssessment(self.core,self.cal)
        self.temporal=load_unique("cal_01d_core_d",self.history/"contracts/temporal-memory/v0.1.0/validate.py")
        self.metrology=load_unique("cal_01d_metrology",ROOT/"tools/metrology/compare.py")
        self.req=Draft202012Validator(schema(HERE/"schemas/applicability-review.v0.1-candidate.schema.json"))
        self.res=Draft202012Validator(schema(HERE/"schemas/applicability-review-result.v0.1-candidate.schema.json"))
        self.profile_validator=Draft202012Validator(schema(self.cal/"contracts/calibration-profile.v0.1.schema.json"))
        require(subprocess.check_output([str(self.binary),"--version"],timeout=20)==b"rgd-calibration 0.2.1\n","CAL_BINARY_VERSION")

    def verify_profile(self,raw,claim):
        require_raw(claim["artifact"],raw)
        p=decode(raw)
        self.profile_validator.validate(p)
        require(p["profile_id"]==claim["profile_id"] and p["integrity_sha256"]==claim["local_seal_sha256"]
                and p["model_sha256"]==claim["legacy_model_sha256"],"PROFILE_CLAIM_MISMATCH")
        # Actual CAL CLI invokes verify() before inspecting. No fake seal
        # implementation, no --instance/--model-hash, no export/preview.
        with tempfile.TemporaryDirectory(prefix="cal-01d-verify-") as tmp:
            root=Path(tmp)
            folder=root/"spec/01_foundation"
            folder.mkdir(parents=True)
            (folder/"description.jsonc").write_text('{"meta_group":{"model_id_str":"review_only"},"joint_topology_map":{},"sensors_mounting_map":{}}')
            path=root/"profile.json"
            path.write_bytes(raw)
            proc=subprocess.run([str(self.binary),"inspect","--bundle",str(root),"--profile",str(path)],
                                capture_output=True,timeout=30,check=False)
            require(proc.returncode==0 and len(proc.stdout)<=LIMIT,"CAL_PROFILE_VERIFY_FAILED")
            report=decode(proc.stdout)
            require(report["profile_id"]==p["profile_id"] and report["profile_state"]==p["state"]
                    and report["export_preview"] is None,"CAL_VERIFY_REPORT_MISMATCH")
            for k in ("claims_physical_calibration_certified","current_robot_position_observed","physical_drift_evaluated"):
                require(report[k] is False,"CAL_VERIFY_AUTHORITY_OVERCLAIM")
            require(path.read_bytes()==raw,"PROFILE_BYTES_CHANGED")
        return p

    def revision(self,raw,context,joint):
        r=decode(raw)
        self.ev.validate(r)
        require(r["record_type"]=="AsBuiltRevision","AS_BUILT_REQUIRED")
        require(evol_ref(r)==context["as_built"] and r["instance_scope"]==context["instance_scope"]
                and r["design_source_root"]==context["source_root"]
                and r["physical_enrollment_claim"]==context["physical_enrollment_claim"],"AS_BUILT_CONTEXT_MISMATCH")
        slots=[s for s in r["component_slots"] if s["slot_id"]==context["slot_id"]]
        # Missing/removed result slot is a review gap, not an installed unit.
        require(len(slots)<=1,"SLOT_AMBIGUOUS")
        if not slots:
            require(context["component_instance_claim"] is None,"FABRICATED_COMPONENT")
            return r,False
        slot=slots[0]
        require(slot["component_instance_claim"]==context["component_instance_claim"],"COMPONENT_CLAIM_MISMATCH")
        return r,(slot["state"]=="PRESENT_REPORTED" and joint in slot["joint_refs"]
                  and slot["component_instance_claim"] is not None)

    def evidence_review(self,p,decl,needed,packets,availability):
        by_id={e["id"]:e for e in p["evidence"]}
        rows={x["evidence_id"]:x for x in decl}
        require(len(rows)==len(decl) and set(rows)==needed,"EVIDENCE_SCOPE_MISMATCH")
        require(type(packets) is dict and set(packets)<=needed,"UNDECLARED_EVIDENCE_PACKET")
        for key,x in rows.items():
            e=by_id[key]
            require(x["source_ref"]==e["source_ref"] and x["content_sha256"]==e["content_sha256"],"EVIDENCE_REF_MISMATCH")
        # Core-D uses exact artifact pair only under explicit raw-byte
        # interpretation. No reinterpretation of every legacy content_sha256.
        keys={(x["source_ref"],x["content_sha256"]) for x in decl if x["digest_interpretation"]=="raw_bytes_sha256_review"}
        reports={}
        ids=set()
        for raw in availability:
            v=self.temporal.validate(decode(raw))
            require(v["record_type"]=="EvidenceAvailability","AVAILABILITY_RECORD_REQUIRED")
            pair=(v["evidence_ref"],v["content_sha256"])
            require(pair in keys and v["record_id"] not in ids,"AVAILABILITY_REF_OR_ID_MISMATCH")
            ids.add(v["record_id"])
            reports.setdefault(pair,[]).append((v["reported_state"],sha(raw)))
        held_by_digest={}
        hold_states={"WITHHELD","MISSING","REDACTED","ERASED"}
        for (_,digest), records in reports.items():
            held_by_digest.setdefault(digest,set()).update(h for state,h in records if state in hold_states)
        result=[]
        for key,x in sorted(rows.items()):
            e=by_id[key]
            reports_for=reports.get((x["source_ref"],x["content_sha256"]),[]) if x["digest_interpretation"]=="raw_bytes_sha256_review" else []
            states=sorted({v for v,_ in reports_for})
            alias_holds=sorted(held_by_digest.get(x["content_sha256"],set()) - {h for _,h in reports_for})
            if x["digest_interpretation"]=="legacy_unqualified":
                status="unqualified_digest"
            elif set(states)&hold_states or alias_holds:
                status="withheld_for_review"
            elif key not in packets:
                status="not_supplied"
            else:
                status="raw_bytes_match" if sha(packets[key])==x["content_sha256"] else "raw_bytes_mismatch"
            result.append({"evidence_id":key,"origin":e["origin"],"content_sha256":e["content_sha256"],
                           "source_ref":x["source_ref"],"digest_interpretation":x["digest_interpretation"],
                           "local_byte_status":status,"availability_report_sha256":sorted(h for _,h in reports_for),
                           "reported_states":states,"availability_conflict":len(states)>1,
                           "related_hold_report_sha256":alias_holds})
        return result

    def review(self,request_raw,profile_raw,before_raw,*,after_raw=None,mutation_raw=None,
               bundle=None,conformance_raw=None,passive_raw=None,packets=None,availability=(),
               previous_raw=None,comparison_raw=None):
        packets={} if packets is None else packets
        require(type(packets) is dict and len(packets)<=128 and type(availability) in (tuple,list)
                and len(availability)<=128 and all(type(x) is bytes for x in packets.values())
                and all(type(x) is bytes for x in availability),"PACKET_LIMIT")
        inputs=[request_raw,profile_raw,before_raw,after_raw,mutation_raw,conformance_raw,passive_raw,previous_raw,comparison_raw,
                *packets.values(),*availability]
        require(all(x is None or type(x) is bytes for x in inputs),"BYTES_REQUIRED")
        require(sum(len(x) for x in inputs if x is not None)<=TOTAL
                and all(len(x)<=LIMIT for x in packets.values()),"TOTAL_PACKET_LIMIT")
        q=decode(request_raw)
        self.req.validate(q)
        p=self.verify_profile(profile_raw,q["profile"])
        s=q["selection"]
        section,field,unit,operation=FAMILIES[s["family_id"]]
        path=section+"."+s["joint_ref"]+"."+field
        require(s["parameter_ref"]==path,"PARAMETER_MAPPING_MISMATCH")
        require(s["measurement_index"]<len(p["measurements"]),"MEASUREMENT_INDEX")
        m=p["measurements"][s["measurement_index"]]
        require(m["parameter_ref"]==path and m["unit"]==unit,"MEASUREMENT_SCOPE_MISMATCH")
        needed=set(m["evidence_ids"])
        if s["correction_index"] is not None:
            require(s["correction_index"]<len(p["corrections"]),"CORRECTION_INDEX")
            corr=p["corrections"][s["correction_index"]]
            require(corr["parameter_ref"]==path and corr["unit"]==unit and corr["operation"]==operation,
                    "CORRECTION_SCOPE_MISMATCH")
            needed.update(corr["evidence_ids"])
        if p["validation"] is not None:
            needed.update(p["validation"]["evidence_ids"])
        evidence=self.evidence_review(p,q["evidence_scope"],needed,packets,availability)
        a,b=q["calibrated_context"],q["review_context"]
        require(p["physical_instance_id"]==a["instance_scope"]["instance_ref"],"LEGACY_INSTANCE_LITERAL_MISMATCH")
        require(a["hardware_claim"] in p["hardware"],"HISTORICAL_HARDWARE_CLAIM_MISMATCH")
        before,old_slot=self.revision(before_raw,a,s["joint_ref"])
        require((b is None)==(after_raw is None),"REVIEW_BODY_PACKET_MISMATCH")
        after,new_slot=(None,False) if b is None else self.revision(after_raw,b,s["joint_ref"])
        if after is not None and before["record_id"]==after["record_id"]:
            require(before["record_digest"]==after["record_digest"],"AS_BUILT_RECORD_ID_CONFLICT")
        require((q["mutation_assertion"] is None)==(mutation_raw is None),"MUTATION_PACKET_MISMATCH")
        event=None
        if mutation_raw is not None:
            event=decode(mutation_raw)
            self.ev.validate(event)
            require(evol_ref(event)==q["mutation_assertion"],"ASSERTION_REF_MISMATCH")
            require(event["record_type"] in ("HardwareMutationEvent","InventoryCorrectionEvent"),"ASSERTION_KIND")
            require(event["before_revision"]==self.ev.record_ref(before),"ASSERTION_BEFORE_MISMATCH")
            require(event["after_revision"]==(None if after is None else self.ev.record_ref(after)),"ASSERTION_AFTER_MISMATCH")
        require((q["conformance_profile"] is None)==(conformance_raw is None),"CONFORMANCE_PACKET_MISMATCH")
        if conformance_raw is not None:
            require_raw(q["conformance_profile"],conformance_raw)
        reasons=["EXTERNAL_AUTHORITY_AND_APPLICABILITY_UNVERIFIED","LEGACY_MODEL_DIGEST_NOT_SOURCE_ROOT",
                 "HARDWARE_SLOT_BINDING_UNVERIFIED"]
        if event is not None:
            reasons.append("CASE_LINEAGE_AND_CURRENT_HEAD_UNVERIFIED")
        if b is not None and a["instance_scope"]!=b["instance_scope"]:
            reasons.append("CROSS_INSTANCE_NO_PROFILE_TRANSFER")
        if not old_slot or not new_slot:
            reasons.append("SLOT_OR_JOINT_UNRESOLVED")
        if a["physical_enrollment_claim"] is None or b is None or b["physical_enrollment_claim"] is None:
            reasons.append("ENROLLMENT_UNRESOLVED")
        if b is None or a["conditions_ref"] is None or b["conditions_ref"] is None:
            reasons.append("CONDITIONS_UNRESOLVED")
        if any(c["hardware_claim"][k] is None for c in (a,b) if c is not None for k in ("hardware_uid","firmware_fingerprint")):
            reasons.append("HARDWARE_OR_FIRMWARE_UNRESOLVED")
        if p["state"]!="validated":
            reasons.append("HISTORICAL_PROFILE_NOT_VALIDATED")
        if m["kind"]!="observed":
            reasons.append("MEASUREMENT_IS_ESTIMATE")
        if any(e["local_byte_status"]!="raw_bytes_match" or e["availability_conflict"] for e in evidence):
            reasons.append("EVIDENCE_REVIEW_INCOMPLETE")
        if not any(e["origin"] in ("physical_sensor","human_measurement") for e in p["evidence"] if e["id"] in m["evidence_ids"]):
            reasons.append("MEASUREMENT_PHYSICAL_ORIGIN_NOT_DECLARED")
        if q["review_time_ref"] is None:
            reasons.append("REVIEW_TIME_UNRESOLVED")
        context_status="unresolved_context" if b is None or not old_slot or not new_slot else (
            "same_declared_context" if a==b else "changed_declared_context")
        impact={"status":"not_requested","assessment_sha256":None,"selected_target_status":"not_assessed","scope_gap_count":0}
        if b is not None and a["source_root"]!=b["source_root"]:
            impact["status"]="cross_root_review_required"
            reasons.append("CROSS_ROOT_NO_PROFILE_TRANSFER")
        elif event is not None:
            if after is None:
                self.ev.validate_against_before(before,event)
                require(event["record_type"]=="HardwareMutationEvent" and event["stage"]=="REPORTED",
                        "NO_SUCCESSOR_REPORT_REQUIRED")
            else:
                self.ev.validate_transition(before,event,after)
            if bundle is None or conformance_raw is None:
                impact["status"]="unresolved"
                reasons.append("IMPACT_INPUT_UNAVAILABLE")
            else:
                assessed=self.impact.assess(bundle,conformance_raw,before,event,after=after,
                                            cal_report_raw=passive_raw,
                                            catalog_slots=tuple(sorted({a["slot_id"]}|({b["slot_id"]} if b else set()))))
                require(assessed["review_status"]=="REVIEW_REQUIRED" and assessed["calibration_preserved"] is False
                        and assessed["calibration_invalidated"] is False,"EVOL_AUTHORITY_OVERCLAIM")
                impact.update(status="candidate_impact_recomputed" if assessed["candidate_impact_assessment_built"] else "unresolved",
                              assessment_sha256=assessed["assessment_sha256"],scope_gap_count=len(assessed["scope_gaps"]))
                matches=[x for x in assessed["review_targets"] if x["node"]=="JOINT:"+s["joint_ref"]
                         and x["parameter_ref"]==path and x["unit"]==unit]
                if len(matches)==1:
                    impact["selected_target_status"]=matches[0]["review_status"]
                else:
                    reasons.append("EXACT_IMPACT_TARGET_UNRESOLVED")
            if after is None:
                reasons.append("NO_SUCCESSOR_NOT_UNAFFECTED")
        elif after is not None and a["as_built"]!=b["as_built"]:
            impact["status"]="unresolved"
            reasons.append("CHANGED_AS_BUILT_WITHOUT_ASSERTION")
        require((q["previous_review"] is None)==(previous_raw is None),"PREVIOUS_REVIEW_PACKET_MISMATCH")
        if previous_raw is not None:
            require_raw(q["previous_review"],previous_raw)
            prev=decode(previous_raw)
            self.res.validate(prev)
            require(prev["profile_raw_sha256"]==sha(profile_raw) and prev["selection"]==s
                    and prev["calibrated_context"]==a,"PREDECESSOR_SCOPE_MISMATCH")
            require(prev["request_raw_sha256"]!=sha(request_raw),"SELF_REVIEW_LINK")
        require((q["comparison_request"] is None)==(comparison_raw is None),"COMPARISON_PACKET_MISMATCH")
        comparison={"request_raw_sha256":None,"result_raw_sha256":None,"status":"not_supplied"}
        if comparison_raw is not None:
            require_raw(q["comparison_request"],comparison_raw)
            c=self.metrology.compare(comparison_raw)
            # Diagnostic only, independently recomputed. It may never turn an
            # old scalar measurement into a current applied correction.
            comparison["request_raw_sha256"]=sha(comparison_raw)
            expected=None if b is None else (b["source_root"],b["instance_scope"],b["as_built"])
            scopes=(c["reference_scope"],c["target_scope"])
            canonical="/"+path.replace(".","/")
            if expected is not None and c["basis"]=="effective_to_observed" and all(
                    sc is not None and (sc["source"]["source_root"],sc["instance_scope"],sc["as_built_revision"])==expected
                    and sc["family_id"]==s["family_id"] and sc["component_ref"]==s["joint_ref"]
                    and sc["parameter_ref"]==canonical and sc["comparison_context"]==b["conditions_ref"] for sc in scopes):
                comparison.update(status="recomputed_diagnostic",result_raw_sha256=sha(encode(c)))
                reasons.append("COMPARISON_EFFECTIVE_PROJECTION_UNVERIFIED")
            else:
                comparison["status"]="context_mismatch"
                reasons.append("COMPARISON_SCOPE_MISMATCH")
        intent=q["intent"]
        recommendation=("historical_only" if intent=="historical_only" else
                        "withdrawal_review_required" if intent=="withdrawal_review" else
                        "revalidation_review_required" if intent=="request_revalidation" or event is not None or context_status!="same_declared_context" else
                        "scope_reuse_review_required" if intent=="consider_scoped_reuse" else "review_required")
        out={"schema_version":"cal.applicability-review-result.v0.1-candidate",
             "request_raw_sha256":sha(request_raw),"profile_raw_sha256":sha(profile_raw),"profile_id":p["profile_id"],
             "profile_local_seal_sha256":p["integrity_sha256"],"historical_profile_state":p["state"],
             "local_profile_validation":"actual_cal_verify_pass","selection":s,"measurement_kind":m["kind"],
             "reviewer_claim_ref":q["reviewer_claim_ref"],"review_time_ref":q["review_time_ref"],"intent":intent,
             "calibrated_context":a,"review_context":b,
             "before_record_raw_sha256":sha(before_raw),"review_record_raw_sha256":None if after_raw is None else sha(after_raw),
             "mutation_record_raw_sha256":None if mutation_raw is None else sha(mutation_raw),
             "conformance_profile_raw_sha256":None if conformance_raw is None else sha(conformance_raw),
             "passive_report_raw_sha256":None if passive_raw is None else sha(passive_raw),
             "owner_source_pins":dict(PINS),"cal_binary_sha256":self.binary_sha256,
             "impact":impact,"evidence":evidence,"comparison":comparison,
             "previous_review_raw_sha256":None if previous_raw is None else sha(previous_raw),
             "context_status":context_status,"recommendation":recommendation,"review_status":"REVIEW_REQUIRED",
             "reasons":sorted(set(reasons)),"authority":{k:False for k in AUTHORITY}}
        self.res.validate(out)
        return out
