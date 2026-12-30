import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from heatshift.model import estimate_wbgt, load_model
from heatshift.optimizer import plan_day
from heatshift.physics import (clear_sky_irradiance_wm2, reference_wbgt,
                               simplified_wbgt_abm, wet_bulb_stull)
from heatshift.policy import (acclimatization_cap, allowed_fraction,
                              hydration_litres, in_ban)
from heatshift.report import plan_to_csv, render_html


def fake_hours(peak=33.0):
    hours = []
    for h in range(3, 23):
        wbgt = peak - abs(h - 13) * 1.2
        hours.append({"hour": h, "wbgt_mean_c": wbgt - 1.0,
                      "wbgt_upper80_c": wbgt - 0.4, "wbgt_upper90_c": wbgt})
    return hours


class Physics(unittest.TestCase):
    def test_stull_worked_example(self):
        # Stull (2011) worked example: 20 C, 50% RH -> ~13.7 C
        self.assertAlmostEqual(wet_bulb_stull(20, 50), 13.7, delta=0.15)

    def test_wet_bulb_never_above_air(self):
        self.assertLessEqual(wet_bulb_stull(40, 99), 40)

    def test_reference_hot_humid_sun(self):
        ref = reference_wbgt(38, 60, 2.0, 900, 0.8, 20)
        self.assertGreater(ref["wbgt_c"], 30)
        self.assertGreater(ref["globe_c"], 38)

    def test_reference_night_globe_relaxes(self):
        ref = reference_wbgt(30, 50, 2.0, 0, 0.0, 120)
        self.assertAlmostEqual(ref["globe_c"], 30)

    def test_clear_sky_noon_exceeds_morning(self):
        self.assertGreater(clear_sky_irradiance_wm2(25, 196, 12),
                           clear_sky_irradiance_wm2(25, 196, 7))
        self.assertEqual(clear_sky_irradiance_wm2(25, 196, 2), 0.0)

    def test_simplified_baseline_monotonic_in_rh(self):
        self.assertGreater(simplified_wbgt_abm(35, 80), simplified_wbgt_abm(35, 30))


class Policy(unittest.TestCase):
    def test_screening_allocations(self):
        self.assertEqual(allowed_fraction(26, "moderate", True), 1.0)
        self.assertEqual(allowed_fraction(30, "moderate", True), 0.25)
        self.assertEqual(allowed_fraction(33, "moderate", True), 0.0)
        # Unacclimatized limits are stricter at the same WBGT
        self.assertLess(allowed_fraction(28, "moderate", False),
                        allowed_fraction(28, "moderate", True))

    def test_very_heavy_never_continuous(self):
        self.assertLessEqual(allowed_fraction(20, "very_heavy", True), 0.5)

    def test_acclimatization_ramps(self):
        self.assertEqual(acclimatization_cap(1, True), 0.2)
        self.assertEqual(acclimatization_cap(5, True), 1.0)
        self.assertEqual(acclimatization_cap(1, False), 0.5)
        self.assertEqual(acclimatization_cap(9, False), 1.0)

    def test_qatar_ban_window(self):
        self.assertTrue(in_ban("qatar", 7, 15, 12.0))
        self.assertFalse(in_ban("qatar", 7, 15, 9.0))
        self.assertFalse(in_ban("qatar", 1, 15, 12.0))
        self.assertFalse(in_ban("generic", 7, 15, 12.0))

    def test_hydration_capped(self):
        self.assertLessEqual(hydration_litres(600, 34), 12.0)
        self.assertGreater(hydration_litres(480, 32), hydration_litres(480, 26))


class Model(unittest.TestCase):
    def test_estimate_ordering_and_bounds(self):
        est = estimate_wbgt(42, 38, 13, 196, 25.28)
        self.assertLessEqual(est["wbgt_mean_c"], est["wbgt_upper80_c"])
        self.assertLessEqual(est["wbgt_upper80_c"], est["wbgt_upper90_c"])
        self.assertGreater(est["wbgt_mean_c"], 28)

    def test_estimate_wind_variant(self):
        est = estimate_wbgt(42, 38, 13, 196, 25.28, wind_ms=6.0)
        self.assertEqual(est["variant"], "cheap_wind")

    def test_hotter_and_humid_means_higher_wbgt(self):
        a = estimate_wbgt(35, 40, 13, 196, 25.28)["wbgt_mean_c"]
        b = estimate_wbgt(35, 80, 13, 196, 25.28)["wbgt_mean_c"]
        self.assertGreater(b, a)


class Optimizer(unittest.TestCase):
    def test_avoids_midday_peak(self):
        plan = plan_day(fake_hours(), month=7, day=15)
        self.assertLessEqual(plan["start_hour"], 6)
        self.assertGreater(plan["work_minutes"], 240)

    def test_qatar_ban_and_stop_respected(self):
        plan = plan_day(fake_hours(peak=34), jurisdiction="qatar", month=7, day=15)
        for s in plan["slots"]:
            if 10 <= s["hour"] < 15.5:
                self.assertEqual(s["work_minutes"], 0)

    def test_clothing_reduces_work(self):
        plain = plan_day(fake_hours(), month=7, day=15)
        suited = plan_day(fake_hours(), clothing="double_layer_woven", month=7, day=15)
        self.assertLess(suited["work_minutes"], plain["work_minutes"])

    def test_acclimatization_cap_binds(self):
        plan = plan_day(fake_hours(peak=29), acclim_day=1, month=7, day=15)
        self.assertLessEqual(plan["work_minutes"], 0.2 * 11 * 60 + 0.1)

    def test_presence_density_and_low_density_warning(self):
        plan = plan_day(fake_hours(peak=36), jurisdiction="qatar", month=7, day=15)
        self.assertEqual(plan["presence_minutes"], plan["span_hours"] * 60)
        self.assertAlmostEqual(plan["work_density"],
                               round(plan["work_minutes"] / plan["presence_minutes"], 3))
        if plan["work_density"] < 0.5:
            self.assertTrue(any(w.startswith("low_work_density")
                                for w in plan["warnings"]))

    def test_missing_hours_are_no_work(self):
        hours = [h for h in fake_hours() if h["hour"] not in (5, 6, 7)]
        plan = plan_day(hours, month=7, day=15)
        for s in plan["slots"]:
            if s["hour"] in (5, 6, 7):
                self.assertEqual(s["work_minutes"], 0)


class Report(unittest.TestCase):
    def test_html_has_arabic_rtl_and_disclaimer(self):
        plan = plan_day(fake_hours(), month=7, day=15)
        html = render_html(plan, {"site": "Doha", "date": "2025-07-15"})
        self.assertIn('dir="rtl"', html)
        self.assertIn("جدول العمل الآمن", html)
        self.assertIn("Screening estimate only", html)

    def test_csv_shape(self):
        plan = plan_day(fake_hours(), month=7, day=15)
        lines = plan_to_csv(plan).strip().splitlines()
        self.assertEqual(len(lines), 1 + plan["span_hours"])


class ConformalBound(unittest.TestCase):
    def test_regime_quantiles_shipped_and_safety_floored(self):
        # 0.2.0: regime quantiles must ship in model.json and never be
        # narrower than the global bound in any band (unfloored regime
        # worsened +wind danger-zone coverage; docs/conformal-bound.json).
        model = load_model()
        for name, var in model["variants"].items():
            self.assertIn("conformal_by_regime", var, name)
            g = var["conformal_residual_quantiles"]
            for band, q in var["conformal_by_regime"].items():
                self.assertGreaterEqual(q["q80"], g["q80"], (name, band))
                self.assertGreaterEqual(q["q90"], g["q90"], (name, band))

    def test_estimate_uses_regime_bound(self):
        model = load_model()
        est = estimate_wbgt(44, 45, 13, 196, 25.28)  # hot: pred >= 28 band
        q = model["variants"]["cheap"]["conformal_by_regime"]["pred_ge28"]
        self.assertGreaterEqual(est["wbgt_mean_c"], 28)
        self.assertAlmostEqual(est["wbgt_upper90_c"] - est["wbgt_mean_c"],
                               q["q90"], delta=0.02)


class HourIdentityContract(unittest.TestCase):
    # 0.3.0: duplicate/sub-hourly/multi-date hours refused, never collapsed
    # (a cooler duplicate of the hottest hour added +30/+45 planned work
    # minutes on the Doha/Aden example days under 0.2.0).
    def test_duplicate_hour_refused(self):
        hours = fake_hours()
        with self.assertRaises(ValueError):
            plan_day(hours + [dict(hours[12])], month=7, day=15)

    def test_fractional_and_nan_refused(self):
        hours = fake_hours(); hours[3] = {**hours[3], "hour": 3.5}
        with self.assertRaises(ValueError):
            plan_day(hours, month=7, day=15)
        hours = fake_hours(); hours[3] = {**hours[3], "wbgt_upper90_c": float("nan")}
        with self.assertRaises(ValueError):
            plan_day(hours, month=7, day=15)

    def test_unknown_names_refused(self):
        for kw in ({"workload": "extreme"}, {"clothing": "suit"},
                   {"jurisdiction": "mars"}, {"bound": "upper99"},
                   {"span_hours": 0}):
            with self.assertRaises(ValueError, msg=str(kw)):
                plan_day(fake_hours(), month=7, day=15, **kw)

    def test_estimate_input_contract(self):
        for args in [(42, 138, 13, 196, 25.28), (42, 38, 25, 196, 25.28),
                     (float("nan"), 38, 13, 196, 25.28)]:
            with self.assertRaises(ValueError, msg=str(args)):
                estimate_wbgt(*args)
        with self.assertRaises(ValueError):
            estimate_wbgt(42, 38, 13, 196, 25.28, wind_ms=-1.0)



class PlanParameterContract(unittest.TestCase):
    # 0.5.0: schedule parameters refused by name (docs/plan-parameter.json).
    # Under 0.4.0 acclim_day=0 removed the ramp, month=13 disabled the
    # Qatar ban, and acclimatized="false" selected acclimatized limits.
    def test_invalid_schedule_parameters_refused(self):
        for kw in ({"acclim_day": 0}, {"acclim_day": -1},
                   {"acclim_day": 2.5}, {"acclim_day": True},
                   {"month": 13}, {"month": 0}, {"day": 32},
                   {"month": 2, "day": 30}, {"earliest_start": -1},
                   {"earliest_start": 4.9}, {"latest_end": 25},
                   {"earliest_start": 20, "latest_end": 22},
                   {"acclimatized": "false"}, {"new_worker": "false"}):
            args = {"month": 7, "day": 15}
            args.update(kw)
            with self.assertRaises(ValueError, msg=str(kw)):
                plan_day(fake_hours(), **args)

    def test_empty_hours_refused_and_valid_edges_accepted(self):
        with self.assertRaises(ValueError):
            plan_day([], month=7, day=15)
        with self.assertRaises(ValueError):
            plan_day(None, month=7, day=15)
        self.assertGreater(
            plan_day(fake_hours(), month=2, day=29)["work_minutes"], 0)
        self.assertGreater(plan_day(
            fake_hours(), acclim_day=30, month=7, day=15)["work_minutes"], 0)
        self.assertGreater(plan_day(
            fake_hours(), earliest_start=0, latest_end=24,
            month=7, day=15)["work_minutes"], 0)

    def test_acclimatization_cap_refuses_invalid_day(self):
        for bad in (0, -1, 2.5, True, "1"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                acclimatization_cap(bad, True)
        self.assertEqual(acclimatization_cap(None, True), 1.0)




class TestGate(unittest.TestCase):
    def _scenario(self, **params):
        hours = [{"hour": h, "wbgt_mean_c": 30.0, "wbgt_upper80_c": 30.4,
                  "wbgt_upper90_c": 30.8} for h in range(24)]
        base = {"workload": "moderate", "acclimatized": True,
                "clothing": "work_clothes", "jurisdiction": "qatar",
                "span_hours": 11, "acclim_day": None, "new_worker": True,
                "month": 7, "day": 30, "bound": "upper90",
                "earliest_start": 4.0, "latest_end": 22.0}
        return hours, {**base, **params}

    def test_gate_passes_identical_and_fails_weakened(self):
        from heatshift.gate import compare_scenarios
        bh, bp = self._scenario()
        self.assertTrue(compare_scenarios(bh, bp, bh, bp)["passed"])
        ch, cp = self._scenario(bound="mean", workload="light",
                                jurisdiction="generic")
        result = compare_scenarios(bh, bp, ch, cp)
        self.assertFalse(result["passed"])
        self.assertTrue(any("bound weakened" in v for v in result["violations"]))

    def test_gate_refuses_different_hours(self):
        from heatshift.gate import compare_scenarios
        from heatshift.optimizer import InputContractError
        bh, bp = self._scenario()
        ch = [dict(h) for h in bh]
        ch[14]["wbgt_upper90_c"] = 20.0  # cooler duplicate-day trick
        with self.assertRaises(InputContractError):
            compare_scenarios(bh, bp, ch, bp)

    def _mild_scenario(self, **params):
        # Constant mild WBGT: exposure 0 both sides, so only the named
        # protective-weakening check can catch a ramp change (0.7.0).
        hours = [{"hour": h, "wbgt_mean_c": 24.0, "wbgt_upper80_c": 24.2,
                  "wbgt_upper90_c": 24.4} for h in range(24)]
        base = {"workload": "moderate", "acclimatized": True,
                "clothing": "work_clothes", "jurisdiction": "generic",
                "span_hours": 11, "acclim_day": 1, "new_worker": True,
                "month": 7, "day": 30, "bound": "upper90",
                "earliest_start": 4.0, "latest_end": 22.0}
        return hours, {**base, **params}

    def test_gate_names_ramp_cap_weakenings(self):
        from heatshift.gate import compare_scenarios
        bh, bp = self._mild_scenario()
        for cand in ({"acclim_day": 5}, {"new_worker": False},
                     {"acclim_day": 2}):
            ch, cp = self._mild_scenario(**cand)
            result = compare_scenarios(bh, bp, ch, cp)
            self.assertFalse(result["passed"], cand)
            self.assertTrue(any("acclimatization ramp weakened" in v
                                for v in result["violations"]), cand)
            self.assertGreater(result["candidate"]["work_minutes"],
                               result["baseline"]["work_minutes"])
        # Controls: identical passes; strengthening (day 5->1) passes.
        self.assertTrue(compare_scenarios(bh, bp, bh, bp)["passed"])
        sh, sp = self._mild_scenario(acclim_day=5)
        self.assertTrue(compare_scenarios(sh, sp, bh, bp)["passed"])

    def test_gate_refuses_invalid_thresholds_by_name(self):
        from heatshift.gate import compare_scenarios
        from heatshift.optimizer import InputContractError
        bh, bp = self._scenario()
        nan, inf = float("nan"), float("inf")
        for field, value in (
                ("max_exposure_increase_pct", nan),
                ("max_exposure_increase_pct", inf),
                ("max_exposure_increase_pct", -1.0),
                ("max_exposure_increase_pct", True),
                ("max_peak_increase_c", nan),
                ("max_peak_increase_c", "0.5"),
                ("max_stop_hours_increase", 1.5),
                ("max_stop_hours_increase", -1),
                ("allow_protective_change", "false"),
                ("allow_protective_change", 1)):
            with self.assertRaises(InputContractError) as ctx:
                compare_scenarios(bh, bp, bh, bp, **{field: value})
            self.assertIn(field, str(ctx.exception))
        # Control: large finite thresholds + explicit allow still work.
        self.assertTrue(compare_scenarios(
            bh, bp, bh, bp, max_exposure_increase_pct=10000.0,
            max_peak_increase_c=100.0, max_stop_hours_increase=24,
            allow_protective_change=True)["passed"])

    def test_gate_fails_exposure_increase_from_zero_baseline(self):
        from heatshift.gate import compare_scenarios
        hours = []
        for h in range(24):
            upper90 = 24.9 if h < 18 else 25.4
            hours.append({"hour": h, "wbgt_mean_c": upper90 - 0.4,
                          "wbgt_upper80_c": upper90 - 0.2,
                          "wbgt_upper90_c": upper90})
        _, bp = self._mild_scenario(acclim_day=None, earliest_start=4.0,
                                    latest_end=15.0)
        _, cp = self._mild_scenario(acclim_day=None, earliest_start=12.0,
                                    latest_end=23.0)
        result = compare_scenarios(hours, bp, hours, cp)
        self.assertEqual(
            result["baseline"]["heat_exposure_degree_minutes_above25"], 0.0)
        self.assertGreater(
            result["candidate"]["heat_exposure_degree_minutes_above25"], 0.0)
        self.assertFalse(result["passed"])
        self.assertTrue(any("zero baseline" in v
                            for v in result["violations"]))


class DuplicateKeyContract(unittest.TestCase):
    """0.8.0: duplicate keys/columns and NaN/Infinity JSON tokens are
    refused by name at every input door (measured on 0.7.0 in
    scripts/duplicate_key_benchmark.py)."""

    def _write(self, name, text):
        import tempfile
        fd, path = tempfile.mkstemp(suffix=name)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        self.addCleanup(os.unlink, path)
        return path

    def test_csv_duplicate_columns_refused_by_name(self):
        from heatshift.cli import _hours_from_csv, main
        # Calm second temp_c column must not erase the 48 C first one.
        path = self._write("dup.csv", "hour,temp_c,rh_pct,temp_c\n"
                           + "".join(f"{h},48,60,25\n" for h in range(24)))
        with self.assertRaisesRegex(ValueError, "duplicate column.*temp_c"):
            _hours_from_csv(path, 25.28)
        self.assertEqual(main(["plan", path, "--lat", "25.28"]), 3)
        self.assertEqual(main(["audit", path, "--lat", "25.28"]), 3)
        # Control: one extra unknown column is still accepted.
        ok = self._write("ok.csv", "hour,temp_c,rh_pct,note\n"
                         + "".join(f"{h},48,60,site-a\n" for h in range(24)))
        hours, _ = _hours_from_csv(ok, 25.28)
        self.assertEqual(hours[13]["wbgt_upper90_c"], 43.55)

    def test_gate_scenario_duplicate_keys_refused_by_name(self):
        from heatshift.gate import load_scenario
        from heatshift.optimizer import InputContractError
        rows = ",".join(
            '{"hour": %d, "wbgt_mean_c": 24.0, "wbgt_upper80_c": 24.2, '
            '"wbgt_upper90_c": 38.0, "wbgt_upper90_c": 24.4}' % h
            for h in range(24))
        path = self._write("dup.json",
                           '{"hours": [%s], "params": {}}' % rows)
        with self.assertRaisesRegex(InputContractError,
                                    "duplicate key 'wbgt_upper90_c'"):
            load_scenario(path)
        # Identical-value duplicates are refused too.
        same = self._write("same.json", '{"hours": [{"hour": 13, '
                           '"hour": 13, "wbgt_upper90_c": 24.4}], '
                           '"params": {}}')
        with self.assertRaisesRegex(InputContractError,
                                    "duplicate key 'hour'"):
            load_scenario(same)

    def test_model_duplicate_keys_refused_by_name(self):
        from heatshift.model import ModelContractError
        model_path = os.path.join(os.path.dirname(__file__), "..", "src",
                                  "heatshift", "data", "model.json")
        with open(model_path, encoding="utf-8") as fh:
            text = fh.read()
        dup = self._write("model.json",
                          '{"sha256": "%s", %s' % ("0" * 64,
                                                   text.lstrip()[1:]))
        with self.assertRaisesRegex(ModelContractError,
                                    "duplicate key 'sha256'"):
            load_model(dup)
        # Control: the shipped artifact loads via the explicit path.
        self.assertTrue(load_model(model_path)["sha256"]
                        .startswith("a66310242ed22549"))

    def test_nonstandard_json_constants_refused_by_name(self):
        from heatshift.gate import load_scenario
        from heatshift.optimizer import InputContractError
        path = self._write("nan.json",
                           '{"hours": [{"hour": 13, "wbgt_mean_c": NaN, '
                           '"wbgt_upper80_c": 24.2, '
                           '"wbgt_upper90_c": 24.4}], "params": {}}')
        with self.assertRaisesRegex(InputContractError,
                                    "non-standard JSON constant 'NaN'"):
            load_scenario(path)
        inf = self._write("inf.json",
                          '{"hours": [{"hour": 13, '
                          '"wbgt_upper90_c": 24.4}], "params": '
                          '{"earliest_start": Infinity}}')
        with self.assertRaisesRegex(InputContractError,
                                    "non-standard JSON constant 'Infinity'"):
            load_scenario(inf)


if __name__ == "__main__":
    unittest.main()
