from __future__ import annotations

from typing import Any

from .compressor_map import CompressorMap
from .coupled_solver import solve_residential_ac_coupled
from .expansion_device import IncompressibleOrificeExpansionDevice
from .io import ScenarioDefinition
from .properties import RefrigerantBackend
from .solver import solve_residential_ac


def solve_scenario(
    scenario: ScenarioDefinition,
    backend: RefrigerantBackend,
    *,
    compressor_map: CompressorMap | None = None,
    map_power_to_refrigerant_fraction: float | None = None,
) -> dict[str, Any]:
    if scenario.cycle_model == "coupled_txv_v0_2":
        if scenario.expansion_device is None or scenario.coupled_solver is None:
            raise ValueError("coupled scenario requires expansion-device and solver configuration")
        return solve_residential_ac_coupled(
            scenario.config,
            backend,
            IncompressibleOrificeExpansionDevice(scenario.expansion_device),
            scenario.coupled_solver,
            compressor_map=compressor_map,
            map_power_to_refrigerant_fraction=map_power_to_refrigerant_fraction,
        )
    if scenario.cycle_model != "fixed_suction_v0_1":
        raise ValueError(f"unsupported cycle model: {scenario.cycle_model}")
    return solve_residential_ac(
        scenario.config,
        backend,
        compressor_map=compressor_map,
        map_power_to_refrigerant_fraction=map_power_to_refrigerant_fraction,
    )
