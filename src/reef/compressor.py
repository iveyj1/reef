from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .compressor_map import CompressorMap
from .config import CompressorConfig, SimulationConfig
from .properties import RefrigerantBackend, RefrigerantState


@dataclass(frozen=True)
class CompressorOperatingPoint:
    discharge: RefrigerantState
    mass_flow_kg_s: float
    shaft_power_w: float | None
    refrigerant_power_w: float
    electrical_power_w: float
    electrical_power_not_to_refrigerant_w: float
    reported_cooling_capacity_w: float | None


class CompressorModel(Protocol):
    name: str

    def evaluate(
        self,
        backend: RefrigerantBackend,
        suction: RefrigerantState,
        condensing_temperature_k: float,
    ) -> CompressorOperatingPoint:
        ...


@dataclass(frozen=True)
class EfficiencyCompressorModel:
    config: CompressorConfig
    name: str = "efficiency"

    def evaluate(
        self,
        backend: RefrigerantBackend,
        suction: RefrigerantState,
        condensing_temperature_k: float,
    ) -> CompressorOperatingPoint:
        config = self.config
        if config.isentropic_efficiency is None or config.volumetric_efficiency is None or config.motor_efficiency is None:
            raise ValueError("efficiency compressor parameters are incomplete")
        p_cond = backend.saturation_pressure(condensing_temperature_k)
        h2s = backend.enthalpy_ps(p_cond, suction.entropy_j_per_kg_k)
        h2 = suction.enthalpy_j_per_kg + (h2s - suction.enthalpy_j_per_kg) / config.isentropic_efficiency
        mass_flow = config.volumetric_efficiency * config.displacement_rate_m3_per_s * suction.density_kg_per_m3
        refrigerant_power = mass_flow * (h2 - suction.enthalpy_j_per_kg)
        electrical_power = refrigerant_power / config.motor_efficiency
        return CompressorOperatingPoint(
            discharge=backend.state_ph(p_cond, h2),
            mass_flow_kg_s=mass_flow,
            shaft_power_w=refrigerant_power,
            refrigerant_power_w=refrigerant_power,
            electrical_power_w=electrical_power,
            electrical_power_not_to_refrigerant_w=electrical_power - refrigerant_power,
            reported_cooling_capacity_w=None,
        )


@dataclass(frozen=True)
class MapCompressorModel:
    config: CompressorConfig
    compressor_map: CompressorMap
    refrigerant: str
    superheat_k: float
    subcooling_k: float
    power_to_refrigerant_fraction: float
    name: str = "map"

    def __post_init__(self) -> None:
        if not 0 < self.power_to_refrigerant_fraction <= 1:
            raise ValueError("map_power_to_refrigerant_fraction must be supplied in (0, 1] for map operation")

    def evaluate(
        self,
        backend: RefrigerantBackend,
        suction: RefrigerantState,
        condensing_temperature_k: float,
    ) -> CompressorOperatingPoint:
        evaporating_temperature_k = backend.saturation_temperature(suction.pressure_pa)
        evaporating_temperature_c = evaporating_temperature_k - 273.15
        actual_superheat_k = suction.temperature_k - evaporating_temperature_k
        result = self.compressor_map.evaluate(
            evaporating_temperature_c,
            condensing_temperature_k - 273.15,
            self.config.speed_rev_per_s,
            refrigerant=self.refrigerant,
            superheat_k=actual_superheat_k,
            subcooling_k=self.subcooling_k,
        )
        refrigerant_power = result.electrical_power_w * self.power_to_refrigerant_fraction
        h2 = suction.enthalpy_j_per_kg + refrigerant_power / result.mass_flow_kg_per_s
        return CompressorOperatingPoint(
            discharge=backend.state_ph(backend.saturation_pressure(condensing_temperature_k), h2),
            mass_flow_kg_s=result.mass_flow_kg_per_s,
            shaft_power_w=None,
            refrigerant_power_w=refrigerant_power,
            electrical_power_w=result.electrical_power_w,
            electrical_power_not_to_refrigerant_w=result.electrical_power_w - refrigerant_power,
            reported_cooling_capacity_w=result.cooling_capacity_w,
        )


def build_compressor_model(
    config: SimulationConfig,
    compressor_map: CompressorMap | None,
    map_power_to_refrigerant_fraction: float | None,
) -> CompressorModel:
    is_map_config = config.compressor.model == "map"
    if (compressor_map is not None) != is_map_config:
        raise ValueError("compressor configuration model='map' and compressor_map argument must be used together")
    if compressor_map is None:
        if map_power_to_refrigerant_fraction is not None:
            raise ValueError("map_power_to_refrigerant_fraction requires a compressor map")
        return EfficiencyCompressorModel(config.compressor)
    if map_power_to_refrigerant_fraction is None:
        raise ValueError("map_power_to_refrigerant_fraction must be supplied in (0, 1] for map operation")
    return MapCompressorModel(
        config=config.compressor,
        compressor_map=compressor_map,
        refrigerant=config.refrigerant,
        superheat_k=config.control.superheat_k,
        subcooling_k=config.control.subcooling_k,
        power_to_refrigerant_fraction=map_power_to_refrigerant_fraction,
    )
