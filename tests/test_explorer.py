import unittest

from reef import (
    FaultDefinition,
    IdealR290Backend,
    SweepAxis,
    apply_faults,
    load_scenario_json,
    get_scenario_parameter,
    parameter_effect_scope,
    run_sweep,
    sweep_parameter_definitions,
    solve_scenario,
)


class ScenarioExplorerTests(unittest.TestCase):
    def setUp(self):
        self.fixed = load_scenario_json("examples/nominal_v0_1.json")
        self.coupled = load_scenario_json("examples/coupled_v0_2.json")
        self.backend = IdealR290Backend()

    def test_common_dispatch_matches_single_point_sweep(self):
        direct = solve_scenario(self.fixed, self.backend)
        sweep = run_sweep(
            self.fixed,
            self.backend,
            [SweepAxis("condenser.air.inlet_dry_bulb_c", (35.0,))],
        )
        self.assertEqual(sweep.success_count, 1)
        self.assertEqual(sweep.failure_count, 0)
        self.assertEqual(sweep.points[0].result, direct)

    def test_two_axis_sweep_preserves_cartesian_order_and_failures(self):
        sweep = run_sweep(
            self.fixed,
            self.backend,
            [
                SweepAxis("evaporator.air.inlet_dry_bulb_c", (27.0, 10.0)),
                SweepAxis("condenser.air.inlet_dry_bulb_c", (30.0, 40.0)),
            ],
        )
        self.assertEqual(len(sweep.points), 4)
        self.assertEqual(sweep.success_count, 2)
        self.assertEqual(sweep.failure_count, 2)
        self.assertEqual(
            [point.coordinates for point in sweep.points],
            [
                {
                    "evaporator.air.inlet_dry_bulb_c": 27.0,
                    "condenser.air.inlet_dry_bulb_c": 30.0,
                },
                {
                    "evaporator.air.inlet_dry_bulb_c": 27.0,
                    "condenser.air.inlet_dry_bulb_c": 40.0,
                },
                {
                    "evaporator.air.inlet_dry_bulb_c": 10.0,
                    "condenser.air.inlet_dry_bulb_c": 30.0,
                },
                {
                    "evaporator.air.inlet_dry_bulb_c": 10.0,
                    "condenser.air.inlet_dry_bulb_c": 40.0,
                },
            ],
        )
        self.assertEqual(sweep.points[2].error_type, "ValueError")
        self.assertIn("dewpoint", sweep.points[2].error_message)

    def test_fault_transforms_are_immutable_and_explicit(self):
        baseline_flow = self.fixed.config.condenser.air.airflow_m3_per_s
        application = apply_faults(
            self.fixed,
            [
                FaultDefinition("condenser_airflow_remaining_fraction", 0.5),
                FaultDefinition("condenser_ua_remaining_fraction", 0.8),
            ],
        )
        self.assertEqual(self.fixed.config.condenser.air.airflow_m3_per_s, baseline_flow)
        self.assertEqual(application.scenario.config.condenser.air.airflow_m3_per_s, baseline_flow * 0.5)
        self.assertEqual(application.scenario.config.condenser.ua_w_per_k, self.fixed.config.condenser.ua_w_per_k * 0.8)
        self.assertTrue(all(fault.performance_coupled for fault in application.applied_faults))

    def test_stuck_txv_uses_fixed_opening_and_solves_limited_regime(self):
        application = apply_faults(
            self.coupled,
            [FaultDefinition("txv_stuck_opening_fraction", 0.45)],
        )
        result = solve_scenario(application.scenario, self.backend)
        self.assertEqual(result["status"]["txv_regime"], "maximum_opening")
        self.assertEqual(result["performance"]["expansion_device_opening_fraction"], 0.45)

    def test_charge_fault_is_inventory_only(self):
        baseline = solve_scenario(self.fixed, self.backend)
        application = apply_faults(
            self.fixed,
            [FaultDefinition("refrigerant_charge_override_kg", 0.5)],
        )
        changed = solve_scenario(application.scenario, self.backend)
        self.assertFalse(application.applied_faults[0].performance_coupled)
        self.assertEqual(parameter_effect_scope("charge_kg"), "inventory_only")
        self.assertEqual(changed["performance"], baseline["performance"])
        self.assertEqual(changed["inventory"]["configured_charge_kg"], 0.5)
        self.assertNotEqual(
            changed["inventory"]["nominal_unallocated_charge_after_receiver_kg"],
            baseline["inventory"]["nominal_unallocated_charge_after_receiver_kg"],
        )

    def test_parameter_metadata_and_getter_expose_units_and_scope(self):
        definitions = {item.path: item for item in sweep_parameter_definitions()}
        outdoor = definitions["condenser.air.inlet_dry_bulb_c"]
        self.assertEqual(outdoor.unit, "°C")
        self.assertEqual(
            get_scenario_parameter(self.fixed, outdoor.path),
            self.fixed.config.condenser.air.inlet_dry_bulb_c,
        )
        self.assertEqual(definitions["charge_kg"].effect_scope, "inventory_only")

    def test_unknown_and_incompatible_faults_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "unsupported sweep parameter"):
            SweepAxis("unknown.parameter", (1.0,))
        with self.assertRaisesRegex(ValueError, "unsupported fault kind"):
            FaultDefinition("overcharge_performance", 1.2)
        with self.assertRaisesRegex(ValueError, "coupled TXV scenario"):
            apply_faults(self.fixed, [FaultDefinition("txv_stuck_opening_fraction", 0.5)])
        with self.assertRaisesRegex(ValueError, "must be in"):
            apply_faults(
                self.fixed,
                [FaultDefinition("condenser_airflow_remaining_fraction", 0.0)],
            )


if __name__ == "__main__":
    unittest.main()
