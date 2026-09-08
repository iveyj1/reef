# Reporting and Inventory Boundary Design

## Problem

The coupled solver previously called the complete fixed-suction solver after finding its root. That second solve repeated compressor, condenser, evaporator, and property calculations solely to obtain JSON. Inventory estimation and JSON assembly also remained embedded in `solver.py`.

## Design

- Move inventory estimation to `inventory.py` and return frozen `InventoryEstimate`.
- Add `reporting.py` with frozen `SolvedOperatingPoint` as the shared internal top-level result input.
- `assemble_result` performs air-state evaluation, feasibility checks, inventory estimation, state serialization, performance accounting, diagrams, and common diagnostics exactly once.
- Fixed-suction and coupled solvers construct `SolvedOperatingPoint` from their already solved thermodynamic states.
- Coupled-specific valve/regime diagnostics remain an additive post-processing step in `coupled_solver.py`.

## Dependency direction

```text
component models -> cycle closure -> SolvedOperatingPoint -> reporting/JSON
                                      |-> inventory estimate
```

Reporting does not solve thermodynamic unknowns. Inventory does not influence cycle closure.

## Compatibility

Keep result schema version `1.0`. Preserve all existing keys, equations, feasibility checks, and inventory assumptions. Floating-point results should be identical within roundoff; no comparison status changes.

## Failure behavior

The shared reporting boundary retains condenser-over-evaporator pressure ordering and evaporator UA feasibility checks. Inventory still fails if a component has no positive enthalpy duty.

## Tests

- Existing fixed/coupled CLI and numerical suites.
- Direct typed inventory serialization/accounting test.
- Nominal CoolProp regression for both fixed and coupled scenarios.
