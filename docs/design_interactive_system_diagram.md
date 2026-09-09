# Interactive System Diagram Design

## Purpose

Add a single-operating-point view of the modeled vapor-compression loop. Show calculated refrigerant and air conditions at component boundaries and place approved parameter controls next to the components they affect.

The drawing is a thermodynamic schematic, not an installation, piping, electrical, or R290 safety drawing.

## System topology

The view uses the solved flow order:

`evaporator → compressor → condenser → expansion device → evaporator`

Four key refrigerant locations show pressure and temperature:

1. Evaporator outlet / compressor inlet.
2. Compressor outlet.
3. Condenser outlet.
4. Expansion-device outlet.

Phase, quality, enthalpy, mass flow, component heat transfer, power, air inlet/outlet conditions, valve opening, and valve regime are shown when available.

The fixed-suction model labels the restriction as an isenthalpic expansion device. The coupled model labels it as a TXV. The diagram does not imply piping geometry or component dimensions.

## Controls

Approved immutable scenario setters remain the only parameter mutation path.

- Evaporator: indoor dry bulb, indoor airflow, evaporator UA.
- Compressor: speed.
- Condenser: outdoor dry bulb, outdoor airflow, condenser UA.
- Expansion/control: target superheat.
- Advanced: indoor dewpoint, subcooling, and explicit fixed TXV opening.

Fixed TXV opening is submitted through the existing `txv_stuck_opening_fraction` fault transformation and remains labeled as a parameterized fault.

HTML slider bounds are convenience exploration spans around the loaded scenario, not validated operating or equipment envelopes. Each control continues to display model range, units, provenance, and validation status. Backend, map, configuration, and solver limits still fail closed.

## Automatic solve behavior

`POST /api/operating-point` accepts approved baseline overrides and optionally one fault, then calls `solve_scenario` and engineering-limit assessment.

- Slider `input` updates its displayed value and starts a 400 ms debounce.
- Slider `change` requests an immediate solve.
- Numeric entry follows the same path.
- Browser request sequence IDs discard stale responses.
- An aborted browser request does not claim to cancel an already-running server calculation.
- Failure clears calculated condition fields and displays the structured exception.
- Reset restores loaded scenario values and regulating TXV operation.

## Security and numerical boundaries

The existing loopback-only server, request-size limit, approved setter registry, and fail-closed exception behavior remain unchanged. No browser-side thermodynamic calculations are introduced.

## Acceptance

- API single-point result matches direct scenario solve.
- Approved overrides affect the result without mutating the loaded scenario.
- Fixed-opening mode reports a limited TXV regime when a root exists.
- Browser includes four components, four pressure/temperature locations, associated sliders, automatic solving, reset, warnings, air conditions, and stale/failure handling.
- Existing sweep UI remains operational.
