from __future__ import annotations

from dataclasses import dataclass
from math import exp, log
from typing import Any

CP_DRY_AIR = 1006.0
CP_WATER_VAPOR = 1860.0
H_FG_WATER_0C = 2_501_000.0
R_DRY_AIR = 287.05
ATM_PRESSURE_PA = 101_325.0


@dataclass(frozen=True)
class MoistAirState:
    dry_bulb_c: float
    dewpoint_c: float | None
    humidity_ratio: float
    enthalpy_j_per_kg_da: float
    density_kg_per_m3: float


def saturation_vapor_pressure_pa(temperature_c: float) -> float:
    return 611.2 * exp(17.67 * temperature_c / (temperature_c + 243.5))


def humidity_ratio_from_dewpoint(dewpoint_c: float, pressure_pa: float = ATM_PRESSURE_PA) -> float:
    p_ws = saturation_vapor_pressure_pa(dewpoint_c)
    return 0.621945 * p_ws / (pressure_pa - p_ws)


def dewpoint_from_humidity_ratio(humidity_ratio: float, pressure_pa: float = ATM_PRESSURE_PA) -> float:
    p_w = pressure_pa * humidity_ratio / (0.621945 + humidity_ratio)
    alpha = log(p_w / 611.2)
    return 243.5 * alpha / (17.67 - alpha)


def moist_air_enthalpy_j_per_kg_da(dry_bulb_c: float, humidity_ratio: float) -> float:
    return CP_DRY_AIR * dry_bulb_c + humidity_ratio * (H_FG_WATER_0C + CP_WATER_VAPOR * dry_bulb_c)


def moist_air_density_kg_per_m3(dry_bulb_c: float, humidity_ratio: float, pressure_pa: float = ATM_PRESSURE_PA) -> float:
    temperature_k = dry_bulb_c + 273.15
    return pressure_pa / (R_DRY_AIR * temperature_k * (1.0 + 1.6078 * humidity_ratio)) * (1.0 + humidity_ratio)


def state_from_dry_bulb_dewpoint(dry_bulb_c: float, dewpoint_c: float | None) -> MoistAirState:
    dewpoint = dewpoint_c
    w = 0.0 if dewpoint is None else humidity_ratio_from_dewpoint(dewpoint)
    return MoistAirState(
        dry_bulb_c=dry_bulb_c,
        dewpoint_c=dewpoint,
        humidity_ratio=w,
        enthalpy_j_per_kg_da=moist_air_enthalpy_j_per_kg_da(dry_bulb_c, w),
        density_kg_per_m3=moist_air_density_kg_per_m3(dry_bulb_c, w),
    )


def cool_air(inlet: MoistAirState, heat_removed_w: float, dry_air_mass_flow_kg_s: float) -> MoistAirState:
    """Cool moist air while preserving the specified total energy balance.

    Cooling is sensible until the inlet dewpoint. Beyond that point, the outlet
    is approximated as saturated. This is a steady wet-coil boundary model, not
    a condensate-film or bypass-factor model.
    """
    target_h = inlet.enthalpy_j_per_kg_da - heat_removed_w / dry_air_mass_flow_kg_s
    denominator = CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR
    dry_bulb_c = (target_h - inlet.humidity_ratio * H_FG_WATER_0C) / denominator
    if inlet.dewpoint_c is None:
        raise ValueError("cooling-air model requires an explicit inlet dewpoint")
    dewpoint_c = dewpoint_from_humidity_ratio(inlet.humidity_ratio)
    if dry_bulb_c >= dewpoint_c:
        humidity_ratio = inlet.humidity_ratio
    else:
        low, high = -60.0, dewpoint_c
        for _ in range(70):
            midpoint = 0.5 * (low + high)
            w_sat = humidity_ratio_from_dewpoint(midpoint)
            if moist_air_enthalpy_j_per_kg_da(midpoint, w_sat) < target_h:
                low = midpoint
            else:
                high = midpoint
        dry_bulb_c = 0.5 * (low + high)
        humidity_ratio = humidity_ratio_from_dewpoint(dry_bulb_c)
        dewpoint_c = dry_bulb_c
    return MoistAirState(
        dry_bulb_c=dry_bulb_c,
        dewpoint_c=dewpoint_c,
        humidity_ratio=humidity_ratio,
        enthalpy_j_per_kg_da=moist_air_enthalpy_j_per_kg_da(dry_bulb_c, humidity_ratio),
        density_kg_per_m3=moist_air_density_kg_per_m3(dry_bulb_c, humidity_ratio),
    )


def cool_air_adp_bypass(
    inlet: MoistAirState,
    heat_removed_w: float,
    dry_air_mass_flow_kg_s: float,
    ua_w_per_k: float,
) -> tuple[MoistAirState, dict[str, Any]]:
    """EnergyPlus-style apparatus-dewpoint/bypass-factor cooling process."""
    cp_moist = CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR
    bypass_factor = exp(-ua_w_per_k / (dry_air_mass_flow_kg_s * cp_moist))
    effectiveness = 1.0 - bypass_factor
    if inlet.dewpoint_c is None:
        raise ValueError("ADP/bypass cooling model requires an explicit inlet dewpoint")
    target_h = inlet.enthalpy_j_per_kg_da - heat_removed_w / dry_air_mass_flow_kg_s
    adp_h = inlet.enthalpy_j_per_kg_da - (inlet.enthalpy_j_per_kg_da - target_h) / effectiveness
    dewpoint_h = moist_air_enthalpy_j_per_kg_da(inlet.dewpoint_c, inlet.humidity_ratio)
    if adp_h >= dewpoint_h:
        outlet = cool_air(inlet, heat_removed_w, dry_air_mass_flow_kg_s)
        return outlet, {
            "coil_surface_state": "dry",
            "bypass_factor": bypass_factor,
            "apparatus_dewpoint_c": None,
            "sensible_heat_ratio": 1.0,
        }

    low, high = -60.0, inlet.dewpoint_c
    for _ in range(70):
        midpoint = 0.5 * (low + high)
        w_sat = humidity_ratio_from_dewpoint(midpoint)
        if moist_air_enthalpy_j_per_kg_da(midpoint, w_sat) < adp_h:
            low = midpoint
        else:
            high = midpoint
    adp_c = 0.5 * (low + high)
    adp_w = humidity_ratio_from_dewpoint(adp_c)
    outlet_w = adp_w + bypass_factor * (inlet.humidity_ratio - adp_w)
    outlet_h = adp_h + bypass_factor * (inlet.enthalpy_j_per_kg_da - adp_h)
    outlet_c = (outlet_h - outlet_w * H_FG_WATER_0C) / (CP_DRY_AIR + outlet_w * CP_WATER_VAPOR)
    outlet = MoistAirState(
        dry_bulb_c=outlet_c,
        dewpoint_c=dewpoint_from_humidity_ratio(outlet_w),
        humidity_ratio=outlet_w,
        enthalpy_j_per_kg_da=moist_air_enthalpy_j_per_kg_da(outlet_c, outlet_w),
        density_kg_per_m3=moist_air_density_kg_per_m3(outlet_c, outlet_w),
    )
    h_at_inlet_temperature_and_adp_w = moist_air_enthalpy_j_per_kg_da(inlet.dry_bulb_c, adp_w)
    sensible_heat_ratio = min(1.0, max(0.0, (h_at_inlet_temperature_and_adp_w - adp_h) / (inlet.enthalpy_j_per_kg_da - adp_h)))
    return outlet, {
        "coil_surface_state": "wet",
        "bypass_factor": bypass_factor,
        "apparatus_dewpoint_c": adp_c,
        "sensible_heat_ratio": sensible_heat_ratio,
    }


def heat_air_sensibly(inlet: MoistAirState, heat_added_w: float, dry_air_mass_flow_kg_s: float) -> MoistAirState:
    cp_moist = CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR
    dry_bulb_c = inlet.dry_bulb_c + heat_added_w / (dry_air_mass_flow_kg_s * cp_moist)
    return MoistAirState(
        dry_bulb_c=dry_bulb_c,
        dewpoint_c=inlet.dewpoint_c,
        humidity_ratio=inlet.humidity_ratio,
        enthalpy_j_per_kg_da=moist_air_enthalpy_j_per_kg_da(dry_bulb_c, inlet.humidity_ratio),
        density_kg_per_m3=moist_air_density_kg_per_m3(dry_bulb_c, inlet.humidity_ratio),
    )
