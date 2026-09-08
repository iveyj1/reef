from __future__ import annotations

from dataclasses import asdict, dataclass
from math import exp
from typing import Any

from .air import (
    CP_DRY_AIR,
    CP_WATER_VAPOR,
    MoistAirState,
    cool_air_adp_bypass,
    heat_air_sensibly,
    humidity_ratio_from_dewpoint,
    moist_air_enthalpy_j_per_kg_da,
    state_from_dry_bulb_dewpoint,
)
from .config import SimulationConfig


@dataclass(frozen=True)
class EvaporatorAirOperatingPoint:
    inlet: MoistAirState
    outlet: MoistAirState
    total_cooling_w: float
    air_side_heat_removed_w: float
    sensible_cooling_w: float
    latent_cooling_w: float
    ua_capacity_limit_w: float
    ua_utilization: float | None
    coil_surface_state: str
    bypass_factor: float
    apparatus_dewpoint_c: float | None
    sensible_heat_ratio: float
    coil_process_model: str = "apparatus_dewpoint_bypass_factor"

    def to_dict(self) -> dict[str, Any]:
        return {
            "inlet": asdict(self.inlet),
            "outlet": asdict(self.outlet),
            "total_cooling_w": self.total_cooling_w,
            "air_side_heat_removed_w": self.air_side_heat_removed_w,
            "sensible_cooling_w": self.sensible_cooling_w,
            "latent_cooling_w": self.latent_cooling_w,
            "ua_capacity_limit_w": self.ua_capacity_limit_w,
            "ua_utilization": self.ua_utilization,
            "coil_process_model": self.coil_process_model,
            "coil_surface_state": self.coil_surface_state,
            "bypass_factor": self.bypass_factor,
            "apparatus_dewpoint_c": self.apparatus_dewpoint_c,
            "sensible_heat_ratio": self.sensible_heat_ratio,
        }


@dataclass(frozen=True)
class CondenserAirOperatingPoint:
    inlet: MoistAirState
    outlet: MoistAirState
    air_side_heat_gain_w: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "inlet": asdict(self.inlet),
            "outlet": asdict(self.outlet),
            "air_side_heat_gain_w": self.air_side_heat_gain_w,
        }


def evaluate_evaporator_air(
    config: SimulationConfig,
    cooling_capacity_w: float,
    refrigerant_saturation_temperature_k: float,
) -> EvaporatorAirOperatingPoint:
    inlet = state_from_dry_bulb_dewpoint(
        config.evaporator.air.inlet_dry_bulb_c,
        config.evaporator.air.inlet_dewpoint_c,
    )
    dry_air_mass_flow = inlet.density_kg_per_m3 * config.evaporator.air.airflow_m3_per_s / (
        1.0 + inlet.humidity_ratio
    )
    air_heat_capacity_rate = dry_air_mass_flow * (
        CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR
    )
    effectiveness = 1.0 - exp(-config.evaporator.ua_w_per_k / air_heat_capacity_rate)
    surface_c = refrigerant_saturation_temperature_k - 273.15
    surface_w = humidity_ratio_from_dewpoint(surface_c)
    surface_h = moist_air_enthalpy_j_per_kg_da(surface_c, surface_w)
    ua_capacity_limit = effectiveness * dry_air_mass_flow * max(
        0.0, inlet.enthalpy_j_per_kg_da - surface_h
    )
    outlet, process = cool_air_adp_bypass(
        inlet, cooling_capacity_w, dry_air_mass_flow, config.evaporator.ua_w_per_k
    )
    air_side_heat = dry_air_mass_flow * (
        inlet.enthalpy_j_per_kg_da - outlet.enthalpy_j_per_kg_da
    )
    sensible = air_side_heat * process["sensible_heat_ratio"]
    latent = max(0.0, air_side_heat - sensible)
    return EvaporatorAirOperatingPoint(
        inlet=inlet,
        outlet=outlet,
        total_cooling_w=cooling_capacity_w,
        air_side_heat_removed_w=air_side_heat,
        sensible_cooling_w=sensible,
        latent_cooling_w=latent,
        ua_capacity_limit_w=ua_capacity_limit,
        ua_utilization=cooling_capacity_w / ua_capacity_limit if ua_capacity_limit > 0 else None,
        coil_surface_state=process["coil_surface_state"],
        bypass_factor=process["bypass_factor"],
        apparatus_dewpoint_c=process["apparatus_dewpoint_c"],
        sensible_heat_ratio=process["sensible_heat_ratio"],
    )


def condenser_heat_transfer_capacity_w(
    config: SimulationConfig,
    condensing_temperature_k: float,
) -> float:
    inlet = state_from_dry_bulb_dewpoint(
        config.condenser.air.inlet_dry_bulb_c,
        config.condenser.air.inlet_dewpoint_c,
    )
    dry_air_mass_flow = inlet.density_kg_per_m3 * config.condenser.air.airflow_m3_per_s / (
        1.0 + inlet.humidity_ratio
    )
    air_heat_capacity_rate = dry_air_mass_flow * (
        CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR
    )
    effectiveness = 1.0 - exp(-config.condenser.ua_w_per_k / air_heat_capacity_rate)
    return max(
        0.0,
        effectiveness
        * air_heat_capacity_rate
        * (condensing_temperature_k - 273.15 - inlet.dry_bulb_c),
    )


def evaluate_condenser_air(
    config: SimulationConfig,
    heat_rejection_w: float,
) -> CondenserAirOperatingPoint:
    inlet = state_from_dry_bulb_dewpoint(
        config.condenser.air.inlet_dry_bulb_c,
        config.condenser.air.inlet_dewpoint_c,
    )
    dry_air_mass_flow = inlet.density_kg_per_m3 * config.condenser.air.airflow_m3_per_s / (
        1.0 + inlet.humidity_ratio
    )
    outlet = heat_air_sensibly(inlet, heat_rejection_w, dry_air_mass_flow)
    return CondenserAirOperatingPoint(
        inlet=inlet,
        outlet=outlet,
        air_side_heat_gain_w=heat_rejection_w,
    )
