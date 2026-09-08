import unittest

from reef import IdealR290Backend, load_config_json
from reef.compressor import build_compressor_model
from reef.cycle import CycleAtCondensingPoint, evaluate_cycle_at_condensing_temperature, solve_condensing_temperature


class RefrigerantCycleComponentTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config_json("examples/nominal_v0_1.json")
        self.backend = IdealR290Backend()
        self.compressor = build_compressor_model(self.config, None, None)
        self.evaporating_temperature_k = 278.15
        pressure = self.backend.saturation_pressure(self.evaporating_temperature_k)
        self.suction = self.backend.state_pt(pressure, self.evaporating_temperature_k + 5.0)

    def test_typed_cycle_point_reports_condenser_residual(self):
        point = evaluate_cycle_at_condensing_temperature(
            self.config, self.backend, self.suction, 323.15, self.compressor
        )
        self.assertIsInstance(point, CycleAtCondensingPoint)
        self.assertAlmostEqual(
            point.condenser_energy_residual_w,
            point.refrigerant_heat_rejection_w - point.condenser_capacity_w,
        )
        self.assertGreater(point.mass_flow_kg_s, 0.0)

    def test_bounded_condenser_solver_closes_typed_cycle_point(self):
        solve_result = solve_condensing_temperature(
            self.config,
            self.backend,
            self.suction,
            self.evaporating_temperature_k,
            self.compressor,
            None,
        )
        point = evaluate_cycle_at_condensing_temperature(
            self.config, self.backend, self.suction, solve_result.temperature_k, self.compressor
        )
        self.assertAlmostEqual(point.condenser_energy_residual_w, 0.0, delta=1e-3)
        self.assertGreater(solve_result.iterations, 0)
        self.assertLessEqual(solve_result.final_lower_temperature_k, solve_result.temperature_k)
        self.assertGreaterEqual(solve_result.final_upper_temperature_k, solve_result.temperature_k)
        self.assertAlmostEqual(solve_result.residual_w, point.condenser_energy_residual_w)


if __name__ == "__main__":
    unittest.main()
