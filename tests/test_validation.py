import unittest
from pathlib import Path

from reef import CoolPropBackend, IdealR290Backend, compare_to_envelope, load_config_json, load_validation_fixture, solve_residential_ac

try:
    import CoolProp.CoolProp  # type: ignore  # noqa: F401
except ImportError:
    HAS_COOLPROP = False
else:
    HAS_COOLPROP = True


ROOT = Path(__file__).resolve().parents[1]


class ScreeningComparisonTests(unittest.TestCase):
    def test_nominal_example_can_be_compared_without_validation_claim(self):
        config = load_config_json(ROOT / "examples" / "nominal_v0_1.json")
        result = solve_residential_ac(config, IdealR290Backend())
        fixture = load_validation_fixture(ROOT / "tests" / "fixtures" / "residential_ac_1ton_screening_envelope.json")
        comparison = compare_to_envelope(result, fixture)

        self.assertEqual(comparison["comparison_type"], "order_of_magnitude_screening")
        self.assertFalse(comparison["validation_claim_allowed"])
        self.assertFalse(comparison["engineering_comparison_ready"])
        self.assertEqual(set(comparison["comparisons"]), set(fixture["expected_ranges"]))
        # Preserve discrepancies rather than tuning the fallback model to pass.
        self.assertFalse(comparison["comparisons"]["cooling_capacity_w"]["within_range"])

    @unittest.skipUnless(HAS_COOLPROP, "CoolProp is not installed")
    def test_coolprop_nominal_case_passes_screening_envelope(self):
        config = load_config_json(ROOT / "examples" / "nominal_v0_1.json")
        result = solve_residential_ac(config, CoolPropBackend(config.refrigerant))
        fixture = load_validation_fixture(ROOT / "tests" / "fixtures" / "residential_ac_1ton_screening_envelope.json")
        comparison = compare_to_envelope(result, fixture)

        self.assertTrue(comparison["engineering_comparison_ready"])
        self.assertTrue(comparison["all_within_range"])
        self.assertFalse(comparison["validation_claim_allowed"])
        self.assertAlmostEqual(result["diagnostics"]["condenser_energy_residual_w"], 0.0, delta=1e-2)
        self.assertAlmostEqual(result["diagnostics"]["evaporator_energy_residual_w"], 0.0, delta=1e-6)

    @unittest.skipUnless(HAS_COOLPROP, "CoolProp is not installed")
    def test_partial_published_case_preserves_known_discrepancy(self):
        config = load_config_json(ROOT / "examples" / "nominal_v0_1.json")
        result = solve_residential_ac(config, CoolPropBackend(config.refrigerant))
        fixture = load_validation_fixture(ROOT / "tests" / "fixtures" / "r290_inverter_ac_wu_2021_partial.json")
        comparison = compare_to_envelope(result, fixture)

        self.assertTrue(comparison["comparisons"]["compressor_discharge_temperature_c"]["within_range"])
        self.assertFalse(comparison["comparisons"]["cooling_capacity_w"]["within_range"])
        self.assertFalse(comparison["validation_claim_allowed"])


if __name__ == "__main__":
    unittest.main()
