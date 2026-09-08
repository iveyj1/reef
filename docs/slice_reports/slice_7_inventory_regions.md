# Slice 7 Report: Duty-Weighted Inventory Regions

Status: `[done]`

## Changes and physical basis

- Removed fixed 25% evaporator and 55% condenser liquid-volume assumptions.
- Split evaporator volume into evaporation and superheat regions.
- Split condenser volume into desuperheat, condensation, and subcool regions.
- Assigned region volume in proportion to enthalpy duty, equivalent to assuming uniform refrigerant heat transfer per unit internal volume.
- Evaluated midpoint density and equilibrium quality; two-phase liquid/vapor mass follows quality.
- Corrected CoolProp phase labels using `PhaseSI` for single-phase midpoint classification.

No performance-cycle equations or configuration values changed.

## Comparison impact

Cooling capacity, power, COP, temperatures, and both screening comparisons are unchanged. Only inventory estimates changed. No charge reference exists, so inventory output remains explicitly approximate and is not compared with ground truth.

For the nominal CoolProp case, estimated component inventory before the receiver is about 85.8 g. The 0.3 L receiver accepts about 138.5 g under the model, leaving about 125.7 g of configured charge unallocated. This should be interpreted as a model/volume inconsistency, not a prediction of actual overcharge.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop > /tmp/reef.json
python - <<'PY'
import json
result = json.load(open('/tmp/reef.json'))
print(json.dumps(result['inventory'], indent=2))
PY
```

Expected: inventory model is `duty_weighted_regions_homogeneous_equilibrium`; evaporator and condenser region volume fractions each sum to one; all phase masses are non-negative.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 14 tests.

Tests check region fractions, non-negative masses, and total inventory arithmetic.

## Next steps

1. `[next]` Define a compressor map contract using citable map conventions.
2. `[later]` Add a cited void-fraction/slip model and compare its sensitivity with homogeneous equilibrium.
3. `[blocked]` Do not interpret charge surplus as overcharge until component/header volumes and inventory uncertainty are supported by data.

## Known limitations

- Uniform heat transfer per unit volume is an approximation.
- Homogeneous equilibrium neglects phase slip and flow regime.
- Headers, distributors, connecting lines, accumulator vapor, and receiver vapor are omitted.
- Internal heat exchanger volumes are illustrative assumptions.
