# Compressor Map Contract

## Problem

Constant volumetric and isentropic efficiencies are useful only near one operating point. A map is needed for speed and pressure-ratio changes, but no manufacturer map has yet been accepted as project ground truth.

## Non-goals

- Do not invent coefficients or tune a map to the Wu et al. partial system data.
- Do not extrapolate beyond supplied map axes.
- Do not integrate synthetic map values into engineering examples.
- Do not infer refrigerant mass flow from cooling capacity unless rating superheat, subcooling/liquid temperature, and property conventions are known.

## Data contract

A map is a complete rectilinear grid with axes:

- Evaporating dew/saturation temperature, C.
- Condensing dew/saturation temperature, C.
- Compressor speed, rev/s.

Each grid point contains:

- Refrigerant mass flow, kg/s.
- Compressor electrical input power, W.
- Optional cooling capacity, W, when every point in the source reports it.

Metadata contains:

- Refrigerant.
- Source and source status.
- Exactly one suction rating convention: fixed superheat, K, or fixed return-gas temperature, C.
- Rating subcooling, K.
- Whether auxiliary loads are included; compressor maps should normally exclude system fans.

For a zeotropic refrigerant, bubble/dew conventions must be explicit before use. v0.1 remains R290, so glide is not present.

## Interpolation

Use linear interpolation on each axis (trilinear for three non-singleton axes). Linear interpolation is transparent, bounded by adjacent data, and exactly reproduces affine synthetic fixtures. A singleton speed axis supports fixed-speed maps only at that exact speed.

Extrapolation fails closed. Duplicate coordinates, incomplete grids, nonpositive mass flow/power/capacity, mixed optional-capacity coverage, unit ambiguity, and refrigerant mismatch are errors.

## Solver integration contract

Map-driven integration:

1. Evaluate map mass flow and electrical power at solved saturation temperatures and configured speed.
2. Convert electrical power to refrigerant enthalpy rise using a documented motor/heat-loss convention.
3. Re-solve condenser balance because mapped power and mass flow depend on condensing temperature.
4. Reject use when actual suction temperature or subcooling differs from the map rating convention without a cited correction method.

The loader/interpolator was implemented before solver integration. Solver integration was added only after the Secop SCE21MNDX manufacturer table was captured; see `docs/design_map_driven_solver.md`.

## Tests

A fixture labeled `synthetic_affine_software_test` verifies interpolation and bounds. Its values must never be used for physical comparison.

## Risk

Low for the standalone interpolation utility; medium/high for future solver integration because map rating conventions and compressor shell heat loss materially affect energy accounting.
