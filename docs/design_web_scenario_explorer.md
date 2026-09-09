# Web Scenario Explorer Design

## Goal

Provide a dependency-free local web interface for one-dimensional steady-state ambient/parameter sweeps and one explicit fault transformation. Keep all simulation logic in the tested explorer API.

## Server

`reef-web SCENARIO` starts a standard-library `ThreadingHTTPServer`, bound to `127.0.0.1` by default.

- `GET /` serves one packaged static HTML application.
- `GET /api/options` serves approved parameter/fault names and model metadata.
- `POST /api/sweep` accepts one or two axes, approved baseline overrides, and zero or one fault, then returns baseline and modified `SweepResult` documents.
- `POST /api/operating-point` accepts approved overrides and an optional fault for the automatically solved system diagram.

The scenario is loaded only at process startup. Requests cannot select arbitrary filesystem paths. Request bodies have a size limit. Unknown routes, malformed JSON, unknown parameters, and unsupported faults return structured HTTP errors.

## Browser behavior

- Inspect an interactive compressor/condenser/expansion-device/evaporator schematic with key refrigerant and air conditions.
- Change component-local approved sliders and automatically solve the resulting operating point.
- Inspect loaded baseline parameters with labels, units, effect scope, and provenance.
- Edit approved baseline parameters before calculation.
- Select one or two approved sweep parameters, ranges, and point counts.
- Optionally select one named fault with explicit value guidance.
- Run baseline and modified sweeps.
- Plot one-axis capacity, compressor power, COP, evaporating temperature, and condensing temperature as baseline/fault SVG lines.
- Render two-axis capacity heatmap tables for baseline and fault scenarios.
- List every point in a table; failures remain visible with error messages.
- Select a successful point to inspect status, performance, air, inventory, diagnostics, and P–h/T–s coordinates as JSON.
- Download complete JSON or flattened CSV.
- Permanently display steady-state, validation, charge, and R290 safety limitations.

## Non-goals

- No remote/multi-user deployment or authentication.
- No arbitrary Python expressions or unrestricted parameter paths.
- No browser-side thermodynamic calculation.
- No charge-performance fault curves.
- No building load, automatic speed control, seasonal, or transient model.

## Test plan

- Request parser/executor with ideal backend.
- Baseline/fault output, baseline overrides, two-axis requests, and inventory-only metadata.
- Invalid parameter/fault and request-size behavior.
- Static page contains controls, warnings, plot targets, and download actions.
- Existing simulation and explorer tests remain passing.
