# Slice 27 Report: Initial Web Scenario Explorer

Status: `[done]`

## Changes

- Added `reef-web` command and standard-library loopback HTTP server.
- Added packaged responsive HTML/SVG browser UI with no new runtime dependency.
- Added approved parameter range and point-count controls.
- Added one optional explicit fault transformation.
- Added baseline-versus-modified plots for capacity, compressor input, COP, and evaporating/condensing temperature.
- Added point table, persistent failed-point messages, selected full-result view, and JSON/CSV downloads.
- Added API options and sweep endpoints with request-size and point-count limits.
- Added loopback-only binding and basic browser security headers.

## User demo/test procedure

```bash
python -m pip install -e .
reef-web examples/coupled_v0_2.json
```

Expected: browser opens at `http://127.0.0.1:8765/`. Select outdoor dry bulb from 30 to 45 °C, four points, and optionally condenser airflow remaining fraction 0.7. Run the sweep and inspect plots/table. Select a successful row for complete JSON details; use JSON/CSV buttons for downloads.

Headless/manual API check:

```bash
reef-web examples/coupled_v0_2.json --backend ideal --no-browser
curl http://127.0.0.1:8765/api/options
```

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 63 tests.

Tests cover browser content, API options, baseline/fault execution, inventory-only charge metadata, local HTTP routes, and oversized-request rejection.

## Physical/comparison impact

None. The UI calls `run_sweep`; it contains no thermodynamic calculations. Existing model results and comparison status are unchanged.

## Next steps

1. `[next]` Display and safely edit loaded baseline parameters.
2. `[next]` Add two-axis heatmap/table controls.
3. `[next]` Add parameter units and fault-specific guidance.
4. `[later]` Add selected-point thermodynamic diagrams rather than raw coordinates.
5. `[blocked]` Keep charge performance disabled until charge-coupled validation exists.

## Known limitations

- One sweep axis and one fault per browser request; the API supports two axes and multiple ordered faults.
- Selected P–h/T–s data are shown as JSON rather than rendered cycle diagrams.
- Full result dictionaries make large sweeps/downloads sizeable.
- Server is local-only and has no authentication or multi-user support.
- Fault curves are model scenarios, not diagnoses or validated fault signatures.
