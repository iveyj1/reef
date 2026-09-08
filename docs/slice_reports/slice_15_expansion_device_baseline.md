# Slice 15 Report: Expansion-Device Baseline

Status: `[done]`

## Changes and physical basis

- Added `src/reef/expansion_device.py` with typed configuration and operating-point results.
- Implemented positive-flow `m_dot = A_effective sqrt(2 rho_inlet delta_p)` and isenthalpic outlet state.
- Required explicit maximum hydraulic effective area and explicit opening within configured limits.
- Rejected pressure reversal, non-liquid inlet, invalid bounds, and non-finite values.

The basis is the open-source ThermoCycle valve model, which documents steady, adiabatic, incompressible flow and quadratic turbulent pressure drop. Reference provenance and hash are preserved in `docs/design_v0_2_expansion_device.md`.

`A_effective` includes discharge behavior and must not be interpreted as geometric port area without applicable data. No coefficient or valve size was fitted.

## CoolProp demonstration

For an explicitly illustrative 0.2 mm² maximum effective area, 40% opening, 40 °C condensing saturation with 3 K subcooling, and 5 °C downstream saturation:

- Upstream pressure: 1.369 MPa.
- Downstream pressure: 0.551 MPa.
- Predicted baseline flow: 0.002226 kg/s.
- Isenthalpic outlet quality: 0.234.
- Enthalpy residual: 0 J/kg.

The area is a demonstration assumption, not component data or validation.

## User demo/test procedure

```bash
PYTHONPATH=src python - <<'PY'
from reef import CoolPropBackend, ExpansionDeviceConfig, IncompressibleOrificeExpansionDevice
b = CoolPropBackend()
p1 = b.saturation_pressure(313.15)
inlet = b.state_pt(p1, 310.15)
p2 = b.saturation_pressure(278.15)
valve = IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(2e-7))
print(valve.evaluate(b, inlet, p2, 0.4))
PY
```

Expected: positive flow near 0.002226 kg/s, a two-phase outlet, and unchanged specific enthalpy.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 31 tests.

Tests cover the exact equation, opening and square-root pressure scaling, isenthalpic expansion, and failure paths.

## Comparison impact

None. This component is not yet connected to the v0.1 cycle. Existing cycle and reference-comparison outputs are unchanged.

## Next steps

1. `[next]` Define a bounded, scaled regulating-regime residual evaluator.
2. `[next]` Solve evaporating temperature, condensing temperature, and opening on synthetic/ideal cases.
3. `[later]` Add minimum/maximum-opening regimes that solve resulting superheat.
4. `[blocked]` Physical valve sizing and validation require applicable manufacturer or experimental R290 flow data.

## Known limitations

The baseline omits flashing within the restriction, choking/cavitation, metastability, and geometry/refrigerant-specific discharge behavior. It is suitable for architecture and equation-closure development, not validated valve prediction.
