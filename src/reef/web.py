from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any

from .compressor_map import CompressorMap, load_compressor_map_json
from .engineering_limits import assess_engineering_limits
from .explorer import (
    FaultDefinition,
    SweepAxis,
    apply_faults,
    get_scenario_parameter,
    run_sweep,
    set_scenario_parameter,
    sweep_parameter_definitions,
)
from .io import ScenarioDefinition, load_scenario_json
from .properties import CoolPropBackend, IdealR290Backend, RefrigerantBackend
from .simulation import solve_scenario

MAX_REQUEST_BYTES = 65_536
MAX_SWEEP_POINTS = 101

FAULT_OPTIONS = {
    "condenser_airflow_remaining_fraction": ("Condenser airflow restriction", "fraction remaining, (0, 1]"),
    "condenser_ua_remaining_fraction": ("Condenser UA degradation", "fraction remaining, (0, 1]"),
    "evaporator_airflow_remaining_fraction": ("Evaporator airflow restriction", "fraction remaining, (0, 1]"),
    "evaporator_ua_remaining_fraction": ("Evaporator UA degradation", "fraction remaining, (0, 1]"),
    "compressor_isentropic_efficiency_multiplier": ("Compressor isentropic-efficiency degradation", "multiplier, (0, 1]"),
    "compressor_volumetric_efficiency_multiplier": ("Compressor volumetric-efficiency degradation", "multiplier, (0, 1]"),
    "txv_stuck_opening_fraction": ("TXV stuck opening", "opening fraction, [0, 1]"),
    "refrigerant_charge_override_kg": ("Refrigerant charge override (inventory only)", "absolute charge, kg"),
}


@dataclass(frozen=True)
class WebApplication:
    scenario: ScenarioDefinition
    backend: RefrigerantBackend
    compressor_map: CompressorMap | None = None
    map_power_to_refrigerant_fraction: float | None = None


def execute_sweep_request(application: WebApplication, payload: dict[str, Any]) -> dict[str, Any]:
    axes_payload = payload.get("axes")
    if axes_payload is None and "parameter" in payload:  # initial UI/API compatibility
        axes_payload = [{"parameter": payload.get("parameter"), "values": payload.get("values")}]
    if not isinstance(axes_payload, list) or not 1 <= len(axes_payload) <= 2:
        raise ValueError("request requires one or two sweep axes")
    axes = tuple(_parse_axis(axis) for axis in axes_payload)
    if len({axis.parameter for axis in axes}) != len(axes):
        raise ValueError("sweep axes must use distinct parameters")
    point_count = 1
    for axis in axes:
        point_count *= len(axis.values)
    if point_count > MAX_SWEEP_POINTS:
        raise ValueError(f"combined sweep must contain at most {MAX_SWEEP_POINTS} points")

    scenario, applied_overrides = _apply_overrides(application.scenario, payload.get("overrides", {}))
    faults = _parse_faults(payload.get("fault"))

    common = {
        "compressor_map": application.compressor_map,
        "map_power_to_refrigerant_fraction": application.map_power_to_refrigerant_fraction,
    }
    baseline = run_sweep(scenario, application.backend, axes, **common)
    modified = (
        run_sweep(scenario, application.backend, axes, faults=faults, **common)
        if faults
        else None
    )
    return {
        "steady_state_independent_points": True,
        "validation_claim_allowed": False,
        "applied_overrides": applied_overrides,
        "baseline": _annotated_sweep(baseline.to_dict(), application.backend),
        "modified": _annotated_sweep(modified.to_dict(), application.backend) if modified is not None else None,
    }


def execute_operating_point_request(application: WebApplication, payload: dict[str, Any]) -> dict[str, Any]:
    scenario, applied_overrides = _apply_overrides(application.scenario, payload.get("overrides", {}))
    faults = _parse_faults(payload.get("fault"))
    applied_faults: list[dict[str, Any]] = []
    if faults:
        application_result = apply_faults(scenario, faults)
        scenario = application_result.scenario
        applied_faults = [asdict(fault) for fault in application_result.applied_faults]
    result = solve_scenario(
        scenario,
        application.backend,
        compressor_map=application.compressor_map,
        map_power_to_refrigerant_fraction=application.map_power_to_refrigerant_fraction,
    )
    result["engineering_limit_assessments"] = [
        assessment.to_dict() for assessment in assess_engineering_limits(result, application.backend)
    ]
    return {
        "steady_state_operating_point": True,
        "validation_claim_allowed": False,
        "applied_overrides": applied_overrides,
        "applied_faults": applied_faults,
        "result": result,
    }


def _apply_overrides(
    scenario: ScenarioDefinition,
    overrides_payload: Any,
) -> tuple[ScenarioDefinition, dict[str, float]]:
    if not isinstance(overrides_payload, dict):
        raise ValueError("overrides must be an object")
    applied: dict[str, float] = {}
    for parameter, value in overrides_payload.items():
        if not isinstance(parameter, str) or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("override keys and values must be parameter names and numbers")
        numeric_value = float(value)
        scenario = set_scenario_parameter(scenario, parameter, numeric_value)
        applied[parameter] = numeric_value
    return scenario, applied


def _parse_faults(fault_payload: Any) -> tuple[FaultDefinition, ...]:
    if fault_payload is None:
        return ()
    if not isinstance(fault_payload, dict):
        raise ValueError("fault must be an object or null")
    kind = fault_payload.get("kind")
    value = fault_payload.get("value")
    if not isinstance(kind, str) or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("fault requires string kind and numeric value")
    return (FaultDefinition(kind, float(value)),)


def _annotated_sweep(sweep: dict[str, Any], backend: RefrigerantBackend) -> dict[str, Any]:
    for point in sweep["points"]:
        result = point.get("result")
        if point.get("success") and isinstance(result, dict):
            result["engineering_limit_assessments"] = [
                assessment.to_dict() for assessment in assess_engineering_limits(result, backend)
            ]
    return sweep


def _parse_axis(payload: Any) -> SweepAxis:
    if not isinstance(payload, dict):
        raise ValueError("each sweep axis must be an object")
    parameter = payload.get("parameter")
    values = payload.get("values")
    if not isinstance(parameter, str) or not isinstance(values, list):
        raise ValueError("each axis requires string parameter and numeric values array")
    if not 1 <= len(values) <= MAX_SWEEP_POINTS:
        raise ValueError(f"each sweep axis must contain 1 to {MAX_SWEEP_POINTS} points")
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
        raise ValueError("all sweep values must be numbers")
    return SweepAxis(parameter, tuple(float(value) for value in values))


def _exploration_span(parameter: str, baseline: float | None) -> dict[str, float] | None:
    if baseline is None:
        return None
    if parameter.endswith("inlet_dry_bulb_c"):
        return {"minimum": baseline - (15.0 if parameter.startswith("condenser") else 10.0), "maximum": baseline + (15.0 if parameter.startswith("condenser") else 10.0), "step": 0.5}
    if parameter.endswith("airflow_m3_per_s") or parameter.endswith("ua_w_per_k"):
        return {"minimum": baseline * 0.25, "maximum": baseline * 1.5, "step": baseline * 0.01}
    if parameter == "compressor.speed_rev_per_s":
        return {"minimum": baseline * 0.5, "maximum": baseline * 1.25, "step": baseline * 0.01}
    if parameter == "control.superheat_k":
        return {"minimum": 0.0, "maximum": 20.0, "step": 0.5}
    if parameter == "control.subcooling_k":
        return {"minimum": 0.0, "maximum": 15.0, "step": 0.5}
    if parameter.endswith("inlet_dewpoint_c"):
        return {"minimum": baseline - 10.0, "maximum": baseline + 5.0, "step": 0.5}
    return None


def application_options(application: WebApplication) -> dict[str, Any]:
    definitions = sweep_parameter_definitions()
    return {
        "cycle_model": application.scenario.cycle_model,
        "backend": application.backend.name,
        "parameters": [
            {
                "path": definition.path,
                "label": definition.label,
                "unit": definition.unit,
                "valid_range": definition.valid_range,
                "effect_scope": definition.effect_scope,
                "baseline_value": get_scenario_parameter(application.scenario, definition.path),
                "provenance": "loaded scenario input",
                "validation_status": "unvalidated model input",
                "exploration_span": _exploration_span(
                    definition.path,
                    get_scenario_parameter(application.scenario, definition.path),
                ),
            }
            for definition in definitions
        ],
        "faults": [
            {"kind": kind, "label": details[0], "value_guidance": details[1]}
            for kind, details in FAULT_OPTIONS.items()
        ],
        "model_assumptions": [
            "Independent steady-state points; no transient or thermostat cycling",
            "R290 CoolProp properties required for engineering screening",
            "Charge affects inventory reporting only",
            "Faults are parameter transformations, not diagnoses",
            "Coupled valve effective area and flow law are not validated",
        ],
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
            if self.path not in {"/api/sweep", "/api/operating-point"}:
                self._send_json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_REQUEST_BYTES:
                    raise ValueError(f"request body must be 1 to {MAX_REQUEST_BYTES} bytes")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("request JSON must be an object")
                response = (
                    execute_sweep_request(application, payload)
                    if self.path == "/api/sweep"
                    else execute_operating_point_request(application, payload)
                )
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
