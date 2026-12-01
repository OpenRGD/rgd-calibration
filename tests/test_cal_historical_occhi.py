"""Historical adapter uses synthetic metadata and the actual pinned estimator bytes."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools/sessions"))
import historical_occhi as h
import session as s

PIN="971c8c689942730b0a903c02fc2270d84a6c5ccb"
ESTIMATOR=(Path(os.environ["CAL_01D2_LEGACY"])/"tools/occhi_stereo/occhi_stereo.py").read_bytes()
I3=[[1,0,0],[0,1,0],[0,0,1]]
def cp(x):return copy.deepcopy(x)
def raw(x):return s.encode(x)
def hx(x):return hashlib.sha256(x).hexdigest()

def fixture():
    pairs=[{"id":f"pair_{i:03d}","a":f"pair_{i:03d}_A.png","b":f"pair_{i:03d}_B.png",
            "host_receipt_monotonic_ns":100+i} for i in (1,2,3)]
    capture={"schema":"openrgd.experimental.stereo_capture.v0.1","capture_resolution":[2560,720],
             "requested_fps":30,"inner_corners":[9,6],"rotate_each_degrees":180,
             "sensor_order_verified":False,"timestamps":"host_monotonic_receipt_only_not_chronograf",
             "non_actuating":True,"pairs":pairs}
    cam={"K":[[700.12345678901234,0,600],[0,700,360],[0,0,1]],"D":[0.1,-0.01,0,0,0.001],
         "R_rectify":cp(I3),"P_rectify":[[700,0,600,0],[0,700,360,0],[0,0,1,0]],"roi":[0,0,1280,720]}
    replay={"schema":"openrgd.experimental.stereo_estimate.v0.1",
            "status":"CANDIDATE_GOOD_GEOMETRY_NOT_PHYSICALLY_CERTIFIED",
            "calibration_authority":"experimental_only_no_canonical_core_write",
            "sensor_A_B_physical_side_verified":False,"sensor_A_B_stream_order_only":True,
            "input":{"resolution_sbs":[2560,720],"per_eye":[1280,720],"square_size_mm_declared":20.0,
                     "square_size_physically_verified":False,"sessions":"synthetic-only","pairs_used":[p["id"] for p in pairs]},
            "metrics":{"valid_pairs":3,"rms_A_px":0.3,"rms_B_px":0.2,"rms_stereo_px":0.6,
                       "rectified_vertical_median_px":0.4,"rectified_vertical_p95_px":1.7,"baseline_mm_nominal_scale":61.0},
            "camera_A":cp(cam),"camera_B":cp(cam),"stereo":{"R_A_to_B":cp(I3),"T_A_to_B_m_nominal_scale":[0.061,0,0],
                     "Q":[[1,0,0,0],[0,1,0,0],[0,0,0,700],[0,0,16,0]]},"software":{"opencv":"fixture","python":"fixture"}}
    original=cp(replay);original["input"]["square_size_physically_verified"]=True
    manifest={p[k]:hx(p[k].encode()) for p in pairs for k in ("a","b")}
    receipt={"source_commit":PIN,"estimator_sha256":hx(ESTIMATOR),
             "original_evidence":{"session_sha256":hx(raw(capture)),"estimate_sha256":hx(raw(original)),
                 "images_sha256":hx(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode())},
             "capture_board_size_recorded":False,"historical_estimate_square_mm":20.0,"historical_operator_confirmation":True,
             "replay_square_mm_assumed":20.0,"physical_scale_verified":False,"sensor_order_verified":False,
             "opencv":"fixture","numpy":"fixture","physical_calibration_certified":False}
    return capture,original,replay,manifest,receipt

class HistoricalTests(unittest.TestCase):
    def setUp(self):self.c,self.o,self.r,self.m,self.receipt=fixture()
    def call(self,full=True,**changes):
        args={"capture_raw":raw(self.c),"original_raw":raw(self.o),"image_manifest_raw":raw(self.m),
              "estimator_raw":ESTIMATOR} if full else {"estimator_raw":ESTIMATOR}
        args.update(changes)
        out=h.reconcile(raw(self.r),raw(self.receipt),**args)
        self.assertFalse(any(out["authority"].values()))
        self.assertEqual(out["review_status"],"REVIEW_REQUIRED")
        return out
    def test_replay_only_preserves_missing(self):
        out=self.call(False)
        self.assertEqual(out["checks"]["estimator_source_bytes"],"matches_reviewed_git_blob")
        self.assertEqual(out["checks"]["capture_metadata"],"not_supplied")
        self.assertEqual(out["checks"]["original_estimate"],"not_supplied")
        self.assertTrue(out["original_claims"]["historical_operator_confirmation"])
        self.assertIsNone(out["artifacts"]["capture_raw_sha256"])
        self.assertEqual(len(out["estimates"]),9)
        self.assertTrue(all(e["typed_value"]["scope"] is None and e["typed_value"]["uncertainty"]=={"kind":"unknown"}
                            for e in out["estimates"]))
    def test_full_metadata_not_capture_verification(self):
        out=self.call()
        self.assertEqual(out["checks"]["capture_board_size"],"not_recorded")
        self.assertEqual(out["checks"]["pair_metadata"],"exact_reference_subset")
        self.assertEqual(out["checks"]["image_inventory"],"declared_manifest_matches_receipt")
        self.assertEqual(out["checks"]["replay_original_pair_sequence"],"same_declared_sequence")
        self.assertFalse(out["authority"]["computational_replay_verified"])
    def test_legacy_rounding_and_scale(self):
        out=self.call(False);rows={x["source_pointer"]:x for x in out["estimates"]}
        self.assertEqual(rows["/metrics/baseline_mm_nominal_scale"]["typed_value"]["quantity"]["value"],"0.061000000000")
        self.assertEqual(rows["/metrics/baseline_mm_nominal_scale"]["scale_status"],"nominal_scale_not_physically_verified")
        self.assertNotEqual(rows["/camera_A/K"]["max_rounding_error_decimal"],"0")
    def test_capture_hash_mismatch(self):
        self.c["requested_fps"]=25
        with self.assertRaisesRegex(ValueError,"CAPTURE_RAW_HASH_MISMATCH"):self.call()
    def test_original_hash_mismatch(self):
        self.o["input"]["square_size_mm_declared"]=25
        with self.assertRaisesRegex(ValueError,"ORIGINAL_ESTIMATE_RAW_HASH_MISMATCH"):self.call()
    def test_unknown_estimator_commit(self):
        self.receipt["source_commit"]="0"*40
        with self.assertRaisesRegex(ValueError,"UNREVIEWED_ESTIMATOR_COMMIT"):self.call(False)
    def test_estimator_tamper(self):
        bad=ESTIMATOR+b"\n";self.receipt["estimator_sha256"]=hx(bad)
        with self.assertRaisesRegex(ValueError,"ESTIMATOR_GIT_BLOB_MISMATCH"):self.call(False,estimator_raw=bad)
    def test_no_physical_promotion(self):
        self.receipt["physical_scale_verified"]=True
        with self.assertRaisesRegex(ValueError,"HISTORICAL_AUTHORITY_OVERCLAIM"):self.call(False)
    def test_replay_scale_conflict(self):
        self.r["input"]["square_size_mm_declared"]=25
        with self.assertRaisesRegex(ValueError,"REPLAY_SCALE_CLAIM_MISMATCH"):self.call(False)
    def test_legacy_true_flag_not_replay_verification(self):
        self.r["input"]["square_size_physically_verified"]=True
        with self.assertRaisesRegex(ValueError,"REPLAY_SCALE_CLAIM_MISMATCH"):self.call(False)
    def test_unknown_pair(self):
        self.r["input"]["pairs_used"][1]="pair_999"
        with self.assertRaisesRegex(ValueError,"REPLAY_UNKNOWN_PAIR"):self.call()
    def test_duplicate_pair(self):
        self.r["input"]["pairs_used"][1]=self.r["input"]["pairs_used"][0]
        with self.assertRaisesRegex(ValueError,"INVALID_ESTIMATE_PAIR_REFS"):self.call()
    def test_traversal_filename(self):
        self.c["pairs"][0]["a"]="../private.png";self.receipt["original_evidence"]["session_sha256"]=hx(raw(self.c))
        with self.assertRaisesRegex(ValueError,"PAIR_FILENAME_MISMATCH"):self.call()
    def test_image_manifest_not_images(self):
        self.m["pair_001_A.png"]="0"*64
        with self.assertRaisesRegex(ValueError,"IMAGE_MANIFEST_DIGEST_MISMATCH"):self.call()
    def test_invalid_rotation(self):
        self.r["stereo"]["R_A_to_B"][0][0]=-1
        with self.assertRaisesRegex(ValueError,"rotation matrix not proper"):self.call(False)
    def test_capture_scale_presence_conflict(self):
        self.c["checkerboard_square_size_mm_declared"]=25;self.receipt["original_evidence"]["session_sha256"]=hx(raw(self.c))
        with self.assertRaisesRegex(ValueError,"CAPTURE_SCALE_PRESENCE_CONFLICT"):self.call()
    def test_missing_mixed_matrix(self):
        del self.r["stereo"]["Q"]
        with self.assertRaises(KeyError):self.call(False)

if __name__=="__main__":unittest.main()
