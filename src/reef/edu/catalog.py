"""UI-facing metadata: adjustable conditions and technician readings."""

from __future__ import annotations

CONDITIONS = (
    {"id": "outdoor_c", "label": "Outdoor temperature", "kind": "temperature", "min": 18.0, "max": 46.0, "step": 0.5},
    {"id": "indoor_c", "label": "Indoor (return) temperature", "kind": "temperature", "min": 20.0, "max": 32.0, "step": 0.5},
    {"id": "indoor_rh", "label": "Indoor relative humidity", "kind": "fraction", "min": 0.25, "max": 0.75, "step": 0.01},
)

CONDITION_IDS = tuple(item["id"] for item in CONDITIONS)

# group, key, label, kind. Order: gauge and line readings, then each coil
# (air, then energy moved), the compressor and refrigerant flow that drive
# it, and efficiency/diagnostic ratios. Groups pair up in the two-column view.
READINGS = (
    ("Low side", "suction_pressure_pa", "Suction pressure", "pressure"),
    ("Low side", "evaporating_c", "Evaporator saturation (dew)", "temperature"),
    ("Low side", "suction_line_c", "Suction line temperature", "temperature"),
    ("Low side", "superheat_k", "Superheat", "delta"),
    ("High side", "head_pressure_pa", "Liquid / head pressure", "pressure"),
    ("High side", "condensing_c", "Condenser saturation (bubble)", "temperature"),
    ("High side", "liquid_line_c", "Liquid line temperature", "temperature"),
    ("High side", "subcooling_k", "Subcooling", "delta"),
    ("High side", "metering_inlet_c", "Liquid temperature at metering device", "temperature"),
    ("High side", "discharge_c", "Discharge line temperature", "temperature"),
    ("Indoor coil - air", "return_air_c", "Return air", "temperature"),
    ("Indoor coil - air", "return_wet_bulb_c", "Return wet bulb", "temperature"),
    ("Indoor coil - air", "supply_air_c", "Supply air", "temperature"),
    ("Indoor coil - air", "indoor_delta_t_k", "Temperature split across coil", "delta"),
    ("Indoor coil - heat removed", "sensible_capacity_w", "Sensible enthalpy removal", "capacity"),
    ("Indoor coil - heat removed", "latent_capacity_w", "Latent enthalpy removal", "capacity"),
    ("Indoor coil - heat removed", "capacity_w", "Total enthalpy removal (capacity)", "capacity"),
    ("Indoor coil - heat removed", "sensible_heat_ratio", "Sensible heat ratio", "fraction"),
    ("Indoor coil - heat removed", "condensate_kg_s", "Condensed water", "water"),
    ("Outdoor coil", "outdoor_air_c", "Outdoor air entering", "temperature"),
    ("Outdoor coil", "condenser_leaving_air_c", "Condenser leaving air", "temperature"),
    ("Outdoor coil", "heat_rejection_w", "Enthalpy rejection (heat rejected)", "capacity"),
    ("Refrigerant distribution (share of charge)", "high_side_liquid_share", "High side - liquid", "share"),
    ("Refrigerant distribution (share of charge)", "high_side_vapor_share", "High side - vapor", "share"),
    ("Refrigerant distribution (share of charge)", "high_side_share", "High side - total", "share"),
    ("Refrigerant distribution (share of charge)", "low_side_liquid_share", "Low side - liquid", "share"),
    ("Refrigerant distribution (share of charge)", "low_side_vapor_share", "Low side - vapor", "share"),
    ("Refrigerant distribution (share of charge)", "low_side_share", "Low side - total", "share"),
    ("Compressor & refrigerant flow", "compressor_current_a", "Compressor current", "current"),
    ("Compressor & refrigerant flow", "compressor_power_w", "Compressor power", "power"),
    ("Compressor & refrigerant flow", "mass_flow_kg_s", "Refrigerant mass flow", "mass_flow"),
    ("Compressor & refrigerant flow", "compression_ratio", "Compression ratio", "ratio"),
    ("Efficiency & diagnostics", "cop", "COP, compressor only", "ratio"),
    ("Efficiency & diagnostics", "eer_compressor", "EER, compressor only (Btu/h·W)", "ratio"),
    ("Efficiency & diagnostics", "evaporator_td_k", "Evaporator TD (return - saturation)", "delta"),
    ("Efficiency & diagnostics", "condensing_over_ambient_k", "Condensing over ambient", "delta"),
)

READING_KEYS = tuple(item[1] for item in READINGS)

FLAGS = {
    "floodback": "Liquid returning to compressor",
    "flash_gas_at_metering_device": "Flash gas at metering device",
    "coil_below_freezing": "Evaporator below 32 °F (frost risk)",
    "high_pressure_trip": "Above typical high-pressure switch",
    "low_pressure_trip": "Below typical low-pressure switch",
    "high_discharge_temperature": "Discharge above 225 °F",
    "metering_device_wide_open": "TXV wide open",
    "metering_device_closed": "TXV closed",
}

CHARGE_REGIONS = (
    ("condenser_vapor", "Condenser - vapor"),
    ("condenser_two_phase", "Condenser - condensing"),
    ("condenser_liquid", "Condenser - liquid"),
    ("liquid_line", "Liquid line"),
    ("evaporator_two_phase", "Evaporator - boiling"),
    ("evaporator_vapor", "Evaporator - vapor"),
    ("suction_line", "Suction line"),
    ("compressor_and_discharge", "Compressor & discharge"),
)
