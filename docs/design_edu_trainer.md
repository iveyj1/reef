# Educational Trainer Design

## Problem

The existing simulator is a fail-closed screening model: subcooling is an input, charge only affects inventory reporting, and the UI is built for engineers. Refrigeration technicians need to see cause and effect: how conditions and faults move pressures, temperatures, superheat, subcooling, and where refrigerant sits. Trend plausibility matters more than absolute accuracy.

## Non-goals

- Predictive accuracy for a specific unit.
- Changing the v0.1/v0.2 screening model, its contracts, or the existing explorer.
- True dynamics (thermal mass, refrigerant migration lag), frost, defrost, heating mode.

## Refrigerant choice: R-410A

- **Validation data.** The largest body of published residential split-system data, including laboratory fault studies of TXV and fixed-orifice systems (e.g. NIST cooling-mode single-fault tests on an R-410A split heat pump, Kim et al. 2006, NISTIR 7350) and decades of AHRI-rated equipment and manufacturer charging charts.
- **Modelling.** CoolProp's Lemmon pseudo-pure formulation is accurate and fast; glide is about 0.1 K. Two-phase states must come from `P,H` because CoolProp rejects `P,Q` with 0 < Q < 1 for pseudo-pure fluids.
- **Audience.** Technicians know R-410A pressures and PT charts.
- **Alternatives.** R-32 is a true pure fluid and would be a one-line change (`Fluid("R32")`) but has less public fault data. R-454B has meaningful glide and less reliable mixture properties. R-290 (existing model) is uncommon in North American split systems.

## Behavior and contracts

Package `reef.edu`, separate from the screening model:

| Module | Responsibility |
|---|---|
| `props.py` | Fast CoolProp `AbstractState` wrapper, saturation memoization, pseudo-pure two-phase handling |
| `system.py` | `SystemDesign` (hardware), `Calibration` (installed metering size and charge), `OperatingInputs` (everything that varies) |
| `components.py` | Compressor, three-zone condenser, two-zone wet evaporator, orifice and proportional TXV |
| `inventory.py` | Zivi void fraction, zone mean densities |
| `solver.py` | Calibration and nested charge-coupled solve, result reporting |
| `faults.py` | Declarative fault registry: severity → inputs, expected symptom signature, key symptoms |
| `catalog.py` | Conditions, readings, flags, charge regions for the UI |
| `timeline.py` | Event timelines, interpolated and quasi-steady modes |
| `service.py` | Thread-safe facade with LRU cache, used by the web server |
| `fidelity.json` | Fidelity register: single source for help drawer and `docs/fidelity_register.md` |

### Solve

Unknowns: condensing temperature, evaporating temperature, suction enthalpy. Nested bracketed Brent solves:

1. Inner: suction enthalpy so evaporator outlet = compressor inlet.
2. Middle: evaporating temperature so compressor flow = metering flow.
3. Outer: condensing temperature so modelled inventory = charge.

Subcooling, superheat, and condenser/evaporator outlet quality are outputs. Infeasible trial points at outer levels return signed sentinels so brackets move past them; final failures raise `SolveFailure` with a technician-readable message (e.g. head pressure beyond a high-pressure trip).

### Calibration

At the design point (95 °F outdoor, 80/67 °F indoor) the metering device is sized and nominal charge is set so the system has the design superheat and subcooling. This matches how a technician sets up a system and avoids hand-tuned charge or orifice values. TXV ports are sized to be 70 % open at design.

### Faults

Each fault maps severity in [0, 1] to `OperatingInputs` changes. Signatures (up/down/flat/varies for eight readings) are teaching guidance. `key` symptoms are regression-tested at full severity. Faults compose by applying in turn.

### Timeline

Events ramp a condition or fault severity over an abstract time axis. `interpolate` solves only at breakpoints; `quasi_steady` solves at every sample with warm starts. No lag model yet.

## Failure modes

- Out-of-range conditions raise `SolveFailure`; timeline frames record failures and continue.
- Deep floodback (evaporator outlet quality < 5 %) is pinned at 5 % and flagged.
- Discharge pressure is kept below 97 % of critical pressure.

## Validation plan

- Unit tests for properties, effectiveness, psychrometrics, void fraction.
- Design-point reproduction and inventory closure.
- Key fault symptoms vs registry for both metering devices.
- Leak sequence: subcooling collapses before superheat rises.
- Future: compare fault trends against published NIST R-410A fault data once digitized.

## Size and risk

About 1200 lines of Python, independent of existing modules except `reef.air`. Main risk: solver robustness at extreme combinations; mitigated by bracketing, sentinels, and explicit failure messages.
