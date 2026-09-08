# v0.2 Architecture and Model Audit

Date: 2026-09-08
Status: development preview assessment

## Decision

The coupled solver is suitable for a **v0.2 development preview** demonstrating steady equation closure and TXV regime behavior. It is not suitable for predictive equipment design or a stable v0.2 engineering release.

The original architectural concern has largely been resolved: configuration, properties, compressor, expansion device, heat exchangers, refrigerant cycle closure, inventory, reporting, and user interfaces now have separate boundaries. Remaining blockers are primarily model evidence and numerical observability rather than code organization.

## Coupled requirements status

| Area | Status | Assessment |
|---|---|---|
| Evaporating pressure responds to evaporator boundary | Pass | Solved from refrigerant duty versus evaporator UA/air capability |
| Condensing pressure responds to condenser boundary | Pass | Bounded condenser energy-balance solve |
| Compressor/valve mass continuity | Pass | Regulating opening eliminated analytically; limited regimes solve superheat |
| Regulating TXV target | Pass | Target superheat held only inside opening limits |
| Minimum/maximum opening regimes | Pass for efficiency compressor | Opening clamps and actual superheat is solved |
| Compressor map exact applicability | Partial/fail-closed | Regulating operation enforces map rating; limited off-rating superheat is rejected because no correction exists |
| Expansion-device pressure-flow law | Implemented, unvalidated | Transparent incompressible-inlet quadratic relation; flashing/choking omitted |
| Bounded thermodynamic variables | Pass | Explicit evaporating/superheat, critical saturation, and map bounds |
| Scaled residual reporting | Pass | Mass, evaporator, and condenser residuals and scales emitted |
| Iteration/bound observability | Pass | Condenser iterations/brackets plus coupled evaporator, superheat, and active model bounds are emitted |
| Initialization/continuation | Not implemented | Nested bisection uses bounds, not previous operating points |
| Charge remains diagnostic | Pass | Charge does not enter coupled closure |
| v0.1 compatibility | Pass | Fixed-suction API/JSON and nominal values preserved |
| Validation stages 1–4 | Pass | Regression, component equations, synthetic coupling, CoolProp matrix |
| Validation stages 5–6 | Blocked | No applicable R290 valve dataset or complete matched system dataset |

## Equation and regime review

### Regulating mode

For each superheat target, the solver closes condenser and evaporator balances. The baseline valve equation is linear in opening, so solving opening analytically is equivalent to a third numerical residual. Reported compressor/valve flow residual confirms the substitution.

### Limited modes

If required opening exceeds maximum, the solver clamps maximum opening and searches toward higher superheat. If required opening is below minimum, it clamps minimum opening and searches toward lower superheat. Each superheat trial re-closes evaporating and condensing temperatures. Failure to obtain a sign-changing mass-flow bracket inside configured superheat limits is explicit.

This formulation is physically coherent for steady algebraic regime analysis. It does not model actuator or bulb dynamics, hunting, delayed refrigerant redistribution, or wet-compression risk.

### Evaporator closure

Refrigerant duty is equated to the existing saturated-surface UA capacity. This makes indoor airflow and humidity part of suction-pressure closure, correcting the principal v0.1 disconnect. It remains a lumped full-utilization relation rather than a refrigerant-side moving-boundary heat exchanger.

### Expansion-device limitation

The current law uses inlet liquid density and quadratic pressure drop. The hydraulic effective area includes discharge behavior. Real refrigerant valves may flash internally and become choked; therefore the assumed area and predicted flow cannot be interpreted as physical R290 valve sizing without data.

## Architecture review

### Healthy boundaries

```text
config/io
  -> property backend (per-solve cache)
  -> compressor / expansion device / heat exchangers
  -> refrigerant cycle and bounded condenser solve
  -> fixed or coupled system closure
  -> typed solved operating point
  -> reporting + diagnostic inventory
  -> JSON/CLI
```

Strengths:

- Component equations return frozen typed results.
- Solvers do not depend on CLI or JSON parsing.
- Reporting cannot feed back into cycle closure.
- Inventory remains explicitly downstream and charge-independent.
- v0.1 and v0.2 use the same compressor, cycle, heat-exchanger, inventory, and reporting implementations.
- Scientific failure paths remain fail-closed.

Remaining architecture issues:

1. Coupled-specific reporting is appended to the common result dictionary rather than represented by a typed reporting extension.
2. Public outputs are dictionaries with a version label but no formal JSON Schema.
3. Compressor map asset path and shell-energy fraction are CLI arguments rather than fully represented in scenario assembly.
4. Evaporator and superheat solve records are exposed as diagnostics but are not yet standalone typed result objects.
5. `CoolPropBackend` performs multiple scalar `PropsSI` calls per state; an `AbstractState` implementation could be faster but would require careful state isolation.

None requires a broad rewrite before further focused work.

## Property-call profile and cache

A counting proxy around CoolProp measured one nominal solve before and after local memoization:

| Case | Calls before | Calls after | Representative wall time before | After |
|---|---:|---:|---:|---:|
| fixed v0.1 | 145 | 114 | 0.0335 s | 0.0318 s |
| coupled v0.2 | 4553 | 2283 | 0.985 s | 0.665 s |

Wall time is environment-dependent and not a formal benchmark. Call counts show the architectural effect directly: repeated deterministic queries within one solve are reused. Coupled calls fell by about 50%; representative runtime fell by about 32%.

The cache:

- is created fresh for every public solve;
- keys exact method arguments, with no rounded/fuzzy reuse;
- stores immutable refrigerant states or scalar values;
- does not cache exceptions;
- does not persist between solves;
- does not change equations or property values.

Further optimization should be profiled before implementation. In particular, approximate cache keys or cross-run caches are not acceptable because they could alter roots or retain hidden state.

## Preview readiness

Completed for a development preview:

- versioned fixed and coupled JSON/CLI;
- regulating and opening-limited efficiency-compressor regimes;
- strict input validation;
- typed component and operating-point boundaries;
- residual and operating-matrix checks;
- user examples and model-limit documentation;
- 52 automated tests.

Required before a stable engineering-oriented v0.2:

1. Applicable R290 valve coefficient/flow evidence or a validated flashing-flow model.
2. Matched system data over multiple boundary conditions.
3. A supported strategy for fixed-return-gas compressor maps in coupled operation, or an explicit stable-interface exclusion.
4. Formal coupled acceptance tolerances and operating envelope.
5. JSON Schema and compatibility policy if the interface is to be called stable.

## Validation statement

Conservation closure and ordered matrix behavior verify implementation consistency, not predictive accuracy. Exact-superheat maps can solve only while the valve regulates at their rating superheat; valve-limited operation fails closed. Fixed-return-gas maps generally cannot traverse an evaporating-temperature solve while maintaining one constant superheat target and therefore fail exact rating checks. `model_version: 0.2-dev` must remain until the evidence gaps above are resolved.
