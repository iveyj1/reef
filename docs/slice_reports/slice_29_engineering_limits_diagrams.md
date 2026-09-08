# Slice 29 Report: Engineering-Limit Views and Cycle Diagrams

Status: `[done]`

## Changes

- Added typed `EngineeringLimitAssessment` and `assess_engineering_limits` API.
- Annotated successful web sweep points with explicit assessments.
- Added pressure-ratio and discharge-temperature observations marked `not_assessed` when manufacturer limits are absent.
- Added model-boundary assessments for TXV saturation, nonpositive superheat, backend saturation-limit margin, and possible evaporator surface freezing.
- Added condenser residual information explicitly labeled as solver closure rather than equipment validation.
- Added selected-point pressure, discharge temperature, evaporator outlet-air, and residual cards.
- Added P–h and T–s SVG cycle-path views using existing reported coordinates; P–h pressure uses logarithmic scaling.

## Boundary rationale

No empirical warning threshold was tuned. TXV warnings use the solver regime. Superheat uses the 0 K phase boundary. Possible freezing uses the 0 °C water freezing point. Critical margin uses the backend's maximum saturation temperature. Pressure ratio and discharge temperature cannot be classified without applicable compressor manufacturer limits.

## User demo/test procedure

```bash
reef-web examples/coupled_v0_2.json
```

Run a sweep and select any successful point. Expected: summary cards, seven engineering assessments, P–h and T–s paths, and complete JSON. Apply `txv_stuck_opening_fraction = 0.45` with the ideal development backend to exercise a valve-saturation warning where a limited root exists.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 69 tests.

Tests cover nominal unassessed manufacturer limits, pressure-ratio observation, nominal model boundaries, valve-limited warning, freezing-boundary warning, and web annotation. Browser JavaScript passes `node --check`.

## Physical/comparison impact

No cycle equation or operating point changed. Assessments consume reported results. Diagram paths connect state points and do not add saturation domes or interpolate property data. No new validation claim is made.

## Next steps

1. `[next]` Define quantitative v0.2-development-preview acceptance criteria.
2. `[next]` Publish formal fixed/coupled/scenario-sweep JSON Schemas.
3. `[later]` Allow user-provided documented equipment limits with provenance.
4. `[later]` Add saturation domes only from the active engineering property backend.

## Known limitations

- Pressure-ratio and discharge-temperature safety cannot be assessed without equipment data.
- Apparatus-dewpoint freezing is a screening flag, not a local frost accumulation model.
- P–h/T–s views show cycle paths only, not phase envelopes.
- Failed points contain only their solver/configuration error and no synthetic assessments.
