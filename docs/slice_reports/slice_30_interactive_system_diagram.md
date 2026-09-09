# Slice 30 Report: Interactive System Diagram

Status: `[done]`

## Changes

- Added a system-diagram view showing evaporator → compressor → condenser → expansion device → evaporator flow.
- Added four key refrigerant condition displays with absolute pressure, temperature, phase, and quality.
- Added component capacity, heat rejection, compressor input, COP, mass flow, valve regime/opening, and air-condition displays.
- Added component-local sliders for indoor/outdoor dry bulb, airflow, UA, compressor speed, and superheat target.
- Added advanced indoor dewpoint and subcooling sliders.
- Added an explicit coupled-model stuck-TXV opening control using the existing parameterized fault transformation.
- Added `POST /api/operating-point` over the common immutable scenario and solver APIs.
- Added 400 ms input debounce, immediate solve on slider release/change, request sequence handling, reset, solving state, and fail-closed result clearing.
- Reused engineering-limit and P–h/T–s views below the schematic.

## Slider semantics

Slider minima/maxima are convenience exploration spans generated around loaded values. They are not equipment limits, validated operating envelopes, or property guarantees. Model constraints are displayed separately and remain enforced. Fixed opening is a stuck-valve what-if scenario, not normal TXV regulation.

## User demo/test procedure

```bash
reef-web examples/coupled_v0_2.json
```

Expected initial view: four component cards and four solved pressure/temperature locations. Move outdoor dry bulb, condenser airflow, or compressor speed; the status changes to pending/solving and the operating point updates automatically. Enable fixed TXV opening to see the reported regulating limit where a limited root exists. Enter an invalid combination such as indoor dry bulb below indoor dewpoint; the diagram clears calculated values and displays the error. Reset restores loaded values.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 71 tests.

Tests cover operating-point overrides, immutable loaded scenario state, engineering annotations, fixed-TXV fault operation, HTTP operating-point execution, exploration-span metadata, and required diagram content. Browser JavaScript passes `node --check`.

## Physical/comparison impact

None. The endpoint calls `solve_scenario`; controls use approved immutable setters and existing fault transformations. The schematic depicts thermodynamic connectivity only. No piping geometry, pressure drop, controls sequence, safety hardware, or installation guidance is implied.

## Next steps

1. `[next]` Define quantitative v0.2-development-preview acceptance criteria.
2. `[next]` Publish formal fixed/coupled/sweep/operating-point JSON Schemas.
3. `[later]` Add optional documented equipment limits with source/provenance.
4. `[later]` Consider server-side request coalescing if measured interactive workloads create concurrent solve pressure.

## Known limitations

- Browser stale-response rejection does not cancel a calculation already executing on the server.
- Slider spans are local conveniences and may include infeasible points.
- The schematic is not spatially representative and omits piping, headers, accumulator, controls wiring, and safety devices.
- Fixed-suction expansion behavior has no valve opening; unavailable values display as such.
- Compressor-map speed changes continue to fail outside exact map applicability.
