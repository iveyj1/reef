# Charge Diagnostics Design

## Problem

The simulator reports heat-exchanger and receiver inventory, but omits connecting lines, headers, distributors, accumulator volume, receiver vapor space, and oil/refrigerant effects. Calling the remaining configured charge “overcharge” or “undercharge” would be unsupported.

## Proposed behavior

Default charge assessment is `indeterminate`.

Detailed assessment is enabled only when the user explicitly supplies:

- Relative uncertainty on modeled heat-exchanger inventory.
- Total unmodeled refrigerant-containing volume.

The simulator then forms a conservative compatibility interval:

```text
minimum charge = HX estimate * (1 - uncertainty)
               + unmodeled volume * minimum cycle vapor density

maximum charge = HX estimate * (1 + uncertainty)
               + unmodeled volume * maximum cycle liquid density
               + receiver liquid capacity
```

Classification:

- Below minimum: `below_estimated_compatible_range`.
- Above maximum: `above_estimated_compatible_range`.
- Within bounds: `within_uncertain_compatible_range`.
- Missing uncertainty inputs: `indeterminate`.

These are model-compatibility diagnostics, not actual undercharge/overcharge diagnoses. Charge does not change the operating point in v0.1.

## Contracts

- Relative uncertainty is in `[0, 1]`.
- Unmodeled volume is non-negative.
- Zero values must be explicit; omitted means unknown.
- Output lists assumptions, bounds, and reasons.
- Existing receiver fill remains a nominal accounting result and is not promoted to validation evidence.

## Physical basis

Mass is density times volume. Bounding unknown volume between representative minimum vapor and maximum liquid density is conservative within the modeled cycle state range. Receiver fill can range from empty to its liquid capacity. The interval explicitly exposes uncertainty rather than embedding undocumented fixed line charge.

## Validation

- Default scenario remains indeterminate.
- Explicit uncertainty inputs produce ordered finite bounds.
- Synthetic low/high charge cases classify outside those bounds.
- Cycle capacity, power, and thermodynamic comparisons remain unchanged.

## Limitations

Bounds do not include dissolved refrigerant in oil, temperature gradients in omitted components, non-equilibrium phases, or volumes not supplied by the user. They must not be interpreted as safety limits.
