from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import product
from math import isfinite
from pathlib import Path
from typing import Any


class CompressorMapError(ValueError):
    pass


@dataclass(frozen=True)
class CompressorMapPoint:
    evaporating_temperature_c: float
    condensing_temperature_c: float
    speed_rev_per_s: float
    mass_flow_kg_per_s: float
    electrical_power_w: float
    cooling_capacity_w: float | None = None


@dataclass(frozen=True)
class CompressorMapResult:
    mass_flow_kg_per_s: float
    electrical_power_w: float
    cooling_capacity_w: float | None


@dataclass(frozen=True)
class CompressorMap:
    name: str
    refrigerant: str
    source: str
    source_status: str
    rating_superheat_k: float | None
    rating_return_gas_temperature_c: float | None
    rating_subcooling_k: float
    includes_auxiliary_power: bool
    points: tuple[CompressorMapPoint, ...]

    def __post_init__(self) -> None:
        if not self.name or not self.refrigerant or not self.source or not self.source_status:
            raise CompressorMapError("map name, refrigerant, source, and source_status are required")
        if (self.rating_superheat_k is None) == (self.rating_return_gas_temperature_c is None):
            raise CompressorMapError("exactly one suction rating convention is required")
        if self.rating_superheat_k is not None and self.rating_superheat_k < 0:
            raise CompressorMapError("rating superheat must be non-negative")
        if self.rating_subcooling_k < 0:
            raise CompressorMapError("rating subcooling must be non-negative")
        if self.includes_auxiliary_power:
            raise CompressorMapError("compressor map must not include system auxiliary power")
        if not self.points:
            raise CompressorMapError("compressor map requires at least one point")
        coordinates = set()
        for point in self.points:
            coordinate = (point.evaporating_temperature_c, point.condensing_temperature_c, point.speed_rev_per_s)
            if coordinate in coordinates:
                raise CompressorMapError(f"duplicate map coordinate: {coordinate}")
            coordinates.add(coordinate)
            numeric_values = (
                point.evaporating_temperature_c,
                point.condensing_temperature_c,
                point.speed_rev_per_s,
                point.mass_flow_kg_per_s,
                point.electrical_power_w,
            )
            if not all(isfinite(value) for value in numeric_values):
                raise CompressorMapError("all compressor map values must be finite")
            if point.speed_rev_per_s <= 0 or point.mass_flow_kg_per_s <= 0 or point.electrical_power_w <= 0:
                raise CompressorMapError("speed, mass flow, and electrical power must be positive")
            if point.cooling_capacity_w is not None and (not isfinite(point.cooling_capacity_w) or point.cooling_capacity_w <= 0):
                raise CompressorMapError("cooling capacity must be finite and positive when provided")
        if len({point.cooling_capacity_w is not None for point in self.points}) > 1:
            raise CompressorMapError("cooling capacity must be supplied at every point or omitted at every point")
        expected = set(product(self.evaporating_axis, self.condensing_axis, self.speed_axis))
        if coordinates != expected:
            missing = sorted(expected - coordinates)
            raise CompressorMapError(f"compressor map must be a complete rectilinear grid; missing={missing[:5]}")

    @property
    def evaporating_axis(self) -> tuple[float, ...]:
        return tuple(sorted({point.evaporating_temperature_c for point in self.points}))

    @property
    def condensing_axis(self) -> tuple[float, ...]:
        return tuple(sorted({point.condensing_temperature_c for point in self.points}))

    @property
    def speed_axis(self) -> tuple[float, ...]:
        return tuple(sorted({point.speed_rev_per_s for point in self.points}))

    def evaluate(
        self,
        evaporating_temperature_c: float,
        condensing_temperature_c: float,
        speed_rev_per_s: float,
        *,
        refrigerant: str,
        superheat_k: float,
        subcooling_k: float,
    ) -> CompressorMapResult:
        if refrigerant != self.refrigerant:
            raise CompressorMapError(f"map refrigerant {self.refrigerant!r} does not match {refrigerant!r}")
        if self.rating_superheat_k is not None:
            suction_matches = abs(superheat_k - self.rating_superheat_k) <= 1e-9
        else:
            assert self.rating_return_gas_temperature_c is not None
            suction_matches = abs(evaporating_temperature_c + superheat_k - self.rating_return_gas_temperature_c) <= 1e-9
        if not suction_matches or abs(subcooling_k - self.rating_subcooling_k) > 1e-9:
            raise CompressorMapError("map rating suction condition/subcooling mismatch; no correction method is configured")
        evap_bounds = _bracket(self.evaporating_axis, evaporating_temperature_c, "evaporating temperature")
        cond_bounds = _bracket(self.condensing_axis, condensing_temperature_c, "condensing temperature")
        speed_bounds = _bracket(self.speed_axis, speed_rev_per_s, "speed")
        values = {
            (point.evaporating_temperature_c, point.condensing_temperature_c, point.speed_rev_per_s): point
            for point in self.points
        }
        mass_flow = 0.0
        electrical_power = 0.0
        cooling_capacity = 0.0 if self.points[0].cooling_capacity_w is not None else None
        for evap_value, evap_weight in _weighted_coordinates(evap_bounds):
            for cond_value, cond_weight in _weighted_coordinates(cond_bounds):
                for speed_value, speed_weight in _weighted_coordinates(speed_bounds):
                    weight = evap_weight * cond_weight * speed_weight
                    point = values[(evap_value, cond_value, speed_value)]
                    mass_flow += weight * point.mass_flow_kg_per_s
                    electrical_power += weight * point.electrical_power_w
                    if cooling_capacity is not None:
                        assert point.cooling_capacity_w is not None
                        cooling_capacity += weight * point.cooling_capacity_w
        return CompressorMapResult(mass_flow_kg_per_s=mass_flow, electrical_power_w=electrical_power, cooling_capacity_w=cooling_capacity)


def load_compressor_map_json(path: str | Path) -> CompressorMap:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise CompressorMapError("compressor map JSON must contain an object")
    try:
        points_data = data["points"]
        if not isinstance(points_data, list):
            raise CompressorMapError("compressor map points must be an array")
        points = tuple(CompressorMapPoint(**point) for point in points_data)
        return CompressorMap(
            name=data["name"],
            refrigerant=data["refrigerant"],
            source=data["source"],
            source_status=data["source_status"],
            rating_superheat_k=data.get("rating_superheat_k"),
            rating_return_gas_temperature_c=data.get("rating_return_gas_temperature_c"),
            rating_subcooling_k=data["rating_subcooling_k"],
            includes_auxiliary_power=data.get("includes_auxiliary_power", False),
            points=points,
        )
    except KeyError as exc:
        raise CompressorMapError(f"missing compressor map field: {exc.args[0]}") from exc
    except TypeError as exc:
        raise CompressorMapError(f"invalid compressor map field: {exc}") from exc


def _bracket(axis: tuple[float, ...], value: float, label: str) -> tuple[float, float, float]:
    if value < axis[0] or value > axis[-1]:
        raise CompressorMapError(f"{label} {value} is outside map range [{axis[0]}, {axis[-1]}]")
    if len(axis) == 1:
        if abs(value - axis[0]) > 1e-9:
            raise CompressorMapError(f"{label} must equal fixed map value {axis[0]}")
        return axis[0], axis[0], 0.0
    for low, high in zip(axis, axis[1:]):
        if low <= value <= high:
            fraction = (value - low) / (high - low)
            return low, high, fraction
    raise CompressorMapError(f"could not bracket {label}")


def _weighted_coordinates(bounds: tuple[float, float, float]) -> tuple[tuple[float, float], ...]:
    low, high, fraction = bounds
    if low == high:
        return ((low, 1.0),)
    return ((low, 1.0 - fraction), (high, fraction))
