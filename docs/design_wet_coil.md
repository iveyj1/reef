# Wet-Coil ADP/Bypass-Factor Design

## Source

EnergyPlus 24.1 Engineering Reference, “Coils,” sensible/latent split using the apparatus-dewpoint (ADP) and bypass-factor (BF) approach:

`https://bigladdersoftware.com/epx/docs/24-1/engineering-reference/coils.html`

Retrieved 2026-09-06; HTML SHA-256 `5825c7727c9064e66cf7ff81ceb3eb9449e184e10655245786ce78b5df416ce3`.

The reference cites Carrier et al. (1959) and defines:

```text
BF = exp(-UA / (m_dot * cp))
h_ADP = h_in - (Q_total / m_dot) / (1 - BF)
h_out = h_ADP + BF * (h_in - h_ADP)
```

ADP is saturated air. Outlet humidity ratio lies on the straight process line between inlet air and ADP.

## Proposed implementation

- Derive BF from configured evaporator UA and current dry-air mass flow/ moist-air heat capacity.
- Preserve refrigerant-cycle total heat removal exactly.
- Infer ADP enthalpy from total heat, flow, and BF.
- Solve saturated-air temperature at ADP.
- If inferred ADP is at or above inlet dewpoint, treat the process as dry and sensible-only.
- Otherwise calculate outlet enthalpy and humidity ratio by BF mixing between inlet and saturated ADP states.
- Report BF, ADP, sensible heat ratio, and wet/dry state.
- Retain the existing refrigerant-saturation/UA capacity bound; it prevents inferred ADP below the refrigerant saturation temperature within model tolerance.

## Non-goals

- No condensate-film dynamics, water retention, re-evaporation, frost, fin conduction, or detailed face bypass.
- Do not fit BF to the Wu et al. supply-air range because that source omits indoor inlet airflow/condition.

## Validation

- Check total moist-air enthalpy balance.
- Check humidity decreases only for wet operation.
- Check dry operation preserves humidity ratio.
- Check `0 < BF < 1` and ADP is no colder than refrigerant saturation for feasible cases.
- Record changes to nominal sensible/latent split and air outlet without changing cycle capacity.
