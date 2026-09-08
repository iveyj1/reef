# Steady-State Scenario Explorer Requirements v0.1 Draft

## 1. Purpose

Provide an interactive and programmatic what-if layer over Reef fixed-suction v0.1 and coupled-TXV v0.2-development models. Users shall compare a baseline with changes in ambient conditions, component parameters, and explicitly parameterized faults.

The explorer is a steady-state screening tool. It shall not represent independent sweep points as a transient sequence, identify field faults from symptoms, or claim predictive validation.

## 2. Initial capabilities

- Run one assembled scenario through a common API.
- Sweep one or two approved scalar parameters over explicit user values.
- Preserve each point as success or structured failure; never interpolate across failed points.
- Apply named fault transformations with explicit severity/value.
- Compare baseline and modified scenarios without mutating either input.
- Return JSON-compatible results suitable for CLI, web UI, tables, and plots.
- Retain model version, assumptions, residuals, and validation limitations.

## 3. Approved ambient and operating sweep parameters

Initial parameter paths:

- `evaporator.air.inlet_dry_bulb_c`.
- `evaporator.air.inlet_dewpoint_c`.
- `evaporator.air.airflow_m3_per_s`.
- `condenser.air.inlet_dry_bulb_c`.
- `condenser.air.inlet_dewpoint_c`.
- `condenser.air.airflow_m3_per_s`.
- `evaporator.ua_w_per_k`.
- `condenser.ua_w_per_k`.
- `compressor.speed_rev_per_s`.
- `control.superheat_k`.
- `control.subcooling_k`.
- `charge_kg`, with an inventory-only warning.

Unknown parameter paths shall fail closed.

## 4. Initial fault transformations

- Condenser airflow restriction: explicit remaining-flow fraction.
- Condenser UA degradation: explicit remaining-UA fraction.
- Evaporator airflow restriction: explicit remaining-flow fraction.
- Evaporator UA degradation: explicit remaining-UA fraction.
- Compressor isentropic-efficiency multiplier, efficiency model only.
- Compressor volumetric-efficiency multiplier, efficiency model only.
- TXV stuck at explicit opening, coupled model only.
- Refrigerant charge override, explicitly inventory-only.

Fractions shall have no hidden defaults and shall be validated. Fault transformations describe parameter changes, not diagnosed causes.

## 5. Structured sweep output

Each point shall include:

- coordinate values;
- success/failure status;
- complete simulation result on success;
- error class and message on failure.

The sweep shall include axis definitions, total/success/failure counts, cycle-model identity, and applied fault annotations.

## 6. Required UI behavior

A subsequent web interface shall provide:

- baseline scenario loading/editing;
- one- and two-axis sweep controls;
- named fault controls with physical parameter descriptions;
- baseline-versus-modified plots;
- capacity, power, COP, pressures/temperatures, air condition, and valve-regime views;
- selected-point P–h and T–s data views;
- visible failed-point markers/messages;
- CSV/JSON export;
- persistent development/validation and R290 safety warnings.

## 7. Explicit limitations

- Charge changes shall not show performance effects until charge-coupled closure is implemented and validated.
- Compressor maps shall retain exact applicability checks.
- Zero airflow is outside the current steady heat-exchanger model and shall fail rather than be replaced by a small hidden value.
- Sweeps are independent steady states, not weather or fault time series.
- Seasonal ratings, thermostat cycling, variable-speed control scheduling, and building-load matching are deferred.

## 8. Acceptance for the API slice

- Baseline scenario solve matches direct solver output.
- One- and two-dimensional Cartesian sweeps return deterministic coordinates.
- Invalid points are retained as structured failures.
- Fault transforms are immutable, explicit, and tested.
- TXV stuck opening activates a fixed opening bound when a limited root exists.
- Charge override leaves performance unchanged and changes inventory reporting only.
- Existing 54-test simulator gate remains passing.
