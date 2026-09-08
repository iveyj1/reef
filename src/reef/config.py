from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class ControlConfig:
    evaporator_pressure_pa: float | None = None
    evaporator_saturation_temperature_c: float | None = 5.0
    superheat_k: float = 5.0
    subcooling_k: float = 3.0


@dataclass(frozen=True)
class CompressorConfig:
    speed_rev_per_s: float
    model: str = "efficiency"
    swept_volume_m3_per_rev: float | None = None
    isentropic_efficiency: float | None = None
    volumetric_efficiency: float | None = None
    motor_efficiency: float | None = None

    @property
    def displacement_rate_m3_per_s(self) -> float:
        if self.swept_volume_m3_per_rev is None:
            raise ValueError("swept volume is unavailable for this compressor model")
        return self.swept_volume_m3_per_rev * self.speed_rev_per_s


@dataclass(frozen=True)
class AuxiliaryPowerConfig:
    indoor_fan_power_w: float | None = None
    outdoor_fan_power_w: float | None = None
    controls_power_w: float | None = None

    @property
    def complete(self) -> bool:
        return self.indoor_fan_power_w is not None and self.outdoor_fan_power_w is not None and self.controls_power_w is not None

    @property
    def total_w(self) -> float | None:
        if not self.complete:
            return None
        assert self.indoor_fan_power_w is not None
        assert self.outdoor_fan_power_w is not None
        assert self.controls_power_w is not None
        return self.indoor_fan_power_w + self.outdoor_fan_power_w + self.controls_power_w


@dataclass(frozen=True)
class AirSideConfig:
    airflow_m3_per_s: float
    inlet_dry_bulb_c: float
    inlet_dewpoint_c: float | None = None


@dataclass(frozen=True)
class EvaporatorConfig:
    ua_w_per_k: float
    air: AirSideConfig
    internal_volume_m3: float = 0.0008


@dataclass(frozen=True)
class CondenserConfig:
    ua_w_per_k: float
    air: AirSideConfig
    internal_volume_m3: float = 0.0010


@dataclass(frozen=True)
class ReceiverConfig:
    volume_m3: float = 0.0003


@dataclass(frozen=True)
class InventoryUncertaintyConfig:
    modeled_relative_uncertainty: float | None = None
    unmodeled_refrigerant_volume_m3: float | None = None

    @property
    def complete(self) -> bool:
        return self.modeled_relative_uncertainty is not None and self.unmodeled_refrigerant_volume_m3 is not None


@dataclass(frozen=True)
class SimulationConfig:
    compressor: CompressorConfig
    evaporator: EvaporatorConfig
    condenser: CondenserConfig
    receiver: ReceiverConfig = ReceiverConfig()
    control: ControlConfig = ControlConfig()
    auxiliary_power: AuxiliaryPowerConfig = AuxiliaryPowerConfig()
    inventory_uncertainty: InventoryUncertaintyConfig = InventoryUncertaintyConfig()
    system_type: str = "residential_ac"
    mode: str = "steady_state"
    refrigerant: str = "R290"
    charge_kg: float = 0.35

    def validate(self) -> None:
        if self.system_type != "residential_ac":
            raise ValueError("v0.1 supports only system_type='residential_ac'")
        if self.mode != "steady_state":
            raise ValueError("v0.1 supports only mode='steady_state'")
        if self.refrigerant != "R290":
            raise ValueError("v0.1 supports only refrigerant='R290'")
        if not isfinite(self.charge_kg) or self.charge_kg < 0:
            raise ValueError("charge_kg must be finite and non-negative")
        if self.control.evaporator_pressure_pa is None and self.control.evaporator_saturation_temperature_c is None:
            raise ValueError("evaporator pressure or saturation temperature is required")
        if self.control.evaporator_pressure_pa is not None and (
            not isfinite(self.control.evaporator_pressure_pa) or self.control.evaporator_pressure_pa <= 0
        ):
            raise ValueError("evaporator_pressure_pa must be finite and positive")
        if self.control.evaporator_saturation_temperature_c is not None and (
            not isfinite(self.control.evaporator_saturation_temperature_c)
            or self.control.evaporator_saturation_temperature_c <= -273.15
        ):
            raise ValueError("evaporator saturation temperature must be finite and above absolute zero")
        if not all(isfinite(value) and value >= 0 for value in (self.control.superheat_k, self.control.subcooling_k)):
            raise ValueError("superheat_k and subcooling_k must be finite and non-negative")
        c = self.compressor
        if c.model not in {"efficiency", "map"}:
            raise ValueError("compressor model must be 'efficiency' or 'map'")
        if not isfinite(c.speed_rev_per_s) or c.speed_rev_per_s <= 0:
            raise ValueError("compressor speed must be finite and positive")
        if c.swept_volume_m3_per_rev is not None and (
            not isfinite(c.swept_volume_m3_per_rev) or c.swept_volume_m3_per_rev <= 0
        ):
            raise ValueError("compressor swept volume must be finite and positive when provided")
        if c.model == "efficiency":
            if c.swept_volume_m3_per_rev is None:
                raise ValueError("efficiency compressor model requires swept volume")
            for name, value in (
                ("isentropic_efficiency", c.isentropic_efficiency),
                ("volumetric_efficiency", c.volumetric_efficiency),
                ("motor_efficiency", c.motor_efficiency),
            ):
                if value is None or not isfinite(value) or not 0 < value <= 1:
                    raise ValueError(f"efficiency compressor model requires finite {name} in (0, 1]")
        elif any(value is not None for value in (c.isentropic_efficiency, c.volumetric_efficiency, c.motor_efficiency)):
            raise ValueError("map compressor model must not specify efficiency parameters")
        for label, hx in (("evaporator", self.evaporator), ("condenser", self.condenser)):
            if not isfinite(hx.ua_w_per_k) or hx.ua_w_per_k <= 0:
                raise ValueError(f"{label} UA must be finite and positive")
            if not isfinite(hx.air.airflow_m3_per_s) or hx.air.airflow_m3_per_s <= 0:
                raise ValueError(f"{label} airflow must be finite and positive")
            if not isfinite(hx.air.inlet_dry_bulb_c) or hx.air.inlet_dry_bulb_c <= -273.15:
                raise ValueError(f"{label} inlet dry bulb must be finite and above absolute zero")
            dewpoint = hx.air.inlet_dewpoint_c
            if dewpoint is not None and (
                not isfinite(dewpoint) or dewpoint <= -273.15 or dewpoint > hx.air.inlet_dry_bulb_c
            ):
                raise ValueError(f"{label} inlet dewpoint must be finite, above absolute zero, and no greater than dry bulb")
            if not isfinite(hx.internal_volume_m3) or hx.internal_volume_m3 < 0:
                raise ValueError(f"{label} internal volume must be finite and non-negative")
        if self.evaporator.air.inlet_dewpoint_c is None:
            raise ValueError("evaporator inlet dewpoint is required")
        if not isfinite(self.receiver.volume_m3) or self.receiver.volume_m3 < 0:
            raise ValueError("receiver volume must be finite and non-negative")
        uncertainty = self.inventory_uncertainty
        if uncertainty.modeled_relative_uncertainty is not None and (
            not isfinite(uncertainty.modeled_relative_uncertainty)
            or not 0 <= uncertainty.modeled_relative_uncertainty <= 1
        ):
            raise ValueError("modeled_relative_uncertainty must be finite and in [0, 1]")
        if uncertainty.unmodeled_refrigerant_volume_m3 is not None and (
            not isfinite(uncertainty.unmodeled_refrigerant_volume_m3)
            or uncertainty.unmodeled_refrigerant_volume_m3 < 0
        ):
            raise ValueError("unmodeled_refrigerant_volume_m3 must be finite and non-negative")
        for name, value in (
            ("indoor_fan_power_w", self.auxiliary_power.indoor_fan_power_w),
            ("outdoor_fan_power_w", self.auxiliary_power.outdoor_fan_power_w),
            ("controls_power_w", self.auxiliary_power.controls_power_w),
        ):
            if value is not None and (not isfinite(value) or value < 0):
                raise ValueError(f"{name} must be finite and non-negative when provided")
