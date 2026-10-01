"""Thread-safe facade used by the trainer web server."""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from dataclasses import replace
from importlib.resources import files
from typing import Any

from .catalog import CHARGE_REGIONS, CONDITION_IDS, CONDITIONS, FLAGS, READINGS
from .faults import FAULTS_BY_ID, apply_faults, fault_catalog
from .props import Fluid
from .solver import SolveGuess, calibrate, solve
from .system import PISTON_DESIGN, TXV_DESIGN, Calibration, OperatingInputs, SystemDesign, design_inputs
from .timeline import parse_events, run_timeline

DESIGNS: dict[str, SystemDesign] = {"txv": TXV_DESIGN, "piston": PISTON_DESIGN}
CACHE_SIZE = 512


def load_fidelity_register() -> list[dict[str, Any]]:
    return json.loads(files("reef.edu").joinpath("fidelity.json").read_text(encoding="utf-8"))


class Trainer:
    def __init__(self, refrigerant: str = "R410A") -> None:
        self._lock = threading.Lock()
        self._fluid = Fluid(refrigerant)
        self._calibrations: dict[str, Calibration] = {}
        self._cache: OrderedDict[tuple, dict[str, Any]] = OrderedDict()

    # ------------------------------------------------------------------ helpers

    def calibration(self, device: str) -> Calibration:
        design = self._design(device)
        if device not in self._calibrations:
            self._calibrations[device] = calibrate(self._fluid, design)
        return self._calibrations[device]

    @staticmethod
    def _design(device: str) -> SystemDesign:
        if device not in DESIGNS:
            raise ValueError(f"metering device must be one of {sorted(DESIGNS)}")
        return DESIGNS[device]

    def _inputs(self, device: str, conditions: dict[str, float], faults: dict[str, float]) -> OperatingInputs:
        unknown = set(conditions) - set(CONDITION_IDS)
        if unknown:
            raise ValueError(f"unknown condition(s): {', '.join(sorted(unknown))}")
        base = replace(design_inputs(self._design(device)), **{k: float(v) for k, v in conditions.items()})
        return apply_faults(base, {k: float(v) for k, v in faults.items()}, device)

    def _solve_inputs(self, device: str, inputs: OperatingInputs, warm: dict[str, Any] | None) -> dict[str, Any]:
        key = (device, inputs)
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached
            guess = None
            if warm is not None:
                guess = SolveGuess(warm["solver"]["condensing_c"], warm["solver"]["evaporating_c"])
            if len(self._fluid._sat_cache) > 200_000:
                self._fluid.clear_cache()
            result = solve(self._fluid, self._design(device), self.calibration(device), inputs, guess)
            self._cache[key] = result
            if len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
            return result

    # ------------------------------------------------------------------ API

    def meta(self) -> dict[str, Any]:
        with self._lock:
            calibrations = {device: self.calibration(device).__dict__ for device in DESIGNS}
            dome = self._dome()
        return {
            "refrigerant": self._fluid.name,
            "devices": {
                device: {
                    "label": "TXV" if device == "txv" else "Piston (fixed orifice)",
                    "design": {
                        "outdoor_c": design.design_outdoor_c,
                        "indoor_c": design.design_indoor_c,
                        "indoor_rh": design.design_indoor_rh,
                        "superheat_k": design.design_superheat_k,
                        "subcooling_k": design.design_subcooling_k,
                    },
                    "calibration": calibrations[device],
                }
                for device, design in DESIGNS.items()
            },
            "conditions": list(CONDITIONS),
            "faults": fault_catalog(),
            "readings": [{"group": g, "key": k, "label": label, "kind": kind} for g, k, label, kind in READINGS],
            "flags": FLAGS,
            "charge_regions": [{"key": k, "label": label} for k, label in CHARGE_REGIONS],
            "fidelity": load_fidelity_register(),
            "dome": dome,
        }

    def _dome(self, points: int = 40) -> list[dict[str, float]]:
        low, high = 2.0e5, 0.97 * self._fluid.critical_pressure_pa
        result = []
        for i in range(points):
            pressure = low * (high / low) ** (i / (points - 1))
            sat = self._fluid.saturation(pressure)
            result.append({"p": pressure, "hl": sat.liquid_enthalpy, "hv": sat.vapor_enthalpy})
        return result

    def solve(self, device: str, conditions: dict[str, float], faults: dict[str, float]) -> dict[str, Any]:
        return self._solve_inputs(device, self._inputs(device, conditions, faults), None)

    def timeline(
        self,
        device: str,
        conditions: dict[str, float],
        faults: dict[str, float],
        events_payload: Any,
        mode: str,
        samples: int,
    ) -> dict[str, Any]:
        events = parse_events(events_payload)
        for event in events:
            kind, _, name = event.target.partition(":")
            if kind == "condition" and name not in CONDITION_IDS:
                raise ValueError(f"unknown condition target: {name}")
            if kind == "fault" and name not in FAULTS_BY_ID:
                raise ValueError(f"unknown fault target: {name}")
        initial = {f"condition:{k}": float(v) for k, v in conditions.items()}
        initial.update({f"fault:{k}": float(v) for k, v in faults.items()})
        design = design_inputs(self._design(device))
        for condition_id in CONDITION_IDS:
            initial.setdefault(f"condition:{condition_id}", getattr(design, condition_id))
        for event in events:
            initial.setdefault(event.target, 0.0)

        def solve_values(values: dict[str, float], warm: Any) -> dict[str, Any]:
            cond = {k.split(":", 1)[1]: v for k, v in values.items() if k.startswith("condition:")}
            fault = {k.split(":", 1)[1]: min(max(v, 0.0), 1.0) for k, v in values.items() if k.startswith("fault:")}
            return self._solve_inputs(device, self._inputs(device, cond, fault), warm)

        return run_timeline(solve_values, initial, events, mode, samples)
