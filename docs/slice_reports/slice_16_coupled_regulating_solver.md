# Slice 16 Report: Coupled Regulating-TXV Solver

Status: `[done]`

## Changes and closure

Added experimental `solve_residential_ac_coupled`. In the regulating regime it enforces:

- compressor flow equals expansion-device flow;
- refrigerant evaporator duty equals evaporator UA/air-side capability;
- refrigerant condenser rejection equals condenser UA/air-side capability;
- suction superheat equals the configured TXV target.

Evaporating and condensing temperatures are solved by nested bounded bisection. Valve opening is eliminated algebraically because the selected baseline flow equation is linear in opening. This is mathematically equivalent to retaining it as a third root variable and is better conditioned.

## Demonstration

`PYTHONPATH=src python examples/coupled_v0_2.py`

Using the nominal component inputs, explicit -25 to 20 °C evaporating bounds, and an assumed 1.0 mm² maximum hydraulic effective valve area gives approximately:

- Evaporating temperature: 12.237 °C.
- Condensing temperature: 48.442 °C.
- Cooling capacity: 4400.7 W.
- Refrigerant flow: 0.01604 kg/s.
- Compressor electrical input: 1172.6 W.
- Valve opening: 0.5359.
- Maximum scaled component residual: about `1.0e-7`.

The valve area is a demonstration assumption and results are not validation data. The change from the v0.1 nominal result is the expected consequence of changing model closure, not calibration.

## Behavioral check

With the ideal test backend, reducing nominal evaporator airflow from 0.19 to 0.12 m³/s lowers solved evaporating temperature from about 14.44 to 11.88 °C. This confirms that the indoor boundary now affects compressor suction pressure.

An intentionally undersized valve fails because required regulating opening exceeds its maximum. No valve-limited operating point is invented in this slice.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 34 tests.

Tests cover three-equation closure, scaled residuals, airflow response, and out-of-range regulating opening.

## Comparison impact

Existing v0.1 outputs and comparisons are unchanged. No screening envelope has yet been declared applicable to the v0.2 closure, so no comparison result is reported for it.

## Next steps

1. `[next]` Implement maximum-opening and minimum-opening regimes that solve resulting superheat.
2. `[next]` Add a bounded operating-condition matrix and continuation tests.
3. `[later]` Expose versioned coupled configuration through JSON/CLI after regime behavior stabilizes.
4. `[blocked]` Physical valve and system validation require applicable R290 data.

## Known limitations

- Regulating regime only.
- Baseline incompressible-inlet valve equation omits flashing/choking.
- Evaporator closure uses the lumped full-UA capacity relation.
- Nested bisection assumes bracketed roots; it does not search for multiple roots.
- Charge remains diagnostic and does not affect this operating point.
