# Slice 34 Report: Trainer Schematic Measurement Labels

Status: `[done]`

## Changes

- Added `Coil area fraction` above condenser and evaporator zone percentages.
- Updated the schematic legend to identify modeled heat-transfer area fraction by refrigerant zone.
- Added condensing saturation temperature beside the condenser.
- Added evaporating saturation temperature beside the evaporator.
- Added subcooling near the condenser/liquid outlet.
- Added superheat near the evaporator/suction outlet.
- Added SVG tooltips explaining bubble/dew references and that superheat/subcooling are temperature differences.

## Semantics

Coil percentages are zoned heat-transfer area fractions from the educational coil model. They are not refrigerant mass fractions, volume fractions, or vapor quality. The condensing saturation indication is pressure-derived and uses the bubble reference for blends; evaporating saturation uses the dew reference. Displayed superheat and subcooling reuse existing reported service readings and introduce no new equation.

## User check

```bash
reef-trainer
```

Expected: both coil bars have a small `Coil area fraction` heading. The condenser shows `Cond. sat.` and `Subcool`; the evaporator shows `Evap. sat.` and `Superheat`. Unit switching updates absolute temperatures and temperature differences consistently.

## Automated checks

- Trainer HTTP/static tests assert all new schematic labels.
- `node --check src/reef/web/trainer/schematic.js` passes.
- Full test suite remains passing.

## Physical/comparison impact

None. This is a presentation clarification over existing zone fractions and readings. No operating-point, inventory, fault, or property equation changed.

## Limitations

- Zone boundaries remain lumped area allocations, not actual tube-circuit interface locations.
- Pressure-derived condensing saturation can be an apparent service reading under noncondensable faults.
- Saturation labels do not replace the detailed fidelity notes for blend glide and property approximations.
