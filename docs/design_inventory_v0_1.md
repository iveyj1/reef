# Inventory Model Design: Duty-Weighted Regions

## Problem

The initial inventory estimate assigned fixed liquid-volume fractions of 25% in the evaporator and 55% in the condenser. Those constants had no physical derivation and could create misleading charge results.

## Proposed behavior

Partition each heat exchanger volume into thermodynamic regions in proportion to refrigerant enthalpy duty, assuming uniform heat transfer per unit internal volume:

- Evaporator: two-phase evaporation and superheat.
- Condenser: desuperheating, condensation, and subcooling.

Evaluate density at each region's midpoint enthalpy. For a two-phase midpoint, use equilibrium quality; phase inventory is total regional mass multiplied by vapor/liquid mass fraction. Single-phase regions contribute entirely to their phase.

## Contracts and assumptions

- Internal volume remains user supplied.
- Pressure is uniform within each heat exchanger in v0.1.
- Heat flux per unit internal volume is assumed uniform.
- Two-phase slip is neglected: homogeneous equilibrium density from the property backend is used.
- Receiver inventory remains the positive charge remainder, capped by receiver liquid capacity.
- Results remain approximate and unsuitable for charge validation.

## Failure behavior

- Non-positive component duty produces a simulation error rather than arbitrary region fractions.
- Region duties are clamped at zero to tolerate small property/roundoff crossings.
- Report all region volume fractions and model assumptions for inspection.

## Validation

- Unit tests check non-negative phase masses, region fractions summing to one, inventory arithmetic, and response to component volume.
- No fit to screening or published performance data is involved; cycle performance must remain unchanged.

## Risk

Medium. The model is physically motivated but omits flow-regime void fraction, headers, distributor volumes, receiver vapor space, and nonuniform heat flux. It improves transparency, not charge accuracy.
