# Slice 36 Report: Centered Refrigerant-Charge Fault Slider

Status: `[done]`

## Changes

- Replaced separate live undercharge and overcharge controls with one `Refrigerant charge condition` slider.
- Slider range is −100 % to +100 %: left maps to undercharge severity, center to normal charge, and right to overcharge severity.
- Values within ±5 % snap to zero, providing a small center detent.
- Moving left deletes overcharge before submitting undercharge; moving right deletes undercharge before submitting overcharge.
- Added labels below the control and directional active-state styling.
- Added keyboard handling so Arrow Left/Right moves from the zero detent to −10/+10 % rather than becoming trapped by the snap region.
- Retained separate undercharge and overcharge fault definitions and timeline targets.

## Semantics

The live trainer represents charge condition as one scalar deviation from nominal, so simultaneous undercharge and overcharge is not meaningful. The original asymmetric mappings remain unchanged:

- −100 % control = 40 % of nominal charge removed.
- +100 % control = 30 % above nominal charge.

The centered control changes only UI selection; it does not change charge-coupled equations or fault severity mappings.

## User check

```bash
reef-trainer
```

Move the charge slider left and verify the output reads `Under …%`. Move through center: it snaps to `Normal`. Move right and verify it reads `Over …%`. Only one charge fault is counted. Focus the slider and use Arrow Left/Right; movement out of normal begins at 10 %.

## Automated checks

- Trainer static tests require the centered −100/+100 control, snap constant, and deletion of both opposing fault keys before selection.
- `node --check src/reef/web/trainer/app.js` passes.
- Full Python test suite remains passing.

## Physical/comparison impact

None. Existing undercharge and overcharge transformations are reused without numerical changes. Timeline events remain separate so an instructional sequence can represent adding refrigerant and later losing refrigerant.

## Limitations

- The snap is a UI detent, not a charge measurement uncertainty band.
- Timeline events can overlap opposing charge targets; their ordered scenario semantics remain separate from this live control.
