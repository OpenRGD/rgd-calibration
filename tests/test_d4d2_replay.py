"""Evidence parser tests only; never substitute these for the real replay."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import replay_d4d2_integration as replay

OLD, NEW = "0.2.0", "0.2.1"
HASH_A, HASH_B = "sha256:" + "a" * 64, "sha256:" + "b" * 64


def log_line(version, source=None, binary=None):
    return f"INSTALLED {version} source={source or replay.VERSIONS[version]} binary={binary or HASH_A}"


class ReplayEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.log = log_line(OLD) + "\n" + log_line(NEW, binary=HASH_B)
        self.installs = replay.parse_installs(self.log)
        self.record = {
            "schema_version": "cal.d4-install-review.v0.1-candidate",
            "scope": "isolated_ci_real_registry_install_not_publication",
            "registry_commit": replay.PINS["registry"],
            "package_acceptance_merge": replay.D3_MERGE,
            "historic_profile_cases": 3,
            "rollback_selected_version": OLD,
            "external_build_tools_absent_on_resolution_path": True,
            "network_isolation_proven": False,
            "console_version_aware_consumer_tested": False,
            "publication_authorized": False,
            "physical_calibration_certified": False,
            "actuation_enabled": False,
            "versions": [{"version": v, **r} for v, r in self.installs.items()],
        }

    def test_valid(self):
        replay.validate_a_evidence(self.record, self.installs)
        self.assertEqual(set(self.installs), {OLD, NEW})

    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            replay.parse_installs(log_line(OLD, source=replay.VERSIONS[NEW]) + "\n" + log_line(NEW))

    def test_missing_or_duplicate_install(self):
        for value in (log_line(OLD), self.log + "\n" + log_line(NEW)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replay.parse_installs(value)

    def test_malformed_digest(self):
        with self.assertRaises(ValueError):
            replay.parse_installs(log_line(OLD, binary="sha256:bad") + "\n" + log_line(NEW))

    def test_wrong_scope_pin_and_flags(self):
        for key, value in (("scope", "release"), ("registry_commit", "0" * 40),
                           ("package_acceptance_merge", "0" * 40), ("publication_authorized", True),
                           ("network_isolation_proven", True), ("actuation_enabled", True),
                           ("physical_calibration_certified", True), ("rollback_selected_version", NEW),
                           ("external_build_tools_absent_on_resolution_path", False)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                record = {**self.record, key: value}
                replay.validate_a_evidence(record, self.installs)

    def test_receipt_disagreement(self):
        record = copy.deepcopy(self.record)
        record["versions"][0]["binary_sha256"] = HASH_B
        with self.assertRaises(ValueError):
            replay.validate_a_evidence(record, self.installs)

    def test_duplicate_receipt(self):
        record = copy.deepcopy(self.record)
        record["versions"].append(record["versions"][0])
        with self.assertRaises(ValueError):
            replay.validate_a_evidence(record, self.installs)

    def test_completion_markers(self):
        markers = replay.C_MARKERS
        replay.require_markers("\n".join(markers), markers)
        for value in ("\n".join(markers[:-1]), "\n".join((*markers, markers[0]))):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replay.require_markers(value, markers)


if __name__ == "__main__":
    unittest.main()
