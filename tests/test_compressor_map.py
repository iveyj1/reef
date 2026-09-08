import json
import tempfile
import unittest
from pathlib import Path

from reef import (
    CompressorMapError,
    CoolPropBackend,
    IdealR290Backend,
    load_compressor_map_json,
    load_config_json,
    solve_residential_ac,
)

try:
    import CoolProp.CoolProp  # type: ignore  # noqa: F401
except ImportError:
    HAS_COOLPROP = False
else:
    HAS_COOLPROP = True


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic_affine_compressor_map.json"
SECOP_FIXTURE = ROOT / "tests" / "fixtures" / "secop_sce21mndx_r290_map.json"


class CompressorMapTests(unittest.TestCase):
    def test_trilinear_interpolation_reproduces_affine_fixture(self):
        compressor_map = load_compressor_map_json(FIXTURE)
        result = compressor_map.evaluate(
            evaporating_temperature_c=-5.0,
            condensing_temperature_c=50.0,
            speed_rev_per_s=60.0,
            refrigerant="R290",
            superheat_k=5.0,
            subcooling_k=3.0,
        )
        self.assertAlmostEqual(result.mass_flow_kg_per_s, 0.013)
        self.assertAlmostEqual(result.electrical_power_w, 1600.0)

    def test_refuses_extrapolation(self):
        compressor_map = load_compressor_map_json(FIXTURE)
        with self.assertRaisesRegex(CompressorMapError, "outside map range"):
            compressor_map.evaluate(-15.0, 50.0, 60.0, refrigerant="R290", superheat_k=5.0, subcooling_k=3.0)

    def test_refuses_rating_condition_mismatch(self):
        compressor_map = load_compressor_map_json(FIXTURE)
        with self.assertRaisesRegex(CompressorMapError, "suction condition/subcooling mismatch"):
            compressor_map.evaluate(-5.0, 50.0, 60.0, refrigerant="R290", superheat_k=10.0, subcooling_k=3.0)

    def test_manufacturer_point_preserves_reported_values_and_units(self):
        compressor_map = load_compressor_map_json(SECOP_FIXTURE)
        result = compressor_map.evaluate(
            evaporating_temperature_c=5.0,
            condensing_temperature_c=45.0,
            speed_rev_per_s=50.0,
            refrigerant="R290",
            superheat_k=27.0,
            subcooling_k=0.0,
        )
        self.assertAlmostEqual(result.mass_flow_kg_per_s * 3600.0, 32.50, places=2)
        self.assertAlmostEqual(result.electrical_power_w, 842.0)
        self.assertAlmostEqual(result.cooling_capacity_w, 2778.1)
        self.assertAlmostEqual(result.cooling_capacity_w / result.electrical_power_w, 3.30, places=2)

    @unittest.skipUnless(HAS_COOLPROP, "CoolProp is not installed")
    def test_manufacturer_capacity_is_consistent_with_mass_flow_and_rating_states(self):
        compressor_map = load_compressor_map_json(SECOP_FIXTURE)
        result = compressor_map.evaluate(5.0, 45.0, 50.0, refrigerant="R290", superheat_k=27.0, subcooling_k=0.0)
        backend = CoolPropBackend("R290")
        evaporator_pressure = backend.saturation_pressure(5.0 + 273.15)
        condenser_pressure = backend.saturation_pressure(45.0 + 273.15)
        suction = backend.state_pt(evaporator_pressure, 32.0 + 273.15)
        liquid = backend.state_pq(condenser_pressure, 0.0)
        reconstructed_capacity = result.mass_flow_kg_per_s * (suction.enthalpy_j_per_kg - liquid.enthalpy_j_per_kg)
        self.assertAlmostEqual(reconstructed_capacity / result.cooling_capacity_w, 1.0, delta=0.01)

    @unittest.skipUnless(HAS_COOLPROP, "CoolProp is not installed")
    def test_map_driven_cycle_closes_without_forcing_reported_capacity(self):
        compressor_map = load_compressor_map_json(SECOP_FIXTURE)
        config = load_config_json(ROOT / "examples" / "secop_sce21_map_cycle.json")
        result = solve_residential_ac(
            config,
            CoolPropBackend("R290"),
            compressor_map=compressor_map,
            map_power_to_refrigerant_fraction=0.90,
        )
        self.assertEqual(result["status"]["compressor_model"], "map")
        self.assertIsNone(result["performance"]["compressor_shaft_power_w"])
        self.assertAlmostEqual(
            result["performance"]["compressor_refrigerant_power_w"]
            + result["performance"]["compressor_electrical_power_not_to_refrigerant_w"],
            result["performance"]["compressor_electrical_power_w"],
        )
        self.assertAlmostEqual(result["diagnostics"]["condenser_energy_residual_w"], 0.0, delta=1e-2)
        self.assertLess(abs(result["diagnostics"]["map_cycle_capacity_difference_w"]), 10.0)

    def test_map_mode_requires_explicit_shell_energy_fraction(self):
        compressor_map = load_compressor_map_json(SECOP_FIXTURE)
        config = load_config_json(ROOT / "examples" / "secop_sce21_map_cycle.json")
        with self.assertRaisesRegex(ValueError, "map_power_to_refrigerant_fraction"):
            solve_residential_ac(config, IdealR290Backend(), compressor_map=compressor_map)

    def test_fixed_return_gas_temperature_is_enforced(self):
        compressor_map = load_compressor_map_json(SECOP_FIXTURE)
        with self.assertRaisesRegex(CompressorMapError, "suction condition"):
            compressor_map.evaluate(5.0, 45.0, 50.0, refrigerant="R290", superheat_k=5.0, subcooling_k=0.0)

    def test_refuses_incomplete_grid(self):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        data["points"].pop()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "incomplete.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(CompressorMapError, "complete rectilinear grid"):
                load_compressor_map_json(path)


if __name__ == "__main__":
    unittest.main()
