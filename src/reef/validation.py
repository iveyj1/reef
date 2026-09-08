from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ValidationFixtureError(ValueError):
    pass


def load_validation_fixture(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        fixture = json.load(handle)
    if not isinstance(fixture, dict) or not isinstance(fixture.get("expected_ranges"), dict):
        raise ValidationFixtureError("validation fixture must contain expected_ranges")
    return fixture


def compare_to_envelope(result: dict[str, Any], fixture: dict[str, Any]) -> dict[str, Any]:
    """Compare outputs to a screening envelope without claiming validation."""
    performance = result["performance"]
    evaporator_air = result["air"]["evaporator"]
    condenser_air = result["air"]["condenser"]
    actual = {
        "cooling_capacity_w": performance["cooling_capacity_w"],
        "compressor_electrical_power_w": performance["compressor_electrical_power_w"],
        "compressor_cop_cooling": performance["compressor_cop_cooling"],
        "whole_unit_eer_w_per_w": performance["whole_unit_eer_w_per_w"],
        "evaporating_temperature_c": performance["evaporating_temperature_c"],
        "condensing_temperature_c": performance["condensing_temperature_c"],
        "evaporator_air_delta_t_k": evaporator_air["inlet"]["dry_bulb_c"] - evaporator_air["outlet"]["dry_bulb_c"],
        "condenser_air_delta_t_k": condenser_air["outlet"]["dry_bulb_c"] - condenser_air["inlet"]["dry_bulb_c"],
        "compressor_discharge_temperature_c": result["state_points"]["compressor_outlet"]["temperature_c"],
        "evaporator_air_outlet_dry_bulb_c": evaporator_air["outlet"]["dry_bulb_c"],
    }
    comparisons = {}
    for name, bounds in fixture["expected_ranges"].items():
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise ValidationFixtureError(f"expected range for {name} must be [minimum, maximum]")
        value = actual[name]
        comparisons[name] = {
            "actual": value,
            "minimum": bounds[0],
            "maximum": bounds[1],
            "within_range": value is not None and bounds[0] <= value <= bounds[1],
            "available": value is not None,
        }

    validated_backend = result.get("status", {}).get("backend") == "coolprop"
    return {
        "fixture": fixture.get("name"),
        "fixture_status": fixture.get("status", "unspecified"),
        "applicability": fixture.get("applicability", "unspecified"),
        "comparison_type": "order_of_magnitude_screening",
        "all_within_range": all(item["within_range"] for item in comparisons.values()),
        "validation_claim_allowed": False,
        "engineering_comparison_ready": validated_backend,
        "readiness_reason": (
            "Property backend is suitable for coarse engineering comparison; fixture applicability and limitations still apply."
            if validated_backend
            else "Ideal property backend is test scaffolding and cannot support an engineering validation claim."
        ),
        "comparisons": comparisons,
    }
