import unittest

from reef import load_config_json
from reef.heat_exchangers import (
    CondenserAirOperatingPoint,
    EvaporatorAirOperatingPoint,
    condenser_heat_transfer_capacity_w,
    evaluate_condenser_air,
    evaluate_evaporator_air,
)


class HeatExchangerComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config_json("examples/nominal_v0_1.json")

    def test_evaporator_typed_result_closes_air_energy(self):
        result = evaluate_evaporator_air(self.config, 3000.0, 278.15)
        self.assertIsInstance(result, EvaporatorAirOperatingPoint)
        self.assertAlmostEqual(result.air_side_heat_removed_w, 3000.0, delta=1e-6)
        self.assertAlmostEqual(result.sensible_cooling_w + result.latent_cooling_w, 3000.0, delta=1e-6)
        self.assertGreater(result.ua_capacity_limit_w, 3000.0)
        self.assertEqual(result.to_dict()["coil_process_model"], "apparatus_dewpoint_bypass_factor")

    def test_condenser_typed_result_and_capacity_are_positive(self):
        capacity = condenser_heat_transfer_capacity_w(self.config, 323.15)
        result = evaluate_condenser_air(self.config, 4500.0)
        self.assertGreater(capacity, 0.0)
        self.assertIsInstance(result, CondenserAirOperatingPoint)
        self.assertEqual(result.air_side_heat_gain_w, 4500.0)
        self.assertGreater(result.outlet.dry_bulb_c, result.inlet.dry_bulb_c)
        self.assertEqual(result.to_dict()["air_side_heat_gain_w"], 4500.0)


if __name__ == "__main__":
    unittest.main()
