#!/usr/bin/env python3
"""CAL-owned replay of the two original pinned owner suites, not a new installer.

Fresh private prefixes, synthetic bundle/profiles, real build and localhost
processes. No live host, no device, no publication or manager cutover.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "registry": "0268b3748042d04fd3561553616388368881e04a",
    "accepted": "292d42aab5e04392b736693233811734bffb603e",
    "owner": "d4ead1d0907530c210a4350027521ceb87377fbb",
    "console": "adad4e70d4202a8e6fc20c51a3fea37650f81a17",
    "previous-console": "dba4e7d7ed4bcef4f57d8a1510dbaad0f9a96fb9",
}
MODULE = "org.openrgd.calibration"
VERSIONS = {"0.2.0": "81700401e2fa6d370a86b6c1f5a48802bc5f1fc7",
            "0.2.1": PINS["accepted"]}
D3_MERGE = "f912a961f55bb051022eadc25e1ebd8b95e8f4ef"
HEX = re.compile(r"sha256:[0-9a-f]{64}")
INSTALL_LINE = re.compile(r"INSTALLED (0\.2\.[01]) source=([0-9a-f]{40}) binary=(sha256:[0-9a-f]{64})")
A_MARKERS = (
    "PASS private catalog: actual registered 0.2.0 descriptor unchanged",
    "PASS legacy profiles: historical seal created by old library",
    "PASS actual isolated parallel install, fresh resolution without Git/Cargo",
    "PASS D.4A scoped CI only",
)
C_MARKERS = (
    "PASS real installed 0.2.0/0.2.1 -> real Agent -> API",
    "PASS wrong descriptor and real source-only installation rejected",
    "PASS retained-cache API restart and real previous Agent mixed-version rejection",
)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def output(argv, cwd):
    return subprocess.check_output([str(v) for v in argv], cwd=cwd, text=True).strip()


def git(path, *args):
    return output(["git", "-C", path, *args], ROOT)


def check_checkout(path, expected):
    require(path.is_dir(), "missing checkout: " + str(path))
    require(git(path, "rev-parse", "HEAD") == expected, "wrong checkout: " + str(path))
    require(not git(path, "status", "--porcelain", "--untracked-files=no"),
            "tracked files changed: " + str(path))


def parse_installs(log):
    found = {}
    for line in log.splitlines():
        if not line.startswith("INSTALLED "):
            continue
        match = INSTALL_LINE.fullmatch(line)
        require(match is not None, "malformed actual install record")
        version, source, binary = match.groups()
        require(version not in found, "duplicate install record: " + version)
        require(source == VERSIONS[version], "wrong installed source: " + version)
        found[version] = {"source_commit": source, "binary_sha256": binary}
    require(set(found) == set(VERSIONS), "missing actual install records")
    return found


def require_markers(log, markers):
    lines = log.splitlines()
    for marker in markers:
        require(sum(line.startswith(marker) for line in lines) == 1,
                "missing or duplicated owner completion marker: " + marker)


def validate_a_evidence(record, installed):
    require(record["schema_version"] == "cal.d4-install-review.v0.1-candidate", "wrong owner evidence schema")
    require(record["scope"] == "isolated_ci_real_registry_install_not_publication", "wrong owner evidence scope")
    require(record["registry_commit"] == PINS["registry"], "wrong owner Registry pin")
    require(record["package_acceptance_merge"] == D3_MERGE, "wrong package acceptance pin")
    require(record["historic_profile_cases"] == 3, "historical profile coverage missing")
    require(record["rollback_selected_version"] == "0.2.0", "wrong rollback version")
    require(record["external_build_tools_absent_on_resolution_path"] is True, "runtime path gate absent")
    for flag in ("network_isolation_proven", "console_version_aware_consumer_tested",
                 "publication_authorized", "physical_calibration_certified", "actuation_enabled"):
        require(record[flag] is False, "invalid authority/scope claim: " + flag)
    rows = {}
    for row in record["versions"]:
        version = row["version"]
        require(version in VERSIONS and version not in rows, "unknown/duplicate receipt")
        require(row["source_commit"] == VERSIONS[version], "receipt source mismatch")
        require(HEX.fullmatch(row["binary_sha256"]) is not None, "invalid receipt digest")
        rows[version] = {"source_commit": row["source_commit"], "binary_sha256": row["binary_sha256"]}
    require(rows == installed, "receipt/log disagreement")


def run_logged(argv, cwd, env, log_path, timeout):
    print("RUN", " ".join(str(v) for v in argv), flush=True)
    try:
        with log_path.open("wb") as log:
            subprocess.run([str(v) for v in argv], cwd=cwd, env=env, stdout=log,
                           stderr=subprocess.STDOUT, timeout=timeout, check=True)
    finally:
        if log_path.exists():
            print(log_path.read_text(encoding="utf-8", errors="replace"), flush=True)
    return log_path.read_text(encoding="utf-8")


def catalog_state(registry):
    catalog = registry / "registry"
    descriptor = catalog / "modules" / MODULE / "0.2.0.json"
    index = catalog / "index.json"
    old = json.loads(descriptor.read_text(encoding="utf-8"))
    require(old["source"]["commit_sha"] == VERSIONS["0.2.0"], "legacy catalog source changed")
    require(not (descriptor.parent / "0.2.1.json").exists(), "candidate descriptor present outside private catalog")
    return {"legacy_descriptor_sha256": digest(descriptor), "legacy_index_sha256": digest(index)}


def replay(checkouts, evidence):
    require(sys.flags.optimize == 0, "owner test assertions must be enabled")
    # GitHub metadata is only run context, never a source of test success.
    expected_head = os.environ.get("REPLAY_EXPECTED_HEAD") or git(ROOT, "rev-parse", "HEAD")
    check_checkout(ROOT, expected_head)
    roots = {key: checkouts / key for key in PINS}
    for key, path in roots.items():
        check_checkout(path, PINS[key])
    catalog_before = catalog_state(roots["registry"])
    accepted, owner, console = (roots[key] for key in ("accepted", "owner", "console"))
    schema_hashes = {}
    for name in ("passive-report.v0.2.schema.json", "calibration-profile.v0.1.schema.json"):
        a = accepted / "contracts" / name
        b = console / "services/module-agent/calibration-contracts" / name
        require(a.read_bytes() == b.read_bytes(), "schema byte mismatch: " + name)
        schema_hashes[name] = digest(a)
    env = os.environ.copy()
    for key in ("PYTHONOPTIMIZE", "PYTHONHOME", "PYTHONPATH", "CARGO_TARGET_DIR"):
        env.pop(key, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cal_env = dict(env, RUSTUP_TOOLCHAIN="1.90.0")
    console_env = dict(env, RUSTUP_TOOLCHAIN="stable")
    with tempfile.TemporaryDirectory(prefix="cal-d4d2-replay-") as td:
        temp = Path(td)
        a_record = temp / "d4a.json"
        a_log = run_logged([sys.executable, "-B", owner / "scripts/test_d4a_parallel_install.py",
                            "--registry", roots["registry"], "--accepted", accepted,
                            "--evidence", a_record], owner, cal_env, temp / "d4a.log", 1800)
        a_installs = parse_installs(a_log)
        require_markers(a_log, A_MARKERS)
        validate_a_evidence(json.loads(a_record.read_text(encoding="utf-8")), a_installs)

        manifest = console / "services/api/Cargo.toml"
        lock = manifest.parent / "Cargo.lock"
        # The exact Console RC does not commit its API lockfile. Match the
        # owner build, record the actual generated lock; do not claim a
        # reproducible/locked Console build. CAL installs are locked upstream.
        lock_tracked = bool(git(console, "ls-files", "services/api/Cargo.lock"))
        run_logged(["cargo", "build", "--manifest-path", manifest], console,
                   console_env, temp / "console-build.log", 1200)
        api = manifest.parent / "target/debug/openrgd-console-api"
        require(api.is_file() and lock.is_file(), "actual Console build outputs missing")
        c_log = run_logged([sys.executable, "-B", console / "scripts/test_cal_versioned_integration.py",
                            "--registry", roots["registry"], "--accepted", accepted, "--owner", owner,
                            "--old-console", roots["previous-console"], "--api", api],
                           console, cal_env, temp / "d4c.log", 1800)
        c_installs = parse_installs(c_log)
        require_markers(c_log, C_MARKERS)
        for key, path in roots.items():
            check_checkout(path, PINS[key])
        require(catalog_state(roots["registry"]) == catalog_before, "legacy catalog changed")
        check_checkout(ROOT, expected_head)
        record = {
            "schema_version": "cal.d4d2-independent-replay.v0.1-candidate",
            "scope": "legacy_bootstrap_private_catalog_ci_only",
            "replay_commit": expected_head,
            "ci": {key: os.environ.get(key) for key in
                   ("GITHUB_REPOSITORY", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_SHA")},
            "source_pins": PINS,
            "module_source_pins": VERSIONS,
            "schema_sha256": schema_hashes,
            "legacy_catalog_before_after": catalog_before,
            "toolchains": {
                "python": sys.version,
                "cal_rustc": output(["rustup", "run", "1.90.0", "rustc", "--version"], ROOT),
                "console_rustc": output(["rustup", "run", "stable", "rustc", "--version"], ROOT),
                "console_cargo": output(["rustup", "run", "stable", "cargo", "--version"], ROOT),
            },
            "console_api": {"binary_sha256": digest(api), "actual_lock_sha256": digest(lock),
                            "lock_tracked_at_pin": lock_tracked, "build_locked": False},
            "d4a": {"result": "pass", "actual_installs": a_installs, "owner_evidence_sha256": digest(a_record),
                    "historic_profile_cases": 3, "rollback_selected_version": "0.2.0"},
            "d4c": {"result": "pass", "actual_installs": c_installs,
                    "source_only_wrong_pin_and_tamper_refused": True,
                    "legacy_and_versioned_cache_preserved": True,
                    "retained_cache_api_restart_and_previous_agent_refusal": True},
            # Each suite verifies its own receipt and binary. Different
            # observed digests do not imply an invalid install or prove a
            # compromised build; the equality is recorded, not a release gate.
            "observed_binary_digest_match_between_suites": {
                v: a_installs[v]["binary_sha256"] == c_installs[v]["binary_sha256"] for v in VERSIONS
            },
            "all_pinned_tracked_files_unchanged": True,
            "network_isolation_proven": False,
            "registry_admission_proven": False,
            "manager_resolution_or_cutover_proven": False,
            "host_browser_or_mixed_docker_acceptance_proven": False,
            "publication_authorized": False,
            "physical_calibration_certified": False,
            "actuation_enabled": False,
        }
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(record, indent=2, sort_keys=True), flush=True)
        print("PASS independent legacy-backed replay; D.4B and final D.4D.2/E/F remain OPEN/HOLD", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkouts", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    replay(args.checkouts.resolve(strict=True), args.evidence.resolve())


if __name__ == "__main__":
    main()
