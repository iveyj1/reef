# Slice 17 Report: Valve-Limited Superheat Regimes

Status: `[done]`

## Changes and closure

- Added explicit superheat bounds and mass-flow tolerance to `CoupledSolverConfig`.
- If target-superheat operation requires excessive valve opening, clamp at maximum opening and solve higher superheat.
- If it requires less than minimum opening, clamp at minimum and solve lower superheat.
- Re-solve evaporating and condensing temperatures for every superheat trial.
- Report actual regime, target error, required regulating opening, and nested iteration counts.
- Compressor maps now check actual suction-state superheat rather than a stored configuration value.
- Map-driven limited regimes fail closed because no off-rating suction correction exists.

This preserves all three conservation equations. Superheat departs from target only because valve authority is exhausted.

## CoolProp demonstrations

These use the nominal component inputs and assumed hydraulic valve areas; they are not component data.

| Effective area / bound | Regime | Superheat | Evaporating temperature | Cooling |
|---|---:|---:|---:|---:|
| 1.0 mm², minimum 0 | regulating | 5.00 K | 12.237 °C | 4400.7 W |
| 0.5 mm², minimum 0 | maximum opening | 17.31 K | 12.135 °C | 4455.9 W |
| 1.0 mm², minimum 0.55 | minimum opening | 0.70 K | 12.270 °C | 4382.8 W |

Mass-flow residuals in both limited examples are below `7e-10 kg/s`.

The results illustrate regime behavior only. The selected valve equation omits flashing-flow corrections, and the assumed effective areas were chosen to exercise branches rather than match measurements.

## User demo/test procedure

Use `examples/coupled_v0_2.py` for regulating operation. To exercise maximum-opening operation, change its effective area from `1.0e-6` to `5.0e-7 m²`.

```bash
PYTHONPATH=src python examples/coupled_v0_2.py
PYTHONPATH=src python -m unittest tests.test_coupled_solver -v
```

Expected: regulating demo output; tests exercise regulating, minimum-opening, maximum-opening, and unbracketed failure behavior.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 37 tests.

## Comparison impact

Existing v0.1 comparisons remain unchanged. No v0.2 system comparison is claimed because no applicable complete dataset or validated valve coefficient is available.

## Next steps

1. `[next]` Run an operating matrix over indoor airflow and outdoor temperature.
2. `[next]` Check regime continuity and record unbracketed/critical-limit failures.
3. `[later]` Add versioned coupled JSON/CLI configuration after matrix behavior is acceptable.
4. `[blocked]` Validate valve effective area and flow law with applicable R290 data.

## Known limitations

- Efficiency-compressor limited regimes only.
- Superheat is a steady algebraic result; no TXV dynamics or hunting.
- A near-zero superheat root is not evidence that wet compression is safe.
- Unbracketed limited regimes fail rather than extending user bounds automatically.
