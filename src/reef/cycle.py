from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from .compressor import CompressorModel
from .compressor_map import CompressorMap
from .config import SimulationConfig
from .errors import SimulationError
from .heat_exchangers import condenser_heat_transfer_capacity_w
from .properties import RefrigerantBackend, RefrigerantState


@dataclass(frozen=True)
class CondenserSolveResult:
    temperature_k: float
    iterations: int
    bracket_expansions: int
    initial_lower_temperature_k: float
    initial_upper_temperature_k: float
    final_lower_temperature_k: float
    final_upper_temperature_k: float
    residual_w: float
    maximum_allowed_temperature_k: float


@dataclass(frozen=True)
class CycleAtCondensingPoint:
    discharge: RefrigerantState
    condenser_outlet: RefrigerantState
    mass_flow_kg_s: float
    compressor_shaft_power_w: float | None
    compressor_refrigerant_power_w: float
    compressor_electrical_power_w: float
    compressor_electrical_power_not_to_refrigerant_w: float
    map_reported_cooling_capacity_w: float | None
    refrigerant_heat_rejection_w: float
    condenser_capacity_w: float
    condenser_energy_residual_w: float


def evaluate_cycle_at_condensing_temperature(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    suction: RefrigerantState,
    condensing_temperature_k: float,
    compressor_model: CompressorModel,
) -> CycleAtCondensingPoint:
    condenser_pressure = backend.saturation_pressure(condensing_temperature_k)
    condenser_outlet_temperature = condensing_temperature_k - config.control.subcooling_k
    condenser_outlet = (
        backend.state_pq(condenser_pressure, 0.0)
        if config.control.subcooling_k == 0
        else backend.state_pt(condenser_pressure, condenser_outlet_temperature)
    )
    compressor = compressor_model.evaluate(backend, suction, condensing_temperature_k)
    refrigerant_heat_rejection = compressor.mass_flow_kg_s * (
        compressor.discharge.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg
    )
    condenser_capacity = condenser_heat_transfer_capacity_w(config, condensing_temperature_k)
    return CycleAtCondensingPoint(
        discharge=compressor.discharge,
        condenser_outlet=condenser_outlet,
        mass_flow_kg_s=compressor.mass_flow_kg_s,
        compressor_shaft_power_w=compressor.shaft_power_w,
        compressor_refrigerant_power_w=compressor.refrigerant_power_w,
        compressor_electrical_power_w=compressor.electrical_power_w,
        compressor_electrical_power_not_to_refrigerant_w=compressor.electrical_power_not_to_refrigerant_w,
        map_reported_cooling_capacity_w=compressor.reported_cooling_capacity_w,
        refrigerant_heat_rejection_w=refrigerant_heat_rejection,
        condenser_capacity_w=condenser_capacity,
        condenser_energy_residual_w=refrigerant_heat_rejection - condenser_capacity,
    )


def solve_condensing_temperature(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    suction: RefrigerantState,
    evaporating_temperature_k: float,
    compressor_model: CompressorModel,
    compressor_map: CompressorMap | None,
) -> CondenserSolveResult:
    low = max(
        evaporating_temperature_k + 5.0,
        config.condenser.air.inlet_dry_bulb_c + 273.15 + 0.001,
    )
    maximum = backend.maximum_saturation_temperature()
    if compressor_map is not None:
        low = max(low, compressor_map.condensing_axis[0] + 273.15)
        maximum = min(maximum, compressor_map.condensing_axis[-1] + 273.15)
    if low >= maximum:
        raise SimulationError("minimum condensing temperature is at or above the refrigerant critical temperature")
    high = min(low + 70.0, maximum)
    initial_low = low
    initial_high = high

    def residual(condensing_temperature_k: float) -> float:
        return evaluate_cycle_at_condensing_temperature(
            config, backend, suction, condensing_temperature_k, compressor_model
        ).condenser_energy_residual_w

    low_residual = residual(low)
    high_residual = residual(high)
    expansion_count = 0
    while low_residual * high_residual > 0 and expansion_count < 8 and high < maximum:
        high = min(high + 20.0, maximum)
        high_residual = residual(high)
        expansion_count += 1
    if low_residual * high_residual > 0:
        raise SimulationError(
            f"could not bracket condenser balance: residual_low={low_residual:.3f}, "
            f"residual_high={high_residual:.3f}"
        )

    for iteration in range(1, 81):
        midpoint = 0.5 * (low + high)
        midpoint_residual = residual(midpoint)
        if low_residual * midpoint_residual <= 0:
            next_low, next_high = low, midpoint
        else:
            next_low, next_high = midpoint, high
        if abs(midpoint_residual) < 1e-3:
            return CondenserSolveResult(
                temperature_k=midpoint,
                iterations=iteration,
                bracket_expansions=expansion_count,
                initial_lower_temperature_k=initial_low,
                initial_upper_temperature_k=initial_high,
                final_lower_temperature_k=next_low,
                final_upper_temperature_k=next_high,
                residual_w=midpoint_residual,
                maximum_allowed_temperature_k=maximum,
            )
        if low_residual * midpoint_residual <= 0:
            high = midpoint
            high_residual = midpoint_residual
        else:
            low = midpoint
            low_residual = midpoint_residual
    result = 0.5 * (low + high)
    if not isfinite(result):
        raise SimulationError("condenser solve produced non-finite result")
    return CondenserSolveResult(
        temperature_k=result,
        iterations=80,
        bracket_expansions=expansion_count,
        initial_lower_temperature_k=initial_low,
        initial_upper_temperature_k=initial_high,
        final_lower_temperature_k=low,
        final_upper_temperature_k=high,
        residual_w=residual(result),
        maximum_allowed_temperature_k=maximum,
    )
