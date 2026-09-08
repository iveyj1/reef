# v0.2 Design: Expansion-Device Baseline

Status: accepted for independent component implementation; not yet system-validated.

## Purpose

Add an explicit pressure-flow relation so the future cycle can enforce compressor/valve mass continuity. Keep this slice independent of the nonlinear cycle solver.

## Selected baseline

Use a steady, adiabatic, incompressible-inlet, turbulent orifice relation:

```text
A_effective = opening * A_effective_max
m_dot = A_effective * sqrt(2 * rho_inlet * (p_inlet - p_outlet))
h_outlet = h_inlet
```

`A_effective` is a hydraulic effective area that includes the discharge coefficient; it is not asserted to equal measured geometric port area. There is no default maximum area. It must come from applicable component data or be explicitly identified as an assumption.

The equation and assumptions match the open-source ThermoCycle `Valve` model's positive-flow branch: inlet density, quadratic turbulent pressure drop, no dynamics, no ambient heat loss, and isenthalpic expansion.

Reference:

- ThermoCycle valve source at commit `b4f16c0b9dc16ffd05d24b2980ff15533aa36cc9`.
- URL: `https://raw.githubusercontent.com/thermocycle/thermocycle-library/b4f16c0b9dc16ffd05d24b2980ff15533aa36cc9/ThermoCycle/Components/Units/PdropAndValves/Valve.mo`
- Retrieved: `2026-09-08T02:53:38.964Z`.
- SHA-256: `4a5cf959aacf43f8c13ea934de7dfce90ef3ad0ad4132de701e5e675e7587f0d`.

## Contract

`IncompressibleOrificeExpansionDevice.evaluate(...)` accepts:

- validated refrigerant property backend;
- upstream liquid refrigerant state;
- downstream absolute pressure;
- dimensionless opening.

It returns a typed operating point with mass flow, pressure drop, effective area, opening, and isenthalpic outlet state.

The configuration requires:

- `maximum_effective_area_m2 > 0`;
- `0 <= minimum_opening_fraction <= maximum_opening_fraction <= 1`.

## Fail-closed behavior

Reject:

- non-finite or invalid area/opening bounds;
- opening outside configured bounds;
- non-positive downstream pressure;
- downstream pressure not below upstream pressure;
- upstream state not identified as liquid or saturated liquid;
- non-finite calculated flow.

Reverse-flow and zero-pressure-drop regularization are non-goals because the initial refrigeration-cycle topology requires positive condenser-to-evaporator flow.

## Applicability boundary

This equation is a transparent baseline, not an R290 TXV validation correlation. It neglects flashing within the restriction, metastability, cavitation/choking, geometry-dependent discharge coefficient, and refrigerant-specific corrections. These effects can materially change expansion-valve flow.

Therefore:

- report the model name and assumptions;
- do not infer physical valve size from solved effective area without component data;
- do not use this model outside subcooled/saturated-liquid inlet conditions;
- preserve a future expansion-device interface for a validated flashing-flow or manufacturer-map model;
- do not make system validation claims from this baseline.

## Tests

- Exact mass-flow equation.
- Linear scaling with opening/effective area.
- Square-root scaling with pressure drop.
- Isenthalpic outlet.
- Rejection of pressure reversal, vapor inlet, and out-of-range opening.

## Next coupling step

Use this model first in a regulating-mode synthetic coupled solve. Treat the required opening as a result. A real maximum-area limit cannot be assessed until sourced or explicitly configured valve data are available.
