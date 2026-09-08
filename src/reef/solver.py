from __future__ import annotations

from dataclasses import asdict
from math import exp, isfinite
from typing import Any

from .air import (
    CP_DRY_AIR,
    CP_WATER_VAPOR,
    cool_air_adp_bypass,
    heat_air_sensibly,
    humidity_ratio_from_dewpoint,
    moist_air_enthalpy_j_per_kg_da,
    state_from_dry_bulb_dewpoint,
)
from .compressor_map import CompressorMap
from .config import SimulationConfig
from .properties import RefrigerantBackend, RefrigerantState


class SimulationError(RuntimeError):
    pass


def solve_residential_ac(
    config: SimulationConfig,
    backend: RefrigerantBackend | None = None,
    *,
    compressor_map: CompressorMap | None = None,
    map_power_to_refrigerant_fraction: float | None = None,
) -> dict[str, Any]:
    config.validate()
    if backend is None:
        raise ValueError("a refrigerant property backend is required; use CoolPropBackend for engineering results")
    if (compressor_map is not None) != (config.compressor.model == "map"):
        raise ValueError("compressor configuration model='map' and compressor_map argument must be used together")
    if compressor_map is not None and (map_power_to_refrigerant_fraction is None or not 0 < map_power_to_refrigerant_fraction <= 1):
        raise ValueError("map_power_to_refrigerant_fraction must be supplied in (0, 1] for map operation")
    if compressor_map is None and map_power_to_refrigerant_fraction is not None:
        raise ValueError("map_power_to_refrigerant_fraction requires a compressor map")

    p_evap = _evaporator_pressure(config, backend)
    t_evap = backend.saturation_temperature(p_evap)
    suction = backend.state_pt(p_evap, t_evap + config.control.superheat_k)

    t_cond = _solve_condensing_temperature(
        config, backend, suction, t_evap, compressor_map, map_power_to_refrigerant_fraction
    )
    p_cond = backend.saturation_pressure(t_cond)
    if p_cond <= p_evap:
        raise SimulationError("condenser pressure is not above evaporator pressure")

    cycle = _cycle_at_condensing_temperature(
        config, backend, suction, t_cond, compressor_map, map_power_to_refrigerant_fraction
    )
    discharge = cycle["discharge"]
    condenser_outlet = cycle["condenser_outlet"]
    expansion_outlet = backend.state_ph(p_evap, condenser_outlet.enthalpy_j_per_kg)
    m_dot = cycle["mass_flow_kg_s"]
    compressor_refrigerant_power = cycle["compressor_refrigerant_power_w"]
    compressor_electrical_power = cycle["compressor_electrical_power_w"]
    auxiliary_power = config.auxiliary_power.total_w
    whole_unit_electrical_power = compressor_electrical_power + auxiliary_power if auxiliary_power is not None else None
    cooling_capacity = m_dot * (suction.enthalpy_j_per_kg - expansion_outlet.enthalpy_j_per_kg)
    heat_rejection = m_dot * (discharge.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg)

    evap_air = _evaporator_air(config, cooling_capacity, t_evap)
    if cooling_capacity > evap_air["ua_capacity_limit_w"] * (1.0 + 1e-6):
        raise SimulationError(
            "refrigerant cooling demand exceeds evaporator UA/air-side capacity: "
            f"demand={cooling_capacity:.3f} W, limit={evap_air['ua_capacity_limit_w']:.3f} W"
        )
    cond_air = _condenser_air(config, heat_rejection)
    inventory = _inventory(config, backend, suction, discharge, condenser_outlet, expansion_outlet)

    state_points = {
        "compressor_inlet": _state_dict(suction),
        "compressor_outlet": _state_dict(discharge),
        "condenser_outlet": _state_dict(condenser_outlet),
        "expansion_valve_outlet": _state_dict(expansion_outlet),
        "evaporator_outlet": _state_dict(suction),
    }

    return {
        "status": {
            "converged": True,
            "backend": backend.name,
            "compressor_model": "map" if compressor_map is not None else "efficiency",
        },
        "performance": {
            "mass_flow_kg_s": m_dot,
            "cooling_capacity_w": cooling_capacity,
            "condenser_heat_rejection_w": heat_rejection,
            "compressor_shaft_power_w": cycle["compressor_shaft_power_w"],
            "compressor_refrigerant_power_w": compressor_refrigerant_power,
            "compressor_electrical_power_w": compressor_electrical_power,
            "compressor_electrical_power_not_to_refrigerant_w": cycle["compressor_electrical_power_not_to_refrigerant_w"],
            "compressor_cop_cooling": cooling_capacity / compressor_electrical_power,
            "auxiliary_power_w": auxiliary_power,
            "whole_unit_electrical_power_w": whole_unit_electrical_power,
            "whole_unit_eer_w_per_w": cooling_capacity / whole_unit_electrical_power if whole_unit_electrical_power else None,
            "whole_unit_power_complete": config.auxiliary_power.complete,
            "evaporating_temperature_c": t_evap - 273.15,
            "condensing_temperature_c": t_cond - 273.15,
            "evaporator_pressure_pa": p_evap,
            "condenser_pressure_pa": p_cond,
            "superheat_k": config.control.superheat_k,
            "subcooling_k": config.control.subcooling_k,
        },
        "state_points": state_points,
        "air": {"evaporator": evap_air, "condenser": cond_air},
        "inventory": inventory,
        "diagram_points": {
            "ph": [{"label": name, "p_pa": state["pressure_pa"], "h_j_per_kg": state["enthalpy_j_per_kg"]} for name, state in state_points.items()],
            "ts": [{"label": name, "t_k": state["temperature_k"], "s_j_per_kg_k": state["entropy_j_per_kg_k"]} for name, state in state_points.items()],
        },
        "diagnostics": {
            "condenser_energy_residual_w": cycle["condenser_energy_residual_w"],
            "evaporator_energy_residual_w": evap_air["air_side_heat_removed_w"] - cooling_capacity,
            "cycle_energy_residual_w": heat_rejection - cooling_capacity - compressor_refrigerant_power,
            "compressor_energy_residual_w": compressor_refrigerant_power - m_dot * (discharge.enthalpy_j_per_kg - suction.enthalpy_j_per_kg),
            "expansion_isenthalpic_residual_j_per_kg": expansion_outlet.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg,
            "evaporator_ua_margin_w": evap_air["ua_capacity_limit_w"] - cooling_capacity,
            "inventory_model": "approximate v0.1 duty-weighted regions with homogeneous-equilibrium two-phase density",
            "map_reported_cooling_capacity_w": cycle["map_reported_cooling_capacity_w"],
            "map_cycle_capacity_difference_w": (
                cooling_capacity - cycle["map_reported_cooling_capacity_w"]
                if cycle["map_reported_cooling_capacity_w"] is not None
                else None
            ),
        },
    }


def _evaporator_pressure(config: SimulationConfig, backend: RefrigerantBackend) -> float:
    if config.control.evaporator_pressure_pa is not None:
        return config.control.evaporator_pressure_pa
    assert config.control.evaporator_saturation_temperature_c is not None
    return backend.saturation_pressure(config.control.evaporator_saturation_temperature_c + 273.15)


def _cycle_at_condensing_temperature(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    suction: RefrigerantState,
    t_cond: float,
    compressor_map: CompressorMap | None,
    map_power_to_refrigerant_fraction: float | None,
) -> dict[str, Any]:
    p_cond = backend.saturation_pressure(t_cond)
    condenser_outlet_temperature = t_cond - config.control.subcooling_k
    condenser_outlet = (
        backend.state_pq(p_cond, 0.0)
        if config.control.subcooling_k == 0
        else backend.state_pt(p_cond, condenser_outlet_temperature)
    )
    if compressor_map is None:
        assert config.compressor.isentropic_efficiency is not None
        assert config.compressor.volumetric_efficiency is not None
        assert config.compressor.motor_efficiency is not None
        h2s = backend.enthalpy_ps(p_cond, suction.entropy_j_per_kg_k)
        h2 = suction.enthalpy_j_per_kg + (h2s - suction.enthalpy_j_per_kg) / config.compressor.isentropic_efficiency
        m_dot = config.compressor.volumetric_efficiency * config.compressor.displacement_rate_m3_per_s * suction.density_kg_per_m3
        compressor_refrigerant_power = m_dot * (h2 - suction.enthalpy_j_per_kg)
        compressor_shaft_power: float | None = compressor_refrigerant_power
        compressor_electrical_power = compressor_shaft_power / config.compressor.motor_efficiency
        compressor_power_not_to_refrigerant = compressor_electrical_power - compressor_refrigerant_power
        map_reported_capacity: float | None = None
    else:
        assert map_power_to_refrigerant_fraction is not None
        map_result = compressor_map.evaluate(
            backend.saturation_temperature(suction.pressure_pa) - 273.15,
            t_cond - 273.15,
            config.compressor.speed_rev_per_s,
            refrigerant=config.refrigerant,
            superheat_k=config.control.superheat_k,
            subcooling_k=config.control.subcooling_k,
        )
        m_dot = map_result.mass_flow_kg_per_s
        compressor_electrical_power = map_result.electrical_power_w
        compressor_refrigerant_power = compressor_electrical_power * map_power_to_refrigerant_fraction
        compressor_power_not_to_refrigerant = compressor_electrical_power - compressor_refrigerant_power
        compressor_shaft_power = None
        map_reported_capacity = map_result.cooling_capacity_w
        h2 = suction.enthalpy_j_per_kg + compressor_refrigerant_power / m_dot
    discharge = backend.state_ph(p_cond, h2)
    refrigerant_heat_rejection = m_dot * (discharge.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg)
    condenser_capacity = _condenser_ua_capacity(config, t_cond)
    return {
        "discharge": discharge,
        "condenser_outlet": condenser_outlet,
        "mass_flow_kg_s": m_dot,
        "compressor_shaft_power_w": compressor_shaft_power,
        "compressor_refrigerant_power_w": compressor_refrigerant_power,
        "compressor_electrical_power_w": compressor_electrical_power,
        "compressor_electrical_power_not_to_refrigerant_w": compressor_power_not_to_refrigerant,
        "map_reported_cooling_capacity_w": map_reported_capacity,
        "refrigerant_heat_rejection_w": refrigerant_heat_rejection,
        "condenser_capacity_w": condenser_capacity,
        "condenser_energy_residual_w": refrigerant_heat_rejection - condenser_capacity,
    }


def _condenser_ua_capacity(config: SimulationConfig, t_cond: float) -> float:
    inlet = state_from_dry_bulb_dewpoint(
        config.condenser.air.inlet_dry_bulb_c,
        config.condenser.air.inlet_dewpoint_c,
    )
    dry_air_m_dot = inlet.density_kg_per_m3 * config.condenser.air.airflow_m3_per_s / (1.0 + inlet.humidity_ratio)
    c_air = dry_air_m_dot * (CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR)
    effectiveness = 1.0 - exp(-config.condenser.ua_w_per_k / c_air)
    return max(0.0, effectiveness * c_air * (t_cond - 273.15 - inlet.dry_bulb_c))


def _solve_condensing_temperature(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    suction: RefrigerantState,
    t_evap: float,
    compressor_map: CompressorMap | None,
    map_power_to_refrigerant_fraction: float | None,
) -> float:
    low = max(t_evap + 5.0, config.condenser.air.inlet_dry_bulb_c + 273.15 + 0.001)
    maximum = backend.maximum_saturation_temperature()
    if compressor_map is not None:
        low = max(low, compressor_map.condensing_axis[0] + 273.15)
        maximum = min(maximum, compressor_map.condensing_axis[-1] + 273.15)
    if low >= maximum:
        raise SimulationError("minimum condensing temperature is at or above the refrigerant critical temperature")
    high = min(low + 70.0, maximum)

    def residual(t_cond: float) -> float:
        return _cycle_at_condensing_temperature(
            config, backend, suction, t_cond, compressor_map, map_power_to_refrigerant_fraction
        )["condenser_energy_residual_w"]

    f_low = residual(low)
    f_high = residual(high)
    expand_count = 0
    while f_low * f_high > 0 and expand_count < 8 and high < maximum:
        high = min(high + 20.0, maximum)
        f_high = residual(high)
        expand_count += 1
    if f_low * f_high > 0:
        raise SimulationError(f"could not bracket condenser balance: residual_low={f_low:.3f}, residual_high={f_high:.3f}")

    for _ in range(80):
        mid = 0.5 * (low + high)
        f_mid = residual(mid)
        if abs(f_mid) < 1e-3:
            return mid
        if f_low * f_mid <= 0:
            high = mid
            f_high = f_mid
        else:
            low = mid
            f_low = f_mid
    result = 0.5 * (low + high)
    if not isfinite(result):
        raise SimulationError("condenser solve produced non-finite result")
    return result


def _evaporator_air(config: SimulationConfig, cooling_capacity_w: float, refrigerant_saturation_temperature_k: float) -> dict[str, Any]:
    inlet = state_from_dry_bulb_dewpoint(
        config.evaporator.air.inlet_dry_bulb_c,
        config.evaporator.air.inlet_dewpoint_c,
    )
    dry_air_m_dot = inlet.density_kg_per_m3 * config.evaporator.air.airflow_m3_per_s / (1.0 + inlet.humidity_ratio)
    c_air = dry_air_m_dot * (CP_DRY_AIR + inlet.humidity_ratio * CP_WATER_VAPOR)
    effectiveness = 1.0 - exp(-config.evaporator.ua_w_per_k / c_air)
    surface_c = refrigerant_saturation_temperature_k - 273.15
    surface_w = humidity_ratio_from_dewpoint(surface_c)
    surface_h = moist_air_enthalpy_j_per_kg_da(surface_c, surface_w)
    ua_capacity_limit = effectiveness * dry_air_m_dot * max(0.0, inlet.enthalpy_j_per_kg_da - surface_h)
    outlet, coil_process = cool_air_adp_bypass(
        inlet, cooling_capacity_w, dry_air_m_dot, config.evaporator.ua_w_per_k
    )
    air_side_heat = dry_air_m_dot * (inlet.enthalpy_j_per_kg_da - outlet.enthalpy_j_per_kg_da)
    sensible = air_side_heat * coil_process["sensible_heat_ratio"]
    latent = max(0.0, air_side_heat - sensible)
    return {
        "inlet": asdict(inlet),
        "outlet": asdict(outlet),
        "total_cooling_w": cooling_capacity_w,
        "air_side_heat_removed_w": air_side_heat,
        "sensible_cooling_w": sensible,
        "latent_cooling_w": latent,
        "ua_capacity_limit_w": ua_capacity_limit,
        "ua_utilization": cooling_capacity_w / ua_capacity_limit if ua_capacity_limit > 0 else None,
        "coil_process_model": "apparatus_dewpoint_bypass_factor",
        **coil_process,
    }


def _condenser_air(config: SimulationConfig, heat_rejection_w: float) -> dict[str, Any]:
    inlet = state_from_dry_bulb_dewpoint(
        config.condenser.air.inlet_dry_bulb_c,
        config.condenser.air.inlet_dewpoint_c,
    )
    dry_air_m_dot = inlet.density_kg_per_m3 * config.condenser.air.airflow_m3_per_s / (1.0 + inlet.humidity_ratio)
    outlet = heat_air_sensibly(inlet, heat_rejection_w, dry_air_m_dot)
    return {"inlet": asdict(inlet), "outlet": asdict(outlet), "air_side_heat_gain_w": heat_rejection_w}


def _inventory(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    suction: RefrigerantState,
    discharge: RefrigerantState,
    condenser_outlet: RefrigerantState,
    expansion_outlet: RefrigerantState,
) -> dict[str, Any]:
    evap_sat_vapor = backend.state_pq(suction.pressure_pa, 1.0)
    evaporator_duties = {
        "two_phase": max(0.0, evap_sat_vapor.enthalpy_j_per_kg - expansion_outlet.enthalpy_j_per_kg),
        "superheat": max(0.0, suction.enthalpy_j_per_kg - evap_sat_vapor.enthalpy_j_per_kg),
    }
    evaporator_regions = _duty_weighted_regions(
        backend,
        suction.pressure_pa,
        config.evaporator.internal_volume_m3,
        evaporator_duties,
        {
            "two_phase": (expansion_outlet.enthalpy_j_per_kg, evap_sat_vapor.enthalpy_j_per_kg),
            "superheat": (evap_sat_vapor.enthalpy_j_per_kg, suction.enthalpy_j_per_kg),
        },
    )

    cond_sat_vapor = backend.state_pq(discharge.pressure_pa, 1.0)
    cond_sat_liquid = backend.state_pq(discharge.pressure_pa, 0.0)
    condenser_duties = {
        "desuperheat": max(0.0, discharge.enthalpy_j_per_kg - cond_sat_vapor.enthalpy_j_per_kg),
        "two_phase": max(0.0, cond_sat_vapor.enthalpy_j_per_kg - cond_sat_liquid.enthalpy_j_per_kg),
        "subcool": max(0.0, cond_sat_liquid.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg),
    }
    condenser_regions = _duty_weighted_regions(
        backend,
        discharge.pressure_pa,
        config.condenser.internal_volume_m3,
        condenser_duties,
        {
            "desuperheat": (cond_sat_vapor.enthalpy_j_per_kg, discharge.enthalpy_j_per_kg),
            "two_phase": (cond_sat_liquid.enthalpy_j_per_kg, cond_sat_vapor.enthalpy_j_per_kg),
            "subcool": (condenser_outlet.enthalpy_j_per_kg, cond_sat_liquid.enthalpy_j_per_kg),
        },
    )

    evap_liquid, evap_vapor = _sum_phase_inventory(evaporator_regions)
    condenser_liquid, condenser_vapor = _sum_phase_inventory(condenser_regions)
    subtotal = evap_liquid + evap_vapor + condenser_liquid + condenser_vapor
    surplus = config.charge_kg - subtotal
    receiver_capacity = config.receiver.volume_m3 * condenser_outlet.density_kg_per_m3
    receiver_liquid = min(max(0.0, surplus), receiver_capacity)
    total_modeled = subtotal + receiver_liquid
    minimum_vapor_density = min(evap_sat_vapor.density_kg_per_m3, cond_sat_vapor.density_kg_per_m3, suction.density_kg_per_m3, discharge.density_kg_per_m3)
    maximum_liquid_density = max(
        backend.state_pq(suction.pressure_pa, 0.0).density_kg_per_m3,
        cond_sat_liquid.density_kg_per_m3,
        condenser_outlet.density_kg_per_m3,
    )
    assessment = _charge_assessment(
        config,
        heat_exchanger_inventory_kg=subtotal,
        receiver_capacity_kg=receiver_capacity,
        minimum_vapor_density_kg_per_m3=minimum_vapor_density,
        maximum_liquid_density_kg_per_m3=maximum_liquid_density,
    )
    return {
        "approximate": True,
        "model": "duty_weighted_regions_homogeneous_equilibrium",
        "evaporator_liquid_kg": evap_liquid,
        "evaporator_vapor_kg": evap_vapor,
        "condenser_liquid_kg": condenser_liquid,
        "condenser_vapor_kg": condenser_vapor,
        "receiver_liquid_kg": receiver_liquid,
        "receiver_capacity_kg": receiver_capacity,
        "total_estimated_modeled_inventory_kg": total_modeled,
        "configured_charge_kg": config.charge_kg,
        "nominal_unallocated_charge_after_receiver_kg": config.charge_kg - total_modeled,
        "charge_assessment": assessment,
        "regions": {"evaporator": evaporator_regions, "condenser": condenser_regions},
    }


def _charge_assessment(
    config: SimulationConfig,
    *,
    heat_exchanger_inventory_kg: float,
    receiver_capacity_kg: float,
    minimum_vapor_density_kg_per_m3: float,
    maximum_liquid_density_kg_per_m3: float,
) -> dict[str, Any]:
    uncertainty = config.inventory_uncertainty
    reasons = []
    if uncertainty.modeled_relative_uncertainty is None:
        reasons.append("modeled_relative_uncertainty is unknown")
    if uncertainty.unmodeled_refrigerant_volume_m3 is None:
        reasons.append("unmodeled_refrigerant_volume_m3 is unknown")
    if reasons:
        return {
            "classification": "indeterminate",
            "diagnoses_actual_undercharge_or_overcharge": False,
            "reasons": reasons,
            "compatible_charge_minimum_kg": None,
            "compatible_charge_maximum_kg": None,
        }

    assert uncertainty.modeled_relative_uncertainty is not None
    assert uncertainty.unmodeled_refrigerant_volume_m3 is not None
    relative = uncertainty.modeled_relative_uncertainty
    unmodeled_volume = uncertainty.unmodeled_refrigerant_volume_m3
    minimum = max(0.0, heat_exchanger_inventory_kg * (1.0 - relative)) + unmodeled_volume * minimum_vapor_density_kg_per_m3
    maximum = heat_exchanger_inventory_kg * (1.0 + relative) + unmodeled_volume * maximum_liquid_density_kg_per_m3 + receiver_capacity_kg
    if config.charge_kg < minimum:
        classification = "below_estimated_compatible_range"
    elif config.charge_kg > maximum:
        classification = "above_estimated_compatible_range"
    else:
        classification = "within_uncertain_compatible_range"
    return {
        "classification": classification,
        "diagnoses_actual_undercharge_or_overcharge": False,
        "reasons": ["bounds depend on user-supplied uncertainty and omitted-volume estimate"],
        "compatible_charge_minimum_kg": minimum,
        "compatible_charge_maximum_kg": maximum,
        "modeled_relative_uncertainty": relative,
        "unmodeled_refrigerant_volume_m3": unmodeled_volume,
        "unmodeled_density_bounds_kg_per_m3": [minimum_vapor_density_kg_per_m3, maximum_liquid_density_kg_per_m3],
    }


def _duty_weighted_regions(
    backend: RefrigerantBackend,
    pressure_pa: float,
    total_volume_m3: float,
    duties: dict[str, float],
    enthalpy_bounds: dict[str, tuple[float, float]],
) -> dict[str, dict[str, float | None]]:
    total_duty = sum(duties.values())
    if total_duty <= 0:
        raise SimulationError("component enthalpy duty must be positive for inventory estimation")
    regions: dict[str, dict[str, float | None]] = {}
    for name, duty in duties.items():
        volume_fraction = duty / total_duty
        h_low, h_high = enthalpy_bounds[name]
        midpoint = backend.state_ph(pressure_pa, 0.5 * (h_low + h_high))
        mass = total_volume_m3 * volume_fraction * midpoint.density_kg_per_m3
        quality = midpoint.quality
        vapor_fraction = quality if quality is not None else (1.0 if midpoint.phase == "vapor" else 0.0)
        regions[name] = {
            "volume_fraction": volume_fraction,
            "density_kg_per_m3": midpoint.density_kg_per_m3,
            "quality": quality,
            "liquid_kg": mass * (1.0 - vapor_fraction),
            "vapor_kg": mass * vapor_fraction,
        }
    return regions


def _sum_phase_inventory(regions: dict[str, dict[str, float | None]]) -> tuple[float, float]:
    liquid = sum(float(region["liquid_kg"] or 0.0) for region in regions.values())
    vapor = sum(float(region["vapor_kg"] or 0.0) for region in regions.values())
    return liquid, vapor


def _state_dict(state: RefrigerantState) -> dict[str, Any]:
    return {
        "pressure_pa": state.pressure_pa,
        "temperature_k": state.temperature_k,
        "temperature_c": state.temperature_k - 273.15,
        "enthalpy_j_per_kg": state.enthalpy_j_per_kg,
        "entropy_j_per_kg_k": state.entropy_j_per_kg_k,
        "density_kg_per_m3": state.density_kg_per_m3,
        "quality": state.quality,
        "phase": state.phase,
    }
