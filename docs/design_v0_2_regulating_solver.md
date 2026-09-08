# v0.2 Design: Coupled Regulating-TXV Solver

Status: implemented as an experimental v0.2 API.

## Regime and equations

This slice models only a TXV that can attain the configured superheat target without reaching an opening limit. The steady equations are:

```text
R_evap = compressor m_dot * (h_suction - h_valve_out) - evaporator UA capacity = 0
R_cond = refrigerant heat rejection - condenser UA capacity = 0
R_mass = compressor m_dot - valve m_dot = 0
```

Superheat remains fixed because it is the controlled variable in this regime, not an external fixed suction pressure. Evaporating pressure is solved from the evaporator balance.

## Numerical decomposition

The equations have useful structure and do not require a general three-variable Newton solver:

1. For a trial evaporating temperature, construct the target-superheat suction state.
2. Solve condensing temperature with the existing bounded condenser bisection.
3. Evaluate `R_evap`.
4. Solve evaporating temperature by bounded bisection.
5. Because baseline valve flow is linear in opening, calculate the opening that gives compressor mass flow exactly.
6. Reject the regulating solution if that opening lies outside the configured valve range.

Algebraically eliminating valve opening is equivalent to solving the three equations in the regulating regime. It avoids an ill-conditioned unnecessary third numerical unknown. Dimensional residuals and normalized residuals are still reported for all three balances.

## API

`solve_residential_ac_coupled(config, backend, expansion_device, solver_config, ...)`

`CoupledSolverConfig` requires explicit minimum and maximum evaporating temperatures. Default absolute evaporator closure tolerance is `1e-6 W`; condenser closure retains the v0.1 `1e-3 W` threshold.

The existing `solve_residential_ac` remains unchanged and continues to mean fixed evaporating condition. The coupled result identifies:

- `status.cycle_model = coupled_regulating_txv_v0_2`;
- `status.txv_regime = regulating`;
- solved valve mass flow, opening, and effective area;
- component residuals, scales, iteration count, and maximum normalized residual.

## Failure behavior

Fail when:

- evaporating bounds are invalid or do not overlap map limits;
- the upper bound is not below indoor inlet dry bulb;
- condenser or evaporator balances cannot be bracketed;
- iteration limit is reached;
- the required opening is outside valve limits;
- any underlying property, map, or component condition fails.

The current behavior deliberately does not switch to a valve-limited superheat solution.

## Physical interpretation

Unlike v0.1, indoor airflow and UA affect solved evaporating pressure. Reduced airflow generally lowers the evaporating temperature required to match compressor refrigerant duty to the heat exchanger.

The evaporator equation currently equates refrigerant duty to the existing saturated-surface UA capacity bound. This is a lumped full-utilization model; it is not a detailed refrigerant-side moving-boundary model.

## Validation boundary

The solver demonstrates conservation and component coupling. It does not validate the valve equation, effective area, UA values, or system prediction. The nominal v0.2 example uses an explicit assumed effective area solely to keep the regulating solution inside opening bounds.

## Next regime work

If required opening exceeds maximum, clamp at maximum and solve superheat together with evaporating and condensing temperatures. Minimum-opening behavior follows the same pattern. This requires bounds that prevent wet compression and invalid map suction conditions.
