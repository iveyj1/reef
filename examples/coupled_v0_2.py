"""Experimental coupled v0.2 regulating-TXV demonstration."""

from reef import (
    CoolPropBackend,
    CoupledSolverConfig,
    ExpansionDeviceConfig,
    IncompressibleOrificeExpansionDevice,
    load_config_json,
    solve_residential_ac_coupled,
)

config = load_config_json("examples/nominal_v0_1.json")
backend = CoolPropBackend(config.refrigerant)

# Demonstration assumption only; not manufacturer or validation data.
valve = IncompressibleOrificeExpansionDevice(
    ExpansionDeviceConfig(maximum_effective_area_m2=1.0e-6)
)
solver_config = CoupledSolverConfig(
    minimum_evaporating_temperature_c=-25.0,
    maximum_evaporating_temperature_c=20.0,
)
result = solve_residential_ac_coupled(config, backend, valve, solver_config)

performance = result["performance"]
diagnostics = result["diagnostics"]
print(f"Evaporating temperature: {performance['evaporating_temperature_c']:.3f} C")
print(f"Condensing temperature: {performance['condensing_temperature_c']:.3f} C")
print(f"Cooling capacity: {performance['cooling_capacity_w']:.1f} W")
print(f"Valve opening: {performance['expansion_device_opening_fraction']:.4f}")
print(f"Maximum scaled residual: {diagnostics['coupled_scaled_residual_max_abs']:.3e}")
