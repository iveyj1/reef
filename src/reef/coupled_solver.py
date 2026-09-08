from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite
from typing import Any

from .compressor import build_compressor_model
from .compressor_map import CompressorMap
from .config import ControlConfig, SimulationConfig
from .expansion_device import IncompressibleOrificeExpansionDevice
from .properties import RefrigerantBackend
from .solver import (
    SimulationError,
    _cycle_at_condensing_temperature,
    _evaporator_air,
    _solve_condensing_temperature,
    solve_residential_ac,
)


@dataclass(frozen=True)
class CoupledSolverConfig:
    minimum_evaporating_temperature_c: float
    maximum_evaporating_temperature_c: float
    evaporator_energy_tolerance_w: float = 1e-6
    maximum_iterations: int = 80

    def validate(self) -> None:
        values = (
            self.minimum_evaporating_temperature_c,
            self.maximum_evaporating_temperature_c,
            self.evaporator_energy_tolerance_w,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("coupled solver temperature bounds and tolerance must be finite")
        if self.minimum_evaporating_temperature_c >= self.maximum_evaporating_temperature_c:
            raise ValueError("minimum evaporating temperature must be below maximum")
        if self.evaporator_energy_tolerance_w <= 0:
            raise ValueError("evaporator energy tolerance must be positive")
        if self.maximum_iterations <= 0:
            raise ValueError("maximum_iterations must be positive")


def solve_residential_ac_coupled(
    config: SimulationConfig,
    backend: RefrigerantBackend | None,
    expansion_device: IncompressibleOrificeExpansionDevice,
    solver_config: CoupledSolverConfig,
    *,
    compressor_map: CompressorMap | None = None,
    map_power_to_refrigerant_fraction: float | None = None,
) -> dict[str, Any]:
    """Solve the v0.2 regulating-TXV regime with algebraic valve-opening elimination."""
    config.validate()
    solver_config.validate()
    if backend is None:
        raise ValueError("a refrigerant property backend is required; use CoolPropBackend for engineering results")
    compressor_model = build_compressor_model(config, compressor_map, map_power_to_refrigerant_fraction)

    low_c = solver_config.minimum_evaporating_temperature_c
    high_c = solver_config.maximum_evaporating_temperature_c
    if compressor_map is not None:
        low_c = max(low_c, compressor_map.evaporating_axis[0])
        high_c = min(high_c, compressor_map.evaporating_axis[-1])
    if low_c >= high_c:
        raise SimulationError("evaporating-temperature bounds do not overlap the compressor map")
    if high_c >= config.evaporator.air.inlet_dry_bulb_c:
        raise ValueError("maximum evaporating temperature must be below evaporator inlet dry-bulb temperature")

    def operating_point(evaporating_temperature_c: float) -> dict[str, Any]:
        t_evap = evaporating_temperature_c + 273.15
        p_evap = backend.saturation_pressure(t_evap)
        suction = backend.state_pt(p_evap, t_evap + config.control.superheat_k)
        t_cond = _solve_condensing_temperature(
            config,
            backend,
            suction,
            t_evap,
            compressor_model,
            compressor_map,
        )
        cycle = _cycle_at_condensing_temperature(config, backend, suction, t_cond, compressor_model)
        expansion_outlet = backend.state_ph(p_evap, cycle["condenser_outlet"].enthalpy_j_per_kg)
        cooling_capacity = cycle["mass_flow_kg_s"] * (
            suction.enthalpy_j_per_kg - expansion_outlet.enthalpy_j_per_kg
        )
        evaporator_air = _evaporator_air(config, cooling_capacity, t_evap)
        return {
            "evaporating_temperature_c": evaporating_temperature_c,
            "evaporating_pressure_pa": p_evap,
            "condensing_temperature_k": t_cond,
            "suction": suction,
            "cycle": cycle,
            "expansion_outlet": expansion_outlet,
            "cooling_capacity_w": cooling_capacity,
            "evaporator_air": evaporator_air,
            "residual_w": cooling_capacity - evaporator_air["ua_capacity_limit_w"],
        }

    low_point = operating_point(low_c)
    high_point = operating_point(high_c)
    if low_point["residual_w"] * high_point["residual_w"] > 0:
        raise SimulationError(
            "could not bracket coupled evaporator balance: "
            f"residual_low={low_point['residual_w']:.3f} W, residual_high={high_point['residual_w']:.3f} W"
        )

    point = low_point
    iterations = 0
    for iterations in range(1, solver_config.maximum_iterations + 1):
        midpoint_c = 0.5 * (low_c + high_c)
        point = operating_point(midpoint_c)
        if abs(point["residual_w"]) <= solver_config.evaporator_energy_tolerance_w:
            break
        if low_point["residual_w"] * point["residual_w"] <= 0:
            high_c = midpoint_c
            high_point = point
        else:
            low_c = midpoint_c
            low_point = point
    else:
        raise SimulationError(
            "coupled evaporator solve did not converge: "
            f"residual={point['residual_w']:.6g} W after {solver_config.maximum_iterations} iterations"
        )

    cycle = point["cycle"]
    maximum_opening = expansion_device.config.maximum_opening_fraction
    if maximum_opening <= 0:
        raise SimulationError("expansion device has no positive available opening")
    maximum_flow_point = expansion_device.evaluate(
        backend,
        cycle["condenser_outlet"],
        point["evaporating_pressure_pa"],
        maximum_opening,
    )
    required_opening = maximum_opening * cycle["mass_flow_kg_s"] / maximum_flow_point.mass_flow_kg_s
    if not expansion_device.config.minimum_opening_fraction <= required_opening <= maximum_opening:
        raise SimulationError(
            "regulating TXV opening required for mass continuity is outside configured bounds: "
            f"required={required_opening:.6g}, bounds="
            f"[{expansion_device.config.minimum_opening_fraction:.6g}, {maximum_opening:.6g}]"
        )
    valve_point = expansion_device.evaluate(
        backend,
        cycle["condenser_outlet"],
        point["evaporating_pressure_pa"],
        required_opening,
    )

    solved_control = ControlConfig(
        evaporator_pressure_pa=None,
        evaporator_saturation_temperature_c=point["evaporating_temperature_c"],
        superheat_k=config.control.superheat_k,
        subcooling_k=config.control.subcooling_k,
    )
    solved_config = replace(config, control=solved_control)
    result = solve_residential_ac(
        solved_config,
        backend,
        compressor_map=compressor_map,
        map_power_to_refrigerant_fraction=map_power_to_refrigerant_fraction,
    )
    mass_residual = cycle["mass_flow_kg_s"] - valve_point.mass_flow_kg_s
    condenser_residual = result["diagnostics"]["condenser_energy_residual_w"]
    evaporator_residual = point["residual_w"]
    scales = {
        "mass_flow_kg_s": max(abs(cycle["mass_flow_kg_s"]), 1e-12),
        "evaporator_energy_w": max(abs(point["cooling_capacity_w"]), 1.0),
        "condenser_energy_w": max(abs(result["performance"]["condenser_heat_rejection_w"]), 1.0),
    }
    scaled_residuals = (
        mass_residual / scales["mass_flow_kg_s"],
        evaporator_residual / scales["evaporator_energy_w"],
        condenser_residual / scales["condenser_energy_w"],
    )
    result["status"].update({"cycle_model": "coupled_regulating_txv_v0_2", "txv_regime": "regulating"})
    result["performance"].update(
        {
            "expansion_device_mass_flow_kg_s": valve_point.mass_flow_kg_s,
            "expansion_device_opening_fraction": required_opening,
            "expansion_device_effective_area_m2": valve_point.effective_area_m2,
        }
    )
    result["diagnostics"].update(
        {
            "coupled_solver_iterations": iterations,
            "compressor_valve_mass_flow_residual_kg_s": mass_residual,
            "evaporator_component_energy_residual_w": evaporator_residual,
            "txv_superheat_target_error_k": 0.0,
            "coupled_residual_scales": scales,
            "coupled_scaled_residuals": list(scaled_residuals),
            "coupled_scaled_residual_max_abs": max(abs(value) for value in scaled_residuals),
            "expansion_device_flow_model": valve_point.flow_model,
        }
    )
    return result
