from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite
from typing import Any

from .compressor import CompressorModel, build_compressor_model
from .compressor_map import CompressorMap
from .config import ControlConfig, SimulationConfig
from .cycle import (
    CondenserSolveResult,
    CycleAtCondensingPoint,
    evaluate_cycle_at_condensing_temperature,
    solve_condensing_temperature,
)
from .errors import SimulationError
from .expansion_device import ExpansionDeviceOperatingPoint, IncompressibleOrificeExpansionDevice
from .heat_exchangers import evaluate_evaporator_air
from .properties import RefrigerantBackend, RefrigerantState, per_solve_cached_backend
from .reporting import SolvedOperatingPoint, assemble_result


@dataclass(frozen=True)
class CoupledSolverConfig:
    minimum_evaporating_temperature_c: float
    maximum_evaporating_temperature_c: float
    minimum_superheat_k: float = 0.1
    maximum_superheat_k: float = 50.0
    evaporator_energy_tolerance_w: float = 1e-6
    mass_flow_tolerance_kg_s: float = 1e-9
    maximum_iterations: int = 80

    def validate(self) -> None:
        values = (
            self.minimum_evaporating_temperature_c,
            self.maximum_evaporating_temperature_c,
            self.minimum_superheat_k,
            self.maximum_superheat_k,
            self.evaporator_energy_tolerance_w,
            self.mass_flow_tolerance_kg_s,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("coupled solver bounds and tolerances must be finite")
        if self.minimum_evaporating_temperature_c >= self.maximum_evaporating_temperature_c:
            raise ValueError("minimum evaporating temperature must be below maximum")
        if not 0 <= self.minimum_superheat_k < self.maximum_superheat_k:
            raise ValueError("superheat bounds must satisfy 0 <= minimum < maximum")
        if self.evaporator_energy_tolerance_w <= 0 or self.mass_flow_tolerance_kg_s <= 0:
            raise ValueError("coupled solver energy and mass-flow tolerances must be positive")
        if self.maximum_iterations <= 0:
            raise ValueError("maximum_iterations must be positive")


@dataclass(frozen=True)
class _EvaporatorSolvedPoint:
    evaporating_temperature_c: float
    evaporating_pressure_pa: float
    superheat_k: float
    condensing_temperature_k: float
    condenser_solve: CondenserSolveResult
    suction: RefrigerantState
    cycle: CycleAtCondensingPoint
    cooling_capacity_w: float
    evaporator_residual_w: float
    iterations: int


def solve_residential_ac_coupled(
    config: SimulationConfig,
    backend: RefrigerantBackend | None,
    expansion_device: IncompressibleOrificeExpansionDevice,
    solver_config: CoupledSolverConfig,
    *,
    compressor_map: CompressorMap | None = None,
    map_power_to_refrigerant_fraction: float | None = None,
) -> dict[str, Any]:
    """Solve coupled regulating or valve-limited steady-state TXV operation."""
    config.validate()
    solver_config.validate()
    if backend is None:
        raise ValueError("a refrigerant property backend is required; use CoolPropBackend for engineering results")
    backend = per_solve_cached_backend(backend)
    target_superheat = config.control.superheat_k
    if not solver_config.minimum_superheat_k <= target_superheat <= solver_config.maximum_superheat_k:
        raise ValueError("configured superheat target is outside coupled solver superheat bounds")
    compressor_model = build_compressor_model(config, compressor_map, map_power_to_refrigerant_fraction)

    low_evap_c = solver_config.minimum_evaporating_temperature_c
    high_evap_c = solver_config.maximum_evaporating_temperature_c
    if compressor_map is not None:
        low_evap_c = max(low_evap_c, compressor_map.evaporating_axis[0])
        high_evap_c = min(high_evap_c, compressor_map.evaporating_axis[-1])
    if low_evap_c >= high_evap_c:
        raise SimulationError("evaporating-temperature bounds do not overlap the compressor map")
    if high_evap_c >= config.evaporator.air.inlet_dry_bulb_c:
        raise ValueError("maximum evaporating temperature must be below evaporator inlet dry-bulb temperature")

    total_evaporator_iterations = 0

    def solve_at_superheat(superheat_k: float) -> _EvaporatorSolvedPoint:
        nonlocal total_evaporator_iterations
        point = _solve_evaporator_balance(
            config,
            backend,
            compressor_model,
            compressor_map,
            superheat_k,
            low_evap_c,
            high_evap_c,
            solver_config,
        )
        total_evaporator_iterations += point.iterations
        return point

    point = solve_at_superheat(target_superheat)
    required_opening = _required_opening(expansion_device, backend, point)
    minimum_opening = expansion_device.config.minimum_opening_fraction
    maximum_opening = expansion_device.config.maximum_opening_fraction
    superheat_iterations = 0

    if minimum_opening <= required_opening <= maximum_opening:
        regime = "regulating"
        actual_superheat = target_superheat
        actual_opening = required_opening
    else:
        if compressor_map is not None:
            raise SimulationError(
                "valve-limited superheat cannot be solved with an exact-rating compressor map; "
                f"required regulating opening={required_opening:.6g}"
            )
        if required_opening > maximum_opening:
            regime = "maximum_opening"
            actual_opening = maximum_opening
            superheat_low = target_superheat
            superheat_high = solver_config.maximum_superheat_k
            low_point = point
            high_point = solve_at_superheat(superheat_high)
        else:
            regime = "minimum_opening"
            actual_opening = minimum_opening
            superheat_low = solver_config.minimum_superheat_k
            superheat_high = target_superheat
            low_point = solve_at_superheat(superheat_low)
            high_point = point

        low_residual, _ = _mass_flow_residual(expansion_device, backend, low_point, actual_opening)
        high_residual, _ = _mass_flow_residual(expansion_device, backend, high_point, actual_opening)
        if low_residual * high_residual > 0:
            raise SimulationError(
                f"could not bracket {regime} superheat solution: "
                f"residual_low={low_residual:.6g} kg/s, residual_high={high_residual:.6g} kg/s"
            )

        for superheat_iterations in range(1, solver_config.maximum_iterations + 1):
            actual_superheat = 0.5 * (superheat_low + superheat_high)
            point = solve_at_superheat(actual_superheat)
            residual, _ = _mass_flow_residual(expansion_device, backend, point, actual_opening)
            if abs(residual) <= solver_config.mass_flow_tolerance_kg_s:
                break
            if low_residual * residual <= 0:
                superheat_high = actual_superheat
                high_point = point
                high_residual = residual
            else:
                superheat_low = actual_superheat
                low_point = point
                low_residual = residual
        else:
            raise SimulationError(
                f"{regime} superheat solve did not converge after {solver_config.maximum_iterations} iterations"
            )
        required_opening = _required_opening(expansion_device, backend, point)

    mass_residual, valve_point = _mass_flow_residual(
        expansion_device, backend, point, actual_opening
    )
    solved_control = ControlConfig(
        evaporator_pressure_pa=None,
        evaporator_saturation_temperature_c=point.evaporating_temperature_c,
        superheat_k=actual_superheat,
        subcooling_k=config.control.subcooling_k,
    )
    solved_config = replace(config, control=solved_control)
    result = assemble_result(
        SolvedOperatingPoint(
            config=solved_config,
            backend=backend,
            compressor_model_name=compressor_model.name,
            evaporating_temperature_k=point.evaporating_temperature_c + 273.15,
            condensing_temperature_k=point.condensing_temperature_k,
            suction=point.suction,
            cycle=point.cycle,
            condenser_solve=point.condenser_solve,
            cycle_model=(
                "coupled_regulating_txv_v0_2"
                if regime == "regulating"
                else "coupled_limited_txv_v0_2"
            ),
            model_version="0.2-dev",
        )
    )
    condenser_residual = result["diagnostics"]["condenser_energy_residual_w"]
    scales = {
        "mass_flow_kg_s": max(abs(point.cycle.mass_flow_kg_s), 1e-12),
        "evaporator_energy_w": max(abs(point.cooling_capacity_w), 1.0),
        "condenser_energy_w": max(abs(result["performance"]["condenser_heat_rejection_w"]), 1.0),
    }
    scaled_residuals = (
        mass_residual / scales["mass_flow_kg_s"],
        point.evaporator_residual_w / scales["evaporator_energy_w"],
        condenser_residual / scales["condenser_energy_w"],
    )
    result["status"]["txv_regime"] = regime
    result["performance"].update(
        {
            "expansion_device_mass_flow_kg_s": valve_point.mass_flow_kg_s,
            "expansion_device_opening_fraction": actual_opening,
            "expansion_device_effective_area_m2": valve_point.effective_area_m2,
            "txv_superheat_target_k": target_superheat,
            "required_regulating_opening_fraction": required_opening,
        }
    )
    result["diagnostics"].update(
        {
            "coupled_solver_iterations": total_evaporator_iterations + superheat_iterations,
            "coupled_solver_bounds": {
                "evaporating_temperature_c": [low_evap_c, high_evap_c],
                "superheat_k": [
                    solver_config.minimum_superheat_k,
                    solver_config.maximum_superheat_k,
                ],
                "expansion_device_opening_fraction": [minimum_opening, maximum_opening],
            },
            "coupled_evaporator_iterations": total_evaporator_iterations,
            "coupled_superheat_iterations": superheat_iterations,
            "compressor_valve_mass_flow_residual_kg_s": mass_residual,
            "evaporator_component_energy_residual_w": point.evaporator_residual_w,
            "txv_superheat_target_error_k": actual_superheat - target_superheat,
            "coupled_residual_scales": scales,
            "coupled_scaled_residuals": list(scaled_residuals),
            "coupled_scaled_residual_max_abs": max(abs(value) for value in scaled_residuals),
            "expansion_device_flow_model": valve_point.flow_model,
        }
    )
    return result


def _solve_evaporator_balance(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    compressor_model: CompressorModel,
    compressor_map: CompressorMap | None,
    superheat_k: float,
    low_evap_c: float,
    high_evap_c: float,
    solver_config: CoupledSolverConfig,
) -> _EvaporatorSolvedPoint:
    def evaluate(evaporating_temperature_c: float) -> _EvaporatorSolvedPoint:
        t_evap = evaporating_temperature_c + 273.15
        p_evap = backend.saturation_pressure(t_evap)
        suction = backend.state_pt(p_evap, t_evap + superheat_k)
        condenser_solve = solve_condensing_temperature(
            config, backend, suction, t_evap, compressor_model, compressor_map
        )
        t_cond = condenser_solve.temperature_k
        cycle = evaluate_cycle_at_condensing_temperature(config, backend, suction, t_cond, compressor_model)
        expansion_outlet = backend.state_ph(p_evap, cycle.condenser_outlet.enthalpy_j_per_kg)
        cooling_capacity = cycle.mass_flow_kg_s * (
            suction.enthalpy_j_per_kg - expansion_outlet.enthalpy_j_per_kg
        )
        evaporator_air = evaluate_evaporator_air(config, cooling_capacity, t_evap)
        return _EvaporatorSolvedPoint(
            evaporating_temperature_c=evaporating_temperature_c,
            evaporating_pressure_pa=p_evap,
            superheat_k=superheat_k,
            condensing_temperature_k=t_cond,
            condenser_solve=condenser_solve,
            suction=suction,
            cycle=cycle,
            cooling_capacity_w=cooling_capacity,
            evaporator_residual_w=cooling_capacity - evaporator_air.ua_capacity_limit_w,
            iterations=0,
        )

    low_point = evaluate(low_evap_c)
    high_point = evaluate(high_evap_c)
    if low_point.evaporator_residual_w * high_point.evaporator_residual_w > 0:
        raise SimulationError(
            "could not bracket coupled evaporator balance: "
            f"residual_low={low_point.evaporator_residual_w:.3f} W, "
            f"residual_high={high_point.evaporator_residual_w:.3f} W, superheat={superheat_k:.3f} K"
        )

    point = low_point
    low = low_evap_c
    high = high_evap_c
    for iteration in range(1, solver_config.maximum_iterations + 1):
        midpoint = 0.5 * (low + high)
        point = evaluate(midpoint)
        if abs(point.evaporator_residual_w) <= solver_config.evaporator_energy_tolerance_w:
            return replace(point, iterations=iteration)
        if low_point.evaporator_residual_w * point.evaporator_residual_w <= 0:
            high = midpoint
            high_point = point
        else:
            low = midpoint
            low_point = point
    raise SimulationError(
        "coupled evaporator solve did not converge: "
        f"residual={point.evaporator_residual_w:.6g} W after {solver_config.maximum_iterations} iterations"
    )


def _required_opening(
    expansion_device: IncompressibleOrificeExpansionDevice,
    backend: RefrigerantBackend,
    point: _EvaporatorSolvedPoint,
) -> float:
    maximum_opening = expansion_device.config.maximum_opening_fraction
    if maximum_opening <= 0:
        raise SimulationError("expansion device has no positive available opening")
    maximum_flow = expansion_device.evaluate(
        backend,
        point.cycle.condenser_outlet,
        point.evaporating_pressure_pa,
        maximum_opening,
    ).mass_flow_kg_s
    return maximum_opening * point.cycle.mass_flow_kg_s / maximum_flow


def _mass_flow_residual(
    expansion_device: IncompressibleOrificeExpansionDevice,
    backend: RefrigerantBackend,
    point: _EvaporatorSolvedPoint,
    opening_fraction: float,
) -> tuple[float, ExpansionDeviceOperatingPoint]:
    valve_point = expansion_device.evaluate(
        backend,
        point.cycle.condenser_outlet,
        point.evaporating_pressure_pa,
        opening_fraction,
    )
    return point.cycle.mass_flow_kg_s - valve_point.mass_flow_kg_s, valve_point
