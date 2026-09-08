# Slice 3 Report: Validation Readiness and Screening Comparison

Status: `[done]`

## Changes

- Added `tests/fixtures/residential_ac_1ton_screening_envelope.json` with explicit provenance limitations.
- Added `reef.validation` comparison functions.
- Changed engineering-facing backend defaults to fail closed: callers must select a backend and CLI defaults to CoolProp.
- Added evaporator UA capacity/utilization calculation and rejection of impossible demand.
- Corrected wet-coil output logic to preserve moist-air enthalpy balance.
- Rescaled the nominal example to 25 cm3/rev at 3600 rev/min (`0.0015 m3/s`), 0.19 m3/s evaporator airflow, and residential-scale boundary conditions.

## Physical basis for model changes

- Refrigerant and air heat rates must agree by the first law; latent cooling can no longer be reported without changing outlet humidity/enthalpy.
- A heat exchanger cannot deliver refrigerant-side cooling above its UA/air-side maximum.
- The compressor displacement change is dimensional: the old value represented only 0.3 cm3/rev at 3600 rev/min. The new value represents an explicit 25 cm3/rev assumption. It was not selected by fitting output to the screening ranges.
- The ideal refrigerant backend is not a validated property model, so engineering comparisons now require explicit backend selection.

## Current screening result

Using the ideal backend (software test only):

| Quantity | Model | Screening range | In range |
|---|---:|---:|:---:|
| Cooling capacity | 2439.9 W | 2500-4500 W | no |
| Compressor electrical power | 1282.0 W | 700-1600 W | yes |
| Compressor COP | 1.90 | whole-unit range not applicable | not compared |
| Evaporating temperature | 5.0 C | 0-10 C | yes |
| Condensing temperature | 44.0 C | 42-65 C | yes |
| Evaporator air delta-T | 10.8 K | 6-16 K | yes |
| Condenser air delta-T | 6.2 K | 5-22 K | yes |

The capacity discrepancy is retained. Compressor COP is not compared with whole-unit rating data. This is not a validation result because the backend and fixture are non-authoritative.

## User demo/test procedure

1. Run regression tests:

   ```bash
   PYTHONPATH=src python -m unittest discover -s tests -v
   ```

2. Run the development-only example:

   ```bash
   PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json \
     --backend ideal \
     --compare tests/fixtures/residential_ac_1ton_screening_envelope.json
   ```

3. Inspect `air.evaporator.ua_capacity_limit_w`, `ua_utilization`, `diagnostics.evaporator_energy_residual_w`, and `comparison`.

Expected: 11 tests pass; CLI emits a converged result with a near-zero evaporator energy residual. Ideal-backend output must not be treated as engineering validation.

## Automated checks

- `PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 11 tests.
- Nominal ideal-backend screening comparison: completes; capacity remains outside the screening envelope and compressor COP is informational only.

## Next steps

1. `[next]` Build/install the cloned CoolProp backend and record the R290 screening comparison.
2. `[next]` Acquire a primary-source system or compressor dataset with aligned boundary conditions.
3. `[later]` Add another refrigerant validation variant only if it provides materially better reference data.
4. `[later]` Replace fixed compressor efficiencies when a cited compressor map is available.

## Known limitations

- Screening fixture is not measured ground truth.
- Ideal backend is topology-oriented test scaffolding.
- Local CoolProp installation is blocked in the current Python 3.14 environment because the cloned build requires unavailable `scikit_build_core`; no CoolProp comparison was reported.
- Evaporator model uses a saturated-surface approximation and does not model bypass factor.
- Fixed superheat, subcooling, and evaporator pressure may leave substantial UA unused.
- Charge does not determine operating conditions.
