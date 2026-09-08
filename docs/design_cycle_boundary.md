# Refrigerant Cycle and Condenser-Solver Boundary

## Problem

The coupled solver still imported private v0.1 functions for refrigerant state assembly and condenser bisection. This reversed the intended dependency direction and kept typed compressor results trapped inside dictionary-based solver code.

## Design

Add `cycle.py` with:

- frozen `CycleAtCondensingPoint` containing discharge/condenser-outlet states, flow, compressor powers, condenser duties, map capacity, and residual;
- `evaluate_cycle_at_condensing_temperature(...)` for pure component assembly at a trial condensing temperature;
- `solve_condensing_temperature(...)` for bounded condenser balance.

Move `SimulationError` to `errors.py`. Both fixed-suction and coupled solvers consume the shared cycle API. JSON assembly and inventory remain in `solver.py`.

## Compatibility

Equations, condenser brackets, iteration limit, and `1e-3 W` stopping threshold are copied without change. Public `reef.SimulationError` remains available. Existing JSON fields are populated from typed attributes rather than temporary dictionaries.

## Failure behavior

Critical-temperature, compressor-map, and unbracketed condenser failures retain their existing messages and fail-closed behavior.

## Tests

- Direct typed point and residual identity.
- Direct bounded condenser closure.
- Full fixed/coupled, map, matrix, CLI, and validation regressions.
- Exact nominal CoolProp output check.
