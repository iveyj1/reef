"""Steady-state phase-change refrigeration simulator."""

from .compressor_map import (
    CompressorMap,
    CompressorMapError,
    CompressorMapPoint,
    CompressorMapResult,
    load_compressor_map_json,
)
from .config import (
    AirSideConfig,
    AuxiliaryPowerConfig,
    CompressorConfig,
    CondenserConfig,
    ControlConfig,
    EvaporatorConfig,
    InventoryUncertaintyConfig,
    ReceiverConfig,
    SimulationConfig,
)
from .coupled_solver import CoupledSolverConfig, solve_residential_ac_coupled
from .errors import SimulationError
from .expansion_device import (
    ExpansionDeviceConfig,
    ExpansionDeviceOperatingPoint,
    IncompressibleOrificeExpansionDevice,
)
from .io import (
    ScenarioDefinition,
    config_from_mapping,
    load_config_json,
    load_scenario_json,
    result_to_json,
    scenario_from_mapping,
)
from .properties import CoolPropBackend, IdealR290Backend
from .solver import solve_residential_ac
from .validation import compare_to_envelope, load_validation_fixture

__all__ = [
    "AirSideConfig",
    "AuxiliaryPowerConfig",
    "CompressorConfig",
    "CompressorMap",
    "CompressorMapError",
    "CompressorMapPoint",
    "CompressorMapResult",
    "CondenserConfig",
    "ControlConfig",
    "CoupledSolverConfig",
    "CoolPropBackend",
    "EvaporatorConfig",
    "ExpansionDeviceConfig",
    "ExpansionDeviceOperatingPoint",
    "IdealR290Backend",
    "IncompressibleOrificeExpansionDevice",
    "InventoryUncertaintyConfig",
    "config_from_mapping",
    "load_compressor_map_json",
    "load_config_json",
    "load_scenario_json",
    "result_to_json",
    "scenario_from_mapping",
    "ReceiverConfig",
    "ScenarioDefinition",
    "SimulationConfig",
    "SimulationError",
    "solve_residential_ac",
    "solve_residential_ac_coupled",
    "compare_to_envelope",
    "load_validation_fixture",
]
