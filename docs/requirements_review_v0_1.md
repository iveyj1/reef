# v0.1 Requirements Review

## Corrections made

- Clarified that charge is diagnostic in v0.1 and cannot affect the operating point.
- Distinguished prescribed superheat/subcooling from implemented valve control.
- Resolved the over-constraint created by fixed evaporator pressure, superheat, compressor displacement, and evaporator UA: UA is a feasibility bound and utilization output, not another exact balance equation.
- Required validated properties for engineering comparison; the ideal backend is test-only.
- Required moist-air enthalpy conservation when latent cooling is reported.
- Corrected public configuration names and nested air-side structure to match the implemented API.
- Corrected the nominal compressor scale using swept volume and speed rather than output fitting.
- Allowed a separately labeled validation refrigerant variant if substantially better reference data exists.

## Remaining limitations accepted for v0.1

- Fixed compressor efficiencies are design assumptions, not a compressor map.
- Prescribed evaporator pressure, superheat, and subcooling do not represent a complete physical control system.
- UA values are effective lumped parameters, not geometric heat exchanger size.
- The wet-coil model uses a saturated outlet approximation after reaching dewpoint.
- Inventory estimates are not sufficiently rigorous for charge validation.
- Detailed fan behavior is omitted. Optional constant fan/control powers permit whole-unit accounting, but system EER remains unavailable when any auxiliary input is unknown.

## Validation consequence

The present model is suitable for deterministic cycle and conservation testing. It becomes suitable for coarse engineering comparison after the CoolProp backend is operational. A defensible validation claim additionally requires a primary-source dataset with aligned refrigerant, component/control assumptions, and boundary conditions.
