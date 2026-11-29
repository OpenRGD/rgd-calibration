#!/usr/bin/env python3
"""Check source crosswalk against pinned owners; not an owner verifier."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PINS = {"core":"afe1a831b950a4e6560f0285a0103fc4eaa343b7",
        "cal":"292d42aab5e04392b736693233811734bffb603e",
        "evol":"4a14e72e0642d4a9345641f5aad70893daf20e8a"}

def require(ok, reason):
    if not ok:raise ValueError(reason)

def read(path):
    return json.loads(path.read_text())

def main():
    p=argparse.ArgumentParser()
    for k in PINS:p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    for k,v in PINS.items():
        head=subprocess.check_output(["git","-C",str(getattr(a,k)),"rev-parse","HEAD"],text=True).strip()
        require(head==v,"owner pin mismatch "+k)
    register=read(ROOT/"docs/compatibility/cal-parameter-register.v0.1-candidate.json")
    family=read(ROOT/"docs/compatibility/cal-metrology-family-map.v0.1-candidate.json")
    require(family["register_ref"]=="4c0276bf76c3487f5711972841ab09321f4474dc","register pin")
    ids={x["id"] for x in register["entries"]}
    rows=family["families"]
    require(len(rows)==len({x["family_id"] for x in rows})==24,"family coverage")
    for r in rows:
        require(set(r["register_refs"])<=ids,"missing register ref")
        if not r["register_refs"]:require(r["family_id"]=="topology.review","unreviewed family")
    schema=read(ROOT/"tools/metrology/schemas/scoped-twin-comparison.v0.1-candidate.schema.json")
    scope=schema["$defs"]["Scope"]["properties"]
    ev=read(a.evol/"contracts/evolution/v0.2.0/schemas/evolution.schema.json")
    evprops=ev["$defs"]["AsBuiltRevision"]["properties"]
    require(evprops["digest_profile"]["const"]==schema["$defs"]["AsBuiltRef"]["properties"]["digest_profile"]["const"],
            "EVOL digest profile mismatch")
    require("instance_scope" in evprops and "design_source_root" in evprops,"EVOL scope mismatch")
    require(scope["source"]["properties"]["digest_profile"]["const"]=="OPENRGD_SOURCE_TREE_SHA256_V1","source profile")
    require((a.core/"spec/01_foundation/calibration.jsonc").is_file(),"legacy source absent")
    old=read(a.cal/"contracts/calibration-profile.v0.1.schema.json")
    require(old["$defs"]["Measurement"]["properties"]["value"]["type"]=="number","legacy scalar ABI changed")
    ri=read(a.cal/"contracts/ri-calibration-association.v0.1-candidate.schema.json")
    require(ri["properties"]["depth_consumer"]["properties"]["metric_depth_allowed"]["const"] is False,"RI gate changed")
    print("PASS 24 family rules / source register / exact Core CAL EVOL owner boundaries; no owner verification")

if __name__=="__main__":main()
