from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .properties import RefrigerantBackend


@dataclass(frozen=True)
class EngineeringLimitAssessment:
    code: str
    label: str
    state: str
    observed_value: float | str | None
    observed_unit: str | None
    limit: str | None
    basis: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def assess_engineering_limits(
    result: dict[str, Any],
    backend: RefrigerantBackend,
) -> tuple[EngineeringLimitAssessment, ...]:
    performance = result.get("performance", {})
    status = result.get("status", {})
    air = result.get("air", {})
    diagnostics = result.get("diagnostics", {})
    state_points = result.get("state_points", {})

    evaporator_pressure = performance.get("evaporator_pressure_pa")
    condenser_pressure = performance.get("condenser_pressure_pa")
    pressure_ratio = (
        condenser_pressure / evaporator_pressure
        if isinstance(evaporator_pressure, (int, float))
        and isinstance(condenser_pressure, (int, float))
        and evaporator_pressure > 0
        else None
    )
    discharge_temperature = state_points.get("compressor_outlet", {}).get("temperature_c")
    txv_regime = status.get("txv_regime")
    apparatus_dewpoint = air.get("evaporator", {}).get("apparatus_dewpoint_c")
    superheat = performance.get("superheat_k")
    condensing_temperature = performance.get("condensing_temperature_c")
    maximum_saturation_c = backend.maximum_saturation_temperature() - 273.15
    critical_margin = (
        maximum_saturation_c - condensing_temperature
        if isinstance(condensing_temperature, (int, float))
        else None
    )
    condenser_residual = diagnostics.get("condenser_energy_residual_w")

    return (
        EngineeringLimitAssessment(
            "pressure_ratio_limit",
            "Compressor pressure ratio",
            "not_assessed",
            pressure_ratio,
            "ratio",
            None,
            "No compressor manufacturer pressure-ratio limit is configured.",
        ),
        EngineeringLimitAssessment(
            "discharge_temperature_limit",
            "Compressor discharge temperature",
            "not_assessed",
            discharge_temperature,
            "°C",
            None,
            "No compressor manufacturer discharge-temperature limit is configured.",
        ),
        EngineeringLimitAssessment(
            "critical_property_margin",
            "Condensing margin to backend saturation limit",
            "warning" if critical_margin is not None and critical_margin <= 0 else "within_model_boundary",
            critical_margin,
            "K",
            "> 0 K",
            "Compared with the property backend maximum saturation temperature; no early-warning margin is assumed.",
        ),
        EngineeringLimitAssessment(
            "minimum_superheat",
            "Positive suction superheat",
            "warning" if isinstance(superheat, (int, float)) and superheat <= 0 else "within_model_boundary",
            superheat,
            "K",
            "> 0 K",
            "Nonpositive superheat reaches the saturated/suction liquid-risk boundary; no equipment-specific margin is assumed.",
        ),
        EngineeringLimitAssessment(
            "txv_saturation",
            "TXV regulating authority",
            "warning" if txv_regime not in (None, "regulating") else "within_model_boundary",
            txv_regime,
            None,
            "regulating",
            "The coupled solver directly reports minimum- or maximum-opening saturation.",
        ),
        EngineeringLimitAssessment(
            "possible_coil_freezing",
            "Possible evaporator surface freezing",
            "warning"
            if isinstance(apparatus_dewpoint, (int, float)) and apparatus_dewpoint <= 0
            else "within_model_boundary",
            apparatus_dewpoint,
            "°C",
            "> 0 °C",
            "Apparatus dewpoint is compared with the 0 °C water freezing point; local frost behavior is not modeled.",
        ),
        EngineeringLimitAssessment(
            "condenser_rejection_closure",
            "Condenser energy closure",
            "information",
            condenser_residual,
            "W",
            None,
            "Solver residual only; conservation closure is not equipment validation.",
        ),
    )
