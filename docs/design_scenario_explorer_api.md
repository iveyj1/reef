# Scenario Explorer API Design

## Scope

Add a UI-independent execution, parameter transformation, fault transformation, and sweep layer. Do not add a web dependency in this slice.

## Types

- `SweepAxis(parameter, values)` validates a known path and finite non-empty values.
- `FaultDefinition(kind, value)` requires an explicit severity or setting.
- `AppliedFault` records kind, value, changed parameter, and whether performance coupling exists.
- `SweepPoint` contains coordinates and either a simulation result or structured error.
- `SweepResult` contains metadata, counts, and points, with JSON-compatible conversion.

## Execution

`solve_scenario` centralizes fixed/coupled dispatch currently duplicated in the CLI. It accepts an already selected backend and optional compressor-map asset/fraction.

`run_sweep` takes one or two axes, applies values immutably with `dataclasses.replace`, and solves every Cartesian point independently. Exceptions become failed points. Configuration/model errors before point execution remain explicit API errors.

## Parameter safety

Use an explicit setter registry rather than unrestricted dotted attribute mutation. This prevents changes to unsupported object internals and provides a stable list for UI controls.

## Fault semantics

Faults transform physical model parameters; they do not alter equations or attach diagnostic certainty:

- restrictions/degradation multiply baseline airflow or UA by a supplied remaining fraction;
- compressor multipliers apply only to the constant-efficiency model;
- TXV stuck sets minimum and maximum opening to the same supplied position;
- charge override changes charge and is marked inventory-only.

No fault has a default severity. Multiple faults are applied in listed order and recorded.

## Failure behavior

- Unknown parameters/faults fail before sweep execution.
- Non-finite axis/fault values fail.
- Invalid transformed configurations appear as structured failed points when caused by sweep coordinates.
- Unsupported fault/model combinations fail explicitly.
- Solver failures remain visible and are never omitted or interpolated.

## Tests

- Common dispatch equals direct fixed and coupled solves.
- Cartesian ordering and counts.
- Invalid ambient coordinate retained as failure.
- Airflow/UA and TXV transformations are immutable.
- Charge override changes inventory but not performance.
- Unknown path/fault and incompatible compressor transformations fail closed.
