# Reef v0.1 User Guide

## What the model does

Reef calculates one steady operating point for a single-stage residential air conditioner using R290 (propane) refrigerant. It answers questions such as:

- What refrigerant flow, cooling capacity, compressor power, and condenser pressure follow from the selected compressor and boundary conditions?
- Are the configured evaporator UA and airflow sufficient for that refrigerant-side cooling rate?
- What indoor-air temperature and moisture change corresponds to the cooling rate?
- What thermodynamic states can be plotted on pressure–enthalpy and temperature–entropy diagrams?
- How much refrigerant might occupy the modeled heat-exchanger and receiver volumes?

It is a cycle and component screening model, not equipment-selection certification, a building-load model, or a charge-sensitive digital twin.

## The physical cycle

A vapor-compression air conditioner moves heat from indoor air to outdoor air by circulating a fluid that evaporates and condenses at useful temperatures.

1. **Evaporator:** Low-pressure refrigerant boils while absorbing heat from indoor air. Water may condense from the air, providing latent cooling and dehumidification.
2. **Compressor:** Vapor is compressed to a higher pressure. Compression raises its temperature and requires power.
3. **Condenser:** Hot high-pressure refrigerant rejects the absorbed heat plus compressor heat to outdoor air and becomes liquid.
4. **Expansion valve:** Liquid is throttled back to low pressure without work or heat transfer in the idealized model. Some liquid flashes into vapor.
5. **Receiver:** A liquid storage volume accounts for some refrigerant not occupying the two heat exchangers. It does not control the cycle in v0.1.

At steady state, each component has constant inlet and outlet conditions. There is no startup, cycling, frost, control history, or thermal storage.

## How the operating point is determined

The evaporating saturation temperature or pressure is prescribed. Superheat defines the compressor-inlet state. Compressor displacement and efficiencies—or a compressor map—then determine refrigerant mass flow and compressor heat addition.

Reef varies condensing temperature until two independently calculated quantities agree:

- heat that the refrigerant must reject; and
- heat that the configured condenser UA, airflow, and outdoor-air condition can transfer.

The condenser outlet is set by prescribed subcooling. Expansion is isenthalpic. These states determine refrigerant-side evaporator capacity. Reef then checks that the evaporator UA and indoor airflow can support this capacity. If not, the case fails rather than silently changing the prescribed evaporating pressure or superheat.

This closure is important: **the model predicts capacity from the compressor and cycle states; it does not solve capacity from a building cooling load.** Unused evaporator capability is allowed and reported as UA margin/utilization.

## Component models

### Refrigerant properties

CoolProp supplies pressure, temperature, enthalpy, entropy, density, phase, and saturation properties. Use it for all engineering calculations. `IdealR290Backend` is deliberately crude, deterministic test scaffolding and must not support engineering conclusions.

All calculations and JSON values use SI units. Temperatures explicitly ending in `_c` are degrees Celsius; thermodynamic state temperatures also include kelvin.

### Compressor

Two alternatives are available.

**Efficiency model:**

- Volumetric throughput is swept volume per revolution multiplied by rotational speed.
- Volumetric efficiency converts this to suction-volume flow.
- Suction density converts volume flow to mass flow.
- Isentropic efficiency converts ideal compression work to refrigerant enthalpy rise.
- Motor efficiency converts refrigerant/shaft power to electrical input.

These efficiencies are constants at the operating point. They do not reproduce a real compressor's full envelope.

**Map model:**

A complete rectilinear map supplies mass flow and electrical power versus evaporating temperature, condensing temperature, and speed. Reef interpolates only inside the map. Refrigerant, suction rating convention, and subcooling must match exactly; extrapolation and undocumented corrections fail closed.

A map usually reports electrical power but does not fully identify motor and shell heat paths. The user must therefore supply `--map-power-to-refrigerant-fraction`. Reef reports the remaining electrical power separately. This fraction has no physical default.

### Condenser

The condenser uses an effectiveness–NTU form based on configured `UA` and moist-air heat-capacity rate. Refrigerant condensing temperature is treated as the effective constant hot-side temperature. Desuperheating and subcooling are included in the refrigerant enthalpy difference but are not represented as separate heat-transfer zones.

`UA` combines area and overall heat-transfer coefficient in W/K. It is a lumped calibration/design parameter, not detailed tube-and-fin geometry.

### Expansion valve

The valve is an ideal throttling device:

```text
outlet enthalpy = inlet enthalpy
```

It imposes no pressure-flow relation and does not actively regulate superheat. Superheat is prescribed independently in v0.1.

### Evaporator and indoor moist air

The evaporator uses its UA and airflow to calculate a feasibility limit against the refrigerant saturation temperature. Indoor air is represented by dry-bulb temperature and dewpoint.

The outlet process uses an apparatus-dewpoint/bypass-factor model:

- bypass factor `BF = exp(-UA / air heat-capacity rate)`;
- part of the airflow behaves as if it contacted a saturated effective coil surface;
- the rest bypasses that effective surface;
- outlet enthalpy preserves the total cooling energy balance.

If the inferred surface condition does not cause condensation, humidity ratio remains constant and cooling is sensible. Otherwise the model reports sensible and latent cooling, apparatus dewpoint, bypass factor, and sensible heat ratio. It does not model condensate retention, partial wetting dynamics, frost, or drainage.

### Receiver and refrigerant inventory

Heat-exchanger internal volume is divided into thermodynamic regions according to each region's enthalpy-duty fraction. Midpoint properties and homogeneous-equilibrium two-phase density estimate liquid and vapor mass. Remaining configured charge is placed in the receiver up to estimated liquid capacity.

This inventory is approximate. Piping, headers, distributors, compressor shell, accumulator, receiver vapor space, oil effects, phase slip, and spatial gradients are omitted.

By default, charge classification is `indeterminate`. Compatibility bounds are emitted only if both a modeled-inventory relative uncertainty and total unmodeled refrigerant volume are supplied. Even then, the classification tests compatibility with user assumptions; it does **not** diagnose actual undercharge or overcharge. Charge never changes the v0.1 operating point.

### Auxiliary electrical loads

Indoor fan, outdoor fan, and controls power are optional user-entered constants. Whole-unit power and EER are reported only if all three are supplied. Missing values mean unknown, not zero.

## Installation

Python 3.10 or newer is required.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

The package dependency installs CoolProp. Verify the package and CLI:

```bash
python -c 'import CoolProp, reef; print(CoolProp.__version__)'
reef-sim --help
```

## Running a case

```bash
reef-sim examples/nominal_v0_1.json > result.json
```

Without installation:

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop
```

Compact JSON and a screening comparison are available:

```bash
reef-sim examples/nominal_v0_1.json --compact
reef-sim examples/nominal_v0_1.json \
  --compare tests/fixtures/residential_ac_1ton_screening_envelope.json
```

A screening envelope is not measured validation. Check `comparison.validation_claim_allowed`, which remains false.

Map-driven example:

```bash
reef-sim examples/secop_sce21_map_cycle.json \
  --compressor-map tests/fixtures/secop_sce21mndx_r290_map.json \
  --map-power-to-refrigerant-fraction 0.90
```

The `0.90` fraction is an explicitly unvalidated demonstration assumption.

### Experimental coupled v0.2 scenario

```bash
reef-sim examples/coupled_v0_2.json > coupled-result.json
```

The top-level `cycle_model` selects behavior:

- omitted or `fixed_suction_v0_1`: prescribed evaporating condition and superheat;
- `coupled_txv_v0_2`: solved evaporating condition with regulating or valve-limited superheat.

A coupled scenario must contain:

```json
"expansion_device": {
  "model": "incompressible_inlet_quadratic_orifice",
  "maximum_effective_area_m2": 0.000001,
  "minimum_opening_fraction": 0.0,
  "maximum_opening_fraction": 1.0
},
"coupled_solver": {
  "minimum_evaporating_temperature_c": -25.0,
  "maximum_evaporating_temperature_c": 20.0,
  "minimum_superheat_k": 0.1,
  "maximum_superheat_k": 50.0
}
```

The example valve area is an unvalidated demonstration assumption. The coupled solver is developmental and does not upgrade the model's validation status. Check `status.model_version`, `status.cycle_model`, `status.txv_regime`, and coupled residual diagnostics.

## Configuration

Start from `examples/nominal_v0_1.json`. Principal inputs are:

| Group | Inputs | Meaning |
|---|---|---|
| system | `system_type`, `mode`, `refrigerant`, `charge_kg` | v0.1 accepts `residential_ac`, `steady_state`, and `R290` |
| control | evaporating pressure or saturation temperature, `superheat_k`, `subcooling_k` | prescribed cycle-state conditions |
| compressor | `model`, speed, displacement and efficiencies | efficiency model, or `model: "map"` with CLI map inputs |
| evaporator | `ua_w_per_k`, air state/flow, internal volume | indoor heat exchanger and inventory volume |
| condenser | `ua_w_per_k`, air state/flow, internal volume | outdoor heat exchanger and inventory volume |
| receiver | `volume_m3` | maximum geometric storage volume |
| auxiliary power | three optional power values | required as a complete set for whole-unit EER |
| inventory uncertainty | relative uncertainty and omitted volume | required as a complete pair for compatibility bounds |

Provide airflow as actual moist-air volume flow in m³/s. Evaporator dewpoint is required because latent cooling depends on humidity. Condenser dewpoint is optional; when omitted, humidity ratio is set to zero for its sensible-only calculation and output dewpoint is `null`. The parser does not accept mass airflow, relative humidity, atmospheric pressure, or altitude.

Unknown JSON fields are rejected, including misspelled top-level and heat-exchanger fields. Numeric inputs must be finite. Dewpoint above dry-bulb temperature and temperatures at or below absolute zero are rejected rather than silently corrected.

If both evaporator pressure and temperature are present, pressure takes precedence. Avoid specifying both unless they are intentionally redundant.

## Reading results

- `status`: convergence, property backend, and compressor model.
- `performance`: mass flow, capacities, powers, COP/EER, pressures, saturation temperatures, superheat, and subcooling.
- `state_points`: properties at the five cycle locations.
- `air.evaporator`: inlet/outlet moist-air states, cooling split, ADP/BF values, and UA limit.
- `air.condenser`: inlet/outlet air states and heat gain.
- `inventory`: approximate component masses, region assumptions, receiver accounting, and conditional charge assessment.
- `diagram_points`: P–h and T–s coordinate arrays. They are data, not rendered saturation diagrams.
- `diagnostics`: energy residuals, UA margin, inventory method, and map-vs-cycle capacity difference where applicable.

Interpret compressor COP as cooling divided by compressor electrical input. It excludes fan and controls power. Whole-unit EER in W/W is available only with complete auxiliaries; although named EER for compatibility with project terminology, it is dimensionless W/W rather than Btu/(W·h).

Small numerical residuals indicate equation closure, not model accuracy. Accuracy depends on boundary conditions, UA values, compressor data, property data, and suitability of the modeling assumptions.

## Python API

```python
from reef import CoolPropBackend, load_config_json, solve_residential_ac

config = load_config_json("examples/nominal_v0_1.json")
result = solve_residential_ac(config, CoolPropBackend(config.refrigerant))
print(result["performance"]["cooling_capacity_w"])
```

Configurations are frozen dataclasses and results are nested JSON-compatible dictionaries.

## Scenario sweeps and parameterized faults

`run_sweep` evaluates one or two parameter axes as independent steady states. Failed points remain in the result with their exception type and message.

```python
from reef import CoolPropBackend, FaultDefinition, SweepAxis, load_scenario_json, run_sweep

scenario = load_scenario_json("examples/coupled_v0_2.json")
result = run_sweep(
    scenario,
    CoolPropBackend(),
    [SweepAxis("condenser.air.inlet_dry_bulb_c", (30.0, 35.0, 40.0, 45.0))],
    faults=[FaultDefinition("condenser_airflow_remaining_fraction", 0.7)],
)
```

Supported faults initially transform condenser/evaporator airflow or UA, compressor isentropic or volumetric efficiency, TXV fixed opening, or configured charge. Fault severity is always explicit. These are parameterized scenarios, not inferred diagnoses.

`refrigerant_charge_override_kg` is marked `performance_coupled: false`: it changes inventory accounting only. Zero airflow is rejected because the current steady heat-exchanger equations are undefined there.

Run `examples/scenario_sweep.py` for a complete CoolProp example.

## Local web scenario explorer

After installation, launch:

```bash
reef-web examples/coupled_v0_2.json
```

The browser opens on an interactive system diagram. It shows the compressor, condenser, expansion device/TXV, and evaporator in refrigerant-flow order. Compressor suction, compressor discharge, condenser outlet, and expansion outlet show absolute pressure, temperature, phase, and quality where applicable. Component cards also show capacity or heat rejection, compressor power, mass flow, valve status, and evaporator/condenser air conditions.

Approved sliders appear beside the relevant component for indoor/outdoor dry bulb, airflow, UA, compressor speed, and target superheat. Indoor dewpoint and subcooling are under advanced controls. In a coupled scenario, fixed TXV opening is an advanced parameterized stuck-valve fault. Slider input triggers a solve automatically after a short debounce; releasing a slider triggers it immediately. Reset restores the loaded scenario. A failed solve clears calculated conditions and shows the exception.

Slider bounds are local UI exploration spans, not validated equipment envelopes. Each slider shows the model constraint, while map, property, configuration, and solver checks continue to fail closed. The diagram is thermodynamic and must not be used as an installation, piping, electrical, or R290 safety drawing.

The sweep view shows loaded baseline parameters with units, effect scope, and provenance. Approved values may be edited before running one- or two-axis ambient/parameter sweeps. It also provides an optional parameterized fault, baseline-versus-fault plots, two-axis capacity heatmaps, a point table, complete selected-point details, and JSON/CSV downloads. Failed points remain visible. One-axis plots include capacity, compressor input, COP, and evaporating/condensing temperatures.

Useful alternatives:

```bash
reef-web examples/nominal_v0_1.json --port 9000
reef-web examples/coupled_v0_2.json --no-browser
```

The server accepts loopback binding only and has no remote deployment or authentication support. Calculations remain in the same tested `run_sweep` API; the browser performs no thermodynamic calculations.

Selecting a successful point renders P–h and T–s cycle paths, pressures, air outlet conditions, residuals, and engineering-limit assessments. TXV saturation, nonpositive superheat, backend saturation-limit contact, and possible surface freezing use explicit model or physical boundaries. Pressure ratio and discharge temperature are observations marked `not assessed` because no manufacturer limits are configured. Conservation closure is not labeled as equipment validation.

The UI's charge control is inventory-only. It must not be interpreted as an overcharge/undercharge performance simulation. Every displayed point is an independent steady state.

## Appropriate and inappropriate uses

Appropriate v0.1 uses include cycle education, sensitivity studies, component sizing screens, software integration, state-diagram generation, and preserving comparisons to reference envelopes or map data.

Do not use v0.1 alone for safety decisions, propane charge approval, regulatory ratings, final equipment design, compressor-envelope approval, actual charge diagnosis, transient controls, or field fault diagnosis. R290 is flammable; the simulator performs no safety-code or risk analysis.

See `docs/v0_1_requirements_architecture_audit.md` for requirement conformance, architecture assessment, and release limitations.

## Technician trainer

`reef-trainer` (or `PYTHONPATH=src python -m reef.trainer_web`) serves a separate educational model on `http://127.0.0.1:8766/`. It does not use scenario files.

1. Pick **TXV** or **Piston**, the unit system, and the layout in the top bar. **Tabs** (default) puts System, All readings, and Timeline on separate tabs with the gauges, key readings, and alarm chips above every tab; **One page** stacks everything. The choice is remembered in the browser. Conditions and faults stay in the left column, which scrolls on its own.
2. Move **Conditions** (outdoor, indoor, humidity) and **Faults** (0–100 % severity). Refrigerant charge uses one centered slider: left is undercharge, center is normal, and right is overcharge. The ±5 % center detent snaps to normal; only one charge direction can be active. The system re-solves automatically. Use the **Faulted / Normal** switch above the gauges to display either the configured faults or the same conditions with all faults removed. Switching views does not alter fault sliders. The native switch works by mouse click or by Enter/Space when focused, and is disabled while viewing a timeline frame.
3. Read the schematic: coil bars show the modeled heat-transfer **area fraction** assigned to vapor/desuperheating, two-phase boiling or condensing, and liquid/subcooling zones—not refrigerant mass fraction or quality. Condensing and evaporating saturation temperatures appear beside their coils; subcooling and superheat appear near the corresponding outlet lines. Line colours show phase, while warning chips flag flash gas, floodback, frost risk, and pressure-switch limits.
4. Gauges show a grey tick at the no-fault reading; tiles and the readings table show the change against the same conditions without faults.
5. **Where the refrigerant is** shows mass by component and how it moved.
6. **All readings** groups values the way a technician works through a system: low side, high side, indoor coil air, indoor coil heat removed (sensible, latent and total enthalpy removal, sensible heat ratio, condensed water), outdoor coil (air temperatures and enthalpy rejection), refrigerant distribution (share of the charge on the high and low side, each split into liquid and vapor; changes are in percentage points), compressor and refrigerant flow, and efficiency/diagnostics. Total enthalpy removal is the cooling capacity. COP and EER are compressor-only (fans and controls excluded); enthalpy rejection equals capacity plus compressor work reaching the refrigerant.
7. **Timeline**: choose a preset or add events (change a condition or fault severity to a value, starting at a time, over a ramp). *Quasi-steady* solves at every step (a few seconds) and shows the order in which symptoms appear; *Interpolated* is fast but moves every reading together. Hover or drag the charts, or use the play / pause / stop / loop buttons beside the gauges (on every tab; Play runs the timeline first if needed, Stop rewinds to the start). The whole page follows the selected moment. *Back to live* returns to the sliders.
8. **How it works** and the `?` buttons open fidelity notes; the `i` buttons open the fault guide with typical symptoms.

The model is calibrated so the design point (95 °F outdoor, 80 °F/67 °F indoor) has 10 °F superheat and 10 °F subcooling (TXV) or 12 °F superheat and 8 °F subcooling (piston). Absolute numbers are representative; trends are the point. See `docs/fidelity_register.md`.
