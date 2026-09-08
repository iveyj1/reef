from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .config import SimulationConfig
from .errors import SimulationError
from .properties import RefrigerantBackend, RefrigerantState


@dataclass(frozen=True)
class InventoryEstimate:
    evaporator_liquid_kg: float
    evaporator_vapor_kg: float
    condenser_liquid_kg: float
    condenser_vapor_kg: float
    receiver_liquid_kg: float
    receiver_capacity_kg: float
    total_estimated_modeled_inventory_kg: float
    configured_charge_kg: float
    nominal_unallocated_charge_after_receiver_kg: float
    charge_assessment: dict[str, Any]
    regions: dict[str, dict[str, dict[str, float | None]]]
    approximate: bool = True
    model: str = "duty_weighted_regions_homogeneous_equilibrium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "approximate": self.approximate,
            "model": self.model,
            "evaporator_liquid_kg": self.evaporator_liquid_kg,
            "evaporator_vapor_kg": self.evaporator_vapor_kg,
            "condenser_liquid_kg": self.condenser_liquid_kg,
            "condenser_vapor_kg": self.condenser_vapor_kg,
            "receiver_liquid_kg": self.receiver_liquid_kg,
            "receiver_capacity_kg": self.receiver_capacity_kg,
            "total_estimated_modeled_inventory_kg": self.total_estimated_modeled_inventory_kg,
            "configured_charge_kg": self.configured_charge_kg,
            "nominal_unallocated_charge_after_receiver_kg": self.nominal_unallocated_charge_after_receiver_kg,
            "charge_assessment": self.charge_assessment,
            "regions": self.regions,
        }


def estimate_inventory(
    config: SimulationConfig,
    backend: RefrigerantBackend,
    suction: RefrigerantState,
    discharge: RefrigerantState,
    condenser_outlet: RefrigerantState,
    expansion_outlet: RefrigerantState,
) -> InventoryEstimate:
    evap_sat_vapor = backend.state_pq(suction.pressure_pa, 1.0)
    evaporator_duties = {
        "two_phase": max(0.0, evap_sat_vapor.enthalpy_j_per_kg - expansion_outlet.enthalpy_j_per_kg),
        "superheat": max(0.0, suction.enthalpy_j_per_kg - evap_sat_vapor.enthalpy_j_per_kg),
    }
    evaporator_regions = _duty_weighted_regions(
        backend,
        suction.pressure_pa,
        config.evaporator.internal_volume_m3,
        evaporator_duties,
        {
            "two_phase": (expansion_outlet.enthalpy_j_per_kg, evap_sat_vapor.enthalpy_j_per_kg),
            "superheat": (evap_sat_vapor.enthalpy_j_per_kg, suction.enthalpy_j_per_kg),
        },
    )

    cond_sat_vapor = backend.state_pq(discharge.pressure_pa, 1.0)
    cond_sat_liquid = backend.state_pq(discharge.pressure_pa, 0.0)
    condenser_duties = {
        "desuperheat": max(0.0, discharge.enthalpy_j_per_kg - cond_sat_vapor.enthalpy_j_per_kg),
        "two_phase": max(0.0, cond_sat_vapor.enthalpy_j_per_kg - cond_sat_liquid.enthalpy_j_per_kg),
        "subcool": max(0.0, cond_sat_liquid.enthalpy_j_per_kg - condenser_outlet.enthalpy_j_per_kg),
    }
    condenser_regions = _duty_weighted_regions(
        backend,
        discharge.pressure_pa,
        config.condenser.internal_volume_m3,
        condenser_duties,
        {
            "desuperheat": (cond_sat_vapor.enthalpy_j_per_kg, discharge.enthalpy_j_per_kg),
            "two_phase": (cond_sat_liquid.enthalpy_j_per_kg, cond_sat_vapor.enthalpy_j_per_kg),
            "subcool": (condenser_outlet.enthalpy_j_per_kg, cond_sat_liquid.enthalpy_j_per_kg),
        },
    )

    evap_liquid, evap_vapor = _sum_phase_inventory(evaporator_regions)
    condenser_liquid, condenser_vapor = _sum_phase_inventory(condenser_regions)
    heat_exchanger_inventory = evap_liquid + evap_vapor + condenser_liquid + condenser_vapor
    unassigned_charge = config.charge_kg - heat_exchanger_inventory
    receiver_capacity = config.receiver.volume_m3 * condenser_outlet.density_kg_per_m3
    receiver_liquid = min(max(0.0, unassigned_charge), receiver_capacity)
    total_modeled = heat_exchanger_inventory + receiver_liquid
    minimum_vapor_density = min(
        evap_sat_vapor.density_kg_per_m3,
        cond_sat_vapor.density_kg_per_m3,
        suction.density_kg_per_m3,
        discharge.density_kg_per_m3,
    )
    maximum_liquid_density = max(
        backend.state_pq(suction.pressure_pa, 0.0).density_kg_per_m3,
        cond_sat_liquid.density_kg_per_m3,
        condenser_outlet.density_kg_per_m3,
    )
    assessment = _charge_assessment(
        config,
        heat_exchanger_inventory_kg=heat_exchanger_inventory,
        receiver_capacity_kg=receiver_capacity,
        minimum_vapor_density_kg_per_m3=minimum_vapor_density,
        maximum_liquid_density_kg_per_m3=maximum_liquid_density,
    )
    return InventoryEstimate(
        evaporator_liquid_kg=evap_liquid,
        evaporator_vapor_kg=evap_vapor,
        condenser_liquid_kg=condenser_liquid,
        condenser_vapor_kg=condenser_vapor,
        receiver_liquid_kg=receiver_liquid,
        receiver_capacity_kg=receiver_capacity,
        total_estimated_modeled_inventory_kg=total_modeled,
        configured_charge_kg=config.charge_kg,
        nominal_unallocated_charge_after_receiver_kg=config.charge_kg - total_modeled,
        charge_assessment=assessment,
        regions={"evaporator": evaporator_regions, "condenser": condenser_regions},
    )


def _charge_assessment(
    config: SimulationConfig,
    *,
    heat_exchanger_inventory_kg: float,
    receiver_capacity_kg: float,
    minimum_vapor_density_kg_per_m3: float,
    maximum_liquid_density_kg_per_m3: float,
) -> dict[str, Any]:
    uncertainty = config.inventory_uncertainty
    reasons = []
    if uncertainty.modeled_relative_uncertainty is None:
        reasons.append("modeled_relative_uncertainty is unknown")
    if uncertainty.unmodeled_refrigerant_volume_m3 is None:
        reasons.append("unmodeled_refrigerant_volume_m3 is unknown")
    if reasons:
        return {
            "classification": "indeterminate",
            "diagnoses_actual_undercharge_or_overcharge": False,
            "reasons": reasons,
            "compatible_charge_minimum_kg": None,
            "compatible_charge_maximum_kg": None,
        }

    assert uncertainty.modeled_relative_uncertainty is not None
    assert uncertainty.unmodeled_refrigerant_volume_m3 is not None
    relative = uncertainty.modeled_relative_uncertainty
    unmodeled_volume = uncertainty.unmodeled_refrigerant_volume_m3
    minimum = max(0.0, heat_exchanger_inventory_kg * (1.0 - relative)) + unmodeled_volume * minimum_vapor_density_kg_per_m3
    maximum = heat_exchanger_inventory_kg * (1.0 + relative) + unmodeled_volume * maximum_liquid_density_kg_per_m3 + receiver_capacity_kg
    if config.charge_kg < minimum:
        classification = "below_estimated_compatible_range"
    elif config.charge_kg > maximum:
        classification = "above_estimated_compatible_range"
    else:
        classification = "within_uncertain_compatible_range"
    return {
        "classification": classification,
        "diagnoses_actual_undercharge_or_overcharge": False,
        "reasons": ["bounds depend on user-supplied uncertainty and omitted-volume estimate"],
        "compatible_charge_minimum_kg": minimum,
        "compatible_charge_maximum_kg": maximum,
        "modeled_relative_uncertainty": relative,
        "unmodeled_refrigerant_volume_m3": unmodeled_volume,
        "unmodeled_density_bounds_kg_per_m3": [minimum_vapor_density_kg_per_m3, maximum_liquid_density_kg_per_m3],
    }


def _duty_weighted_regions(
    backend: RefrigerantBackend,
    pressure_pa: float,
    total_volume_m3: float,
    duties: dict[str, float],
    enthalpy_bounds: dict[str, tuple[float, float]],
) -> dict[str, dict[str, float | None]]:
    total_duty = sum(duties.values())
    if total_duty <= 0:
        raise SimulationError("component enthalpy duty must be positive for inventory estimation")
    regions: dict[str, dict[str, float | None]] = {}
    for name, duty in duties.items():
        volume_fraction = duty / total_duty
        low_enthalpy, high_enthalpy = enthalpy_bounds[name]
        midpoint = backend.state_ph(pressure_pa, 0.5 * (low_enthalpy + high_enthalpy))
        mass = total_volume_m3 * volume_fraction * midpoint.density_kg_per_m3
        quality = midpoint.quality
        vapor_fraction = quality if quality is not None else (1.0 if midpoint.phase == "vapor" else 0.0)
        regions[name] = {
            "volume_fraction": volume_fraction,
            "density_kg_per_m3": midpoint.density_kg_per_m3,
            "quality": quality,
            "liquid_kg": mass * (1.0 - vapor_fraction),
            "vapor_kg": mass * vapor_fraction,
        }
    return regions


def _sum_phase_inventory(regions: dict[str, dict[str, float | None]]) -> tuple[float, float]:
    liquid = sum(float(region["liquid_kg"] or 0.0) for region in regions.values())
    vapor = sum(float(region["vapor_kg"] or 0.0) for region in regions.values())
    return liquid, vapor
