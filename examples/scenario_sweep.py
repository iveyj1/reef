"""Steady-state what-if sweep; independent points, not a time series."""

from reef import (
    CoolPropBackend,
    FaultDefinition,
    SweepAxis,
    load_scenario_json,
    run_sweep,
)

scenario = load_scenario_json("examples/coupled_v0_2.json")
sweep = run_sweep(
    scenario,
    CoolPropBackend(),
    [SweepAxis("condenser.air.inlet_dry_bulb_c", (30.0, 35.0, 40.0, 45.0))],
    faults=[FaultDefinition("condenser_airflow_remaining_fraction", 0.7)],
)

print("outdoor_c,status,capacity_w,power_w,cop,condensing_c")
for point in sweep.points:
    outdoor = point.coordinates["condenser.air.inlet_dry_bulb_c"]
    if not point.success:
        print(f"{outdoor:.1f},FAILED,{point.error_type}: {point.error_message}")
        continue
    assert point.result is not None
    performance = point.result["performance"]
    print(
        f"{outdoor:.1f},OK,{performance['cooling_capacity_w']:.1f},"
        f"{performance['compressor_electrical_power_w']:.1f},"
        f"{performance['compressor_cop_cooling']:.3f},"
        f"{performance['condensing_temperature_c']:.2f}"
    )
