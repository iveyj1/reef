"""Declarative fault registry.

Each fault maps a severity in [0, 1] onto ``OperatingInputs`` fields and
carries the symptom signature a technician would typically expect. Signatures
are general field-diagnostic guidance (the trends usually taught for TXV and
fixed-orifice systems), not measured data; ``key`` marks the symptoms the model
is regression-tested to reproduce.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable

from .system import TXV_DESIGN, OperatingInputs

UP, DOWN, FLAT, VARIES = "up", "down", "flat", "varies"

SIGNATURE_READINGS = (
    "suction_pressure_pa",
    "head_pressure_pa",
    "superheat_k",
    "subcooling_k",
    "discharge_c",
    "indoor_delta_t_k",
    "compressor_current_a",
    "capacity_w",
)


@dataclass(frozen=True)
class Fault:
    id: str
    label: str
    category: str
    description: str
    severity_meaning: str
    apply: Callable[[OperatingInputs, float], OperatingInputs]
    signature: dict[str, str]
    key: tuple[str, ...]
    device_overrides: dict[str, dict[str, str]] = field(default_factory=dict)
    devices: tuple[str, ...] = ("txv", "piston")

    def signature_for(self, device: str) -> dict[str, str]:
        return {**self.signature, **self.device_overrides.get(device, {})}


def _scale(name: str, factor_at_full: float) -> Callable[[OperatingInputs, float], OperatingInputs]:
    def apply(inputs: OperatingInputs, severity: float) -> OperatingInputs:
        current = getattr(inputs, name)
        return replace(inputs, **{name: current * (1.0 - (1.0 - factor_at_full) * severity)})

    return apply


def _add(name: str, amount_at_full: float) -> Callable[[OperatingInputs, float], OperatingInputs]:
    def apply(inputs: OperatingInputs, severity: float) -> OperatingInputs:
        return replace(inputs, **{name: getattr(inputs, name) + amount_at_full * severity})

    return apply


def _limit_txv_opening(inputs: OperatingInputs, severity: float) -> OperatingInputs:
    # Starts at the design opening so the fault engages continuously from zero.
    limit = TXV_DESIGN.txv_design_opening * (1.0 - 0.9 * severity)
    return replace(inputs, txv_max_opening=min(inputs.txv_max_opening, limit))


def _chain(*steps: Callable[[OperatingInputs, float], OperatingInputs]):
    def apply(inputs: OperatingInputs, severity: float) -> OperatingInputs:
        for step in steps:
            inputs = step(inputs, severity)
        return inputs

    return apply


FAULTS: tuple[Fault, ...] = (
    Fault(
        "undercharge",
        "Undercharge (leak)",
        "refrigerant",
        "Refrigerant has leaked out. The condenser holds less liquid, subcooling falls, and eventually flash gas reaches the metering device and starves the evaporator.",
        "100 % = 40 % of nominal charge lost",
        _add("charge_fraction", -0.40),
        {"suction_pressure_pa": DOWN, "head_pressure_pa": DOWN, "superheat_k": UP, "subcooling_k": DOWN, "discharge_c": UP, "indoor_delta_t_k": DOWN, "compressor_current_a": DOWN, "capacity_w": DOWN},
        ("suction_pressure_pa", "head_pressure_pa", "superheat_k", "subcooling_k", "capacity_w"),
    ),
    Fault(
        "overcharge",
        "Overcharge",
        "refrigerant",
        "Too much refrigerant. Extra liquid backs up in the condenser, reducing condensing surface and raising head pressure and subcooling.",
        "100 % = 30 % above nominal charge",
        _add("charge_fraction", 0.30),
        {"suction_pressure_pa": UP, "head_pressure_pa": UP, "superheat_k": DOWN, "subcooling_k": UP, "discharge_c": VARIES, "indoor_delta_t_k": VARIES, "compressor_current_a": UP, "capacity_w": VARIES},
        ("head_pressure_pa", "subcooling_k", "compressor_current_a"),
        {"txv": {"superheat_k": FLAT, "suction_pressure_pa": VARIES}},
    ),
    Fault(
        "dirty_condenser",
        "Dirty condenser coil",
        "airflow",
        "Debris on the outdoor coil reduces airflow and heat transfer. Head pressure rises until the coil can reject the heat.",
        "100 % = 60 % airflow and 30 % heat-transfer loss",
        _chain(_scale("outdoor_airflow_fraction", 0.4), _scale("condenser_ua_fraction", 0.7)),
        {"suction_pressure_pa": UP, "head_pressure_pa": UP, "superheat_k": DOWN, "subcooling_k": VARIES, "discharge_c": UP, "indoor_delta_t_k": DOWN, "compressor_current_a": UP, "capacity_w": DOWN},
        ("head_pressure_pa", "discharge_c", "compressor_current_a", "capacity_w"),
        {"txv": {"superheat_k": FLAT}},
    ),
    Fault(
        "outdoor_fan_failure",
        "Outdoor fan failing",
        "airflow",
        "Weak or failing condenser fan motor. Similar to a dirty condenser but can go much further.",
        "100 % = 75 % of outdoor airflow lost",
        _scale("outdoor_airflow_fraction", 0.25),
        {"suction_pressure_pa": UP, "head_pressure_pa": UP, "superheat_k": DOWN, "subcooling_k": VARIES, "discharge_c": UP, "indoor_delta_t_k": DOWN, "compressor_current_a": UP, "capacity_w": DOWN},
        ("head_pressure_pa", "discharge_c", "compressor_current_a"),
        {"txv": {"superheat_k": FLAT}},
    ),
    Fault(
        "low_indoor_airflow",
        "Low indoor airflow (dirty filter)",
        "airflow",
        "Restricted return or filter. Less heat reaches the evaporator, so suction pressure drops and the temperature split across the coil widens.",
        "100 % = 60 % of indoor airflow lost",
        _scale("indoor_airflow_fraction", 0.4),
        {"suction_pressure_pa": DOWN, "head_pressure_pa": DOWN, "superheat_k": DOWN, "subcooling_k": UP, "discharge_c": VARIES, "indoor_delta_t_k": UP, "compressor_current_a": DOWN, "capacity_w": DOWN},
        ("suction_pressure_pa", "indoor_delta_t_k", "capacity_w"),
        {"txv": {"superheat_k": FLAT}, "piston": {"subcooling_k": VARIES}},
    ),
    Fault(
        "dirty_evaporator",
        "Dirty evaporator coil",
        "airflow",
        "Fouled indoor coil: lower heat transfer and some airflow loss.",
        "100 % = 50 % heat-transfer and 30 % airflow loss",
        _chain(_scale("evaporator_ua_fraction", 0.5), _scale("indoor_airflow_fraction", 0.7)),
        {"suction_pressure_pa": DOWN, "head_pressure_pa": DOWN, "superheat_k": DOWN, "subcooling_k": UP, "discharge_c": VARIES, "indoor_delta_t_k": VARIES, "compressor_current_a": DOWN, "capacity_w": DOWN},
        ("suction_pressure_pa", "capacity_w"),
        {"txv": {"superheat_k": FLAT}, "piston": {"subcooling_k": VARIES}},
    ),
    Fault(
        "liquid_line_restriction",
        "Liquid-line restriction",
        "restriction",
        "Plugged filter drier or kinked liquid line. Pressure drops across the restriction, the liquid flashes, and the evaporator is starved while liquid stacks up in the condenser.",
        "100 % = 1000 kPa (145 psi) drop at design flow",
        _add("liquid_line_restriction_kpa", 1000.0),
        {"suction_pressure_pa": DOWN, "head_pressure_pa": VARIES, "superheat_k": UP, "subcooling_k": UP, "discharge_c": UP, "indoor_delta_t_k": DOWN, "compressor_current_a": DOWN, "capacity_w": DOWN},
        ("suction_pressure_pa", "superheat_k", "subcooling_k", "capacity_w"),
    ),
    Fault(
        "noncondensables",
        "Non-condensables (air in system)",
        "refrigerant",
        "Air trapped in the condenser adds its own pressure and blankets tubes. Head pressure reads high for the liquid temperature.",
        "100 % = 250 kPa (36 psi) of air partial pressure",
        _add("noncondensable_kpa", 250.0),
        {"suction_pressure_pa": UP, "head_pressure_pa": UP, "superheat_k": VARIES, "subcooling_k": UP, "discharge_c": UP, "indoor_delta_t_k": DOWN, "compressor_current_a": UP, "capacity_w": DOWN},
        ("head_pressure_pa", "subcooling_k", "compressor_current_a"),
    ),
    Fault(
        "compressor_valve_leak",
        "Inefficient compressor (valve leak)",
        "compressor",
        "Internal leakage from discharge back to suction. The compressor pumps less refrigerant: suction rises, head falls, amps drop.",
        "100 % = 50 % pumping capacity lost",
        _scale("compressor_volumetric_multiplier", 0.5),
        {"suction_pressure_pa": UP, "head_pressure_pa": DOWN, "superheat_k": VARIES, "subcooling_k": DOWN, "discharge_c": VARIES, "indoor_delta_t_k": DOWN, "compressor_current_a": DOWN, "capacity_w": DOWN},
        ("suction_pressure_pa", "head_pressure_pa", "compressor_current_a", "capacity_w"),
    ),
    Fault(
        "txv_bulb_lost_charge",
        "TXV power-head failure",
        "metering",
        "The TXV sensing bulb has lost its charge so the valve can no longer open properly. The evaporator is starved even though there is plenty of liquid.",
        "100 % = valve cannot open past 7 %",
        _limit_txv_opening,
        {"suction_pressure_pa": DOWN, "head_pressure_pa": DOWN, "superheat_k": UP, "subcooling_k": UP, "discharge_c": UP, "indoor_delta_t_k": DOWN, "compressor_current_a": DOWN, "capacity_w": DOWN},
        ("suction_pressure_pa", "superheat_k", "subcooling_k", "capacity_w"),
        devices=("txv",),
    ),
    Fault(
        "txv_bulb_loose",
        "TXV bulb loose / uninsulated",
        "metering",
        "The bulb reads warmer than the suction line, so the valve overfeeds. Superheat drops and liquid may return to the compressor.",
        "100 % = bulb reads 8 K (14 F) warm",
        _add("txv_bulb_offset_k", 8.0),
        {"suction_pressure_pa": UP, "head_pressure_pa": VARIES, "superheat_k": DOWN, "subcooling_k": DOWN, "discharge_c": DOWN, "indoor_delta_t_k": VARIES, "compressor_current_a": VARIES, "capacity_w": VARIES},
        ("suction_pressure_pa", "superheat_k", "subcooling_k"),
        devices=("txv",),
    ),
)

FAULTS_BY_ID = {fault.id: fault for fault in FAULTS}


def apply_faults(inputs: OperatingInputs, severities: dict[str, float], device: str) -> OperatingInputs:
    for fault_id, severity in severities.items():
        fault = FAULTS_BY_ID.get(fault_id)
        if fault is None:
            raise ValueError(f"unknown fault: {fault_id}")
        if not 0.0 <= severity <= 1.0:
            raise ValueError(f"fault severity for {fault_id} must be in [0, 1]")
        if device not in fault.devices:
            if severity > 0:
                raise ValueError(f"fault {fault_id} does not apply to a {device} system")
            continue
        if severity > 0:
            inputs = fault.apply(inputs, severity)
    return inputs


def fault_catalog(device: str | None = None) -> list[dict[str, object]]:
    return [
        {
            "id": fault.id,
            "label": fault.label,
            "category": fault.category,
            "description": fault.description,
            "severity_meaning": fault.severity_meaning,
            "devices": list(fault.devices),
            "signature": {d: fault.signature_for(d) for d in fault.devices},
            "key_symptoms": list(fault.key),
        }
        for fault in FAULTS
        if device is None or device in fault.devices
    ]
