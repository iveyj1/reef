from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any

from .compressor_map import CompressorMap, load_compressor_map_json
from .explorer import (
    FaultDefinition,
    SweepAxis,
    available_sweep_parameters,
    parameter_effect_scope,
    run_sweep,
)
from .io import ScenarioDefinition, load_scenario_json
from .properties import CoolPropBackend, IdealR290Backend, RefrigerantBackend

MAX_REQUEST_BYTES = 65_536
MAX_SWEEP_POINTS = 101

FAULT_OPTIONS = {
    "condenser_airflow_remaining_fraction": "Condenser airflow remaining fraction",
    "condenser_ua_remaining_fraction": "Condenser UA remaining fraction",
    "evaporator_airflow_remaining_fraction": "Evaporator airflow remaining fraction",
    "evaporator_ua_remaining_fraction": "Evaporator UA remaining fraction",
    "compressor_isentropic_efficiency_multiplier": "Compressor isentropic-efficiency multiplier",
    "compressor_volumetric_efficiency_multiplier": "Compressor volumetric-efficiency multiplier",
    "txv_stuck_opening_fraction": "TXV stuck opening fraction",
    "refrigerant_charge_override_kg": "Refrigerant charge override (inventory only)",
}


@dataclass(frozen=True)
class WebApplication:
    scenario: ScenarioDefinition
    backend: RefrigerantBackend
    compressor_map: CompressorMap | None = None
    map_power_to_refrigerant_fraction: float | None = None


def execute_sweep_request(application: WebApplication, payload: dict[str, Any]) -> dict[str, Any]:
    parameter = payload.get("parameter")
    values = payload.get("values")
    if not isinstance(parameter, str) or not isinstance(values, list):
        raise ValueError("request requires string parameter and numeric values array")
    if not 1 <= len(values) <= MAX_SWEEP_POINTS:
        raise ValueError(f"sweep must contain 1 to {MAX_SWEEP_POINTS} points")
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
        raise ValueError("all sweep values must be numbers")
    axis = SweepAxis(parameter, tuple(float(value) for value in values))

    fault_payload = payload.get("fault")
    faults: tuple[FaultDefinition, ...] = ()
    if fault_payload is not None:
        if not isinstance(fault_payload, dict):
            raise ValueError("fault must be an object or null")
        kind = fault_payload.get("kind")
        value = fault_payload.get("value")
        if not isinstance(kind, str) or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("fault requires string kind and numeric value")
        faults = (FaultDefinition(kind, float(value)),)

    common = {
        "compressor_map": application.compressor_map,
        "map_power_to_refrigerant_fraction": application.map_power_to_refrigerant_fraction,
    }
    baseline = run_sweep(application.scenario, application.backend, (axis,), **common)
    modified = (
        run_sweep(application.scenario, application.backend, (axis,), faults=faults, **common)
        if faults
        else None
    )
    return {
        "steady_state_independent_points": True,
        "validation_claim_allowed": False,
        "baseline": baseline.to_dict(),
        "modified": modified.to_dict() if modified is not None else None,
    }


def application_options(application: WebApplication) -> dict[str, Any]:
    return {
        "cycle_model": application.scenario.cycle_model,
        "backend": application.backend.name,
        "parameters": [
            {"path": parameter, "effect_scope": parameter_effect_scope(parameter)}
            for parameter in available_sweep_parameters()
        ],
        "faults": [{"kind": kind, "label": label} for kind, label in FAULT_OPTIONS.items()],
        "maximum_sweep_points": MAX_SWEEP_POINTS,
        "validation_claim_allowed": False,
    }


def _handler_class(application: WebApplication):
    page = files("reef").joinpath("web/index.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/":
                self._send_bytes(200, "text/html; charset=utf-8", page)
            elif self.path == "/api/options":
                self._send_json(200, application_options(application))
            else:
                self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/sweep":
                self._send_json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_REQUEST_BYTES:
                    raise ValueError(f"request body must be 1 to {MAX_REQUEST_BYTES} bytes")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("request JSON must be an object")
                response = execute_sweep_request(application, payload)
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(400, {"error": type(exc).__name__, "message": str(exc)})
                return
            except Exception as exc:
                self._send_json(422, {"error": type(exc).__name__, "message": str(exc)})
                return
            self._send_json(200, response)

        def log_message(self, format: str, *args: object) -> None:
            print(f"reef-web: {self.address_string()} - {format % args}", file=sys.stderr)

        def _send_json(self, status: int, value: dict[str, Any]) -> None:
            self._send_bytes(status, "application/json", json.dumps(value, sort_keys=True).encode("utf-8"))

        def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'",
            )
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local Reef steady-state scenario explorer.")
    parser.add_argument("scenario", help="fixed-suction v0.1 or coupled-TXV v0.2 JSON scenario")
    parser.add_argument("--backend", choices=("ideal", "coolprop"), default="coolprop")
    parser.add_argument("--compressor-map", metavar="MAP")
    parser.add_argument("--map-power-to-refrigerant-fraction", type=float)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.host not in {"127.0.0.1", "localhost"}:
            raise ValueError("reef-web supports loopback binding only")
        scenario = load_scenario_json(args.scenario)
        backend = CoolPropBackend(scenario.config.refrigerant) if args.backend == "coolprop" else IdealR290Backend()
        compressor_map = load_compressor_map_json(args.compressor_map) if args.compressor_map else None
        application = WebApplication(
            scenario=scenario,
            backend=backend,
            compressor_map=compressor_map,
            map_power_to_refrigerant_fraction=args.map_power_to_refrigerant_fraction,
        )
        server = ThreadingHTTPServer((args.host, args.port), _handler_class(application))
    except Exception as exc:
        print(f"reef-web: error: {exc}", file=sys.stderr)
        return 2

    url = f"http://{args.host}:{server.server_port}/"
    print(f"reef-web: serving {url}", file=sys.stderr)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
