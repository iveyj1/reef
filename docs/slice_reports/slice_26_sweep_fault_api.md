# Slice 26 Report: Sweep and Fault Scenario API

Status: `[done]`

## Changes

- Added common `solve_scenario` dispatch used by the CLI and explorer.
- Added immutable `SweepAxis`, `SweepPoint`, and `SweepResult` contracts.
- Added approved parameter-path transformations for ambient, airflow, UA, compressor speed, controls, and charge.
- Added one- and two-dimensional Cartesian sweep execution.
- Preserved per-point solver/configuration failures.
- Added explicit fault transformations for heat-exchanger restrictions, compressor efficiency degradation, stuck TXV opening, and charge override.
- Added `examples/scenario_sweep.py`.

## Fault semantics

Faults change model parameters; they are not diagnostic labels. Remaining airflow/UA and efficiency multipliers must be in `(0, 1]`. TXV stuck opening must be in `[0, 1]` and requires a coupled scenario. Charge override is explicitly marked inventory-only and leaves performance unchanged.

## Demonstration

The example applies 70% remaining condenser airflow and sweeps outdoor dry bulb:

| Outdoor | Capacity | Compressor input | COP | Condensing temperature |
|---:|---:|---:|---:|---:|
| 30 °C | 4481 W | 1112 W | 4.031 | 46.30 °C |
| 35 °C | 4292 W | 1252 W | 3.428 | 51.28 °C |
| 40 °C | 4095 W | 1389 W | 2.948 | 56.22 °C |
| 45 °C | 3891 W | 1523 W | 2.555 | 61.13 °C |

These are model what-if results using assumed valve/UA inputs, not validation data.

## User demo/test procedure

```bash
PYTHONPATH=src python examples/scenario_sweep.py
PYTHONPATH=src python -m unittest tests.test_explorer -v
```

Expected: four successful CoolProp points with declining capacity/COP as outdoor temperature rises; six explorer API tests pass.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 60 tests.

Tests cover common dispatch, Cartesian ordering, structured failures, immutable fault application, fixed TXV opening, charge non-coupling, and fail-closed unsupported inputs.

## Comparison impact

No solver equation changed. Existing fixed and coupled results are reused through a common dispatcher. No fault scenario has ground-truth applicability, so no validation comparison is claimed.

## Next steps

1. `[next]` Build the initial web UI entirely over `run_sweep` and `solve_scenario`.
2. `[next]` Plot successful points and display failures without interpolation.
3. `[next]` Add JSON/CSV downloads with assumptions and fault annotations.
4. `[blocked]` Do not display charge-related performance effects until charge coupling is implemented and validated.

## Known limitations

- Sweeps accept at most two axes and retain full result dictionaries in memory.
- Compressor degradation transformations apply only to the constant-efficiency model.
- Fault combinations are applied in order and may be non-identifiable physically.
- No building load, automatic speed control, transient behavior, or seasonal integration is present.
