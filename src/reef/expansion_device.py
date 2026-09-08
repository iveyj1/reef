from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt

from .properties import RefrigerantBackend, RefrigerantState


@dataclass(frozen=True)
class ExpansionDeviceConfig:
    maximum_effective_area_m2: float
    minimum_opening_fraction: float = 0.0
    maximum_opening_fraction: float = 1.0

    def validate(self) -> None:
        if not isfinite(self.maximum_effective_area_m2) or self.maximum_effective_area_m2 <= 0:
            raise ValueError("maximum_effective_area_m2 must be finite and positive")
        bounds = (self.minimum_opening_fraction, self.maximum_opening_fraction)
        if not all(isfinite(value) for value in bounds):
            raise ValueError("expansion-device opening bounds must be finite")
        if not 0 <= self.minimum_opening_fraction <= self.maximum_opening_fraction <= 1:
            raise ValueError("expansion-device opening bounds must satisfy 0 <= minimum <= maximum <= 1")


@dataclass(frozen=True)
class ExpansionDeviceOperatingPoint:
    outlet: RefrigerantState
    mass_flow_kg_s: float
    pressure_drop_pa: float
    opening_fraction: float
    effective_area_m2: float
    flow_model: str = "incompressible_inlet_quadratic_orifice"


@dataclass(frozen=True)
class IncompressibleOrificeExpansionDevice:
    config: ExpansionDeviceConfig

    def __post_init__(self) -> None:
        self.config.validate()

    def evaluate(
        self,
        backend: RefrigerantBackend,
        upstream: RefrigerantState,
        downstream_pressure_pa: float,
        opening_fraction: float,
    ) -> ExpansionDeviceOperatingPoint:
        if not isfinite(downstream_pressure_pa) or downstream_pressure_pa <= 0:
            raise ValueError("expansion-device downstream pressure must be finite and positive")
        if not isfinite(opening_fraction):
            raise ValueError("expansion-device opening must be finite")
        if not self.config.minimum_opening_fraction <= opening_fraction <= self.config.maximum_opening_fraction:
            raise ValueError("expansion-device opening is outside configured bounds")
        if downstream_pressure_pa >= upstream.pressure_pa:
            raise ValueError("expansion device requires upstream pressure above downstream pressure")
        if upstream.phase != "liquid" and upstream.quality != 0.0:
            raise ValueError("incompressible expansion-device model requires a liquid inlet state")
        if not isfinite(upstream.density_kg_per_m3) or upstream.density_kg_per_m3 <= 0:
            raise ValueError("expansion-device inlet density must be finite and positive")

        pressure_drop = upstream.pressure_pa - downstream_pressure_pa
        effective_area = opening_fraction * self.config.maximum_effective_area_m2
        mass_flow = effective_area * sqrt(2.0 * upstream.density_kg_per_m3 * pressure_drop)
        if not isfinite(mass_flow):
            raise ValueError("expansion-device mass flow is non-finite")
        outlet = backend.state_ph(downstream_pressure_pa, upstream.enthalpy_j_per_kg)
        return ExpansionDeviceOperatingPoint(
            outlet=outlet,
            mass_flow_kg_s=mass_flow,
            pressure_drop_pa=pressure_drop,
            opening_fraction=opening_fraction,
            effective_area_m2=effective_area,
        )
