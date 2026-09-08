# Slice 20 Report: Fail-Closed Input Validation

Status: `[done]`

## Changes

- Unknown scenario and heat-exchanger wrapper fields now raise `ValueError`.
- Added finite checks for all principal numerical configuration values.
- Added positive/range checks for pressure, speed, UA, airflow, efficiencies, and volumes.
- Dewpoint above dry bulb is rejected rather than silently reduced.
- Evaporator dewpoint is required.
- Omitted condenser dewpoint now explicitly constructs zero-humidity dry air for the sensible-only condenser calculation and reports `null` dewpoint.

## Rationale

Silent typo fallback is unsafe in an engineering model because a default can appear to be an intentional input. NaN also bypasses ordinary less-than comparisons. Dewpoint cannot physically exceed dry bulb at equilibrium, so correcting it silently hides invalid boundary data.

Condenser humidity is optional in the v0.1 requirements and the condenser model performs no moisture transfer. Zero humidity ratio is therefore used as a visible dry-air limiting convention when omitted, rather than the former undocumented saturated-air assumption.

## User demo/test procedure

```bash
cp examples/nominal_v0_1.json /tmp/bad.json
# Add a misspelled top-level field such as "refrigernat" to /tmp/bad.json.
PYTHONPATH=src python -m reef.cli /tmp/bad.json --backend coolprop
```

Expected: exit code 2 and `unknown scenario field(s): refrigernat`.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 45 tests.

Tests cover unknown keys, NaN airflow, impossible dewpoint, missing evaporator humidity, and omitted condenser humidity.

## Comparison impact

None for committed examples and fixtures; they provide finite, physically ordered air conditions. Existing v0.1 and v0.2 numerical outputs remain unchanged.

## Next steps

1. `[next]` Extract typed heat-exchanger component results.
2. `[next]` Remove coupled solver dependence on private functions in `solver.py`.
3. `[later]` Add alternate humidity and mass-airflow inputs with explicit atmospheric pressure.

## Known limitations

- No formal JSON Schema is published yet.
- Some broad but finite temperatures can still reach property-backend applicability errors.
- Omitted condenser humidity as dry air is a limiting convention, not a weather estimate.
