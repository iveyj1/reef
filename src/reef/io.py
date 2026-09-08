from __future__ import annotations

import json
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


def load_config_json(path: str | Path) -> SimulationConfig:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("scenario JSON must contain an object at the top level")
    return config_from_mapping(data)


def config_from_mapping(data: dict[str, Any]) -> SimulationConfig:
    try:
        compressor = CompressorConfig(**_required_dict(data, "compressor"))
        control = ControlConfig(**data.get("control", {}))
        evaporator = EvaporatorConfig(
            ua_w_per_k=_required_dict(data, "evaporator")["ua_w_per_k"],
            air=AirSideConfig(**_required_dict(_required_dict(data, "evaporator"), "air")),
            internal_volume_m3=_required_dict(data, "evaporator").get("internal_volume_m3", 0.0008),
        )
        condenser = CondenserConfig(
            ua_w_per_k=_required_dict(data, "condenser")["ua_w_per_k"],
            air=AirSideConfig(**_required_dict(_required_dict(data, "condenser"), "air")),
            internal_volume_m3=_required_dict(data, "condenser").get("internal_volume_m3", 0.0010),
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
