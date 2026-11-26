# Phase-Change Refrigeration Simulator Plan

## Epic: v0.1 steady-state residential AC simulator

Goal: implement the requirements in `requirements/phase_change_refrigeration_simulator_v0_1.md` as a small Python library and CLI-capable core.

### [done] Slice 1: deterministic core model

Done criteria:

- Structured Python package exists under `src/reef`.
- A residential AC steady-state case can be solved from typed configuration objects.
- Refrigerant property access is abstracted behind a backend interface.
- CoolProp backend is available when CoolProp is installed.
- Deterministic fallback backend supports tests without external dependencies.
- Compressor, condenser, expansion valve, evaporator, air outputs, and approximate inventory are represented.
- Unit tests run with the standard library.

Test gate: `python -m unittest discover -s tests`.

### [done] Slice 2: input/output interface

Done criteria:

- JSON scenario loading maps to typed configuration objects.
- JSON result emission is deterministic and serializable.
- Example JSON scenario is provided.
- CLI entry point can solve a scenario file and print JSON.
- Unit tests cover parser and CLI smoke behavior.

Test gate: `PYTHONPATH=src python -m unittest discover -s tests -v`.

### [done] Slice 3: validation readiness and screening comparison

- Added an explicitly non-authoritative residential AC screening envelope.
- Added comparison output that cannot claim validation.
- Added P-h/T-s point presence checks.
- Enforced evaporator UA feasibility and moist-air energy balance.
- Rescaled the nominal scenario from a fractional-cm3 compressor to a physically derived 25 cm3/rev, 3600 rev/min example.

Test gate: `PYTHONPATH=src python -m unittest discover -s tests -v`.

### [done] Slice 4: validated property integration and screening

- Installed the published CoolProp 8.0.0 ABI3 wheel after the cloned source build was blocked by missing Python development headers.
- Bounded condenser saturation solving below the refrigerant critical temperature.
- Ran and recorded the R290 screening comparison with CoolProp properties.
- Added an optional CoolProp integration test; it skips when CoolProp is unavailable.

### [done] Slice 5: partial primary-source acquisition and web tools

- Implemented project-local read-only web reference tools with Crossref and optional Brave search.
- Identified Wu et al. 2021, DOI `10.46855/energy-proceedings-9279`, an R290 inverter split-AC experiment.
- Added text-reported cooling observations and source hash as a partial fixture.
- Compared only capacity and discharge temperature; excluded whole-unit power/EER and outlet-air temperature where model boundaries or test conditions do not align.

### [done] Slice 6: model/reference boundary alignment

- Added optional indoor fan, outdoor fan, and controls power inputs.
- Whole-unit power/EER remain unavailable unless all auxiliary inputs are supplied; missing values are not treated as zero.
- Renamed compressor-only COP to prevent comparison with whole-unit EER.
- Replaced ambiguous displacement-rate input with swept volume per revolution and compressor speed.
- Recorded the remaining published-case boundary-condition gaps rather than inferring them.

### [done] Slice 7: physically based inventory regions

- Removed unexplained fixed evaporator and condenser liquid-volume fractions.
- Partitioned evaporator volume into two-phase and superheat regions by enthalpy duty.
- Partitioned condenser volume into desuperheat, two-phase, and subcool regions by enthalpy duty.
- Used midpoint properties and homogeneous-equilibrium quality to report liquid/vapor mass.
- Exposed region fractions and assumptions; charge remains diagnostic only.

### [done] Slice 8: compressor map contract and interpolation

- Defined evaporating temperature, condensing temperature, and speed axes with SI output units.
- Required source metadata, a defined suction rating convention, and rating subcooling.
- Added complete-grid validation, trilinear interpolation, and fail-closed extrapolation.
- Used an affine synthetic fixture labeled software-test-only.
- Did not connect synthetic map values to cycle performance.

### [done] Slice 9: citable R290 compressor data

- Added the Secop SCE21MNDX manufacturer performance table for R290.
- Captured 14 points with mass flow, electrical power, and cooling capacity at two condensing temperatures.
- Recorded fixed 32 C return-gas temperature, zero subcooling, 3000 rpm speed, 20.95 cm3 displacement, PDF URL, and SHA-256.
- Extended the map contract to represent fixed return-gas-temperature ratings.
- Independently reconstructed a reported capacity from map mass flow and CoolProp enthalpies within 1%.

### [done] Slice 10: map-driven compressor solver

- Added explicit `efficiency` and `map` compressor configuration modes.
- Map mode uses mapped mass flow and electrical power inside condenser iteration.
- Required an explicit electrical-power-to-refrigerant fraction and reports the remainder separately.
- Bounded condenser solving to map limits and preserved exact rating-condition checks.
- Reported mapped capacity independently from enthalpy-cycle capacity.

### [done] Slice 11: wet-coil ADP/bypass-factor model

- Implemented the EnergyPlus Engineering Reference ADP/BF formulation.
- Derived bypass factor from evaporator UA and air capacity rate.
- Added wet/dry behavior, apparatus dewpoint, humidity removal, and sensible heat ratio outputs.
- Preserved total moist-air energy balance and existing evaporator feasibility bound.
- Recorded nominal air-side changes without altering cycle or component inputs.

### [done] Slice 12: uncertainty-aware charge compatibility

- Defaulted charge assessment to `indeterminate` when omitted volumes or uncertainty are unknown.
- Added explicit modeled-inventory relative uncertainty and unmodeled-volume inputs.
- Added conservative compatible-charge bounds using vapor/liquid density limits and receiver capacity.
- Classified only model compatibility; outputs explicitly refuse actual undercharge/overcharge diagnosis.
- Retained charge-independent operating behavior for v0.1.

### [done] Slice 13: v0.1 completion audit and user guide

- Audited implemented behavior against functional requirements and all v0.1 acceptance criteria.
- Added installation, model overview, component explanations, configuration, output, and interpretation guidance.
- Evaluated architecture fit and identified evidence-based refactoring boundaries for v0.2.
- Classified v0.1 as conditionally releasable for exploratory/screening use, not predictive validation.

## v0.2 coupled-cycle epic

Goal: couple evaporating pressure and refrigerant flow to the evaporator, compressor, and expansion device without prematurely coupling charge.

### [done] Slice 14: compressor component boundary

- Drafted coupled-cycle requirements and numerical/regime constraints.
- Extracted efficiency and map compressor equations behind one typed operating-point contract.
- Kept v0.1 public inputs, JSON output, and nominal CoolProp numbers unchanged.
- Added direct tests for both compressor implementations.

### [done] Slice 15: expansion-device baseline and contract

- Selected the open-source ThermoCycle incompressible-inlet quadratic valve relation as a transparent baseline.
- Added a typed expansion-device configuration and operating-point contract.
- Required explicit hydraulic effective area and opening limits; no valve-size default was introduced.
- Added fail-closed inlet-phase, pressure-direction, bounds, and finite-value checks.
- Documented that flashing/choking omission prevents valve-sizing or system-validation claims.

### [done] Slice 16: bounded regulating-regime coupled solve

- Solved evaporating temperature with nested bounded condenser/evaporator balances.
- Eliminated linear valve opening algebraically while enforcing compressor/valve mass continuity.
- Added explicit evaporating bounds, iteration/tolerance controls, regime labeling, and scaled residuals.
- Demonstrated that indoor airflow now affects solved suction pressure.
- Failed closed when the required regulating opening is outside valve limits.

### [done] Slice 17: valve-limited superheat regimes

- At maximum or minimum valve opening, solved superheat rather than forcing the target.
- Added explicit superheat and mass-flow convergence bounds.
- Reported target error, active regime, regulating opening requirement, and nested iteration counts.
- Checked actual suction superheat in map models and failed closed when limited operation would violate map rating conditions.
- Failed closed when no limited-regime root exists inside the supplied superheat bounds.

### [done] Slice 18: operating matrix and regime continuity

- Swept three indoor airflows and four outdoor temperatures with CoolProp.
- Verified ordered airflow/outdoor responses and component closure over all 12 points.
- Checked continuity across the maximum-opening/regulating transition.
- Confirmed high-ambient cases fail with explicit condenser bracket errors before crossing critical saturation limits.
- Preserved the lack of uniqueness proof as a reported limitation rather than inferring it from convergence.

### [done] Slice 19: versioned coupled JSON/CLI interface

- Added explicit `cycle_model`, `expansion_device`, and `coupled_solver` JSON blocks.
- Kept omitted `cycle_model` backward compatible with fixed-suction v0.1.
- Added scenario assembly parsing and fail-closed model/block correspondence checks.
- Added output model/schema version fields and coupled CLI integration tests.
- Added a coupled JSON example and user-guide commands.

### [done] Slice 20: fail-closed input validation

- Added strict unknown-field detection for scenario and heat-exchanger wrapper fields.
- Added finite and physical-range checks across control, compressor, air, volume, power, and uncertainty inputs.
- Rejected impossible dewpoint ordering instead of silently clamping it.
- Required evaporator humidity and defined omitted condenser humidity as an explicit dry-air sensible-only convention.

### [done] Slice 21: heat-exchanger component boundaries

- Moved evaporator air/UA, condenser UA capacity, and condenser air calculations into `heat_exchangers.py`.
- Added typed frozen evaporator and condenser air operating-point results.
- Kept dictionary conversion at the existing JSON reporting boundary.
- Removed coupled solver dependence on the private v0.1 evaporator function without changing equations or outputs.

### [done] Slice 22: refrigerant cycle and condenser-solver boundary

- Extracted cycle-at-condensing-condition evaluation into a frozen typed result.
- Moved bounded condenser root solving into the shared cycle module.
- Moved `SimulationError` to a shared error boundary.
- Removed all coupled solver imports of private v0.1 implementation functions except the public fixed-suction solve used for final reporting.
- Preserved condenser equations, bounds, tolerances, errors, and JSON outputs.

### [done] Slice 23: reporting and inventory separation

- Stopped re-running the fixed-suction solver after coupled convergence.
- Moved inventory estimation into a typed `InventoryEstimate` boundary.
- Added typed `SolvedOperatingPoint` and shared result assembly.
- Kept cycle solving separate from air evaluation, inventory, diagrams, and JSON reporting.
- Retained result schema 1.0 and existing numerical behavior within roundoff.

### [done] Slice 24: v0.2 architecture, model, and property-call audit

- Re-audited coupled closure, regimes, configuration, outputs, architecture, and validation readiness.
- Classified the implementation as suitable for a development preview, not predictive engineering release.
- Profiled fixed and coupled CoolProp property calls.
- Added exact per-solve property memoization with no rounded keys or cross-run state.
- Reduced nominal coupled backend calls from 4553 to 2283 and representative runtime from 0.985 s to 0.665 s without numerical changes.

### [done] Slice 25: nested numerical diagnostics and map boundary

- Returned typed condenser solve results with iterations, bracket expansion, initial/final bounds, residual, and maximum allowed temperature.
- Added condenser diagnostics to common fixed/coupled output and exposed coupled evaporating, superheat, and valve-opening bounds.
- Verified exact-superheat maps in regulating coupled operation.
- Failed closed for map-driven valve-limited superheat and fixed-return-gas map trials that leave exact rating conditions.

## Steady-state scenario explorer epic

Goal: provide an honest simulation and what-if interface for ambient and parameter changes and explicitly parameterized faults.

### [done] Slice 26: sweep and fault scenario API

- Centralized assembled fixed/coupled scenario execution.
- Added immutable one- and two-axis Cartesian sweeps over approved parameter paths.
- Preserved failed operating points as structured errors.
- Added explicit condenser/evaporator restriction, compressor degradation, stuck-TXV, and inventory-only charge transformations.
- Marked charge overrides as not performance coupled.
- Added a CoolProp ambient/fouled-condenser demonstration.

### [done] Slice 27: initial web scenario explorer

- Added a dependency-free loopback-only web server and packaged browser application.
- Added ambient/parameter range controls and one explicit fault control.
- Added baseline-versus-fault performance plots, point table, selected-point details, and failure visibility.
- Added complete JSON and flattened CSV downloads.
- Kept calculations in the tested scenario explorer API and enforced request/route limits.

### [done] Slice 28: parameter visibility and two-axis UI

- Shows loaded baseline component/control parameters, units, effect scope, provenance, and model assumptions.
- Adds approved baseline overrides without unrestricted object mutation.
- Adds two-axis request support and baseline/fault capacity heatmaps over the existing Cartesian API.
- Adds human-readable parameter labels and fault-specific value guidance.

### [done] Slice 29: engineering-limit views and cycle diagrams

- Added typed engineering-limit assessments without inventing absent manufacturer limits.
- Added explicit valve saturation, nonpositive superheat, backend saturation-limit, possible freezing, and condenser-closure views.
- Marked pressure-ratio and discharge-temperature limits not assessed while reporting observed values.
- Renders selected-point P–h and T–s paths and pressure, air-side, and residual summary cards.

### [done] Slice 30: interactive system diagram

- Added a thermodynamic system schematic with compressor, condenser, expansion device/TXV, and evaporator.
- Shows pressure, temperature, phase/quality, component performance, and air conditions at key locations.
- Added component-local sliders for approved ambient, airflow, UA, speed, superheat, dewpoint, and subcooling parameters.
- Added explicit advanced stuck-TXV opening control.
- Added debounced automatic single-point solving, stale-response rejection, reset, and fail-closed display clearing.

### [next] Preview acceptance and schema

- Define quantitative v0.2-development-preview acceptance criteria.
- Publish a formal JSON Schema for fixed and coupled scenarios.
- Add schema fixture validation without weakening runtime dataclass checks.

### [later] Validation and interface work

- Acquire a complete matched residential AC dataset before predictive validation claims.
- Add mass-airflow, humidity alternatives, and atmospheric-pressure support.
- Add valve-limited superheat regimes after the regulating root is verified.

## Educational trainer epic

Goal: a technician-facing trainer that shows trends from conditions and faults, including refrigerant distribution and the order in which symptoms appear. Design: `docs/design_edu_trainer.md`. Fidelity: `docs/fidelity_register.md`.

### [done] Slice 31: charge-coupled R-410A educational model

- Added `reef.edu`: fast R-410A properties, zoned condenser/evaporator, TXV and piston, Zivi inventory.
- Solved condensing temperature from charge; subcooling and superheat are outputs.
- Calibrated metering size and nominal charge at the design point.
- Added a fault registry with expected symptom signatures; key symptoms regression-tested.
- Added a fidelity register as one JSON source with generated Markdown.

### [done] Slice 32: timeline service

- Added interpolated and quasi-steady event timelines with warm starts.
- Added a thread-safe trainer facade with caching.

### [done] Slice 33: trainer web UI

- Added a separate loopback `reef-trainer` server with meta, solve, and timeline endpoints.
- Added a dependency-free ES-module UI: conditions, fault severities, zoned schematic, gauges, readings vs no-fault baseline, charge distribution, P–h, timeline strip charts with scrub/playback, fidelity/fault help drawer, °F·psig / °C·kPa, light/dark themes.

### [done] Slice 34: trainer schematic measurement labels

- Labeled condenser and evaporator zone percentages as modeled coil area fractions.
- Added pressure-derived condensing and evaporating saturation temperatures beside the coils.
- Added subcooling at the condenser outlet and superheat at the evaporator/suction outlet.
- Added tooltips distinguishing absolute saturation temperatures from temperature differences and bubble/dew references.

### [done] Slice 35: faulted/normal trainer view switch

- Added a native keyboard- and mouse-operable switch above the gauges.
- Switches the complete live display between the configured fault result and its same-condition no-fault baseline.
- Preserves all fault slider settings and requires no additional solve.
- Disables the switch during timeline-frame viewing to avoid presenting the timeline start as a same-condition no-fault result.

### [done] Slice 36: centered refrigerant-charge fault control

- Replaced separate undercharge and overcharge sliders with one centered charge-condition slider.
- Left selects undercharge severity, center is normal, and right selects overcharge severity.
- Added a ±5 % center detent that snaps to zero and keyboard handling that can move out of the detent.
- Guarantees that only one charge-direction fault is submitted by the live controls.
- Kept undercharge/overcharge as separate timeline event targets for sequential service scenarios.

### [later] Trainer follow-ups

- `[next]` Quiz mode using the fault registry: hidden fault, readings only, diagnosis, explanation from signature.
- Lumped thermal/refrigerant lags (T2) for sudden events.
- Line-set length and outdoor-unit size controls.
- Compare fault trends against digitized NIST R-410A single-fault data.
