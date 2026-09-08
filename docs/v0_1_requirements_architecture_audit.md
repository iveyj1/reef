# v0.1 Requirements and Architecture Audit

Date: 2026-02-21

## Decision

**Conditional pass as a v0.1 exploratory/screening release.** The implementation satisfies every item in the section 8 acceptance checklist and implements the intended cycle closure. It is not experimentally validated as a residential AC prediction tool and must not be presented as such.

A strict reading of the broader input requirements finds three minor interface gaps: mass airflow is not accepted, humidity can only be entered as dewpoint, and configurable receiver initial-fill assumptions are absent. These do not prevent the documented nominal workflow, but they should either be implemented or removed from mandatory wording in a later requirements revision.

## Requirements conformance

| Requirement area | Status | Evidence or gap |
|---|---|---|
| One independent steady-state residential AC solve | Pass | Frozen configuration and `solve_residential_ac`; no retained solver state |
| R290 engineering properties | Pass | Explicit `CoolPropBackend`; solver refuses an omitted backend; ideal backend labeled test-only |
| Constant evaporator pressure/temperature | Pass | Pressure takes precedence; saturation temperature converts through backend |
| Prescribed superheat and subcooling | Pass | Used to construct suction and condenser outlet states |
| Isenthalpic expansion | Pass | Outlet is evaluated at evaporator pressure and condenser-outlet enthalpy; residual is reported |
| Condenser pressure solution | Pass | Bounded bisection closes refrigerant heat rejection against condenser UA capacity below critical temperature |
| Efficiency compressor | Pass | Displacement, density, volumetric efficiency, isentropic endpoint/efficiency, and motor efficiency implemented |
| Map compressor | Pass | Complete-grid interpolation, exact rating checks, no extrapolation, and explicit shell-energy fraction |
| UA evaporator feasibility | Pass | Reports limit/utilization and rejects refrigerant demand above capacity |
| Wet-coil air process | Pass | Documented ADP/bypass-factor model with total, sensible, and latent output |
| Condenser air process | Pass | Sensible heat gain and outlet state; moist-air heat capacity is now used consistently in UA and outlet calculations |
| Receiver accounting | Pass with limitation | Geometric capacity and nominal liquid fill implemented; no configurable initial fill |
| Inventory and uncertainty | Pass | Duty-weighted regions, midpoint homogeneous density, explicit approximation label, conditional compatibility bounds |
| Auxiliary power accounting | Pass | Whole-unit metrics withheld unless all three auxiliary powers are supplied |
| State and diagram outputs | Pass | Five state points plus P–h and T–s arrays |
| JSON and CLI interfaces | Pass | JSON loader/serializer and `reef-sim`; map assembly is partly CLI/API rather than scenario-only |
| Runtime boundary changes | Pass | Changing input and rerunning performs a fresh solve |
| Validation comparison behavior | Pass | Screening envelopes are labeled non-authoritative; `validation_claim_allowed` is false |
| Volume or mass airflow input | Partial | Only moist-air volume flow is accepted |
| Dewpoint or equivalent humidity input | Partial | Only dewpoint is accepted |
| Receiver initial/maximum fill assumptions | Partial | Receiver volume and calculated liquid capacity exist; no initial-fill input |
| Graceful impossible-input handling | Partial/pass | Main bounds and solve bracket failures are explicit; some invalid thermodynamic values can still surface as backend exceptions |

## Acceptance checklist

All section 8 criteria pass automated or direct nominal-case checks:

- Nominal CoolProp R290 case converges.
- Condenser pressure exceeds evaporator pressure.
- State enthalpies follow the expected compression, condensation, throttling, and evaporation sequence.
- Cooling and compressor input are positive.
- Condenser balance, complete-cycle first-law balance, compressor balance, isenthalpic expansion, and evaporator air/refrigerant balance residuals are exposed and close numerically.
- Wet-coil outlet remains physically ordered and its moist-air enthalpy balance closes.
- Deliberately undersized evaporator UA raises `SimulationError`.
- Inventory is explicitly approximate.
- P–h and T–s coordinate data are emitted.

Automated gate at audit: `PYTHONPATH=src python -m unittest discover -s tests -v` — 26 tests pass.

## Model assessment against project goals

### What is physically coherent

The closure strategy matches the v0.1 goal well. A prescribed low-side condition and compressor model determine flow; condenser temperature is the scalar solved unknown; subcooling closes the liquid state; the evaporator is checked as a feasibility constraint. Energy accounting is explicit, and no charge variable is incorrectly used to determine pressure.

The component fidelity is internally consistent with a screening model:

- CoolProp provides engineering-grade pure-fluid properties.
- Compressor-map use fails closed when data do not apply.
- The wet-coil model has a recognized ADP/BF basis.
- Inventory assumptions and missing-volume uncertainty are visible rather than hidden.
- Reference discrepancies are retained rather than tuned away.

### What the model cannot establish

The model has not been validated against a complete, matched residential AC dataset containing boundary conditions, refrigerant states, airflow, capacity, and power. Passing a broad one-ton envelope establishes plausibility only. The partial Wu et al. comparison retains a known capacity discrepancy.

Largest accuracy limitations are:

1. Constant compressor efficiencies in the generic mode.
2. Lumped condenser temperature and UA with no distinct zone conductances.
3. Prescribed evaporating condition, superheat, and subcooling rather than coupled controls.
4. No refrigerant pressure drops.
5. No fan curves, external static pressure, or calculated fan power.
6. Approximate homogeneous-equilibrium inventory with major omitted volumes.
7. Fixed sea-level psychrometric pressure and a compact saturation-pressure correlation.

Consequently, v0.1 is suitable for exploration and integration testing, not certification or final design.

## Architecture assessment

### Architecture that should be retained

- **Property backend boundary (`properties.py`):** This is the strongest abstraction. It isolates CoolProp and permits deterministic tests.
- **Frozen nested configuration dataclasses (`config.py`):** They make runs reproducible and boundary changes explicit.
- **Independent compressor-map module (`compressor_map.py`):** Data validation and interpolation are properly separated from cycle closure.
- **Independent moist-air module (`air.py`):** Psychrometrics and coil-process calculations can evolve without contaminating refrigerant property code.
- **Thin JSON/CLI adapters (`io.py`, `cli.py`):** Solver use is not tied to the command line.
- **Fail-closed scientific behavior:** Backend omission, map mismatch, extrapolation, and evaporator infeasibility produce errors rather than invented corrections.

These choices still make sense for the stated v0.1 goals.

### Architecture under strain

`solver.py` now contains cycle assembly, two compressor modes, both heat exchangers, inventory, charge assessment, output schema, and diagnostics. Nested `dict[str, Any]` values are convenient for JSON but provide no internal schema guarantees. `solve_residential_ac` also embeds the system type in its name and structure. This is manageable at current size but is not a sound base for adding refrigeration cabinets, pressure drops, alternate controls, transients, or interchangeable component models.

Map data and the power-transfer fraction are passed beside `SimulationConfig`, while efficiency parameters live inside it. That asymmetry is acceptable for external map assets in v0.1 but should become an explicit runtime model-assembly object rather than accumulating more solver keyword arguments.

### Recommended evolution before v0.2 features

Do not rewrite v0.1 solely for abstraction. Before implementing a second system/control topology:

1. Introduce typed internal result/state dataclasses; serialize them to the current JSON contract only at the I/O boundary.
2. Split compressor, condenser, evaporator, expansion, and inventory calculations into model objects or typed pure functions with explicit input/output contracts.
3. Create a cycle problem/assembly object containing configuration, property backend, compressor model, and component models.
4. Keep a separate scalar steady-state solver that operates on residual functions, rather than embedding bisection in residential-system assembly.
5. Separate operating-point equations from reporting and validation comparison.
6. Add an air-boundary representation supporting volume flow or dry-air mass flow, humidity alternatives, and pressure/altitude.
7. Version the JSON schema before changing result keys.

Avoid generic plugin frameworks until a second real topology demonstrates the required interface. The current backend and compressor-map abstractions are evidence-based; abstracting every component now would be speculative.

## Changes made during audit

- Added complete-cycle, compressor, and isenthalpic-expansion residual outputs.
- Made condenser UA capacity use the same moist-air heat-capacity basis as condenser outlet calculation. This follows sensible moist-air energy balance; it is not a calibration.
- Corrected requirement language so charge compatibility bounds remain reporting-only and never alter the v0.1 operating point.
- Added the user guide and release overview.

The condenser heat-capacity correction changes the nominal condensing solution slightly but does not change comparison conclusions; all screening tests continue to pass.

## Release limitations and follow-up

Release is appropriate if labeled **v0.1 exploratory/screening** and accompanied by `docs/user_guide.md`. Before claiming predictive validation:

- obtain a complete matched system dataset;
- define quantitative validation metrics and uncertainty;
- validate compressor shell-energy treatment;
- validate UA values independently of target outputs;
- test multiple operating conditions, not one nominal point.

Before a polished public package release, also add schema/version compatibility policy, license/metadata review, CI across supported Python versions, and stricter finite/range checks for all environmental inputs.
