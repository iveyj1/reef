# Slice 23 Report: Reporting and Inventory Separation

Status: `[done]`

## Changes

- Added `src/reef/inventory.py` with typed `InventoryEstimate`.
- Added `src/reef/reporting.py` with typed `SolvedOperatingPoint` and shared JSON assembly.
- Reduced `solver.py` to fixed-suction state construction and cycle closure.
- Changed the coupled solver to report its converged states directly rather than invoke the fixed solver again.
- Retained coupled valve/regime fields as additive diagnostics after common assembly.

## Architecture effect

Cycle equations now produce typed operating states before serialization. Reporting cannot alter the solved operating point, and inventory remains downstream diagnostic accounting. The coupled solver no longer repeats condenser and compressor solves solely for output.

## Numerical behavior

No model equation changed. Relative to Slice 22 documented CoolProp values:

- Fixed v0.1 nominal values are identical.
- Coupled capacity differs only at approximately `1e-12 W` from floating-point temperature reconstruction.
- Coupled compressor input and temperatures differ only at machine-roundoff scale.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop --compact
PYTHONPATH=src python -m reef.cli examples/coupled_v0_2.json --backend coolprop --compact
PYTHONPATH=src python -m unittest tests.test_inventory -v
```

Expected: unchanged schema 1.0 output and typed inventory test passes.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 50 tests.

## Comparison impact

None. v0.1 screening and partial published comparisons retain prior results and status. Coupled results remain unvalidated.

## Next steps

1. `[next]` Audit the complete v0.2 architecture and model semantics.
2. `[next]` Profile CoolProp calls before considering local per-solve caching.
3. `[later]` Define v0.2 preview acceptance and documentation gaps.
4. `[blocked]` Predictive validation still requires matched valve and system data.

## Known limitations

- Public results remain nested dictionaries even though internal solved inputs are typed.
- Coupled-specific fields are added after common assembly rather than represented by a typed reporting extension.
- Inventory physics remains approximate and charge-independent.
