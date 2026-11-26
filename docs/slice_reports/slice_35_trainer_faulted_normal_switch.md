# Slice 35 Report: Trainer Faulted/Normal View Switch

Status: `[done]`

## Changes

- Added a `Faulted / Normal` switch above the gauges.
- Uses the solve response's same-condition no-fault baseline; switching does not make another API request.
- Normal view updates the schematic, alarms, gauges, readings, charge distribution, and P–h chart together.
- Fault sliders and severities remain unchanged while normal is displayed.
- Faulted view retains existing no-fault comparison deltas.
- Normal view suppresses comparison deltas because the displayed point is the comparison baseline itself.
- Added explicit status text: `Faulted steady state` or `Normal · fault controls preserved`.
- Reserved a fixed-width status area so changing that message does not move the switch.
- Disabled switching during timeline frame viewing because timeline start is not necessarily a same-condition no-fault point.

## Interaction

The control is a native `<button role="switch">`. It toggles by mouse click, Enter, or Space when focused and exposes state through `aria-checked`. Focus styling and disabled state are visible.

## User check

```bash
reef-trainer
```

1. Set one or more fault sliders above zero.
2. Click the switch above the gauges. All displayed results change to the same conditions with no faults; fault slider positions do not move.
3. Click again to restore the configured fault result.
4. Tab to the switch and press Enter or Space; behavior is identical.

## Automated checks

- Trainer static-page tests require the switch role, preservation description, and click handler.
- `node --check src/reef/web/trainer/app.js` passes.
- Full Python test suite remains passing.

## Physical/comparison impact

None. Both operating points were already returned by `/api/solve`. The switch selects which existing result is rendered and does not alter model inputs, faults, calibration, or equations.

## Limitations

- With no active fault, the two views are physically identical.
- Timeline frames do not currently include a same-condition no-fault solve, so the switch is disabled during timeline playback/scrubbing.
- Normal mode intentionally has no delta comparison overlay; toggle back to Faulted to view changes against normal.
