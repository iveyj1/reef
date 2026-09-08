# Input Validation Design

## Problem

The initial parser ignored unknown top-level and heat-exchanger fields, so a misspelled input could silently leave a default active. Numeric validation also allowed NaN/infinity through comparisons, and moist-air construction silently clamped dewpoint above dry bulb.

## Behavior

- Reject unknown scenario keys except documented metadata (`name`, `description`) and model/configuration blocks.
- Rely on dataclass constructors to reject unknown fields in directly mapped nested blocks.
- Explicitly reject unknown evaporator and condenser wrapper fields because those blocks are assembled manually.
- Require finite charge, pressures, temperatures, efficiencies, UA, airflow, volumes, powers, and uncertainty inputs.
- Require positive absolute pressure, speed, UA, and airflow.
- Reject dewpoint above dry bulb rather than clamping it.
- Require evaporator dewpoint because the wet-coil model needs humidity.
- Treat omitted condenser dewpoint as zero humidity ratio for its sensible-only model and expose dewpoint as `null`.

## Compatibility

Committed examples already provide evaporator dewpoint and valid finite values. Existing numerical outputs are unchanged. A previously accepted typo or impossible/clamped input now fails closed.

The dry-air condenser convention is only used when humidity is omitted. It is a transparent limiting assumption, not a weather default; users should supply dewpoint when moist-air density and heat capacity matter.

## Tests

- Unknown top-level and heat-exchanger keys.
- NaN airflow.
- Dewpoint above dry bulb.
- Missing evaporator dewpoint.
- Explicit dry-air construction for omitted condenser humidity.
- Full v0.1 and v0.2 regression suites.
