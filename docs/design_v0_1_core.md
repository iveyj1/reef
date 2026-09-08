# v0.1 Core Functional Design

## Problem

Implement the first vertical slice of a residential AC steady-state vapor-compression simulator. The model must be useful for exercising the cycle structure and outputs while remaining stable and dependency-light.

## Non-goals

- Transient behavior.
- Charge-coupled pressure solving.
- Capillary/TXV flow equations.
- Detailed heat exchanger geometry.
- High-accuracy inventory prediction.

## Proposed behavior

The core solver accepts typed SI configuration objects and returns a structured result. Evaporator pressure, superheat, and subcooling are prescribed in v0.1. Condenser pressure is found by solving the condenser energy balance against a UA/airflow heat rejection model. Refrigerant cooling demand is checked against an evaporator UA/moist-air capacity bound; impossible cases fail rather than silently violating the heat exchanger limit. The expansion valve is isenthalpic. The receiver only reports charge surplus/deficit.

## Contracts

- All internal units are SI.
- Refrigerant backend supplies state calculations and saturation conversions. Callers must select it explicitly; only a validated backend is suitable for engineering comparison.
- The solver validates positive UA, airflow, displacement, efficiencies, and pressure ordering.
- Failed convergence raises a domain-specific `SimulationError`.
- Compressor input separates swept volume per revolution from rotational speed.
- Compressor-only COP is distinct from whole-unit EER; whole-unit metrics require complete auxiliary-power inputs.
- Inventory fields are approximate diagnostics.

## Data/API changes

New package: `reef`.

Primary API:

```python
from reef import solve_residential_ac, SimulationConfig
```

The core uses dataclasses. JSON loading maps nested objects directly into these dataclasses. JSON output emits the solver result without lossy post-processing. YAML remains deferred to avoid adding a runtime dependency.

## Failure modes

- Invalid configuration: fail closed with `ValueError`.
- Missing CoolProp: caller can use fallback backend, or the CoolProp backend raises a clear error.
- No condenser balance bracket: raise `SimulationError` with residual context.
- Nonphysical refrigerant state: backend raises `ValueError` or `SimulationError`.

## Test and validation plan

- Unit tests use the deterministic fallback R290-like backend, which is explicitly barred from engineering validation claims.
- Tests assert pressure ordering, positive power/capacity, energy consistency, state point presence, air outputs, and inventory fields.
- CoolProp numerical validation is deferred until the dependency is available/built.

## Documentation impact

- Requirements already captured in `requirements/phase_change_refrigeration_simulator_v0_1.md`.
- This design note and the plan document track implementation scope.
