# Coupled Steady-State Refrigeration Simulator Requirements v0.2 Draft

## 1. Goal

Extend the v0.1 residential R290 cycle so evaporating pressure and refrigerant flow are physically coupled to the evaporator, compressor, and expansion device. Preserve the validated-property, fail-closed, screening-oriented behavior of v0.1.

## 2. Primary closure

In the normal TXV regulating regime, solve at least:

- evaporating saturation temperature or pressure;
- condensing saturation temperature or pressure;
- expansion-device effective flow area or equivalent opening.

Enforce:

```text
compressor mass flow - expansion-device mass flow = 0
evaporator refrigerant heat absorption - evaporator air-side heat transfer = 0
condenser refrigerant heat rejection - condenser air-side heat transfer = 0
```

Configured superheat is the TXV control target only while the required opening lies within physical limits.

## 3. Expansion-device regimes

The expansion device shall have a documented pressure-flow relation and explicit minimum and maximum effective opening.

- **Regulating:** solve opening while superheat equals target.
- **Minimum-opening limited:** clamp opening and solve resulting superheat.
- **Maximum-opening limited:** clamp opening and solve resulting superheat.

The active regime, opening, target error, and mass-flow residual shall be reported. The solver shall not silently exceed valve limits.

## 4. Evaporator behavior

The evaporator shall participate in operating-point closure rather than serve only as a feasibility bound. Its model shall preserve moist-air energy balance and distinguish dry and wet operation. Prescribed load shall not replace component energy closure.

A v0.2 implementation may retain lumped UA and ADP/bypass-factor assumptions, provided their applicability and residuals remain explicit.

## 5. Numerical behavior

- Use bounded thermodynamic variables and remain below refrigerant critical conditions.
- Scale residuals before convergence tests.
- Fail closed outside property, compressor-map, valve, and component bounds.
- Report solver iterations, active bounds, dimensional residuals, and scaled residual norm.
- Do not treat a solver root as physical validation.
- Support initialization from a v0.1 operating point or a nearby converged v0.2 point.

## 6. Charge and inventory

Charge remains diagnostic until omitted component volumes and a defensible void-fraction treatment are available. Initial v0.2 coupled-flow work shall not use configured charge as an operating-point equation.

Charge coupling and actual undercharge/overcharge diagnosis require a separate reviewed slice and validation evidence.

## 7. Compatibility

- Keep the v0.1 JSON result groups unless an explicitly versioned schema replaces them.
- Keep `solve_residential_ac` available for v0.1 fixed-suction behavior during v0.2 development.
- Existing v0.1 examples and tests shall remain numerically stable within documented tolerance.
- CoolProp remains required for engineering output; the ideal backend remains test scaffolding.

## 8. Architecture requirements

Before adding coupled nonlinear equations:

- represent component operating points with typed internal results;
- separate component equations from nonlinear root finding and JSON serialization;
- represent compressor choice as an assembled model rather than branches distributed through the cycle solver;
- avoid speculative plugin interfaces not demonstrated by at least two concrete model implementations.

## 9. Validation stages

1. Behavior-preserving v0.1 architecture regression.
2. Independent expansion-device equation tests, including dimensional and limiting behavior.
3. Synthetic coupled roots with known solutions and regime transitions.
4. CoolProp integration and conservation checks over a bounded operating matrix.
5. Comparison against matched compressor/valve/component data.
6. System-level comparison only when complete boundary and measurement data are available.

## 10. Non-goals for the first v0.2 milestone

- Transient mass accumulation.
- Charge-determined pressure solution.
- Detailed heat-exchanger geometry or pressure drop.
- Automatic compressor-map extrapolation or correction.
- Field fault diagnosis or safety certification.
