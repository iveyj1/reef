import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reef import (
    IdealR290Backend,
    config_from_mapping,
    load_config_json,
    load_scenario_json,
    result_to_json,
    scenario_from_mapping,
    solve_residential_ac,
)


SCENARIO = {
    "system_type": "residential_ac",
    "mode": "steady_state",
    "refrigerant": "R290",
    "charge_kg": 0.35,
    "control": {
        "evaporator_saturation_temperature_c": 5.0,
        "superheat_k": 5.0,
        "subcooling_k": 3.0,
    },
    "compressor": {
        "swept_volume_m3_per_rev": 0.0000003,
        "speed_rev_per_s": 60.0,
        "isentropic_efficiency": 0.65,
        "volumetric_efficiency": 0.75,
        "motor_efficiency": 1.0,
    },
    "evaporator": {
        "ua_w_per_k": 900.0,
        "air": {
            "airflow_m3_per_s": 0.45,
            "inlet_dry_bulb_c": 27.0,
            "inlet_dewpoint_c": 16.0,
        },
    },
    "condenser": {
        "ua_w_per_k": 1200.0,
        "air": {
            "airflow_m3_per_s": 0.65,
            "inlet_dry_bulb_c": 35.0,
            "inlet_dewpoint_c": 20.0,
        },
    },
}


class IoCliTests(unittest.TestCase):
    def test_config_from_mapping_and_result_json(self):
        config = config_from_mapping(SCENARIO)
        result = solve_residential_ac(config, IdealR290Backend())
        encoded = result_to_json(result)
        decoded = json.loads(encoded)
        self.assertTrue(decoded["status"]["converged"])
        self.assertIn("performance", decoded)
        self.assertEqual(decoded["status"]["model_version"], "0.1")
        self.assertEqual(decoded["status"]["result_schema_version"], "1.0")

    def test_load_config_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenario.json"
            path.write_text(json.dumps(SCENARIO), encoding="utf-8")
            config = load_config_json(path)
        self.assertEqual(config.system_type, "residential_ac")
        self.assertEqual(config.refrigerant, "R290")

    def test_loads_explicit_coupled_scenario(self):
        scenario = load_scenario_json("examples/coupled_v0_2.json")
        self.assertEqual(scenario.cycle_model, "coupled_txv_v0_2")
        self.assertIsNotNone(scenario.expansion_device)
        self.assertIsNotNone(scenario.coupled_solver)
        with self.assertRaisesRegex(ValueError, "use load_scenario_json"):
            load_config_json("examples/coupled_v0_2.json")

    def test_rejects_unknown_scenario_and_component_fields(self):
        unknown_top = dict(SCENARIO)
        unknown_top["refrigernat"] = "R290"
        with self.assertRaisesRegex(ValueError, "unknown scenario field.*refrigernat"):
            scenario_from_mapping(unknown_top)

        unknown_component = json.loads(json.dumps(SCENARIO))
        unknown_component["evaporator"]["uua_w_per_k"] = 900.0
        with self.assertRaisesRegex(ValueError, "unknown evaporator field.*uua_w_per_k"):
            scenario_from_mapping(unknown_component)

    def test_rejects_coupled_blocks_in_fixed_suction_scenario(self):
        invalid = dict(SCENARIO)
        invalid["expansion_device"] = {
            "model": "incompressible_inlet_quadratic_orifice",
            "maximum_effective_area_m2": 1e-6,
        }
        with self.assertRaisesRegex(ValueError, "must not specify coupled"):
            scenario_from_mapping(invalid)

    def test_cli_smoke(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenario.json"
            path.write_text(json.dumps(SCENARIO), encoding="utf-8")
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "reef.cli",
                    str(path),
                    "--backend",
                    "ideal",
                    "--compare",
                    "tests/fixtures/residential_ac_1ton_screening_envelope.json",
                    "--compact",
                ],
                check=False,
                text=True,
                capture_output=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        decoded = json.loads(completed.stdout)
        self.assertGreater(decoded["performance"]["cooling_capacity_w"], 0.0)
        self.assertFalse(decoded["comparison"]["validation_claim_allowed"])
        self.assertEqual(decoded["status"]["cycle_model"], "fixed_suction_v0_1")

    def test_coupled_cli_smoke(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "reef.cli",
                "examples/coupled_v0_2.json",
                "--backend",
                "ideal",
                "--compact",
            ],
            check=False,
            text=True,
            capture_output=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        decoded = json.loads(completed.stdout)
        self.assertEqual(decoded["status"]["model_version"], "0.2-dev")
        self.assertEqual(decoded["status"]["txv_regime"], "regulating")
        self.assertLess(decoded["diagnostics"]["coupled_scaled_residual_max_abs"], 1e-6)


if __name__ == "__main__":
    unittest.main()
