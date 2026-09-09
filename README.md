# Reef

Reef v0.1 is a steady-state R290 vapor-compression residential air-conditioning cycle simulator. It combines CoolProp refrigerant properties, efficiency- or map-based compressor behavior, UA heat exchangers, moist-air cooling/dehumidification, approximate refrigerant inventory, and JSON/CLI interfaces.

**Status:** exploratory and screening use. It is not a validated rating, safety, equipment-certification, or refrigerant-charge diagnostic tool.

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
reef-sim examples/nominal_v0_1.json > result.json
```

Without installation:

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop
```

Run tests:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Documentation

- [User guide and model overview](docs/user_guide.md)
- [v0.1 requirements and architecture audit](docs/v0_1_requirements_architecture_audit.md)
- [v0.2 architecture and model audit](docs/v0_2_architecture_model_audit.md)
- [Requirements and functional design](requirements/phase_change_refrigeration_simulator_v0_1.md)
- [Development slice reports](docs/slice_reports/)

CoolProp is required for engineering calculations. The included idealized property backend exists only for deterministic software tests.

## Experimental v0.2 coupling

`examples/coupled_v0_2.json` and `examples/coupled_v0_2.py` demonstrate the in-development TXV solver, which solves evaporating temperature from the evaporator balance and enforces compressor/valve mass continuity. Its valve effective area is an explicit unvalidated assumption; this API is not part of the v0.1 release contract.

```bash
reef-sim examples/coupled_v0_2.json > coupled-result.json
PYTHONPATH=src python examples/scenario_sweep.py
```

The scenario sweep API preserves failed points and supports explicit condenser/evaporator restriction, compressor-efficiency, stuck-TXV, and inventory-only charge transformations.

Launch the local web explorer:

```bash
reef-web examples/coupled_v0_2.json
```

The server binds to loopback only and opens `http://127.0.0.1:8765/` by default. The UI includes an interactive component/system diagram with automatically solved sliders, plus approved baseline edits, one-axis plots, two-axis capacity heatmaps, explicit fault overlays, failed-point inspection, selected-point P–h/T–s paths, engineering-limit views, and downloads.
