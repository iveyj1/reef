"""Educational split-system definition and operating inputs.

The system is a nominal 3-ton (10.5 kW) R-410A residential split air
conditioner without a receiver. Geometry and component values are
representative, not taken from one product. See ``fidelity.json``.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from math import isfinite

METERING_DEVICES = ("txv", "piston")


@dataclass(frozen=True)
class SystemDesign:
    metering_device: str = "txv"
    refrigerant: str = "R410A"
    # Compressor (fixed speed scroll, efficiency model with clearance term)
    displacement_m3_per_s: float = 0.00180  # ~31 cm3/rev at 3500 rpm
    clearance_fraction: float = 0.04
    polytropic_exponent: float = 1.10
    volumetric_leak_factor: float = 0.98
    isentropic_efficiency: float = 0.70
    motor_efficiency: float = 0.90
    supply_voltage_v: float = 230.0
    power_factor: float = 0.92
    # Heat exchangers (overall UA at design airflow)
    evaporator_ua_w_per_k: float = 700.0
    condenser_ua_w_per_k: float = 2000.0
    evaporator_volume_m3: float = 0.0020
    condenser_volume_m3: float = 0.0045
    # Relative conductance per unit area of single-phase zones vs two-phase
    vapor_zone_conductance_factor: float = 0.6
    liquid_zone_conductance_factor: float = 0.8
    # Air flows at design (1200 cfm indoor, 3000 cfm outdoor)
    indoor_airflow_m3_per_s: float = 0.566
    outdoor_airflow_m3_per_s: float = 1.42
    # Interconnecting volumes (15 ft line set, 3/8" liquid, 7/8" suction)
    liquid_line_volume_m3: float = 0.00022
    suction_line_volume_m3: float = 0.00143
    discharge_line_volume_m3: float = 0.00010
    compressor_shell_gas_volume_m3: float = 0.0010
    # Metering
    txv_proportional_band_k: float = 4.0
    txv_design_opening: float = 0.7  # valve selected close to nominal capacity
    # Design (installation) point used to size the metering device and charge
    design_outdoor_c: float = 35.0
    design_indoor_c: float = 26.7
    design_indoor_rh: float = 0.51  # ~19.4 C (67 F) wet bulb
    design_superheat_k: float = 5.6  # 10 F
    design_subcooling_k: float = 5.6  # 10 F

    def validate(self) -> None:
        if self.metering_device not in METERING_DEVICES:
            raise ValueError(f"metering_device must be one of {METERING_DEVICES}")
        for item in fields(self):
            value = getattr(self, item.name)
            if isinstance(value, float) and (not isfinite(value) or value <= 0):
                raise ValueError(f"{item.name} must be finite and positive")


PISTON_DESIGN = SystemDesign(metering_device="piston", design_superheat_k=6.7, design_subcooling_k=4.4)
TXV_DESIGN = SystemDesign()


@dataclass(frozen=True)
class Calibration:
    """Values fixed at installation: metering size and charge."""

    nominal_charge_kg: float
    metering_area_m2: float
    design_mass_flow_kg_s: float
    design_evaporating_c: float
    design_condensing_c: float


@dataclass(frozen=True)
class OperatingInputs:
    """Everything that may vary at run time. Faults map onto these fields."""

    outdoor_c: float = 35.0
    indoor_c: float = 26.7
    indoor_rh: float = 0.51
    charge_fraction: float = 1.0
    indoor_airflow_fraction: float = 1.0
    outdoor_airflow_fraction: float = 1.0
    evaporator_ua_fraction: float = 1.0
    condenser_ua_fraction: float = 1.0
    compressor_volumetric_multiplier: float = 1.0
    liquid_line_restriction_kpa: float = 0.0  # pressure drop at design flow
    noncondensable_kpa: float = 0.0
    txv_bulb_offset_k: float = 0.0
    txv_max_opening: float = 1.0

    def validate(self) -> None:
        for item in fields(self):
            if not isfinite(getattr(self, item.name)):
                raise ValueError(f"{item.name} must be finite")
        if not 0.02 <= self.indoor_rh <= 1.0:
            raise ValueError("indoor relative humidity must be in [0.02, 1]")
        for name in (
            "charge_fraction",
            "indoor_airflow_fraction",
            "outdoor_airflow_fraction",
            "evaporator_ua_fraction",
            "condenser_ua_fraction",
            "compressor_volumetric_multiplier",
            "txv_max_opening",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        for name in ("liquid_line_restriction_kpa", "noncondensable_kpa"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be non-negative")

    def with_values(self, **values: float) -> "OperatingInputs":
        return replace(self, **values)


def design_inputs(design: SystemDesign) -> OperatingInputs:
    return OperatingInputs(
        outdoor_c=design.design_outdoor_c,
        indoor_c=design.design_indoor_c,
        indoor_rh=design.design_indoor_rh,
    )


INPUT_FIELDS = tuple(item.name for item in fields(OperatingInputs))
