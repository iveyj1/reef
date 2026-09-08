# Slice 12 Report: Uncertainty-Aware Charge Compatibility

Status: `[done]`

## Changes and physical basis

- Replaced ambiguous charge surplus/deficit wording with nominal unallocated charge after receiver fill.
- Default charge assessment is `indeterminate`.
- Added optional modeled-inventory relative uncertainty and unmodeled refrigerant volume.
- When both are explicit, compatible charge is bounded using modeled inventory uncertainty, minimum modeled-cycle vapor density, maximum modeled-cycle liquid density, and receiver capacity.
- Output explicitly states that classification does not diagnose actual undercharge or overcharge.

The method uses `mass = density * volume` and bounded phase assumptions. It adds no fitted coefficients and charge still does not affect the operating point.

## Demonstration

The nominal example omits uncertainty inputs and therefore reports `indeterminate`.

For demonstration only, setting 50% modeled-inventory uncertainty and 0.2 L unmodeled volume produces:

- Compatible minimum: about 0.045 kg.
- Compatible maximum: about 0.372 kg.
- Configured charge: 0.350 kg.
- Classification: `within_uncertain_compatible_range`.

These assumptions are not defaults and are not validation data. The wide range demonstrates why the prior nominal unallocated 0.126 kg cannot establish overcharge.

## User demo/test procedure

Default behavior:

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop \
  | python -m json.tool
```

Inspect `inventory.charge_assessment`. Expected: `classification` is `indeterminate`, bounds are `null`, and reasons identify both missing inputs.

To exercise bounded behavior, add this top-level JSON object to a copy of the scenario:

```json
"inventory_uncertainty": {
  "modeled_relative_uncertainty": 0.5,
  "unmodeled_refrigerant_volume_m3": 0.0002
}
```

Expected: finite ordered bounds and `diagnoses_actual_undercharge_or_overcharge: false`.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 26 tests.

Tests cover default indeterminate behavior, ordered explicit bounds, low/high classification, and refusal to claim actual diagnosis.

## Comparison impact

None. Refrigerant cycle, compressor-map checks, wet-coil output, and ground-truth comparisons are unchanged.

## Next steps

1. `[next]` Audit v0.1 implementation against requirements and write the user guide.
2. `[later]` Add connecting-line and accumulator component volumes/states.
3. `[blocked]` Actual undercharge/overcharge diagnosis requires charge-coupled operating-point behavior and validated inventory data.

## Known limitations

- Unknown volume density is bounded only by representative modeled cycle vapor/liquid densities.
- Oil dissolution, headers, phase slip, thermal gradients, and receiver vapor are omitted.
- User-supplied uncertainty can be incorrect; classification is conditional on it.
