# Phase-Change Refrigeration Simulator Requirements and Functional Design v0.1

## 1. Purpose

Define the first target version of a simulator for residential vapor-compression phase-change refrigeration systems. Version 0.1 prioritizes a stable, physically coherent steady-state cycle model over detailed component geometry, transient behavior, or charge-coupled controls.

The simulator shall support engineering exploration of a residential air-conditioning cycle using R290 refrigerant, configurable component sizing, configurable air-side boundary conditions, and standard thermodynamic performance outputs.

## 2. Scope

### 2.1 In scope for v0.1

- Residential air-conditioning vapor-compression cycle.
- Steady-state operation.
- R290 refrigerant.
- Constant evaporator pressure control.
- Configurable refrigerant charge as an input and reporting/checking quantity.
- Compressor, evaporator, condenser, expansion valve, and liquid receiver/reservoir components.
- UA-based evaporator and condenser models.
- Moist-air evaporator inlet/outlet calculations.
- Basic refrigerant inventory estimates by component.
- Thermodynamic state-point output.
- Performance metrics including cooling capacity, compressor power, COP, and mass flow.
- Thermodynamic diagram data suitable for P-h and T-s plotting.

### 2.2 Explicitly out of scope for v0.1

- Transient simulation.
- Refrigeration cabinet/freezer/enclosure thermal model.
- Constant-superheat TXV control loop.
- Capillary tube or fixed-orifice flow model.
- Charge-coupled operating point solution.
- Detailed heat-exchanger geometry and circuiting.
- Refrigerant pressure drops.
- Compressor maps.
- Frost, defrost, condensate retention, or coil wetting dynamics.
- Oil circulation or oil/refrigerant property effects.
- Multi-refrigerant support beyond R290.
- Zeotropic blends, glide, contaminants, and non-condensables.
- Fan power modeling beyond optional user-specified constants.

## 3. System concept

The v0.1 system is a single-stage vapor-compression cycle:

1. Compressor raises vapor refrigerant from evaporator pressure to condenser pressure.
2. Condenser rejects heat to outdoor air and produces liquid or subcooled liquid.
3. Expansion valve throttles refrigerant isenthalpically to evaporator pressure.
4. Evaporator absorbs heat from indoor moist air and returns vapor to the compressor.
5. Liquid receiver/reservoir accounts for excess liquid charge but does not dynamically control the operating point.

## 4. Functional requirements

### 4.1 Operating mode

- The simulator shall solve one independent steady-state operating point per run.
- Runtime-changeable boundary conditions shall trigger a full steady-state recomputation.
- The simulator shall not retain dynamic state between steady-state solves except user configuration.

### 4.2 Supported system type

- The simulator shall support `residential_ac` as the v0.1 system type.
- Residential refrigeration shall be treated as a future extension using the same cycle framework with different loads and boundary conditions.

### 4.3 Refrigerant properties

- The simulator shall support refrigerant `R290`.
- The simulator should use a validated property backend, preferably CoolProp, for pressure, temperature, enthalpy, entropy, density, saturation, and quality calculations.
- All internal thermodynamic calculations shall use SI units.

### 4.4 Control model

- The simulator shall support constant evaporator pressure control.
- User input may specify evaporator saturation temperature instead of pressure; the simulator shall convert it to evaporator pressure using refrigerant saturation properties.
- Expansion shall be modeled as isenthalpic throttling to the evaporator pressure.
- Condenser pressure shall be solved or selected such that condenser heat rejection is consistent with compressor heat addition and condenser heat-transfer capability.

### 4.5 Configurable parameters

The simulator shall accept the following configuration inputs.

#### 4.5.1 System inputs

- `system_type`: initially `residential_ac`.
- `mode`: initially `steady_state`.
- `refrigerant`: initially `R290`.
- `charge_kg`: total refrigerant charge.

#### 4.5.2 Control inputs

At least one evaporator pressure definition:

- `evaporator_pressure_Pa`; or
- `evaporator_saturation_temperature_C`.

Optional control/design inputs:

- `superheat_K`, default implementation-dependent, recommended 5 K.
- `subcooling_K`, default implementation-dependent, recommended 0-5 K.

#### 4.5.3 Compressor inputs

- `displacement_m3_per_s` or equivalent capacity parameter.
- `isentropic_efficiency`.
- `volumetric_efficiency`.
- Optional `motor_efficiency` or electrical efficiency.

#### 4.5.4 Evaporator inputs

- `UA_W_per_K`.
- `airflow_m3_per_s` or mass airflow.
- `air_inlet_dry_bulb_C`.
- `air_inlet_dewpoint_C` or equivalent humidity input.
- Optional internal refrigerant volume for inventory estimation.

#### 4.5.5 Condenser inputs

- `UA_W_per_K`.
- `airflow_m3_per_s` or mass airflow.
- `air_inlet_dry_bulb_C`.
- Optional internal refrigerant volume for inventory estimation.

#### 4.5.6 Receiver inputs

- `volume_m3` or `volume_L`.
- Optional initial/maximum liquid fill assumptions for inventory reporting.

### 4.6 Runtime-changeable parameters

The simulator shall allow the following inputs to be changed and recomputed without redefining component models:

- Evaporator inlet dry-bulb temperature.
- Evaporator inlet dewpoint or humidity condition.
- Condenser inlet dry-bulb temperature.
- Evaporator airflow, if exposed.
- Condenser airflow, if exposed.

### 4.7 Outputs

#### 4.7.1 Thermodynamic state points

The simulator shall report state points at:

1. Compressor inlet / evaporator outlet.
2. Compressor outlet / condenser inlet.
3. Condenser outlet / expansion valve inlet.
4. Expansion valve outlet / evaporator inlet.
5. Optional intermediate saturated points used for plotting.

Each state point shall include where defined:

- Pressure.
- Temperature.
- Specific enthalpy.
- Specific entropy.
- Density.
- Vapor quality.
- Phase label.

#### 4.7.2 Performance outputs

The simulator shall report:

- Refrigerant mass flow rate.
- Cooling capacity.
- Condenser heat rejection.
- Compressor shaft power.
- Compressor electrical power if electrical efficiency is configured.
- COP cooling.
- Evaporating temperature.
- Condensing temperature.
- Superheat.
- Subcooling.

#### 4.7.3 Air-side outputs

For the evaporator:

- Inlet dry-bulb temperature.
- Inlet dewpoint.
- Inlet humidity ratio.
- Inlet moist-air enthalpy.
- Outlet dry-bulb temperature.
- Outlet dewpoint or relative humidity.
- Outlet humidity ratio.
- Outlet moist-air enthalpy.
- Total cooling capacity.
- Sensible cooling capacity.
- Latent cooling capacity, if condensation occurs.

For the condenser:

- Inlet dry-bulb temperature.
- Outlet dry-bulb temperature.
- Air-side heat gain.

#### 4.7.4 Inventory outputs

The simulator shall estimate and report:

- Evaporator vapor inventory.
- Evaporator liquid inventory.
- Condenser vapor inventory.
- Condenser liquid inventory.
- Receiver liquid inventory.
- Total estimated modeled inventory.
- Configured total charge.
- Charge surplus or deficit relative to estimated operating inventory.

Inventory shall be marked approximate in v0.1.

#### 4.7.5 Diagram outputs

The simulator shall produce data for:

- P-h diagram operating points.
- T-s diagram operating points.

Plot rendering may be provided directly or delegated to downstream tools, but state-point data must be available.

## 5. Component functional design

### 5.1 Compressor

The compressor shall be modeled as a steady-flow adiabatic compressor with user-provided efficiency parameters.

Functional behavior:

- Input: suction state, discharge pressure, displacement/capacity parameter, volumetric efficiency, isentropic efficiency.
- Calculate suction density from refrigerant properties.
- Calculate mass flow as volumetric throughput times suction density and volumetric efficiency.
- Calculate ideal isentropic discharge state at condenser pressure.
- Calculate actual discharge enthalpy using isentropic efficiency.
- Calculate compressor power from mass flow and enthalpy rise.

Recommended equations:

```text
m_dot = eta_v * displacement_rate * rho_suction
h_2s = h(p_discharge, s_suction)
h_2 = h_1 + (h_2s - h_1) / eta_isentropic
W_dot = m_dot * (h_2 - h_1)
```

### 5.2 Evaporator

The evaporator shall be modeled as a steady-state air-to-refrigerant heat exchanger.

Functional behavior:

- Refrigerant pressure is fixed by evaporator control.
- Refrigerant outlet is vapor with configured or calculated superheat.
- Air-side inlet condition is moist air.
- Heat transfer is limited by UA, airflow, refrigerant saturation temperature, and available air enthalpy change.
- If coil surface/effective refrigerant temperature is below air dewpoint, latent cooling shall be estimated.

For v0.1, a simplified effectiveness/UA or LMTD-style model is acceptable if it is stable and documented.

### 5.3 Condenser

The condenser shall be modeled as a steady-state refrigerant-to-air heat exchanger.

Functional behavior:

- Receives compressor discharge vapor.
- Rejects heat to condenser inlet air.
- Produces saturated liquid or subcooled liquid according to configured subcooling and heat-transfer capability.
- Condenser pressure/temperature is determined by energy balance with compressor heat and condenser UA/airflow.
- Air outlet temperature is calculated from heat rejection and air mass flow.

### 5.4 Expansion valve

The expansion valve shall be modeled as an ideal throttling device.

Functional behavior:

- Input pressure is condenser outlet pressure.
- Output pressure is evaporator pressure.
- Specific enthalpy is unchanged.
- Outlet quality is calculated from refrigerant properties.

### 5.5 Liquid receiver/reservoir

The receiver shall provide an approximate charge buffer.

Functional behavior:

- Receive excess modeled charge after evaporator and condenser inventory estimates.
- Report liquid inventory and available capacity.
- Do not alter operating point in v0.1 unless explicit validation bounds are violated.

## 6. Solver design

### 6.1 Unknowns

The minimum v0.1 solver shall determine:

- Condenser pressure or condensing temperature.
- Refrigerant mass flow rate.
- Compressor outlet state.
- Condenser outlet state.
- Expansion outlet state.
- Evaporator outlet state.
- Air outlet states.

### 6.2 Suggested solution approach

1. Convert input evaporator saturation temperature to evaporator pressure if needed.
2. Define compressor suction state from evaporator pressure and configured superheat.
3. Guess condensing temperature or condenser pressure.
4. Calculate compressor mass flow, discharge state, and compressor power.
5. Calculate condenser outlet state using condenser pressure and configured subcooling.
6. Calculate condenser heat rejection from refrigerant enthalpy difference.
7. Calculate condenser heat-transfer capability from UA and air-side model.
8. Iterate condensing pressure until refrigerant heat rejection and condenser heat-transfer capability match within tolerance.
9. Calculate expansion outlet from isenthalpic throttling.
10. Calculate evaporator refrigerant heat absorption.
11. Calculate evaporator air outlet condition from heat absorption and moist-air balance.
12. Estimate component refrigerant inventory and receiver surplus/deficit.
13. Emit outputs and diagnostics.

### 6.3 Numerical requirements

- Solver shall expose convergence status.
- Solver shall expose residuals for condenser and evaporator energy balances.
- Solver shall fail gracefully if inputs are physically impossible.
- Solver shall enforce basic bounds: condenser pressure greater than evaporator pressure, positive airflow, positive UA, valid efficiency range, and valid refrigerant states.

## 7. Input/output interface

### 7.1 Configuration format

The simulator should accept structured input such as YAML or JSON.

Example:

```yaml
system_type: residential_ac
mode: steady_state
refrigerant: R290
charge_kg: 0.35

control:
  evaporator_saturation_temperature_C: 5.0
  superheat_K: 5.0
  subcooling_K: 3.0

compressor:
  displacement_m3_per_s: 0.000018
  isentropic_efficiency: 0.65
  volumetric_efficiency: 0.75

evaporator:
  UA_W_per_K: 900
  airflow_m3_per_s: 0.45
  air_inlet_dry_bulb_C: 27
  air_inlet_dewpoint_C: 16
  internal_volume_L: 0.8

condenser:
  UA_W_per_K: 1200
  airflow_m3_per_s: 0.65
  air_inlet_dry_bulb_C: 35
  internal_volume_L: 1.0

receiver:
  volume_L: 0.3
```

### 7.2 Result format

The simulator should emit structured results such as JSON or YAML.

Top-level result groups:

- `status`.
- `performance`.
- `state_points`.
- `air`.
- `inventory`.
- `diagram_points`.
- `diagnostics`.

## 8. Validation and acceptance criteria

A v0.1 implementation is acceptable when it can:

- Run a residential AC steady-state R290 case without numerical failure.
- Produce physically ordered state points around a vapor-compression cycle.
- Maintain condenser pressure above evaporator pressure.
- Produce positive compressor power for cooling operation.
- Produce positive cooling capacity under normal AC boundary conditions.
- Conserve refrigerant-side energy across compressor, condenser, expansion valve, and evaporator within solver tolerance.
- Produce plausible air-side outlet states without supersaturation or impossible humidity values.
- Report inventory estimates and clearly mark them approximate.
- Provide diagram-ready P-h and T-s point data.

## 9. Deferred v0.2 candidates

Potential v0.2 features include:

- Constant superheat expansion-valve control.
- Capillary tube or fixed-orifice flow model.
- Charge-coupled operating point solution.
- Residential refrigeration cabinet/enclosure model.
- Transient simulation.
- Compressor map support.
- Pressure-drop models.
- Detailed heat-exchanger geometry.
- Additional refrigerants.
- Fan power and external static pressure modeling.

## 10. Design principle

Version 0.1 shall favor stable calculations, transparent assumptions, and extensibility over high-fidelity component detail. Refrigerant charge shall be treated as an approximate reporting and diagnostic quantity, not the primary determinant of the operating point.
