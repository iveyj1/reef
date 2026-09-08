import unittest
from dataclasses import replace

from reef import (
    IdealR290Backend,
    CoupledSolverConfig,
    ExpansionDeviceConfig,
    IncompressibleOrificeExpansionDevice,
    load_config_json,
    solve_residential_ac_coupled,
)


class CoupledOperatingMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = load_config_json("examples/nominal_v0_1.json")
        cls.backend = IdealR290Backend()
        cls.solver = CoupledSolverConfig(-25.0, 20.0)

    def solve(self, airflow, outdoor_c, area=1.0e-6):
        config = replace(
            self.base,
            evaporator=replace(
                self.base.evaporator,
                air=replace(self.base.evaporator.air, airflow_m3_per_s=airflow),
            ),
            condenser=replace(
                self.base.condenser,
                air=replace(self.base.condenser.air, inlet_dry_bulb_c=outdoor_c),
            ),
        )
        valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(area))
        return solve_residential_ac_coupled(config, self.backend, valve, self.solver)

    def test_airflow_and_outdoor_temperature_matrix_is_ordered_and_closed(self):
        airflows = (0.12, 0.19, 0.30)
        outdoor_temperatures = (30.0, 35.0, 40.0, 45.0)
        results = {
            (airflow, outdoor): self.solve(airflow, outdoor)
            for airflow in airflows
            for outdoor in outdoor_temperatures
        }
        for result in results.values():
            self.assertEqual(result["status"]["txv_regime"], "regulating")
            self.assertLess(result["diagnostics"]["coupled_scaled_residual_max_abs"], 1e-6)
            self.assertGreater(result["performance"]["expansion_device_opening_fraction"], 0.0)
            self.assertLess(result["performance"]["expansion_device_opening_fraction"], 1.0)

        for airflow in airflows:
            condensing = [
                results[(airflow, outdoor)]["performance"]["condensing_temperature_c"]
                for outdoor in outdoor_temperatures
            ]
            self.assertEqual(condensing, sorted(condensing))
        for outdoor in outdoor_temperatures:
            evaporating = [
                results[(airflow, outdoor)]["performance"]["evaporating_temperature_c"]
                for airflow in airflows
            ]
            self.assertEqual(evaporating, sorted(evaporating))

    def test_maximum_opening_transition_is_continuous(self):
        limited = self.solve(0.19, 35.0, area=4.96e-7)
        regulating = self.solve(0.19, 35.0, area=4.97e-7)
        self.assertEqual(limited["status"]["txv_regime"], "maximum_opening")
        self.assertEqual(regulating["status"]["txv_regime"], "regulating")
        self.assertLess(
            abs(
                limited["performance"]["evaporating_temperature_c"]
                - regulating["performance"]["evaporating_temperature_c"]
            ),
            0.01,
        )
        self.assertLess(
            abs(limited["performance"]["mass_flow_kg_s"] - regulating["performance"]["mass_flow_kg_s"]),
            5e-5,
        )


if __name__ == "__main__":
    unittest.main()
