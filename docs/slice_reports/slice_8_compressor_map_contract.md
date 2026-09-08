# Slice 8 Report: Compressor Map Contract and Interpolation

Status: `[done]`

## Changes and basis

- Added a compressor-map JSON contract with evaporating saturation temperature, condensing saturation temperature, and speed axes.
- Required mass flow and compressor electrical power at each point.
- Required refrigerant, source, source status, rating superheat, rating subcooling, and auxiliary-power scope metadata.
- Added complete rectilinear-grid checks and trilinear interpolation.
- Extrapolation, rating-condition mismatch, refrigerant mismatch, duplicate coordinates, incomplete grids, and non-finite/nonpositive outputs fail closed.

Linear interpolation is transparent and bounded between adjacent map points. It is not a physical extrapolation model.

## Test data

`tests/fixtures/synthetic_affine_compressor_map.json` is generated from affine relationships so interpolation has an independently calculable result. It is prominently labeled nonphysical and is not connected to the cycle solver.

No compressor coefficients were fitted and no existing model outputs changed.

## Comparison impact

None. Nominal cycle and published-reference comparisons remain unchanged because map-driven operation is deferred until a citable map with compatible rating conventions is available.

## User demo/test procedure

```bash
PYTHONPATH=src python - <<'PY'
from reef import load_compressor_map_json
m = load_compressor_map_json('tests/fixtures/synthetic_affine_compressor_map.json')
r = m.evaluate(-5.0, 50.0, 60.0,
    refrigerant='R290', superheat_k=5.0, subcooling_k=3.0)
print(r)
PY
```

Expected:

```text
CompressorMapResult(mass_flow_kg_per_s=0.013, electrical_power_w=1600.0, cooling_capacity_w=None)
```

An evaporating temperature below -10 C, condensing temperature above 60 C, or speed outside 50-70 rev/s must raise `CompressorMapError`.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 18 tests.

## Next steps

1. `[next]` Search for a public R290 compressor map with mass flow, power, speed, and rating-state definitions.
2. `[blocked]` Do not integrate synthetic map data into the cycle solver.
3. `[later]` Define shell heat-loss handling before converting map electrical power to discharge enthalpy.

## Known limitations

- Rectilinear maps do not represent irregular manufacturer tables without preprocessing.
- Exact superheat/subcooling matching is intentionally strict because no correction correlation is implemented.
- Bubble/dew conventions for blends are not yet represented.
