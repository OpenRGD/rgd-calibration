import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_cal_instance_twin_review as review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = review.read(review.REGISTER)

    def row(self, key):
        return next(r for r in self.data["change_matrix"] if r["id"] == key)

    def test_matrix(self):
        self.assertEqual(len(review.validate_review(self.data)), 17)

    def test_no_cal_mutation(self):
        self.row("calibration_commit")["evol"] = "hardware_mutation_event"
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def test_no_fake_asbuilt(self):
        self.row("calibration_commit")["as_built"] = "new_if_material_declared_delta"
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def test_inventory_not_intervention(self):
        self.row("inventory_correction")["evol"] = "hardware_mutation_event"
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def test_unknown_no_successor(self):
        self.row("failed_or_unknown_intervention")["as_built"] = "new_if_material_declared_delta"
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def test_no_cal_transfer(self):
        for key in ("component_replacement", "design_revision"):
            with self.subTest(key=key):
                data = copy.deepcopy(self.data)
                next(r for r in data["change_matrix"] if r["id"] == key)["calibration"] = "retain"
                with self.assertRaises(ValueError):
                    review.validate_review(data)

    def test_no_identity_issuance(self):
        self.row("calibration_commit")["identity"] = "new_life_id"
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def test_no_authority(self):
        self.data["authority"]["actuation_enabled"] = True
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def test_exact_pins(self):
        self.data["pins"]["evol"] = "0" * 40
        with self.assertRaises(ValueError):
            review.validate_review(self.data)

    def compare(self, expected, observed, tolerance, bound, **changes):
        context = dict(same_context=True, evidence_state="declared_comparable",
                       unit_matches=True, frame_matches=True)
        context.update(changes)
        result = review.scalar_illustration(expected, observed, tolerance, bound, **context)
        self.assertIs(result["physical_calibration_certified"], False)
        self.assertIs(result["actuation_enabled"], False)
        return result["numerical_result"]

    def test_separate_nominal_and_effective(self):
        self.assertEqual(self.compare("0", "0.02", "0.005", "0.001"),
                         "outside_declared_tolerance")
        self.assertEqual(self.compare("0.02", "0.021", "0.005", "0.001"),
                         "within_declared_tolerance")

    def test_uncertainty_overlaps(self):
        self.assertEqual(self.compare("0", "0.006", "0.005", "0.002"), "indeterminate")

    def test_boundary(self):
        self.assertEqual(self.compare("0", "0.004", "0.005", "0.001"), "within_declared_tolerance")
        self.assertEqual(self.compare("0", "0.006", "0.005", "0.001"), "indeterminate")

    def test_missing_or_stale_not_match(self):
        for state in ("not_observed", "unresolved", "incompatible", "stale"):
            with self.subTest(state=state):
                self.assertEqual(self.compare("0", "0", "0.005", "0.001", evidence_state=state),
                                 "not_assessed")

    def test_incompatible_context(self):
        for key in ("same_context", "unit_matches", "frame_matches"):
            with self.subTest(key=key):
                self.assertEqual(self.compare("0", "0", "0.005", "0.001", **{key: False}),
                                 "not_assessed")

    def test_bad_numeric_not_assessed(self):
        for t, u in ((None, "0.001"), ("0.005", None), ("-1", "0"), ("1", "-1"), ("NaN", "0"), ("1", "Infinity")):
            with self.subTest(t=t, u=u):
                self.assertEqual(self.compare("0", "0", t, u), "not_assessed")


if __name__ == "__main__":
    unittest.main()
