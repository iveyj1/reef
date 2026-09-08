# Slice 14 Report: Compressor Component Boundary

Status: `[done]`

## Changes

- Added draft v0.2 coupled-cycle requirements.
- Added `src/reef/compressor.py` with a typed `CompressorOperatingPoint` and common `CompressorModel` protocol.
- Extracted the existing efficiency and map implementations into concrete compressor models.
- Centralized compressor model assembly and map/fraction correspondence checks.
- Changed the cycle solver to consume the common compressor contract.

## Behavior and physical basis

No compressor or cycle equation changed. The efficiency model retains displacement/density mass flow and isentropic/motor efficiency accounting. The map model retains exact-condition interpolation and the explicit electrical-power-to-refrigerant fraction.

The nominal CoolProp regression is bit-for-bit unchanged for cooling capacity, compressor electrical input, COP, and condensing temperature:

- 3572.799262 W cooling.
- 1133.867855 W compressor electrical input.
- COP 3.150984.
- 46.316598 °C condensing temperature.

Comparison conclusions are unchanged.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop
PYTHONPATH=src python -m unittest discover -s tests -v
```

Expected: the existing v0.1 result schema and numbers remain unchanged; 28 tests pass.

## Automated checks

- Full unit suite: pass, 28 tests.
- Nominal CoolProp numerical regression against the committed v0.1 audit values: exact match for the four values listed above.

## Next steps

1. `[next]` Select and document an expansion-device pressure-flow basis.
2. `[next]` Implement the typed valve operating-point contract and independent tests.
3. `[later]` Add the bounded three-variable regulating-regime solve.
4. `[blocked]` Actual charge diagnosis remains blocked by inventory and validation data.

## Limitations

This is behavior-preserving architecture work. Evaporating pressure and superheat remain prescribed in `solve_residential_ac`; no new coupled-cycle claim is made.
