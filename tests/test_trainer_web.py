import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from reef.edu.service import Trainer
from reef.trainer_web import STATIC_TYPES, _handler_class, handle_solve, handle_timeline


class TrainerWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trainer = Trainer()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_class(cls.trainer))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _post(self, path, payload):
        request = Request(self.base + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=120) as response:
            return json.loads(response.read())

    def test_solve_returns_baseline_only_when_faulted(self):
        clean = handle_solve(self.trainer, {"device": "txv"})
        self.assertIsNone(clean["error"])
        self.assertIs(clean["baseline"], clean["result"])
        faulted = handle_solve(self.trainer, {"device": "piston", "faults": {"undercharge": 0.5}})
        self.assertGreater(faulted["result"]["readings"]["superheat_k"], faulted["baseline"]["readings"]["superheat_k"])

    def test_solve_reports_out_of_range_as_error_not_exception(self):
        response = handle_solve(self.trainer, {"device": "txv", "conditions": {"outdoor_c": 46.0}, "faults": {"outdoor_fan_failure": 1.0, "dirty_condenser": 1.0}})
        self.assertIsNone(response["result"])
        self.assertIn("head pressure", response["error"])
        self.assertIsNotNone(response["baseline"])

    def test_invalid_requests_raise_value_errors(self):
        with self.assertRaises(ValueError):
            handle_solve(self.trainer, {"device": "capillary"})
        with self.assertRaises(ValueError):
            handle_solve(self.trainer, {"conditions": {"altitude": 1}})
        with self.assertRaises(ValueError):
            handle_solve(self.trainer, {"faults": {"undercharge": True}})
        with self.assertRaises(ValueError):
            handle_timeline(self.trainer, {"events": [], "samples": 1})

    def test_http_routes(self):
        with urlopen(self.base + "/", timeout=10) as response:
            page = response.read().decode()
            self.assertIn("Reef Trainer", page)
            self.assertIn('id="normal-view-toggle"', page)
            self.assertIn('role="switch"', page)
            self.assertIn("Fault controls are preserved", page)
            self.assertIn("script-src 'self'", response.headers["Content-Security-Policy"])
        for name in STATIC_TYPES:
            with urlopen(f"{self.base}/static/{name}", timeout=10) as response:
                self.assertEqual(response.status, 200)
        app = urlopen(self.base + "/static/app.js", timeout=10).read().decode()
        self.assertIn("toggleNormalView", app)
        self.assertIn('addEventListener("click", toggleNormalView)', app)
        self.assertIn("Refrigerant charge condition", app)
        self.assertIn('min="-100" max="100"', app)
        self.assertIn("CHARGE_SNAP_PERCENT = 5", app)
        self.assertIn('delete state.faults.undercharge', app)
        self.assertIn('delete state.faults.overcharge', app)
        style = urlopen(self.base + "/static/style.css", timeout=10).read().decode()
        self.assertIn(".gauge-head .head-left { flex: 0 0 16rem; min-width: 16rem; }", style)
        schematic = urlopen(self.base + "/static/schematic.js", timeout=10).read().decode()
        self.assertEqual(schematic.count("Coil area fraction"), 2)
        self.assertIn("Cond. sat.", schematic)
        self.assertIn("Evap. sat.", schematic)
        self.assertIn('"Subcool"', schematic)
        self.assertIn('"Superheat"', schematic)
        meta = json.loads(urlopen(self.base + "/api/meta", timeout=60).read())
        self.assertEqual(meta["refrigerant"], "R410A")
        self.assertEqual(set(meta["devices"]), {"txv", "piston"})
        self.assertTrue(meta["fidelity"] and meta["faults"] and meta["dome"])
        with self.assertRaises(HTTPError) as missing:
            urlopen(self.base + "/static/../edu/fidelity.json", timeout=10)
        self.assertEqual(missing.exception.code, 404)
        missing.exception.close()

    def test_http_timeline_and_bad_json(self):
        result = self._post("/api/timeline", {
            "device": "txv",
            "events": [{"target": "condition:outdoor_c", "value": 40, "start": 2, "duration": 4}],
            "mode": "interpolate",
            "samples": 5,
        })
        self.assertEqual(len(result["frames"]), 5)
        request = Request(self.base + "/api/solve", data=b"[1]", headers={"Content-Type": "application/json"})
        with self.assertRaises(HTTPError) as bad:
            urlopen(request, timeout=10)
        self.assertEqual(bad.exception.code, 400)
        bad.exception.close()


if __name__ == "__main__":
    unittest.main()
