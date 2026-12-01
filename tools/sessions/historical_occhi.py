#!/usr/bin/env python3
"""Read-only historical OCCHI metadata reconciliation, never camera acquisition."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import hashlib
import json
from pathlib import Path
import re
import sys
from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource
from session import met, decode, encode, require, sha, read, HERE, no_fetch, LIMIT, TOTAL, validate_value

# The two reviewed implementations share a schema ID but the later one
# changes the operator flag semantics. This adapter admits only the exact
# historical replay receipt profile for the older implementation.
ESTIMATOR_PINS={
    "971c8c689942730b0a903c02fc2270d84a6c5ccb":"6f913f49b493daba11a66198bc2563326976660d",
}
FLAGS=("source_verified","historical_subject_verified","capture_dataset_verified","physical_scale_verified",
       "physical_sensor_order_verified","exposure_time_qualified","computational_replay_verified",
       "metrology_certified","applicability_verified","profile_committed","metric_depth_allowed",
       "history_committed","actuation_enabled")
FIT=("rms_A_px","rms_B_px","rms_stereo_px","rectified_vertical_median_px",
     "rectified_vertical_p95_px","baseline_mm_nominal_scale")
HEX=re.compile(r"[0-9a-f]{64}")
PAIR=re.compile(r"pair_[0-9]{3,6}")


def digest(s):
    require(type(s) is str and HEX.fullmatch(s) is not None,"INVALID_HISTORICAL_DIGEST")
    return "sha256:"+s


def decimal(v):
    require(type(v) in (int,Decimal),"NUMERIC_VALUE_REQUIRED")
    d=Decimal(v)
    require(d.is_finite() and abs(d)<Decimal("1e12") and (d==0 or d.adjusted()>=-60),"HISTORICAL_NUMBER_LIMIT")
    return d


def text_decimal(d):
    return format(d,"f")


def numbers(raw):
    decode(raw)  # strict bounded duplicate and non-finite checks
    return json.loads(raw.decode("utf8"),parse_float=Decimal)


def fit(value):
    m=value["metrics"]
    out={k:text_decimal(decimal(m[k])) for k in FIT}
    require(all(decimal(m[k])>=0 for k in FIT),"NEGATIVE_FIT_METRIC")
    return out


def estimate(raw):
    j=numbers(raw)
    require(j["schema"]=="openrgd.experimental.stereo_estimate.v0.1" and
            j["calibration_authority"]=="experimental_only_no_canonical_core_write" and
            j["sensor_A_B_stream_order_only"] is True and
            j["sensor_A_B_physical_side_verified"] is False,"UNSUPPORTED_ESTIMATE_BOUNDARY")
    i=j["input"]
    require(i["resolution_sbs"]==[2560,720] and i["per_eye"]==[1280,720],"UNSUPPORTED_CAPTURE_MODE")
    require(type(i["square_size_physically_verified"]) is bool and decimal(i["square_size_mm_declared"])>0,
            "INVALID_SCALE_CLAIM")
    pairs=i["pairs_used"]
    require(type(pairs) is list and 1<=len(pairs)<=256 and
            all(type(x) is str and PAIR.fullmatch(x) for x in pairs) and len(set(pairs))==len(pairs),
            "INVALID_ESTIMATE_PAIR_REFS")
    require(type(j["metrics"]["valid_pairs"]) is int and j["metrics"]["valid_pairs"]==len(pairs),"PAIR_COUNT_MISMATCH")
    require(j["status"] in ("CANDIDATE_GOOD_GEOMETRY_NOT_PHYSICALLY_CERTIFIED","REVIEW_REQUIRED"),"ESTIMATE_STATUS")
    fit(j)
    # These are preserved raw fields, not guessed mixed-unit conversions.
    for side in ("A","B"):
        cam=j["camera_"+side]
        for v in flatten(cam["P_rectify"],3,4):decimal(v)
        roi=cam["roi"]
        require(type(roi) is list and len(roi)==4 and all(type(x) is int and x>=0 for x in roi),"ROI_SHAPE")
    for v in flatten(j["stereo"]["Q"],4,4):decimal(v)
    return j


def capture(raw):
    j=numbers(raw)
    require(j["schema"]=="openrgd.experimental.stereo_capture.v0.1" and j["capture_resolution"]==[2560,720] and
            j["inner_corners"]==[9,6] and type(j["rotate_each_degrees"]) is int and j["rotate_each_degrees"] in (0,180) and
            j["sensor_order_verified"] is False and j["non_actuating"] is True and
            j["timestamps"]=="host_monotonic_receipt_only_not_chronograf","UNSUPPORTED_CAPTURE_METADATA")
    rows=j["pairs"]
    require(type(rows) is list and 1<=len(rows)<=256,"CAPTURE_PAIR_LIMIT")
    ids=set();names=set()
    for p in rows:
        k=p["id"]
        require(type(k) is str and PAIR.fullmatch(k) and k not in ids,"DUPLICATE_OR_INVALID_PAIR")
        require(p["a"]==k+"_A.png" and p["b"]==k+"_B.png","PAIR_FILENAME_MISMATCH")
        t=p["host_receipt_monotonic_ns"]
        require(type(t) is int and 0<=t<2**64,"INVALID_RECEIPT_TICK")
        ids.add(k);names.update((p["a"],p["b"]))
    board=j.get("checkerboard_square_size_mm_declared")
    if board is not None:require(decimal(board)>0,"INVALID_CAPTURE_SCALE")
    return j,ids,names


def flatten(v,n,m):
    require(type(v) is list and len(v)==n and all(type(r) is list and len(r)==m for r in v),"MATRIX_SHAPE")
    return [x for r in v for x in r]


def typed_rows(j):
    result=[]
    def add(family,path,component,q,values,unit,rule,scale,convert=Decimal(1)):
        with localcontext() as ctx:
            ctx.prec=120
            ds=[decimal(x)*convert for x in values]
            rounded=[x.quantize(Decimal("0.000000000001"),rounding=ROUND_HALF_EVEN) for x in ds]
            error=max(abs(x-y) for x,y in zip(ds,rounded))
            v=[text_decimal(x) for x in rounded]
        if q["kind"]=="scalar":q["value"]=v[0]
        else:q["values"]=v
        typed={"family_id":family,"parameter_ref":path,"component_ref":component,"scope":None,
               "quantity":q,"uncertainty":{"kind":"unknown"}}
        # Use the actual 01C family/type rules. The synthetic manifest here
        # only selects historical unresolved scope semantics, no new body ID.
        validate_value(typed,{"mode":"historical_import","context":None})
        result.append({"source_pointer":path,"typed_value":typed,"source_unit":unit,"conversion_rule":rule,
                       "max_rounding_error_decimal":text_decimal(error),"scale_status":scale})
    plain="pixel_or_dimensionless";nominal="nominal_scale_not_physically_verified"
    for side in ("A","B"):
        cam=j["camera_"+side];frame="legacy:stream:"+side
        root="/camera_"+side
        add("camera.k",root+"/K",frame,{"kind":"matrix","semantic":"camera_intrinsic","rows":3,"cols":3,
            "frame_ref":frame+":pixel","units":["px"]*6+["1"]*3},flatten(cam["K"],3,3),
            "mixed:px,1","row_major_and_decimal_rounding",plain)
        d=cam["D"]
        require(type(d) is list and len(d)==5,"UNSUPPORTED_DISTORTION_LAYOUT")
        add("camera.distortion_coeffs",root+"/D",frame,{"kind":"vector","unit":"1","frame_ref":frame+":normalized"},
            d,"1","legacy_order_and_decimal_rounding",plain)
        add("stereo.rectification",root+"/R_rectify",frame,{"kind":"rotation_matrix","source_frame_ref":frame,
            "target_frame_ref":frame+":rectified","convention":"target_from_source"},
            flatten(cam["R_rectify"],3,3),"1","row_major_and_decimal_rounding",plain)
    a="legacy:stream:A";b="legacy:stream:B"
    add("sensor.relative_rotation","/stereo/R_A_to_B","legacy:stereo",
        {"kind":"rotation_matrix","source_frame_ref":a,"target_frame_ref":b,"convention":"target_from_source"},
        flatten(j["stereo"]["R_A_to_B"],3,3),"1","row_major_and_decimal_rounding",plain)
    t=j["stereo"]["T_A_to_B_m_nominal_scale"]
    require(type(t) is list and len(t)==3,"TRANSLATION_SHAPE")
    add("sensor.relative_translation","/stereo/T_A_to_B_m_nominal_scale","legacy:stereo",
        {"kind":"vector","unit":"m","frame_ref":b},t,"m","nominal_scale_preserved_and_decimal_rounding",nominal)
    add("stereo.baseline","/metrics/baseline_mm_nominal_scale","legacy:stereo",
        {"kind":"scalar","unit":"m","frame_ref":None},[j["metrics"]["baseline_mm_nominal_scale"]],
        "mm","exact_mm_to_m_then_decimal_rounding",nominal,Decimal("0.001"))
    return result


def reconcile(replay_raw,receipt_raw,*,capture_raw=None,original_raw=None,estimator_raw=None,image_manifest_raw=None):
    raw_inputs=[x for x in (replay_raw,receipt_raw,capture_raw,original_raw,estimator_raw,image_manifest_raw) if x is not None]
    require(all(type(x) is bytes and 0<len(x)<=LIMIT for x in raw_inputs) and sum(map(len,raw_inputs))<=TOTAL,
            "INPUT_LIMIT")
    r=numbers(receipt_raw);j=estimate(replay_raw)
    require(r["source_commit"] in ESTIMATOR_PINS,"UNREVIEWED_ESTIMATOR_COMMIT")
    require(all(r[k] is False for k in ("physical_scale_verified","sensor_order_verified","physical_calibration_certified")),
            "HISTORICAL_AUTHORITY_OVERCLAIM")
    require(type(r["capture_board_size_recorded"]) is bool and type(r["historical_operator_confirmation"]) is bool,
            "RECEIPT_CLAIM_TYPE")
    old=r["original_evidence"];capture_hash=digest(old["session_sha256"]);orig_hash=digest(old["estimate_sha256"])
    inv_hash=digest(old["images_sha256"]);est_hash=digest(r["estimator_sha256"])
    replay_mm=decimal(r["replay_square_mm_assumed"]);old_mm=decimal(r["historical_estimate_square_mm"])
    require(replay_mm>0 and old_mm>0 and replay_mm==decimal(j["input"]["square_size_mm_declared"]) and
            j["input"]["square_size_physically_verified"] is False,"REPLAY_SCALE_CLAIM_MISMATCH")
    # Replay receipt records the prior estimate's declared scale, not a
    # measurement. A different assumed scale is outside this exact replay case.
    require(replay_mm==old_mm,"REPLAY_CHANGED_ASSUMED_SCALE")
    require(j["software"]["opencv"]==r["opencv"],"REPLAY_OPENCV_CLAIM_MISMATCH")
    checks={"estimator_source_bytes":"not_supplied","capture_metadata":"not_supplied",
            "original_estimate":"not_supplied","image_inventory":"not_supplied","pair_metadata":"not_assessed",
            "capture_board_size":"unknown","replay_pair_count":len(j["input"]["pairs_used"]),
            "capture_pair_count":None,"replay_original_pair_sequence":"not_assessed"}
    reasons={"INDEPENDENT_PHYSICAL_SCALE_UNVERIFIED","PHYSICAL_SENSOR_ORDER_UNVERIFIED",
             "HOST_RECEIPT_NOT_EXPOSURE_TIME","HISTORICAL_INSTANCE_AND_FRAME_BINDING_UNRESOLVED",
             "NO_METROLOGICAL_VALIDATION_OR_CURRENT_APPLICABILITY","REPLAY_NOT_EXECUTED_BY_IMPORTER"}
    if estimator_raw is not None:
        require(sha(estimator_raw)==est_hash,"ESTIMATOR_RAW_HASH_MISMATCH")
        blob=hashlib.sha1(b"blob "+str(len(estimator_raw)).encode()+b"\0"+estimator_raw).hexdigest()
        require(blob==ESTIMATOR_PINS[r["source_commit"]],"ESTIMATOR_GIT_BLOB_MISMATCH")
        checks["estimator_source_bytes"]="matches_reviewed_git_blob"
    else:reasons.add("ESTIMATOR_BYTES_NOT_SUPPLIED")
    ids=None;names=None
    if capture_raw is not None:
        require(sha(capture_raw)==capture_hash,"CAPTURE_RAW_HASH_MISMATCH")
        s,ids,names=capture(capture_raw)
        board=s.get("checkerboard_square_size_mm_declared")
        require((board is not None)==r["capture_board_size_recorded"],"CAPTURE_SCALE_PRESENCE_CONFLICT")
        if board is not None:require(decimal(board)==replay_mm,"CAPTURE_SCALE_CONFLICT")
        checks.update(capture_metadata="exact_receipt_bytes",capture_pair_count=len(ids),
                      capture_board_size="declared_match" if board is not None else "not_recorded")
        require(set(j["input"]["pairs_used"])<=ids,"REPLAY_UNKNOWN_PAIR")
        checks["pair_metadata"]="exact_reference_subset"
    else:reasons.add("CAPTURE_METADATA_NOT_SUPPLIED")
    if not r["capture_board_size_recorded"]:reasons.add("HISTORICAL_CAPTURE_SCALE_NOT_RECORDED_CLAIM")
    if original_raw is not None:
        require(sha(original_raw)==orig_hash,"ORIGINAL_ESTIMATE_RAW_HASH_MISMATCH")
        o=estimate(original_raw)
        require(decimal(o["input"]["square_size_mm_declared"])==old_mm and
                o["input"]["square_size_physically_verified"]==r["historical_operator_confirmation"],
                "ORIGINAL_SCALE_CLAIM_CONFLICT")
        if ids is not None:require(set(o["input"]["pairs_used"])<=ids,"ORIGINAL_UNKNOWN_PAIR")
        checks["original_estimate"]="exact_receipt_bytes"
        checks["replay_original_pair_sequence"]=("same_declared_sequence" if o["input"]["pairs_used"]==j["input"]["pairs_used"]
                                                  else "different_declared_sequence")
        if checks["replay_original_pair_sequence"]!="same_declared_sequence":reasons.add("PAIR_SEQUENCE_CHANGED")
    else:reasons.add("ORIGINAL_ESTIMATE_NOT_SUPPLIED")
    if image_manifest_raw is not None:
        require(names is not None,"IMAGE_MANIFEST_NEEDS_CAPTURE_METADATA")
        manifest=decode(image_manifest_raw)
        require(set(manifest)==names and all(type(v) is str and HEX.fullmatch(v) for v in manifest.values()),
                "IMAGE_MANIFEST_REFERENCES_MISMATCH")
        # Previous local audit algorithm: sorted compact map of file name ->
        # unprefixed SHA256. This checks only the manifest, not image bytes.
        require(sha(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode())==inv_hash,
                "IMAGE_MANIFEST_DIGEST_MISMATCH")
        checks["image_inventory"]="declared_manifest_matches_receipt"
    else:reasons.add("IMAGE_MANIFEST_NOT_SUPPLIED")
    reasons.add("IMAGE_BYTES_AND_REPROJECTION_NOT_CHECKED")
    if r["historical_operator_confirmation"]:reasons.add("HISTORICAL_TRUE_FLAG_IS_OPERATOR_CLAIM")
    out={"schema_version":"cal.occhi-historical-review.v0.1-candidate",
         "original_claims":{"capture_raw_sha256":capture_hash,"original_estimate_raw_sha256":orig_hash,
             "image_inventory_sha256":inv_hash,"capture_board_size_recorded":r["capture_board_size_recorded"],
             "historical_estimate_square_mm":text_decimal(old_mm),"historical_operator_confirmation":r["historical_operator_confirmation"],
             "replay_square_mm_assumed":text_decimal(replay_mm),"source_commit":r["source_commit"],"estimator_sha256":est_hash},
         "artifacts":{"receipt_raw_sha256":sha(receipt_raw),"replay_raw_sha256":sha(replay_raw),
             "capture_raw_sha256":None if capture_raw is None else sha(capture_raw),
             "original_estimate_raw_sha256":None if original_raw is None else sha(original_raw),
             "estimator_raw_sha256":None if estimator_raw is None else sha(estimator_raw),
             "image_manifest_raw_sha256":None if image_manifest_raw is None else sha(image_manifest_raw)},
         "checks":checks,"estimates":typed_rows(j),"fit_metrics":fit(j),
         "retained_raw_fields":["/camera_A/P_rectify","/camera_B/P_rectify","/stereo/Q","/camera_A/roi","/camera_B/roi"],
         "reasons":sorted(reasons),"review_status":"REVIEW_REQUIRED","authority":{k:False for k in FLAGS}}
    base=read(met.REQUEST)
    reg=Registry(retrieve=no_fetch).with_resource(base["$id"],Resource.from_contents(base))
    sch=read(HERE/"schemas/occhi-historical-review.v0.1-candidate.schema.json")
    Draft202012Validator(sch,registry=reg).validate(out)
    return out


def local_bytes(path):
    if path is None:return None
    require(path.is_file() and not path.is_symlink(),"REGULAR_EXPLICIT_INPUT_REQUIRED")
    with path.open("rb") as f:
        raw=f.read(LIMIT+1)
    require(0<len(raw)<=LIMIT,"INPUT_LIMIT")
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--replay",type=Path,required=True)
    p.add_argument("--reconciliation",type=Path,required=True)
    for name in ("capture","original","estimator","image-manifest"):
        p.add_argument("--"+name,type=Path)
    a=p.parse_args()
    try:
        result=reconcile(local_bytes(a.replay),local_bytes(a.reconciliation),capture_raw=local_bytes(a.capture),
                         original_raw=local_bytes(a.original),estimator_raw=local_bytes(a.estimator),
                         image_manifest_raw=local_bytes(a.image_manifest))
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError,ValidationError,ArithmeticError) as e:
        # Do not echo raw submitted values, paths or private content.
        p.exit(2,"historical review rejected: "+type(e).__name__+"\n")


if __name__=="__main__":main()
