import copy
import unittest

from reef import (
    FaultDefinition,
    IdealR290Backend,
    apply_faults,
    assess_engineering_limits,
    load_scenario_json,
    solve_scenario,
)


class EngineeringLimitAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.backend = IdealR290Backend()
        self.scenario = load_scenario_json("examples/coupled_v0_2.json")
        self.result = solve_scenario(self.scenario, self.backend)

    def assessments(self, result=None):
        return {
            item.code: item
            for item in assess_engineering_limits(result or self.result, self.backend)
        }

    def test_nominal_reports_observations_without_invented_equipment_limits(self):
        assessments = self.assessments()
        self.assertEqual(assessments["pressure_ratio_limit"].state, "not_assessed")
        self.assertGreater(assessments["pressure_ratio_limit"].observed_value, 1.0)
        self.assertEqual(assessments["discharge_temperature_limit"].state, "not_assessed")
        self.assertEqual(assessments["txv_saturation"].state, "within_model_boundary")
        self.assertEqual(assessments["possible_coil_freezing"].state, "within_model_boundary")
        self.assertGreater(assessments["critical_property_margin"].observed_value, 0.0)

    def test_valve_limited_regime_activates_warning(self):
        changed = apply_faults(
            self.scenario,
            [FaultDefinition("txv_stuck_opening_fraction", 0.45)],
        ).scenario
        result = solve_scenario(changed, self.backend)
        assessment = self.assessments(result)["txv_saturation"]
        self.assertEqual(assessment.state, "warning")
        self.assertEqual(assessment.observed_value, "maximum_opening")

    def test_freezing_boundary_uses_reported_apparatus_dewpoint(self):
        result = copy.deepcopy(self.result)
        result["air"]["evaporator"]["apparatus_dewpoint_c"] = -0.1
        assessment = self.assessments(result)["possible_coil_freezing"]
        self.assertEqual(assessment.state, "warning")
        self.assertEqual(assessment.limit, "> 0 °C")


if __name__ == "__main__":
    unittest.main()
