"""Artifact contract (0.4.0): corrupted model.json refused by field name."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import heatshift.model as M
from heatshift.model import (ModelContractError, estimate_wbgt, load_model,
                             validate_model)
from heatshift.report import audit_record, render_html

# Hottest hour of examples/doha-july-day.csv (2025-07-30T14:00).
DOHA = dict(temp_c=48.3, rh_pct=9, hour=14, day_of_year=211, lat_deg=25.28)


class ArtifactContract(unittest.TestCase):
    def setUp(self):
        M._MODEL = None
        self.base = load_model()

    def tearDown(self):
        M._MODEL = None

    def mutated(self, fn):
        m = copy.deepcopy(self.base)
        fn(m)
        return m

    def assert_refused(self, model, field_fragment):
        with self.assertRaises(ModelContractError) as cm:
            validate_model(model)
        self.assertIn(field_fragment, str(cm.exception))

    def test_shipped_artifact_validates_and_clean_values_unchanged(self):
        self.assertIs(validate_model(self.base), self.base)
        r = estimate_wbgt(**DOHA)
        self.assertEqual((r["wbgt_mean_c"], r["wbgt_upper80_c"],
                          r["wbgt_upper90_c"]), (32.12, 32.42, 32.85))
        r = estimate_wbgt(**DOHA, wind_ms=4.99)
        self.assertEqual((r["wbgt_mean_c"], r["wbgt_upper80_c"],
                          r["wbgt_upper90_c"]), (32.26, 32.39, 32.5))
        self.assertEqual(r["model_sha256"], self.base["sha256"])

    def test_coef_length_and_values_refused_by_name(self):
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"].__setitem__(
                "coef", m["variants"]["cheap"]["coef"][:100])),
            "variants.cheap.coef")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap_wind"]["coef"].__setitem__(
                1, float("nan"))), "variants.cheap_wind.coef[1]")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["coef"].__setitem__(1, "0.35")),
            "variants.cheap.coef[1]")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["coef"].__setitem__(1, True)),
            "variants.cheap.coef[1]")

    def test_quantiles_refused_by_name(self):
        # Negative regime q90 would put the safety bound below the mean.
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["conformal_by_regime"]
            ["pred_ge28"].__setitem__("q90", -0.729)),
            "conformal_by_regime.pred_ge28.q90")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["conformal_by_regime"]
            ["pred_ge28"].__setitem__("q80", 1.5)),
            "conformal_by_regime.pred_ge28.q90")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"].pop("conformal_by_regime")),
            "variants.cheap")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["conformal_by_regime"]
            ["pred_ge28"].__setitem__("n_conf", 0)), "n_conf")

    def test_structure_and_provenance_refused_by_name(self):
        self.assert_refused(self.mutated(
            lambda m: m["variants"].pop("cheap_wind")), "variants")
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["envelope"].update(
                temp_min=55, temp_max=20)), "envelope.temp_min")
        self.assert_refused(self.mutated(lambda m: m.pop("trained_on")),
                            "trained_on")
        self.assert_refused(self.mutated(
            lambda m: m.__setitem__("extra_key", 1)), "unknown")

    def test_checksum_catches_schema_valid_tamper(self):
        # Schema-valid but wrong: only the embedded sha256 can catch these.
        self.assert_refused(self.mutated(
            lambda m: m["variants"]["cheap"]["coef"].__setitem__(
                1, m["variants"]["cheap"]["coef"][1] - 0.05)),
            "sha256 checksum mismatch")
        self.assert_refused(self.mutated(
            lambda m: m.__setitem__("sha256", "0" * 64)),
            "sha256 checksum mismatch")

    def test_injected_corrupt_model_refused_in_estimate_path(self):
        M._MODEL = self.mutated(
            lambda m: m["variants"]["cheap"]["conformal_by_regime"]
            ["pred_ge28"].__setitem__("q90", -0.729))
        with self.assertRaises(ModelContractError):
            estimate_wbgt(**DOHA)
        # ModelContractError is a ValueError, so the CLI exit-3 path applies.
        self.assertTrue(issubclass(ModelContractError, ValueError))

    def test_fingerprint_in_audit_record_and_html(self):
        record = audit_record({"slots": []}, {"site": "Doha"}, "ab" * 32)
        self.assertEqual(record["model_sha256"], self.base["sha256"])
        plan = {"slots": [{"hour": 13, "work_fraction": 0.5,
                           "work_minutes": 30, "wbgt_eff_c": 30.0,
                           "reason": "test"}],
                "workload": "moderate", "acclimatized": True,
                "jurisdiction": "generic", "bound_used": "upper90",
                "clothing_adjustment_c": 0, "start_hour": 13, "end_hour": 14,
                "work_minutes": 30, "rest_minutes": 30,
                "peak_wbgt_eff_c": 30.0, "hydration_litres_per_worker": 1.0,
                "stop_work_hours": []}
        html = render_html(plan, {"site": "Doha", "date": "2025-07-30",
                                  "model_sha256": self.base["sha256"]})
        self.assertIn(self.base["sha256"][:16], html)


if __name__ == "__main__":
    unittest.main()
