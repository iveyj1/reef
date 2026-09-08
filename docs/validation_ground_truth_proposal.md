# Ground-Truth Comparison Proposal for v0.1 Refrigeration Simulator

## Goal

Use partial available data to validate the v0.1 model at order-of-magnitude level before high-fidelity validation is possible. The first validation should check whether the simulator predicts plausible capacity, compressor power, COP, pressures, and air-side temperature changes for a known residential AC operating point.

## Recommended first screening source

Use a residential AC rating-condition engineering envelope plus public equipment data. Until a specific primary source and appliance are identified, call this a **screening envelope**, not ground truth or AHRI validation.

Suggested baseline condition:

- Indoor air entering evaporator: 26.7 C dry bulb, 19.4 C wet bulb.
- Outdoor air entering condenser: 35.0 C dry bulb.
- Nominal system capacity: choose a common 1 ton or 1.5 ton unit.
- Expected cooling capacity:
  - 1 ton: about 3.5 kW.
  - 1.5 ton: about 5.3 kW.
- Expected whole-unit EER/COP range:
  - older/basic unit: about 2.8-3.5 W/W.
  - efficient unit: about 3.5-4.5 W/W.
  - Do not compare this range with compressor-only COP when fan/control power is unknown.
- Expected compressor electrical power for 1 ton:
  - about 0.8-1.3 kW.
- Expected evaporating saturation temperature:
  - about 2-8 C.
- Expected condensing saturation temperature at 35 C outdoor air:
  - about 45-60 C.
- Expected evaporator air temperature drop:
  - about 8-14 K for normal airflow.
- Expected condenser air temperature rise:
  - about 8-18 K depending airflow.

This is not ground truth. It is a practical screening envelope for finding scale and sign errors.

## Why this is useful

The v0.1 fallback backend validates topology and solver behavior, not absolute performance. A rating-condition screening envelope catches major scale errors:

- W vs kW mistakes.
- Bad compressor displacement scaling.
- Incorrect pressure ordering.
- Unrealistic COP.
- Airflow or moist-air calculation errors.
- Condensing temperature too close to ambient or impossibly high.

## Better ground-truth options, in order

R290 remains the primary product target, but complete R290 residential AC datasets may be scarce. If necessary, add an explicitly labeled R410A residential AC or R134a refrigeration validation variant rather than weakening provenance requirements. A refrigerant switch is useful only after the property backend and configuration support that refrigerant; it does not justify comparing unlike conditions.

### 1. Manufacturer submittal data

Use a public residential AC product data sheet with rated conditions.

Minimum fields to capture:

- Rated total capacity.
- Sensible capacity, if available.
- Input power.
- Indoor airflow.
- Outdoor condition.
- Indoor dry-bulb/wet-bulb or dry-bulb/RH.

Comparison quality: medium. Refrigerant circuit details are usually missing, but performance targets are real.

### 2. Compressor map plus assumed heat exchangers

Use a public compressor datasheet for R290 at specified evaporating/condensing temperatures.

Minimum fields:

- Refrigerant: R290.
- Evaporating temperature.
- Condensing temperature.
- Superheat/subcooling assumptions.
- Cooling capacity.
- Power.
- Mass flow, if provided.

Comparison quality: good for compressor model. It isolates the compressor from uncertain heat exchanger geometry.

### 3. Published lab dataset

Use NIST/ASHRAE/open literature vapor-compression test data if found.

Minimum fields:

- Refrigerant.
- Charge.
- Evaporator/condenser air inlet conditions.
- Airflow.
- Pressures or saturation temperatures.
- Capacity.
- Power.
- Refrigerant state points if available.

Comparison quality: best, but data may be harder to find and may not use R290.

### 4. EnergyPlus example DX coil as coarse reference

Use an EnergyPlus single-speed DX cooling coil example only for air-side capacity and COP envelope.

Comparison quality: low-to-medium. It is not refrigerant-state ground truth, but it is useful for AC-scale sanity checks.

## Proposed validation fixture format

Implemented as `tests/fixtures/residential_ac_1ton_screening_envelope.json`:

```json
{
  "name": "Residential AC one-ton order-of-magnitude screening envelope",
  "status": "non-authoritative engineering screening data",
  "inputs": {
    "evaporator_air_inlet_dry_bulb_c": 26.7,
    "evaporator_air_inlet_wet_bulb_c": 19.4,
    "condenser_air_inlet_dry_bulb_c": 35.0,
    "nominal_airflow_m3_s": 0.19
  },
  "expected_ranges": {
    "cooling_capacity_w": [2500, 4500],
    "compressor_electrical_power_w": [700, 1600],
    "evaporating_temperature_c": [0, 10],
    "condensing_temperature_c": [42, 65],
    "evaporator_air_delta_t_k": [6, 16],
    "condenser_air_delta_t_k": [5, 22]
  }
}
```

Use wide bounds initially. Tighten only when the source data is better.

## Model readiness and configuration scale

The original nominal example used a swept-volume rate equivalent to only 0.3 cm3/rev at 3600 rev/min and therefore represented a tens-of-watts machine. It has been replaced by a residential-scale physical assumption: 25 cm3/rev at 3600 rev/min, or `0.0015 m3/s`. This is a dimensional correction to the example, not calibration to force agreement.

The screening comparison is not engineering-ready with `IdealR290Backend`. That backend is deterministic software-test scaffolding. Engineering comparison requires CoolProp (or another validated property backend), energy-balanced air-side outputs, and evaporator UA feasibility checks.

Do not tune multiple component inputs to make the envelope pass. If later calibration is performed, identify the calibrated parameter, calibration dataset, independent evaluation dataset, and sensitivity.

## Acceptance rule for v0.1

An authoritative validation case may pass if:

- Capacity is within a factor of about 2 for envelope data, or within source uncertainty for real data.
- Compressor COP is physically plausible; whole-unit EER is compared only when auxiliary power is complete.
- Pressure/temperature ordering is physically correct.
- Evaporating and condensing temperatures are plausible.
- Air-side temperature changes are plausible.
- Energy balance residuals remain small.

## Implemented comparison behavior

- `reef.validation.compare_to_envelope` and CLI `--compare FIXTURE` compare model output without converting the result into a validation claim.
- The fixture records uncertainty and limitations.
- Tests preserve known discrepancies rather than tuning the ideal backend to pass.
- `engineering_comparison_ready` is false for the ideal backend and true for CoolProp-backed screening.

## Current CoolProp screening result

CoolProp 8.0.0 with the unchanged residential-scale example produces approximately:

- Cooling capacity: 3.57 kW.
- Compressor electrical power: 1.14 kW.
- Compressor-only COP: 3.14 (informational; not compared to whole-unit rating data).
- Evaporating temperature: 5.0 C.
- Condensing temperature: 46.5 C.
- Evaporator air dry-bulb drop: 12.9 K.
- Condenser air dry-bulb rise: 7.9 K.

All are within the broad screening ranges. This demonstrates plausible scale and basic consistency only. The fixture is not measured from the modeled appliance, while displacement, efficiencies, UA values, and volumes are assumed. It therefore does not establish predictive accuracy.

## Next validation work

1. Use web/reference research to identify a citable appliance, compressor calorimeter map, or laboratory dataset.
2. Add a validation variant for another refrigerant only if its dataset is materially better.
3. Add measured values and uncertainty as a separate fixture; do not overwrite the screening envelope.
4. Separate any future parameter calibration data from evaluation data.
