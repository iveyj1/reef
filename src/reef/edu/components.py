"""Zoned heat-exchanger, compressor, and metering-device models.

Each heat exchanger is a forward model: given refrigerant inlet state, flow,
and pressure it returns the outlet enthalpy and the fraction of coil area
occupied by each refrigerant zone. Air is assumed to cross every zone in
parallel at the coil inlet condition (zone air flow proportional to area).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, log, sqrt

from ..air import (
    CP_DRY_AIR,
    CP_WATER_VAPOR,
    MoistAirState,
    humidity_ratio_from_dewpoint,
    moist_air_enthalpy_j_per_kg_da,
    saturation_vapor_pressure_pa,
    state_from_dry_bulb_dewpoint,
)
from .props import Fluid, State


def crossflow_effectiveness(ntu: float, c_ratio: float) -> float:
    """Cross-flow, both fluids unmixed (standard approximation)."""
    if ntu <= 0:
        return 0.0
    if c_ratio < 1e-6:
        return 1.0 - exp(-ntu)
    return 1.0 - exp((ntu**0.22 / c_ratio) * (exp(-c_ratio * ntu**0.78) - 1.0))


def dewpoint_from_rh(dry_bulb_c: float, relative_humidity: float) -> float:
    vapor_pressure = relative_humidity * saturation_vapor_pressure_pa(dry_bulb_c)
    alpha = log(vapor_pressure / 611.2)
    return 243.5 * alpha / (17.67 - alpha)


def wet_bulb_c(state: MoistAirState) -> float:
    """Thermodynamic wet bulb from constant-enthalpy saturation (Lewis = 1)."""
    low, high = -40.0, state.dry_bulb_c
    for _ in range(50):
        mid = 0.5 * (low + high)
        if moist_air_enthalpy_j_per_kg_da(mid, humidity_ratio_from_dewpoint(mid)) < state.enthalpy_j_per_kg_da:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


@dataclass(frozen=True)
class AirStream:
    inlet: MoistAirState
    dry_air_mass_flow_kg_s: float

    @property
    def heat_capacity_rate_w_per_k(self) -> float:
        return self.dry_air_mass_flow_kg_s * (CP_DRY_AIR + self.inlet.humidity_ratio * CP_WATER_VAPOR)


def air_stream(dry_bulb_c: float, dewpoint_c: float | None, volume_flow_m3_s: float) -> AirStream:
    inlet = state_from_dry_bulb_dewpoint(dry_bulb_c, dewpoint_c)
    return AirStream(inlet, inlet.density_kg_per_m3 * volume_flow_m3_s / (1.0 + inlet.humidity_ratio))


# --------------------------------------------------------------------------- compressor


@dataclass(frozen=True)
class CompressorResult:
    mass_flow_kg_s: float
    discharge: State
    volumetric_efficiency: float
    electrical_power_w: float
    current_a: float


def compressor(
    fluid: Fluid,
    suction: State,
    discharge_pressure_pa: float,
    *,
    displacement_m3_per_s: float,
    clearance_fraction: float,
    polytropic_exponent: float,
    leak_factor: float,
    isentropic_efficiency: float,
    motor_efficiency: float,
    voltage_v: float,
    power_factor: float,
) -> CompressorResult:
    ratio = discharge_pressure_pa / suction.pressure_pa
    eta_v = leak_factor * (1.0 + clearance_fraction - clearance_fraction * ratio ** (1.0 / polytropic_exponent))
    eta_v = max(eta_v, 0.02)
    mass_flow = eta_v * displacement_m3_per_s * suction.density
    h_s = fluid.isentropic_enthalpy(discharge_pressure_pa, suction.entropy)
    h_out = suction.enthalpy + (h_s - suction.enthalpy) / isentropic_efficiency
    power = mass_flow * (h_out - suction.enthalpy) / motor_efficiency
    return CompressorResult(
        mass_flow_kg_s=mass_flow,
        discharge=fluid.ph(discharge_pressure_pa, h_out),
        volumetric_efficiency=eta_v,
        electrical_power_w=power,
        current_a=power / (voltage_v * power_factor),
    )


# --------------------------------------------------------------------------- condenser


@dataclass(frozen=True)
class CoilResult:
    outlet_enthalpy: float
    heat_w: float
    zones: dict[str, float]  # area fractions, sum to 1
    zone_qualities: dict[str, tuple[float, float]]  # inlet/outlet quality span of two-phase zone


def _single_phase_area(required_w: float, c_ref: float, c_air_total: float, ua_total: float, delta_t: float) -> tuple[float, float]:
    """Smallest area fraction transferring ``required_w``; returns (fraction, achieved_w)."""

    def duty(fraction: float) -> float:
        c_air = fraction * c_air_total
        c_min, c_max = min(c_ref, c_air), max(c_ref, c_air)
        if c_min <= 0:
            return 0.0
        return crossflow_effectiveness(ua_total * fraction / c_min, c_min / c_max) * c_min * delta_t

    full = duty(1.0)
    if full <= required_w:
        return 1.0, full
    low, high = 0.0, 1.0
    for _ in range(40):
        mid = 0.5 * (low + high)
        if duty(mid) < required_w:
            low = mid
        else:
            high = mid
    return high, required_w


def condenser(
    fluid: Fluid,
    pressure_pa: float,
    mass_flow_kg_s: float,
    inlet: State,
    air: AirStream,
    ua_w_per_k: float,
    vapor_factor: float,
    liquid_factor: float,
) -> CoilResult:
    sat = fluid.saturation(pressure_pa)
    c_air = air.heat_capacity_rate_w_per_k
    t_air = air.inlet.dry_bulb_c + 273.15
    zones = {"vapor": 0.0, "two_phase": 0.0, "liquid": 0.0}
    m = mass_flow_kg_s

    # Desuperheating zone
    h = inlet.enthalpy
    if h > sat.vapor_enthalpy:
        required = m * (h - sat.vapor_enthalpy)
        cp_v = required / m / max(inlet.temperature_k - sat.dew_temperature_k, 0.1)
        fraction, achieved = _single_phase_area(
            required, m * cp_v, c_air, ua_w_per_k * vapor_factor, inlet.temperature_k - t_air
        )
        zones["vapor"] = fraction
        h -= achieved / m
        if fraction >= 1.0:
            return CoilResult(h, m * (inlet.enthalpy - h), zones, {"two_phase": (1.0, 1.0)})

    # Condensing zone
    remaining = 1.0 - zones["vapor"]
    x_in = min(1.0, (h - sat.liquid_enthalpy) / sat.latent_heat)
    ntu = ua_w_per_k / c_air
    per_area = (1.0 - exp(-ntu)) * c_air * max(sat.mean_temperature_k - t_air, 0.0)
    required = m * (h - sat.liquid_enthalpy)
    if per_area * remaining <= required:
        zones["two_phase"] = remaining
        h -= per_area * remaining / m
        x_out = (h - sat.liquid_enthalpy) / sat.latent_heat
        return CoilResult(h, m * (inlet.enthalpy - h), zones, {"two_phase": (x_in, x_out)})
    zones["two_phase"] = required / per_area
    h = sat.liquid_enthalpy

    # Subcooling zone gets the rest of the coil
    fraction = 1.0 - zones["vapor"] - zones["two_phase"]
    zones["liquid"] = fraction
    delta_t = sat.bubble_temperature_k - t_air
    if delta_t > 0.01:
        # Effective cp from the enthalpy span to air temperature bounds the outlet.
        h_floor = fluid.pt(pressure_pa, t_air).enthalpy
        c_air_zone = fraction * c_air
        c_ref = m * (h - h_floor) / delta_t
        c_min, c_max = min(c_ref, c_air_zone), max(c_ref, c_air_zone)
        if c_min > 0:
            eff = crossflow_effectiveness(ua_w_per_k * liquid_factor * fraction / c_min, c_min / c_max)
            h -= eff * c_min * delta_t / m
    return CoilResult(h, m * (inlet.enthalpy - h), zones, {"two_phase": (x_in, 0.0)})


# --------------------------------------------------------------------------- evaporator


def _saturated_air_enthalpy(temperature_c: float) -> float:
    return moist_air_enthalpy_j_per_kg_da(temperature_c, humidity_ratio_from_dewpoint(temperature_c))



def evaporator(
    fluid: Fluid,
    pressure_pa: float,
    mass_flow_kg_s: float,
    inlet_enthalpy: float,
    air: AirStream,
    ua_w_per_k: float,
    vapor_factor: float,
    air_side_resistance_fraction: float = 0.5,
) -> CoilResult:
    sat = fluid.saturation(pressure_pa)
    m = mass_flow_kg_s
    c_air = air.heat_capacity_rate_w_per_k
    t_ref_c = sat.mean_temperature_k - 273.15
    x_in = max(0.0, (inlet_enthalpy - sat.liquid_enthalpy) / sat.latent_heat)
    zones = {"vapor": 0.0, "two_phase": 0.0, "liquid": 0.0}

    # Boiling zone: driving potential is the larger of sensible and
    # moist-air enthalpy difference to saturated air at refrigerant temperature.
    surface_h = _saturated_air_enthalpy(t_ref_c)
    dry_per_area = (1.0 - exp(-ua_w_per_k / c_air)) * c_air * max(air.inlet.dry_bulb_c - t_ref_c, 0.0)
    # Wet coil (enthalpy method): refrigerant-side resistance is scaled by
    # c_sat/cp_air when the driving potential is moist-air enthalpy.
    c_sat = _saturated_air_enthalpy(t_ref_c + 0.5) - _saturated_air_enthalpy(t_ref_c - 0.5)
    resistance_scale = air_side_resistance_fraction + (1.0 - air_side_resistance_fraction) * c_sat / CP_DRY_AIR
    wet_ntu = ua_w_per_k / resistance_scale / c_air
    wet_per_area = (1.0 - exp(-wet_ntu)) * air.dry_air_mass_flow_kg_s * max(
        air.inlet.enthalpy_j_per_kg_da - surface_h, 0.0
    )
    per_area = max(dry_per_area, wet_per_area)
    h = max(inlet_enthalpy, sat.liquid_enthalpy)
    required = m * (sat.vapor_enthalpy - h)
    if per_area <= required:
        zones["two_phase"] = 1.0
        h_out = h + per_area / m
        x_out = (h_out - sat.liquid_enthalpy) / sat.latent_heat
        return CoilResult(h_out, m * (h_out - inlet_enthalpy), zones, {"two_phase": (x_in, x_out)})
    zones["two_phase"] = required / per_area
    fraction = 1.0 - zones["two_phase"]
    zones["vapor"] = fraction
    h_out = sat.vapor_enthalpy
    t_air = air.inlet.dry_bulb_c + 273.15
    delta_t = t_air - sat.dew_temperature_k
    if delta_t > 0.01:
        c_air_zone = fraction * c_air
        c_ref = m * (fluid.pt(pressure_pa, t_air).enthalpy - h_out) / delta_t
        c_min, c_max = min(c_ref, c_air_zone), max(c_ref, c_air_zone)
        if c_min > 0:
            eff = crossflow_effectiveness(ua_w_per_k * vapor_factor * fraction / c_min, c_min / c_max)
            h_out += eff * c_min * delta_t / m
    return CoilResult(h_out, m * (h_out - inlet_enthalpy), zones, {"two_phase": (x_in, 1.0)})


# --------------------------------------------------------------------------- metering


def orifice_flow(area_m2: float, inlet: State, downstream_pressure_pa: float) -> float:
    """Single-phase orifice equation with homogeneous inlet density.

    Flash gas at the inlet lowers density and hence flow. Choking is ignored.
    """
    delta_p = inlet.pressure_pa - downstream_pressure_pa
    if delta_p <= 0:
        return 0.0
    return area_m2 * sqrt(2.0 * inlet.density * delta_p)


def txv_opening(sensed_superheat_k: float, setpoint_k: float, band_k: float, design_opening: float, maximum: float) -> float:
    """Proportional valve: ``design_opening`` at setpoint, full stroke over ``band_k``."""
    return min(max(design_opening + (sensed_superheat_k - setpoint_k) / band_k, 0.0), maximum)
