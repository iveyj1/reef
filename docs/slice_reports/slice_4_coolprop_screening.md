# Slice 4 Report: CoolProp Screening

Status: `[done]`

## Changes and physical basis

- Added CoolProp 8.0 as the engineering runtime dependency.
- Added a refrigerant-backend critical-temperature contract.
- Bounded condenser saturation-pressure iteration below the critical point. Saturation states do not exist above the critical temperature; the previous fixed upper bracket was physically invalid for R290.
- Added an optional CoolProp integration test against the screening envelope.

The nominal component parameters were not changed after viewing the CoolProp result.

## Comparison

At 35 C condenser inlet with the existing example, CoolProp predicts 3.57 kW cooling, 1.14 kW compressor electrical input, compressor-only COP 3.14, 46.5 C condensing temperature, 12.9 K evaporator air drop, and 7.9 K condenser air rise. All directly comparable broad screening checks pass. Compressor COP is not compared to whole-unit efficiency data. This is a plausibility result, not validation, because the fixture is not one measured appliance and several component inputs are assumptions.

## User demo/test procedure

```bash
python -m pip install -e .
reef-sim examples/nominal_v0_1.json \
  --compare tests/fixtures/residential_ac_1ton_screening_envelope.json
```

Expected: `comparison.all_within_range` is true, `engineering_comparison_ready` is true, and `validation_claim_allowed` remains false.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, including CoolProp comparison when installed.

## Next steps

1. `[next]` Acquire primary-source R290 appliance or compressor measurements.
2. `[later]` Add another refrigerant only if it materially improves available reference data.

## Known limitations

The cloned CoolProp source build failed because Python 3.14 development headers are absent. The published CoolProp 8.0.0 ABI3 wheel installed and was used instead.
