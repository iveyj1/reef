# Slice 9 Report: Secop R290 Compressor Data

Status: `[done]`

## Source acquired

Secop SCE21MNDX, sales code 104H6160, R290, 220-240 V/50 Hz technical data sheet, database date Sep 02 2026.

- PDF: `https://www.secop.com/fileadmin/user_upload/SEPS/datasheets/en/sce21mndx_104h6160_r290_220v_50hz_09-2026_ds.pdf`
- SHA-256: `5524022c243af2744a0bcec43010cf793d849ad4027675def6487f0231712b27`
- Displacement: 20.95 cm3/rev.
- Reported speed: 3000 rpm.
- Refrigerant: R290.
- Return gas temperature: 32 C.
- Liquid temperature equals condensing saturation temperature: zero rated subcooling.
- Compressor shell cooling: forced air at 3 m/s.

The fixture contains 14 points over -25 to 10 C evaporating temperature and 45/55 C condensing temperature, including cooling capacity, compressor input power, and refrigerant mass flow.

## Contract correction

The original map contract required fixed superheat. The manufacturer table instead fixes return-gas temperature, so superheat varies with evaporating temperature. The contract now requires exactly one suction convention: fixed superheat or fixed return-gas temperature. This change follows source data and was not made to improve a model fit.

## Independent consistency check

At 5 C evaporating, 45 C condensing, 32 C return gas, and 45 C liquid temperature:

- Reported mass flow: 32.50 kg/h.
- Reported capacity: 2778.1 W.
- CoolProp reconstruction `m_dot * (h_suction - h_liquid)`: 2773.2 W.
- Difference: about -0.18%.

This validates transcription, units, and rating-state interpretation to within table rounding/property-version differences. It does not validate the system solver.

For context only, the current constant-efficiency equations applied to the compressor's reported 20.95 cm3/rev displacement predict about 29.7 kg/h and 775 W electrical input if volumetric efficiency is 0.75, isentropic efficiency is 0.65, and motor efficiency is 0.90. The table reports 32.5 kg/h and 842 W. No defaults were changed from this comparison.

## User demo/test procedure

```bash
PYTHONPATH=src python - <<'PY'
from reef import load_compressor_map_json
m = load_compressor_map_json('tests/fixtures/secop_sce21mndx_r290_map.json')
r = m.evaluate(5, 45, 50,
    refrigerant='R290', superheat_k=27, subcooling_k=0)
print(r)
PY
```

Expected: 0.00902778 kg/s, 842.0 W, and 2778.1 W cooling capacity.

A 5 K superheat request must fail because it gives 10 C return gas, not the map's rated 32 C.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 21 tests.

Tests preserve exact manufacturer values, enforce return-gas conditions, and reconstruct capacity independently with CoolProp.

## Next steps

1. `[next]` Design map-driven compressor operation with explicit shell heat-loss handling.
2. `[next]` Add a dedicated compressor-only comparison report before changing the system example.
3. `[blocked]` Do not use the map at the current nominal 5 K superheat condition without a cited correction.

## Known limitations

- Manufacturer data provide only two condensing-temperature planes and one fixed speed.
- The PDF is dated after some prior project artifacts because the current Secop database is live; URL and hash are recorded for reproducibility.
- Measurement uncertainty is not stated in the data sheet.
- Electrical input to refrigerant enthalpy-rise conversion requires compressor heat-loss assumptions not provided by the table.
