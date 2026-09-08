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
from .engineering_limits import EngineeringLimitAssessment, assess_engineering_limits
from .errors import SimulationError
from .explorer import (
    AppliedFault,
    FaultApplication,
    FaultDefinition,
    SweepAxis,
    SweepParameterDefinition,
    SweepPoint,
    SweepResult,
    apply_faults,
    available_sweep_parameters,
    get_scenario_parameter,
    parameter_effect_scope,
    run_sweep,
    set_scenario_parameter,
    sweep_parameter_definitions,
)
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
from .simulation import solve_scenario
from .solver import solve_residential_ac
from .validation import compare_to_envelope, load_validation_fixture

__all__ = [
    "AirSideConfig",
    "AppliedFault",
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
    "EngineeringLimitAssessment",
    "EvaporatorConfig",
    "FaultApplication",
    "FaultDefinition",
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
    "SweepAxis",
    "SweepParameterDefinition",
    "SweepPoint",
    "SweepResult",
    "solve_residential_ac",
    "solve_residential_ac_coupled",
    "solve_scenario",
    "apply_faults",
    "assess_engineering_limits",
    "available_sweep_parameters",
    "get_scenario_parameter",
    "parameter_effect_scope",
    "run_sweep",
    "set_scenario_parameter",
    "sweep_parameter_definitions",
    "compare_to_envelope",
    "load_validation_fixture",
]
