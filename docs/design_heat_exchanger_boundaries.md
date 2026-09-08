# Heat-Exchanger Component Boundary Design

## Problem

Evaporator and condenser air-side equations are private functions in `solver.py`. The coupled solver imports the private evaporator function, tying v0.2 closure to v0.1 reporting implementation.

## Slice scope

Move air-side/UA equations to `heat_exchangers.py` and return frozen typed operating points. Preserve equations and JSON output exactly.

## Contracts

- `evaluate_evaporator_air(config, refrigerant_capacity_w, saturation_temperature_k)` returns inlet/outlet moist-air states, energy split, UA capacity/utilization, and ADP/BF fields.
- `condenser_heat_transfer_capacity_w(config, condensing_temperature_k)` returns the condenser UA capability used by the root residual.
- `evaluate_condenser_air(config, refrigerant_heat_rejection_w)` returns typed inlet/outlet air states and heat gain.
- Typed results expose `to_dict()` only for the existing JSON reporting boundary.

## Non-goals

- No equation or coefficient change.
- No separate refrigerant-side heat-transfer zones.
- No pressure drop or dynamic storage.
- No result schema change.

## Verification

- Exact nominal v0.1 numerical regression.
- Existing coupled matrix and conservation tests.
- Direct component tests for typed result and energy closure.

## Follow-up

Extract refrigerant cycle-at-condensing-condition evaluation and bounded condenser solution next. That removes the remaining coupled-solver imports of private v0.1 solver functions.
