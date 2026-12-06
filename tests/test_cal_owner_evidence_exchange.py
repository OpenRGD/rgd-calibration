"""01E.3B.2A: actual owner-source negative exchange, synthetic lab only.

The tests own a disposable RI store, its opaque local owner and channels.
CAL receives only the explicitly selected historical declaration/bytes,
never a store, reader, channel, filesystem path or credential. There is no
positive joint/encoder admission in the reviewed owner profile.
"""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

import test_cal_passive_reference as cal_fixture
import test_scoped_twin_comparison as metrology

p=cal_fixture.p
RI=p.joint.app.exact_checkout(Path(os.environ["CAL_01E3B2_RI"]),
                              "bb8a48037bd309d739b66ca36132bb2e6b288b38")
sys.path.insert(0,str(RI/"src"))
sys.path.insert(0,str(RI/"tests_access"))
import test_evidence_access as owner_fixture
from reality_ingress import evidence_access as access
from reality_ingress.generic import SAMPLE_SCHEMA, canonical_json, record_sample
from reality_ingress.consumer_ref import verified_ref_from_store, unverified_ref_from_envelope
from reality_ingress.evidence import EvidenceStore, IntegrityError

raw=p.encode
cp=cal_fixture.cp
PURPOSE="calibration"
# Use an explicit runtime guard, not assert, so -O runs retain the boundary.
p.require(Path(access.__file__).resolve().is_relative_to(RI/"src/reality_ingress") and
          Path(owner_fixture.__file__).resolve().is_relative_to(RI/"tests_access"),
          "RI_OWNER_MODULE_COLLISION")


def sample(modality="joint_state",*,sequence=2**53+1,tick=2**64-2):
    # A generic synthetic JSON source record. This is intentionally NOT
    # a proposed native encoder wire format or actual raw transport bytes.
    return {"schema_ref_str":SAMPLE_SCHEMA,"producer_str":"fixture.cal.owner.exchange",
            "source":{"source_id_str":"fixture.source","modality_str":modality,
                      "reference_frame_id_str":"joint-frame","sample_sequence_uint":sequence},
            "temporal_binding":{"received_monotonic_ns":tick,"received_unix_estimate_ns":0,
                "host_wall_pair_span_ns":0,"clock_domain_ref":{"clock_kind_enum_str":"MONOTONIC",
                   "clock_domain_id_str":"fixture-clock","boot_id_str":"fixture-boot"},
                "source_time":None,"source_time_status_str":"UNKNOWN_NOT_EXPOSED_BY_SOURCE"},
            "payload":{"fixture":True,"joint_ref":"axis","position_rad":0.125,"native_count_claim":1234}}


class Tests(unittest.TestCase):
    def setUp(self):
        f=owner_fixture.AccessTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.ri=f
        c=cal_fixture.Tests()
        c.setUp()
        self.addCleanup(c.doCleanups)
        self.cal=c

    def snapshot(self):
        return {x.relative_to(self.ri.store.root).as_posix():x.read_bytes()
                for x in self.ri.store.root.rglob("*") if x.is_file()}

    def generic(self,modality="joint_state",**kw):
        row=sample(modality,**kw)
        env,created=record_sample(self.ri.store,row)
        self.assertTrue(created)
        ref=verified_ref_from_store(self.ri.store,env["observation_id_str"])
        self.assertEqual(ref["payload_sha256_hex"],p.sha(canonical_json(row))[7:])
        self.assertEqual(ref["integrity_status"],"verified_local_hash")
        self.assertEqual(ref["origin_status"],"unknown")
        return row,env,ref

    def register(self,ref,*,payload=True):
        self.ri.reader.register_evidence(self.ri.owner,canonical_json(ref),
            purposes=frozenset({PURPOSE}),retention_seconds=60,
            metadata_consent=True,payload_consent=payload)

    def grant(self,obs=None,*,payload=True,ttl=30):
        return self.ri.reader.grant(self.ri.owner,self.ri.obs if obs is None else obs,
                                    purpose=PURPOSE,payload=payload,ttl_seconds=ttl,max_reads=4)

    def read(self,channel,obs=None,*,payload=True,purpose=PURPOSE):
        return self.ri.reader.read(channel,self.ri.obs if obs is None else obs,
                                    purpose=purpose,include_payload=payload)

    def no_bytes(self,v):
        self.assertIn(v.status,("BLOCKED","UNAVAILABLE"))
        self.assertIsNone(v.reference_json)
        self.assertIsNone(v.payload_bytes)
        self.assertFalse(v.erasure_verified)
        self.assertFalse(v.source_verified)
        self.assertFalse(v.robot_binding_verified)
        self.assertFalse(v.history_committed)
        self.assertFalse(v.actuation_enabled)

    def unresolved(self,declared_bytes,*,native=True,pass_packet=False,**kw):
        # The commitment is only a declaration, not a CAL-issued access grant.
        # Passing actual unsupported bytes is deliberately a negative test.
        f=self.cal.fixture(pos=declared_bytes,kind="owner_observation_unresolved",
                            pid="CAL-PROC-ENCODER-01" if native else "CAL-PROC-RANGE-01")
        if pass_packet:
            f[3][f[0]["links"][0]["evidence_event"]["event_id"]]=declared_bytes
        if pass_packet:
            with self.assertRaisesRegex(ValueError,"UNSUPPORTED_OWNER_PAYLOAD"):
                self.cal.call(f,**kw)
            return
        before=self.snapshot()
        out=self.cal.call(f,**kw)
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(out["pair_status"],"incomplete_or_unresolved")
        row=out["observations"][0]
        self.assertEqual(row["status"],"owner_contract_unresolved")
        self.assertIsNone(row["value"])
        self.assertIsNone(row["unit"])
        self.assertIsNone(row["inspected_artifact_sha256"])
        self.assertFalse(out["authority"]["native_encoder_resolution_verified"])
        self.assertFalse(out["authority"]["independent_reference_verified"])
        self.assertFalse(out["authority"]["current_access_verified"])
        self.assertFalse(out["authority"]["metrology_certified"])
        self.assertIsNone(out["qualified_measurement_time"])
        return out

    def test_generic_joint_hash_verified_but_owner_registration_refused(self):
        _,env,ref=self.generic()
        self.assertEqual(ref["sample_sequence"],2**53+1)
        self.assertEqual(ref["time"]["received_monotonic_ns"],2**64-2)
        for payload in (False,True):
            with self.subTest(payload=payload), self.assertRaisesRegex(access.AccessError,"INVALID_REFERENCE_PROFILE"):
                self.register(ref,payload=payload)
        with self.assertRaisesRegex(access.AccessError,"POLICY_DENIED"):
            self.grant(env["observation_id_str"])
        with patch.object(self.ri.reader,"_read_at",side_effect=AssertionError("denied I/O")):
            v=self.read(object(),env["observation_id_str"])
            self.no_bytes(v)
        self.unresolved(canonical_json(ref),native=False)

    def test_generic_encoder_record_does_not_establish_native_count(self):
        row,_,ref=self.generic("encoder")
        with self.assertRaisesRegex(access.AccessError,"INVALID_REFERENCE_PROFILE"):
            self.register(ref)
        self.unresolved(canonical_json(ref))
        self.unresolved(canonical_json(row),pass_packet=True)

    def test_generic_modality_label_cannot_bypass_original_imu_profile(self):
        _,env,ref=self.generic("imu")
        # A04 permits metadata for IMU labels, but original bounded payload
        # validation rejects this generic joint-shaped content.
        self.register(ref)
        ch=self.grant(env["observation_id_str"])
        meta=self.read(ch,env["observation_id_str"],payload=False)
        self.assertEqual(meta.status,"REFERENCE_ONLY")
        self.assertIsNone(meta.payload_bytes)
        denied=self.read(ch,env["observation_id_str"])
        self.no_bytes(denied)
        self.assertEqual(denied.status,"UNAVAILABLE")
        self.assertEqual(denied.availability,"CORRUPT_OR_UNSUPPORTED")
        self.unresolved(meta.reference_json,pass_packet=True)

    def test_actual_calibration_purpose_imu_payload_not_joint_source(self):
        self.register(self.ri.ref)
        ch=self.grant()
        v=self.read(ch)
        self.assertEqual(v.status,"PAYLOAD_RESOLVED")
        self.assertEqual(v.integrity_scope,"SELECTED_LOCAL_SNAPSHOT")
        self.assertEqual(v.payload_bytes,canonical_json(self.ri.row))
        self.unresolved(v.reference_json)
        self.unresolved(v.payload_bytes,pass_packet=True)

    def test_metadata_scope_not_payload_or_encoder_value(self):
        self.register(self.ri.ref,payload=False)
        ch=self.grant(payload=False)
        v=self.read(ch,payload=False)
        self.assertEqual(v.status,"REFERENCE_ONLY")
        self.assertIsNone(v.payload_bytes)
        self.assertEqual(json.loads(v.reference_json)["integrity_status"],"not_verified")
        self.no_bytes(self.read(ch))
        self.unresolved(v.reference_json)

    def test_wrong_purpose_refusal_no_content_or_native_fallback(self):
        self.register(self.ri.ref)
        ch=self.grant()
        with patch.object(self.ri.reader,"_read_at",side_effect=AssertionError("wrong purpose I/O")):
            v=self.read(ch,purpose="diagnostics")
        self.no_bytes(v)
        self.assertEqual(v.availability,"NOT_AUTHORIZED")
        # Already-held declaration remains unresolved; not a new owner read.
        self.unresolved(canonical_json(self.ri.ref))

    def test_revocation_does_not_renew_cached_owner_view(self):
        self.register(self.ri.ref)
        ch=self.grant()
        old=self.read(ch)
        self.assertEqual(old.status,"PAYLOAD_RESOLVED")
        self.ri.reader.revoke(self.ri.owner,ch)
        with patch.object(self.ri.reader,"_read_at",side_effect=AssertionError("revoked I/O")):
            self.no_bytes(self.read(ch))
        self.unresolved(old.reference_json)
        self.unresolved(old.payload_bytes,pass_packet=True)

    def test_expiry_during_selected_read_returns_no_bytes(self):
        self.register(self.ri.ref)
        ch=self.grant(ttl=1)
        original=self.ri.reader._resolve
        def delayed(*args):
            v=original(*args)
            self.ri.clock.advance(1)
            return v
        with patch.object(self.ri.reader,"_resolve",side_effect=delayed):
            v=self.read(ch)
        self.no_bytes(v)
        self.assertEqual(v.reason,"LEASE_EXPIRED")
        self.assertEqual(self.ri.reader.stats(self.ri.owner)["payload_bytes_released"],0)
        self.unresolved(canonical_json(self.ri.ref))

    def test_reported_erasure_is_not_core_d_erase_proof(self):
        self.register(self.ri.ref)
        ch=self.grant()
        self.ri.reader.withhold(self.ri.owner,self.ri.obs,scope="metadata",state="ERASURE_REPORTED")
        v=self.read(ch)
        self.no_bytes(v)
        self.assertEqual(v.availability,"ERASURE_REPORTED")
        self.assertTrue(self.ri.payload_path.exists())
        # No A04 -> Core-D availability conversion or erasure assertion.
        self.unresolved(canonical_json(self.ri.ref))

    def test_redacted_payload_metadata_not_native(self):
        self.register(self.ri.ref)
        ch=self.grant()
        self.ri.reader.withhold(self.ri.owner,self.ri.obs,scope="payload",state="REDACTED")
        v=self.read(ch)
        self.no_bytes(v)
        self.assertEqual(v.availability,"REDACTED")
        meta=self.read(ch,payload=False)
        self.assertEqual(meta.status,"REFERENCE_ONLY")
        self.unresolved(meta.reference_json)

    def test_actual_corruption_denied_cached_ref_stays_unqualified(self):
        self.register(self.ri.ref)
        ch=self.grant()
        v=self.read(ch)
        self.assertEqual(v.status,"PAYLOAD_RESOLVED")
        self.ri.payload_path.write_bytes(b"fixture-corrupted")
        self.no_bytes(self.read(ch))
        with self.assertRaises(IntegrityError):
            verified_ref_from_store(self.ri.store,self.ri.obs)
        self.unresolved(v.reference_json)
        self.unresolved(v.payload_bytes,pass_packet=True)

    def test_idempotent_generic_replay_and_reference_variants_not_new_native_inputs(self):
        row,env,ref=self.generic()
        replay,created=record_sample(self.ri.store,row)
        self.assertFalse(created)
        self.assertEqual(replay,env)
        unverified=unverified_ref_from_envelope(env)
        self.assertNotEqual(canonical_json(unverified),canonical_json(ref))
        self.assertEqual(unverified["observation_id"],ref["observation_id"])
        self.assertEqual(unverified["payload_sha256_hex"],ref["payload_sha256_hex"])
        for variant in (unverified,ref):
            self.unresolved(canonical_json(variant))
            self.unresolved(canonical_json(variant),pass_packet=True)

    def test_owner_ref_not_legacy_position_schema(self):
        _,_,ref=self.generic()
        f=self.cal.fixture(pos=canonical_json(ref))
        with self.assertRaises(ValidationError):
            self.cal.call(f)

    def test_independent_reference_label_not_instrument_decode(self):
        # Even genuine RI canonical bytes may be relabelled by a caller in
        # an opaque transcription claim. The B.1 reviewer must never treat
        # that local metadata pairing as verified instrument independence.
        row,_,_=self.generic()
        content=canonical_json(row)
        position_bytes=cal_fixture.position()
        pid="CAL-PROC-RANGE-01"
        c,roles=self.cal.f.chain(pid)
        c.prepare()
        def add_bytes(data,role,source,purpose,origin):
            e={"source_ref":source,"content_sha256":p.sha(data),
               "digest_interpretation":"raw_bytes_sha256_review","origin":origin,"purpose":purpose,
               "source_time_ref":None,"clock_domain_ref":"fixture-clock","boot_ref":"fixture-boot"}
            ref=c.add("evidence",e)
            roles.append({"evidence_event":ref,"role":role})
            return ref
        a=add_bytes(position_bytes,"joint_coordinate_observation","fixture-position","estimation","unknown")
        m=add_bytes(b"fixture method","method_context","fixture-method","estimation","derived")
        c.add("begin_estimation",{})
        est=c.estimate_value(self.cal.f.f.value("joint.observed_range_lower","0.125","rad"),[a,m])
        c.add("begin_validation",{})
        r=add_bytes(content,"independent_reference","fixture-generic-ri-record","validation","human_measurement")
        c.validations.append(c.add("validation",{"estimate_ref":est,"method":"independent_reference",
            "protocol_ref":cal_fixture.art("protocol"),"reported_outcome":"pass_claim",
            "evidence_refs":[r],"comparison_request":None}))
        c.finish_all()
        b=self.cal.f.bind(c,roles,pid)
        q={"schema_version":"cal.passive-reference-review.v0.1-candidate",
           "procedure_binding_raw_sha256":p.sha(raw(b)),"manifest_raw_sha256":p.sha(raw(c.m)),
           "selected_estimate":est,"links":[
               {"evidence_event":a,"role":"joint_coordinate_observation","record_kind":"legacy_cal_position",
                "source_claim_ref":"fixture-position","joint_ref":"axis","coordinate_ref":"joint-axis",
                "frame_ref":"joint-frame","reference_reading":None},
               {"evidence_event":r,"role":"independent_reference","record_kind":"independent_reference_declaration",
                "source_claim_ref":"fixture-transcription","joint_ref":"axis","coordinate_ref":"joint-axis",
                "frame_ref":"joint-frame","reference_reading":{
                    "original_artifact":{"ref":"fixture-generic-ri-record","raw_sha256":p.sha(content)},
                    "reading_value":"0.124","unit":"rad","uncertainty":{"kind":"standard_uncertainty",
                        "value":"0.001","unit":"rad","method_ref":cal_fixture.art("uncertainty")},
                    "instrument_claim":cal_fixture.art("unverified-instrument"),
                    "method_ref":cal_fixture.art("unverified-method"),"reference_kind":"external_measurement_claim"}}],
           "grants_authority":False}
        out=self.cal.call((cp(q),cp(b),c,{a["event_id"]:position_bytes,r["event_id"]:content}))
        self.assertEqual(out["pair_status"],"declared_pair_metadata_only")
        self.assertEqual(out["observations"][1]["status"],"reference_transcription_only")
        self.assertFalse(out["authority"]["independent_reference_verified"])
        self.assertFalse(out["authority"]["metrology_certified"])
        self.assertFalse(out["authority"]["origin_verified"])
        self.assertIsNone(out["qualified_measurement_time"])

    def test_core_d_hold_on_owner_bytes_precedes_cal_parser(self):
        _,_,ref=self.generic()
        f=self.cal.fixture(pos=canonical_json(ref),kind="owner_observation_unresolved",
                            pid="CAL-PROC-ENCODER-01")
        key=f[0]["links"][0]["evidence_event"]["event_id"]
        # Exact owner artifact already declared but not admitted. Even if
        # supplied despite the hold, CAL must not inspect it.
        f[3][key]=canonical_json(ref)
        c=f[2]
        ep=next(e["payload"] for e in c.events if e["event_id"]==key)
        hold=raw(cal_fixture.previous.previous.old.sessions.availability(ep))
        with patch.object(cal_fixture.R,"read_row",side_effect=AssertionError("held payload inspected")):
            out=self.cal.call(f,availability=[hold])
        self.assertEqual(out["pair_status"],"withheld_for_review")
        self.assertTrue(all(x["inspected_artifact_sha256"] is None for x in out["observations"]))

    def test_prop_o01_covariance_is_not_residual_error_bound(self):
        r=metrology.request()
        r["target"]["uncertainty"]={"kind":"covariance","basis_ref":metrology.artifact("basis"),
                                    "axes":["axis"],"axis_units":["rad"],"values":["0.000001"]}
        r["policies"]=[]
        out=metrology.run(r)
        self.assertEqual(out["metrics"][0]["numerical_result"],"not_assessed")
        self.assertIn("missing_metric_policy",out["reasons"])
        self.assertTrue(all(v is False for v in out["authority"].values()))

    def test_prop_o01_exact_bound_classifies_only_declared_scope(self):
        r=metrology.request(qb=metrology.quantity("0.006"))
        out=metrology.run(r)
        self.assertEqual(out["metrics"][0]["numerical_result"],"indeterminate")
        r["target"]["scope"]["comparison_context"]=metrology.artifact("different-condition")
        out=metrology.run(r)
        self.assertEqual(out["metrics"],[])
        self.assertIn("scope_mismatch",out["reasons"])

    def test_prop_o01_receipt_not_qualified_time_or_physical_origin(self):
        r=metrology.request()
        r["target"]["origin"]="derived"
        out=metrology.run(r)
        self.assertEqual(out["metrics"],[])
        self.assertIn("observed_origin_incompatible",out["reasons"])
        r=metrology.request()
        r["target"]["observation_time_ref"]=None
        out=metrology.run(r)
        self.assertEqual(out["metrics"],[])
        self.assertIn("observed_missing_evidence_or_time",out["reasons"])


if __name__=="__main__":unittest.main()
