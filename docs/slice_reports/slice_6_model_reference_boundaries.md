# Slice 6 Report: Model/Reference Boundaries

Status: `[done]`

## Changes and basis

- Replaced ambiguous `displacement_m3_per_s` with geometric `swept_volume_m3_per_rev` and `speed_rev_per_s`; volumetric throughput is their product. This follows compressor kinematics and prepares for variable-speed data.
- Renamed `cop_cooling` to `compressor_cop_cooling`.
- Added optional indoor fan, outdoor fan, and controls power inputs.
- Added whole-unit electrical power and EER output only when all three auxiliary inputs are known. Unknown inputs propagate as unavailable rather than zero.

These are accounting and dimensional corrections. No thermodynamic equation, component efficiency, UA, speed, or swept volume was changed.

## Comparison impact

The CoolProp cycle values are numerically unchanged:

- Cooling capacity: 3.567 kW.
- Compressor electrical input: 1.137 kW.
- Compressor cooling COP: 3.137.
- Discharge temperature: 67.4 C.

The broad screening envelope still passes. The Wu et al. capacity discrepancy remains. Whole-unit power and EER remain excluded because the published test does not separate auxiliary powers and the example does not assume them. This avoids changing inputs merely to fit the paper.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json \
  --backend coolprop \
  --compare tests/fixtures/r290_inverter_ac_wu_2021_partial.json
```

Inspect `performance.compressor_cop_cooling`, `whole_unit_power_complete`, `whole_unit_electrical_power_w`, and `whole_unit_eer_w_per_w`.

Expected: compressor COP is reported; whole-unit values are `null` and completeness is false; the published capacity discrepancy remains.

To exercise complete accounting, add:

```json
"auxiliary_power": {
  "indoor_fan_power_w": 80.0,
  "outdoor_fan_power_w": 100.0,
  "controls_power_w": 20.0
}
```

These numbers are only a demonstration. They are not defaults or validated values.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 14 tests.

## Next steps

1. `[next]` Define compressor map input and interpolation contracts before implementing a map.
2. `[next]` Improve wet-coil bypass/contact behavior from a cited formulation.
3. `[later]` Improve two-phase inventory only after selecting a void-fraction model.

## Known limitations

- Constant auxiliary power does not represent fan curves or speed control.
- Fixed compressor efficiencies remain unsuitable for extrapolation.
- The partial published dataset still lacks conditions required for a matched test.
