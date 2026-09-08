# v0.2 Design: Component Boundary Refactor

Status: accepted for first v0.2 slice.

## Problem

`solver.py` combines compressor equations, compressor selection, cycle closure, inventory, and serialization. Adding evaporator/valve mass-flow closure directly would make the nonlinear model difficult to test and would duplicate compressor branches.

## Slice scope

Extract the two existing compressor implementations behind one typed internal contract without changing v0.1 equations, public inputs, or JSON outputs.

## Contract

`CompressorModel.evaluate(backend, suction, condensing_temperature_k)` returns a frozen `CompressorOperatingPoint` containing:

- discharge state;
- refrigerant mass flow;
- shaft power where defined;
- refrigerant power;
- electrical power;
- electrical power not transferred to refrigerant;
- optional map-reported cooling capacity.

Concrete models:

- `EfficiencyCompressorModel` implements displacement/constant-efficiency equations.
- `MapCompressorModel` implements exact-condition map interpolation and explicit electrical-to-refrigerant transfer.

A builder validates correspondence between configuration and supplied map assets. The cycle solver consumes the common contract.

## Non-goals

- No valve pressure-flow equation.
- No coupled evaporator solution.
- No public configuration or result schema change.
- No new numerical solver.
- No change to compressor physics or map interpretation.

## Failure behavior

Existing failures remain: missing/extra map, invalid transfer fraction, map rating mismatch, and map extrapolation. Configuration validation remains the source for efficiency bounds.

## Verification

- Existing complete v0.1 test suite passes.
- Add direct component-contract tests for efficiency and map models.
- Compare nominal CoolProp performance before/after within floating-point tolerance.
- Keep broad and partial-reference comparison conclusions unchanged.

## Follow-up

The next slice will define and independently test an expansion-device pressure-flow contract before connecting a nonlinear cycle solve.
