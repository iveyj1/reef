# Slice 28 Report: Parameter Visibility and Two-Axis UI

Status: `[done]`

## Changes

- Added typed sweep-parameter metadata: label, unit, valid range, effect scope, and scenario-value getter.
- Exposed loaded baseline values, provenance, validation status, and model assumptions through `/api/options`.
- Added fail-closed approved baseline overrides to `/api/sweep`.
- Extended web requests to one or two distinct axes with a 101-point combined limit.
- Added baseline input table and controlled editing.
- Added unit-aware axis labels and fault-specific value guidance.
- Added baseline/fault two-axis capacity heatmaps with selectable successful cells and visible failed cells.
- Retained backward compatibility with the initial one-axis request shape.

## User demo/test procedure

```bash
reef-web examples/coupled_v0_2.json
```

1. Inspect baseline inputs and assumptions.
2. Change condenser UA from 1100 to 900 W/K.
3. Sweep outdoor dry bulb from 30 to 45 °C with four points.
4. Enable axis 2 and sweep outdoor airflow around its baseline with three points.
5. Optionally apply 0.7 condenser airflow remaining fraction.
6. Run and inspect baseline/fault capacity heatmaps and point details.

Expected: 12 points per series, unless a point is physically/configurationally infeasible. Failures appear as red `FAIL` cells and table rows rather than interpolated values.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 66 tests.

Additional tests cover metadata/getters, units, baseline values, two-axis web execution, approved overrides, duplicate-axis rejection, and browser controls. Browser JavaScript passes `node --check`.

## Physical/comparison impact

None. Overrides use the same immutable approved setter registry as sweeps. The UI and web API add no thermodynamic equations. Displayed heatmaps remain model what-if results, not validated fault signatures.

## Next steps

1. `[next]` Derive and display explicit engineering-limit warnings.
2. `[next]` Render selected-point P–h and T–s diagrams from existing coordinates.
3. `[next]` Add pressure, air-side, and residual summary cards.
4. `[blocked]` Keep charge-performance controls unavailable pending charge-coupled physics and validation.

## Known limitations

- Two-axis UI heatmaps initially show cooling capacity only; complete metrics remain in the point table/download.
- At most one fault transformation is exposed by the browser.
- Baseline editing is limited to the approved sweep registry, not every scenario field.
- Raw P–h/T–s coordinates are still shown only in selected-point JSON.
- Full result payload size grows with Cartesian point count.
