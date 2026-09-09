import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from reef import IdealR290Backend, load_scenario_json, set_scenario_parameter, solve_scenario
from reef.web import (
    MAX_REQUEST_BYTES,
    WebApplication,
    _handler_class,
    application_options,
    execute_operating_point_request,
    execute_sweep_request,
)


class WebScenarioExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = WebApplication(
            load_scenario_json("examples/coupled_v0_2.json"),
            IdealR290Backend(),
        )

    def test_request_executor_returns_baseline_and_fault_series(self):
        response = execute_sweep_request(
            self.application,
            {
                "parameter": "condenser.air.inlet_dry_bulb_c",
                "values": [30.0, 35.0],
                "fault": {
                    "kind": "condenser_airflow_remaining_fraction",
                    "value": 0.7,
                },
            },
        )
        self.assertFalse(response["validation_claim_allowed"])
        self.assertEqual(response["baseline"]["point_count"], 2)
        self.assertEqual(response["modified"]["point_count"], 2)
        self.assertEqual(
            response["modified"]["applied_faults"][0]["changed_parameter"],
            "condenser.air.airflow_m3_per_s",
        )
        assessments = response["baseline"]["points"][0]["result"]["engineering_limit_assessments"]
        self.assertTrue(any(item["code"] == "pressure_ratio_limit" for item in assessments))

    def test_operating_point_override_matches_direct_model_and_is_annotated(self):
        response = execute_operating_point_request(
            self.application,
            {"overrides": {"condenser.air.inlet_dry_bulb_c": 40.0}},
        )
        self.assertTrue(response["steady_state_operating_point"])
        self.assertEqual(response["applied_overrides"], {"condenser.air.inlet_dry_bulb_c": 40.0})
        self.assertEqual(response["result"]["air"]["condenser"]["inlet"]["dry_bulb_c"], 40.0)
        direct_scenario = set_scenario_parameter(
            self.application.scenario,
            "condenser.air.inlet_dry_bulb_c",
            40.0,
        )
        direct = solve_scenario(direct_scenario, self.application.backend)
        self.assertEqual(response["result"]["performance"], direct["performance"])
        self.assertTrue(response["result"]["engineering_limit_assessments"])
        self.assertEqual(self.application.scenario.config.condenser.air.inlet_dry_bulb_c, 35.0)

    def test_operating_point_supports_explicit_fixed_txv_fault(self):
        response = execute_operating_point_request(
            self.application,
            {"fault": {"kind": "txv_stuck_opening_fraction", "value": 0.45}},
        )
        self.assertEqual(response["result"]["status"]["txv_regime"], "maximum_opening")
        self.assertEqual(response["applied_faults"][0]["value"], 0.45)

    def test_two_axis_request_and_baseline_override(self):
        response = execute_sweep_request(
            self.application,
            {
                "axes": [
                    {"parameter": "condenser.air.inlet_dry_bulb_c", "values": [30.0, 35.0]},
                    {"parameter": "condenser.air.airflow_m3_per_s", "values": [0.8, 1.0]},
                ],
                "overrides": {"condenser.ua_w_per_k": 900.0},
            },
        )
        self.assertEqual(response["baseline"]["point_count"], 4)
        self.assertEqual(len(response["baseline"]["axes"]), 2)
        self.assertEqual(response["applied_overrides"], {"condenser.ua_w_per_k": 900.0})
        self.assertIsNone(response["modified"])

    def test_duplicate_axes_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "distinct parameters"):
            execute_sweep_request(
                self.application,
                {
                    "axes": [
                        {"parameter": "condenser.air.inlet_dry_bulb_c", "values": [30.0]},
                        {"parameter": "condenser.air.inlet_dry_bulb_c", "values": [35.0]},
                    ]
                },
            )

    def test_options_expose_charge_as_inventory_only(self):
        options = application_options(self.application)
        charge = next(item for item in options["parameters"] if item["path"] == "charge_kg")
        self.assertEqual(charge["effect_scope"], "inventory_only")
        self.assertEqual(charge["unit"], "kg")
        self.assertEqual(charge["valid_range"], "≥ 0")
        self.assertEqual(charge["baseline_value"], self.application.scenario.config.charge_kg)
        self.assertFalse(options["validation_claim_allowed"])

    def test_local_http_page_api_and_request_limit(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_class(self.application))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(base + "/", timeout=5) as response:
                page = response.read().decode("utf-8")
            self.assertIn("Reef Steady-State Scenario Explorer", page)
            self.assertIn("Run sweep", page)
            self.assertIn("Baseline inputs", page)
            self.assertIn("Enable axis 2", page)
            self.assertIn("Selected point engineering view", page)
            self.assertIn("Interactive operating point", page)
            self.assertIn("1 · Suction", page)
            self.assertIn("2 · Discharge", page)
            self.assertIn("3 · Condenser outlet", page)
            self.assertIn("4 · Expansion outlet", page)
            self.assertIn("scheduleSystemSolve", page)
            self.assertIn("P–h cycle path", page)
            self.assertIn("Charge changes affect inventory only", page)

            with urlopen(base + "/api/options", timeout=5) as response:
                options = json.load(response)
            self.assertEqual(options["cycle_model"], "coupled_txv_v0_2")
            outdoor = next(p for p in options["parameters"] if p["path"] == "condenser.air.inlet_dry_bulb_c")
            self.assertLess(outdoor["exploration_span"]["minimum"], outdoor["baseline_value"])

            point_request = Request(
                base + "/api/operating-point",
                data=json.dumps({"overrides": {"control.superheat_k": 6.0}}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(point_request, timeout=5) as response:
                point = json.load(response)
            self.assertEqual(point["result"]["performance"]["superheat_k"], 6.0)

            oversized = Request(
                base + "/api/sweep",
                data=b"x" * (MAX_REQUEST_BYTES + 1),
                method="POST",
            )
            try:
                urlopen(oversized, timeout=5)
                self.fail("oversized request should fail")
            except HTTPError as exc:
                self.assertEqual(exc.code, 400)
                exc.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
