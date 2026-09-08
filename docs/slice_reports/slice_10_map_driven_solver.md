# Slice 10 Report: Map-Driven Compressor Solver

Status: `[done]`

## Changes and physical basis

- Added explicit compressor `model` selection: `efficiency` or `map`.
- Map mode uses manufacturer mass flow and electrical input during each condenser-pressure iteration.
- Added mandatory `map_power_to_refrigerant_fraction`; discharge enthalpy rise is the specified refrigerant share of electrical input divided by mapped mass flow.
- Reports electrical power not transferred to refrigerant separately. It is not automatically labeled shell heat because motor and shell loss paths are not measured.
- Constrained condenser iteration to compressor-map condensing-temperature bounds.
- Added exact saturated-liquid handling for zero-subcooling rating conditions.
- Keeps mapped cooling capacity independent from cycle enthalpy capacity and reports the difference.

No default power-transfer fraction was introduced. No parameter was fitted to force map agreement.

## Map integration demonstration

`examples/secop_sce21_map_cycle.json` matches the Secop rating suction condition:

- Evaporating temperature: 5 C.
- Return gas: 32 C, therefore superheat 27 K.
- Subcooling: 0 K.
- Speed: 50 rev/s.

The demonstration uses an explicit, unvalidated 0.90 electrical-power-to-refrigerant fraction. Its condenser UA is an illustrative value selected to keep the solved operating point inside the available 45-55 C map range; it is not a fitted equipment model.

Result:

- Solved condensing temperature: 47.14 C.
- Mapped/interpolated electrical input: 869.7 W.
- Cooling capacity from cycle enthalpies: 2694.2 W.
- Independently interpolated map capacity: 2700.1 W.
- Difference: -5.9 W, or about -0.22%.
- Condenser energy residual: below 0.001 W.

The close capacity agreement follows consistent mass flow and rating states; map capacity is not used to force the cycle result.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/secop_sce21_map_cycle.json \
  --backend coolprop \
  --compressor-map tests/fixtures/secop_sce21mndx_r290_map.json \
  --map-power-to-refrigerant-fraction 0.90
```

Expected: `status.compressor_model` is `map`; condensing temperature remains within 45-55 C; `map_cycle_capacity_difference_w` is approximately -5.9 W; shaft power is `null` because the map does not report it.

Omitting `--map-power-to-refrigerant-fraction` must fail.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 23 tests.

Tests cover map energy accounting, condenser closure, independent capacity difference, and missing-fraction failure.

## Comparison impact

The original nominal efficiency-model scenario and Wu et al. comparison are unchanged. The new map scenario compares only with the Secop compressor data under matching map rating conditions.

## Next steps

1. `[next]` Add a cited wet-coil bypass-factor/apparatus-dewpoint formulation.
2. `[later]` Obtain compressor shell calorimetry before assigning a physical default to the power-transfer fraction.
3. `[blocked]` Do not use map mode at 5 K superheat with this map; its fixed return-gas condition requires 27 K at 5 C evaporating.

## Known limitations

- The 0.90 power-transfer fraction is a user assumption, not Secop data.
- The map has one speed and only two condensing-temperature planes.
- Efficiency-model fields and map-mode fields share one configuration structure, though validation rejects efficiency parameters in map mode.
