from __future__ import annotations

from typing import Any

from .compressor import build_compressor_model
from .compressor_map import CompressorMap
from .config import SimulationConfig
from .cycle import evaluate_cycle_at_condensing_temperature, solve_condensing_temperature
from .errors import SimulationError
from .properties import RefrigerantBackend, per_solve_cached_backend
from .reporting import SolvedOperatingPoint, assemble_result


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
    backend = per_solve_cached_backend(backend)
    compressor_model = build_compressor_model(config, compressor_map, map_power_to_refrigerant_fraction)

    evaporator_pressure = _evaporator_pressure(config, backend)
    evaporating_temperature = backend.saturation_temperature(evaporator_pressure)
    suction = backend.state_pt(
        evaporator_pressure,
        evaporating_temperature + config.control.superheat_k,
    )
    condenser_solve = solve_condensing_temperature(
        config,
        backend,
        suction,
        evaporating_temperature,
        compressor_model,
        compressor_map,
    )
    cycle = evaluate_cycle_at_condensing_temperature(
        config,
        backend,
        suction,
        condenser_solve.temperature_k,
        compressor_model,
    )
    return assemble_result(
        SolvedOperatingPoint(
            config=config,
            backend=backend,
            compressor_model_name=compressor_model.name,
            evaporating_temperature_k=evaporating_temperature,
            condensing_temperature_k=condenser_solve.temperature_k,
            suction=suction,
            cycle=cycle,
            condenser_solve=condenser_solve,
        )
    )


def _evaporator_pressure(config: SimulationConfig, backend: RefrigerantBackend) -> float:
    if config.control.evaporator_pressure_pa is not None:
        return config.control.evaporator_pressure_pa
    assert config.control.evaporator_saturation_temperature_c is not None
    return backend.saturation_pressure(config.control.evaporator_saturation_temperature_c + 273.15)
