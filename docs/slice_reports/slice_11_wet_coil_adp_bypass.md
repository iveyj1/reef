# Slice 11 Report: Wet-Coil ADP/Bypass-Factor Model

Status: `[done]`

## Source and model change

Implemented the apparatus-dewpoint/bypass-factor method documented by the EnergyPlus 24.1 Engineering Reference, “Coils”:

`https://bigladdersoftware.com/epx/docs/24-1/engineering-reference/coils.html`

Retrieved HTML SHA-256: `5825c7727c9064e66cf7ff81ceb3eb9449e184e10655245786ce78b5df416ce3`.

The implementation uses:

```text
BF = exp(-UA / (m_dot_air * cp_moist_air))
h_ADP = h_in - (Q_total / m_dot_air) / (1 - BF)
h_out = h_ADP + BF * (h_in - h_ADP)
```

ADP is solved on the saturation curve. Outlet humidity is interpolated between inlet and ADP with BF. If inferred ADP is at or above inlet dewpoint, cooling remains dry and humidity ratio is unchanged.

This replaces the prior assumption that wet-coil outlet air is fully saturated. The total air/refrigerant energy balance remains exact.

## Comparison impact

No refrigerant-cycle capacity, compressor power, pressure, COP, map comparison, or configuration value changed.

For the nominal CoolProp case:

- Bypass factor: 0.0185.
- Apparatus dewpoint: 13.73 C.
- Outlet dry bulb: 13.97 C.
- Outlet dewpoint: 13.77 C.
- Sensible heat ratio: 0.803.
- Sensible capacity: 2864.8 W.
- Latent capacity: 702.4 W.
- Evaporator dry-bulb drop changed from about 12.85 K to 12.73 K.

The broad screening result remains in range. The Wu et al. supply-air temperature remains excluded because that paper does not report aligned indoor inlet condition or airflow. No wet-coil parameter was fitted to it.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop \
  | python -m json.tool
```

Inspect `air.evaporator` fields:

- `coil_process_model`
- `coil_surface_state`
- `bypass_factor`
- `apparatus_dewpoint_c`
- `sensible_heat_ratio`
- `sensible_cooling_w`
- `latent_cooling_w`

Expected: nominal case is wet, total cooling equals sensible plus latent cooling, outlet humidity is below inlet humidity, and evaporator energy residual is near zero.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 25 tests.

Tests cover wet and dry operation, energy conservation, humidity behavior, BF bounds, and SHR bounds.

## Next steps

1. `[next]` Define honest charge diagnostics around missing volume and inventory uncertainty.
2. `[later]` Add condensate flow output from humidity-ratio change.
3. `[later]` Add rated bypass-factor scaling if equipment data provide rated SHR and airflow.

## Known limitations

- Lumped UA is used in the BF relation.
- No face bypass, fin conduction, condensate retention/re-evaporation, frost, or dynamic wetting is modeled.
- Moist-air correlations use standard atmospheric pressure only.
