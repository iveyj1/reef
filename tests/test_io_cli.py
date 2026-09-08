import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reef import IdealR290Backend, config_from_mapping, load_config_json, result_to_json, solve_residential_ac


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

    def test_load_config_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenario.json"
            path.write_text(json.dumps(SCENARIO), encoding="utf-8")
            config = load_config_json(path)
        self.assertEqual(config.system_type, "residential_ac")
        self.assertEqual(config.refrigerant, "R290")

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


if __name__ == "__main__":
    unittest.main()
