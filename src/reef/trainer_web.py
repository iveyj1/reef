"""Loopback-only web server for the refrigeration technician trainer."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any

from .edu.service import Trainer
from .edu.solver import SolveFailure

MAX_REQUEST_BYTES = 32_768
STATIC_TYPES = {
    "app.js": "text/javascript; charset=utf-8",
    "charts.js": "text/javascript; charset=utf-8",
    "schematic.js": "text/javascript; charset=utf-8",
    "units.js": "text/javascript; charset=utf-8",
    "style.css": "text/css; charset=utf-8",
}


def _number_map(payload: Any, label: str) -> dict[str, float]:
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ValueError(f"{label} must be an object")
    result = {}
    for key, value in payload.items():
        if not isinstance(key, str) or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label} must map names to numbers")
        result[key] = float(value)
    return result


def handle_solve(trainer: Trainer, payload: dict[str, Any]) -> dict[str, Any]:
    device = str(payload.get("device", "txv"))
    conditions = _number_map(payload.get("conditions"), "conditions")
    faults = _number_map(payload.get("faults"), "faults")
    response: dict[str, Any] = {"result": None, "error": None, "baseline": None, "baseline_error": None}
    try:
        response["result"] = trainer.solve(device, conditions, faults)
    except SolveFailure as exc:
        response["error"] = str(exc)
    if any(value > 0 for value in faults.values()):
        try:
            response["baseline"] = trainer.solve(device, conditions, {})
        except SolveFailure as exc:
            response["baseline_error"] = str(exc)
    else:
        response["baseline"] = response["result"]
        response["baseline_error"] = response["error"]
    return response


def handle_timeline(trainer: Trainer, payload: dict[str, Any]) -> dict[str, Any]:
    samples = payload.get("samples", 41)
    if isinstance(samples, bool) or not isinstance(samples, int):
        raise ValueError("samples must be an integer")
    return trainer.timeline(
        str(payload.get("device", "txv")),
        _number_map(payload.get("conditions"), "conditions"),
        _number_map(payload.get("faults"), "faults"),
        payload.get("events", []),
        str(payload.get("mode", "quasi_steady")),
        samples,
    )


def _handler_class(trainer: Trainer):
    root = files("reef").joinpath("web/trainer")
    page = root.joinpath("index.html").read_bytes()
    static = {name: root.joinpath(name).read_bytes() for name in STATIC_TYPES}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/":
                self._send(200, "text/html; charset=utf-8", page)
            elif path.startswith("/static/") and path[8:] in static:
                self._send(200, STATIC_TYPES[path[8:]], static[path[8:]])
            elif path == "/api/meta":
                self._json(200, trainer.meta())
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            handlers = {"/api/solve": handle_solve, "/api/timeline": handle_timeline}
            handler = handlers.get(self.path)
            if handler is None:
                self._json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_REQUEST_BYTES:
                    raise ValueError(f"request body must be 1 to {MAX_REQUEST_BYTES} bytes")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("request JSON must be an object")
                response = handler(trainer, payload)
            except (ValueError, json.JSONDecodeError) as exc:
                self._json(400, {"error": type(exc).__name__, "message": str(exc)})
                return
            except Exception as exc:  # pragma: no cover - defensive
                self._json(500, {"error": type(exc).__name__, "message": str(exc)})
                return
            self._json(200, response)

        def log_message(self, format: str, *args: object) -> None:
            print(f"reef-trainer: {self.address_string()} - {format % args}", file=sys.stderr)

        def _json(self, status: int, value: dict[str, Any]) -> None:
            self._send(status, "application/json", json.dumps(value).encode("utf-8"))

        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:",
            )
            self.end_headers()
            self.wfile.write(body)

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local refrigeration technician trainer.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.host not in {"127.0.0.1", "localhost"}:
            raise ValueError("reef-trainer supports loopback binding only")
        trainer = Trainer()
        trainer.meta()  # calibrate both systems before serving
        server = ThreadingHTTPServer((args.host, args.port), _handler_class(trainer))
    except Exception as exc:
        print(f"reef-trainer: error: {exc}", file=sys.stderr)
        return 2
    url = f"http://{args.host}:{server.server_port}/"
    print(f"reef-trainer: serving {url}", file=sys.stderr)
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
