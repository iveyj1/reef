from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from itertools import product
from math import isfinite
from typing import Any, Callable, Sequence

from .compressor_map import CompressorMap
from .io import ScenarioDefinition
from .properties import RefrigerantBackend
from .simulation import solve_scenario


@dataclass(frozen=True)
class SweepParameterDefinition:
    path: str
    label: str
    unit: str
    valid_range: str
    effect_scope: str = "operating_point"


@dataclass(frozen=True)
class SweepAxis:
    parameter: str
    values: tuple[float, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", tuple(self.values))
        if self.parameter not in _PARAMETER_SETTERS:
            raise ValueError(f"unsupported sweep parameter: {self.parameter}")
        if not self.values or not all(isfinite(value) for value in self.values):
            raise ValueError("sweep values must be a non-empty sequence of finite numbers")


@dataclass(frozen=True)
class FaultDefinition:
    kind: str
    value: float

    def __post_init__(self) -> None:
        if self.kind not in _FAULT_KINDS:
            raise ValueError(f"unsupported fault kind: {self.kind}")
        if not isfinite(self.value):
            raise ValueError("fault value must be finite")


@dataclass(frozen=True)
class AppliedFault:
    kind: str
    value: float
    changed_parameter: str
    performance_coupled: bool
    interpretation: str


@dataclass(frozen=True)
class FaultApplication:
    scenario: ScenarioDefinition
    applied_faults: tuple[AppliedFault, ...]


@dataclass(frozen=True)
class SweepPoint:
    coordinates: dict[str, float]
    success: bool
    result: dict[str, Any] | None = None
    error_type: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SweepResult:
    cycle_model: str
    axes: tuple[SweepAxis, ...]
    applied_faults: tuple[AppliedFault, ...]
    points: tuple[SweepPoint, ...]

    @property
    def success_count(self) -> int:
        return sum(point.success for point in self.points)

    @property
    def failure_count(self) -> int:
        return len(self.points) - self.success_count

    def to_dict(self) -> dict[str, Any]:
        return {
            "cycle_model": self.cycle_model,
            "axes": [asdict(axis) for axis in self.axes],
            "applied_faults": [asdict(fault) for fault in self.applied_faults],
            "point_count": len(self.points),
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "points": [point.to_dict() for point in self.points],
        }


def sweep_parameter_definitions() -> tuple[SweepParameterDefinition, ...]:
    return tuple(_PARAMETER_DEFINITIONS.values())


def available_sweep_parameters() -> tuple[str, ...]:
    return tuple(_PARAMETER_DEFINITIONS)


def get_scenario_parameter(scenario: ScenarioDefinition, parameter: str) -> float | None:
    if parameter not in _PARAMETER_GETTERS:
        raise ValueError(f"unsupported sweep parameter: {parameter}")
    value = _PARAMETER_GETTERS[parameter](scenario)
    return float(value) if value is not None else None


def parameter_effect_scope(parameter: str) -> str:
    if parameter not in _PARAMETER_SETTERS:
        raise ValueError(f"unsupported sweep parameter: {parameter}")
    return _PARAMETER_DEFINITIONS[parameter].effect_scope


def set_scenario_parameter(
    scenario: ScenarioDefinition,
    parameter: str,
    value: float,
) -> ScenarioDefinition:
    if parameter not in _PARAMETER_SETTERS:
        raise ValueError(f"unsupported sweep parameter: {parameter}")
    if not isfinite(value):
        raise ValueError("scenario parameter value must be finite")
    return _PARAMETER_SETTERS[parameter](scenario, value)


def apply_faults(
    scenario: ScenarioDefinition,
    faults: Sequence[FaultDefinition],
) -> FaultApplication:
    transformed = scenario
    applied: list[AppliedFault] = []
    for fault in faults:
        transformed, record = _apply_fault(transformed, fault)
        applied.append(record)
    return FaultApplication(transformed, tuple(applied))


def run_sweep(
    scenario: ScenarioDefinition,
    backend: RefrigerantBackend,
    axes: Sequence[SweepAxis],
    *,
    faults: Sequence[FaultDefinition] = (),
    compressor_map: CompressorMap | None = None,
    map_power_to_refrigerant_fraction: float | None = None,
) -> SweepResult:
    axis_tuple = tuple(axes)
    if not 1 <= len(axis_tuple) <= 2:
        raise ValueError("scenario explorer supports one or two sweep axes")
    if len({axis.parameter for axis in axis_tuple}) != len(axis_tuple):
        raise ValueError("sweep axes must use distinct parameters")
    fault_application = apply_faults(scenario, faults)
    points: list[SweepPoint] = []
    for values in product(*(axis.values for axis in axis_tuple)):
        coordinates = {axis.parameter: value for axis, value in zip(axis_tuple, values)}
        point_scenario = fault_application.scenario
        try:
            for parameter, value in coordinates.items():
                point_scenario = set_scenario_parameter(point_scenario, parameter, value)
            result = solve_scenario(
                point_scenario,
                backend,
                compressor_map=compressor_map,
                map_power_to_refrigerant_fraction=map_power_to_refrigerant_fraction,
            )
            points.append(SweepPoint(coordinates=coordinates, success=True, result=result))
        except Exception as exc:
            points.append(
                SweepPoint(
                    coordinates=coordinates,
                    success=False,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )
            )
    return SweepResult(
        cycle_model=fault_application.scenario.cycle_model,
        axes=axis_tuple,
        applied_faults=fault_application.applied_faults,
        points=tuple(points),
    )


def _replace_config(
    scenario: ScenarioDefinition,
    transform: Callable[[Any], Any],
) -> ScenarioDefinition:
    return replace(scenario, config=transform(scenario.config))


def _set_evaporator_air(scenario: ScenarioDefinition, field: str, value: float) -> ScenarioDefinition:
    return _replace_config(
        scenario,
        lambda config: replace(
            config,
            evaporator=replace(
                config.evaporator,
                air=replace(config.evaporator.air, **{field: value}),
            ),
        ),
    )


def _set_condenser_air(scenario: ScenarioDefinition, field: str, value: float) -> ScenarioDefinition:
    return _replace_config(
        scenario,
        lambda config: replace(
            config,
            condenser=replace(
                config.condenser,
                air=replace(config.condenser.air, **{field: value}),
            ),
        ),
    )


def _set_heat_exchanger(scenario: ScenarioDefinition, component: str, field: str, value: float) -> ScenarioDefinition:
    return _replace_config(
        scenario,
        lambda config: replace(
            config,
            **{component: replace(getattr(config, component), **{field: value})},
        ),
    )


def _set_compressor(scenario: ScenarioDefinition, field: str, value: float) -> ScenarioDefinition:
    return _replace_config(
        scenario,
        lambda config: replace(config, compressor=replace(config.compressor, **{field: value})),
    )


def _set_control(scenario: ScenarioDefinition, field: str, value: float) -> ScenarioDefinition:
    return _replace_config(
        scenario,
        lambda config: replace(config, control=replace(config.control, **{field: value})),
    )


def _set_charge(scenario: ScenarioDefinition, value: float) -> ScenarioDefinition:
    return _replace_config(scenario, lambda config: replace(config, charge_kg=value))


_PARAMETER_DEFINITIONS = {
    definition.path: definition
    for definition in (
        SweepParameterDefinition("evaporator.air.inlet_dry_bulb_c", "Indoor inlet dry bulb", "°C", "finite; property limits apply"),
        SweepParameterDefinition("evaporator.air.inlet_dewpoint_c", "Indoor inlet dewpoint", "°C", "finite and ≤ indoor dry bulb"),
        SweepParameterDefinition("evaporator.air.airflow_m3_per_s", "Indoor airflow", "m³/s", "> 0"),
        SweepParameterDefinition("condenser.air.inlet_dry_bulb_c", "Outdoor inlet dry bulb", "°C", "finite; property limits apply"),
        SweepParameterDefinition("condenser.air.inlet_dewpoint_c", "Outdoor inlet dewpoint", "°C", "finite and ≤ outdoor dry bulb"),
        SweepParameterDefinition("condenser.air.airflow_m3_per_s", "Outdoor airflow", "m³/s", "> 0"),
        SweepParameterDefinition("evaporator.ua_w_per_k", "Evaporator UA", "W/K", "> 0"),
        SweepParameterDefinition("condenser.ua_w_per_k", "Condenser UA", "W/K", "> 0"),
        SweepParameterDefinition("compressor.speed_rev_per_s", "Compressor speed", "rev/s", "> 0; map limits apply"),
        SweepParameterDefinition("control.superheat_k", "Superheat target", "K", "≥ 0"),
        SweepParameterDefinition("control.subcooling_k", "Subcooling", "K", "≥ 0"),
        SweepParameterDefinition("charge_kg", "Configured refrigerant charge", "kg", "≥ 0", "inventory_only"),
    )
}


_PARAMETER_SETTERS: dict[str, Callable[[ScenarioDefinition, float], ScenarioDefinition]] = {
    "evaporator.air.inlet_dry_bulb_c": lambda scenario, value: _set_evaporator_air(scenario, "inlet_dry_bulb_c", value),
    "evaporator.air.inlet_dewpoint_c": lambda scenario, value: _set_evaporator_air(scenario, "inlet_dewpoint_c", value),
    "evaporator.air.airflow_m3_per_s": lambda scenario, value: _set_evaporator_air(scenario, "airflow_m3_per_s", value),
    "condenser.air.inlet_dry_bulb_c": lambda scenario, value: _set_condenser_air(scenario, "inlet_dry_bulb_c", value),
    "condenser.air.inlet_dewpoint_c": lambda scenario, value: _set_condenser_air(scenario, "inlet_dewpoint_c", value),
    "condenser.air.airflow_m3_per_s": lambda scenario, value: _set_condenser_air(scenario, "airflow_m3_per_s", value),
    "evaporator.ua_w_per_k": lambda scenario, value: _set_heat_exchanger(scenario, "evaporator", "ua_w_per_k", value),
    "condenser.ua_w_per_k": lambda scenario, value: _set_heat_exchanger(scenario, "condenser", "ua_w_per_k", value),
    "compressor.speed_rev_per_s": lambda scenario, value: _set_compressor(scenario, "speed_rev_per_s", value),
    "control.superheat_k": lambda scenario, value: _set_control(scenario, "superheat_k", value),
    "control.subcooling_k": lambda scenario, value: _set_control(scenario, "subcooling_k", value),
    "charge_kg": _set_charge,
}


_PARAMETER_GETTERS: dict[str, Callable[[ScenarioDefinition], float | None]] = {
    "evaporator.air.inlet_dry_bulb_c": lambda scenario: scenario.config.evaporator.air.inlet_dry_bulb_c,
    "evaporator.air.inlet_dewpoint_c": lambda scenario: scenario.config.evaporator.air.inlet_dewpoint_c,
    "evaporator.air.airflow_m3_per_s": lambda scenario: scenario.config.evaporator.air.airflow_m3_per_s,
    "condenser.air.inlet_dry_bulb_c": lambda scenario: scenario.config.condenser.air.inlet_dry_bulb_c,
    "condenser.air.inlet_dewpoint_c": lambda scenario: scenario.config.condenser.air.inlet_dewpoint_c,
    "condenser.air.airflow_m3_per_s": lambda scenario: scenario.config.condenser.air.airflow_m3_per_s,
    "evaporator.ua_w_per_k": lambda scenario: scenario.config.evaporator.ua_w_per_k,
    "condenser.ua_w_per_k": lambda scenario: scenario.config.condenser.ua_w_per_k,
    "compressor.speed_rev_per_s": lambda scenario: scenario.config.compressor.speed_rev_per_s,
    "control.superheat_k": lambda scenario: scenario.config.control.superheat_k,
    "control.subcooling_k": lambda scenario: scenario.config.control.subcooling_k,
    "charge_kg": lambda scenario: scenario.config.charge_kg,
}


_FAULT_KINDS = {
    "condenser_airflow_remaining_fraction",
    "condenser_ua_remaining_fraction",
    "evaporator_airflow_remaining_fraction",
    "evaporator_ua_remaining_fraction",
    "compressor_isentropic_efficiency_multiplier",
    "compressor_volumetric_efficiency_multiplier",
    "txv_stuck_opening_fraction",
    "refrigerant_charge_override_kg",
}


def _apply_fault(
    scenario: ScenarioDefinition,
    fault: FaultDefinition,
) -> tuple[ScenarioDefinition, AppliedFault]:
    kind = fault.kind
    value = fault.value
    if kind.endswith("_remaining_fraction") or kind.endswith("_efficiency_multiplier"):
        if not 0 < value <= 1:
            raise ValueError(f"{kind} must be in (0, 1]")
    if kind == "condenser_airflow_remaining_fraction":
        parameter = "condenser.air.airflow_m3_per_s"
        new_value = scenario.config.condenser.air.airflow_m3_per_s * value
        transformed = set_scenario_parameter(scenario, parameter, new_value)
        interpretation = "condenser airflow multiplied by remaining fraction"
    elif kind == "condenser_ua_remaining_fraction":
        parameter = "condenser.ua_w_per_k"
        transformed = set_scenario_parameter(scenario, parameter, scenario.config.condenser.ua_w_per_k * value)
        interpretation = "condenser UA multiplied by remaining fraction"
    elif kind == "evaporator_airflow_remaining_fraction":
        parameter = "evaporator.air.airflow_m3_per_s"
        transformed = set_scenario_parameter(
            scenario, parameter, scenario.config.evaporator.air.airflow_m3_per_s * value
        )
        interpretation = "evaporator airflow multiplied by remaining fraction"
    elif kind == "evaporator_ua_remaining_fraction":
        parameter = "evaporator.ua_w_per_k"
        transformed = set_scenario_parameter(scenario, parameter, scenario.config.evaporator.ua_w_per_k * value)
        interpretation = "evaporator UA multiplied by remaining fraction"
    elif kind in {
        "compressor_isentropic_efficiency_multiplier",
        "compressor_volumetric_efficiency_multiplier",
    }:
        if scenario.config.compressor.model != "efficiency":
            raise ValueError(f"{kind} requires compressor model='efficiency'")
        field = (
            "isentropic_efficiency"
            if kind == "compressor_isentropic_efficiency_multiplier"
            else "volumetric_efficiency"
        )
        baseline = getattr(scenario.config.compressor, field)
        assert baseline is not None
        parameter = f"compressor.{field}"
        transformed = _set_compressor(scenario, field, baseline * value)
        interpretation = f"compressor {field} multiplied by supplied factor"
    elif kind == "txv_stuck_opening_fraction":
        if not 0 <= value <= 1:
            raise ValueError("txv_stuck_opening_fraction must be in [0, 1]")
        if scenario.cycle_model != "coupled_txv_v0_2" or scenario.expansion_device is None:
            raise ValueError("txv_stuck_opening_fraction requires a coupled TXV scenario")
        parameter = "expansion_device.opening_fraction"
        transformed = replace(
            scenario,
            expansion_device=replace(
                scenario.expansion_device,
                minimum_opening_fraction=value,
                maximum_opening_fraction=value,
            ),
        )
        interpretation = "TXV minimum and maximum opening fixed to supplied position"
    elif kind == "refrigerant_charge_override_kg":
        if value < 0:
            raise ValueError("refrigerant_charge_override_kg must be non-negative")
        parameter = "charge_kg"
        transformed = set_scenario_parameter(scenario, parameter, value)
        interpretation = "inventory-only charge override; operating point is not charge coupled"
        return transformed, AppliedFault(kind, value, parameter, False, interpretation)
    else:  # guarded by FaultDefinition
        raise ValueError(f"unsupported fault kind: {kind}")
    return transformed, AppliedFault(kind, value, parameter, True, interpretation)
