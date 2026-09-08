# Slice 25 Report: Numerical Diagnostics and Map Boundaries

Status: `[done]`

## Changes

- `solve_condensing_temperature` now returns typed `CondenserSolveResult`.
- Reports condenser iterations, bracket expansions, initial/final temperature bounds, final residual, and maximum allowed saturation temperature.
- Common JSON diagnostics include the final condenser solve record.
- Coupled diagnostics include actual evaporating-temperature, superheat, and valve-opening bounds.
- Added coupled tests for exact-superheat and fixed-return-gas compressor maps.

## Map behavior

A synthetic exact-5-K-superheat map solves in coupled regulating mode when the evaporator root remains within its axes. If valve limits require superheat to depart from 5 K, the solver fails closed because no map correction applies.

The Secop fixed-32-°C-return-gas map cannot generally be traversed with one constant TXV superheat target while evaporating temperature varies. Trial points leave the map's exact suction rating and fail closed. This is now an explicit tested support boundary rather than incidental behavior.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/coupled_v0_2.json --backend coolprop --compact \
  | python -m json.tool
PYTHONPATH=src python -m unittest tests.test_cycle tests.test_coupled_solver -v
```

Inspect `diagnostics.condenser_solver` and `diagnostics.coupled_solver_bounds`.

Expected: ordered final condenser bracket containing the reported temperature, positive iteration count, and explicit coupled bounds.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 54 tests.

## Physical/comparison impact

No equation, root tolerance, or property value changed. Diagnostics now expose existing numerical behavior. Existing v0.1 comparisons and v0.2 non-validation status are unchanged.

## Next steps

1. `[next]` Define v0.2 development-preview acceptance criteria.
2. `[next]` Add formal scenario JSON Schema and fixture checks.
3. `[later]` Decide whether fixed-return-gas map coupling needs a return-temperature control formulation.
4. `[blocked]` Off-rating map correction requires documented methodology and validation data.

## Known limitations

- Condenser diagnostics represent the final nested solve only, not every trial history.
- Evaporator and superheat loops report aggregate counts and bounds but not typed bracket records.
- Bisection convergence does not prove root uniqueness.
