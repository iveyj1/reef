# Slice 19 Report: Coupled JSON and CLI

Status: `[done]`

## Changes

- Added `ScenarioDefinition`, `load_scenario_json`, and `scenario_from_mapping`.
- Added top-level `cycle_model` selection.
- Added required coupled `expansion_device` and `coupled_solver` blocks.
- Changed the CLI to assemble and run fixed-suction or coupled models.
- Added `status.model_version`, `status.result_schema_version`, and explicit fixed-suction cycle identity.
- Added `examples/coupled_v0_2.json` and user documentation.

Omitted `cycle_model` remains `fixed_suction_v0_1`, so existing v0.1 JSON and CLI commands are backward compatible. Coupled blocks on a fixed scenario fail closed. `load_config_json` rejects a coupled file to prevent accidentally running it with the fixed solver; use `load_scenario_json` for model assembly.

## User demo/test procedure

```bash
reef-sim examples/nominal_v0_1.json --compact
reef-sim examples/coupled_v0_2.json --compact
```

Without installation:

```bash
PYTHONPATH=src python -m reef.cli examples/coupled_v0_2.json --backend coolprop
```

Expected fixed result: `model_version: "0.1"`, `cycle_model: "fixed_suction_v0_1"`.

Expected coupled result: `model_version: "0.2-dev"`, a coupled cycle model, active `txv_regime`, valve outputs, and coupled residuals.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 42 tests.

CLI tests cover legacy fixed JSON, explicit coupled JSON, version fields, invalid block correspondence, and coupled residual closure.

## Physical/comparison impact

No numerical equation changed. Existing v0.1 numerical and comparison behavior is preserved. Coupled validation status remains unchanged and no ground-truth comparison is claimed.

## Next steps

1. `[next]` Reject unknown JSON fields instead of ignoring top-level/component typos.
2. `[next]` Strengthen finite and environmental input bounds.
3. `[next]` Extract shared heat-exchanger calculations from private v0.1 solver internals.
4. `[blocked]` Coupled engineering validation still requires applicable valve and system data.

## Known limitations

- Compressor map assets and map shell-energy fraction remain CLI/API arguments rather than scenario-contained assets.
- Result schema version labels the additive JSON organization but no formal JSON Schema file exists yet.
- Coupled configuration is developmental and may change before a stable v0.2 release.
