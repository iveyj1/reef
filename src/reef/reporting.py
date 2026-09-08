from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .config import SimulationConfig
from .cycle import CondenserSolveResult, CycleAtCondensingPoint
from .errors import SimulationError
from .heat_exchangers import evaluate_condenser_air, evaluate_evaporator_air
from .inventory import estimate_inventory
from .properties import RefrigerantBackend, RefrigerantState


@dataclass(frozen=True)
class SolvedOperatingPoint:
    config: SimulationConfig
    backend: RefrigerantBackend
    compressor_model_name: str
    evaporating_temperature_k: float
    condensing_temperature_k: float
    suction: RefrigerantState
    cycle: CycleAtCondensingPoint
    condenser_solve: CondenserSolveResult
    cycle_model: str = "fixed_suction_v0_1"
    model_version: str = "0.1"


def assemble_result(point: SolvedOperatingPoint) -> dict[str, Any]:
    config = point.config
    backend = point.backend
    cycle = point.cycle
    suction = point.suction
    evaporator_pressure = suction.pressure_pa
    condenser_pressure = backend.saturation_pressure(point.condensing_temperature_k)
    if condenser_pressure <= evaporator_pressure:
        raise SimulationError("condenser pressure is not above evaporator pressure")

    discharge = cycle.discharge
    condenser_outlet = cycle.condenser_outlet
    expansion_outlet = backend.state_ph(evaporator_pressure, condenser_outlet.enthalpy_j_per_kg)
    mass_flow = cycle.mass_flow_kg_s
    compressor_refrigerant_power = cycle.compressor_refrigerant_power_w
    compressor_electrical_power = cycle.compressor_electrical_power_w
    auxiliary_power = config.auxiliary_power.total_w
    whole_unit_power = (
        compressor_electrical_power + auxiliary_power if auxiliary_power is not None else None
    )
    cooling_capacity = mass_flow * (
        suction.enthalpy_j_per_kg - expansion_outlet.enthalpy_j_per_kg
    )
    heat_rejection = mass_flow * (
        discharge.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg
    )

    evaporator_air = evaluate_evaporator_air(
        config, cooling_capacity, point.evaporating_temperature_k
    )
    if cooling_capacity > evaporator_air.ua_capacity_limit_w * (1.0 + 1e-6):
        raise SimulationError(
            "refrigerant cooling demand exceeds evaporator UA/air-side capacity: "
            f"demand={cooling_capacity:.3f} W, limit={evaporator_air.ua_capacity_limit_w:.3f} W"
        )
    condenser_air = evaluate_condenser_air(config, heat_rejection)
    inventory = estimate_inventory(
        config,
        backend,
        suction,
        discharge,
        condenser_outlet,
        expansion_outlet,
    )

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
            "compressor_model": point.compressor_model_name,
            "cycle_model": point.cycle_model,
            "model_version": point.model_version,
            "result_schema_version": "1.0",
        },
        "performance": {
            "mass_flow_kg_s": mass_flow,
            "cooling_capacity_w": cooling_capacity,
            "condenser_heat_rejection_w": heat_rejection,
            "compressor_shaft_power_w": cycle.compressor_shaft_power_w,
            "compressor_refrigerant_power_w": compressor_refrigerant_power,
            "compressor_electrical_power_w": compressor_electrical_power,
            "compressor_electrical_power_not_to_refrigerant_w": cycle.compressor_electrical_power_not_to_refrigerant_w,
            "compressor_cop_cooling": cooling_capacity / compressor_electrical_power,
            "auxiliary_power_w": auxiliary_power,
            "whole_unit_electrical_power_w": whole_unit_power,
            "whole_unit_eer_w_per_w": cooling_capacity / whole_unit_power if whole_unit_power else None,
            "whole_unit_power_complete": config.auxiliary_power.complete,
            "evaporating_temperature_c": point.evaporating_temperature_k - 273.15,
            "condensing_temperature_c": point.condensing_temperature_k - 273.15,
            "evaporator_pressure_pa": evaporator_pressure,
            "condenser_pressure_pa": condenser_pressure,
            "superheat_k": config.control.superheat_k,
            "subcooling_k": config.control.subcooling_k,
        },
        "state_points": state_points,
        "air": {
            "evaporator": evaporator_air.to_dict(),
            "condenser": condenser_air.to_dict(),
        },
        "inventory": inventory.to_dict(),
        "diagram_points": {
            "ph": [
                {
                    "label": name,
                    "p_pa": state["pressure_pa"],
                    "h_j_per_kg": state["enthalpy_j_per_kg"],
                }
                for name, state in state_points.items()
            ],
            "ts": [
                {
                    "label": name,
                    "t_k": state["temperature_k"],
                    "s_j_per_kg_k": state["entropy_j_per_kg_k"],
                }
                for name, state in state_points.items()
            ],
        },
        "diagnostics": {
            "condenser_energy_residual_w": cycle.condenser_energy_residual_w,
            "condenser_solver": asdict(point.condenser_solve),
            "evaporator_energy_residual_w": evaporator_air.air_side_heat_removed_w - cooling_capacity,
            "cycle_energy_residual_w": heat_rejection - cooling_capacity - compressor_refrigerant_power,
            "compressor_energy_residual_w": compressor_refrigerant_power
            - mass_flow * (discharge.enthalpy_j_per_kg - suction.enthalpy_j_per_kg),
            "expansion_isenthalpic_residual_j_per_kg": expansion_outlet.enthalpy_j_per_kg
            - condenser_outlet.enthalpy_j_per_kg,
            "evaporator_ua_margin_w": evaporator_air.ua_capacity_limit_w - cooling_capacity,
            "inventory_model": "approximate v0.1 duty-weighted regions with homogeneous-equilibrium two-phase density",
            "map_reported_cooling_capacity_w": cycle.map_reported_cooling_capacity_w,
            "map_cycle_capacity_difference_w": (
                cooling_capacity - cycle.map_reported_cooling_capacity_w
                if cycle.map_reported_cooling_capacity_w is not None
                else None
            ),
        },
    }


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
