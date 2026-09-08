# Engineering-Limit Views Design

## Purpose

Expose operating conditions that commonly require equipment-limit review without inventing undocumented manufacturer limits. Render the already-reported cycle coordinates for point inspection.

## Assessment contract

Each successful web result receives an `engineering_limit_assessments` array. An assessment contains code, label, state, observed value/unit, optional limit, and basis.

States:

- `warning`: a model-defined physical boundary is reached.
- `within_model_boundary`: an explicit model boundary is not reached.
- `not_assessed`: a manufacturer/equipment limit is absent.
- `information`: observed value or solver closure is reported without a pass/fail claim.

Initial defensible boundaries:

- TXV saturation uses the solver's explicit regulating/limited regime.
- Possible coil freezing uses apparatus dewpoint at or below water's 0 °C freezing point.
- Nonpositive superheat uses 0 K as the phase-boundary criterion.
- Critical/property margin uses the backend maximum saturation temperature; no arbitrary early-warning margin is introduced.
- Condenser closure reports its residual and convergence, without relabeling closure as equipment validation.
- Pressure ratio and discharge temperature are `not_assessed` until manufacturer limits are configured.

## Diagrams

The browser renders selected-point SVG polylines from `diagram_points.ph` and `diagram_points.ts`. P–h uses logarithmic pressure scaling. T–s uses linear axes. Point labels and units are shown. These are cycle-path views, not saturation-property plots.

## Failure behavior

Failed sweep points have no synthetic assessment or diagram. Their original error remains visible. Missing optional result fields produce `not_assessed`/information entries rather than guessed values.

## Tests

- Nominal regulating point assessment.
- Valve-limited and possible-freezing warning activation.
- Pressure-ratio/discharge-temperature limits remain explicitly unavailable.
- Web responses annotate all successful points.
- Browser contains diagram and engineering-summary targets; JavaScript syntax check remains part of the manual gate.
