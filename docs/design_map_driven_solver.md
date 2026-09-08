# Map-Driven Compressor Solver Design

## Problem

The Secop map supplies refrigerant mass flow, cooling capacity, and compressor electrical input, but not discharge enthalpy or compressor shell heat rejection. Condenser balance requires the energy transferred from compressor electricity into the refrigerant.

## Contract

`solve_residential_ac` may receive a validated `CompressorMap` and an explicit `map_power_to_refrigerant_fraction`.

In map mode:

- Map mass flow replaces displacement/volumetric-efficiency mass flow.
- Map electrical power replaces efficiency-model electrical power.
- Refrigerant enthalpy rise is `fraction * electrical_power / mass_flow`.
- Remaining electrical power is reported as compressor shell heat loss.
- Map cooling capacity is reported as an independent rating-point diagnostic, not forced into the cycle balance.
- Condensing temperature remains solved iteratively and therefore must remain inside the map.
- Refrigerant, speed, suction rating convention, and subcooling must match exactly.

The power-to-refrigerant fraction has no default in map mode. Missing or out-of-range values fail closed. This avoids silently assuming that all compressor electrical input reaches the refrigerant, especially because the Secop rating specifies forced shell cooling.

## Efficiency mode

Existing displacement/efficiency behavior remains unchanged. It reports shaft/refrigerant power and derives electrical input from motor efficiency.

## Failure modes

- Missing shell-energy fraction in map mode.
- Condenser iteration outside map boundaries.
- Rating return-gas temperature or subcooling mismatch.
- Nonpositive map outputs.
- Map-reported cooling capacity inconsistent with cycle properties is reported; it is not corrected by fitting.

## Validation

Use the Secop 5 C evaporating / 45 C condensing point with 32 C return gas and zero subcooling. With CoolProp, map mass flow and rating states reconstruct map cooling capacity within 1%. System integration tests use an explicit shell-energy fraction solely to test closure; that assumption is not manufacturer data.
