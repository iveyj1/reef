import unittest

from reef.air import cool_air_adp_bypass, state_from_dry_bulb_dewpoint


class WetCoilTests(unittest.TestCase):
    def test_omitted_humidity_constructs_dry_air_for_sensible_only_use(self):
        state = state_from_dry_bulb_dewpoint(35.0, None)
        self.assertIsNone(state.dewpoint_c)
        self.assertEqual(state.humidity_ratio, 0.0)

    def test_wet_process_conserves_energy_and_removes_moisture(self):
        inlet = state_from_dry_bulb_dewpoint(26.7, 15.6)
        mass_flow = 0.22
        outlet, process = cool_air_adp_bypass(inlet, 3500.0, mass_flow, 900.0)
        air_heat_removed = mass_flow * (inlet.enthalpy_j_per_kg_da - outlet.enthalpy_j_per_kg_da)
        self.assertAlmostEqual(air_heat_removed, 3500.0, delta=1e-6)
        self.assertEqual(process["coil_surface_state"], "wet")
        self.assertLess(outlet.humidity_ratio, inlet.humidity_ratio)
        self.assertLess(process["apparatus_dewpoint_c"], inlet.dewpoint_c)
        self.assertGreater(process["sensible_heat_ratio"], 0.0)
        self.assertLess(process["sensible_heat_ratio"], 1.0)
        self.assertGreater(process["bypass_factor"], 0.0)
        self.assertLess(process["bypass_factor"], 1.0)

    def test_dry_process_preserves_humidity_ratio(self):
        inlet = state_from_dry_bulb_dewpoint(27.0, 10.0)
        outlet, process = cool_air_adp_bypass(inlet, 500.0, 0.22, 500.0)
        self.assertEqual(process["coil_surface_state"], "dry")
        self.assertEqual(process["sensible_heat_ratio"], 1.0)
        self.assertAlmostEqual(outlet.humidity_ratio, inlet.humidity_ratio)
        self.assertAlmostEqual(0.22 * (inlet.enthalpy_j_per_kg_da - outlet.enthalpy_j_per_kg_da), 500.0)


if __name__ == "__main__":
    unittest.main()
