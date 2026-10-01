# Slices 31–33 Report: Educational Trainer

Status: `[done]`

## Changes

- **Slice 31, model.** `reef.edu` charge-coupled R-410A split-system model. It has a three-zone condenser, a two-zone wet evaporator, a TXV and a piston, and a Zivi slip inventory. Liquid line, suction line and compressor volumes are included. Subcooling and superheat are outputs.
- **Slice 31, calibration.** The design point sizes the metering device and sets nominal charge from design superheat and subcooling.
- **Slice 31, faults and fidelity.** A fault registry with 11 faults gives severity mappings and expected symptom signatures. A fidelity register in JSON generates `docs/fidelity_register.md`.
- **Slice 32, timeline.** Event timelines in two modes, interpolated and quasi-steady, plus a cached, thread-safe `Trainer` facade.
- **Slice 33, UI.** The `reef-trainer` server and UI (see `docs/user_guide.md`).

## Refrigerant

R-410A, chosen for its published residential fault data and accurate CoolProp properties. The reasons are in `docs/design_edu_trainer.md`.

## Physical basis

- Charge closure is from mass conservation. Zone areas come from ε-NTU duty.
- The wet-coil enthalpy method follows Braun-style resistance scaling. Supply air uses the existing ADP/bypass-factor method.
- Metering devices use the orifice equation with homogeneous inlet density.
- Representative design values are listed in `SystemDesign`: UA 700 / 2000 W/K, 1.8 L/s displacement, coil volumes 2.0 / 4.5 L.

These values were picked so the design point lands at typical AHRI A conditions: 45 °F evaporating, 113 °F condensing, 2.9 tons, 5.05 lb charge. They are not fitted to any dataset.

## Comparison results

There is no quantitative comparison yet. Key fault symptoms match the registry signatures for both metering devices at full severity; this is regression-tested. One known divergence: with a TXV, suction pressure rises slightly before the valve goes wide open. This is documented in the fidelity register.

## User demo/test procedure

1. `PYTHONPATH=src python -m reef.trainer_web`
2. Set Undercharge to 70 %. The flash-gas and TXV-wide-open chips appear, subcooling reads 0, superheat rises, and the condenser bar loses its subcooled zone.
3. Clear faults. In Timeline, pick "Slow leak", choose Quasi-steady, then Run. Subcooling reaches 0 around t≈25 while superheat is flat. Superheat rises after t≈45. Drag the scrubber and watch the charge bars move.
4. Switch to Piston and set Low indoor airflow to 80 %. Floodback is flagged and superheat falls.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests`: 96 tests pass. `node --check` passes for all trainer modules. The UI was checked in headless Chromium: light and dark themes, TXV and piston, °F and °C, help drawer, both timeline modes, and 390 px mobile width with no horizontal scroll.

## Next steps

1. `[next]` Quiz mode: hidden fault, readings only, diagnosis, explanation from the signature.
2. `[later]` Lumped thermal and refrigerant lags (T2) so sudden events don't jump straight to the new state.
3. `[later]` Digitize NIST R-410A single-fault data and compare trends.
4. `[later]` Line-set length and choked short-tube piston flow.

## Known limitations

- A quasi-steady timeline takes about 5–10 s for 41 steps, and requests are serialized by one lock.
- No frost, cycling, oil, accumulator, or pressure drops. Severity scales are illustrative.
- Static files are read when the server starts; restart it after editing UI files.
