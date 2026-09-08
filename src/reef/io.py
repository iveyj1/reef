from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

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
from .coupled_solver import CoupledSolverConfig
from .expansion_device import ExpansionDeviceConfig


@dataclass(frozen=True)
class ScenarioDefinition:
    config: SimulationConfig
    cycle_model: str
    expansion_device: ExpansionDeviceConfig | None = None
    coupled_solver: CoupledSolverConfig | None = None


def load_config_json(path: str | Path) -> SimulationConfig:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("scenario JSON must contain an object at the top level")
    if data.get("cycle_model", "fixed_suction_v0_1") != "fixed_suction_v0_1":
        raise ValueError("load_config_json accepts fixed-suction input only; use load_scenario_json")
    return config_from_mapping(data)


def load_scenario_json(path: str | Path) -> ScenarioDefinition:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("scenario JSON must contain an object at the top level")
    return scenario_from_mapping(data)


def scenario_from_mapping(data: dict[str, Any]) -> ScenarioDefinition:
    config = config_from_mapping(data)
    cycle_model = data.get("cycle_model", "fixed_suction_v0_1")
    if cycle_model == "fixed_suction_v0_1":
        if "expansion_device" in data or "coupled_solver" in data:
            raise ValueError("fixed_suction_v0_1 must not specify coupled solver or expansion-device blocks")
        return ScenarioDefinition(config=config, cycle_model=cycle_model)
    if cycle_model != "coupled_txv_v0_2":
        raise ValueError("cycle_model must be 'fixed_suction_v0_1' or 'coupled_txv_v0_2'")

    expansion_data = dict(_required_dict(data, "expansion_device"))
    expansion_model = expansion_data.pop("model", None)
    if expansion_model != "incompressible_inlet_quadratic_orifice":
        raise ValueError("v0.2 requires expansion_device.model='incompressible_inlet_quadratic_orifice'")
    try:
        expansion_device = ExpansionDeviceConfig(**expansion_data)
        coupled_solver = CoupledSolverConfig(**_required_dict(data, "coupled_solver"))
    except TypeError as exc:
        raise ValueError(f"invalid coupled scenario field: {exc}") from exc
    expansion_device.validate()
    coupled_solver.validate()
    return ScenarioDefinition(
        config=config,
        cycle_model=cycle_model,
        expansion_device=expansion_device,
        coupled_solver=coupled_solver,
    )


def config_from_mapping(data: dict[str, Any]) -> SimulationConfig:
    _reject_unknown_keys(
        data,
        {
            "cycle_model",
            "name",
            "description",
            "system_type",
            "mode",
            "refrigerant",
            "charge_kg",
            "control",
            "compressor",
            "evaporator",
            "condenser",
            "receiver",
            "auxiliary_power",
            "inventory_uncertainty",
            "expansion_device",
            "coupled_solver",
        },
        "scenario",
    )
    try:
        evaporator_data = _required_dict(data, "evaporator")
        condenser_data = _required_dict(data, "condenser")
        _reject_unknown_keys(evaporator_data, {"ua_w_per_k", "air", "internal_volume_m3"}, "evaporator")
        _reject_unknown_keys(condenser_data, {"ua_w_per_k", "air", "internal_volume_m3"}, "condenser")
        compressor = CompressorConfig(**_required_dict(data, "compressor"))
        control = ControlConfig(**data.get("control", {}))
        evaporator = EvaporatorConfig(
            ua_w_per_k=evaporator_data["ua_w_per_k"],
            air=AirSideConfig(**_required_dict(evaporator_data, "air")),
            internal_volume_m3=evaporator_data.get("internal_volume_m3", 0.0008),
        )
        condenser = CondenserConfig(
            ua_w_per_k=condenser_data["ua_w_per_k"],
            air=AirSideConfig(**_required_dict(condenser_data, "air")),
            internal_volume_m3=condenser_data.get("internal_volume_m3", 0.0010),
        )
        receiver = ReceiverConfig(**data.get("receiver", {}))
        auxiliary_power = AuxiliaryPowerConfig(**data.get("auxiliary_power", {}))
        inventory_uncertainty = InventoryUncertaintyConfig(**data.get("inventory_uncertainty", {}))
        config = SimulationConfig(
            compressor=compressor,
            evaporator=evaporator,
            condenser=condenser,
            receiver=receiver,
            control=control,
            auxiliary_power=auxiliary_power,
            inventory_uncertainty=inventory_uncertainty,
            system_type=data.get("system_type", "residential_ac"),
            mode=data.get("mode", "steady_state"),
            refrigerant=data.get("refrigerant", "R290"),
            charge_kg=data.get("charge_kg", 0.35),
        )
    except TypeError as exc:
        raise ValueError(f"invalid scenario field: {exc}") from exc
    except KeyError as exc:
        raise ValueError(f"missing required scenario field: {exc.args[0]}") from exc
    config.validate()
    return config


def result_to_json(result: dict[str, Any], *, indent: int | None = 2) -> str:
    return json.dumps(result, indent=indent, sort_keys=True)


def _required_dict(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data[key]
    if not isinstance(value, dict):
        raise ValueError(f"{key} must be an object")
    return value


def _reject_unknown_keys(data: dict[str, Any], allowed: set[str], label: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValueError(f"unknown {label} field(s): {', '.join(unknown)}")
