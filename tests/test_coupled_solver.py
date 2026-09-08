import unittest
from dataclasses import replace

from reef import (
    CompressorConfig,
    ExpansionDeviceConfig,
    IdealR290Backend,
    IncompressibleOrificeExpansionDevice,
    load_config_json,
)
from reef.compressor_map import CompressorMapError, load_compressor_map_json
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
        self.assertEqual(diagnostics["coupled_solver_bounds"]["evaporating_temperature_c"], [-30.0, 25.0])
        self.assertEqual(diagnostics["coupled_solver_bounds"]["superheat_k"], [0.1, 50.0])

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

    def test_maximum_opening_regime_solves_higher_superheat(self):
        limited_valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(4.5e-7))
        result = solve_residential_ac_coupled(
            self.config, self.backend, limited_valve, self.solver_config
        )
        self.assertEqual(result["status"]["txv_regime"], "maximum_opening")
        self.assertEqual(result["performance"]["expansion_device_opening_fraction"], 1.0)
        self.assertGreater(result["performance"]["superheat_k"], self.config.control.superheat_k)
        self.assertGreater(result["diagnostics"]["txv_superheat_target_error_k"], 0.0)
        self.assertAlmostEqual(
            result["diagnostics"]["compressor_valve_mass_flow_residual_kg_s"], 0.0, delta=1e-9
        )

    def test_minimum_opening_regime_solves_lower_superheat(self):
        limited_valve = IncompressibleOrificeExpansionDevice(
            ExpansionDeviceConfig(1.0e-6, minimum_opening_fraction=0.5)
        )
        result = solve_residential_ac_coupled(
            self.config, self.backend, limited_valve, self.solver_config
        )
        self.assertEqual(result["status"]["txv_regime"], "minimum_opening")
        self.assertEqual(result["performance"]["expansion_device_opening_fraction"], 0.5)
        self.assertLess(result["performance"]["superheat_k"], self.config.control.superheat_k)
        self.assertLess(result["diagnostics"]["txv_superheat_target_error_k"], 0.0)
        self.assertAlmostEqual(
            result["diagnostics"]["compressor_valve_mass_flow_residual_kg_s"], 0.0, delta=1e-9
        )

    def test_exact_superheat_map_can_solve_regulating_but_not_limited_regime(self):
        compressor_map = load_compressor_map_json(
            "tests/fixtures/synthetic_affine_compressor_map.json"
        )
        map_config = replace(
            self.config,
            compressor=CompressorConfig(speed_rev_per_s=50.0, model="map"),
            evaporator=replace(self.config.evaporator, ua_w_per_k=70.0),
        )
        map_solver = CoupledSolverConfig(-10.0, 0.0)
        regulating = solve_residential_ac_coupled(
            map_config,
            self.backend,
            self.valve,
            map_solver,
            compressor_map=compressor_map,
            map_power_to_refrigerant_fraction=0.9,
        )
        self.assertEqual(regulating["status"]["txv_regime"], "regulating")
        self.assertAlmostEqual(regulating["performance"]["superheat_k"], 5.0)

        undersized = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(4.0e-7))
        with self.assertRaisesRegex(SimulationError, "limited superheat cannot be solved.*map"):
            solve_residential_ac_coupled(
                map_config,
                self.backend,
                undersized,
                map_solver,
                compressor_map=compressor_map,
                map_power_to_refrigerant_fraction=0.9,
            )

    def test_fixed_return_gas_map_fails_when_coupled_trials_leave_rating_condition(self):
        config = load_config_json("examples/secop_sce21_map_cycle.json")
        compressor_map = load_compressor_map_json(
            "tests/fixtures/secop_sce21mndx_r290_map.json"
        )
        with self.assertRaisesRegex(CompressorMapError, "rating suction condition"):
            solve_residential_ac_coupled(
                config,
                self.backend,
                self.valve,
                CoupledSolverConfig(-25.0, 10.0, maximum_superheat_k=40.0),
                compressor_map=compressor_map,
                map_power_to_refrigerant_fraction=0.9,
            )

    def test_fails_when_limited_superheat_solution_cannot_be_bracketed(self):
        undersized_valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(1.0e-8))
        with self.assertRaisesRegex(SimulationError, "could not bracket maximum_opening superheat"):
            solve_residential_ac_coupled(
                self.config,
                self.backend,
                undersized_valve,
                self.solver_config,
            )


if __name__ == "__main__":
    unittest.main()
