import unittest
from dataclasses import replace

from reef import (
    AirSideConfig,
    AuxiliaryPowerConfig,
    CompressorConfig,
    CondenserConfig,
    ControlConfig,
    EvaporatorConfig,
    IdealR290Backend,
    InventoryUncertaintyConfig,
    ReceiverConfig,
    SimulationConfig,
    SimulationError,
    solve_residential_ac,
)


class SolverTests(unittest.TestCase):
    def make_config(self):
        return SimulationConfig(
            charge_kg=0.35,
            control=ControlConfig(evaporator_saturation_temperature_c=5.0, superheat_k=5.0, subcooling_k=3.0),
            compressor=CompressorConfig(
                swept_volume_m3_per_rev=0.0000003,
                speed_rev_per_s=60.0,
                isentropic_efficiency=0.65,
                volumetric_efficiency=0.75,
                motor_efficiency=1.0,
            ),
            evaporator=EvaporatorConfig(
                ua_w_per_k=900.0,
                air=AirSideConfig(airflow_m3_per_s=0.45, inlet_dry_bulb_c=27.0, inlet_dewpoint_c=16.0),
                internal_volume_m3=0.0008,
            ),
            condenser=CondenserConfig(
                ua_w_per_k=1200.0,
                air=AirSideConfig(airflow_m3_per_s=0.65, inlet_dry_bulb_c=35.0, inlet_dewpoint_c=20.0),
                internal_volume_m3=0.0010,
            ),
            receiver=ReceiverConfig(volume_m3=0.0003),
        )

    def test_solves_nominal_case(self):
        result = solve_residential_ac(self.make_config(), IdealR290Backend())
        self.assertTrue(result["status"]["converged"])
        perf = result["performance"]
        self.assertGreater(perf["condenser_pressure_pa"], perf["evaporator_pressure_pa"])
        self.assertGreater(perf["compressor_shaft_power_w"], 0.0)
        self.assertGreater(perf["cooling_capacity_w"], 0.0)
        self.assertGreater(perf["compressor_cop_cooling"], 1.0)
        self.assertIsNone(perf["whole_unit_electrical_power_w"])
        self.assertFalse(perf["whole_unit_power_complete"])
        diagnostics = result["diagnostics"]
        self.assertAlmostEqual(diagnostics["condenser_energy_residual_w"], 0.0, delta=1e-2)
        self.assertAlmostEqual(diagnostics["cycle_energy_residual_w"], 0.0, delta=1e-9)
        self.assertAlmostEqual(diagnostics["compressor_energy_residual_w"], 0.0, delta=1e-9)
        self.assertAlmostEqual(diagnostics["expansion_isenthalpic_residual_j_per_kg"], 0.0, delta=1e-9)
        self.assertGreater(diagnostics["condenser_solver"]["iterations"], 0)
        self.assertLessEqual(
            diagnostics["condenser_solver"]["final_lower_temperature_k"],
            perf["condensing_temperature_c"] + 273.15,
        )
        self.assertGreaterEqual(
            diagnostics["condenser_solver"]["final_upper_temperature_k"],
            perf["condensing_temperature_c"] + 273.15,
        )

    def test_reports_required_state_points(self):
        result = solve_residential_ac(self.make_config(), IdealR290Backend())
        state_points = result["state_points"]
        for name in (
            "compressor_inlet",
            "compressor_outlet",
            "condenser_outlet",
            "expansion_valve_outlet",
            "evaporator_outlet",
        ):
            self.assertIn(name, state_points)
            self.assertIn("pressure_pa", state_points[name])
            self.assertIn("enthalpy_j_per_kg", state_points[name])

        suction = state_points["compressor_inlet"]
        discharge = state_points["compressor_outlet"]
        liquid = state_points["condenser_outlet"]
        expanded = state_points["expansion_valve_outlet"]
        self.assertGreater(discharge["pressure_pa"], suction["pressure_pa"])
        self.assertGreater(discharge["enthalpy_j_per_kg"], suction["enthalpy_j_per_kg"])
        self.assertGreater(discharge["enthalpy_j_per_kg"], liquid["enthalpy_j_per_kg"])
        self.assertAlmostEqual(liquid["enthalpy_j_per_kg"], expanded["enthalpy_j_per_kg"])
        self.assertGreater(suction["enthalpy_j_per_kg"], expanded["enthalpy_j_per_kg"])

    def test_reports_air_and_inventory_outputs(self):
        result = solve_residential_ac(self.make_config(), IdealR290Backend())
        self.assertIn("evaporator", result["air"])
        self.assertIn("condenser", result["air"])
        self.assertLess(
            result["air"]["evaporator"]["outlet"]["dry_bulb_c"],
            result["air"]["evaporator"]["inlet"]["dry_bulb_c"],
        )
        self.assertLessEqual(
            result["air"]["evaporator"]["outlet"]["dewpoint_c"],
            result["air"]["evaporator"]["outlet"]["dry_bulb_c"],
        )
        self.assertTrue(result["inventory"]["approximate"])
        inventory = result["inventory"]
        self.assertIn("receiver_liquid_kg", inventory)
        self.assertEqual(inventory["model"], "duty_weighted_regions_homogeneous_equilibrium")
        for component in ("evaporator", "condenser"):
            regions = inventory["regions"][component]
            self.assertAlmostEqual(sum(region["volume_fraction"] for region in regions.values()), 1.0)
            for region in regions.values():
                self.assertGreaterEqual(region["liquid_kg"], 0.0)
                self.assertGreaterEqual(region["vapor_kg"], 0.0)
        component_total = sum(
            inventory[name]
            for name in (
                "evaporator_liquid_kg",
                "evaporator_vapor_kg",
                "condenser_liquid_kg",
                "condenser_vapor_kg",
                "receiver_liquid_kg",
            )
        )
        self.assertAlmostEqual(component_total, inventory["total_estimated_modeled_inventory_kg"])
        self.assertEqual(inventory["charge_assessment"]["classification"], "indeterminate")
        self.assertFalse(inventory["charge_assessment"]["diagnoses_actual_undercharge_or_overcharge"])
        self.assertIn("ph", result["diagram_points"])
        self.assertIn("ts", result["diagram_points"])

    def test_evaporator_air_energy_balance(self):
        result = solve_residential_ac(self.make_config(), IdealR290Backend())
        self.assertAlmostEqual(result["diagnostics"]["evaporator_energy_residual_w"], 0.0, delta=1e-6)
        self.assertGreater(result["air"]["evaporator"]["ua_capacity_limit_w"], result["performance"]["cooling_capacity_w"])

    def test_requires_explicit_property_backend(self):
        with self.assertRaisesRegex(ValueError, "property backend is required"):
            solve_residential_ac(self.make_config())

    def test_rejects_evaporator_demand_above_ua_capacity(self):
        config = self.make_config()
        undersized = SimulationConfig(
            compressor=config.compressor,
            evaporator=EvaporatorConfig(ua_w_per_k=0.1, air=config.evaporator.air),
            condenser=config.condenser,
            control=config.control,
        )
        with self.assertRaisesRegex(SimulationError, "exceeds evaporator"):
            solve_residential_ac(undersized, IdealR290Backend())

    def test_charge_compatibility_bounds_require_explicit_uncertainty(self):
        config = replace(
            self.make_config(),
            inventory_uncertainty=InventoryUncertaintyConfig(
                modeled_relative_uncertainty=0.5,
                unmodeled_refrigerant_volume_m3=0.0002,
            ),
        )
        result = solve_residential_ac(config, IdealR290Backend())
        assessment = result["inventory"]["charge_assessment"]
        self.assertNotEqual(assessment["classification"], "indeterminate")
        self.assertLess(assessment["compatible_charge_minimum_kg"], assessment["compatible_charge_maximum_kg"])
        self.assertFalse(assessment["diagnoses_actual_undercharge_or_overcharge"])

        low = solve_residential_ac(replace(config, charge_kg=0.0), IdealR290Backend())
        high = solve_residential_ac(replace(config, charge_kg=10.0), IdealR290Backend())
        self.assertEqual(low["inventory"]["charge_assessment"]["classification"], "below_estimated_compatible_range")
        self.assertEqual(high["inventory"]["charge_assessment"]["classification"], "above_estimated_compatible_range")

    def test_reports_whole_unit_power_only_when_auxiliaries_are_complete(self):
        config = self.make_config()
        complete = SimulationConfig(
            compressor=config.compressor,
            evaporator=config.evaporator,
            condenser=config.condenser,
            control=config.control,
            auxiliary_power=AuxiliaryPowerConfig(80.0, 100.0, 20.0),
        )
        result = solve_residential_ac(complete, IdealR290Backend())
        performance = result["performance"]
        self.assertTrue(performance["whole_unit_power_complete"])
        self.assertAlmostEqual(performance["auxiliary_power_w"], 200.0)
        self.assertAlmostEqual(
            performance["whole_unit_electrical_power_w"],
            performance["compressor_electrical_power_w"] + 200.0,
        )
        self.assertLess(performance["whole_unit_eer_w_per_w"], performance["compressor_cop_cooling"])

    def test_rejects_nonfinite_and_impossible_environmental_inputs(self):
        config = self.make_config()
        nonfinite_airflow = replace(
            config,
            evaporator=replace(
                config.evaporator,
                air=replace(config.evaporator.air, airflow_m3_per_s=float("nan")),
            ),
        )
        with self.assertRaisesRegex(ValueError, "airflow must be finite"):
            solve_residential_ac(nonfinite_airflow, IdealR290Backend())

        impossible_dewpoint = replace(
            config,
            evaporator=replace(
                config.evaporator,
                air=replace(config.evaporator.air, inlet_dewpoint_c=30.0),
            ),
        )
        with self.assertRaisesRegex(ValueError, "dewpoint.*no greater than dry bulb"):
            solve_residential_ac(impossible_dewpoint, IdealR290Backend())

        missing_dewpoint = replace(
            config,
            evaporator=replace(
                config.evaporator,
                air=replace(config.evaporator.air, inlet_dewpoint_c=None),
            ),
        )
        with self.assertRaisesRegex(ValueError, "evaporator inlet dewpoint is required"):
            solve_residential_ac(missing_dewpoint, IdealR290Backend())

    def test_rejects_invalid_efficiency(self):
        config = self.make_config()
        bad = SimulationConfig(
            compressor=CompressorConfig(
                swept_volume_m3_per_rev=config.compressor.swept_volume_m3_per_rev,
                speed_rev_per_s=config.compressor.speed_rev_per_s,
                isentropic_efficiency=0.0,
                volumetric_efficiency=config.compressor.volumetric_efficiency,
                motor_efficiency=config.compressor.motor_efficiency,
            ),
            evaporator=config.evaporator,
            condenser=config.condenser,
        )
        with self.assertRaises(ValueError):
            solve_residential_ac(bad, IdealR290Backend())


if __name__ == "__main__":
    unittest.main()
