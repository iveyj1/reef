# Slice 18 Report: Coupled Operating Matrix

Status: `[done]`

## Matrix

The experimental CoolProp coupled solver was run with nominal components, assumed 1.0 mm² valve hydraulic effective area, evaporating bounds -25 to 20 °C, indoor airflow 0.12/0.19/0.30 m³/s, and outdoor dry bulb 30/35/40/45 °C.

| Airflow | Outdoor | Regime | Evaporating | Condensing | Opening |
|---:|---:|---|---:|---:|---:|
| 0.12 | 30 | regulating | 8.223 °C | 42.351 °C | 0.511 |
| 0.12 | 35 | regulating | 8.710 °C | 47.374 °C | 0.479 |
| 0.12 | 40 | regulating | 9.212 °C | 52.374 °C | 0.452 |
| 0.12 | 45 | regulating | 9.731 °C | 57.348 °C | 0.431 |
| 0.19 | 30 | regulating | 11.896 °C | 43.475 °C | 0.577 |
| 0.19 | 35 | regulating | 12.237 °C | 48.442 °C | 0.536 |
| 0.19 | 40 | regulating | 12.588 °C | 53.382 °C | 0.502 |
| 0.19 | 45 | regulating | 12.948 °C | 58.293 °C | 0.475 |
| 0.30 | 30 | regulating | 14.191 °C | 44.214 °C | 0.623 |
| 0.30 | 35 | regulating | 14.433 °C | 49.139 °C | 0.575 |
| 0.30 | 40 | regulating | 14.681 °C | 54.035 °C | 0.536 |
| 0.30 | 45 | regulating | 14.935 °C | 58.901 °C | 0.504 |

Maximum scaled residual was below `2e-7` at every point.

## Behavioral assessment

- Condensing temperature increased monotonically with outdoor temperature at each airflow.
- Evaporating temperature increased monotonically with indoor airflow at each outdoor temperature.
- Valve opening decreased with outdoor temperature in this particular baseline because increasing pressure drop increases the incompressible-orifice flow available at a given opening. This is model behavior, not an experimentally validated R290 TXV trend.
- Near the maximum-opening transition, changing assumed area from 0.535 to 0.536 mm² changed regime while evaporating temperature changed by less than 0.003 K and mass flow by less than `3e-5 kg/s`.
- At 85 and 95 °C outdoor dry bulb, the model failed with an explicit inability to bracket condenser balance below the R290 critical saturation limit.

Bisection establishes a bracketed root but does not prove that no additional physical roots exist. No uniqueness claim is made.

## User demo/test procedure

```bash
PYTHONPATH=src python examples/coupled_v0_2_matrix.py
PYTHONPATH=src python -m unittest tests.test_coupled_operating_matrix -v
```

Expected: a 12-row CSV-style CoolProp matrix; automated ideal-backend matrix and transition checks pass quickly.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 39 tests.

The automated matrix uses the deterministic ideal backend. The CoolProp matrix above was run separately as the engineering integration check to keep the unit gate fast.

## Comparison impact

No ground-truth comparison is applicable. The area is assumed and coupled closure differs from v0.1 screening-fixture assumptions. Existing v0.1 comparisons remain unchanged.

## Next steps

1. `[next]` Add explicit versioned coupled JSON and CLI configuration.
2. `[next]` Include model/schema version in output status.
3. `[later]` Add continuation initialization if more complex component models remove nested monotonic structure.
4. `[blocked]` Validate valve and system trends against matched R290 data.

## Known limitations

- Matrix spans only one compressor speed and one assumed valve area.
- Ordered sampled behavior is not proof of global monotonicity or root uniqueness.
- No pressure drops, fan curves, or charge coupling are present.
