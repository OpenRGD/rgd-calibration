"""Actual pinned historical schemas and CAL procedure/session review; synthetic."""
import copy
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

import test_cal_procedure_registry as previous
import passive_reference as p

R=p.Reviewer(core=previous.previous.old.previous.CORE,evol=previous.previous.old.previous.EVOL,
             history=Path(os.environ["CAL_01D2_HISTORY"]),cal_position=Path(os.environ["CAL_01E3B_POSITION"]),
             console=Path(os.environ["CAL_01E3B_CONSOLE"]))
raw=p.encode
cp=copy.deepcopy
art=previous.art
H=lambda x:"sha256:"+x*64


def position(**kw):
    d={"joint_ref":"axis","boot_id":"fixture-boot","position_rad":0.125,
       "observed_at_monotonic_ns":2**53+1,"reference_kind":"absolute_encoder",
       "evidence_ids":["fixture-original-evidence"]}
    d.update(kw)
    return raw(d)


class Tests(unittest.TestCase):
    def setUp(self):
        self.f=previous.Tests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def console(self,**kw):
        model=self.f.f.model
        d={"schema_version":"console.physical-observation.v0.1-candidate",
           "robot_instance_id":model["context"]["instance_scope"]["instance_ref"],
           "provider_id":"fixture-provider","provider_instance_id":"fixture-source",
           "source_kind":"physical","source_verified":False,"clock_domain":"fixture-clock",
           "observed_at":None,"received_at":"2026-12-02T00:00:00Z","sequence":1,
           "logical_component_id":"axis","mapping_verified":False,"quantity":"joint.position",
           "position_reference":"absolute_joint","value":0.125,"unit":"rad",
           "quality":"observed","actuation_enabled":False}
        d.update(kw);return raw(d)

    def fixture(self,*,pos=None,kind="legacy_cal_position",pid="CAL-PROC-RANGE-01",complete=True,
                reference=True,ref_count=1,boot="fixture-boot",clock="fixture-clock",
                ref_unit="rad",uncertainty=None,same_source=False,extra_hold=None):
        pos=position() if pos is None else pos
        c,roles=self.f.chain(pid);c.prepare()
        packets={};links=[]
        def evidence(content,role,source_ref,origin,purpose="estimation"):
            ep={"source_ref":source_ref,"content_sha256":p.sha(content),
                "digest_interpretation":"raw_bytes_sha256_review","origin":origin,"purpose":purpose,
                "source_time_ref":None,"clock_domain_ref":clock,"boot_ref":boot}
            ref=c.add("evidence",ep);roles.append({"evidence_event":ref,"role":role})
            return ref
        def link(ref,role,kind,source,reading=None,coord="joint-axis",frame="joint-frame"):
            links.append({"evidence_event":ref,"role":role,"record_kind":kind,"source_claim_ref":source,
                          "joint_ref":"axis","coordinate_ref":coord,"frame_ref":frame,"reference_reading":reading})
        native=pid=="CAL-PROC-ENCODER-01"
        role="native_encoder_observation" if native else "joint_coordinate_observation"
        a=evidence(pos,role,"fixture-position-original","unknown")
        link(a,role,kind,"fixture-source",coord="motor-axis" if native else "joint-axis",
             frame="motor-frame" if native else "joint-frame")
        if kind!="owner_observation_unresolved":packets[a["event_id"]]=pos
        m=evidence(b"fixture method","method_context","fixture-method","derived")
        if extra_hold is not None:evidence(extra_hold,"response_hypothesis","fixture-held-dependency","derived")
        c.add("begin_estimation",{})
        val=(self.f.f.value("encoder.zero_native","100","count","motor-axis","motor-frame") if native
             else self.f.f.value("joint.mechanical_zero" if pid=="CAL-PROC-DATUM-01" else
                              "joint.observed_range_lower","0.125","rad"))
        est=c.estimate_value(val,[a,m])
        if complete:
            c.add("begin_validation",{})
            vs=[]
            for i in range(ref_count if reference else 0):
                content=("fixture independent reading "+str(i)).encode()
                r=evidence(content,"independent_reference","fixture-independent-"+str(i),
                           "human_measurement","validation")
                u={"kind":"standard_uncertainty","value":"0.001","unit":ref_unit,"method_ref":art("uncertainty-method")} if uncertainty is None else cp(uncertainty)
                d={"original_artifact":{"ref":"fixture-independent-"+str(i),"raw_sha256":p.sha(content)},
                    "reading_value":"0.124","unit":ref_unit,"uncertainty":u,
                    "instrument_claim":art("fixture-instrument"),"method_ref":art("fixture-reference-method"),
                    "reference_kind":"external_measurement_claim"}
                link(r,"independent_reference","independent_reference_declaration",
                     "fixture-source" if same_source else "fixture-independent-instrument-"+str(i),d)
                packets[r["event_id"]]=content;vs.append(r)
            c.validations.append(c.add("validation",{"estimate_ref":est,
                "method":"independent_reference" if vs else "schema_review",
                "protocol_ref":art("fixture-protocol"),"reported_outcome":"pass_claim",
                "evidence_refs":vs,"comparison_request":None}))
            c.finish_all()
        b=self.f.bind(c,roles,pid)
        q={"schema_version":"cal.passive-reference-review.v0.1-candidate",
           "procedure_binding_raw_sha256":p.sha(raw(b)),"manifest_raw_sha256":p.sha(raw(c.m)),
           "selected_estimate":est,"links":links,"grants_authority":False}
        # Detach the wire request and binding from fixture chain objects.
        # Negative mutations must change only the selected artifact.
        return cp(q),cp(b),c,packets

    def call(self,f,**kw):
        q,b,c,packets=f
        options={"packets":packets};options.update(kw)
        model=self.f.f
        before={x.relative_to(model.old.f.spec).as_posix():x.read_bytes()
                for x in model.old.f.spec.rglob("*") if x.is_file()}
        out=R.review(raw(q),raw(b),raw(c.m),[raw(e) for e in c.events],model.model_raw,
                     model.body_raw,bundle=model.old.f.bundle,source_profile_raw=model.policy,**options)
        after={x.relative_to(model.old.f.spec).as_posix():x.read_bytes()
               for x in model.old.f.spec.rglob("*") if x.is_file()}
        self.assertEqual(before,after)
        self.assertTrue(all(v is False for v in out["authority"].values()))
        self.assertIsNone(out["qualified_measurement_time"])
        self.assertEqual(out["freshness"],"UNKNOWN")
        self.assertEqual(out["physical_execution"],"HOLD")
        self.assertEqual(out["request_raw_sha256"],p.sha(raw(q)))
        return out

    def denied(self,f,code,**kw):
        with self.assertRaisesRegex(ValueError,code):self.call(f,**kw)

    def test_exact_legacy_and_reference_metadata_pair(self):
        f=self.fixture()
        x=self.call(f)
        self.assertEqual(x["pair_status"],"declared_pair_metadata_only")
        self.assertEqual(x["observations"][0]["status"],"legacy_position_claim_only")
        self.assertEqual(x["observations"][0]["value"],"0.125")
        self.assertEqual(x["observations"][0]["monotonic_tick_ns_dec"],"9007199254740993")
        self.assertEqual(x["observations"][1]["status"],"reference_transcription_only")
        self.assertEqual(x["observations"][1]["value"],"0.124")
        self.assertEqual(x,self.call(f))
        self.assertFalse(x["authority"]["independent_reference_verified"])

    def test_datum_pair_not_zero_or_homing_approval(self):
        x=self.call(self.fixture(pid="CAL-PROC-DATUM-01"))
        self.assertEqual(x["pair_status"],"declared_pair_metadata_only")
        self.assertFalse(x["authority"]["metrology_certified"])

    def test_missing_position_packet_not_zero_fill(self):
        f=self.fixture();f[3].pop(f[0]["links"][0]["evidence_event"]["event_id"])
        x=self.call(f)
        self.assertEqual(x["pair_status"],"incomplete_or_unresolved")
        self.assertIsNone(x["observations"][0]["value"])

    def test_relative_unknown_and_missing_ticks_not_absolute_pair(self):
        for kw in ({"reference_kind":"relative_only"},{"reference_kind":"unknown"},
                   {"observed_at_monotonic_ns":None},{"evidence_ids":[]},{"position_rad":None}):
            with self.subTest(kw=kw):
                x=self.call(self.fixture(pos=position(**kw)))
                self.assertEqual(x["pair_status"],"incomplete_or_unresolved")

    def test_missing_clock_label_no_pair(self):
        self.assertEqual(self.call(self.fixture(clock=None))["pair_status"],"incomplete_or_unresolved")

    def test_boot_mismatch_rejected(self):
        self.denied(self.fixture(boot="other"),"POSITION_BOOT_MISMATCH")
        self.denied(self.fixture(boot=None),"POSITION_BOOT_MISMATCH")

    def test_other_joint_rejected(self):
        self.denied(self.fixture(pos=position(joint_ref="other")),"POSITION_JOINT_MISMATCH")

    def test_u64_not_signed_or_binary64(self):
        x=self.call(self.fixture(pos=position(observed_at_monotonic_ns=2**64-1)))
        self.assertEqual(x["observations"][0]["monotonic_tick_ns_dec"],"18446744073709551615")
        self.denied(self.fixture(pos=position(observed_at_monotonic_ns=2**64)),"NATIVE_TICK_OUT_OF_RANGE")

    def test_no_lossy_legacy_number_rounding(self):
        x=self.call(self.fixture(pos=position(position_rad=0.123456789012345)))
        self.assertEqual(x["observations"][0]["value_status"],"outside_interchange")
        self.assertIsNone(x["observations"][0]["value"])
        self.assertEqual(x["pair_status"],"incomplete_or_unresolved")

    def test_legacy_schema_no_extra_positive_flag(self):
        f=self.fixture(pos=position(source_verified=True))
        with self.assertRaises(ValidationError):self.call(f)

    def test_console_design_only_never_pair(self):
        x=self.call(self.fixture(pos=self.console(),kind="console_design_observation"))
        self.assertEqual(x["observations"][0]["status"],"console_design_only")
        self.assertEqual(x["pair_status"],"incomplete_or_unresolved")

    def test_console_mapping_or_source_verified_not_accepted(self):
        for flag in ("source_verified","mapping_verified"):
            self.denied(self.fixture(pos=self.console(**{flag:True}),kind="console_design_observation"),
                        "CONSOLE_UNVERIFIED_FLAGS_REQUIRED")

    def test_console_scope_and_origin(self):
        self.denied(self.fixture(pos=self.console(logical_component_id="other"),kind="console_design_observation"),
                    "CONSOLE_POSITION_SCOPE_MISMATCH")
        self.denied(self.fixture(pos=self.console(source_kind="simulated"),kind="console_design_observation"),
                    "CONSOLE_ORIGIN_MISMATCH")

    def test_console_stale_unavailable_not_renewed(self):
        x=self.call(self.fixture(pos=self.console(quality="stale"),kind="console_design_observation"))
        self.assertEqual(x["observations"][0]["quality_claim"],"stale")
        self.assertEqual(x["freshness"],"UNKNOWN")
        x=self.call(self.fixture(pos=self.console(quality="unavailable",value=None),kind="console_design_observation"))
        self.assertIsNone(x["observations"][0]["value"])

    def test_native_counts_require_owner_contract(self):
        f=self.fixture(pid="CAL-PROC-ENCODER-01",kind="owner_observation_unresolved")
        x=self.call(f)
        self.assertEqual(x["observations"][0]["status"],"owner_contract_unresolved")
        self.assertFalse(x["authority"]["native_encoder_resolution_verified"])
        self.assertEqual(x["pair_status"],"incomplete_or_unresolved")
        f[3][f[0]["links"][0]["evidence_event"]["event_id"]]=b"native data"
        self.denied(f,"UNSUPPORTED_OWNER_PAYLOAD")

    def test_legacy_position_never_native_count(self):
        self.denied(self.fixture(pid="CAL-PROC-ENCODER-01"),"NATIVE_OWNER_CONTRACT_REQUIRED")

    def test_exact_frame_and_coordinate(self):
        f=self.fixture();f[0]["links"][0]["frame_ref"]="other"
        self.denied(f,"PASSIVE_COORDINATE_OR_FRAME_MISMATCH")
        f=self.fixture();f[0]["links"][0]["coordinate_ref"]="motor-axis"
        self.denied(f,"PASSIVE_COORDINATE_OR_FRAME_MISMATCH")

    def test_reference_unit_and_uncertainty_not_inferred(self):
        self.denied(self.fixture(ref_unit="m"),"REFERENCE_UNIT_MISMATCH")
        u={"kind":"standard_uncertainty","value":"-0.1","unit":"rad","method_ref":art("u")}
        self.denied(self.fixture(uncertainty=u),"REFERENCE_UNCERTAINTY_MISMATCH")
        x=self.call(self.fixture(uncertainty={"kind":"unknown"}))
        self.assertEqual(x["pair_status"],"incomplete_or_unresolved")

    def test_same_declared_source_not_independent_pair(self):
        self.assertEqual(self.call(self.fixture(same_source=True))["pair_status"],"incomplete_or_unresolved")

    def test_ambiguous_pairs_no_latest_or_first_selection(self):
        x=self.call(self.fixture(ref_count=2))
        self.assertEqual(x["pair_status"],"ambiguous_declared_pair")
        self.assertIsNone(x["pair"])

    def test_missing_role_link_explicit(self):
        f=self.fixture();r=f[0]["links"].pop()
        f[3].pop(r["evidence_event"]["event_id"])
        x=self.call(f)
        self.assertEqual(x["missing_evidence_links"],[r["evidence_event"]])
        self.assertEqual(x["pair_status"],"incomplete_or_unresolved")

    def test_artifact_tamper_no_new_digest(self):
        f=self.fixture();k=f[0]["links"][0]["evidence_event"]["event_id"];f[3][k]+=b"\n"
        self.denied(f,"PASSIVE_ARTIFACT_BYTES_MISMATCH")

    def test_reference_transcription_must_bind_original(self):
        f=self.fixture();f[0]["links"][1]["reference_reading"]["original_artifact"]["raw_sha256"]=H("0")
        self.denied(f,"REFERENCE_ORIGINAL_ARTIFACT_MISMATCH")

    def test_wrong_event_ref_and_role(self):
        f=self.fixture();f[0]["links"][0]["evidence_event"]["raw_sha256"]=H("0")
        self.denied(f,"PASSIVE_EVIDENCE_ROLE_OR_JOINT")
        f=self.fixture();f[0]["links"][0]["role"]="independent_reference"
        self.denied(f,"PASSIVE_EVIDENCE_ROLE_OR_JOINT")

    def test_selected_estimate_exact(self):
        f=self.fixture();f[0]["selected_estimate"]["raw_sha256"]=H("0")
        self.denied(f,"PASSIVE_ESTIMATE_REF")

    def test_unrelated_packet_refused(self):
        f=self.fixture();f[3]["unrelated"]=b"unrelated"
        self.denied(f,"PASSIVE_EVIDENCE_SCOPE")

    def test_hold_precedes_content_parser_and_source(self):
        f=self.fixture();c=f[2]
        hold=raw(previous.previous.old.sessions.availability(c.events[2]["payload"]))
        with patch.object(R,"read_row",side_effect=AssertionError("held payload")), \
             patch.object(R.proc.typed.joint,"review",side_effect=AssertionError("held source")):
            x=self.call(f,availability=[hold])
        self.assertEqual(x["pair_status"],"withheld_for_review")
        self.assertTrue(all(r["inspected_artifact_sha256"] is None for r in x["observations"]))

    def test_instrument_digest_alias_hold_suppresses_pair(self):
        # The instrument artifact is opaque, but a supplied digest hold on
        # any declared dependency prevents inspection of all selected bytes.
        f=self.fixture(extra_hold=b"fixture-instrument")
        c=f[2];e=next(e["payload"] for e in c.events if e["event_type"]=="evidence" and
                      e["payload"]["source_ref"]=="fixture-held-dependency")
        hold=raw(previous.previous.old.sessions.availability(e))
        with patch.object(R,"read_row",side_effect=AssertionError("held dependency")):
            self.assertEqual(self.call(f,availability=[hold])["pair_status"],"withheld_for_review")

    def test_prefix_no_pair(self):
        self.assertEqual(self.call(self.fixture(complete=False))["pair_status"],"not_terminal_candidate")

    def test_unresolved_source_no_payload_parse(self):
        f=self.fixture();d=self.f.f.old.f.get(previous.previous.old.DESC)
        d["joint_topology_map"]["unsealed"]={}
        self.f.f.old.f.put(previous.previous.old.DESC,d)
        with patch.object(R,"read_row",side_effect=AssertionError("unresolved source")):
            self.assertEqual(self.call(f)["pair_status"],"source_unresolved")

    def test_no_positive_authority(self):
        f=self.fixture();f[0]["grants_authority"]=True
        with self.assertRaises(ValidationError):self.call(f)
        x=self.call(self.fixture());x["authority"]["independent_reference_verified"]=True
        with self.assertRaises(ValidationError):R.res.validate(x)


if __name__=="__main__":unittest.main()
