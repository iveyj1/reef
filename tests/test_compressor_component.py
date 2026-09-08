import unittest

from reef.compressor import EfficiencyCompressorModel, MapCompressorModel
from reef.compressor_map import CompressorMapError, load_compressor_map_json
from reef.config import CompressorConfig
from reef.properties import IdealR290Backend


class CompressorComponentTests(unittest.TestCase):
    def setUp(self):
        self.backend = IdealR290Backend()
        self.evaporating_temperature_k = 273.15
        self.suction_pressure_pa = self.backend.saturation_pressure(self.evaporating_temperature_k)
        self.suction = self.backend.state_pt(self.suction_pressure_pa, self.evaporating_temperature_k + 5.0)

    def test_efficiency_model_contract_closes_mass_and_power(self):
        config = CompressorConfig(
            speed_rev_per_s=60.0,
            swept_volume_m3_per_rev=3e-7,
            isentropic_efficiency=0.65,
            volumetric_efficiency=0.75,
            motor_efficiency=0.9,
        )
        result = EfficiencyCompressorModel(config).evaluate(self.backend, self.suction, 313.15)
        expected_mass_flow = 0.75 * 3e-7 * 60.0 * self.suction.density_kg_per_m3
        self.assertAlmostEqual(result.mass_flow_kg_s, expected_mass_flow)
        self.assertAlmostEqual(
            result.refrigerant_power_w,
            result.mass_flow_kg_s * (result.discharge.enthalpy_j_per_kg - self.suction.enthalpy_j_per_kg),
        )
        self.assertAlmostEqual(result.electrical_power_w, result.refrigerant_power_w / 0.9)
        self.assertIsNone(result.reported_cooling_capacity_w)

    def test_map_model_contract_preserves_map_values_and_explicit_heat_fraction(self):
        compressor_map = load_compressor_map_json("tests/fixtures/synthetic_affine_compressor_map.json")
        config = CompressorConfig(speed_rev_per_s=50.0, model="map")
        model = MapCompressorModel(
            config=config,
            compressor_map=compressor_map,
            refrigerant="R290",
            superheat_k=5.0,
            subcooling_k=3.0,
            power_to_refrigerant_fraction=0.9,
        )
        result = model.evaluate(self.backend, self.suction, 313.15)
        self.assertAlmostEqual(result.mass_flow_kg_s, 0.013)
        self.assertAlmostEqual(result.electrical_power_w, 1350.0)
        self.assertAlmostEqual(result.refrigerant_power_w, 1215.0)
        self.assertAlmostEqual(result.electrical_power_not_to_refrigerant_w, 135.0)
        self.assertAlmostEqual(
            result.discharge.enthalpy_j_per_kg - self.suction.enthalpy_j_per_kg,
            1215.0 / 0.013,
        )
        self.assertIsNone(result.shaft_power_w)

    def test_map_model_checks_actual_suction_superheat(self):
        compressor_map = load_compressor_map_json("tests/fixtures/synthetic_affine_compressor_map.json")
        model = MapCompressorModel(
            config=CompressorConfig(speed_rev_per_s=50.0, model="map"),
            compressor_map=compressor_map,
            refrigerant="R290",
            superheat_k=5.0,
            subcooling_k=3.0,
            power_to_refrigerant_fraction=0.9,
        )
        off_rating_suction = self.backend.state_pt(
            self.suction_pressure_pa, self.evaporating_temperature_k + 6.0
        )
        with self.assertRaisesRegex(CompressorMapError, "rating suction condition"):
            model.evaluate(self.backend, off_rating_suction, 313.15)


if __name__ == "__main__":
    unittest.main()
