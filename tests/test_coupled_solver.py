import unittest
from dataclasses import replace

from reef import ExpansionDeviceConfig, IdealR290Backend, IncompressibleOrificeExpansionDevice, load_config_json
from reef.coupled_solver import CoupledSolverConfig, solve_residential_ac_coupled
from reef.solver import SimulationError


class CoupledSolverTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config_json("examples/nominal_v0_1.json")
        self.backend = IdealR290Backend()
        self.solver_config = CoupledSolverConfig(-30.0, 25.0)
        self.valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(1.0e-6))

    def test_regulating_solution_closes_three_component_equations(self):
        result = solve_residential_ac_coupled(
            self.config,
            self.backend,
            self.valve,
            self.solver_config,
        )
        self.assertTrue(result["status"]["converged"])
        self.assertEqual(result["status"]["txv_regime"], "regulating")
        self.assertEqual(result["status"]["cycle_model"], "coupled_regulating_txv_v0_2")
        self.assertGreater(result["performance"]["expansion_device_opening_fraction"], 0.0)
        self.assertLess(result["performance"]["expansion_device_opening_fraction"], 1.0)
        diagnostics = result["diagnostics"]
        self.assertAlmostEqual(diagnostics["compressor_valve_mass_flow_residual_kg_s"], 0.0, delta=1e-12)
        self.assertAlmostEqual(diagnostics["evaporator_component_energy_residual_w"], 0.0, delta=1e-6)
        self.assertAlmostEqual(diagnostics["condenser_energy_residual_w"], 0.0, delta=1e-3)
        self.assertLess(diagnostics["coupled_scaled_residual_max_abs"], 1e-6)

    def test_evaporating_temperature_responds_to_airflow(self):
        low_flow_config = replace(
            self.config,
            evaporator=replace(
                self.config.evaporator,
                air=replace(self.config.evaporator.air, airflow_m3_per_s=0.12),
            ),
        )
        nominal = solve_residential_ac_coupled(
            self.config, self.backend, self.valve, self.solver_config
        )
        low_flow = solve_residential_ac_coupled(
            low_flow_config, self.backend, self.valve, self.solver_config
        )
        self.assertLess(
            low_flow["performance"]["evaporating_temperature_c"],
            nominal["performance"]["evaporating_temperature_c"],
        )

    def test_fails_when_required_regulating_opening_exceeds_limit(self):
        undersized_valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(1.0e-8))
        with self.assertRaisesRegex(SimulationError, "opening required.*outside configured bounds"):
            solve_residential_ac_coupled(
                self.config,
                self.backend,
                undersized_valve,
                self.solver_config,
            )


if __name__ == "__main__":
    unittest.main()
