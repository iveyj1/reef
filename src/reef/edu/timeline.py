"""Event timelines on an abstract time axis.

Two fidelity tiers:

* ``interpolate`` - solve only at event breakpoints and blend linearly between
  them. Shows direction and size of change, not the order in which symptoms
  appear.
* ``quasi_steady`` - solve a full charge-coupled steady state at every sample
  while inputs ramp. Slow faults (leaks, fouling) then show the correct
  sequence, e.g. subcooling collapses before the evaporator reacts. There is
  no thermal or refrigerant-migration lag.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

MODES = ("interpolate", "quasi_steady")
MAX_EVENTS = 12
MAX_SAMPLES = 121


@dataclass(frozen=True)
class Event:
    target: str  # "condition:<id>" or "fault:<id>"
    value: float
    start: float
    duration: float

    def validate(self) -> None:
        if not self.target.startswith(("condition:", "fault:")):
            raise ValueError("event target must start with 'condition:' or 'fault:'")
        if self.start < 0 or self.duration < 0:
            raise ValueError("event start and duration must be non-negative")

    @property
    def end(self) -> float:
        return self.start + self.duration


def parse_events(payload: Any) -> tuple[Event, ...]:
    if not isinstance(payload, list) or len(payload) > MAX_EVENTS:
        raise ValueError(f"events must be a list of at most {MAX_EVENTS} items")
    events = []
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError("each event must be an object")
        try:
            event = Event(str(item["target"]), float(item["value"]), float(item["start"]), float(item.get("duration", 0.0)))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid event: {exc}") from exc
        event.validate()
        events.append(event)
    return tuple(sorted(events, key=lambda e: e.start))


def values_at(initial: dict[str, float], events: tuple[Event, ...], time: float) -> dict[str, float]:
    """Piecewise-linear target values; each event ramps from the value at its start."""
    values = dict(initial)
    for event in events:
        if time <= event.start:
            break
        before = values.get(event.target, 0.0)
        if event.duration <= 0 or time >= event.end:
            values[event.target] = event.value
        else:
            values[event.target] = before + (event.value - before) * (time - event.start) / event.duration
    return values


def horizon(events: tuple[Event, ...]) -> float:
    if not events:
        return 10.0
    end = max(event.end for event in events)
    return max(10.0, round(end * 1.15 + 1.0))


def blend(a: Any, b: Any, weight: float) -> Any:
    """Linear blend of two result trees; non-numeric leaves take the nearer side."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a if weight < 0.5 else b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * weight
    if isinstance(a, dict) and isinstance(b, dict):
        return {key: blend(a[key], b[key], weight) if key in b else a[key] for key in a}
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b):
        return [blend(x, y, weight) for x, y in zip(a, b)]
    return a if weight < 0.5 else b


def run_timeline(
    solve_values: Callable[[dict[str, float], Any], dict[str, Any]],
    initial: dict[str, float],
    events: tuple[Event, ...],
    mode: str,
    samples: int,
) -> dict[str, Any]:
    """``solve_values(values, warm_start)`` returns a result dict or raises ValueError."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if not 2 <= samples <= MAX_SAMPLES:
        raise ValueError(f"samples must be in [2, {MAX_SAMPLES}]")
    end = horizon(events)
    times = [end * i / (samples - 1) for i in range(samples)]

    def solve_at(time: float, warm: Any) -> dict[str, Any]:
        values = values_at(initial, events, time)
        try:
            return {"ok": True, "values": values, "result": solve_values(values, warm)}
        except ValueError as exc:
            return {"ok": False, "values": values, "error": str(exc)}

    frames: list[dict[str, Any]] = []
    if mode == "quasi_steady":
        warm = None
        for time in times:
            frame = solve_at(time, warm)
            if frame["ok"]:
                warm = frame["result"]
            frames.append(frame)
    else:
        breakpoints = sorted({0.0, end, *[e.start for e in events], *[e.end for e in events]})
        breakpoints = [t for t in breakpoints if 0.0 <= t <= end]
        solved: list[tuple[float, dict[str, Any]]] = []
        warm = None
        for time in breakpoints:
            frame = solve_at(time, warm)
            if frame["ok"]:
                warm = frame["result"]
            solved.append((time, frame))
        for time in times:
            frames.append(_interpolated_frame(solved, time, values_at(initial, events, time)))
    return {
        "mode": mode,
        "horizon": end,
        "times": times,
        "frames": frames,
        "events": [event.__dict__ for event in events],
    }


def _interpolated_frame(solved: list[tuple[float, dict[str, Any]]], time: float, values: dict[str, float]) -> dict[str, Any]:
    for index in range(len(solved) - 1):
        (t0, f0), (t1, f1) = solved[index], solved[index + 1]
        if t0 <= time <= t1:
            if not (f0["ok"] and f1["ok"]):
                failed = f0 if not f0["ok"] else f1
                return {"ok": False, "values": values, "error": failed["error"]}
            weight = 0.0 if t1 == t0 else (time - t0) / (t1 - t0)
            return {"ok": True, "values": values, "result": blend(f0["result"], f1["result"], weight)}
    last = solved[-1][1]
    return {**last, "values": values}
