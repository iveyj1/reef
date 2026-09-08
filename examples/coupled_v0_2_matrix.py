"""Experimental v0.2 CoolProp operating matrix; values are not validation data."""

from dataclasses import replace

from reef import (
    CoolPropBackend,
    CoupledSolverConfig,
    ExpansionDeviceConfig,
    IncompressibleOrificeExpansionDevice,
    load_config_json,
    solve_residential_ac_coupled,
)

base = load_config_json("examples/nominal_v0_1.json")
backend = CoolPropBackend(base.refrigerant)
valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(1.0e-6))
solver = CoupledSolverConfig(-25.0, 20.0)

print("airflow_m3_s,outdoor_c,regime,evaporating_c,condensing_c,opening,scaled_residual")
for airflow in (0.12, 0.19, 0.30):
    for outdoor_c in (30.0, 35.0, 40.0, 45.0):
        config = replace(
            base,
            evaporator=replace(
                base.evaporator,
                air=replace(base.evaporator.air, airflow_m3_per_s=airflow),
            ),
            condenser=replace(
                base.condenser,
                air=replace(base.condenser.air, inlet_dry_bulb_c=outdoor_c),
            ),
        )
        result = solve_residential_ac_coupled(config, backend, valve, solver)
        performance = result["performance"]
        print(
            f"{airflow:.2f},{outdoor_c:.1f},{result['status']['txv_regime']},"
            f"{performance['evaporating_temperature_c']:.4f},"
            f"{performance['condensing_temperature_c']:.4f},"
            f"{performance['expansion_device_opening_fraction']:.5f},"
            f"{result['diagnostics']['coupled_scaled_residual_max_abs']:.3e}"
        )
