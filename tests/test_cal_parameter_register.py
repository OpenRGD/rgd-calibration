import copy
from pathlib import Path
import sys
import unittest
from jsonschema import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_cal_parameter_register as review


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.data = review.read(review.REG)
        self.schema = review.read(review.SCHEMA)

    def validate(self):
        return review.validate_register(self.data, self.schema)

    def test_valid(self):
        self.assertEqual(len(self.validate()), len(self.data["entries"]))

    def test_duplicate(self):
        self.data["entries"].append(copy.deepcopy(self.data["entries"][0]))
        with self.assertRaises(ValueError):
            self.validate()

    def test_authority_false(self):
        self.data["authority"]["actuation_enabled"] = True
        with self.assertRaises(ValidationError):
            self.validate()

    def test_missing_semantics(self):
        del self.data["entries"][0]["frame"]
        with self.assertRaises(ValidationError):
            self.validate()

    def test_wrong_pin(self):
        self.data["pins"]["core"] = "0" * 40
        with self.assertRaises(ValueError):
            self.validate()

    def test_invented_inventory(self):
        row = next(x for x in self.data["entries"] if x["id"] == "body.mass_delta")
        row["support"]["inventory_unit"] = "kg"
        with self.assertRaises(ValueError):
            self.validate()

    def test_invented_preview(self):
        row = next(x for x in self.data["entries"] if x["id"] == "camera.k")
        row["support"]["preview_operation"] = "absolute_override"
        with self.assertRaises(ValueError):
            self.validate()

    def test_future_promoted(self):
        row = next(x for x in self.data["entries"] if x["id"] == "stereo.depth_validation")
        row["canonical_paths"] = [{"file": review.CAL_FILE, "pointer": "/invented"}]
        with self.assertRaises(ValueError):
            self.validate()

    def test_pointer_exactness(self):
        obj = {"m": {"a": {"v": 1}, "b": {"other": 2}}}
        self.assertEqual(review.resolve(obj, "/m/*/v"), [1])
        self.assertEqual(review.resolve(obj, "/m/*/missing"), [])
        self.assertFalse(review.matches("/m/*/v", ("m", "a", "other")))
        self.assertFalse(review.matches("/m/*/v", ("m", "a", "v", "extra")))

    def test_report_rejects_physical_claim(self):
        rows = self.validate()
        value = {"report_version": "0.2.0", "profile_id": None, "export_preview": None,
                 "claims_physical_calibration_certified": True}
        with self.assertRaises(ValueError):
            review.check_report(rows, value)


if __name__ == "__main__":
    unittest.main()
