# Slice 21 Report: Heat-Exchanger Component Boundaries

Status: `[done]`

## Changes

- Added `src/reef/heat_exchangers.py`.
- Added frozen typed evaporator and condenser air operating-point results.
- Moved evaporator ADP/BF and UA-capacity evaluation from `solver.py`.
- Moved condenser UA capacity and air-outlet evaluation from `solver.py`.
- Kept `to_dict()` conversion at the v0.1 JSON assembly boundary.
- Updated the coupled solver to consume the typed evaporator result.

## Physical and numerical behavior

No equations, constants, root tolerances, or defaults changed. The nominal CoolProp v0.1 and coupled v0.2 results remain numerically unchanged. Existing wet/dry behavior and energy balances are preserved.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop --compact
PYTHONPATH=src python -m reef.cli examples/coupled_v0_2.json --backend coolprop --compact
PYTHONPATH=src python -m unittest tests.test_heat_exchangers -v
```

Expected: unchanged JSON contracts and two passing direct component tests.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 47 tests.

## Comparison impact

None. Existing v0.1 screening and partial-reference conclusions are unchanged. No v0.2 validation claim is added.

## Next steps

1. `[next]` Extract typed refrigerant cycle evaluation and condenser root solve.
2. `[next]` Remove remaining private solver imports from the coupled solver.
3. `[later]` Split inventory/reporting after operating-point boundaries stabilize.

## Known limitations

The extracted models retain lumped UA and constant effective saturation-temperature assumptions. Component typing improves architecture and testability, not physical fidelity.
