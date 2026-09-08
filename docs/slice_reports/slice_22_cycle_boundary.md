# Slice 22 Report: Refrigerant Cycle Boundary

Status: `[done]`

## Changes

- Added `src/reef/cycle.py` with `CycleAtCondensingPoint`.
- Moved trial condensing-state assembly and condenser balance solving from `solver.py`.
- Added `src/reef/errors.py` for shared `SimulationError`.
- Updated fixed-suction and coupled solvers to consume the typed cycle contract.
- Removed coupled solver dependence on private cycle/condenser functions.

## Physical and numerical behavior

No physical equation or numerical threshold changed. Compressor work, condenser outlet construction, refrigerant rejection, condenser UA capacity, map bounds, critical bound, and bisection behavior are preserved.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop --compact
PYTHONPATH=src python -m reef.cli examples/coupled_v0_2.json --backend coolprop --compact
PYTHONPATH=src python -m unittest tests.test_cycle -v
```

Expected: unchanged CLI results and two passing direct cycle tests.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 49 tests.

## Comparison impact

None. Nominal v0.1 CoolProp values and all existing comparison conclusions remain unchanged.

## Next steps

1. `[next]` Extract shared inventory and JSON reporting assembly.
2. `[next]` Avoid the coupled solver's second fixed-suction solve.
3. `[later]` Introduce a typed complete operating point before result schema evolution.

## Known limitations

The condenser model remains lumped and bisection only establishes one bracketed root. This slice changes architecture, not model fidelity or validation status.
